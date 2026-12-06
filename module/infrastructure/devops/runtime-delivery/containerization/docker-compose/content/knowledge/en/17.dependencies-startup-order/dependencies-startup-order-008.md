# Avoiding Dependency Cycles and Order Assumptions Based Solely on YAML Position

When using Docker Compose to build a stack with a database, API, worker, and web frontend, many people place `db` at the top of `compose.yaml`, `api` in the middle, and `web` at the bottom, expecting containers to start in that exact line order. **Position in YAML is not a startup-order contract.** YAML describes configuration; Docker Compose determines dependency relationships from the **graph of services and declared constraints**, not from presentation order.

Another common mistake is making `api` depend on `worker` while also making `worker` depend on `api` because "both services need each other." Then neither service can start first: the configuration forms a **dependency cycle**. Ignoring dependency cycles or merely reordering YAML blocks does not solve the design flaw.

This lesson belongs to the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to read, design, and validate directed acyclic dependency graphs; distinguish "container started" from "application actually ready"; use `depends_on`, `healthcheck`, and one-shot jobs semantically; and handle dependency cycles, race conditions, and startup errors in development or integration-testing environments spanning multiple containers, networks, volumes, environment variables, and secrets.

## 1. Compose Does Not Run Services by YAML Line Position

Consider the following file:

```yaml
services:
  web:
    image: nginx:stable-alpine

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
```

The file is written in the order `web → api → db`. That **does not mean** Compose necessarily starts `web` before `api`, nor that `db` will wait until last. No dependency edge is declared among the three services. Compose can create/start independent services however the CLI and Engine optimize execution, including concurrently or in varying orders across runs.

To express that **`api` needs `db` before starting** and **`web` needs `api`**, declare the relationships:

```yaml
services:
  web:
    image: nginx:stable-alpine
    depends_on:
      - api

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      - db

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
```

Here, the dependency graph is:

```text
db ──► api ──► web
     (edge means "must be started before")
```

Even with `web` placed at the top of the file, Compose still honors `depends_on` when creating and starting services within supported commands. **However, short-syntax `depends_on` only waits for the dependency service to reach its started condition, not for the database/API to become ready to handle requests.** That is the readiness problem addressed in subsequent sections.

### Three Distinct Levels of "Running"

| State Level | Meaning | Example Where It Can Still Fail |
| --- | --- | --- |
| Container created | Docker Engine holds container config and related resources | Process has not started yet. |
| Container started | PID 1 has been started; container can be `running` | PostgreSQL is still initializing data, not accepting connections. |
| Service ready/healthy | Healthcheck or app probe confirms required readiness criteria | Database may drop connections later; healthcheck does not guarantee eternal readiness. |

A `running` service that is not yet `healthy` is normal for a period of time. If `api` starts too early and tries the database only **once**, it can fail even when container creation order is right.

## 2. Dependency Graph (DAG) Instead of an Ordered List

Model each service as a **vertex** and the relationship "service A needs B" as a **directed edge from B to A**:

```text
       db ───────► migration ───────► api ───────► web
        └──────────────────────────────► api
                   └───────────────────► worker
```

A graph may have multiple branches and multiple paths into the same service. What matters is that **no path ever loops back to an already-visited service**. When cycle-free, the graph is a **directed acyclic graph (DAG)** and can be topologically sorted: every service with prerequisites is processed before the services depending on it.

For instance, multiple valid topological orders may exist:

```text
db → migration → api → web → worker
db → worker → migration → api → web
```

Both orders are valid only if `worker` depends solely on `db` and does not need to wait for `migration`. They highlight an important property: **a DAG only enforces mandatory edges**, not a single unique ordering between independent services. If `worker` truly needs the migrated schema, you must declare the `migration → worker` edge as well.

### What Is a Dependency Cycle?

```text
api ──needs──► worker
 ▲               │
 └─────needs─────┘
```

Two services each requiring the other to satisfy startup conditions first is a contradiction. Expressed from dependent toward prerequisite, that is also a cycle. Cycles can be longer:

```text
api → worker → scheduler → api
```

No reordering in YAML can eliminate this cycle. You must **change the dependency architecture**: remove unnecessary edges, split out bootstrap phases, move setup work into a one-shot job, or allow services to start independently and reconnect once peers become ready.

## 3. Short-Syntax `depends_on` and Three Conditions of Long Syntax

### Short Form: Basic Start/Stop Ordering

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      - db

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
```

`api` starts after `db` has started. If the database takes several seconds to create its cluster, user/schema, or open TCP listening, `api` can still encounter `connection refused`. Never treat short-syntax `depends_on` ordering as a connectivity test.

### Long Form: Explicit Prerequisite Conditions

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
      POSTGRES_PASSWORD: "demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
```

Three common conditions:

| `depends_on.condition` | What Does Compose Wait For? | Scenario |
| --- | --- | --- |
| `service_started` | Dependency service has started | Same baseline meaning as short `depends_on`; does not wait for readiness. |
| `service_healthy` | Dependency container has a healthcheck and is evaluated healthy | Database, broker, or HTTP API must be ready before client creation. |
| `service_completed_successfully` | Dependency service terminates with a success exit code | Migration, seed data, or one-shot initialization job. |

For `service_healthy`, the dependency needs a meaningful healthcheck. Never write a healthcheck that always returns `exit 0` just to pass the gate: doing so defeats readiness protection.

For `service_completed_successfully`, the dependency must be a **job capable of terminating successfully**, not a server running `sleep infinity` forever. If the job exits non-zero, the condition is unmet and downstream services are not eligible to start. Older Compose CLIs/plugins may vary in support; check `docker compose version` before using long syntax in CI.

### `restart: true` on a Dependency Edge Is Not the Container Restart Policy

In supporting Compose V2 versions, the following asks Compose to consider restarting the dependent service when the dependency is **explicitly** updated or restarted by Compose:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

This is `depends_on.db.restart`, **distinct** from `services.api.restart: unless-stopped`—the container restart policy enforced by Docker Engine. `depends_on.restart: true` does not mean Compose always restarts API when the database crashes and Docker Engine auto-restarts it. Support and exact behavior depend on Compose version; never use it to replace application-level retries/reconnects.

## 4. Spotting and Breaking Dependency Cycles Early in the Model

### Bad Pattern: Mutually Dependent Services

```yaml
# ANTI-PATTERN: do not run
services:
  api:
    image: alpine:3.20
    depends_on:
      - worker

  worker:
    image: alpine:3.20
    depends_on:
      - api
```

When Compose detects a dependency cycle, commands parsing or launching the project fail with a circular dependency error. Moving `worker` above `api` fixes nothing: both edges still exist.

### Good Pattern: Services Start Independently Then Connect Over the Network

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      WORKER_HOST: worker

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      API_HOST: api
```

Two services can **know each other's hostnames** without blocking each other's startup. Service names resolve on the shared network once endpoints exist; applications need retry/reconnect logic if a peer is not ready yet. `depends_on` is a **startup orchestration constraint**, not a way to declare all business relationships or network connections.

If an API uses a queue worker while the worker calls back to the API to report status, a better approach is usually:

1. Each service starts its core process without waiting for the peer to be healthy first.
2. Outbound connection logic implements retries with backoff and timeouts.
3. Healthchecks measure **the service's own readiness** for the role it provides, avoiding mutual blocking.
4. If a shared preparation step is needed, extract it into a separate bootstrap/migration job and have both services depend on that job instead of cross-depending on each other.

### "Readiness" Cycles Even When YAML Has No Cycle

Even if YAML contains no `depends_on` cycle, applications can create a **logical wait cycle**:

```text
api healthcheck: only healthy after reaching worker
worker startup: waits for api healthy before starting
             │
             └─► Neither can satisfy the condition the other requires
```

In this scenario, inspecting YAML alone for cycles is not enough; examine **healthcheck content and startup logic**. A healthcheck should distinguish:

- **Liveness:** is the process alive and able to keep running?
- **Readiness:** can the service handle the type of requests callers need?
- **Dependency checks:** are upstream systems ready to the required extent?

Do not turn every healthcheck into a full-stack test that forces all services to wait on one another. For services capable of degraded mode, set clear health criteria instead of requiring the entire system to be healthy simultaneously before a service can start.

## 5. Lab: Reordering YAML Blocks While Honoring the DAG

This lab has three services:

- `upstream`: Python HTTP server that intentionally starts **slowly** for a few seconds before passing `service_healthy`.
- `prepare`: one-shot job. It waits for `upstream` healthy, tests calling `upstream`, and writes `ready.txt` into a named volume. The job exits with code `0` on success.
- `app`: background service that only starts after `upstream` is healthy and `prepare` completed successfully; it verifies the initialization marker inside the volume.

**Purpose:** observe Compose orchestrating by relationships rather than YAML block order. Data in the named volume is just a learning marker, not a real password or database.

### Step 1 — Create `compose.yaml`

Create a dedicated practice directory, avoid running against a production Docker daemon, and save the file:

```yaml
services:
  # Intentionally placed first: YAML order does NOT dictate startup.
  app:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        test -f /shared/ready.txt
        echo "app sees initialization marker:"
        cat /shared/ready.txt
        exec sleep 3600
    depends_on:
      upstream:
        condition: service_healthy
      prepare:
        condition: service_completed_successfully
    volumes:
      - demo_state:/shared
    healthcheck:
      test: ["CMD-SHELL", "test -r /shared/ready.txt"]
      interval: 5s
      timeout: 3s
      retries: 5

  # Intentionally placed before upstream: dependency graph still holds.
  prepare:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        wget -q -O /dev/null http://upstream:8000/
        printf 'prepared\n' > /shared/ready.txt
        echo "prepare completed successfully"
    restart: "no"
    depends_on:
      upstream:
        condition: service_healthy
    volumes:
      - demo_state:/shared

  upstream:
    image: python:3.12-alpine
    command:
      - sh
      - -ec
      - |
        echo "upstream warming up..."
        sleep 8
        exec python -m http.server 8000 --bind 0.0.0.0
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 2s
      timeout: 3s
      retries: 15
      start_period: 4s

volumes:
  demo_state:
```

Key explanations:

1. **YAML write order is intentionally `app → prepare → upstream`**, the exact reverse of the desired startup flow.
2. `prepare.depends_on.upstream.condition: service_healthy` creates edge `upstream → prepare`. Python server runs `sleep 8`, creating a window where the container is running yet HTTP is not ready.
3. `app` waits for both `upstream` healthy and `prepare` completed successfully. These are edges `upstream → app` and `prepare → app`.
4. `prepare` writes the marker to named volume `demo_state`; `app` reads the same volume. Named volumes are managed by Docker and survive normal `down`, unlike a container's ephemeral writable layer.
5. `restart: "no"` on `prepare` stops Docker Engine from looping the job endlessly once it finishes. If `prepare` exits non-zero, services waiting on successful completion remain ineligible to start as intended.
6. `upstream` declares no `ports`. Services in the same project share the default network, so `prepare` reaches `http://upstream:8000/` via service name and **container port** without publishing ports to the host.

**Scope:** Commands only illustrate order orchestration, not real database migrations. Overly old Docker Compose versions may not support certain `depends_on` conditions; check `docker compose version` before the lab.

### Step 2 — Check the Effective Configuration

From the directory containing `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p startup-dag-lab -f compose.yaml config --quiet
docker compose -p startup-dag-lab -f compose.yaml config
docker compose -p startup-dag-lab -f compose.yaml config --services
```

Inspect the effective configuration to verify service names, `depends_on.condition`, `healthcheck`, named volume, and network. `config --services` merely lists service names in the model; **do not use its printed line order to infer startup order**. `config --quiet` confirms the CLI accepts the config, without proving healthchecks or init commands pass at runtime.

### Step 3 — Bring Up the Stack and Observe

```bash
docker compose -p startup-dag-lab -f compose.yaml up -d
docker compose -p startup-dag-lab -f compose.yaml ps -a
docker compose -p startup-dag-lab -f compose.yaml logs --timestamps upstream prepare app
```

Expected outcomes:

- `upstream` prints `upstream warming up...`, serves HTTP after the `sleep`, and its healthcheck turns healthy.
- `prepare` then calls `http://upstream:8000/`, writes `ready.txt`, prints `prepare completed successfully`, and **exits with code 0**.
- `app` starts after conditions pass, prints `app sees initialization marker:` and `prepared`, then runs `sleep 3600`. App's healthcheck sees the marker.

Default `docker compose ps` may omit exited one-shot containers. Use `ps -a` to see finished `prepare`. Timestamped log lines provide useful evidence, though not every cross-service log buffer proves nanosecond ordering; what matters is confirming **conditions were satisfied before downstream services began**.

### Step 4 — Verify Results Inside Containers

```bash
docker compose -p startup-dag-lab -f compose.yaml exec -T app \
  cat /shared/ready.txt

docker compose -p startup-dag-lab -f compose.yaml exec -T app \
  wget -q -O /dev/null http://upstream:8000/
```

The first command prints `prepared`. The second tests HTTP connectivity between `app` and `upstream` over Compose service DNS. This clarifies that **startup order, filesystem markers, and network reachability are distinct prerequisites**, even though they work together to form a functioning application.

### Step 5 — Clean Up Lab Without Deleting Data Accidentally

```bash
docker compose -p startup-dag-lab -f compose.yaml down
docker volume inspect startup-dag-lab_demo_state
```

The `startup-dag-lab_demo_state` volume remains after `down`; it still holds the lab marker. If you bring the stack up again, the old marker already exists **before `prepare` runs a second time**. In this lab, `app` is still constrained to wait for `prepare` to complete successfully, yet in real systems, migration/seed jobs must be **idempotent** so re-running against existing data never errors.

Never use `down --volumes` to fix orchestration errors. That flag can delete managed named volumes; only delete lab-specific volumes when certain no data needs keeping and after confirming exact volume names.

## 6. Designing Real-World Migrations and Bootstrap Without Cycles

A common pattern has the database ready, migrations finishing, and API/workers consuming the new schema:

```text
        ┌───────────────┐
        │ db (healthy)  │
        └──────┬────────┘
               ▼
        migration (exit 0)
             │       │
             ▼       ▼
            api    worker
             │
             ▼
            web
```

In this model:

- `db` **does not** depend on `migration`, since `migration` needs to connect to `db`.
- `migration` waits for `db` healthy, completes its work, and exits successfully.
- `api` and `worker` depend on migration finishing rather than waiting on each other.
- `web` can wait on API if required; if web can serve static assets and retry API calls, it does not necessarily have to block web startup until API is healthy.

Abbreviated config example:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12

  migration:
    image: postgres:16-alpine
    environment:
      PGPASSWORD: "demo-only"
    command:
      - sh
      - -ec
      - |
        psql -h db -U postgres -d postgres -v ON_ERROR_STOP=1 \
          -c 'CREATE TABLE IF NOT EXISTS lesson_marker (id integer primary key);'
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      migration:
        condition: service_completed_successfully

volumes:
  db_data:
```

This is a **dedicated teaching example** for understanding ordering. Plaintext passwords are learning placeholders only; never put real passwords in YAML or logs. Production should use secrets/secret stores, version-managed migration tools, concurrency locks, and backups before incompatible changes. If a migration fails, never let the API proceed against an unverified schema by dropping `depends_on`.

Never treat a PostgreSQL healthcheck that only checks PID liveness as sufficient; `pg_isready` tests connection acceptance yet **does not prove schemas migrated**. Hence migration is a dedicated job with an explicit exit code, not a hidden side effect in API startup.

## 7. Other Dependency Relationships and Scope

### Relationships Arising from Resource Configuration

`depends_on` is the clearest way to declare order, yet references to another service's resources or namespaces can also introduce dependencies in the Compose model, depending on mechanism and CLI:

- `network_mode: "service:<service-name>"`: shares another service's network namespace.
- `ipc: "service:<service-name>"` or `pid: "service:<service-name>"` where supported by the platform: shares the respective namespace.
- `volumes_from` and `links` are legacy/specialized options that can introduce constraints and affect the graph.

Before concluding there are no cycles, inspect the **effective configuration** across all `-f` files, not just `depends_on` in one file. Still, avoid misusing namespace sharing or `links` as replacements for modern `depends_on`; they carry very different operational and security implications than simply waiting for a healthcheck.

### `profiles` and Optional Services

Suppose `debug-ui` only runs under the `debug` profile; if `api` declares a mandatory dependency on `debug-ui` while that profile is inactive, Compose may reject the selected model because the dependency is absent. Therefore:

1. Core services must not depend on a debug tool that only exists under an optional profile.
2. Review the DAG for **every profile combination** used in dev, integration, and CI.
3. Depending on Compose version, long syntax offers `required: false` (supported in newer CLIs) for optional dependencies, though it never turns a cyclic architecture into a sound design.

`docker compose --profile debug config` helps inspect the selected model, while `docker compose ... config --services` does not prove every profile was started. `depends_on` conditions apply only across services participating in the deployment command.

### `--no-deps` Can Bypass Constraints When Running One Service

Example:

```bash
docker compose -p startup-dag-lab -f compose.yaml up -d --no-deps app
```

`--no-deps` is used when operators **have a verified reason to know dependencies are already ready and need not be started/checked by Compose during this action**. It is not a tool to work around dependency cycles or broken healthchecks. When misused, `app` can fail despite valid conditions in YAML.

## 8. From Proper Startup to Fault-Tolerant Runtime Systems

`depends_on` addresses part of **startup time**, not the entire lifecycle of a distributed system. Once all services are up:

- A database can restart after a failure or due to Docker Engine's restart policy.
- A container recreated gets a new IP; other apps must connect via service names with retries/reconnects instead of pinning IPs.
- A healthcheck can shift from healthy to unhealthy after startup. Do not assume Compose automatically stops all dependents or replays startup ordering.
- Systems may need reverse-dependency shutdown order; Compose typically stops/removes dependents before dependencies during project lifecycle actions, yet apps must handle SIGTERM, shutdown timeouts, and in-flight work.
- A queue-consuming worker might start before an API accepts requests; that can be valid if the queue is ready, with no need to force every service into one serial chain.

### Application-Layer Retries and Backoff

For database or API connections, a strategy usually better than extending a fixed `sleep 30`:

```text
Bounded loop:
  attempt DNS + connect/handshake to dependency
  if succeeded → proceed
  if recoverable error → wait increasing backoff, retry
  if deadline exceeded or unrecoverable error → fail clearly
```

Illustrative entrypoint snippet for a test environment using Python's standard library (not intended to run inside the Alpine lab):

```python
import socket
import time

target = ("db", 5432)
for attempt in range(1, 9):
    try:
        with socket.create_connection(target, timeout=2):
            print("TCP dependency reachable")
            break
    except OSError as exc:
        if attempt == 8:
            raise RuntimeError("Dependency not reachable") from exc
        time.sleep(min(2 ** (attempt - 1), 10))
```

This snippet only checks **TCP connectivity**, not credentials, database schemas, or transactions. Real apps should use driver connection management, retry appropriate error classes, enforce timeouts, log cleanly, and control load to avoid a "thundering herd" when many replicas reconnect at once.

### Why Is `sleep 10` Not Enough?

`sleep` helps simulate delays in labs, yet real latencies vary across hosts, images, disks, volume recovery, and data bootstrap. `sleep 10` passing on a laptop guarantees nothing on CI or fresh machines. Use real healthchecks to coordinate initial startup, and application retries to handle faults afterward.

## 9. Investigation and Repair Workflow for Dependency Configurations

| Symptom | Common Cause | How to Verify and Fix |
| --- | --- | --- |
| Added service at bottom of YAML yet it starts first | YAML order is not startup order | Declare `depends_on` edges based on actual needs; ignore file line order. |
| Compose reports circular dependency | A depends on B and B depends on A, or multi-hop cycle | Draw the graph, trace back-edges, remove unneeded edges or split bootstrap job. |
| API fails DB connection during `up -d` | `service_started` does not ensure DB readiness | Add proper DB healthcheck and `condition: service_healthy`; add app retries. |
| `api` waits forever on a running service | Requires `service_healthy` yet healthcheck never passes | Check `ps`, logs, and dependency healthcheck rather than raising timeouts infinitely. |
| Waiting for `service_completed_successfully` never finishes | Dependency is a long-running server or always errors | Turn dependency into a finite one-shot job with clear exit code; check logs and fix failure. |
| Config valid yet CI profile fails | Required dependency sits behind an inactive profile | Check active profiles and effective service set; avoid mandatory deps on optional services. |
| One service auto-restarts yet peer does not | Engine `restart` differs from `depends_on.restart` | Implement reconnect in app; check Compose version and explicit operations. |
| After `up --no-deps app`, app fails from missing upstream | Command explicitly skipped dependencies | Bring up dependencies first or drop `--no-deps` when readiness isn't managed externally. |
| `db` healthy yet migration fails | DB accepts connections yet schema/privileges/SQL errored | Read migration logs, exit codes, and privileges; don't equate DB healthy with migration success. |
| Recreating service leaves client holding stale IP | Runtime cached DNS/connection too long | Use service names, TTL/retry/reconnect, and debug networking from the right container. |
| Stack still fails after reordering YAML blocks | Underlying graph/healthcheck/runtime didn't change | Inspect effective config; fix edges and readiness logic rather than line order. |

Common diagnostic commands (substitute the right `-p` and `-f`):

```bash
docker compose -p startup-dag-lab -f compose.yaml config --quiet
docker compose -p startup-dag-lab -f compose.yaml config
docker compose -p startup-dag-lab -f compose.yaml ps -a
docker compose -p startup-dag-lab -f compose.yaml logs --timestamps upstream prepare app
```

When inspecting detailed healthcheck status, fetch the real container ID via:

```bash
docker compose -p startup-dag-lab -f compose.yaml ps -q upstream
```

Then pass it to:

```bash
docker inspect CONTAINER_ID --format '{{json .State.Health}}'
```

`CONTAINER_ID` is a placeholder. This returns status and recent healthcheck executions recorded by Docker Engine; **healthcheck output/logs may contain sensitive info** depending on app design. Never copy raw output containing secrets into CI logs or public tickets.

## 10. DAG Design Checklist for Dev and CI

1. **List services and real conditions:** document which service needs which to be **started**, **healthy**, or **job-completed**. Never add `depends_on` simply because one service calls another's API at runtime.
2. **Sketch the DAG before writing YAML:** check for `A→B→…→A` cycles and redundant edges. Every edge needs a clear business or initialization rationale.
3. **Design role-accurate healthchecks:** test more meaningfully than `pgrep`, without cross-linking healthchecks into deadlocks.
4. **Separate one-shot jobs:** migrations, seeds, schema creation, or bootstrap steps need clear exit codes, idempotency, and proper privileges/secrets; downstream services use `service_completed_successfully` where needed.
5. **Do not confuse startup order with runtime resilience:** apps need retries, service-name DNS, reconnects after network drops, and bounded timeouts.
6. **Inspect effective config:** run `docker compose config --quiet` and inspect `depends_on` after merging `-f` files/profiles rather than checking a single YAML file.
7. **Test in clean environments:** use dedicated project names, dedicated volumes, and clean test configs/secrets instead of relying on leftover containers.
8. **Monitor one-shot jobs:** inspect `ps -a`, exit codes, and logs; never mistake a job exiting `0` for a "crashed" container.
9. **Limit deployment blast radius:** when recreating services, review dependencies and shutdown behavior; preserve named volumes and back up databases.
10. **Verify outcomes:** log state progression, healthchecks, and smoke test results; startup is not complete merely because `up -d` exited `0`.

A basic CI organization pattern:

```text
CI job
  ├─ docker compose config --quiet
  ├─ docker compose up -d
  ├─ docker compose ps -a
  ├─ smoke test API → DB / HTTP endpoint
  ├─ collect logs on failure
  └─ docker compose down (preserve volumes if data inspection is needed)
```

For reproducibility, pin chosen image tags/digests, use stable env sources, isolate project names per job, and initialize test data in a controlled manner. `down --volumes`, wiping databases, or pruning the entire daemon are never safe ways to "fix ordering."

## 11. Self-Check Questions

**Question 1:** `web` is listed first and `db` last in YAML with no `depends_on`. Does Compose guarantee `web` starts first? **No.** YAML block order is not a startup orchestration mechanism; declare real relationships when needed.

**Question 2:** `api` has `depends_on: [db]` yet occasionally reports `connection refused` on startup. Why? **Because short syntax only constrains start phase, not PostgreSQL readiness.** Use proper healthchecks/`service_healthy` and retries in the API.

**Question 3:** `api` depends on `worker`, and `worker` depends on `api`. Will swapping their positions in the file fix it? **No.** Break the cycle by dropping unneeded startup constraints, supporting reconnects, or extracting initialization into a third service/job.

**Question 4:** A migration job runs to completion and exits `0`. Which condition should the API service use to wait for migration completion? **`service_completed_successfully`.** `service_started` does not prove migrations finished, and `service_healthy` is generally unsuitable for short jobs that terminate.

**Question 5:** The database was healthy and later restarted after the API was already running. Does `depends_on.condition: service_healthy` keep the API's DB connection alive automatically? **No.** The API needs retry/reconnect logic; `depends_on` is not a continuous dependency monitor and healer.

**Question 6:** An API healthcheck returns healthy only when the worker is healthy; the worker has `depends_on.api.condition: service_healthy`. What issue can this cause? **A readiness deadlock cycle**, even when YAML `depends_on` shows no symmetric edges. Fix the healthcheck and startup dependencies to match each service's true responsibilities.

**Conclusion:** Presentation order in `compose.yaml` only helps humans read configuration; **the dependency graph dictates startup constraints**. Keep the graph acyclic, choose `service_started`, `service_healthy`, or `service_completed_successfully` accurately, and separate one-shot tasks from long-lived servers. After startup, applications still must tolerate network faults, retry, and recover connections. That is how to design reproducible, testable, and resilient multi-container Docker Compose stacks.
