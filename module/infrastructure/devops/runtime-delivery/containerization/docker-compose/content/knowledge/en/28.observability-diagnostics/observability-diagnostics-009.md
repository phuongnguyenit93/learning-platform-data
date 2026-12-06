# Investigating Crash Loops, Exit Codes, and Out-of-Memory Containers

## 1. Scenario: Containers Restarting Continuously, Disappearing, or Being Killed Unexpectedly

A Docker Compose stack with an API, gateway, PostgreSQL, Redis, and worker is serving traffic normally. After an image update, an API container starts showing `Restarting` with only a few lines of logs before vanishing; another time, a worker suddenly shows `Exited (137)`. Someone immediately concludes "Docker is out of RAM" and raises the memory limit, yet the incident repeats.

These phenomena **are not synonymous**:

- **Crash:** the main process inside the container terminates abnormally—due to an exception, config error, signal, or native code fault.
- **Crash loop / restart loop:** the process dies repeatedly and is recreated/restarted by a **restart policy** or orchestrator.
- **Exit code:** the recorded termination code of the process/container, narrowing down hypotheses yet usually **insufficient on its own to prove the root cause**.
- **Out of memory (OOM):** the process/container hits memory exhaustion. The Linux kernel/cgroup may kill the process, or the program itself may raise `MemoryError`/allocation failure and exit.
- **Unhealthy:** the healthcheck fails enough times while the container **may still be running**; Docker Engine does not restart containers by default merely for being unhealthy.

To investigate properly, operators must combine **state**, **exit code**, **restart count**, **application logs**, **healthchecks**, **resource limits**, and **Engine events**.

This lesson belongs to the **Observability and Diagnostics** chapter in the **DEVOPS_DOCKER_COMPOSE** module. After completing it, you will have a low-impact workflow to diagnose crash loops in multi-container stacks, distinguish OOM-driven exit `137` from deliberate `SIGKILL`, and practice controlled fault scenarios using Docker Compose.

> **Key takeaway:** **Exit 137 does not prove OOM by itself.** Cross-check `.State.OOMKilled`, `docker events`, `HostConfig.Memory`, and the surrounding context before drawing conclusions.

## 2. Evidence Chain to Collect Before Fixing

```mermaid
flowchart TD
    S["Symptom: API 502 / container Restarting / Exited"]
    C["Right Docker Engine and Compose project?"]
    PS["docker compose ps -a<br/>status + exit"]
    INS["docker inspect container<br/>State / RestartCount / HostConfig"]
    LOG["docker compose logs<br/>timestamps and service"]
    EVENTS["docker events<br/>die / restart / oom / kill"]
    DEC{"Classify evidence"}
    APP["App / config / permission error"]
    MEM["Cgroup/host OOM or allocation failure"]
    SIG["Stop / kill / signal / rollout"]
    HEALTH["Unhealthy while process stays alive"]
    FIX["Fix root cause<br/>re-verify and protect data"]
    S --> C --> PS --> INS
    INS --> LOG --> EVENTS --> DEC
    DEC --> APP --> FIX
    DEC --> MEM --> FIX
    DEC --> SIG --> FIX
    DEC --> HEALTH --> FIX
```

In practice, you do not need to run every command once decisive evidence is found. However, **never start by deleting containers, deleting volumes, or recreating everything**: those actions erase logs and state from the old container generation, destroying key facts.

### 2.1. Confirm Where You Are Operating

From the directory holding `compose.yaml`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

- `docker compose version`: Compose CLI version.
- `docker context show` and `docker info`: the Engine the CLI currently talks to.
- `docker compose config --quiet`: validates the YAML model, **not** runtime or memory.
- `docker compose ps -a`: shows **exited containers as well**; default `ps` omits crashed services.
- Project name depends on `-p`, `COMPOSE_PROJECT_NAME`, top-level `name`, and precedence rules; confirm the exact project under investigation.

If the stack uses an explicit project name, pass it **consistently** in every command:

```bash
docker compose -p checkout-test ps -a
docker compose -p checkout-test logs --tail=50 api
```

`checkout-test` is an example name. Using the wrong context or project can leave you inspecting a healthy stack while the incident happens on a different Engine.

### 2.2. Do Not Let a Restart Policy Hide the Failure

A container with `restart: always` or `unless-stopped` can restart so quickly that a single `docker compose ps` snapshot shows `Up 2 seconds`, misleading you into thinking things are fine.

Instead inspect:

```bash
docker compose ps -a
docker compose ps --all --format json
docker compose logs --since=10m --tail=100 --timestamps api
```

`ps --format json` shows `State`, `Health`, `ExitCode` alongside container/project/service fields on supporting Compose versions. **`ExitCode` shown on a running container may be stale or default**, so do not read it as an ongoing crash code; combine it with current status and `StartedAt`/`FinishedAt` timestamps.

## 3. Exit Codes: Read as Signals, Not Final Diagnoses

### 3.1. Where Do Exit Codes Come From?

A container normally exits when **PID 1 (the main process)** terminates. Docker Engine records the exit status in `.State.ExitCode`. It can come from:

- The program explicitly calling `exit(N)` or `sys.exit(N)`.
- An unhandled exception causing the runtime to exit non-zero.
- A shell wrapper returning the last command's status or a chosen code.
- The process being terminated by a signal.
- A start/exec/config failure preventing the intended program from launching.

On Unix/Linux, shells conventionally represent signal termination as **128 + signal number**. This is a **common convention**, not ironclad proof that signal was delivered; a program can also explicitly call `exit(137)`.

### 3.2. Common Interpretation Table

| Exit Code | Common Hypothesis | Additional Evidence to Verify |
|---|---|---|
| `0` | Clean completion, especially for one-off jobs | Is the service supposed to be finite? A web server exiting 0 can still be an operational bug |
| `1` | General application error | Exceptions, missing config, permissions, connections, startup failures |
| `2` | Syntax/argument misuse per program convention | Help/logs/entrypoint of the specific image |
| `42` | **Custom** application-defined code; used in the lab | Read program source and logs prior to exit |
| `126` | Command exists yet cannot be executed in shell context | File permissions, shebang, image architecture, path/entrypoint |
| `127` | Command not found in shell | Wrong executable, `PATH`, missing package in image, mount masking binary |
| `130` | Often associated with `SIGINT` (2) | Was Ctrl+C or an interrupt signal sent? |
| `137` | Often associated with `SIGKILL` (9) | **`OOMKilled` true/false**, `docker events`, stop timeout, manual kill, host OOM |
| `139` | Often associated with `SIGSEGV` (11) | Native library/driver, core dump policy, runtime logs, host architecture |
| `143` | Often associated with `SIGTERM` (15) | Compose stop/down/recreate, deployment, process graceful shutdown |

**Watch out for 125/126/127:** some of these codes can come from **`docker run`/launcher CLI errors** rather than `.State.ExitCode` of a started container. Always distinguish **CLI startup errors** from **a created container whose process exited**.

### 3.3. Why 137 Must Not Be Equated with OOM

```mermaid
flowchart TD
    E["Container Exited (137)"]
    K["Main process may have received SIGKILL"]
    O{"Inspect .State.OOMKilled?"}
    Y["True: Docker recorded OOM kill<br/>check cgroup, memory, events"]
    N["False: insufficient proof of container OOM<br/>check kill / stop timeout / host"]
    H["Cross-check events, logs,<br/>timestamps, resource limits"]
    E --> K --> O
    O -->|"true"| Y --> H
    O -->|"false"| N --> H
```

Causes that can produce exit `137`:

1. **Container OOM-killed** for exceeding its cgroup hard memory limit.
2. An operator ran `docker kill -s SIGKILL` or `docker compose kill -s SIGKILL`.
3. `docker compose stop` sent `SIGTERM`, the process failed to exit within `stop_grace_period`, and Docker followed up with `SIGKILL`.
4. The container was killed during a daemon/host failure or by another management tool.
5. The app intentionally exited with `137` without any signal; rarer, yet completely possible.

Therefore, **a single `Exited (137)` line does not prove "out of RAM."** Inspecting `.State.OOMKilled` and `oom` events raises confidence; for host OOMs or multi-process containers, kernel/cgroup context is still needed.

### 3.4. Exit 143 Does Not Automatically Mean an App Bug

When Compose stops a container, by default it sends `SIGTERM` and waits for the process to handle it. A process terminated by that signal may record exit `143`; if the app catches the signal and shuts down cleanly, it can exit `0` or another chosen code.

If `FinishedAt` aligns with a deployment, `docker compose down`, or an admin stop, check **lifecycle events** before labeling it a crash. Code 143 after a graceful stop can be completely normal.

## 4. Reading Accurate State via `docker inspect`

### 4.1. Fields Worth Inspecting

| Field | Contents | How to Interpret |
|---|---|---|
| `.State.Status` | `created`, `running`, `restarting`, `exited`, ... | Current status |
| `.State.Running` | Is the container process currently running? | Says nothing about API health |
| `.State.Restarting` | Is the container currently restarting? | Likely inside a restart loop |
| `.State.ExitCode` | Most recent exit code | Interpret only alongside timestamps and history |
| `.State.OOMKilled` | Whether Engine recorded a process OOM kill in that run | **OOM evidence**, not a substitute for root-cause analysis |
| `.State.StartedAt` | Most recent start timestamp | Measures uptime between crashes |
| `.State.FinishedAt` | Most recent exit timestamp | Align with logs and events |
| `.State.Error` | Runtime/Engine error string if any | Often empty even when the app exited 1 |
| `.RestartCount` | Number of Engine-recorded restarts for this container | Gauges restart loop; not a permanent service-wide metric |
| `.HostConfig.RestartPolicy` | Actual container restart policy | Compare against current YAML |
| `.HostConfig.Memory` | Hard memory limit in bytes; 0 usually means no cgroup cap set via this field | Compare against app demand and host capacity |
| `.HostConfig.MemorySwap` | Combined memory+swap limit if set | Understand Engine swap/cgroup semantics |
| `.State.Health` | Healthcheck results when configured | Separates unhealthy from exited/OOM |

### 4.2. Retrieve IDs Including Exited Containers

On Bash/Zsh:

```bash
id="$(docker compose ps -a -q api)"

# Only run inspect if id is non-empty.
docker inspect "$id" --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}}'
```

If the container has not been created or was removed, `id` is empty; do not pass an empty ID to `docker inspect`. Check `docker compose up` output and `ps -a` first.

On PowerShell:

```powershell
$id = docker compose ps -a -q api
if ($id) {
    docker inspect $id --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}}'
}
```

### 4.3. Inspect Timestamps and Runtime Errors

```bash
docker inspect "$id" --format \
  'Started={{.State.StartedAt}} Finished={{.State.FinishedAt}} Error={{json .State.Error}}'
docker inspect "$id" --format \
  'RestartPolicy={{json .HostConfig.RestartPolicy}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}'
```

Cross-check with:

```bash
docker compose logs --since=15m --tail=200 --timestamps api
docker compose ps -a
```

**Do not treat `RestartCount` as an all-time counter for the service.** When a container is recreated or removed, the new container gets a fresh ID and zeroed counter. Long-term restart tracking requires monitoring/events/collectors with retention.

### 4.4. Container State Is a "Snapshot" at Read Time

With `restart: always`, between crashes a container may read `running`. `.State.ExitCode` or `.State.OOMKilled` can reflect the previous run or reset depending on version/runtime and restart timing.

To avoid losing facts:

1. Record container ID, `StartedAt`, `FinishedAt`, and query timestamp.
2. Capture `RestartCount` and logs within the failure window.
3. Cross-check `docker events` if events are still retained.
4. Avoid recreating before gathering necessary diagnostics.
5. For suspected OOM inside a fast restart loop, rely on external telemetry or cgroup monitoring outside the container.

## 5. Crash Loops and Restart Policies

### 5.1. Restart Policies Control the "Loop"

```yaml
services:
  api:
    image: your-api-image:approved
    restart: unless-stopped
```

Main Compose choices:

| `restart` | Basic Behavior | Warning |
|---|---|---|
| `"no"` | No automatic restart on process exit | Best for one-off migration/test jobs where exit code must stay visible |
| `on-failure` | Restarts on non-zero exit | Can loop infinitely if config is missing |
| `"on-failure:3"` | Caps failure restart retries per Engine | Useful for experiments and bounded scope |
| `always` | Restarts on both clean and error exits per Engine policy | Unsuitable for finite jobs |
| `unless-stopped` | Like `always`, respecting explicit manual stops per Engine rules | Fits certain long-running services; does not replace monitoring |

**Crucial detail from Docker Docs:** a restart policy takes effect only after a container **starts successfully** (Docker describes running for at least roughly 10 seconds before the daemon begins monitoring restarts). Consequently, an app dying immediately can behave differently from an app running 12 seconds before exiting. The lab waits ~12 seconds so restart policy behavior appears clearly.

Service-level `restart` in Compose **differs from** `depends_on.<dependency>.restart: true`. The latter applies to explicit Compose operations on dependencies, not an auto-restart trigger when a dependency goes unhealthy.

### 5.2. Healthcheck `unhealthy` Does Not Trigger Restart Policies

```yaml
services:
  api:
    image: python:3.12-alpine
    restart: on-failure
    healthcheck:
      test: ["CMD", "python", "-c", "raise SystemExit(1)"]
      interval: 5s
      retries: 2
```

This is an **illustrative unhealthy example**, not for real applications. The healthcheck continuously exits `1`, yet the service's main process stays alive. Docker marks the container `unhealthy` after enough failures; `restart: on-failure` **does not** restart it merely because the probe exited non-zero.

Distinguish:

- **Healthcheck exit code**: output of a side command checking health.
- **PID 1 / container exit code**: termination status of the main process.
- **Restart policy**: normally reacts to main container/process exits per Engine rules.

**Never** diagnose `Up (unhealthy)` with `RestartCount=0` and a live PID 1 as a crash loop.

### 5.3. Fix the Root Cause, Not Just Retry Counts

If the API crashes from a bad `DB_HOST`, unreadable secret, missing binary, or unrun migration, raising `on-failure:3` to `always` just makes it crash faster and floods logs.

Proper workflow:

1. Preserve current logs and state.
2. Inspect errors immediately **before each exit**.
3. Verify image/tag/digest, `command`/`entrypoint`, environment, secrets/mounts, networks, and DB readiness.
4. Fix the root cause or execute a planned release rollback.
5. Verify runtime, readiness, and business endpoints—not just `Up`.

## 6. Out of Memory: Container OOM vs. Host OOM vs. App `MemoryError`

### 6.1. Memory in Docker Has Multiple Boundaries

```mermaid
flowchart TD
    Host["Docker host / VM<br/>RAM + swap limits"]
    CG["Container cgroup<br/>memory.max / swap settings"]
    P["Application process<br/>heap + stack + native + buffers"]
    A["App allocation failure<br/>MemoryError / allocation error"]
    K["Kernel OOM killer<br/>may send SIGKILL"]
    Host --> CG --> P
    P --> A
    P --> K
```

Distinguish at least three scenarios:

1. **Container cgroup OOM:** the container exceeds its configured hard memory limit; the kernel kills a process inside the cgroup. Docker usually records OOM state/events.
2. **Host OOM:** the whole host/VM experiences severe memory pressure; the kernel can kill any process. A container may be killed regardless of whether its own config set a cap.
3. **Application allocation failure:** the runtime throws `MemoryError`, `OutOfMemoryError`, `ENOMEM`, or allocation failure; the program exits non-zero itself **without `SIGKILL`**. Here `OOMKilled` can be `false`.

With Docker Desktop, the VM/WSL RAM allocation is another resource boundary. Never assume free RAM on the host laptop means a container cannot OOM inside its cgroup or VM.

### 6.2. `mem_limit` and `mem_reservation` Are Not the Same

```yaml
services:
  api:
    image: your-api-image:approved
    mem_limit: 256m
    mem_reservation: 128m
```

- `mem_limit`: **hard memory limit** enforced by Docker Engine via Linux cgroups. Exceeding it risks an OOM kill.
- `mem_reservation`: **soft memory reservation/target** under host/Engine mechanics; does not prevent the container from exceeding that amount.
- `deploy.resources.limits.memory` can be used under the Compose Deploy Specification, yet if declared alongside `mem_limit`, keep them **consistent** without conflicting values.
- Limits apply **per container**, not to the whole service group. Scaling API from one to three multiplies processes and total memory demand.

Raising `mem_limit` without measuring app usage can merely hide a memory leak or push memory exhaustion onto the Docker host.

### 6.3. Swap Can Alter OOM Experiments

Docker Engine uses `memswap_limit` in Compose where supported. Under Docker Engine conventions, positive `memory+swap` values represent **total** allowed RAM + swap. Setting `mem_limit: 64m` and `memswap_limit: 64m` **denies the container extra swap space** beyond its RAM cap, where runtime supports it.

Never take a single test on Docker Desktop/WSL/Linux with one cgroup setup as universal swap behavior across all environments. Verify:

```bash
docker info
docker inspect "$id" --format \
  'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}'
```

If Docker warns that the kernel lacks memory/swap limit support or the runtime refuses to set limits, **stop OOM testing** on that environment. Never run unbounded memory stress tests just to force an exit 137.

### 6.4. OOM Signals in Docker Engine

More reliable indicators than bare code 137:

- `docker inspect`: `.State.OOMKilled` equals `true` in applicable scenarios.
- `docker events`: `oom`/`die`/`kill` events matching container ID and time window, **if still retained**.
- Actual enforced `.HostConfig.Memory` and `.HostConfig.MemorySwap`.
- `docker stats`/`docker compose stats` prior to the incident showing rising usage, though it is a **snapshot/stream** without automatic historical peaks.
- Kernel/OOM logs on the **exact Docker host** within authorized observability access.
- Retention-backed metrics (Prometheus/cAdvisor/Engine metrics/monitoring) if configured by your organization.

Combining sources separates **too-low container limits**, **process leaks/allocation spikes**, **host RAM exhaustion**, and **legitimate cache growth under load**.

### 6.5. What Never to Do When Suspecting OOM

- Never set `oom_kill_disable: true` to "stop crashes"; it can hang or destabilize the entire host under memory exhaustion. Docker Docs strongly advise against disabling the OOM killer carelessly.
- Never tune `oom_score_adj` ultra-low to spare one container while pushing kill risk onto critical system processes.
- Never set memory limits exceeding host capacity.
- Never disable swap/memory guardrails on a shared machine just for a demo.
- Never delete named volumes/databases or rebuild the whole stack before determining the cause.

## 7. Tracing State Sequences, Logs, and Events Correctly

### 7.1. Logs Right Before Process Exit

```bash
docker compose logs --since=15m --tail=150 --timestamps api
docker compose logs --since=15m --tail=150 --timestamps api db cache
```

Start only with the crashing service. Expand to dependencies if app logs show DB or cache failures.

**Note:** a process killed by `SIGKILL`/OOM killer **gets no chance** to run cleanup or log "I am OOM." Silence before exit 137 neither proves out-of-RAM nor disproves OOM.

Depending on runtime (Python/Node/JVM/native):

- Python `MemoryError` may print a traceback if enough resources remain to write it.
- JVM may log `OutOfMemoryError` or dump per flags; a cgroup OOM can still kill the process before the JVM writes anything.
- Native processes can hit `SIGSEGV` (139), requiring core-dump/binary/library inspection.
- Config/permission bugs often appear in the **very first startup lines**, so reading only the last 5 lines can miss the cause.

### 7.2. Docker Events from the Current Engine

Docker Engine emits container lifecycle events including `create`, `start`, `die`, `restart`, `kill`, `oom`, and `health_status`.

Track by container ID:

```bash
id="$(docker compose ps -a -q api)"

docker events --since 10m \
  --filter "type=container" \
  --filter "container=$id"
```

This keeps streaming new events; press `Ctrl+C` when done. Filter OOM specifically:

```bash
docker events --since 10m \
  --filter "type=container" \
  --filter "container=$id" \
  --filter "event=oom"
```

**Limitation:** Docker Docs note that `docker events` returns only a bounded number of recent events (documented as the **last 256 events**), not permanent storage. Once a container is deleted or events age out of memory, retrospective queries lose that evidence.

Project-scoped equivalent in Compose:

```bash
docker compose events --json
```

`docker compose events` streams events for containers in the project, helpful when watching multi-service lifecycles together. To bound duration, check `docker compose events --help` for supported `--since`/`--until` flags. Never leave an unbounded event stream running in CI without timeouts or supervision.

### 7.3. `docker stats` to Observe Before OOM

```bash
docker compose stats --no-stream api
docker stats --no-stream
```

`docker compose stats` scopes to the project/service where supported. `docker stats --no-stream` grabs a one-shot resource snapshot for running containers on the Engine.

Watch `MEM USAGE / LIMIT`, `MEM %`, CPU, PIDS, and trends across samples. Once a container is `Exited`, `stats` **cannot reconstruct the dead process's peak usage**. You need an active collector or pre-failure metrics for peak analysis.

With multiple replicas, each container reports independently. A replica at 250 MiB of a 256 MiB limit warrants attention, though memory stats can include page cache depending on kernel/cgroup accounting; never declare a leak from a single percentage reading alone.

### 7.4. Distinguishing Process Crashes from Engine Container-Creation Errors

If the container **was never created**, was deleted, or cannot start:

```bash
docker compose ps -a
docker compose config --quiet
docker compose up -d api
```

Here `up` **can mutate state**, so run it **only after collecting existing evidence** and in an authorized environment. For non-invasive diagnostics, inspect the failed `up` error output, `ps -a`, images/mounts/ports, and Docker daemon logs.

Examples:

- `port is already allocated`: host port bind failure at creation/start, not a PID 1 OOM.
- `executable file not found`: wrong command/entrypoint, not an out-of-RAM crash.
- `permission denied` on mount/exec: inspect UID/GID/modes/capabilities, do not raise memory.
- `no space left on device`: out of disk/inodes, not memory.
- `depends_on service_healthy` unmet: API may **never have started**, so it has no API exit code yet.

## 8. Self-Contained Lab: Distinguishing Exit 42 Crash, Exit 137 OOM, Exit 137 Kill, and Unhealthy

The lab uses Docker Compose with:

- **cache**: Redis 7.4 Alpine, named volume, healthcheck.
- **api**: stable Python HTTP server reading `ready.txt`, waiting on healthy Redis at startup.
- **crash_loop**: service intentionally exiting **42** after 12 seconds, with `restart: "on-failure:2"`.
- **oom_demo**: service intentionally allocating beyond a **64 MiB** hard memory limit, no restart.
- **kill_demo**: long-sleeping process killed via **manual `SIGKILL`** to produce exit **137** without OOM.
- **unhealthy_demo**: running HTTP server whose healthcheck hits a nonexistent path → **unhealthy**, no exit.

All four fault-demo services sit under **profile `faults`** so plain `docker compose up -d` never starts them accidentally.

**Experiment safety:**

1. Run only on a **test Docker Engine**, never production or hosts shared with critical workloads.
2. **Start only one explicitly named fault service at a time**; never run `--profile faults up -d` without a target, as that launches all fault demos simultaneously.
3. Run the OOM demo only when the Engine **enforces memory limits**; the Python loop caps at 128 MiB so it cannot allocate unbounded RAM if limits are ignored.
4. The lab **does not** mount the Docker socket or host root, never uses `privileged`, and sends no destructive requests.
5. Uses `restart: "no"` for OOM/KILL/unhealthy demos and `on-failure:2` for crash to avoid infinite loops.

### 8.1. Create Directory Structure

```text
crash-diagnostics-lab/
├── compose.yaml
└── site/
    └── ready.txt
```

On Bash/Zsh:

```bash
mkdir -p site
printf 'READY\n' > site/ready.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path site
Set-Content -Path site/ready.txt -Value 'READY' -Encoding Ascii
```

Subsequent commands assume the terminal is inside `crash-diagnostics-lab` and the Docker context targets an **authorized test Engine**.

### 8.2. Complete `compose.yaml`

```yaml
name: crash-diagnostics-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /site
    volumes:
      - type: bind
        source: ./site
        target: /site
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  crash_loop:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "on-failure:2"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import sys
        import time

        print("[CRASH] pid=", os.getpid(), "start", flush=True)
        # Run >10s so Engine applies the restart policy.
        time.sleep(12)
        print("[CRASH] deliberately exit 42", flush=True)
        sys.exit(42)

  oom_demo:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "no"
    mem_limit: 64m
    memswap_limit: 64m
    command:
      - python
      - -u
      - -c
      - |
        import time

        held = []
        # Capped at 16 x 8 MiB = 128 MiB in demo code.
        # Run only when mem_limit is enforced by Engine.
        for step in range(16):
            block = bytearray(8 * 1024 * 1024)
            for offset in range(0, len(block), 4096):
                block[offset] = 1
            held.append(block)
            print(
                "[OOM_DEMO] allocated_mib=",
                8 * len(held),
                flush=True,
            )
            time.sleep(0.15)

        print("[OOM_DEMO] NO_OOM_IN_LAB", flush=True)

  kill_demo:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "no"
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("[KILL_DEMO] waiting for manual signal", flush=True)
        time.sleep(3600)

  unhealthy_demo:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "no"
    command:
      - python
      - -u
      - -m
      - http.server
      - "8001"
      - --bind
      - 127.0.0.1
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/missing-health-path-7342', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 2
      start_period: 3s

volumes:
  cache_data: {}
```

**Safety design summary:**

| Service | Starts by Default? | Injected Fault | Restart Policy | Data |
|---|---|---|---|---|
| `cache` | Yes | None intentional | Default no auto-restart on exit | Named volume `cache_data` |
| `api` | Yes | None intentional | Default no auto-restart | Read-only bind mount `site` |
| `crash_loop` | No (`faults`) | Exit `42` after ~12 seconds | `on-failure:2` | None |
| `oom_demo` | No (`faults`) | Likely cgroup OOM kill, usually exit `137` | `no` | None |
| `kill_demo` | No (`faults`) | Operator-sent `SIGKILL`, usually exit `137` | `no` | None |
| `unhealthy_demo` | No (`faults`) | Healthcheck 404 causing unhealthy | `no` | None |

Profile `faults` is not an access control. Anyone with Docker Engine access can still launch demo services by name. Therefore **never store or run this Compose file on production systems**.

### 8.3. Validate Model and Start the Healthy Stack

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --profiles
docker compose up -d
docker compose ps -a
```

By default, only `cache` and `api` are selected. Services under `faults` do not start unless explicitly targeted or enabled.

With a local Docker Engine and free host port `18080`:

```bash
curl http://127.0.0.1:18080/ready.txt
```

Expected:

```text
READY
```

If using a remote Engine context, `127.0.0.1:18080` belongs to that remote Docker host. Check from inside the API container instead:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=3).read().decode().strip())"
```

**Never enable all `faults` services just to test one case.** Always target **one** specific service in the steps below.

### 8.4. Experiment A — Crash Loop with Exit 42

Start **only** `crash_loop`:

```bash
docker compose --profile faults up -d --no-deps crash_loop
```

The container logs at startup, waits ~12 seconds, and explicitly calls `sys.exit(42)`. Under `on-failure:2`, Docker Engine can restart it up to **two times** after the initial run if restart monitoring conditions are met.

While watching:

```bash
docker compose --profile faults ps -a crash_loop
docker compose --profile faults logs --tail=50 --timestamps crash_loop
```

Inspect metadata:

```bash
id="$(docker compose --profile faults ps -a -q crash_loop)"

docker inspect "$id" --format \
  'State={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}'
```

Once all runs finish, expect the container to settle at `Exited (42)` with `OOM=false` and `RestartCount` reflecting retries. While the loop is still in progress, `State` can read `running` or `restarting`; **do not judge final restart counts too early**.

Expected repeated logs:

```text
[CRASH] pid= 1 start
[CRASH] deliberately exit 42
```

**Conclusion:** an **intentional program error returning code 42**, not OOM. Even though logs show PID 1 on multiple runs, that is the container's PID namespace restarting—not proof one process stayed alive continuously.

If `RestartCount` differs from expectations, inspect actual `.HostConfig.RestartPolicy`, runtime duration, Engine version, and any manual stop/start actions.

### 8.5. Experiment B — Bounded OOM Inside a Container

**Run this step only when authorized to test memory faults on an isolated Engine.** The 64 MiB hard cap isolates host impact; the demo Python loop has a **128 MiB ceiling** if the environment ignores limits.

First **create the container without starting it**:

```bash
docker compose --profile faults create oom_demo
docker compose --profile faults ps -a oom_demo
```

Confirm the limit recorded by the Engine:

```bash
id="$(docker compose --profile faults ps -a -q oom_demo)"

docker inspect "$id" --format \
  'MemoryBytes={{.HostConfig.Memory}} MemorySwapBytes={{.HostConfig.MemorySwap}}'
```

With `64m`, expect **67,108,864 bytes**. If `MemoryBytes=0`, the limit was not applied as expected, or if the Engine warns about missing memory/swap limit support, **do not start the OOM experiment**. Fix or inspect the environment rather than running uncapped.

Once limits are verified, explicitly start it:

```bash
docker compose --profile faults start oom_demo
docker compose --profile faults ps -a oom_demo
docker compose --profile faults logs --tail=80 oom_demo
```

Check after execution completes:

```bash
docker inspect "$id" --format \
  'State={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}'
```

In a Linux cgroup environment enforcing limits as expected, allocating beyond the cap typically produces:

```text
State=exited Exit=137 OOM=true
```

This is a **conditional expected result**, **not** live execution output verified inside this lesson. On systems with different swap/cgroup settings, the run may end differently (including `NO_OOM_IN_LAB` or an allocation error). If no OOM occurs, never raise the loop indefinitely or strip host guardrails just to force 137.

If events remain in Engine history, cross-check:

```bash
docker events --since 10m \
  --filter "type=container" \
  --filter "container=$id" \
  --filter "event=oom"
```

This keeps watching for new events; press Ctrl+C when done. **`OOMKilled=true` paired with an `oom` event and verified memory limit** is far stronger evidence than Exit 137 alone.

### 8.6. Experiment C — Manual `SIGKILL` Also Produces Exit 137

Start **only** `kill_demo`:

```bash
docker compose --profile faults up -d --no-deps kill_demo
docker compose --profile faults logs --tail=10 kill_demo
```

Verify the container is `running`, then send `SIGKILL` to that demo container only:

```bash
docker compose --profile faults kill -s SIGKILL kill_demo
docker compose --profile faults ps -a kill_demo
```

Inspect:

```bash
id="$(docker compose --profile faults ps -a -q kill_demo)"

docker inspect "$id" --format \
  'Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}'
```

Typical result:

```text
Exit=137 OOM=false
```

**Important lesson:** `oom_demo` and `kill_demo` **both exit 137** yet differ in `OOMKilled` and event context. In `kill_demo`, the operator **knows** they sent `SIGKILL`, leaving no reason to raise memory limits.

Never run `docker compose kill` on production APIs or DBs just to inspect an exit code. It **does not** perform a graceful shutdown like `stop`.

### 8.7. Experiment D — Unhealthy Without Crashing

Start **only** `unhealthy_demo`:

```bash
docker compose --profile faults up -d --no-deps unhealthy_demo
docker compose --profile faults ps -a unhealthy_demo
```

Wait a few healthcheck cycles, then inspect:

```bash
id="$(docker compose --profile faults ps -a -q unhealthy_demo)"

docker inspect "$id" --format \
  'State={{.State.Status}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}} Health={{.State.Health.Status}}'
docker inspect "$id" --format '{{json .State.Health}}'
```

Expected:

- The HTTP server process remains `running`.
- The healthcheck hits a deliberately missing path, gets HTTP 404, and fails.
- After repeated failures, `Health=unhealthy`.
- `RestartCount` stays `0` because **no process crashed**.
- `OOMKilled=false` under normal conditions.

Even though the healthcheck command **exits non-zero**, `restart: "no"` and a still-running PID 1 mean Docker does not turn it into a crash loop. Do not confuse health failures with service exit code 1.

### 8.8. Lab Results Comparison Table

| Case | Main Process | Typical Exit Code | `OOMKilled` | `RestartCount` | Meaning |
|---|---|---|---|---|---|
| `api` baseline | Running | No new exit | False | 0 | Healthy state |
| `crash_loop` after retries | Exited | 42 | False | Likely >0 | Program intentionally exited with error |
| `oom_demo` if cgroup kills | Exited | 137 | **True** | 0 | Proof of container OOM |
| `kill_demo` via `SIGKILL` | Exited | 137 | False | 0 | Manual kill, not OOM |
| `unhealthy_demo` | Running | No new exit | False | 0 | Healthcheck failed, process still running |

These are **expected reference points**; verify actual values on your Engine. The goal is **cross-checking evidence**, not forcing identical lines across all platforms.

### 8.9. PowerShell: Retrieving IDs and Inspecting Without Bash Syntax

On Windows PowerShell:

```powershell
$id = docker compose --profile faults ps -a -q crash_loop
if ($id) {
    docker inspect $id --format 'State={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}'
}

$id = docker compose --profile faults ps -a -q oom_demo
if ($id) {
    docker inspect $id --format 'Memory={{.HostConfig.Memory}} OOM={{.State.OOMKilled}} Exit={{.State.ExitCode}}'
}
```

When using Docker Desktop with Linux containers, the Docker CLI still inspects **Linux** container states; PowerShell is only the client shell. Do not paste Bash `$(...)` or `\` line continuations verbatim into PowerShell without adapting syntax.

### 8.10. Cleanup: Preserve Redis Volume and Needed Evidence

Before cleaning up, collect `ps -a`, logs, and `inspect` output for the fault demos you want to analyze. Once containers are removed, `State` and restart counters for those IDs can no longer be queried.

Stop and remove the lab stack when finished:

```bash
docker compose --profile faults down
```

This removes all Compose-managed core and fault services in the model—**not just the fault demos**. Do not run it while expecting API or cache to stay up for other work.

Never run:

```bash
docker compose --profile faults down -v
```

if you want to keep the `cache_data` named volume. `down -v` deletes Redis data. **Crash loops or OOMs are never a reason to delete named volumes.**

## 9. Real-World Cases: Service Fails to Run Due to Config, Permission, or Dependency Errors

Exit codes are not always about memory. Review these common Compose scenarios.

### 9.1. Wrong Entrypoint or Command

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "/app/missing.py"]
```

If the file is missing, Python fails to open it and exits with an error. Do not raise `mem_limit`. Check:

- File name inside the image and `WORKDIR`.
- Whether a bind mount masked files previously `COPY`ed into the image.
- Whether an override Compose file altered `entrypoint`/`command`.
- Whether the executable exists in the image, has execute bits, and matches architecture.

Reading `up` output and `logs api` is far more useful than guessing OOM.

### 9.2. API Crashes Due to Secret or UID/GID

When a container runs non-root and cannot read `/run/secrets/db_password`, the runtime throws `PermissionError` and exits 1. This requires checking file permissions, UID/GID mappings, secret sources, and images—unrelated to RAM.

Never switch the API to `user: "0:0"` or `privileged: true` as a "quick fix." Grant read access in the right scope per policy, and never log secrets.

### 9.3. DB Not Ready Yet, API Dies with Connection Refused

Example:

```yaml
services:
  api:
    image: your-api-image:dev
    depends_on:
      db:
        condition: service_healthy
```

`depends_on: service_healthy` reduces **startup** races when DB has an accurate healthcheck, yet DB can still drop connections later. The API needs safe timeouts, reconnects, and retries—rather than letting every transient connection error kill PID 1 and relying on restart policies.

Never mistake `pg_isready` for proof that app DB passwords or migrations are valid. If API exits 1 due to bad DB credentials, raising retries or memory will not fix it.

### 9.4. Background Container Finishes and Becomes `Exited (0)`

Migration, test, and seed jobs **should exit** `0` upon completion. Assigning `restart: always` to a one-off job re-runs it repeatedly and duplicates side effects.

Distinguish **long-running services** (API, worker, Redis) from **one-off jobs** (migrations, smoke tests). Use `restart: "no"` and `docker compose run --rm`/`service_completed_successfully` where appropriate; capture logs and exit codes before `--rm` deletes the container.

## 10. Why Raising Memory Limits Sometimes Helps and Sometimes Does Not

### 10.1. Causes of Memory Growth

| Growth Pattern | Signs | Investigation Direction |
|---|---|---|
| Legitimate cache warm-up | Memory rises then plateaus | Define cache budget, eviction, load behavior |
| Application memory leak | Usage climbs steadily under constant load | Heap profiling, object retention, leak tests |
| Large file/upload spike | Sharp spike tied to specific requests | Stream instead of buffering whole files in RAM, cap payload sizes |
| Too many workers/processes | Memory scales with concurrency/replicas | Calculate worker count, pool sizes, concurrency limits |
| Oversized DB connection pool | Growing connections and memory in app/DB | Check pool settings and backend caps |
| Native library leak | RSS grows unexplained by managed heap | Native profiling and library/ABI versions |
| Page cache & accounting | Stats rise due to I/O/cache | Check cgroup counters and appropriate engine/kernel metrics |
| Host/VM RAM shortage | Multiple containers or OS under pressure | Check Docker Desktop/host RAM, swap, and competing workloads |

### 10.2. How to Verify a Memory Limit Change

Never bump `mem_limit: 128m` to `2g` and declare victory after one request passes.

Workflow:

1. Record image version, request load, container ID, `HostConfig.Memory`, replica count, and host memory.
2. From logs/stats/monitoring, identify usage/peak and time to crash.
3. Classify as memory leak, valid peak, or undersized limit.
4. Optimize the app first when possible: stream payloads, trim batches/caches, bound concurrency/pools.
5. If raising the limit is necessary, check host capacity and budgets of sibling services.
6. Update Compose and recreate the container cleanly so the new limit takes effect.
7. Re-read `docker inspect .HostConfig.Memory` and run appropriate load tests.
8. Monitor `OOMKilled`, restart count, p95 latency, error rate, and memory trends over time.

**`docker compose restart` does not change memory limits configured by the Engine at container creation.** Updating YAML generally requires recreating the container via `up` to apply the new `HostConfig`; that disrupts in-flight requests and requires graceful shutdown.

### 10.3. Why Looking Only at Current Memory of a Running Container Misleads

If a replica OOMs and restarts, a subsequent `docker stats` snapshot might read only 20 MiB. That does not disprove it hit 256 MiB in the prior run. Similarly, if the container was deleted/recreated, you are looking at a **new container with a new ID**.

Analyzing peaks requires:

- Collecting/monitoring before and during reproduction.
- Tracking distinct container IDs and deployment generations.
- Retention-backed metrics showing working set, RSS, page faults, and limits over time.
- OOM events and kernel/cgroup metadata from the exact Engine.

## 11. Graceful Stop vs. Timeout Kill: Another Source of Exit 137

Docker Compose normally sends `SIGTERM` when stopping a service, waits a grace period, and sends `SIGKILL` if the process has not exited.

```yaml
services:
  api:
    image: your-api-image:approved
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

Set `stop_grace_period` based on the time needed to stop accepting new requests, drain in-flight work, and close DB connections/transactions. Never pick an enormous value just to mask an app that ignores signals.

If a process:

- Catches `SIGTERM` and exits `0` → records exit 0.
- Terminates via `SIGTERM` by convention → usually records exit 143.
- Ignores or misses `SIGTERM` due to a shell wrapper/bad PID 1, hits the grace timeout, and receives `SIGKILL` → usually records exit 137 **even with plenty of RAM**.

### 11.1. The Shell Wrapper Mistake

```dockerfile
# Pattern prone to signal issues if shell does not forward:
CMD python -m app
```

Exec form is better for apps that run directly:

```dockerfile
CMD ["python", "-m", "app"]
```

In entrypoint scripts, use `exec` so the main app inherits PID 1 signals:

```sh
#!/bin/sh
set -eu

# Run controlled setup, then hand off main PID.
exec python -m app
```

`init: true` in Compose helps with signal forwarding and child reaping where appropriate, yet cannot create graceful shutdown behavior if the app itself lacks `SIGTERM` handling.

### 11.2. When to Suspect Stop Timeout Instead of OOM

When exit 137 appears alongside:

- `OOMKilled=false`;
- logs printing "shutting down" without finishing in time;
- `FinishedAt` aligning with `docker compose stop`/`down` or a rollout;
- a kill event after timeout;

check `stop_grace_period`, signal handlers, in-flight workers, and dependency shutdown order before touching RAM limits.

## 12. Multi-Container Incidents: How One Service's Failure Affects the Flow

### 12.1. An API Crash Does Not Kill Redis

Suppose API, cache, and DB share a Compose network. When the API crashes:

- Redis and DB can remain healthy.
- The gateway can return 502/503 due to no live backend process.
- If the API restarts/recreates, its IP may change; reverse proxies need proper routing/DNS re-resolution.
- `depends_on` orders startup but does not heal runtime faults or force dependencies to restart alongside it.
- If the API committed to the DB before dying, a client retrying a POST can duplicate side effects without idempotency.

Never restart the database just because the API exited 1; that widens the outage and risks persistent data.

### 12.2. Worker OOM Can Cause Redelivered Messages

A queue worker can:

1. Pull a message.
2. Write to DB or call an external service.
3. Get OOM-killed before acking.
4. Receive the redelivered message from the broker after restart.

Thus raising memory limits **is not enough**: you also need transactions, idempotency keys, deduplication, dead-letter queues, and graceful retries. Never treat `restart: always` as proof a job ran exactly once.

### 12.3. PostgreSQL Reporting Exit 137 Is High Risk

Never force-kill a database holding real data just to test behavior. If PostgreSQL, Redis, or any stateful database gets killed:

- Preserve the named volume/data directory—**never delete it** to "reset."
- Inspect DB logs and recovery/checkpoint/WAL progress.
- Check disk space and file permissions alongside memory pressure.
- Verify consistency and take backups as needed.
- Never scale multiple DB replicas writing to one `PGDATA`.
- Recover strictly via approved DBA procedures.

## 13. Real-Incident Crash Loop / OOM Investigation Playbook

### 13.1. Step 1 — Narrow Scope

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose ps -a
docker compose ps --all --format json
```

Record: project, service, container ID, image tag/digest, status, timestamps, and affected replica count.

### 13.2. Step 2 — Capture Container Evidence Before Recreating

```bash
id="$(docker compose ps -a -q api)"

docker inspect "$id" --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}'
docker inspect "$id" --format \
  'Start={{.State.StartedAt}} End={{.State.FinishedAt}} Error={{json .State.Error}}'
docker inspect "$id" --format \
  'RestartPolicy={{json .HostConfig.RestartPolicy}} Memory={{.HostConfig.Memory}} Swap={{.HostConfig.MemorySwap}}'
```

Never run inspect with an empty ID; if the container was never created, inspect Compose/Engine error output instead.

### 13.3. Step 3 — Pull Logs in the Exact Time Window

```bash
docker compose logs --since=15m --tail=200 --timestamps api
docker compose logs --since=15m --tail=200 --timestamps api db cache
```

Select only relevant services rather than the entire stack. If the incident has absolute timestamps, pass `--since=... --until=...` with UTC offsets for cross-machine reproducibility.

### 13.4. Step 4 — Search for `die`/`restart`/`oom`/`kill` Events

```bash
docker events --since 15m \
  --filter "type=container" \
  --filter "container=$id"
```

Keep in mind Engine event history is bounded. For older incidents, consult retention-backed observability or kernel logs rather than concluding missing events mean no OOM happened.

### 13.5. Step 5 — Branch Remediation

| Evidence | Priority Branch |
|---|---|
| Exit 1/42, clear exception/config log | Fix code/config/dependencies; do not raise RAM |
| Exit 127, executable not found | Check image, command, `PATH`, bind mounts |
| Exit 137, `OOMKilled=true`, `oom` event | Memory limits/peaks, host/VM RAM, leaks/batches/concurrency |
| Exit 137, `OOMKilled=false`, `kill` event | Operator/automation `SIGKILL`, stop timeout, lifecycle |
| Exit 143 aligning with `down` | Graceful stop/release, not a crash |
| Running yet unhealthy, `RestartCount` unchanged | Fix healthcheck or dependency readiness |
| Container never created, port/mount error | Compose/Engine config, not a process crash |
| API restarts repeatedly yet DB stays healthy | Inspect API entrypoint/config/secret/exceptions; do not restart DB |

### 13.6. Step 6 — Fix, Verify, and Preserve Data

Once the branch is clear:

1. Prefer the least destructive fix.
2. Apply image/config/limit updates cleanly.
3. Recreate **only the needed service**, not the whole stack without reason.
4. Wait for healthchecks and test business endpoints end-to-end.
5. Compare `RestartCount`, error rate, memory trends, and OOM events post-change.
6. Verify DB/cache state and persistent data.
7. Write a postmortem covering timeline, root cause, detection, and prevention.

**Never use `docker compose down -v`, `docker volume rm`, or reckless pruning** to cure crash loops. They can destroy PostgreSQL/Redis data along with forensic evidence.

## 14. Quick Diagnostic Table

| Symptom | Possible Cause | Check and Action |
|---|---|---|
| API `Restarting` continuously | Restart policy + non-zero process exit | `ps -a`, `RestartCount`, logs prior to exit |
| API `Exited (1)` right at startup | Exception, config, or permission error | `logs`, entrypoint, env, secrets, mounts |
| `Exited (137)` with no OOM log | `SIGKILL` or kernel-level OOM | Inspect `OOMKilled`, events, stop timeline |
| `OOMKilled=true`, very low `mem_limit` | Undersized cgroup limit or leak | Inspect hard limit, stats trend, heap/native profiling |
| `Exited (137)` after `stop` | Grace timeout, `SIGKILL` | Check stop signal/grace, PID 1, draining |
| `Exited (143)` during deploy | Normal `SIGTERM` | Check deploy schedule, handlers, error rates |
| `Exited (139)` | `SIGSEGV` / native crash | Native libs, core dump policy, architecture |
| `Exited (0)` on long-running worker | Voluntary exit or wrong command | Verify intended lifecycle and trailing logs |
| Migration `Exited (0)` yet restarts forever | `restart: always` misapplied to one-off job | Switch to `restart: "no"`, check idempotency |
| `Up (unhealthy)` yet API still runs | Broken healthcheck, bad path, or unready dependency | Inspect `State.Health`, probe port/binary |
| `OOMKilled=false` yet Python `MemoryError` | Runtime allocation failure without kernel `SIGKILL` | Stack trace and app memory strategy |
| No container ID to inspect | Container never created or already removed | `ps -a`, `up` output, Docker Engine logs |
| Host has free RAM yet container OOMs | Cgroup/VM cap smaller than host RAM | `HostConfig.Memory`, Docker Desktop/WSL caps |
| Same image, only one replica OOMs | Skewed workload, caches, or connection counts | Per-replica metrics, request distribution |
| Edited YAML `mem_limit` yet inspect stays old | Container was not recreated | Apply cleanly with `up`, re-inspect |
| OOM event missing from `docker events` | Bounded event buffer or wrong Engine/ID | Retention-backed collector/host logs, timeline |
| Docker logs missing final lines before death | Process got `SIGKILL` before flushing stdout | Timestamps/events/metrics; use unbuffered logging |
| Container crashes after changing `user` | UID/GID cannot read config/secrets | Ownership/mode/mounts/ACLs; do not raise RAM |
| PostgreSQL reports recovery after kill | Stateful process stopped abruptly | DB logs/WAL/backups; never delete volume |
| `down -v` left DB empty | Named volume was deleted | Restore from backup; fix cleanup procedure |

## 15. Limitations and Edge Cases

### 15.1. `OOMKilled=false` Does Not Prove the System Has Enough RAM

`OOMKilled=false` can occur when:

- The process exited itself on an allocation error **without** the OOM killer stepping in.
- The kernel killed a sibling host process, cascading into app failures.
- The OOM happened in another container or an earlier recreated generation.
- Evidence was lost due to rapid restarts, container removal, or runtime differences.
- Exit 137 genuinely came from a manual `SIGKILL`, not memory.

Always combine limits, host OOM logs, cgroup counters, and process context rather than trusting one boolean.

### 15.2. Multiple Processes Inside One Container

If a container runs a supervisor with child workers, one worker can be OOM-killed while PID 1 **stays alive**. The app loses capacity while `docker compose ps` still reports `Up`.

Monitor worker process counts, application health, logs, and `State.OOMKilled`/events appropriately. Even a container restart does not automatically guarantee in-flight request integrity or proper message acks.

### 15.3. Memory Limits Are a Hard Boundary

With `mem_limit` at 256 MiB, container memory covers heap, native allocations, stack, buffers, page cache, and kernel/cgroup accounting per environment. An app configured with "200 MiB max heap" may still exceed a 256 MiB cgroup.

Likewise, scaling from one container to four multiplies workers and DB/Redis connections, straining host RAM and downstream capacity. Perform capacity planning across **the entire stack**, not just one service.

### 15.4. Logging Drivers and Container Lifecycles

A container removed via `down` or recreate can lose local logs per Engine/driver policy. `docker compose logs --tail=all` cannot restore rotated logs or removed containers. Long-term investigations require controlled collectors, monitoring, and retention.

Never log secrets, tokens, sensitive request bodies, or password-bearing connection URIs just to "debug easily." Store incident evidence under approved access and retention controls.

## 16. Pre-Restart / Pre-Redeploy Investigation Checklist

1. **Confirm the right Engine and project** — never guess by container name.
2. **Use `ps -a`** to see exited containers too.
3. **Record ID/image/tag/digest** before recreating.
4. **Read `Status` and `ExitCode`** alongside `StartedAt/FinishedAt`.
5. **Check `OOMKilled`**, never infer OOM from 137 alone.
6. **Check `RestartCount` and live restart policy**.
7. **Pull logs for the right window and service**, including lines prior to crash.
8. **Cross-check `docker events`** by container ID, keeping bounded history in mind.
9. **Check enforced hard memory and swap limits** on the Engine.
10. **Check pre-death stats/metrics** if available, rather than treating post-restart snapshots as peaks.
11. **Distinguish exited processes from unhealthy healthchecks**.
12. **Check config/secrets/UID/command/volumes** before raising memory.
13. **Distinguish normal `SIGTERM` from timeout `SIGKILL`**.
14. **If genuinely OOM, classify leak vs. spike vs. undersized cap**.
15. **Never disable the OOM killer or grant unbounded RAM** on shared hosts.
16. **For stateful DB/cache/queue services, keep named volumes** and verify data recovery.
17. **For one-off jobs, set an appropriate restart policy** without creating infinite loops.
18. **Never use `down -v` or `prune` to fix crashes**.
19. **Retest cleanly and verify end-to-end**, not just `Up`.
20. **Document timeline, root cause, and prevention** for faster future triage.

## 17. Self-Check Exercises

### Question 1 — Is 137 Definitely OOM?

A worker reports `Exited (137)`. Someone wants to raise `mem_limit` immediately. Is there enough evidence?

**Answer:** No. 137 usually reflects `SIGKILL`, which can come from OOM, an explicit kill, or a stop timeout. Check `OOMKilled`, events, limits, logs, and timeline.

### Question 2 — Same 137, Different Root Causes

Two containers both exit 137. Container A has `OOMKilled=true` and an `oom` event; B has `OOMKilled=false` and an operator-executed `docker compose kill -s SIGKILL`. Conclusion?

**Answer:** A shows strong evidence of an OOM kill; B was killed deliberately. Do not treat both with the same RAM increase.

### Question 3 — Rising Restart Count, Single Repeating Error in Logs

API reports `RestartCount=8`, repeating "missing config" in logs. Will changing the restart policy help?

**Answer:** No. Fix the config/secret/mount file or actual path; restarting just repeats the same failure.

### Question 4 — Healthcheck Exits 1 Yet Process Is Alive

`docker compose ps` shows `Up (unhealthy)`, `RestartCount=0`, `State.Running=true`. Is this a crash loop?

**Answer:** No. A failing healthcheck is not PID 1 exiting. Inspect `State.Health.Log` and dependency readiness.

### Question 5 — Why Use `ps -a`?

A migration job finishes with exit 0 and disappears from `docker compose ps`. How do you observe it?

**Answer:** Run `docker compose ps -a` to view stopped/exited containers. If invoked with `run --rm`, the container was deleted; capture exit codes and logs during execution.

### Question 6 — 2-Second Lifetime and `on-failure`

A program exits 1 after 2 seconds despite `restart: on-failure`. Can you assume the Engine will immediately restart it forever?

**Answer:** No. Docker Docs explain restart policies activate only after the container starts cleanly and is monitored (roughly 10 seconds). Inspect runtime duration, live policy, and logs/Engine behavior.

### Question 7 — `MemoryError` with `OOMKilled=false`

A Python app prints a `MemoryError` traceback and exits 1; inspect shows `OOMKilled=false`. Is that a contradiction?

**Answer:** No. The runtime can fail an allocation and exit on its own without the kernel sending `SIGKILL`. Investigate app allocations and memory budgets.

### Question 8 — Is `mem_reservation` a Hard Limit?

`mem_limit=256m` and `mem_reservation=128m`. Is the container guaranteed to be killed as soon as it uses 129 MiB?

**Answer:** No. `mem_reservation` is a soft target, unlike the hard limit `mem_limit`. Actual behavior depends on Linux cgroups and host memory pressure.

### Question 9 — Host Has Plenty of RAM Yet Container OOMs

The machine has free RAM yet `OOMKilled=true` occurs on a container with `mem_limit: 64m`. Can that happen?

**Answer:** Yes. A container's hard cgroup cap can be far smaller than physical host RAM. Inspect `HostConfig.Memory`, app allocations, and swap settings.

### Question 10 — Raised Limit in YAML Then Only Restarted

You changed `mem_limit: 256m` to `512m` and ran `docker compose restart api`. Has the limit definitely changed?

**Answer:** No. Restart preserves container creation-time settings; apply/recreate appropriately and verify `HostConfig.Memory` on the new container.

### Question 11 — Exit 143 During Deploy

API exits 143 right as an operator runs `docker compose down`. Should it be treated as an app crash?

**Answer:** Not automatically. 143 typically reflects a normal `SIGTERM` during shutdown. Compare deployment timing, signal handling, and request impact before concluding.

### Question 12 — Exit 137 After `stop_grace_period`

An app ignores `SIGTERM`, gets `SIGKILL` after 10–30 seconds, and exits 137 with `OOMKilled=false`. What should you check?

**Answer:** `stop_signal`, `stop_grace_period`, PID 1/shell wrappers, signal handlers, and graceful draining; do not blindly increase memory.

### Question 13 — A Child Worker OOMs While Main Stays Up

A container runs a supervisor with 4 workers. One worker dies while the main process stays alive. Will `docker compose ps` necessarily report `Exited`?

**Answer:** No. Container state tracks PID 1; a child can die while the container stays `Up`. Monitor app health, worker metrics/events, and logs.

### Question 14 — Why Not Restart DB Alongside API?

API exits 1 due to bad environment variables while Redis and PostgreSQL remain healthy. Should you run `docker compose down -v` and up again to fix it?

**Answer:** No. That can wipe DB/cache data and destroy evidence. Fix the API's environment/secret/command and apply cleanly.

### Question 15 — Are `docker events` an Archive?

You query `docker events --since 1w` and see no `oom` event from last week. Does that prove no OOM occurred?

**Answer:** No. Docker events have bounded history, may have rolled out of the buffer, or occurred under another Engine/container ID. Use retention-backed collectors, kernel logs, or metrics.

### Question 16 — A Job Exits 0 and Restarts Forever

Service `seed` finishes with exit 0, yet `restart: always` keeps re-running it. Is this a code-bug crash loop?

**Answer:** No. It is a restart loop caused by a policy unsuited to a one-off job. Set `restart: "no"`, enforce idempotency, and orchestrate the job properly.

### Question 17 — Should You Disable OOM Killer to "Avoid Getting Killed"?

A container's RAM grows continuously. Someone proposes `oom_kill_disable: true` with no memory limit. Is that safe?

**Answer:** No. That shifts failure risk onto the Docker host and sibling processes. Docker Docs warn against disabling OOM killer carelessly; profile the app, set sensible hard caps, and plan capacity.

### Question 18 — `stats` Numbers After Restart

A worker just OOM'd and restarted; `docker stats` shows 18 MiB. Does that prove it did not exceed 256 MiB earlier?

**Answer:** No. Live `stats` do not contain historical peaks of the dead process. You need a memory timeline/monitoring and matching OOM events.

---

## References

- [Docker Docs — docker compose ps: --all, --format json, ExitCode](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose logs: --since, --tail, --timestamps](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker inspect and container fields](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Engine API — ContainerState: ExitCode, OOMKilled, StartedAt, FinishedAt](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ContainerState/)
- [Docker Docs — Docker restart policies and the 10-second rule](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Docs — Compose services: restart](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Compose container spec: mem_limit, memswap_limit, stop_grace_period](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Resource constraints, memory, swap, and OOM risks](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Docs — docker events: die, restart, oom, kill](https://docs.docker.com/reference/cli/docker/system/events/)
- [Docker Docs — docker compose events](https://docs.docker.com/reference/cli/docker/compose/events/)
- [Docker Docs — docker compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/)
- [Docker Docs — docker stats and memory accounting](https://docs.docker.com/reference/cli/docker/container/stats/)
- [Docker Docs — docker container ls: filtering exit 137 and SIGKILL](https://docs.docker.com/reference/cli/docker/container/ls/)
- [Docker Docs — Troubleshooting Docker daemon: Out of memory](https://docs.docker.com/engine/daemon/troubleshoot/)

**Remember:** When a Compose container repeatedly restarts or exits `137`, **preserve evidence before recreating**, confirm the exact Engine/project, inspect `ps -a`, `logs`, `inspect` (`ExitCode`, `OOMKilled`, `RestartCount`, memory limits, and `StartedAt/FinishedAt`), and cross-check `docker events`. **137 can stem from OOM or non-RAM `SIGKILL`**; `unhealthy` differs from `exited`, and `143` can be a normal stop. If truly OOM, inspect cgroup/host memory, leaks, spikes, concurrency, and swap before adjusting limits. When remediating, avoid infinite restart loops, protect secrets, and **never run `down -v` to "fix a crash"** because it can wipe persistent data.
