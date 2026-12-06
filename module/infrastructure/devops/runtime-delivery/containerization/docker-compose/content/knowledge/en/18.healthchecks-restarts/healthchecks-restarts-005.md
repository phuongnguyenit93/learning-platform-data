# Inspecting healthy, unhealthy states and check history

## 1. Goal: reading true service condition instead of just looking at "Up"

In Docker Compose, a container can be **running** while the service inside is **not yet ready**, or has stopped responding after running for a while. Consequently, seeing `Up` or `running` in `docker compose ps` is not enough to confirm the application is usable.

For closer observation, Docker provides a **healthcheck** mechanism: the Engine runs a check command periodically right inside the container, records passes/failures, counts consecutive failures, and represents the state as `starting`, `healthy`, or `unhealthy`. The most recent checks are stored in the container's **healthcheck history** and can be read via `docker inspect`.

Example of an API running on port 8000:

```text
Container status  = running
Health status     = unhealthy
FailingStreak     = 4
Latest probe result: connection refused, ExitCode=1
```

There is **no contradiction** here: the container's main process is still alive, yet the application-level check is failing. Looking only at `running`, an operator may miss readiness failures. Looking only at `unhealthy` without reading check history, an operator might confuse a missing `curl` binary in the image with an actual API bug.

This lesson belongs to the **Health and Restarts** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is **inspecting healthy/unhealthy states and per-probe history** when operating multi-container applications with services, networks, volumes, environment variables, and healthchecks, from development to integration testing and single-host deployment.

After this lesson, you will be able to:

1. Read `.State.Status`, `.State.Health.Status`, and `.State.Health.FailingStreak` accurately.
2. Use `.State.Health.Log` to view **start/end timestamps, exit codes, and output** of the most recent healthcheck runs.
3. Explain `starting`, `healthy`, `unhealthy`, and when states can transition.
4. Build a lab where you control the readiness signal directly to observe state transitions on demand.
5. Distinguish **healthcheck failures** from **main process exits**, and understand restart policy limits.
6. Combine healthcheck results with `depends_on`, `up --wait`, application logs, networking, and persistent data to investigate root causes accurately.

> **Key principle:** `healthy` means **the configured check passed**; it does not mean every business operation is guaranteed to succeed. `unhealthy` means **a streak of checks failed per threshold**, not necessarily that the main process stopped.

## 2. Container status and health status are two separate datasets

Docker Engine tracks the container's main process and can additionally track a health check. Distinguish the two layers:

| Data field | Examples | Question it answers |
| --- | --- | --- |
| `.State.Status` | `created`, `running`, `exited`, `restarting` | Which lifecycle phase is the process/container in? |
| `.State.Running` | `true` or `false` | Is the container's main process currently active? |
| `.State.ExitCode` | `0`, `1`, `137` | With what code did the main process exit? |
| `.State.Health.Status` | `starting`, `healthy`, `unhealthy` | How is the healthcheck currently evaluating the container? |
| `.State.Health.FailingStreak` | `0`, `1`, `2`, … | How many consecutive failed probes have been counted? |
| `.State.Health.Log` | Array of recent probe results | Why did the most recent checks fail or pass? |
| `.RestartCount` | `0`, `1`, … | How many times has Docker restarted this container? |

Typical combinations:

| Container | Health | Common meaning |
| --- | --- | --- |
| `running` | `starting` | Process started; probes have not confirmed enough to report healthy or unhealthy |
| `running` | `healthy` | Process running; healthcheck currently passing |
| `running` | `unhealthy` | Process running; healthcheck failed up to configured threshold |
| `exited` | No active live state to wait on | Main process terminated; inspect exit code/logs |
| `running` | No `.State.Health` | No effective healthcheck, or it was disabled |

### Do not read `healthy` as a value of `.State.Status`

To Docker Engine, `healthy` is the **healthcheck** state, not `.State.Status`. In CLI output, you may see:

```text
Up 20 seconds (healthy)
Up 20 seconds (unhealthy)
Up 5 seconds (health: starting)
```

These strings are how the CLI combines **container lifecycle + health** information for display. For high-precision diagnosis, query the separate fields using `docker inspect`.

## 3. How is a healthcheck defined and evaluated?

Example HTTP service with `wget` inside the image:

```yaml
services:
  web:
    image: nginx:stable-alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
```

Here:

- `test` is **the command executed inside the container**, not on the machine running Compose. It returns exit code `0` on success; a non-zero exit code (typically `1`) indicates failure.
- `interval` is the scheduled spacing between healthcheck runs per Docker's policy.
- `timeout` caps each run's duration; a command hanging too long counts as failure.
- `retries` is the threshold of counted consecutive failures to switch health to `unhealthy`.
- `start_period` is the **grace period** for startup. Failures during this window are normally not added to the failure threshold; however, once a probe succeeds during the grace period, subsequent failures can count right away.

A healthcheck does not need to be written in Compose if the image already defines an appropriate Dockerfile `HEALTHCHECK`. Compose can **override** the image's healthcheck for a specific service. If configured to disable healthchecks, the container may lack `.State.Health`.

### 3.1. State transition rules

```mermaid
flowchart TD
    A["Container just started running"] --> B["Health = starting"]
    B --> C{"Probe succeeded?"}
    C -->|Yes, exit=0| D["Health = healthy<br/>FailingStreak reset"]
    C -->|No| E{"Counted failures reached retries?"}
    E -->|Not yet| B
    E -->|Reached| F["Health = unhealthy"]
    F --> G{"Next probe succeeds?"}
    G -->|Yes| D
    G -->|No| F
    D --> H{"Next probe succeeds?"}
    H -->|Yes| D
    H -->|No| I["Increment failure streak"]
    I --> J{"Reached retries?"}
    J -->|No| D
    J -->|Yes| F
```

This diagram is a conceptual model; failure counting details can be affected by `start_period`. **A single probe failure when the container is already healthy does not immediately turn it unhealthy** if `retries` is greater than 1.

### 3.2. What does one success do?

When a probe returns exit code `0`, Docker marks the container `healthy` and resets the failure streak. An `unhealthy` container can still return to `healthy` if a later probe succeeds. Docker does not need to create a new container just for health status to transition from unhealthy to healthy.

### 3.3. `CMD`, `CMD-SHELL`, and tools inside the image

Two common forms:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"]
```

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
```

`CMD` runs the program via exec; `CMD-SHELL` uses the image's shell to evaluate the command expression. **Never assume every image contains `sh`, `curl`, `wget`, or `python`.** On distroless images, shell-style probes can always fail even when the application is running normally. Use a tool actually present in the image or a self-check command provided by the app.

In the healthcheck `http://127.0.0.1:80/`, `localhost` is **the container being checked**. This fits checking an internal API inside the same container; if checking another dependency, weigh the scope carefully to avoid heavy probes or cascading failures.

## 4. Reading healthy and unhealthy status via CLI

### 4.1. Quick view at the Compose project level

In the directory containing `compose.yaml`:

```bash
docker compose -p health-lab ps
docker compose -p health-lab ps -a
```

`ps` gives an overview of containers. For containers with healthchecks, the `STATUS` column normally includes `healthy`, `unhealthy`, or `health: starting`. To investigate incidents after a service has stopped, use `ps -a` to include exited containers.

This is a **summary view**. To see which probe command failed and what it returned, you must inspect.

### 4.2. Getting the exact container ID for a service

In bash/zsh:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
printf 'container=%s\n' "$cid"
```

In Windows PowerShell:

```powershell
$cid = docker compose -p health-lab ps -q probe
Write-Output $cid
```

These examples use the `probe` service and `health-lab` project from the lab in section 6. Do not guess container names from the project name: Compose can add replica indices or vary naming across versions.

### 4.3. Reading exact status fields

Bash/zsh:

```bash
docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' "$cid"
docker inspect --format '{{.RestartCount}}' "$cid"
```

PowerShell:

```powershell
docker inspect --format '{{.State.Status}}' $cid
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' $cid
docker inspect --format '{{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' $cid
docker inspect --format '{{.RestartCount}}' $cid
```

An example combination could be:

```text
running
unhealthy
2
0
```

This means the container is **running**, probes **failed enough times to turn unhealthy**, the counted failure streak is `2`, and **no restarts** have been recorded. This is not real data from your machine; observe actual output in the lab.

### 4.4. What if `.State.Health` is missing?

A container **with no effective healthcheck** will not have a `.State.Health` object in the usual way. Do not run directly:

```bash
docker inspect --format '{{.State.Health.Status}}' "$cid"
```

and assume a template/missing-field error means "unhealthy." Instead check:

```bash
docker inspect --format '{{json .Config.Healthcheck}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
```

If there is no probe and you want `up --wait` or `depends_on: service_healthy` to reflect readiness, define a proper check. "No healthcheck" does **not** mean the service is healthy.

## 5. Reading healthcheck history from `docker inspect`

The most important field in this lesson:

```text
.State.Health.Log
```

This is an array of records for **the most recent healthcheck runs**. Each entry typically contains:

| Field | Contents | How to use |
| --- | --- | --- |
| `Start` | Timestamp when the probe run started | Determine the time window of failures |
| `End` | Timestamp when the probe run finished | Estimate check latency |
| `ExitCode` | Exit code of the probe command | `0` is success; non-0 indicates probe failure |
| `Output` | Portion of stdout/stderr captured by Docker from the probe | Read errors such as `connection refused`, `not found`, `timeout` |

### 5.1. Viewing full JSON

```bash
docker inspect --format '{{json .State.Health}}' "$cid"
```

Illustrative example of output format **abbreviated for explanation**, not data from a real container:

```json
{
  "Status": "unhealthy",
  "FailingStreak": 2,
  "Log": [
    {
      "Start": "2026-01-01T09:00:03Z",
      "End": "2026-01-01T09:00:03Z",
      "ExitCode": 1,
      "Output": "health: flag missing\n"
    },
    {
      "Start": "2026-01-01T09:00:06Z",
      "End": "2026-01-01T09:00:06Z",
      "ExitCode": 1,
      "Output": "health: flag missing\n"
    }
  ]
}
```

When reading the JSON, distinguish overall `Status`, counted `FailingStreak`, and `Log` holding recent probe runs. Two entries both having `ExitCode=1` explain why a container with `retries: 2` reached `unhealthy`.

### 5.2. Printing entries individually for readability

```bash
docker inspect --format '{{range .State.Health.Log}}{{println "START:" .Start "END:" .End "EXIT:" .ExitCode "OUTPUT:" .Output}}{{end}}' "$cid"
```

This command uses Docker's Go template, printing `Start`, `End`, `ExitCode`, and `Output` for each entry in turn. If output includes newlines, one probe run can span multiple lines. In PowerShell, single-quoting the template also prevents the shell from expanding expressions first.

You can also view just the array:

```bash
docker inspect --format '{{json .State.Health.Log}}' "$cid"
```

### 5.3. Do not treat `Health.Log` as an infinite history store

`.State.Health.Log` usually keeps only **the last few check runs** (commonly around five entries, depending on implementation). It is not an unlimited log system spanning weeks/months.

Keep in mind:

- Older records get evicted as new probes run.
- `Output` for a single run may be length-capped; do not rely on it to store full stack traces.
- Timestamps help correlate incidents, though pay attention to timezones and host clocks when comparing against app logs.
- When a container is **removed and recreated**, the container ID and corresponding health history change. You cannot inspect the new container ID to read probe runs from the deleted container.
- For long time series, add metrics, event collection, and a proper logging/monitoring system.

### 5.4. `docker compose logs` vs. `Health.Log`

`docker compose logs probe` reads stdout/stderr of **the container's main process** and information routed to the logging driver; it **does not necessarily include output from healthcheck commands**. Probe output is retained by Docker in `.State.Health.Log`. Thus:

| Observation source | What does it tell you? | Limitation |
| --- | --- | --- |
| `docker compose ps` | Overall container and health state | Does not explain why a probe failed |
| `docker compose logs` | Application process logs | Does not replace healthcheck logs |
| `docker inspect .State.Health.Log` | Most recent probe runs, exit codes, and output | Short history, does not replace centralized logging |
| `docker events` | Lifecycle events, including health status changes | Not per-probe records; retention depends on daemon |
| App endpoints/metrics | Measure specific serving capacity | Accuracy depends on check design |

To verify **why it turned unhealthy**, start by inspecting history, then correlate with application logs and system resources. To see **when the status transitioned**, watch events/monitoring.

## 6. Lab: directly controlling health states

This lab uses **BusyBox** to avoid depending on networking, databases, or application startup speed. You control a signal file inside the container:

- File **missing / wrong content** → probe returns exit code `1`.
- File contains the line `READY` → probe returns exit code `0`.

This lets you deliberately drive the sequence `starting → unhealthy → healthy → unhealthy → healthy` and inspect exact entries in `.State.Health.Log`.

### 6.1. Prerequisites

- Docker Engine running and Compose V2 working.
- Ability to pull `busybox:1.36` on the first run.
- Create a dedicated directory `health-history-lab/` and a `compose.yaml` file.
- Commands use project `health-lab`, leaving other projects untouched.
- The lab uses no database, published ports, or named volumes; data in `/run/health` is a **temporary tmpfs**.

### 6.2. Create `compose.yaml`

```yaml
services:
  probe:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "Main process started"
        while :; do sleep 3600; done
    restart: unless-stopped
    volumes:
      - type: tmpfs
        target: /run/health
        tmpfs:
          size: 1048576
    healthcheck:
      test:
        - CMD-SHELL
        - |
          if test -f /run/health/ready.flag &&
             grep -qx READY /run/health/ready.flag; then
            echo "health: READY flag valid"
            exit 0
          fi
          echo "health: READY flag missing or invalid"
          exit 1
      interval: 3s
      timeout: 2s
      retries: 2
      start_period: 0s
    networks:
      - labnet

networks:
  labnet:
```

Points to analyze:

1. The main process prints `Main process started` and loops sleeping. Since PID 1 never exits, the container stays `running` even when probes fail.
2. The tmpfs at `/run/health` creates no host bind path and does not persist across container recreation. The `ready.flag` file is purely a **test signal**, holding no secrets or data to preserve.
3. The probe checks that the file exists and contains **exactly `READY`**. `grep -qx` matches the full line, avoiding false passes on arbitrary strings containing READY.
4. The probe writes a message to stdout in both passing and failing cases. We will read these messages from `.State.Health.Log`.
5. `retries: 2` lets status transition easily to `unhealthy` after enough counted failed probes.
6. `start_period: 0s` skips initial grace to keep the test simple. Real apps with slow initialization need a justified grace period.
7. `restart: unless-stopped` is included intentionally: it does **not** auto-restart a container solely for being `unhealthy` while the main process continues running.
8. Network `labnet` illustrates the service sitting on a Compose network, even though the lab needs no second container calling it.

### 6.3. Step A — start and wait to see `unhealthy`

In the directory containing `compose.yaml`:

```bash
# Validate config only; do not create containers
docker compose -p health-lab config --quiet

# Create/run container in background; DO NOT use --wait at this step
docker compose -p health-lab up -d probe

# Observe after Docker has run a few probe rounds
docker compose -p health-lab ps
docker compose -p health-lab ps -q probe
```

Because `/run/health/ready.flag` does not exist yet, the healthcheck always prints `health: READY flag missing or invalid` and exits with code `1`. Under normal conditions:

```text
Right after container creation:  running + starting
After enough failures:           running + unhealthy
```

Exact timing depends on Docker's scheduler. If `ps` still shows `health: starting`, **check again after a few `interval` cycles**. Do not modify container state manually.

> **Why not use `up --wait` right away?** In this lab, the initial state is designed to be **not healthy**, so `up --wait` would fail or wait until timeout. We want the container running so we can observe the health signal independently.

### 6.4. Step B — inspect health and failure history

Bash/zsh:

```bash
cid="$(docker compose -p health-lab ps -q probe)"

docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{.State.Health.Status}}' "$cid"
docker inspect --format '{{.State.Health.FailingStreak}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
docker inspect --format '{{.RestartCount}}' "$cid"
```

PowerShell:

```powershell
$cid = docker compose -p health-lab ps -q probe

docker inspect --format '{{.State.Status}}' $cid
docker inspect --format '{{.State.Health.Status}}' $cid
docker inspect --format '{{.State.Health.FailingStreak}}' $cid
docker inspect --format '{{json .State.Health.Log}}' $cid
docker inspect --format '{{.RestartCount}}' $cid
```

After two failures, expected status:

| Field | Typical result |
| --- | --- |
| `.State.Status` | `running` |
| `.State.Health.Status` | `unhealthy` |
| `.State.Health.FailingStreak` | At least `2`; may keep increasing |
| `.State.Health.Log[*].ExitCode` | `1` on failed probes |
| `.State.Health.Log[*].Output` | `health: READY flag missing or invalid` |
| `.RestartCount` | Normally `0` while main process has not exited |

Read `Start` and `End` in each entry to see separate probe runs recorded at their own timestamps. Looking only at `FailingStreak` tells you "how many consecutive failures," not why the failures occurred.

### 6.5. Step C — create valid signal, wait for `healthy`

Do not edit files on the host. Create the file inside the **container's tmpfs** using `exec`:

```bash
docker compose -p health-lab exec -T probe \
  sh -c 'printf "READY\n" > /run/health/ready.flag'

# Verify contents of the newly created file
docker compose -p health-lab exec -T probe cat /run/health/ready.flag

# Check status after the next probe run
docker compose -p health-lab ps
```

Once the next probe runs, the healthcheck prints `health: READY flag valid` and returns code `0`. Expected:

```text
.State.Status               = running
.State.Health.Status        = healthy
.State.Health.FailingStreak = 0
```

Read history again:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
docker inspect --format '{{range .State.Health.Log}}{{println "START:" .Start "END:" .End "EXIT:" .ExitCode "OUTPUT:" .Output}}{{end}}' "$cid"
```

Among recent runs, you can see **both earlier `ExitCode=1` entries and the new `ExitCode=0`**. As more rounds run, old records are pushed out of the log window. That explains why collecting history promptly matters when debugging intermittent issues.

**Key test:** No container recreation is needed to transition `unhealthy` to `healthy`. The main process keeps running and the probe updates health status automatically based on the new condition.

### 6.6. Step D — break readiness after already being healthy

Change the flag content to an invalid string:

```bash
docker compose -p health-lab exec -T probe \
  sh -c 'printf "NOT_READY\n" > /run/health/ready.flag'

docker compose -p health-lab exec -T probe cat /run/health/ready.flag
docker compose -p health-lab ps
```

When probes run:

1. `grep -qx READY` fails because the file contains `NOT_READY`.
2. The first failing probe increments `FailingStreak` from `0` to `1`. The container can still show `healthy` because `retries=2` has not been reached.
3. After the **next failing run**, `FailingStreak` reaches threshold; health status flips to `unhealthy`.
4. `.State.Status` **remains `running`** because the PID 1 loop has not stopped.

Verify:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
docker inspect --format '{{.State.Status}} / {{.State.Health.Status}} / streak={{.State.Health.FailingStreak}} / restarts={{.RestartCount}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
```

If health transitioned to unhealthy while `RestartCount` remains `0`, that is empirical proof that **Docker restart policies do not trigger solely because a healthcheck fails**.

### 6.7. Step E — recover and re-check

```bash
docker compose -p health-lab exec -T probe \
  sh -c 'printf "READY\n" > /run/health/ready.flag'

# Re-check after a passing probe
docker compose -p health-lab ps

cid="$(docker compose -p health-lab ps -q probe)"
docker inspect --format '{{.State.Health.Status}} / streak={{.State.Health.FailingStreak}}' "$cid"
```

Expected `healthy / streak=0`. Expected transition chain in the lab:

```text
starting
   ↓  flag missing, probe ExitCode=1 twice
unhealthy
   ↓  write READY, probe ExitCode=0
healthy
   ↓  write NOT_READY, probe ExitCode=1 twice
unhealthy
   ↓  write READY, probe ExitCode=0
healthy
```

Throughout the sequence, the container keeps the **same container ID** and the main process stays `running`. That illustrates the distinction between **health state** and **container restart**.

### 6.8. Step F — recreate container and assess history lifecycle

To see that history is bound to a **container ID**, note the current ID:

```bash
docker compose -p health-lab ps -q probe
```

Then deliberately create a new container:

```bash
docker compose -p health-lab up -d --force-recreate --no-deps probe
docker compose -p health-lab ps -q probe
docker compose -p health-lab ps
```

The new ID normally **differs from the old ID**. Because `/run/health` is a fresh tmpfs, the `READY` flag is gone; health starts from its initial state and will turn unhealthy unless you recreate a valid file.

**Do not conclude "Docker lost history without reason."** Health logs belong to a specific container; once the old container is removed during recreation, you can no longer inspect its previous probe records via the new container ID. If long-term history is needed, ship events/metrics/logs outside the container before recreating.

### 6.9. Clean up the lab

```bash
docker compose -p health-lab down
```

The lab uses no named volumes or host bind mounts, only a temporary tmpfs. `down` removes the project's container and network. No need to run `down --volumes` or delete any host directories to clear the health flag.

## 7. Why don't restart policies self-heal unhealthy containers?

Docker has two **different** mechanisms:

1. **Healthchecks** evaluate an application-level condition and update `.State.Health.Status`.
2. **Restart policies** decide whether to restart a container based on process/container lifecycle conditions, not by default on `unhealthy`.

Example:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/"]
      interval: 10s
      timeout: 3s
      retries: 3
```

If the API process **keeps running** while healthcheck requests keep failing, the container can sit in:

```text
Status = running
Health = unhealthy
RestartCount does not increase
```

Setting `restart: unless-stopped` **does not mean Docker kills/restarts whenever the healthcheck reports unhealthy**. Health-based recovery requires a monitoring/orchestration mechanism with a clear, tested policy, or the application itself must detect unrecoverable failure and exit with an appropriate error code. Never blindly kill a container on every brief probe failure, as that can cause restart loops, drop traffic, and obscure investigation.

### 7.1. Distinguish service-level `restart` from `depends_on.restart`

In Compose:

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

- `services.api.restart` is the API container's restart policy.
- `services.api.depends_on.db.restart: true` applies when Compose performs certain **explicit** dependency update/restart operations; it is not a general rule saying "whenever DB is unhealthy, restart API."
- `condition: service_healthy` asks Compose to wait for the DB to report healthy before starting the API per the dependency condition. It does not guarantee the DB stays healthy forever afterward.

In multi-service apps, add **timeouts, retries, circuit breakers, or reconnect logic** for runtime dependency loss; do not rely entirely on startup order.

### 7.2. Distinguish `restart` from `up` when editing a healthcheck

If you change:

```diff
 healthcheck:
-  interval: 10s
+  interval: 5s
```

then `docker compose restart api` **is not a reliable way** to apply the new `healthcheck` configuration from YAML, because that command restarts the existing container. Use:

```bash
docker compose config --quiet
docker compose up -d api
```

Compose reconciles the effective configuration and recreates the container when needed. Use the exact same project name, `-f` files, and variable sources as the real environment. Afterward, inspect `.Config.Healthcheck` to verify the new container's probe definition.

## 8. How do `up --wait` and `depends_on: service_healthy` use health status?

### 8.1. Waiting for a service to be healthy before continuing

With Compose V2 supporting `--wait`:

```bash
docker compose -p health-lab up -d --wait --wait-timeout 30 probe
```

This tells Compose to wait until the service reaches **running/healthy** per `up --wait` policy. For a service **with a healthcheck** like `probe` in the lab, completing successfully requires the probe to reach `healthy`; if the `READY` flag is missing on a fresh container, the command fails or hits the timeout.

That is why we **did not use `up --wait` in Step A of the lab**, where we intentionally designed the healthcheck to fail for observation.

For services without a healthcheck, `running` can satisfy `up --wait`. Thus `--wait` **does not** invent a readiness probe for your application.

### 8.2. `depends_on: service_healthy` requires the dependency's probe

Example where an API depends on Redis:

```yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/api:1.0   # Illustrative image
    depends_on:
      cache:
        condition: service_healthy
```

Compose waits for `cache` to reach `healthy` before launching `api` per the dependency. This differs from `service_started`, which only waits for the dependency container to start.

**Limitation:** `redis-cli ping` returning PONG does not prove the API has proper Redis permissions, required data, or permanently stable connections. If Redis turns unhealthy later, Compose does not automatically fix broken connections inside the API; the app needs retries/timeouts and monitoring.

### 8.3. `docker compose wait` is not a tool for waiting on healthy

`docker compose wait probe` **waits for the container to stop**, not for health status to become healthy. Never run this on a long-running web server and assume it hung. For finite jobs, `wait` can be useful to wait for job completion, while still inspecting the job's exit code.

| Goal | Suitable tool/method |
| --- | --- |
| Observe current health state | `docker compose ps`, `docker inspect .State.Health.Status` |
| View most recent probe runs | `docker inspect .State.Health.Log` |
| Wait for stack to reach running/healthy | `docker compose up -d --wait` with proper healthchecks |
| Wait for a dependency to become healthy before starting | `depends_on: condition: service_healthy` |
| Wait for a job to finish | `docker compose wait` or appropriate job/exit-code command |
| Track long-term history | Metrics/events/logging systems and application monitoring |

## 9. Distinguishing probe history from state-transition events

Each probe run normally adds an entry to recent `.State.Health.Log`, yet **not every probe emits a `health_status` event**. Health status events mainly matter when the aggregate result changes state, such as `starting → healthy` or `healthy → unhealthy`.

To watch container events in real time, from another terminal you can run:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
docker events --filter "container=$cid"
```

Keep this terminal open while toggling the flag in the lab; watch for `health_status: healthy` and `health_status: unhealthy` event lines during transitions. Stop watching with **Ctrl+C**.

You can request events from an earlier window, e.g.:

```bash
docker events --filter "container=$cid" --since 10m
```

However, the daemon does not guarantee storing an infinite historical event log; retrieval depends on retention windows and daemon state. If you need traceability days later or after containers are recreated, push events/metrics/logs to a centralized observability system.

### Which sequence should guide investigation?

```mermaid
flowchart TD
    A["Compose ps: unhealthy"] --> B["Inspect .State.Status and .State.Health.Status"]
    B --> C["Inspect .State.Health.Log"]
    C --> D{"What do Output and ExitCode suggest?"}
    D -->|Command missing / permission error| E["Fix probe/image"]
    D -->|Connection refused / timeout| F["Check listener, readiness, network, dependency"]
    D -->|HTTP 5xx / data not ready| G["Check app logs, DB, migrations"]
    E --> H["Edit Compose/Dockerfile, reapply with up"]
    F --> H
    G --> H
    H --> I["Observe healthy and new history"]
```

In real investigations, also inspect `docker compose logs`, environment variables, secrets, service DNS, host/container ports, volume data, and resource limits. A probe entry gives you a **clue**, not necessarily the root cause.

## 10. Tricky cases: wrong healthcheck, timed-out probes, and start period

### 10.1. Probe fails due to missing tool while app still serves

Suppose an image lacks `curl` yet Compose declares:

```yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/"]
```

If the shell reports `curl: not found`, the healthcheck fails repeatedly and the container turns `unhealthy` **even while the HTTP server serves traffic normally**. The fix is not raising `retries` indefinitely; pick a check using a tool that actually exists, or bundle a small readiness command from the application.

### 10.2. Always-passing probe masks failures

```yaml
healthcheck:
  test: ["CMD-SHELL", "echo ok"]
```

This command almost always returns exit code `0`, so the container turns `healthy` quickly without measuring serving capability. **Healthy has little value when the probe checks the wrong target.** Prefer a `/ready` endpoint or lightweight operation aligned with the service's startup and usage goal.

### 10.3. Probe takes too long

With:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/"]
  timeout: 2s
  retries: 3
```

If the check exceeds `timeout`, Docker marks the probe run failed. `Health.Log` helps compare `Start` and `End`; output may indicate the probe was terminated on timeout. Do not assume this slowness always means the app died; the host may be CPU/I/O-saturated or the readiness endpoint may depend on too many services.

Healthchecks should be **fast, bounded, and low-side-effect**. Never run migrations, scan the entire database, or call a slow external API on every round unless it truly reflects the readiness condition being checked.

### 10.4. `start_period` is not a fixed wait duration

Example:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /run/app/ready"]
  interval: 5s
  timeout: 2s
  retries: 3
  start_period: 30s
```

`start_period: 30s` gives a grace window for startup failures, without forcing Docker to **wait a full 30 seconds before allowing healthy**. If a probe passes early, the container reaches healthy early. After one passing probe within the start period, subsequent failures can begin counting under Docker's rules.

Do not use `start_period` as a blind "sleep waiting for the database" with no signal. Pick a probe that genuinely detects readiness, combine it with `depends_on: service_healthy`, and build retries into the application.

### 10.5. Changing healthchecks can expose config and secret errors

Runtime variables may be interpolated from `.env` or `--env-file`. If a healthcheck uses passwords/tokens, printing full `docker compose config` or `Health.Log.Output` can inadvertently leak sensitive information. Avoid placing secrets directly inside probe commands or output; favor self-checks that do not print credentials.

If a service is configured via `environment` or `secrets`, do not assume the probe automatically shares every value/path identically with the main program. Verify secret files are mounted and the probe user has read permission when genuinely needed.

## 11. Check patterns for databases and web services

### 11.1. PostgreSQL: accepting connections does not mean migrated

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: training_only_change_me
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

volumes:
  db_data:
```

This is an **illustrative example**, not a secure production password setup. `pg_isready` indicates PostgreSQL is ready to accept connections per the written check. It does not prove application migrations completed, tables exist, or the business user has sufficient read/write privileges.

If the database is `running (unhealthy)`:

1. Read `.State.Health.Log` to see what code and output `pg_isready` returned.
2. Check `docker compose logs db` to see if the container is initializing, recovering WAL, hitting permission errors, or facing storage issues.
3. Inspect whether the named volume `db_data` holds existing data; do not delete it just to make the DB boot "clean."
4. Check CPU, disk, network, and image/schema compatibility.

**Never run `down --volumes` as a knee-jerk fix.** That can wipe real data; rely on verified backup/restore/migration workflows.

### 11.2. Web: checking requests at the container port

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 2s
      retries: 5
```

The probe runs **inside the container**, so it calls port `80` (the container port), **not host port `8080`**. Host port mapping serves traffic from the Docker host; the healthcheck does not need to go out to the host and loop back in.

If the app only binds `127.0.0.1` inside the container, a `localhost` probe can succeed while another service on the same Compose network **cannot reach** the app over the container IP. Verify it listens on `0.0.0.0`/the proper IP and test requests from **another container on the same network**, rather than trusting an internal loopback check alone.

### 11.3. Using health results in CI and integration

A solid CI workflow typically:

1. Builds/pulls the right images, using an isolated project name to avoid container/network/volume collisions.
2. Runs `docker compose up -d --wait --wait-timeout ...` for services with useful healthchecks.
3. Checks status and `Health.Log` if readiness fails; preserves logs for root-cause analysis.
4. Runs migrations/seeds/tests separately; uses the **actual test exit code** to evaluate the pipeline.
5. Cleans up the project in a `finally/always` step without letting cleanup mask test failure codes.
6. Preserves data/volumes needed for investigation or backups per policy; never deletes production data.

Healthchecks serve as a **gate signal** in this flow, not a complete business test suite. CI still needs to verify service-to-service connectivity via service DNS and container ports, schema/database state, secrets, and volume paths.

## 12. Diagnosis table by status and probe history

| Symptom | Likely interpretation | Next investigation step |
| --- | --- | --- |
| `running / starting` after `up` | Newly created container, probe not yet confirmed | Inspect `start_period`, `interval`, `Health.Log` entries |
| `running / unhealthy` with `ExitCode=1` | Probe failed enough consecutive times | Read `Output` and compare against application logs |
| `unhealthy` while app still serves HTTP | Probe targets wrong endpoint/tool/permissions | Re-run exact check inside container, fix probe |
| `healthy` yet business API fails | Probe too shallow or missing dependency check | Test real endpoint, DB/schema/auth, improve readiness |
| `FailingStreak=1` yet still `healthy` | Below `retries` threshold | Observe next round; do not assume already unhealthy |
| `unhealthy` then automatically `healthy` | A later probe succeeded | Check recent logs, correlate with dependency recovery |
| `unhealthy` while `RestartCount` stays flat | PID 1 still running; restart policy does not default to health | Check `.State.Status`/app logs; design controlled recovery |
| `.State.Health` missing | No effective healthcheck | Inspect `.Config.Healthcheck` and Compose model |
| `Output` says `sh/curl/wget: not found` | Probe command missing in image | Use an available tool or app-provided probe |
| `Output` says connection refused | App listener not open yet, wrong port, wrong IP | Check container port, command, startup duration |
| `Output` says timeout | Probe too slow, resource shortage, hanging dependency | Compare `Start/End`, CPU/RAM/I/O, timeout, and endpoint |
| `Health.Log` only shows recent entries | Docker only keeps recent health history | Use centralized events/metrics/logs for long-term investigation |
| Previous errors gone after `up --force-recreate` | Container ID changed; old history gone from new container | Collect logs/events before recreating |
| `docker compose logs` lacks probe error messages | Probe output lives in `.State.Health.Log` | Use `docker inspect` to read history |
| Edited healthcheck YAML then only ran `restart` | New container config not applied | `docker compose config` then `up -d` |
| DB healthy yet API fails to start | Possible missing migration, wrong `depends_on`, or broken app image | Inspect dependency graph, job completion, API logs |

### Recommended investigation flow

```text
1. docker compose ps -a
          |
2. docker inspect: .State.Status + .State.Health.Status
          |
3. docker inspect: .State.Health.FailingStreak + .State.Health.Log
          |
4. Correlate Start/End/ExitCode/Output with docker compose logs
          |
5. Confirm probe runs in the exact image/container
          |
6. Check app listener, service DNS, env vars, secrets, volumes, resources
          |
7. Fix root cause and run docker compose up to apply if config changed
          |
8. Observe new history and run smoke/integration tests
```

When using `docker inspect` or `docker compose config` in production, avoid posting outputs containing tokens, passwords, or sensitive addresses in public channels.

## 13. Self-check exercises

### Question 1. Are running and unhealthy contradictory?

`docker inspect` returns:

```text
.State.Status = running
.State.Health.Status = unhealthy
.RestartCount = 0
```

**Question:** Is Docker misreporting because a container cannot be both running and unhealthy?

**Answer:** No. `running` describes the main process still active; `unhealthy` describes the probe streak failing. `RestartCount=0` also makes sense because restart policies do not automatically restart a container solely due to unhealthy.

### Question 2. FailingStreak below threshold

A service uses `retries: 3` and is currently `healthy`. One probe just failed, `FailingStreak=1`. Must health status immediately become unhealthy?

**Answer:** No. After one failure, health can stay `healthy` while below the failure threshold. If the next probe passes, the failure streak resets; if failures continue up to threshold, health then flips to unhealthy.

### Question 3. Incomplete history

You know a container has run for hours, yet `.State.Health.Log` only contains a few entries from the last minute. Was the healthcheck only turned on a minute ago?

**Answer:** You cannot conclude that. Docker only retains a handful of recent probe runs in the health object; older records were evicted. For long-term history, you need centralized metrics/events/logging.

### Question 4. App works yet healthcheck fails

The API returns HTTP 200 when called from a tool on the host. Meanwhile, `Health.Log.Output` shows `curl: not found`. Is increasing `retries` from 3 to 99 the right fix?

**Answer:** No. The probe has a missing-tool error in the image. Use a command available in the image or an app-provided health endpoint/CLI, and apply the new config. Increasing retries only hides or delays recognizing the config bug.

### Question 5. Reading an entry

Given an entry:

```json
{
  "Start": "2026-01-01T10:00:00Z",
  "End": "2026-01-01T10:00:02Z",
  "ExitCode": 1,
  "Output": "connection refused\n"
}
```

**Question:** What can be concluded? Can we confirm the server died?

**Answer:** The probe started at 10:00:00Z, ended at 10:00:02Z, and returned an error. Output indicates connection refused; check the listener/port/startup and app logs. We cannot yet confirm the process died; `.State.Status` could still be `running`.

### Question 6. A passing probe while unhealthy

A container is `unhealthy` because `ready.flag` is missing. You create the file with valid contents and the next probe returns code 0. Is `docker compose restart` required to switch to healthy?

**Answer:** No. Docker updates `.State.Health.Status` to `healthy` based on the passing probe, without needing to recreate the container.

### Question 7. `up --wait` without a healthcheck

An API starts its process immediately but sleeps 20 seconds before binding its HTTP port. The service has no healthcheck. Is `up -d --wait` guaranteed to wait until HTTP is ready?

**Answer:** No. Without a healthcheck, the `running` state can be enough. To wait for readiness, add an appropriate probe or an explicit smoke test step.

### Question 8. Restart policy

A service sets `restart: unless-stopped`. HTTP healthchecks fail repeatedly while PID 1 keeps running. What happens under default Docker restart policy mechanics?

**Answer:** The container can remain `running (unhealthy)` without auto-restarting merely from health failures. You must design intentional recovery mechanisms and build timeouts/retries into the app; do not expect restart policies to handle every readiness fault.

### Question 9. Health status and migrations

`pg_isready` succeeded so the DB is `healthy`, yet the API reports a table does not exist. Is the bug in the healthcheck or the initialization workflow?

**Answer:** `pg_isready` only measures whether PostgreSQL accepts connections. Separate migrations/seeding and a `service_completed_successfully` dependency before the API may be needed; never assume DB health proves schema correctness.

### Question 10. Distinguishing app logs from health logs

`docker compose logs api` shows no `health: not ready` line, yet `docker inspect .State.Health.Log` does. Can that happen?

**Answer:** Yes. Output from healthcheck commands is saved in `.State.Health.Log`, not automatically sent to the main process's stdout/stderr. Check both sources during investigations.

## 14. Checklist for verifying Compose stack health

- [ ] I read `.State.Status` and `.State.Health.Status` **separately**.
- [ ] I know `starting`, `healthy`, and `unhealthy` describe the **healthcheck**, not all container states.
- [ ] I inspect `.State.Health.FailingStreak` and understand the `retries` threshold.
- [ ] I use `docker inspect --format '{{json .State.Health}}'` to read probe history.
- [ ] I know what `Start`, `End`, `ExitCode`, and `Output` mean for each check run.
- [ ] I do not treat the last few entries in `Health.Log` as complete multi-day history.
- [ ] I distinguish application `docker compose logs` from healthcheck command output.
- [ ] I verify the probe tool actually exists in the image, targets the right container port, and checks the right readiness condition.
- [ ] I understand `start_period` is a grace window, not a hard sleep.
- [ ] I know a single passing probe can recover health from unhealthy to healthy.
- [ ] I do not expect `restart: unless-stopped` to auto-restart a container solely for an unhealthy healthcheck.
- [ ] I know `depends_on: service_healthy` coordinates startup, without replacing retries if a dependency fails afterward.
- [ ] I use `up --wait` with proper healthchecks and do not use `docker compose wait` to wait for healthy.
- [ ] I collect events/metrics/logs outside the container when long-term or post-recreate traceability is needed.
- [ ] I do not expose secrets from `config`, `inspect`, or probe output.
- [ ] I do not delete named volumes/production data just because a service is unhealthy; I have backup, migration, and rollback plans.

**Key takeaway:** `running` reflects **process lifecycle**, whereas `healthy`/`unhealthy` reflects **the result of a defined check**. When investigating, inspect **`.State.Health.Status` + `FailingStreak` + `Log`**, especially **`Start`, `End`, `ExitCode`, and `Output`**. Probe history retains only a few recent runs; pair it with application logs, events, and metrics to pinpoint root causes. An `unhealthy` container does not auto-restart merely because you set a restart policy—reliable recovery requires accurate healthchecks, application-level retries, and clear operational plans.
