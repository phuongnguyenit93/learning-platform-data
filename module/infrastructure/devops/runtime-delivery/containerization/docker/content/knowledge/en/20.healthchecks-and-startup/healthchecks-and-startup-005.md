# Limits of healthchecks for restarting standalone containers

An application running in Docker can enter a state where **the process stays alive yet the service cannot serve requests**: the HTTP server stops responding, database connections hang, a worker stops draining its queue, or an endpoint keeps returning errors. Docker supports **healthchecks** to periodically probe container health and report `starting`, `healthy`, or `unhealthy`.

However, there is an important limitation when operating **standalone containers** with Docker Engine:

> **A healthcheck transitioning to `unhealthy` does not automatically cause Docker Engine to restart the container.** Restart policies like `always`, `unless-stopped`, or `on-failure` respond primarily to **the container's main process terminating**, not directly to healthcheck results.

In other words, `healthcheck` is a **status observation signal**, whereas `restart policy` is a **process lifecycle rule**. Achieving service-health-based self-healing requires designing the application, monitoring system, or an orchestrator with appropriate replacement/restart mechanisms—not simply adding `HEALTHCHECK` to a Dockerfile.

This lesson belongs to the **Healthchecks and startup** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects Docker Engine, Dockerfiles, Docker Compose, resources, networking, and secure operations to clarify differences among *alive*, *healthy*, *ready*, inspecting with `docker inspect`, restart mechanics, and common deployment misconceptions.

## 1. Separating process state from health state

A container has at least **two distinct categories of state**:

- **Lifecycle state:** whether the container is created, running, paused, stopped, exited, or restarting; visible via `docker ps` and `.State.Status` in `docker inspect`.
- **Health state:** status aggregated by healthchecks if the container has one configured; visible via `.State.Health.Status`.

The two states combine as follows:

| Lifecycle | Health | Meaning |
| --- | --- | --- |
| `running` | `starting` | Main process is running, healthcheck has not yet confirmed healthy or is initializing |
| `running` | `healthy` | Process is running, recent check met criteria defined by the healthcheck |
| `running` | `unhealthy` | Process is running, yet checks failed past the configured threshold |
| `running` | No health state | Image/container defines no healthcheck or healthcheck is disabled |
| `exited` | Healthchecks no longer running | Main process exited; inspect exit code and restart policy |
| `restarting` | Depends on inspection timing | Docker is executing a lifecycle restart, not proving a healthcheck triggered it |

**`running` does not mean `healthy`**, and **`healthy` does not mean the application meets all business requirements**. A healthcheck only verifies whatever the probe author chose to test.

~~~mermaid
flowchart TD
    A["Is container PID 1 still running?"] -->|No| E["Exited / restart policy may act"]
    A -->|Yes| B["Is a healthcheck configured?"]
    B -->|No| R["Running, no health status"]
    B -->|Yes| C["What do checks return?"]
    C -->|Success| H["Running + healthy"]
    C -->|Initializing| S["Running + starting"]
    C -->|Failed past threshold| U["Running + unhealthy"]
    U -.->|"Does not auto-trigger restart<br/>in standalone Docker Engine"| U
~~~

### 1.1. Three separate questions to ask

1. **Process liveness:** is the main process / PID 1 still alive?
2. **Service health:** do internal checks receive the expected response?
3. **Service readiness:** is the application ready to receive *live traffic* from clients/ingress?

A simple healthcheck can represent one of those questions, yet Docker Engine **does not provide three independent probes with three distinct actions like some orchestrators**. You must define what the healthcheck means based on your application's needs.

### 1.2. The word "unhealthy" can lead to wrong decisions

An operator might see:

~~~text
CONTAINER ID   IMAGE          STATUS
...            demo:1.0       Up 10 minutes (unhealthy)
~~~

`Up` means the container process is still running. `(unhealthy)` means the healthcheck is failing. They **do not contradict each other**.

Blindly running `docker restart` every time you see `unhealthy` can repeat unresolved bugs, drop in-memory data, increase downtime, or mask the real root cause. Analyze the probe and recovery behavior before choosing an action.

## 2. How does Dockerfile HEALTHCHECK work?

A Dockerfile can declare a command for Docker Engine to execute periodically inside the container:

~~~dockerfile
FROM alpine:3.21
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
  CMD test -f /run/ready
CMD ["sh", "-c", "sleep 3600"]
~~~

In this example:

- `CMD ["sh", "-c", "sleep 3600"]` is the **main application process** when the container runs.
- `HEALTHCHECK ... CMD test -f /run/ready` is a **separate check command**, executed periodically while the container is in an appropriate state.
- `/run/ready` is purely an illustrative marker; Docker **does not create this file automatically**.
- If the file remains absent across enough failed checks, the container can transition to `unhealthy`.
- The `sleep` command keeps running and the container **does not terminate** just because the healthcheck fails.

### 2.1. Healthcheck exit codes

Per Docker healthcheck conventions:

| Probe exit code | Interpretation |
| --- | --- |
| `0` | Check succeeded |
| `1` | Check failed |
| `2` | Reserved code; do not use for normal healthcheck logic |

Do not rely on printing `OK` to stdout to mark healthy: the probe's **exit status** is the primary signal.

Example HTTP check using BusyBox `wget` when the image includes that tool:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
~~~

This configuration **only works if the image contains `wget`, the app listens on port `8080`, and it serves `/healthz`**. On `scratch` or distroless images without a shell or tools, shell-style healthchecks will fail to run. Instead provide an appropriate probe binary or let external orchestration/monitoring probe from outside.

### 2.2. HEALTHCHECK is not container ENTRYPOINT

Distinguish:

~~~dockerfile
HEALTHCHECK CMD ...
CMD ...
ENTRYPOINT ...
~~~

- `ENTRYPOINT`/`CMD` defines the container's main process.
- `HEALTHCHECK` defines a program that **observes** state.
- A failing healthcheck command does not send `SIGTERM` or `SIGKILL` to PID 1.
- `HEALTHCHECK` also does not spawn a new container or tell Docker to restart.

For base images inheriting an unsuitable healthcheck, a Dockerfile can use `HEALTHCHECK NONE` to disable it; weigh carefully since that removes an existing monitoring signal.

## 3. Interval, timeout, retries, and start-period

Healthcheck parameters change **how status is evaluated**, not standalone restart rules.

| Parameter | Role | What must NOT be inferred |
| --- | --- | --- |
| `--interval` | Time between healthchecks per Engine scheduling | Not a restart schedule |
| `--timeout` | Maximum wait for a single probe to finish | Not an application request timeout |
| `--retries` | Consecutive failed checks needed to mark unhealthy | Not the number of times Docker restarts |
| `--start-period` | Grace window for failing probes during startup | Does not guarantee the app is ready when it ends |
| `--start-interval` | Special check interval during start period on supporting Engines/Dockerfiles | Does not make standalone containers self-heal |

### 3.1. What does start period mean?

Suppose an application loads a model, opens a database, or runs migrations on startup:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --start-period=45s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
~~~

During the *start period*, failing checks normally **do not count** toward the failure threshold for `unhealthy`. This avoids marking the app broken too soon while initialization is legitimately underway.

**Common pitfall:** if a healthcheck succeeds during the start period, the container may be considered initialized and subsequent failures can count toward the threshold even before the nominal start period expires. Thus `start-period` is not an unconditional failure-immunity window in every situation.

If startup takes over 45 seconds due to system overload, probes may fail past the threshold and mark `unhealthy`. That **still does not make Docker Engine auto-restart a standalone container**.

### 3.2. Probe timeouts should be short and bounded

An HTTP probe querying an overly complex endpoint can hang when a database or secondary service slows down. `--timeout` keeps Docker from waiting forever on the probe command, yet the probe's own application code should also enforce sensible timeouts and exit codes.

Heavy healthchecks such as running full integration tests every few seconds can:

- Consume unnecessary CPU/memory.
- Open excessive database connections or external service requests.
- Cause load amplification across many containers checking together.
- Produce false negatives during brief infrastructure blips.
- Complicate root-cause diagnosis when probes touch too many dependencies.

Healthchecks should be **cheap, scoped, and meaningful**, without stooping to checking a static immutable file when the real goal is verifying serving capability.

## 4. What do restart policies react to?

Docker Engine provides common restart policies:

~~~bash
docker run --restart=no IMAGE ...
docker run --restart=on-failure:3 IMAGE ...
docker run --restart=always IMAGE ...
docker run --restart=unless-stopped IMAGE ...
~~~

These are illustrative syntax snippets—substitute real `IMAGE` and commands. These policies govern action when **a container stops or its main process exits**, depending on conditions.

| Restart policy | When main process exits | When healthcheck reports `unhealthy` while PID 1 stays running |
| --- | --- | --- |
| `no` | Does not auto-restart | **Does not auto-restart** |
| `on-failure[:max-retries]` | May restart on non-zero exit code, up to retry limit | **Does not auto-restart** |
| `always` | May restart when container stops per policy, with exceptions for manual stops | **Does not auto-restart** |
| `unless-stopped` | May restart similarly to `always`, while respecting prior manual stops across daemon restarts | **Does not auto-restart** |

**Core takeaway:** `restart: always` or `--restart=always` **does not mean "restart if unhealthy."**

### 4.1. Only PID 1's exit code matters to `on-failure`

Suppose:

- A probe returns `1` because `/healthz` fails.
- PID 1 keeps running without exiting.

Then `on-failure` **is not triggered by the probe's exit code 1**. Probe exit codes and PID 1 exit codes are completely separate.

Only when the **main process** exits with a non-zero code does `on-failure` have grounds to attempt a restart.

~~~mermaid
flowchart TD
    A["Container running"] --> H{"Healthcheck failed?"}
    H -->|Yes| U["Health = unhealthy"]
    U --> RUN["PID 1 still running"]
    RUN --> WAIT["Docker does not auto-restart solely for unhealthy"]
    A --> P{"Did PID 1 terminate?"}
    P -->|Yes| EXIT["Container exited + exit code"]
    EXIT --> POL{"Does restart policy apply?"}
    POL -->|Yes| RE["Docker restarts per policy"]
    POL -->|No| STOP["Remains exited"]
~~~

### 4.2. Easily overlooked lifecycle rules

- Docker applies restart policies only after a container has **started successfully** per Engine tracking; Docker documentation notes a threshold of running **at least roughly 10 seconds** to avoid tight restart loops on immediate startup crashes.
- `docker stop` is a manual stop. Restart policies normally remain suppressed after a manual stop until started again or specific daemon events occur. `always` and `unless-stopped` differ in behavior after a daemon restart.
- `on-failure` reacts to non-zero exit codes; it is not a policy to restart cleanly exited containers after a daemon restart.
- An OOM-killed or signaled process can leave a non-zero exit code; check `.State.OOMKilled` and `.State.ExitCode` rather than assuming healthcheck restarted the container.
- If a workload mishandles signals/shutdowns, repeated restarts can corrupt or drop data and re-trigger failures.

Verify these rules against your Engine version and deployment scenario; never infer the entire lifecycle from a single healthcheck experiment.

## 5. Key lab: unhealthy while the container stays Up

The goal of this lab is to **prove by direct observation** that a standalone container can turn `unhealthy` while **`RestartCount` stays 0** even with `--restart=unless-stopped`.

Prerequisites:

- Docker Engine running Linux containers.
- Permission to run Docker CLI and pull `alpine:3.21` if not cached locally.
- Do not use real data, production ports, or production environments.
- Use container name `health-standalone-lab-005`; if already taken, change the experiment name consistently.

### 5.1. Check the name before creating

~~~bash
docker ps -a --filter name=health-standalone-lab-005
~~~

If a container with that name belongs to other work, **do not delete or hijack it**. Choose a unique name for the exercise.

### 5.2. Create a container with a guaranteed-failing probe

~~~bash
docker run -d \
  --name health-standalone-lab-005 \
  --restart=unless-stopped \
  --health-cmd='test -f /run/ready' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  alpine:3.21 \
  sh -c 'sleep 3600'
~~~

Explanation:

- `sleep 3600` keeps the container alive and PID 1 running long enough to observe.
- `--restart=unless-stopped` configures restarts when the container exits per policy.
- The healthcheck tests whether `/run/ready` exists; this file **is not created beforehand**.
- Two consecutive failed checks transition health to `unhealthy` once past any startup phase.
- A 5-second interval is short enough for the lab; in production choose based on app and load.

**Note:** PowerShell quoting differs from Bash; commands in this guide use Bash/Linux/macOS/WSL syntax. On PowerShell, adjust quoting for `--health-cmd` if the shell parses it differently.

### 5.3. Inspect results after a few cycles

While the container is running:

~~~bash
docker ps --filter name=health-standalone-lab-005

docker inspect health-standalone-lab-005 \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Restarts={{.RestartCount}}'
~~~

Once enough checks fail, typical output is:

~~~text
State=running Health=unhealthy Restarts=0
~~~

`docker ps` shows:

~~~text
Up ... (unhealthy)
~~~

**This is the central verification:** after the healthcheck transitions to `unhealthy`, the main process stays running and the restart count **does not increase because of the healthcheck**.

Do not assume `Restarts=0` holds forever under all external conditions: if PID 1 exits, the host/daemon changes, or an admin acts, restart count can change. Always verify lab state and logs.

### 5.4. Inspect individual healthcheck records

~~~bash
docker inspect health-standalone-lab-005 \
  --format '{{json .State.Health}}'
~~~

Look for these fields:

~~~json
{
  "Status": "unhealthy",
  "FailingStreak": 2,
  "Log": [
    {
      "Start": "...",
      "End": "...",
      "ExitCode": 1,
      "Output": ""
    }
  ]
}
~~~

This is an **abbreviated sample**, not complete JSON. Docker keeps only a few recent probe records; `FailingStreak` and `Start`/`End` timestamps reflect your actual run. With `test`, `Output` is usually empty, while the exit code indicates failure.

### 5.5. Transition to healthy without restarting

Create the simulated readiness marker inside the container:

~~~bash
docker exec health-standalone-lab-005 \
  sh -c 'touch /run/ready'

docker exec health-standalone-lab-005 \
  sh -c 'test -f /run/ready && echo "ready marker exists"'
~~~

After a probe succeeds, read the state:

~~~bash
docker inspect health-standalone-lab-005 \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Restarts={{.RestartCount}}'
~~~

Output transitions to:

~~~text
State=running Health=healthy Restarts=0
~~~

No `docker restart` is required for health status to change. Docker continues probing and updates health **within the same running container**.

### 5.6. Fail the probe again and verify no auto-restart

~~~bash
docker exec health-standalone-lab-005 \
  sh -c 'rm /run/ready'

docker inspect health-standalone-lab-005 \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Restarts={{.RestartCount}}'
~~~

Inspecting immediately after `rm` may still show `healthy` until the next probe cycle runs. After enough consecutive failures, status returns to `unhealthy`, while `Restarts` still does not increment from health transitions alone.

### 5.7. Clean up the experiment container

~~~bash
docker rm -f health-standalone-lab-005
~~~

Remove only objects created by this lab. Do not run `docker system prune` on shared hosts. If a container is managed by an external self-healing tool outside Docker Engine, that tool may intervene; to verify **pure standalone Docker Engine** behavior, isolate from external watchdogs/orchestrators.

## 6. Why don't restart policies read healthcheck results?

Docker Engine separates two distinct event streams:

| Stream | Primary data | Example actions |
| --- | --- | --- |
| **Process/lifecycle** | PID 1, container status, exit code, stop signal, restart policy | Stop, restart per restart policy |
| **Health assessment** | Probe command, interval/timeout/retries, latest results | Record `.State.Health`, emit health status events |
| **External orchestration/monitoring** | Custom policy, health observation, metrics, dependencies, desired state | Alert, shift traffic, restart, or replace when policy dictates |

A healthcheck reporting `unhealthy` is **an informational signal**. It is not automatically a `docker stop`, `docker kill`, or `docker restart` sent to the daemon.

If Docker Engine blindly restarted every container on probe failure, harmful scenarios would follow: a service running a long migration could be reset mid-flight, a transient dependency blip could cause a restart storm, or a syntax mistake in a healthcheck could repeatedly kill a healthy app. Self-healing policies must reflect error semantics and system goals rather than reacting blindly to `unhealthy` alone.

## 7. Verifying restart policies when PID 1 actually exits

To contrast the two cases, picture a container whose main process exits with a non-zero exit code. With `--restart=on-failure:3`, Docker can attempt restarts per policy once the container has been considered successfully started.

Illustrative example where PID 1 runs long enough and then exits with error:

~~~bash
docker run -d \
  --name exit-policy-lab-005 \
  --restart=on-failure:3 \
  alpine:3.21 \
  sh -c 'sleep 20; exit 42'
~~~

After sufficient execution time, inspect:

~~~bash
docker ps -a --filter name=exit-policy-lab-005

docker inspect exit-policy-lab-005 \
  --format 'State={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'
~~~

This time the restart trigger is **PID 1's exit code 42**, not a healthcheck. `sleep 20` ensures a run long enough for normal restart policy mechanics; actual backoff delays and retry limits depend on Engine and observation timing.

If you prefer not to run this second demo, you can still understand the mechanism from the table in Section 4. This is not a benchmark or pre-executed test in the course environment.

Clean up:

~~~bash
docker rm -f exit-policy-lab-005
~~~

### 7.1. `on-failure` evaluates the main process exit code

**Do not confuse:**

~~~text
Healthcheck returns exit code 1 → container may turn unhealthy, PID 1 keeps running.
PID 1 returns exit code 42       → container exited, on-failure policy may restart.
~~~

Child processes can crash while PID 1 continues running. If a container needs to restart whenever a critical child worker dies, PID 1 or a supervisor must **detect and react appropriately**, rather than waiting for healthcheck failures alone.

### 7.2. Intentionally exiting on truly unrecoverable errors

One design option: upon detecting an **unrecoverable** error, PID 1 intentionally exits with a meaningful error code so a restart policy or orchestrator can handle it. However:

- Separate transient errors (safe to retry) from fatal errors.
- Perform clean shutdown, flushing, checkpointing, and cleanup.
- Include backoff/circuit breakers to avoid tight restart loops while a dependency remains down.
- Never turn **every healthcheck failure** into `kill -9 1`; that risks data loss and hides root causes.
- Pair with metrics and alerting so you know why the app chose to exit.

This works when **application logic itself** has full context to identify an unrecoverable state; it is not a trick replacing comprehensive monitoring.

## 8. Docker Compose: healthcheck and `depends_on` are not auto-recovery

Docker Compose lets services declare healthchecks:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "test -f /run/ready"]
      interval: 5s
      timeout: 2s
      retries: 2
~~~

When running `docker compose up -d`, the service is created with its restart policy and healthcheck. Yet if the probe fails past the threshold while the main process continues running, the container can sit **`unhealthy` without Compose automatically restarting it**.

Compose is not a full orchestrator loop continuously monitoring health and replacing individual containers just because `healthcheck` is configured.

### 8.1. What does `depends_on: service_healthy` actually do?

Another example illustrating startup dependency relationships:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: example-only-not-for-production
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

**`example/api:1.0` and the password are placeholders. Never use this file in production.** On Compose implementations supporting `condition: service_healthy`, Compose waits for `db` to reach healthy before creating/starting `api` during `up`.

Afterward, however:

- If `db` becomes `unhealthy` while `api` is running, `depends_on` **does not restart `db` or `api` solely due to health changes**.
- If `db` restarts or drops connections, `api` still needs proper retry/reconnect logic.
- `pg_isready` checks that the DB server accepts connections at a basic level; it does not prove migrations, schemas, or business data are ready.
- A misconfigured healthcheck lacking proper timeouts/conditions can stall or fail `up`.

### 8.2. `depends_on` `restart: true` is frequently misunderstood

Compose long form can include:

~~~yaml
depends_on:
  db:
    condition: service_healthy
    restart: true
~~~

In supporting Compose versions, `restart: true` inside **`depends_on`** relates to **certain explicit dependency update/restart operations performed by Compose**. It does **not** watch `db`'s healthcheck and restart `api` whenever `db` turns `unhealthy`, nor does it handle every container crash outside Compose commands.

Distinguish:

| Field location | Example | Meaning |
| --- | --- | --- |
| Service level | `restart: unless-stopped` | Container lifecycle restart policy |
| Inside `depends_on` | `restart: true` | Update/restart propagation during specific Compose actions per spec |
| Inside `healthcheck` | `retries: 3` | Probe failure count before marking unhealthy |

None of these three alone creates a "restart container when unhealthy" controller in standalone Compose.

### 8.3. Compose `--wait` is not a self-healing engine

On supporting Compose versions:

~~~bash
docker compose up --wait
~~~

waits for services to reach `running` or `healthy` per project definitions. This is a useful **startup verification** gate for deploy scripts, yet it does not spawn a background controller that restarts unhealthy containers after the command returns.

In CI/CD, you still need tests, log collection, timeouts, clear exit codes, and separate rollback/alerting actions when readiness fails.

## 9. Healthy does not mean every client can reach it

An internal healthcheck often calls:

~~~text
http://127.0.0.1:8080/healthz
~~~

Yet `127.0.0.1` inside a bridge container is **the container's own loopback**. An app bound only to `127.0.0.1` can still return HTTP 200 to the probe, even while peer containers calling `http://service:8080` or host requests to published ports fail to connect.

~~~mermaid
flowchart LR
    P["Internal healthcheck<br/>127.0.0.1:8080"] --> A["App bound only to loopback"]
    P --> H["Docker: healthy"]
    C["Peer container via bridge IP"] -.->|"No listener on bridge IP"| A
    E["Host via published port"] -.->|"Cannot reach container loopback socket"| A
~~~

Therefore:

- **Internal probes** signal that the app answers inside its own namespace.
- **Peer container checks** verify DNS/networking and that the app binds an address serving internal traffic.
- **Host/ingress checks** verify published ports, proxies/firewalls, and routing.
- **Business checks** verify critical dependencies and workflows work.

Never treat a passing `curl localhost` as proof that a production deployment is ready for users.

## 10. Choosing the right probe: liveness, readiness, and dependency health

A healthcheck can target different goals:

| Check | What does it verify? | Risk if used as a restart trigger |
| --- | --- | --- |
| `test -f /run/ready` | Whether a marker file exists | Stale marker may misrepresent real state |
| Very light HTTP `/livez` | Process/HTTP event loop still responds | Can miss broken business logic |
| HTTP `/readyz` | App ready for traffic per defined criteria | Flaky dependencies can trigger rapid toggling |
| DB connectivity check | Whether a dependency is reachable | Network/DB blips turn all apps unhealthy despite restarts not helping |
| End-to-end transaction | Whether a full business flow works | High load, side effects, prone to false positives/negatives if poorly designed |

### 10.1. When NOT to restart?

Suppose an API is running while the external database drops connectivity for a few seconds. Repeatedly restarting the API:

- Cannot fix the database.
- Destroys warm caches, temporary sessions, and in-flight requests.
- Triggers a burst of simultaneous reconnects when the DB recovers.
- Obscures root cause and adds infrastructure load.

In that scenario, the API needs bounded retries, connection pooling, circuit breakers, `not ready` signaling, or clean error responses; **restarting the process is usually unnecessary**.

### 10.2. When CAN a restart help?

If PID 1 enters an unrecoverable state (deadlock, unresettable fatal error, lost internal resources that cannot be reinitialized), restarting can be reasonable **once backed by evidence** and provided that:

- The container restarts idempotently.
- Business data lives in persistent storage rather than the writable layer/`tmpfs`.
- Startup enforces sensible timeouts and retry limits.
- Monitoring catches restart loops.
- Internal faults are separated from external dependency outages.

Restarting is an **operational policy decision**, not a mechanical deduction from a single probe exit code.

## 11. What is needed for self-healing on unhealthy?

Standalone Docker Engine **does not provide health-based restarts** using `HEALTHCHECK` and `--restart` alone. Architectural options depend on system requirements.

### 11.1. Application detects fatal errors and exits cleanly

If an error is truly unrecoverable, the application can choose to exit PID 1 with a non-zero exit code. Then `on-failure` or an appropriate policy handles the lifecycle.

Pros: the app has business context and can flush/clean up before exiting.

Limitations: cannot recover from total process hangs/deadlocks if self-monitoring stalls too, and must guard against restart storms.

### 11.2. External monitoring and conditional remediation

An **organizationally governed** monitoring system or watchdog can observe health events/status and act according to policy:

~~~mermaid
flowchart TD
    A["Docker health status / metrics"] --> B["External monitor"]
    B --> C{"Sustained failure, matches policy,<br/>and restart budget available?"}
    C -->|No| D["Log, alert, wait for recovery"]
    C -->|Yes| E["Collect evidence + issue restart/recreate"]
    E --> F["Re-verify health/readiness"]
    F --> G{"Error cleared?"}
    G -->|Yes| H["Service restored"]
    G -->|No| I["Circuit breaker + escalation"]
~~~

Pros: automation can enforce restart budgets, capture evidence, and alert/roll back. Yet external monitors typically need **Docker API access**, which grants broad host privileges. Never mount `/var/run/docker.sock` into untrusted containers as a default security practice.

**Important:** this is a design pattern; this lesson does not advocate installing blind watchdogs or infinite restart loops on every unhealthy container.

### 11.3. Using an orchestrator with native health/liveness mechanics

Orchestrators like Kubernetes provide dedicated probes and controllers suited to lifecycle management, rolling updates, and desired state. Docker Swarm manages service tasks differently from standalone containers; task replacement and health integration depend on service mode, version, runtime policy, and exact configuration.

Never assume that moving a standalone Docker Compose stack onto Swarm or another orchestrator gives **identical health self-healing behavior**. Read the target platform's docs and configure probes, restart/backoff, rollout policies, and resource requests/limits explicitly.

When a service requires high availability, **a single container and a restart policy are never enough**: the host can die, filesystems can fail, images can fail to pull, or dependencies can suffer broad outages.

## 12. Common pitfalls when writing healthchecks

### 12.1. Probe relies on tools missing from the image

A `scratch` image lacks a shell, `curl`, `wget`, or `test` unless explicitly bundled. `HEALTHCHECK CMD curl ...` can fail due to a **missing binary**, not a broken server.

Proper solutions include:

- Using a small, controlled probe executable bundled in the image.
- Supporting a built-in healthcheck subcommand or endpoint in the app.
- Relying on external monitoring if a minimal image intentionally omits internal probe tools.
- Checking exit codes, stderr, and timeouts rather than looking only at the word `unhealthy`.

Do not add shells/package managers to production images just for convenience if doing so needlessly expands the attack surface.

### 12.2. Probe only runs `ps` or checks PID existence

If PID 1 is alive while the HTTP event loop is deadlocked, a process-existence check reports healthy inaccurately. Choose criteria reflecting real serving capability.

Conversely, if a probe exercises every complex dependency, a brief external DB hiccup marks the app unhealthy even though restarting the app helps nothing.

### 12.3. Probe with side effects

Never use healthchecks to run migrations, purge caches, create accounts, send emails, or execute mutating business transactions. Docker invokes probes **repeatedly**, repeating those side effects unintentionally.

Rule: probes must be **read-only, fast, idempotent**, returning meaningful 0/1 exit codes.

### 12.4. Probe uses localhost while testing the wrong network layer

Internal healthchecks do not test `-p` host ports, reverse proxies, or firewalls. If the goal is blocking releases when users cannot reach the API through ingress, test **from the client's actual vantage point**, not just `wget localhost` inside the container.

### 12.5. Probe timeouts caused by container CPU limits

A container with `--cpus=0.25` or pinned via `--cpuset-cpus` to busy cores can hit **CPU throttling**. Healthchecks can time out under load even when app logic is healthy.

Before deciding to restart, check:

- CPU quotas and effective cpuset.
- `docker stats`, `cpu.stat`, and `nr_throttled` where available.
- Memory/OOM, disk I/O, file descriptors, and networking.
- Probe timeout/interval, startup time, and p95/p99 application latency.

Blindly tweaking healthcheck retries/timeouts can hide real bugs, while frequent restarts worsen CPU contention.

### 12.6. Healthchecks logging sensitive data

Docker stores output from recent healthchecks in the health log, readable by anyone authorized to inspect the Docker API. Never print tokens, passwords, PII, or environment dumps to probe stdout/stderr.

Health commands should not embed credentials directly in the Dockerfile, as image metadata/history exposes them. When probes require authentication, provision secrets safely and keep sensitive values out of visible command arguments.

## 13. Reliable ways to observe healthchecks

### 13.1. Docker inspect

~~~bash
docker inspect CONTAINER_NAME \
  --format 'State={{.State.Status}} ExitCode={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect CONTAINER_NAME \
  --format 'Health={{json .State.Health}}'
~~~

Replace `CONTAINER_NAME` with an actual name or ID. `.State.Health` only exists if the container has a healthcheck; accessing subfields via templates on containers without healthchecks can return nothing or error.

Inspect the applied healthcheck configuration:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'Healthcheck={{json .Config.Healthcheck}}'
~~~

Checking `Config.Healthcheck` catches cases where an image healthcheck was overridden or the command binary does not exist.

### 13.2. Docker ps

~~~bash
docker ps -a --filter name=CONTAINER_NAME
~~~

The `STATUS` column displays `Up ... (healthy)` or `Up ... (unhealthy)`. This is summary info and does not replace health logs and process exit diagnostics.

### 13.3. Docker events

Docker emits **health status events** on transitions, alongside lifecycle events like start, die, and restart. In an appropriate environment you can watch:

~~~bash
docker events --filter container=CONTAINER_NAME
~~~

This command **streams events continuously** until stopped (Ctrl+C). Never run it unbounded in a pipeline without a timeout. When health changes, health events appear; **do not mistake them for restart events**.

For real monitoring, collect metrics/events via authorized APIs or monitoring platforms with proper retention and access controls.

### 13.4. Using health logs to classify errors

From `docker inspect`, inspect:

- `Health.Status`: current status.
- `Health.FailingStreak`: counted consecutive failures under current rules.
- `Health.Log[].ExitCode`: exit codes of recent probes.
- `Health.Log[].Output`: retained stdout/stderr output.
- `Health.Log[].Start` and `End`: execution timestamps.

For example, `wget` returning `Connection refused` points to the server not listening on the expected IP/port; `command not found` means missing tooling; timeouts point to hangs or resource starvation. Never infer a single root cause from `unhealthy` alone.

## 14. Workflow when a container is unhealthy yet does not restart

For a standalone container:

~~~mermaid
flowchart TD
    A["docker ps: Up (unhealthy)"] --> B["docker inspect: Health log + RestartCount"]
    B --> C{"Is PID 1 still running?"}
    C -->|No| D["Investigate exit code, OOM,<br/>restart policy"]
    C -->|Yes| E["Check probe command,<br/>timeout, startup phase"]
    E --> F{"Does probe reflect a real fault?"}
    F -->|No| G["Fix healthcheck, re-test"]
    F -->|Yes| H["Check network, DB, CPU,<br/>memory, I/O, and logs"]
    H --> I{"Can app recover?"}
    I -->|Yes| J["Allow retry/reconnect,<br/>monitor recovery"]
    I -->|No| K["Controlled restart/rollout<br/>decision + alert"]
~~~

### 14.1. Diagnostic command set

~~~bash
# 1. Identify daemon and container
docker context show
docker ps -a

# 2. Separate lifecycle from health
docker inspect CONTAINER_NAME \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect CONTAINER_NAME \
  --format 'Health={{json .State.Health}}'

# 3. Inspect configured restart policy
docker inspect CONTAINER_NAME \
  --format 'RestartPolicy={{json .HostConfig.RestartPolicy}}'

# 4. Inspect logs and resources
docker logs --tail 100 CONTAINER_NAME
docker stats --no-stream CONTAINER_NAME

# 5. Check ports/networks if probe involves HTTP
docker inspect CONTAINER_NAME \
  --format 'Ports={{json .NetworkSettings.Ports}}'
~~~

These commands do not mutate resources; they are safe first steps for investigation. If your Docker context points to a remote daemon, remember which host's logs/ports/hostnames you are observing.

### 14.2. Common symptoms and matching actions

| Symptom | Likely explanation | Next step |
| --- | --- | --- |
| `Up (unhealthy)`, `RestartCount=0` | PID 1 still alive, healthcheck failing | Expected standalone behavior; inspect probe and app |
| `Up (starting)` for too long | Slow startup, failing probe, start period, or dependency | Check `Health.Log`, startup logs, resource limits |
| `unhealthy` right after fixing `/healthz` | Next probe cycle hasn't run yet or config unapplied | Check interval and active container config |
| `unhealthy`, health log shows command not found | Probe lacks required tool in image | Use a probe compatible with the image |
| `unhealthy` while local HTTP returns 200 | Probe checks wrong path/port/host, auth, or exit code | Run the exact probe in the container context |
| `healthy` yet external users cannot connect | Internal probe does not test published port/ingress | Test from real client, check bind address, DNS, firewall |
| Container restarts repeatedly | PID 1 exiting, OOM, signals, policy, or external actor | Check `.State.ExitCode`, `.RestartCount`, events, OOM |
| Compose `depends_on` does not restart downstream when DB turns unhealthy | Startup ordering is not health-based self-healing | Design retries or orchestrator supervision |
| Service becomes unhealthy under high CPU | Probe timing out from throttling, app stall, or contention | Check CPU quota, `cpu.stat`, latency metrics |
| Healthcheck fails on brief DB disconnect | Probe depends on external service | Separate liveness/readiness, bounded retries |
| Unhealthy again after `docker restart` | Root cause remains unaddressed | Gather evidence, debug dependency/configuration |
| Manually stopped container does not auto-restart | Restart policies respect manual stop exceptions | Check stop events/policy, start intentionally |
| Base image healthcheck unsuitable | Inherited legacy probe or runtime override | Inspect `.Config.Healthcheck`, Dockerfile/Compose |
| External watchdog restarts despite Engine not doing so | Additional management agent active | Verify agent/orchestrator logs and permissions |

### 14.3. Preventing restart loops in deployments

If an external system restarts containers on health failures, enforce:

1. **Sustained failure thresholds** (multiple failed probes over time).
2. **Backoff and restart rate caps** within a time window.
3. **Distinguishing local faults from dependency outages** that restarts cannot cure.
4. **Capturing logs/metrics** before destroying the instance.
5. **Readiness and traffic draining** when serving real users.
6. **Post-recovery verification** and alerts on repeated restarts.
7. **Rollback or escalation paths** once self-healing limits are exceeded.

Never allow an unbounded watchdog to restart every `unhealthy` container unconditionally; doing so amplifies outages.

## 15. Other observation limits to keep in mind

### 15.1. Docker sees only what the probe checks

A program exiting 0 with probe logic hitting the wrong endpoint can mark `healthy` even while business logic is broken. A probe exiting 1 due to a brief DNS hiccup can mark `unhealthy` even when the app can recover on its own.

### 15.2. Status lags according to the check schedule

Health state updates on interval/timeout/retries cadence. After a fault occurs, Docker may still show `healthy` until enough consecutive failures elapse. After recovery, it may remain `unhealthy` until the next scheduled probe runs.

Never design systems needing **sub-second reaction** relying solely on multi-second healthchecks when SLOs demand faster cutover.

### 15.3. Healthchecks do not replace metrics and logs

Healthchecks emit a coarse binary/summary signal. Troubleshooting requires request latency, error rates, queue lag, resource metrics, dependency logs, and audit events. A `healthy` container with a 20% business error rate is still an incident.

### 15.4. Healthchecks do not preserve state or back up data

A container recreated under a policy can lose data in its writable layer, `tmpfs` data vanishes on stop/start, and uncommitted in-flight transactions may abort. Healthchecks do not manage persistent volumes, backups, checkpoints, or transaction rollbacks.

## 16. Self-check questions

1. **Does standalone Docker Engine auto-restart a container when health turns `unhealthy`?** No, not solely from healthcheck status.
2. **Does `--restart=always` mean "restart whenever the healthcheck returns 1"?** No.
3. **Whose exit code does the `on-failure` restart policy evaluate?** The container's main process / PID 1, not the healthcheck command.
4. **Why can `docker ps` display `Up (unhealthy)`?** PID 1 is still running while probes have failed past the threshold.
5. **Does `--health-retries=3` mean Docker restarts up to three times?** No; it is the probe failure count before marking unhealthy.
6. **Does `--start-period` make Docker unconditionally ignore all errors for that duration?** Not entirely; if a probe passes during start period, later failures can start counting.
7. **What is `HEALTHCHECK NONE` used for?** Disabling an inherited image healthcheck when justified.
8. **Can a distroless image always use `CMD curl`?** No, if it lacks `curl`/shell.
9. **Does seeing `healthy` prove a host published port works?** No; the probe may check internal loopback only.
10. **What does `depends_on.condition: service_healthy` guarantee?** Startup waiting for dependency health in supporting Compose workflows, not continuous restarts if the dependency turns unhealthy later.
11. **Does `depends_on.restart: true` handle runtime health failures automatically?** No; it applies to explicit Compose actions per spec.
12. **Does `docker compose up --wait` create a background healing controller?** No; it supports startup waiting/verification.
13. **How can you prove an unhealthy container did not restart?** Inspect `.State.Health.Status`, `.State.Status`, and `.RestartCount` via `docker inspect`.
14. **Why can a probe querying a database cause false unhealthies?** Transient dependency blips trigger failure even when the app can retry without restarting.
15. **When might intentionally exiting PID 1 for a restart policy make sense?** When the app confirms an unrecoverable fatal fault and performs clean shutdown first.
16. **Why shouldn't you always run `kill -9 1` on healthcheck failure?** Risks data loss, restart storms, and hiding root causes.
17. **Are Docker health status events equivalent to restart events?** No, they are two distinct event classes.
18. **Why does even a lightweight healthcheck need a timeout?** To prevent hung probes and bound observation cost.
19. **Can a healthcheck fail due to an overly low CPU quota?** Yes; throttling/latency can cause probe timeouts.
20. **What must be added if a service requires continuous self-healing and HA?** Policy-driven monitoring/orchestration, health/readiness, backoff, multiple instances, testing, and rollback plans.
21. **May a probe print tokens to output for debugging?** No; health logs and `inspect` can expose sensitive data.
22. **Why capture logs before restarting?** Restarting can discard failure context and hinder investigation.

## References

- [Docker Docs – Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): statuses, exit codes, timing parameters, and `HEALTHCHECK` syntax.
- [Docker Docs – Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): `--restart`, restart rules, and lifecycle notes.
- [Docker Docs – Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--health-cmd`, `--health-interval`, `--health-retries`, `--restart`.
- [Docker Docs – Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): reading `State`, `Health`, `RestartCount`, and config.
- [Docker Docs – Docker events](https://docs.docker.com/reference/cli/docker/system/events/): lifecycle and health status events.
- [Docker Docs – Compose services healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck): service-level `healthcheck` syntax.
- [Docker Docs – Compose depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on): `service_healthy`, `restart: true`, and startup orchestration semantics.
- [Docker Docs – Docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): running, recreating, and `--wait` mode where supported.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory limits affecting probes and apps.

**Mental model:** **Healthchecks observe** and report `starting`/`healthy`/`unhealthy`; **restart policies react to PID 1's lifecycle**, not automatically to `unhealthy` on standalone containers. `HEALTHCHECK`, `restart: always`, and Compose `depends_on: service_healthy` are **three separate mechanisms**. For real self-healing, design fatal-error rules, retries, monitoring/orchestration, backoff, real-client testing, and data protection before triggering restarts.
