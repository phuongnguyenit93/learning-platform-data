# Checking Exit Codes and Why a Container Exited

## 1. When a Container Stops, the First Question Is Not "How Do I Restart It?"

A service in Docker Compose can stop running for many reasons: completing its designed work, the application explicitly returning an error, termination by an OS signal, running out of memory, misconfiguration, or an operator stopping it during a deployment.

Suppose you observe:

```text
api-1      Exited (1)
worker-1   Exited (0)
db-1       Exited (137)
```

Those three lines do not tell the whole story:

- `Exited (0)`: the main process exited with a conventional success code. This is **normal for finite jobs**, yet can indicate a bug if a continuously running web server exited on its own.
- `Exited (1)`: the main process reported a generic error. Inspect logs, commands, configs, secrets, networking, and resources to find the real failure.
- `Exited (137)`: commonly linked to **`SIGKILL` (9)** because `128 + 9 = 137`. However, the number 137 alone **does not prove the container hit OOM**; an operator may have sent `SIGKILL` or Docker may have forced termination after a stop timeout.

Therefore, solid diagnostics combine **exit code + Docker state + timestamps + application logs + signals/events + task context**. Never jump to "OOM" from a single number, nor reflexively delete volumes, tweak restart policies, or rebuild images before understanding what happened.

This lesson, **"Checking Exit Codes and Why a Container Exited"**, belongs to the **Processes and Graceful Shutdown** chapter in the **DEVOPS_DOCKER_COMPOSE** module. It targets Compose stacks with services, networks, volumes, environment variables, healthchecks, and secrets typically used in development, integration testing, or single-host operations.

After this lesson, you will be able to:

1. Read `State.Status`, `State.ExitCode`, `State.Error`, `State.OOMKilled`, `State.StartedAt`, `State.FinishedAt`, and `RestartCount` using `docker inspect`.
2. Distinguish **a job completing cleanly**, **an app crash**, **an intentional stop**, **`SIGTERM`**, **`SIGKILL`**, **OOM kill**, and **a container creation failure**.
3. Understand how **PID 1**, signal forwarding, `exec`, `init: true`, `stop_signal`, and `stop_grace_period` affect graceful shutdown.
4. Reproduce exit codes `0`, `23`, and `137` in a safe scoped lab while observing `SIGTERM` handling writing a checkpoint to a named volume.
5. Capture the real exit code of a CI test job without confusing it with the exit code of Compose management commands.
6. Preserve diagnostic evidence before containers are removed or recreated, and handle persistent data safely.

> **Safety rule:** This lab uses the BusyBox image and an isolated project. Never run `docker compose kill`, `down --volumes`, or remove containers in production without knowing the exact project, service, and data impact.

## 2. Whose Exit Code Is It?

When Docker starts a container, the main process inside the container's namespace usually holds **PID 1**. Docker tracks the main process lifecycle; when that process exits, the container stops and Docker records **the exit code of the main process**.

Example Dockerfile:

```dockerfile
FROM busybox:1.36
CMD ["sh", "-c", "echo done; exit 0"]
```

A container from this image finishes and exits with `ExitCode=0`. That works for a batch job, not for an always-on web server.

If the process is a shell wrapper:

```yaml
services:
  task:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        ./run-something
        echo "wrapper finished"
```

Docker monitors **the shell wrapper**. If the wrapper fails to propagate `./run-something`'s error code, the container's exit code may come from the final `echo`, hiding the earlier failure. For example, a successful `echo` returns `0` even when the preceding command failed.

Thus, when inspecting an exited container, always ask:

- What is the actual main command from `ENTRYPOINT` + `CMD` or `entrypoint` + `command`?
- Does the main process use `exec` to replace itself with the application?
- Does a shell/script swallow errors or return the last command's exit code?
- Is this a **long-running service** or a **finite job**?
- Docker reports **the main process's exit code**, not necessarily every child process's exit code.

### 2.1. Shell Form vs. Exec Form

Compare:

```dockerfile
# Exec form: application binary can hold PID 1
CMD ["my-server", "--port", "8080"]
```

```dockerfile
# Shell form: usually inserts a shell wrapper layer
CMD my-server --port 8080
```

With shell form, stop signals sent to PID 1 may fail to reach the child process, especially if the wrapper has no signal handling. To deliver signals directly to the app when using a shell:

```dockerfile
CMD ["sh", "-c", "exec my-server --port 8080"]
```

`exec` replaces the shell with the target program, avoiding an unnecessary intermediate layer. `my-server` is an illustrative name here, not a binary built into BusyBox.

## 3. Common Exit Codes and Interpretation Limits

| Exit Code | Common Interpretation | What You **Must Not** Conclude from the Code Alone |
| --- | --- | --- |
| `0` | Process exited with conventional success | That a long-running service behaved properly or a job truly met business goals |
| `1` | Generic application error | Whether the root cause is network, data, secrets, or code |
| `2` | Used by some programs/shells for invalid usage or arguments | That every program reserves `2` for the same meaning |
| `23` | Error code **explicitly chosen by the lab app** | That Docker attaches a universal meaning to `23` |
| `126` | Commonly returned by shells when a command is found but not executable | That every 126 is strictly a permission issue; depends on program |
| `127` | Commonly returned by shells when a command is not found | That Docker Engine broke; inspect logs/command |
| `130` | Common convention for termination via `SIGINT (2)` | That someone definitely pressed Ctrl+C on this terminal |
| `137` | Common convention for `SIGKILL (9)` = `128+9` | That it was definitely OOM; could be manual kill or stop timeout |
| `139` | Common convention for `SIGSEGV (11)` = `128+11` | That every case is the same app bug; inspect logs/core dumps |
| `143` | Common convention for `SIGTERM (15)` = `128+15` | That shutdown failed; `TERM` may reflect an intentional stop |

**Note on the table:** The `128 + signal number` convention is widespread on Linux and across many shells/runtimes, yet **it is not a mandatory contract enforced on every program**. An application can explicitly call `exit(137)`; a `SIGTERM` handler can intentionally call `exit(0)`. To pinpoint the cause, also inspect `OOMKilled`, logs, events, and how the process handles signals.

### 3.1. Exit `0` Can Still Be an Incident

A `worker` service designed to run continuously reads an empty `QUEUE_NAME`, logs "No queue configured," and calls `exit 0`. Docker reports a clean exit, yet the system **has zero workers processing jobs**.

Always cross-check:

- **Batch jobs:** `Exited (0)` is usually expected.
- **Web servers, databases, long-running message workers:** `Exited (0)` means an operational goal failed if the service is not supposed to stop.

In CI, never settle for "no technical errors starting containers." Require **both the exit code and business outcome** of the specific job.

### 3.2. Exit `137` Alone Does Not Prove OOM

A container can receive `SIGKILL` because:

1. The process exceeded memory/cgroup limits and was killed due to OOM.
2. An operator ran `docker kill -s SIGKILL` or `docker compose kill -s SIGKILL`.
3. Docker sent `SIGTERM` during stop, the process failed to exit in time, and Docker forced a kill after the timeout.
4. Another administrative tool or host mechanism sent a forced termination signal.

In all of those cases, `137` can look identical while `.State.OOMKilled`, events, and timelines differ. Follow the investigation flow in Section 5.

## 4. Using Compose and Docker to Inspect Exited Containers

### 4.1. Keep the Container Around to Inspect It

When a service stops, **do not rush to run `docker compose down`**, because `down` deletes containers and destroys your chance to inspect the old container's state.

From the directory containing `compose.yaml`:

```bash
docker compose -p exit-reason-lab ps -a
docker compose -p exit-reason-lab logs --timestamps --tail=100
```

`-a` is essential: plain `ps` may hide exited services depending on command and version. `logs --timestamps` aligns log lines with stop commands, app failures, and system signals.

If using multiple `-f` files, `--env-file`, project names, or Docker contexts, pass **the exact same flags used during `up`**. Using the wrong project makes containers look "missing" when you are actually inspecting the wrong stack.

### 4.2. Retrieve Container IDs by Service Instead of Guessing Names

In Bash/Zsh:

```bash
cid="$(docker compose -p exit-reason-lab ps -a -q exit-fail)"
printf 'container ID: %s\n' "$cid"
```

In PowerShell:

```powershell
$cid = docker compose -p exit-reason-lab ps -a -q exit-fail
Write-Output $cid
```

This assumes service `exit-fail` exists in the lab project from Section 7. If `cid` is empty, verify the service was created, the project name matches, and the container was not removed; **never** pass an empty string to `inspect` and extrapolate results.

### 4.3. Fields Inside `docker inspect`

```bash
# Full state metadata for a container
docker inspect --format '{{json .State}}' "$cid"

# Key fields only
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' "$cid"

# Timestamps to correlate with logs/events
docker inspect --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' "$cid"

# Restart count at the container metadata level
docker inspect --format 'restarts={{.RestartCount}}' "$cid"
```

In PowerShell, use the same Go templates, replacing `"$cid"` with `$cid`.

| Field | Meaning | Proper Interpretation |
| --- | --- | --- |
| `.State.Status` | `running`, `exited`, `restarting`, ... | Shows which lifecycle phase the container is in |
| `.State.ExitCode` | Exit code recorded for the main process | Inspect after the process **has exited**; do not treat as final while `running` |
| `.State.OOMKilled` | Docker recorded an out-of-memory kill | `true` is strong evidence for OOM; `false` does not rule out all memory issues |
| `.State.Error` | Docker Engine error message starting/running the container | Can be empty even when the app errored; **not an application stack trace** |
| `.State.StartedAt` | Timestamp when the container started a run | Compare against startup logs and events |
| `.State.FinishedAt` | Timestamp when the container last stopped | Compare against shutdown logs, deployments, or OOM events |
| `.State.Running` | Whether the main process is still running | Distinguishes long-running services from finished jobs |
| `.RestartCount` | How many times the current container has restarted per Docker metadata | Identifies crash loops; resets when the container is **recreated** |

**Remember `.State.Health`:** A container with a healthcheck can be `running (unhealthy)`, meaning it **has not exited** even though its probe failed. `.State.Health.Log[*].ExitCode` is the exit code of the **healthcheck command**, **not** `.State.ExitCode` of the main process. These two exit codes are frequently confused.

### 4.4. `State.Error` Does Not Replace Application Logs

Suppose an app fails with:

```text
FATAL: DATABASE_URL is required
```

and calls `exit 1`. In `docker inspect`, `State.Error` can be **an empty string**, because Docker Engine created and started the container without error; the app itself exited with code 1. The cause lives in:

```bash
docker compose -p exit-reason-lab logs --timestamps --tail=100 exit-fail
```

Conversely, if the container cannot launch due to a missing binary, wrong mount source type, missing permissions, or runtime error, Docker may fail directly during `up`/`run` or record details in `State.Error` if the container object was created. Not every creation failure leaves behind an inspectable container; preserve the error output from Docker/Compose commands.

## 5. Workflow for Distinguishing Crashes, `SIGTERM`, `SIGKILL`, and OOM

### 5.1. Start with Evidence, Not Assumptions

```mermaid
flowchart TD
    A["Service disappeared / Exited"] --> B["Compose ps -a + get container ID"]
    B --> C["Inspect Status, ExitCode, OOMKilled, FinishedAt, RestartCount"]
    C --> D{"OOMKilled == true?"}
    D -->|Yes| E["Investigate memory/cgroup, logs, OOM events"]
    D -->|No| F{"Exit code and timeline?"}
    F -->|0| G["Job finished or long-running service exited unexpectedly?"]
    F -->|137| H["Check manual SIGKILL, timeout after TERM, events"]
    F -->|143 or TERM handler| I["Check stop/deploy and graceful shutdown logs"]
    F -->|Other app code| J["Read app logs, command, env vars, secrets, dependencies"]
    E --> K["Fix root cause; test restart/recovery"]
    G --> K
    H --> K
    I --> K
    J --> K
```

In reality, multiple factors can coincide: low RAM slows an API down, `stop` fails to finish within the grace period, and Docker sends `SIGKILL`. In that case, **code 137** alone does not tell the whole causal chain.

### 5.2. Signals That Help Classify Causes

| Observation | Likely Explanation | Follow-Up Checks |
| --- | --- | --- |
| `exited`, `ExitCode=0`, log "completed" | Job completed intentionally | Test output, artifacts, processed record count |
| `exited`, `ExitCode=1`, log stack trace | App raised an error and exited | Stack trace, env, secrets, DNS, schema, dependencies |
| `exited`, `ExitCode=143` right after `compose stop` | Likely received `SIGTERM` and exited per 128+15 | Operator/deploy timeline, logs, handler |
| `exited`, `ExitCode=0` after `SIGTERM` | App may trap `TERM` and exit cleanly itself | Flush/checkpoint logs, volume, exit handler |
| `exited`, `ExitCode=137`, `OOMKilled=true` | Strong OOM evidence | Memory limit/usage, OOM events, kernel/daemon logs |
| `exited`, `ExitCode=137`, `OOMKilled=false` | Likely non-OOM `SIGKILL` | Kill commands, grace timeout, events/audit |
| `restarting`, increasing `RestartCount` | Crash loop / restart policy firing | Per-run exit codes, startup/end logs, restart config |
| `running (unhealthy)` | Process still alive; probe failing | `.State.Health.Log`, app logs, readiness |
| Container failed to create | Image, binary, mount, permission, or Compose config error | `up`/`run` stderr, `config`, Docker daemon |

### 5.3. `OOMKilled` Is Evidence, Not the Complete Solution

If `.State.OOMKilled=true`:

- Check the container's configured memory limit (if any) and app consumption.
- Look for traffic spikes, unbounded caches, leaks, or multiple workers/replicas sharing one host.
- Inspect Docker events and system/daemon logs with proper permissions for OOM details.
- Fix the bug in the application before raising memory limits; adding RAM only hides a memory leak rather than fixing it.
- For databases, verify consistency and post-kill recovery; never reflexively delete named volumes to "reset."

`OOMKilled=false` **does not guarantee** the system faced zero memory pressure. A child process could have been killed, the app could have exited on an allocation error, or the host may exhibit behavior not reflected in this flag. Draw conclusions from multiple sources.

### 5.4. Docker Events Help Correlate Timestamps

While the container still exists:

```bash
cid="$(docker compose -p exit-reason-lab ps -a -q exit-fail)"

# Stream events for this container; stop with Ctrl+C
docker events --filter "container=$cid"
```

To inspect recent history on daemons supporting event history:

```bash
docker events --since 30m --filter "container=$cid"
```

Events such as `start`, `die`, `kill`, or `oom` (when recorded by the Engine) help reconstruct the sequence. `docker events` streams continuously until canceled, and the daemon does not retain infinite history. For long-term forensics, ship events, logs, and metrics centrally **before** containers are removed.

## 6. How Does Docker Stop a Container?

### 6.1. Normal Shutdown Flow

For a Compose service on Linux, running `docker compose stop` or `docker compose down` typically proceeds as:

1. Send the **stop signal** to the container's main process; usually `SIGTERM` by default unless configured/overridden by the image.
2. Give the app **a grace window** to stop taking new work, finish active work, close connections, and flush data.
3. If the process is still running after the timeout, Docker may send **`SIGKILL`** to force the container down.

`SIGTERM` is a **handleable stop request**. `SIGKILL` cannot normally be caught or ignored by applications, putting in-flight work at risk of truncation.

```mermaid
sequenceDiagram
    participant Op as Operator / Compose
    participant D as Docker Engine
    participant P as PID 1 / App
    Op->>D: compose stop
    D->>P: SIGTERM (stop signal)
    Note over P: Stop new work, flush/close, exit
    alt Exits within grace period
        P-->>D: Exit code from app/handler
        D-->>Op: Container stopped
    else Grace period expires
        D->>P: SIGKILL
        Note over P: No chance for further handling
        D-->>Op: Container stopped (often exit 137)
    end
```

**Do not mistake** an intentional `compose stop` for an app bug: stopping during a deployment, backup, or maintenance window can be **expected behavior**. Exit codes reveal how the process terminated, while **why stop was invoked** may require audit or deployment logs.

### 6.2. `stop_signal` and `stop_grace_period`

```yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

- `stop_signal` picks the first signal Docker sends during an Engine-managed stop. The app must actually handle that signal.
- `stop_grace_period` sets how long to wait for clean exit before Docker forces termination.
- A large `stop_grace_period` **does not** guarantee clean shutdown if the app deadlocks, ignores `TERM`, or needs even more time.
- Base wait times on real requirements: in-flight HTTP requests, message acknowledgments, transactions, log/checkpoint flushes, and closing listeners/connections.

Some Compose commands also accept their own timeout flag, e.g., `docker compose stop --timeout 10`. A CLI flag can affect that run, so timeout investigations must consider **both service config and the exact command run** plus CLI version.

### 6.3. Role of PID 1, `exec`, and `init: true`

Docker sends the stop signal to the main process. If PID 1 is a shell wrapper and the real app is a child process, the shell may fail to forward `TERM` as expected. Docker then waits out the grace period and forces `SIGKILL`, even when the app code has a solid shutdown handler.

A clean shell entrypoint:

```sh
#!/bin/sh
set -eu

# Validate config and prepare minimal resources.
# Never print secrets to logs.

exec "$@"
```

`exec "$@"` replaces the shell with the app process so it receives Docker signals directly. If a wrapper must remain, handle signal forwarding and child `wait` properly.

Compose also supports:

```yaml
services:
  api:
    image: example/api:1.0
    init: true
```

`init: true` inserts a tiny init process into the container to assist with **signal forwarding and reaping zombie processes**. It helps apps with child processes, yet does not replace application-level graceful shutdown, timeouts, or data state handling.

### 6.4. What Must Graceful Shutdown Do?

For a long-running API or worker, a shutdown routine typically includes:

1. Catch `TERM` and mark **no new requests/jobs accepted**.
2. If behind a reverse proxy or load balancer, flip readiness and coordinate traffic draining per architecture.
3. Finish or cleanly cancel active tasks within a deadline.
4. Commit/roll back transactions and acknowledge messages per system semantics.
5. Flush checkpoints/logs; close DB/broker connections and release locks.
6. Return an exit code reflecting the result before `stop_grace_period` expires.

**Never equate** "trap `TERM` and `exit 0`" with a system guaranteed to lose zero data. The lab demonstrates a checkpoint for observation, whereas real apps require idempotency, retries, transactions, and data verification.

## 7. Lab: Inspecting Exit Codes After Normal Exit, Error, `TERM`, and `KILL`

This lab uses **BusyBox** with five tiny services, requiring no published host ports or Internet access beyond pulling the image initially:

- `exit-ok`: job explicitly running `exit 0`.
- `exit-fail`: job explicitly running `exit 23`, printing a reason to stderr.
- `graceful`: long-running process catching `SIGTERM`, writing a checkpoint to a **named volume**, and calling `exit 0`.
- `forced`: long-running process sent an intentional `SIGKILL`; typically exits `137`.
- `restart-fail`: tests a bounded restart policy when the process repeatedly exits with an error.

Services use `profiles` so only the group under test runs. You **do not have to run every section** if you only want to inspect job exit codes.

### 7.1. Prerequisites

- Working Docker Engine and Docker Compose V2.
- Ability to pull `busybox:1.36`.
- Create a **new** directory `exit-reason-lab/` containing only the `compose.yaml` below.
- Use project name `exit-reason-lab` consistently so unrelated services are never stopped or killed.
- Run `docker compose kill` **only against the lab's `forced` service**. Never run it on real projects.

### 7.2. Full `compose.yaml`

```yaml
services:
  exit-ok:
    image: busybox:1.36
    profiles: ["jobs"]
    command:
      - sh
      - -c
      - |
        echo "[exit-ok] completed successfully"
        exit 0
    restart: "no"

  exit-fail:
    image: busybox:1.36
    profiles: ["jobs"]
    command:
      - sh
      - -c
      - |
        echo "[exit-fail] invalid test input; exiting 23" >&2
        exit 23
    restart: "no"

  graceful:
    image: busybox:1.36
    profiles: ["signals"]
    command:
      - sh
      - -c
      - |
        on_term() {
          echo "[graceful] received SIGTERM"
          printf 'checkpoint-saved\n' > /data/checkpoint.txt
          echo "[graceful] checkpoint written; exit 0"
          exit 0
        }
        trap on_term TERM
        echo "[graceful] started"
        while :; do
          sleep 1 &
          wait $!
        done
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    volumes:
      - checkpoints:/data

  forced:
    image: busybox:1.36
    profiles: ["signals"]
    command:
      - sh
      - -c
      - |
        echo "[forced] sleeping until killed"
        exec sleep 3600
    restart: "no"

  restart-fail:
    image: busybox:1.36
    profiles: ["restart"]
    command:
      - sh
      - -c
      - |
        echo "[restart-fail] simulated crash; exit 17"
        exit 17
    restart: "on-failure:3"

volumes:
  checkpoints:
```

**Design choices in this file:**

- `restart: "no"` **keeps exited containers around for inspection** without Engine restart policies relaunching them.
- `graceful` runs the shell as PID 1 with a `TERM` trap. The loop `sleep 1 & wait $!` lets the shell catch/trap the signal while waiting on a child per standard shell behavior; on `TERM`, the handler writes the checkpoint and exits.
- `checkpoints` is a named volume preserving the checkpoint file across container stops/recreates **as long as the volume is not deleted**.
- `forced` uses `exec sleep 3600` so `sleep` becomes the main process before we send `SIGKILL`. There is no `SIGKILL` handler.
- `restart-fail` uses `on-failure:3` to demonstrate bounded restarts after exit code 17. Exact restart cadence and completion timing can vary by Engine version; this part is optional.
- No `ports`, custom `networks`, or healthchecks are used because the lab measures **process exit reasons**, not readiness or host connectivity.

## 8. Lab A — Two Jobs: `exit 0` vs. `exit 23`

### 8.1. Start Both Jobs in Detached Mode

```bash
docker compose -p exit-reason-lab --profile jobs config --quiet

docker compose -p exit-reason-lab --profile jobs \
  up -d exit-ok exit-fail

# Include exited containers
docker compose -p exit-reason-lab --profile jobs ps -a

# Inspect timestamped logs
docker compose -p exit-reason-lab --profile jobs \
  logs --timestamps exit-ok exit-fail
```

Once both processes finish, you typically see:

```text
exit-ok     Exited (0)
exit-fail   Exited (23)
```

`exit-ok` logs "completed successfully"; `exit-fail` logs "invalid test input; exiting 23".

**Note:** `docker compose up -d` can **exit 0 because it succeeded in starting the containers**, even though `exit-fail` exits 23 right afterward. The exit code of the **Compose CLI command** does not equal the exit code of a **detached service**.

### 8.2. Verify Actual Exit Codes via `inspect`

Bash/Zsh:

```bash
ok_id="$(docker compose -p exit-reason-lab --profile jobs ps -a -q exit-ok)"
fail_id="$(docker compose -p exit-reason-lab --profile jobs ps -a -q exit-fail)"

docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$ok_id"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$fail_id"
```

Expected output:

```text
exited 0
exited 23
```

Inspect additional cause fields:

```bash
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}} finished={{.State.FinishedAt}}' "$fail_id"
```

On `exit-fail`, `OOMKilled=false` and `State.Error` is empty. That **does not mean nothing failed**: the app intentionally returned 23 and printed its reason to stderr. Here, **logs + exit code** provide the primary evidence.

### 8.3. Capturing Exit Codes in CI

To fail a pipeline when a test job fails, run a **one-off container** and capture the command's exit code directly:

```bash
# Run just the job and return its exit code to the calling shell
docker compose -p exit-reason-lab --profile jobs \
  run --rm --no-deps exit-fail

# IMMEDIATELY AFTER the command above, in bash/zsh:
status=$?
printf 'CI job exit code=%s\n' "$status"
```

Here the expected status is **23**. In PowerShell, right after `docker compose ... run`:

```powershell
$status = $LASTEXITCODE
Write-Output "CI job exit code=$status"
```

**Important:** `--rm` removes the **one-off** container after running. That works once CI captures logs/exit status, yet if you need to inspect the container to debug, **do not delete it immediately**: omit `--rm` or save evidence before cleanup. In Bash, `$?` must be captured **immediately** after the target command; running another command overwrites it. In pipelines using `set -e`, guard the status capture so the shell does not abort before recording the exit code.

When using `docker compose up --exit-code-from <service>` for finite jobs, note that it ties the lifecycle to container exit and typically stops other services once the job completes; never use it carelessly on a live stack serving requests.

## 9. Lab B — `SIGTERM` Is Handled and Checkpoint Persists

### 9.1. Start Both Signal Services

```bash
docker compose -p exit-reason-lab --profile signals \
  up -d graceful forced

docker compose -p exit-reason-lab --profile signals ps
docker compose -p exit-reason-lab --profile signals \
  logs --tail=20 graceful forced
```

Both services should show `running`. `graceful` logs `[graceful] started`.

### 9.2. Send a Clean Stop Request

```bash
# Stop ONLY the lab project's graceful service
docker compose -p exit-reason-lab --profile signals stop graceful

docker compose -p exit-reason-lab --profile signals \
  logs --timestamps --tail=30 graceful

cid="$(docker compose -p exit-reason-lab --profile signals ps -a -q graceful)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' "$cid"
```

Under normal conditions, logs show:

```text
[graceful] started
[graceful] received SIGTERM
[graceful] checkpoint written; exit 0
```

And `inspect` shows:

```text
status=exited exit=0 finished=...
```

**Why exit `0` after `SIGTERM`?** The `on_term` handler explicitly wrote the checkpoint and called `exit 0`. If an app does not trap `SIGTERM` this way, the exit code may be `143` or another code depending on shell/runtime. Either case **can correspond to a normal stop command**; never use the number alone to prove data flushed successfully.

### 9.3. Verify the Checkpoint on the Named Volume

Because `graceful` is stopped, `compose exec` cannot run inside it. Instead, run **a temporary container** mounting the lab's volume:

```bash
docker run --rm \
  --mount type=volume,source=exit-reason-lab_checkpoints,target=/data,readonly \
  busybox:1.36 cat /data/checkpoint.txt
```

Expected output:

```text
checkpoint-saved
```

`docker run --rm` creates an inspection container, mounts the volume **read-only**, and deletes the temporary container on exit. The named volume remains intact. The default volume name is typically `exit-reason-lab_checkpoints` for project `exit-reason-lab`; if using custom `name` or `external`, confirm the actual volume name via:

```bash
docker volume ls --filter label=com.docker.compose.project=exit-reason-lab
```

**Evaluation point:** Exit code 0 is what the handler reported, and the checkpoint file is evidence **data was written**. For real databases, however, a file existing does not guarantee transactions committed, fsyncs completed durably, or data can be recovered; verify using database-appropriate checks.

### 9.4. When a Handler Fails to Exit in Time

If a handler hangs or runs longer than `stop_grace_period`, Docker may send `SIGKILL` after waiting. The exit code can then become 137 and the checkpoint may be missing or partially written.

The proper fix is not simply setting an enormous timeout: identify where shutdown stalled, check whether the deadline fits actual requests/transactions, and ensure bounded shutdown/drain/retry logic.

## 10. Lab C — Explicit `SIGKILL` and Exit `137`

**Operational warning:** `docker compose kill` sends a termination signal directly. Run it only against service `forced` in **lab project `exit-reason-lab`**, never substituting a production database or application.

```bash
# Confirm the right project and service are running
docker compose -p exit-reason-lab --profile signals ps

# Send SIGKILL directly to the lab's forced service
docker compose -p exit-reason-lab --profile signals \
  kill -s SIGKILL forced

# Check exit code and OOM flag
cid="$(docker compose -p exit-reason-lab --profile signals ps -a -q forced)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' "$cid"

docker compose -p exit-reason-lab --profile signals \
  logs --timestamps --tail=20 forced
```

Expected output:

```text
status=exited exit=137 oom=false
```

**This is an important counterexample:** The container exited 137 **not from OOM**, because we sent `SIGKILL` explicitly. `.State.OOMKilled=false` matches the event. Seeing `137` and immediately proposing more RAM would miss the real cause.

`SIGKILL` gives the process zero chance to run handlers to write checkpoints or finish transactions. In production, forced kills risk losing active progress and require crash recovery, idempotency, and data checks.

### Comparing Both Terminations

| Observation | `graceful` Receives `TERM` | `forced` Receives `KILL` |
| --- | --- | --- |
| Signal | `SIGTERM` per stop signal | `SIGKILL` sent by operator |
| Chance to run handler? | Yes, if PID 1 handles it properly | No |
| Final logs in lab | Logs `TERM` received and checkpoint written | May show only startup log |
| Expected exit code | `0` explicitly returned by handler | `137` per signal convention |
| `OOMKilled` | Usually `false` | **`false` in manual kill lab** |
| Checkpoint data | Written to named volume if handler succeeds | No checkpoint mechanism on `forced` |
| Conclusion | Intentional shutdown with evidence handler ran | Forced termination; do not infer OOM |

## 11. Lab D — Restart Policies and Multi-Exit History

This part is **optional** to observe how the Engine handles a process repeatedly exiting non-zero. Service `restart-fail` defines:

```yaml
restart: "on-failure:3"
```

When the container finishes with `exit 17`, Docker can restart it per policy until hitting the retry limit. While running, `RestartCount` may be climbing. Wait for retries to conclude, then check state:

```bash
docker compose -p exit-reason-lab --profile restart \
  up -d restart-fail

docker compose -p exit-reason-lab --profile restart ps -a
docker compose -p exit-reason-lab --profile restart \
  logs --timestamps --tail=50 restart-fail

cid="$(docker compose -p exit-reason-lab --profile restart ps -a -q restart-fail)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' "$cid"
```

**Key takeaways:**

- `RestartCount` reveals that the current container was restarted automatically.
- `.State.ExitCode` and `FinishedAt` reflect the most recent recorded run, **not a full table of historical exit codes**.
- `docker compose logs` on the same container can show repeated `[restart-fail] simulated crash; exit 17` entries, revealing crash loops.
- Do not predict final restart counts prematurely if observing too early while Engine/Compose is still applying the policy.
- When Compose **recreates** a container, the container ID changes and the new container's `RestartCount`/state do not carry the old container's history.

Another policy:

```yaml
restart: unless-stopped
```

serves long-running services that should restart after certain exits, yet **never fixes misconfigurations causing continuous crashes**. For finite jobs, pick policies deliberately; using `always` on an `exit 0` job can create an endless job-execution loop.

### 11.1. `unhealthy` Differs from a Crash Loop

Suppose a service's PID 1 stays alive while its healthcheck fails:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 5s
      retries: 2
```

The container can sit in `running (unhealthy)` while `RestartCount` **does not increment**. Code `1` in `.State.Health.Log[*].ExitCode` is the **probe's** exit code, not the application's `.State.ExitCode`.

Standard Docker restart policies **do not automatically restart a container solely for being unhealthy** while its main process remains alive. Never try to "fix" a crash loop by bumping healthcheck retries; treat the two failure classes separately.

## 12. Commands That Easily Destroy Evidence

| Operation | Primary Effect | Impact on Diagnostic Evidence |
| --- | --- | --- |
| `docker compose ps -a` | Lists both running and stopped containers | Preserves containers |
| `docker compose logs` | Reads service logs | Generally preserves containers |
| `docker inspect <id>` | Reads container state/metadata | Preserves containers |
| `docker compose stop` | Requests stop and waits for graceful window | Leaves container around to inspect |
| `docker compose restart` | Restarts existing container | Overwrites current run state; save evidence first |
| `docker compose up -d` | Converges services to Compose model | Can **recreate** containers when image/config changes |
| `docker compose down` | Stops and **removes** project containers/networks | Loses ability to inspect old containers |
| `docker compose rm` | Removes stopped containers | Loses removed containers' state |
| `docker compose run --rm` | Runs one-off container and deletes on exit | Must capture exit code/logs before removal |
| `docker compose kill` | Sends signal, usually `SIGKILL` by default | Can truncate data writes and logs |
| `down --volumes` | Also removes volumes within command scope | Can **delete persistent data**; never run just to "grab exit codes" |

When investigating **why a container just died**, follow this order:

1. Capture `ps -a`, note IDs, and `inspect .State`.
2. Save timestamped application logs and relevant events while available.
3. Review config/image/datasources/health and resource metrics at that timestamp.
4. Only afterward decide on `restart`, `up`, rollback, code fix, migration, or cleanup.

In CI, automatically archive logs and `inspect` output as artifacts on job failures. Those artifacts can expose endpoints, host paths, or secrets; restrict access and retention accordingly.

## 13. Real-World Scenarios: API, Database, Test Runner, and Shutdown

### 13.1. API Exits `1` Because a Dependency Was Not Ready

An API reads `DATABASE_HOST=db`, attempts to connect the instant container `db` enters `running`, and exits `1`. This is likely a startup race, not Docker "stopping" the API.

In Compose:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: training_value_only
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/private-api:1.0  # Illustrative; not a provided image
    environment:
      DATABASE_HOST: db
    depends_on:
      db:
        condition: service_healthy

volumes:
  db_data:
```

`condition: service_healthy` waits for DB healthchecks at startup, but does not replace retries/timeouts if the DB drops later. `pg_isready` does not guarantee schema migrations finished; if the API needs new tables, a migration job must exit `0` before the API starts.

The password in the YAML above is a **dummy training value**; never use it in production. Use proper runtime secrets and keep real credentials out of images, Git, and logs.

### 13.2. A Test Job Exiting Is Expected

A `test` service might look like:

```yaml
services:
  test:
    image: busybox:1.36
    command: ["sh", "-c", "echo 'tests passed'; exit 0"]
    restart: "no"
```

If CI runs `docker compose run --rm test`, the job returning `0` and exiting is normal. However, if CI only runs `docker compose up -d` and treats "containers created cleanly" as a test pass, it can miss a test job exiting `23` or another failure code.

In CI workflows:

- Use unique project names, such as `-p ci-4821`, to prevent cross-job container/network collisions.
- Wait for dependent services to be ready; do not stop at container started.
- Run tests in a way that captures **the service's real exit code**.
- Save logs/inspect output on failure before cleaning up.
- Put cleanup in a `finally/always` step without letting cleanup exit codes mask test status.

### 13.3. Database Hit by `SIGKILL` While Volume Survives

When a database container is forcibly terminated, its named volume normally survives container deletion or recreation unless deleted explicitly. Still:

- The volume surviving **does not prove** the last transaction committed or the filesystem is consistent.
- Databases rely on their own WAL/journal/recovery; inspect recovery logs and run engine-specific verification.
- Never run `down --volumes` to "clear errors" in production.
- Before upgrading images or schemas, have tested backups/restores and migration/rollback plans.

When investigating exit `137` on a database, retain **exit code, `OOMKilled`, events/logs, memory limits, and volume state**; never extrapolate from the number alone.

## 14. Diagnostic Table for Unexpected Container Exits

| Symptom | Possibilities to Check | Next Action |
| --- | --- | --- |
| `Exited (0)` yet web app is down | PID 1 exited cleanly even though service should stay up | Check `command`, `ENTRYPOINT`, wrappers, and service purpose |
| `Exited (1)`, empty `State.Error` | Error reported by the application itself | Read `logs`, env vars, secrets, networking, schema |
| `Exited (23)` in lab | App intentionally called `exit 23` | Read logs to identify the app's exit reason |
| `Exited (126)` or `(127)` | Binary unexecutable or missing in shell | Check image, command, PATH, permissions, and entrypoint |
| `Exited (137)`, `OOMKilled=true` | Evidence-backed OOM kill | Check memory limit, metrics, workload, daemon/kernel logs |
| `Exited (137)`, `OOMKilled=false` | Manual `SIGKILL`, post-`TERM` timeout, or external actor | Inspect timeline, stop/kill events, audit logs |
| `Exited (143)` after deploy | Likely `SIGTERM` from intentional stop | Check stop signal, handlers, log flush, and data |
| `running (unhealthy)` | Probe failed while PID 1 stayed alive | Inspect `.State.Health.Log`; do not assume restart policy fires |
| Container stuck `restarting` | Restart policy and repeated app exits | Inspect `RestartCount`, per-run logs, fix underlying crash |
| `up` failed with no container ID | Runtime creation or startup failure | Save Compose/Engine stderr; check image/mounts |
| Checkpoint file missing after stop | Handler never ran, wrong mount path, or early `SIGKILL` | Check PID 1, `stop_grace_period`, logs, and volume |
| Cannot inspect old container after `down` | Container was removed | Collect evidence before cleanup; centralize logs/metrics |
| CI reports pass despite non-zero test job | Checked only `up -d` or wrong command's exit code | Use `run --rm`/`--exit-code-from` and preserve exit code |
| `RestartCount` is 0 despite prior crashes | Container was **recreated** with a new ID | Correlate container IDs, events, and orchestration history |
| Exit 0 after `SIGTERM` yet business data lost | Handler returned 0 without durable flush/transaction | Check checkpoints, commits, acks, recovery, and stop tests |

### Controlled Investigation Command Set

```bash
# 1. List services/containers, including exited ones
docker compose -p exit-reason-lab ps -a

# 2. Main process logs
docker compose -p exit-reason-lab logs --timestamps --tail=100

# 3. Inspect specific container (e.g., exit-fail)
cid="$(docker compose -p exit-reason-lab ps -a -q exit-fail)"
docker inspect --format '{{json .State}}' "$cid"
docker inspect --format 'restarts={{.RestartCount}}' "$cid"

# 4. Effective Compose config; handle carefully since it may display secrets
docker compose -p exit-reason-lab config

# 5. Check Engine/Compose versions and context when needed
docker compose version
docker context show
```

**Scope reminder:** `docker compose config` prints the interpolated YAML model; it does not prove the app consumed the values properly. `docker inspect .State` records container state, not a complete crash history or who sent a signal. Reliable diagnosis cross-checks multiple sources and preserves timestamps.

## 15. Clean Up the Lab and Protect Named Volumes

After capturing logs, `inspect` output, and checkpoint verification, stop and remove **only the lab project's containers and networks**:

```bash
docker compose -p exit-reason-lab \
  --profile jobs --profile signals --profile restart down
```

This keeps the `checkpoints` named volume by default. Consequently, the checkpoint written during the lab can stay in Docker's volume store even after `graceful` is removed.

List remaining project volumes:

```bash
docker volume ls --filter label=com.docker.compose.project=exit-reason-lab
```

**Only after confirming all data belongs to the lab and may be discarded** should you intentionally run `docker compose down --volumes` on that exact project/profile, or remove a verified named volume individually. Deleting a volume destroys persisted checkpoints and **cannot be undone merely by starting the container again**.

Never run overly broad cleanup commands or commands referencing potentially empty project-name variables. In real environments, keeping database volumes across restarts/redeploys is completely separate from wiping data.

## 16. Self-Check Exercises

### Question 1. Exit `0` on a Web Server

An HTTP service meant to stay up shows `Exited (0)` in `docker compose ps -a`. Can you conclude the app is healthy and needs no investigation?

**Answer:** No. Code `0` merely reports conventional exit success from the main process. For an always-on service, exiting at all is abnormal; inspect `command`, `entrypoint`, PID 1, logs, and any administrative commands issued.

### Question 2. Does Exit `137` Always Mean OOM?

`inspect` returns:

```text
Status=exited
ExitCode=137
OOMKilled=false
```

**Answer:** No. Code `137` commonly stems from `SIGKILL`, which can come from `docker compose kill -s SIGKILL`, an expired stop grace period, or another actor. `OOMKilled=false` makes Docker-detected OOM unlikely; check events, logs, and operational history.

### Question 3. Must `SIGTERM` Always Yield `143`?

A shell traps `TERM`, writes a checkpoint, and calls `exit 0`. The container receives `SIGTERM` from `docker compose stop`. What is the expected exit code?

**Answer:** `0` if the handler completes and explicitly exits `0`. `143` is the common convention when a process is terminated by `SIGTERM`, not mandatory when the app handles the signal and returns another code.

### Question 4. Empty `State.Error` Yet App Errored

A container exits `1`; `.State.Error` is empty. Does that mean there was no real error?

**Answer:** No. Docker Engine may have created and started the container cleanly while the application itself failed. Read `docker compose logs` and check runtime configuration/dependencies; `State.Error` is not an application stack trace.

### Question 5. Health Probe vs. Main Process Exit

A container has `.State.Status=running`, `.State.Health.Status=unhealthy`; the health log shows `ExitCode=1`. Has the main process exited with code `1`?

**Answer:** No. Code `1` in `Health.Log` belongs to the probe command; `running` means PID 1 is still alive. Wait until the main process stops before reading `.State.ExitCode` as the container's final exit status.

### Question 6. Shell Wrapper Masking Failure Codes

A script runs a binary returning `23`, then runs `echo done` and exits without an explicit `exit`. What can the container's exit code be?

**Answer:** It can be `0` if the final `echo` succeeds, depending on the script's error settings. Use `exec` when running a single program, or capture the failure code and `exit` with it after cleanup.

### Question 7. CI Jobs in Detached Mode

`docker compose up -d test` returns exit status 0 to the CLI; shortly after, container `test` shows `Exited (17)`. Should CI report pass?

**Answer:** No. The exit code of the command launching detached containers does not replace the job's exit code. Use `run --rm test` to capture the exit code directly, `up --exit-code-from test` where appropriate, or inspect the finished job.

### Question 8. `RestartCount` Equals `0` After Deployment

Logs show an old container crashed repeatedly. After `up -d` deploys a new image, `inspect` on the current container shows `RestartCount=0`. Can you claim the service never crashed?

**Answer:** No. Compose likely recreated the container with a new ID; `RestartCount` applies only to the current container instance. Long-term tracking requires preserving historical IDs, events, logs, and metrics.

### Question 9. Grace Periods and Database Data

A database receives `SIGKILL` after shutdown times out. Its named volume still exists. Does that guarantee the last transaction is safe?

**Answer:** No. Volume survival does not prove data was flushed or committed consistently. Rely on DB transactions/WAL/recovery, verified backups/restores, and tested graceful shutdown.

### Question 10. Which Commands Preserve Evidence?

You spot `Exited (1)` and are about to run `docker compose down`. List three steps to take first.

**Answer:** Run `ps -a` to grab the container ID; `docker inspect` to read `State.ExitCode`/`OOMKilled`/`Error`/timestamps/`RestartCount`; save `docker compose logs --timestamps` (and events if needed). Only afterward clean up or redeploy.

## 17. Checklist Before Concluding Why a Container Exited

- [ ] I verified the exact **Compose project**, service, container ID, `-f` files, env source, and Docker context.
- [ ] I distinguished a **finite job** from a **long-running service**.
- [ ] I checked `.State.Status` and interpret `.State.ExitCode` as final only once the process has exited.
- [ ] I did not confuse healthcheck `.State.Health.Log.ExitCode` with PID 1's exit code.
- [ ] I checked `.State.OOMKilled` before calling exit `137` an OOM kill.
- [ ] I inspected `State.Error` and still read application logs when it was empty.
- [ ] I correlated `StartedAt` and `FinishedAt` with logs, deployments, and Docker events.
- [ ] I checked `RestartCount`, restart policy, and whether the container was recreated.
- [ ] I know `SIGTERM` gives a shutdown opportunity while `SIGKILL` cannot be caught by handlers to flush.
- [ ] I verified whether entrypoint/PID 1 receives or forwards signals properly; considered `exec` or `init: true`.
- [ ] I sized `stop_grace_period` to real drain/flush/transaction needs rather than choosing random timeouts.
- [ ] I do not treat exit `0` after `TERM` as proof that data is durably persisted.
- [ ] I do not assume `restart: unless-stopped` fixes unhealthy apps automatically.
- [ ] I capture **the test job's** real exit code in CI rather than `up -d`'s exit code.
- [ ] I collect logs/`inspect` before `down`, `rm`, `run --rm`, or recreate destroys the old container.
- [ ] I protect secrets from logs, `config`, `inspect`, and healthcheck output.
- [ ] I maintain backup, migration, recovery, and volume verification workflows before destructive changes.

**Takeaway:** To find out why a container exited in Docker Compose, **never read `Exited (N)` in isolation**. Inspect **`State.ExitCode`, `OOMKilled`, `Error`, `StartedAt`, `FinishedAt`, and `RestartCount`**, then cross-reference **logs + events + stop/kill/deploy context**. `137` can be `SIGKILL` without OOM; `0` can be abnormal for a long-running service; `143` can reflect a normal stop. Safe shutdown requires the application to handle signals at the right PID 1, receive enough time to finish work, and verify data—not merely adding a restart policy.
