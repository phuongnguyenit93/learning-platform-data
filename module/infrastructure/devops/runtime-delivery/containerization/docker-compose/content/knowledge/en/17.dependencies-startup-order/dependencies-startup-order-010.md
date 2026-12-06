# Recognizing the Limits of `depends_on` in Guaranteeing Continuous System Availability

When a Docker Compose application comprising `api`, `db`, and `worker` occasionally suffers connection errors after starting up successfully, a common instinct is to add `depends_on` or switch to `condition: service_healthy`. That can **reduce premature startup errors before a dependency is ready**, yet it does not guarantee the database, broker, or API will remain available throughout the system's lifecycle.

Suppose `api` started after `db` became healthy. Ten minutes later, `db` restarts, runs out of resources, drops off the network, or starts rejecting connections. Docker Compose **does not automatically turn `depends_on` into a continuous monitor that stops all clients, heals the dependency, and re-establishes every connection**. Guarantees about *startup order/conditions* differ from guarantees about *continuous availability*.

This lesson belongs to the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to recognize precisely what `depends_on` does and does not do; use healthchecks within their proper scope; verify behavior when a dependency turns `unhealthy`, stops, or is recreated; and then add retries, reconnects, timeouts, failure testing, and operational workflows appropriate for dev/integration-testing stacks spanning multiple services, networks, volumes, environment variables, and secrets.

## 1. Distinguishing Startup Ordering from Continuous Availability

When bringing up a Compose project, there are two completely separate questions:

1. **When may a dependent service start?** For example, create/run `api` only after `db` is healthy.
2. **What happens if the dependency fails later?** For example, `db` loses connectivity for 20 seconds, comes back with a new IP, or starts failing its healthcheck.

`depends_on` primarily answers **the first question** during Compose-orchestrated operations. For the second question, the application and operational tooling need different mechanisms.

```text
DURING STARTUP PHASE                     ONCE THE SYSTEM IS RUNNING

 db: created                              db healthy ───► db unhealthy
        │                                       │              │
 db: started                                    │              │
        │                                       │          api can still
 db: healthy ── depends_on gate ──► api start   │          be running
                                                        │
                                                app retry / reconnect
                                                alert / recovery / failover
```

| Mechanism | Responsibility | Does Not Guarantee |
| --- | --- | --- |
| `depends_on: [db]` | Enforces startup/shutdown ordering by relationship; short syntax corresponds to `service_started` | That DB is ready for queries, let alone resilient to later failures. |
| `depends_on.db.condition: service_healthy` | Waits for `db` to have a healthcheck and reach healthy before starting dependents during orchestrated actions | Continuous monitoring to restart `api` whenever `db` turns unhealthy. |
| `depends_on.migration.condition: service_completed_successfully` | Waits for job to complete successfully before starting downstream services | That the job will re-run whenever the database breaks or schema drifts. |
| `healthcheck` | Supplies container health status based on a defined probe | Fixing the app, proving all APIs/transactions work, or auto-restarting unhealthy containers by default. |
| Service-level `restart: unless-stopped` | Tells Docker Engine to restart the container per policy when its process/container exits under applicable cases | Fixing network errors while the process keeps running or always restarting affected clients. |
| Application retry/reconnect | Enables recovery when dependencies drop temporarily | Eliminating all errors or guaranteeing infinite requests succeed. |
| Monitoring/alerting, backups, failover | Detects and handles long-lived outages beyond a single startup | Provided automatically by Compose via `depends_on` alone. |

**Core takeaway:** `depends_on` is an *initial condition orchestration mechanism*, not an SLA, load balancer, circuit breaker, or continuous self-healing controller.

## 2. Three `depends_on` Conditions and Each One's Limits

### 2.1. `service_started`: Started Does Not Mean Ready

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_started

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
```

This is the long form of the basic startup constraint. `db` starts before `api`, yet on PostgreSQL's initial boot it may still be initializing its cluster and not listening on its port yet. An app that tries the DB once and exits can fail, **even though Compose ordering was completely accurate**.

Short syntax:

```yaml
depends_on:
  - db
```

likewise does not wait for the database to become healthy. Choose short syntax when the dependent only needs the other container started, or when the application can wait/retry on its own without an initial health condition.

### 2.2. `service_healthy`: Waits on One Signal, Not an Eternal Promise

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
```

Compose waits for Docker to evaluate `db` as healthy **when performing dependent service startup**. This improves startup reliability over `service_started` alone, yet still has limits:

- `pg_isready` primarily checks whether PostgreSQL accepts connections; it does not guarantee the `api` account has privileges, the password is right, schemas migrated, or all queries succeed.
- The DB can be healthy when Compose checks it, and fail right as the API makes its first request: a **race condition / time-of-check versus time-of-use**.
- If the DB turns unhealthy after the API starts, Compose does not re-evaluate `depends_on` as a continuous monitoring loop.
- A dependency can be healthy on localhost inside its container while blocked from callers by networks, wrong hostnames/ports, TLS, or secrets; a local healthcheck does not prove **the API-to-DB connection path** works.

Never use `condition: service_healthy` on a service without an appropriate healthcheck expecting Compose to guess readiness. Verify real outcomes with `docker compose ps` and dependency logs.

### 2.3. `service_completed_successfully`: Waits on a One-Shot Job, Does Not Keep Services Healthy

A migration job that finishes and exits `0` can serve as a startup condition for `api`:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: alpine:3.20
    command: ["sh", "-ec", "echo 'migration placeholder'; exit 0"]
    restart: "no"
```

Compose waits for `migrate` to complete successfully during the relevant orchestration run. If the schema is altered later by another action, `depends_on` **does not turn this job into a continuous schema watcher**. Manage versions and run migrations through a controlled pipeline.

`service_completed_successfully` is unsuitable for waiting on a continuously running server; a normal server process never exits `0` while serving. Distinguish **finite jobs** from **long-running services**.

## 3. Container Status, Healthchecks, and Application Behavior Differ

A container can be `running` while the app is not ready or cannot handle a specific request type. Conversely, an overly strict healthcheck can mark a container `unhealthy` while parts of the service still respond.

| State / Observation | Valid Conclusion | What Cannot Be Concluded Yet |
| --- | --- | --- |
| Container `running` | PID 1 has not exited; container is running | HTTP, DB, queues, or all dependencies are ready. |
| Healthcheck `starting` | Docker has not reached healthy/unhealthy verdict per probe config | Guaranteed to turn healthy after a fixed time. |
| Healthcheck `healthy` | Recent probes satisfied the healthcheck condition | All business operations, permissions, and caller networking work. |
| Healthcheck `unhealthy` | Consecutive probes failed per configured threshold | Main process is dead or every endpoint is unreachable. |
| `docker compose up -d` returns `0` | Deployment command completed per CLI semantics and chosen flags | System will keep serving future requests forever. |
| API smoke test passes once | Tested path worked at that point in time | Zero future downtime. |

### Healthchecks Must Measure What You Need to Know

For example, a database may pass `pg_isready` while business tables do not exist yet. An API may return `200` on `/health` even when its DB connection pool is exhausted. Some systems deliberately treat an API as **degraded yet servable** at one level while enforcing stricter readiness probes separately.

Healthcheck design should answer specifically:

1. **Purpose:** checking process liveness, request readiness, or a critical business workflow?
2. **Scope:** does the probe check localhost or actually test from the caller network?
3. **Frequency and timeouts:** do `interval`, `timeout`, `retries`, and `start_period` match startup duration and normal latency?
4. **Impact:** is the probe safe, lightweight, and read-only? Heavy healthchecks can worsen overload incidents.
5. **Independence:** does the API's probe require DB/worker to be healthy at all times, accidentally creating a readiness cycle?

Healthchecks only emit a signal for humans or orchestrators. **Docker Engine does not restart containers by default simply because they enter `unhealthy` state.** A container can keep running, serve partial traffic, or continuously return errors until another recovery mechanism acts.

## 4. Do Not Confuse Three Kinds of "Restart"

The word `restart` appears in multiple places with different semantics:

### 4.1. `services.api.restart`: Engine-Enforced Container Restart Policy

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    restart: unless-stopped
```

`restart: unless-stopped` is a container policy: when the process exits and policy conditions hold, Docker Engine may restart the container. Yet if the API keeps running in a loop while every DB request fails, the policy does not fix the connection pool or force a restart just because the DB is unhealthy.

### 4.2. `depends_on.db.restart: true`: Compose-Orchestrated Dependency Updates

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 8
```

In Compose V2 versions supporting it, `depends_on.db.restart: true` can make Compose restart `api` after an **intentional Compose-orchestrated dependency update or restart**. This is not a Docker Engine restart policy and **does not apply when Docker Engine auto-restarts DB after a crash**.

Even when API restarts from an explicit Compose operation, that **does not prove** API has recovered all requests or data. Verify with probes, logs, and smoke tests. Verify feature support and exact behavior against your `docker compose version`.

### 4.3. `docker compose restart api`: Restarting the API Container Itself

`docker compose restart api` stops and starts the existing container again. It does not automatically re-read changes to `environment`, mounts, networks, or images in YAML to update the container's configuration. When editing Compose configuration and applying changes, run `docker compose up -d api` so Compose evaluates recreation, or `--force-recreate` when explicitly forcing a new container.

| Scenario | What to Expect from `depends_on` | What Else Is Needed |
| --- | --- | --- |
| First `up`, DB not healthy yet | API with `condition: service_healthy` waits during Compose operation | DB healthcheck must genuinely test readiness. |
| DB loses network after API started | No continuous re-execution of all dependency conditions | Retry/reconnect, timeouts, alerts, and DB recovery. |
| DB `unhealthy` while process keeps running | Neither API nor DB auto-restarts by default solely from health status | Investigate probe, logs, saturation, and business impact. |
| Engine auto-restarts DB after crash | `depends_on.restart: true` does not guarantee API restarts | Client tolerates short faults and reconnects. |
| Operator updates DB image/config via Compose | Dependent may restart per `depends_on.restart: true` if supported and applicable | Verify CLI version behavior; test API post-deploy. |
| API environment changes on host | `depends_on` does not inject new variables into existing containers | Recreate API after reviewing `config`. |

## 5. Lab: Unhealthy Backend Does Not Automatically Stop Client

This lab cleanly demonstrates two **post-startup** events:

- Deleting a readiness marker file causes `backend` to turn `unhealthy` **while its HTTP server continues returning `200`**. The client keeps working.
- Actually stopping the backend container causes the client to hit connection errors. Once the backend starts back up, the retrying client self-recovers **without `depends_on` continuously watching or restarting the client**.

The lab uses only `python:3.12-alpine`, Python's standard library, two Compose services, and the default network. No published ports, custom Dockerfiles, private registries, secrets, or volumes are needed. First-time image pull may be required; needs Docker Engine/Desktop and Docker Compose V2 supporting `depends_on.condition: service_healthy`.

### Step 1 — Create `compose.yaml`

In a dedicated practice directory, create a single `compose.yaml` file:

```yaml
services:
  backend:
    image: python:3.12-alpine
    command:
      - sh
      - -ec
      - |
        echo "backend warming up"
        sleep 3
        : > /tmp/ready.flag
        exec python -u -m http.server 8000 --bind 0.0.0.0
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import os, urllib.request; assert os.path.isfile('/tmp/ready.flag'); urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 3
      start_period: 5s

  client:
    image: python:3.12-alpine
    depends_on:
      backend:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        from datetime import datetime, timezone
        import time
        import urllib.request

        while True:
            now = datetime.now(timezone.utc).isoformat()
            try:
                with urllib.request.urlopen("http://backend:8000/", timeout=2) as response:
                    print(f"{now} OK HTTP {response.status}", flush=True)
            except Exception as exc:
                print(f"{now} ERROR {type(exc).__name__}: {exc}", flush=True)
            time.sleep(2)
```

Meaning:

1. `backend` waits a few seconds, creates `/tmp/ready.flag`, and starts Python's HTTP server on `0.0.0.0:8000`.
2. Backend's healthcheck verifies **both the marker file** and **an HTTP request to localhost inside backend**. Deleting the marker fails the healthcheck even while HTTP keeps answering.
3. `client` waits for backend healthy during initial `up`, then calls `http://backend:8000/` via service name and **internal port**.
4. `client` runs a loop with timeouts and error handling. It **does not exit when a request fails**; on the next iteration, a new connection is opened.
5. `depends_on.backend.restart: true` is omitted in the lab to clearly observe that stopping/starting backend does not replace the client container.
6. No `ports` are declared because the two containers talk on the default network, not from the host. No named volume is declared because `/tmp/ready.flag` is temporary test data.

`python -u` flushes logs continuously for easier observation. In real projects, logs should carry request/correlation IDs and avoid sensitive data; the lab uses no secrets.

### Step 2 — Validate Config and Bring Up the Stack

```bash
docker context show
docker compose version
docker compose -p depends-runtime-lab -f compose.yaml config --quiet
docker compose -p depends-runtime-lab -f compose.yaml config
docker compose -p depends-runtime-lab -f compose.yaml up -d
docker compose -p depends-runtime-lab -f compose.yaml ps -a
```

Initially backend boots after its `sleep` and becomes healthy; Compose waits for the condition before starting client. Run:

```bash
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=25 backend client
docker compose -p depends-runtime-lab -f compose.yaml ps -q client
```

Record the **client container ID**. Client logs show lines like:

```text
2026-...+00:00 OK HTTP 200
2026-...+00:00 OK HTTP 200
```

Timestamps are illustrative, not exact timing values. If client has not started yet, check backend's status/healthcheck and logs; never downgrade `depends_on` to short syntax just to bypass a failing healthcheck.

### Step 3 — Force Healthcheck Failure While Keeping HTTP Alive

Once backend is healthy, **delete only the marker file inside the lab container**:

```bash
docker compose -p depends-runtime-lab -f compose.yaml exec -T backend \
  sh -c 'rm -f /tmp/ready.flag'
```

After enough probe intervals for the status to update, inspect:

```bash
docker compose -p depends-runtime-lab -f compose.yaml ps
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=15 client

docker compose -p depends-runtime-lab -f compose.yaml exec -T client \
  python -c "import urllib.request; print(urllib.request.urlopen('http://backend:8000/', timeout=2).status)"
```

Key observations:

- `backend` transitions to `unhealthy` **per the healthcheck definition** because `/tmp/ready.flag` is gone.
- `client` stays `running` and keeps receiving `HTTP 200` from backend because the Python server was never stopped. Client's container ID does not change.
- `depends_on.condition: service_healthy` **does not freeze a running client** when the backend's healthcheck status changes.

This intentionally highlights the gap between a **health signal** and **ability to serve specific requests**. In real products, healthchecks must express readiness matching the service contract; never use meaningless marker files as production healthchecks.

Restore the marker for the next step:

```bash
docker compose -p depends-runtime-lab -f compose.yaml exec -T backend \
  sh -c 'touch /tmp/ready.flag'

docker compose -p depends-runtime-lab -f compose.yaml ps
```

After passing probes, backend turns healthy again. Compose does not need to recreate client just because health status changed.

### Step 4 — Actually Stop Backend: Client Must Face Network Errors Itself

```bash
docker compose -p depends-runtime-lab -f compose.yaml stop backend
docker compose -p depends-runtime-lab -f compose.yaml ps -a
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=25 client
docker compose -p depends-runtime-lab -f compose.yaml ps -q client
```

When backend is stopped, new client attempts produce `ERROR` lines—the exact error may be DNS lookup failure, connection refused, or timeout depending on timing and environment. **Do not insist on one specific error string**: what matters is that requests to backend fail while the client container **stays running** with the same ID.

At this point, `depends_on` does not restart backend, pick another backend, or restart client. The client's Python loop is what **keeps the process alive and retrying** instead of crashing on the first error.

### Step 5 — Start Backend Again and Watch Client Recover

```bash
docker compose -p depends-runtime-lab -f compose.yaml start backend
docker compose -p depends-runtime-lab -f compose.yaml ps -a
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=35 client
docker compose -p depends-runtime-lab -f compose.yaml ps -q client
```

Once backend runs again and the HTTP server listens, new client attempts shift from `ERROR` back to `OK HTTP 200`. `start backend` **does not recreate** a brand-new backend container; it starts the existing container. Client recovers without restarting either because the test code actively opens fresh requests and handles errors.

Compare the client ID recorded before and after stopping and restarting backend. If the ID changed, check whether another operation (such as `up --force-recreate` or runtime policy) acted outside the lab procedure.

### Step 6 — Clean Up the Environment

```bash
docker compose -p depends-runtime-lab -f compose.yaml down
```

The lab uses no named volumes, so no Docker volume data needs preserving. In real stacks, never run `down --volumes` or delete databases just to fix readiness bugs; back up and confirm impact before running destructive commands.

## 6. When Are Startup Dependencies Still Needed?

Do not misinterpret the limits of `depends_on` as "drop `depends_on` altogether." It provides clear value when **conditional startup ordering** is needed:

| Situation | Appropriate Configuration | Why Another Mechanism Is Still Needed |
| --- | --- | --- |
| API needs DB accepting connections initially | `condition: service_healthy` with accurate DB healthcheck | After startup, DB can still drop off network; needs retries/reconnects. |
| Worker needs broker ready | `condition: service_healthy` if broker has a sensible healthcheck | Queue can lose leader or drop connections later. |
| API requires migrated schema | `service_completed_successfully` on migration job | Migrations need versioning/idempotency, and schema can change independently. |
| Web frontend can serve assets even if API is slow | May not need to block web on API; design degraded UI | Browser needs API error handling and proper timeouts/retries. |
| Sidecar only needs main service started | `service_started` if matching requirements | Sidecar must tolerate main service restarts. |
| Optional debug utility | Consider profiles/`required: false` if CLI supports it | Optional dependencies are not availability guarantees. |

A common mistake is abusing `depends_on` to declare **every mutual call relationship**. Two services may communicate bidirectionally at runtime without needing to wait for each other to be healthy before starting. Forcing them to wait on each other creates dependency cycles or readiness deadlocks.

### Avoiding Cross-Dependency Healthcheck Deadlocks

```text
api healthcheck only passes if it reaches worker
worker only starts when api is healthy
               │
               ▼
       Both wait on each other; neither progresses
```

The solution is usually keeping healthchecks focused on **the service's own core capability**, letting services start at an appropriate functional level, and retrying missing peers. If a dependency is genuinely mandatory to serve requests, define a clean startup gate for that dependency while keeping the application resilient once past the gate.

## 7. Designing Clients That Tolerate Post-Startup Dependency Failures

In real products, a client connecting to a DB/API/broker must have a clear plan for temporary disconnections; the lab above shows only the bare minimum.

### 7.1. Explicit Timeouts and Bounded Retries

A request can hang indefinitely without timeouts; conversely, infinite retries can pin API threads until callers give up. Choose **connect timeouts**, **read/operation timeouts**, and total retry budgets matching business requirements.

```text
Request to dependency
  ├─ Success → return result
  └─ Error
      ├─ Non-retryable (bad auth, validation error, logic conflict...) → return error
      └─ Recoverable (timeout, transient disconnect, 503...)
          ├─ Time/attempt budget left → wait backoff + jitter → retry
          └─ Budget exhausted → return controlled error, record metrics/logs
```

Never blindly retry **non-idempotent writes**: for example, a payment or order creation may have succeeded on the server while the response timed out. Retries require idempotency keys, transactions, or duplicate-prevention logic matching the domain.

### 7.2. Reconnects, DNS, and Connection Pools

When a `db` or `api` container is recreated, its Docker IP can change. Applications should connect by **service name** on the shared network, such as `db:5432`, without hardcoding container IPs. Yet valid DNS names alone are not enough if a connection pool holds dead sockets. You need:

- Detecting and evicting invalid connections from the pool.
- Opening new connections after errors and re-resolving names per runtime/DNS policy.
- Limiting concurrent requests so all replicas do not reconnect simultaneously when a dependency recovers.
- Separating transient faults from misconfigurations like wrong passwords, certificates, or incompatible schemas.

Never take `nslookup db` succeeding inside a container as proof that the running process's connection pool can currently use the DB.

### 7.3. Backoff, Jitter, Circuit Breakers, and Degraded Mode

Exponential backoff and small jitter prevent hundreds of clients from retrying in lockstep. Circuit breakers can pause requests to a failing dependency temporarily to let it recover. Degraded mode allows non-critical features to keep operating when non-essential dependencies fail.

These mechanisms must fit business requirements:

- A read API may serve still-valid cached data within acceptable staleness limits.
- A worker may pause polling jobs, retry, or route unprocessable jobs to a dead-letter queue.
- For transactions that must not be lost, use confirmations, deduplication, and persisted state before retrying.
- Never let a circuit breaker silently swallow errors without metrics/alerts.

Compose does not provide any of these policies automatically from a `depends_on` edge.

### 7.4. Caller Readiness Must Be Independent of Docker Restart Behavior

An application can return `503 Service Unavailable` on business endpoints or readiness probes when an essential dependency drops while keeping the process alive to retry. In local Docker Compose, that may mark the container unhealthy yet **does not automatically shift traffic away like an orchestrator with load-balanced readiness routing**. A reverse proxy or real orchestration layer must be configured to observe upstream state and drop unservable endpoints if the architecture requires it.

## 8. Evaluating Availability Across Layers, Not Just Healthchecks

A multi-container system must distinguish:

```text
Docker process          Container running?
  │
  ▼
Container probe         Docker healthcheck healthy?
  │
  ▼
Service listener        Port/API responding?
  │
  ▼
Dependency handshake    DB/broker/auth connection valid?
  │
  ▼
Business logic          Real requests succeed?
  │
  ▼
Long-term operations    Error rate, latency, data loss, recovery?
```

Looking only at `docker compose ps`, you can miss an API returning continuous 500s while its container stays running. Calling a `/health` endpoint returning 200 can still miss schema migrations or missing database permissions.

A minimal observability set for dev/integration stacks:

1. **Container state:** `docker compose ps -a` and exit codes when services stop.
2. **Healthchecks:** `starting/healthy/unhealthy` statuses, probe history, and corresponding logs.
3. **Application:** structured logs, request errors, database and queue connections.
4. **Smoke tests over real network:** call service names and container ports from a caller container rather than only curling localhost inside the backend.
5. **Recovery tests:** stop/restart dependencies and verify callers recover without resetting the whole stack.
6. **Data:** check transactions, idempotency, and named volumes/backups when outages can affect persistent state.

For production systems, uptime/SLOs must be measured against real requests and end users alongside alerting and on-call runbooks. A Compose file cannot turn operational properties into guarantees simply by declaring startup dependencies.

## 9. Post-Incident Verification Workflow and Common Misconceptions

| Symptom | Common Misconception | Appropriate Check / Action |
| --- | --- | --- |
| API started after DB healthy yet hits connection errors later | "`depends_on` must keep DB always healthy" | Inspect DB logs, network, pool; add app retry/reconnect. |
| DB unhealthy, API stays running | "Compose broke because it didn't stop API" | Not default `depends_on` behavior; inspect health and actual API handling. |
| DB healthcheck healthy yet API fails login | "Healthy means all credentials work" | DB healthcheck may only check listener; test handshake with API account/privileges. |
| Engine auto-restarts DB, API doesn't restart | "`depends_on.restart: true` is automatic restart cascade" | Does not cover Engine-triggered restarts; needs reconnect. |
| API has `restart: always` yet returns 500s | "Restart policy should fix all errors" | Process is still alive so policy does not trigger; debug app and dependency. |
| After `docker compose restart`, env stays stale | "Restart re-reads YAML/`.env`" | Recreate via `up -d` when changing runtime config. |
| `healthcheck` keeps failing even though business endpoint returns 200 | Wrong probe path, permissions, timeout, or overly strict criteria | Run exact probe command and check logs, adjust readiness criteria. |
| `docker compose up -d` succeeds yet API tests fail | Startup completion proves end-to-end correctness | Run smoke tests and inspect logs/probes. |
| Client uses old backend IP after recreate | Unhandled DNS/service discovery and socket caching | Use service name, evict old connections, reconnect with timeouts. |
| Client retries tightly and overloads backend | Missing backoff/jitter; replicas reconnect in lockstep | Bound retries, concurrency, circuit breakers, and observability. |
| Blocking API startup on worker healthy and worker on API | Dependency cycle / readiness cycle | Drop unneeded edge, move dependency to runtime retries, or split bootstrap. |
| Migration exits 0 yet schema breaks later | "`service_completed_successfully` guarantees schema forever" | Manage migration versions, privileges, backups, and schema tests per release. |

### Diagnostic Commands for the Lab

```bash
# Desired configuration (does not prove runtime stays ready)
docker compose -p depends-runtime-lab -f compose.yaml config --quiet
docker compose -p depends-runtime-lab -f compose.yaml config

# Container states and logs after an outage
docker compose -p depends-runtime-lab -f compose.yaml ps -a
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=50 backend client

# Backend container ID (replace CONTAINER_ID with actual value)
docker compose -p depends-runtime-lab -f compose.yaml ps -q backend
docker inspect CONTAINER_ID --format '{{json .State.Health}}'
```

`docker inspect ... .State.Health` shows probe status and recent history for containers with healthchecks, **without replacing end-to-end business tests**. If probes/logs contain internal URLs, tokens, or passwords, never upload raw output to CI artifacts or public tickets.

`docker compose up -d --wait` (when supported by Compose) waits for selected services to reach running/healthy within CLI-supported limits. Yet `--wait` is also a **one-time deployment synchronization step**, not a monitoring subscription or continuous availability guarantee. After the command finishes, monitoring and recovery are still required.

## 10. Availability Testing Plan for Development and CI

Checking that each service starts successfully is not enough for an integrated stack. An intentional process should have two phases:

### Phase A — Startup Correctness

1. Use the right Compose project name, Docker context, and `-f`/profile set.
2. Run `docker compose ... config --quiet` to catch YAML/interpolation errors.
3. Start services with the right `depends_on` conditions: `service_started`, `service_healthy`, or `service_completed_successfully` as needed.
4. Inspect `ps -a`, healthchecks, logs, and one-shot job results.
5. Run smoke tests across the real network; confirm API/DB/broker serve required operations.

### Phase B — Recovery Correctness

1. Record the caller's container ID and baseline state.
2. Inject a controlled fault on the **right test project**: stop/restart backend, fail a healthcheck, or make backend temporarily unavailable.
3. Confirm the caller **does not rely solely on startup order**: logs bounded errors, stays alive or fails per policy, avoids retry storms.
4. Restore backend; measure caller reconnection and verify real requests succeed again.
5. Verify zero lost or duplicated data, especially on queues and transactions.
6. Clean up resources in the exact project, preserving data/volumes when needed for investigation; never prune the whole daemon.

### Document Expectations Instead of Guessing

| Condition | Expected Test Outcome | Evidence |
| --- | --- | --- |
| DB not ready during `up` | API starts only after health gate if declared | Status/log timeline and healthcheck. |
| DB unhealthy after `up` | API does not vanish solely from a health status change | Container ID and `ps`. |
| Backend actually stopped | Client reports errors during outage without hanging indefinitely | Timeouts and error request logs. |
| Backend returns | Client reconnects within desired recovery budget | HTTP/DB smoke test, latency/retry metrics. |
| Backend recreated, IP changes | Client uses service name and refreshes connections | Observe succeeding requests after recreate. |
| Migration job fails | API blocked from running against unverified schema | Migration exit code, pipeline/dependency check. |
| Env config changes | Container recreated to pick up new config when needed | `config`, container ID, non-sensitive runtime vars. |

Recovery times, retry counts, and timeouts should be chosen from real requirements and load tests, not assumed to fit every system universally. Docker Compose serves development and integration testing well, yet **does not replace the self-healing/high-availability capabilities of a dedicated orchestration platform**.

## 11. Checklist and Self-Check Questions

- [ ] I know `depends_on` only enforces startup/shutdown constraints during Compose actions, without continuously keeping dependencies healthy.
- [ ] I distinguish `service_started`, `service_healthy`, and `service_completed_successfully` based on real startup requirements.
- [ ] I understand `running`, `healthy`, and a passing business request are three distinct forms of evidence.
- [ ] I do not assume an unhealthy container is automatically restarted by Docker.
- [ ] I distinguish `services.<name>.restart`, `depends_on.<dependency>.restart`, and the `docker compose restart` command.
- [ ] I design meaningful healthchecks without creating readiness cycles across services.
- [ ] I implement timeouts, bounded retries, and backoff/jitter, avoiding unsafe retries on write operations.
- [ ] I know applications need reconnects and DNS/connection-pool refreshes when backends are recreated.
- [ ] I test failures **after startup**, not just whether `docker compose up -d` returned successfully.
- [ ] I inspect container state, probes, logs, and smoke tests from caller containers to backends.
- [ ] I do not delete named volumes, expose public ports, or swap secrets carelessly to fix dependency wiring bugs.

**Question 1:** `api` starts after `db` is healthy, and later DB stops. Does Compose automatically stop API? **Not by default**. `depends_on` is not a continuous availability monitor; API must handle connection failures or apply an appropriate failure policy.

**Question 2:** Backend turns `unhealthy` yet still returns HTTP `200` to client. Is this a contradiction? **Not necessarily**. The probe may test a different criterion than a specific request; review the healthcheck definition and readiness meaning.

**Question 3:** Does `depends_on.db.restart: true` guarantee API restarts when the DB container is auto-restarted by Docker Engine after a crash? **No**. It applies to Compose-orchestrated updates/restarts per CLI support, not every runtime failure.

**Question 4:** Why can an API with `restart: always` keep returning 500 errors endlessly when unable to reach the DB? **Because the API process may remain alive**, giving Docker no reason to invoke the restart policy; handle dependencies at the application and monitoring layers.

**Question 5:** Should you automatically retry an order-creation request after a timeout without an idempotency key? **Never retry blindly**. The server may have already created the order before the response dropped, making retries create duplicate data.

**Question 6:** After `docker compose up -d --wait` exits successfully, can you conclude the whole stack will stay available forever? **No**. That is only a deployment-time status check; you need smoke tests, metrics, alerts, and real failure-recovery testing.

**Conclusion:** `depends_on` helps Compose **wait for the right conditions to begin**, without making dependencies immortal or relieving applications from managing connections throughout their lifecycle. For multi-container stacks to run reliably, combine an acyclic startup graph, role-accurate healthchecks, safe timeouts/retries/reconnects, post-startup disruption testing, and proper observation/recovery workflows. That is how to evaluate true readiness rather than inferring it from one successful `up`.
