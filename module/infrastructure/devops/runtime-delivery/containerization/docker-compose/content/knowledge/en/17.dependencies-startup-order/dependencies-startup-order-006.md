# Distinguishing `depends_on.restart` from Container Restart Policies

## Lesson Objectives

After this lesson, you will be able to:

- Accurately read two fields sharing the name `restart` at **two different YAML levels**: `services.<service>.restart` and `services.<service>.depends_on.<dependency>.restart`.
- Explain who performs the restart—**Docker Engine/container runtime** or **Docker Compose CLI**—and which events trigger each mechanism.
- Predict behavior when a container process fails, the Docker daemon restarts, or an operator runs `docker compose restart` or `up -d` with changed config/images.
- Combine `depends_on.condition: service_healthy`, `depends_on.restart: true`, and service-level `restart: unless-stopped` without confusing their roles.
- Practice on two simulated services, measuring dependent container start timestamps before and after **Compose-initiated restarts** versus **Engine-automatic restarts**.
- Understand the limits of startup ordering: healthchecks do not continuously "hold connections open," and `depends_on` does not replace application-level retry/reconnect mechanisms.
- Diagnose restart loops, `unhealthy` services, lost database connections after restarts, and the difference between restarting a container and recreating a container.

This lesson belongs to the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-testing stacks; and managing dependencies, secrets, persistent data, and operational incidents. For a stack to run reliably, **per-container recovery** must be separated from **cross-service lifecycle coordination**.

## 1. Two `restart` Fields, Two Control Layers

Consider an API model depending on PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

This is a **structural example**, not a runnable stack: `example/api:1.0` is an illustrative image, and PostgreSQL still requires proper initialization settings and secrets. The goal is to spot **three** lifecycle-related fields:

1. `services.api.restart: unless-stopped` — **the API container's restart policy**, enforced by Docker Engine when the API container stops under specific conditions.
2. `services.db.restart: unless-stopped` — **the DB container's restart policy**, enforced by Docker Engine for the DB itself.
3. `services.api.depends_on.db.restart: true` — **a coordination rule handled by Compose**: when the DB is updated or restarted by an appropriate **explicit Compose operation**, Compose also restarts the dependent API service so the app re-establishes connections.

These three fields **do not replace one another**. Configuring only item 3 does not ask Docker Engine to auto-restart the DB after a DB process crash. Configuring only item 2 does not ask Compose to restart the API after a DB maintenance operation.

### 1.1. Responsibility Diagram

```text
                  Operator / CI
                        |
                  docker compose
                        |
           +------------+-------------+
           |                          |
   Restart/update db               Coordinate api
   via Compose CLI          depends_on.db.restart: true
           |                          |
           v                          v
     db container                api container
           ^                          ^
           |                          |
   Docker Engine per           Docker Engine per
   db.restart policy           api.restart policy
           |                          |
    db exits/crashes            api exits/crashes
```

- **Engine policies** primarily react to **the container's own exit state**.
- **`depends_on.restart`** primarily reacts to **dependency management operations explicitly executed by Compose**.
- `depends_on` also governs **service creation/startup order**; that is a separate responsibility from both restart mechanisms.

### 1.2. Quick Comparison Table

| Question | `services.api.restart` | `services.api.depends_on.db.restart` |
| --- | --- | --- |
| Data type | Policy string such as `"no"`, `always`, `on-failure`, `unless-stopped`. | Boolean `true` or `false`. |
| Where is it placed? | Directly inside the **`api` service** configuration. | Inside the **`api → db`** dependency relationship configuration. |
| Who handles it? | Container runtime / Docker Engine. | Docker Compose service orchestration. |
| Primary trigger | Container **api** exits under policy conditions. | Dependency **db** is updated/restarted by an explicit Compose operation. |
| Which container restarts? | **api** itself. | Dependent service **api**, following a change to **db**. |
| Reacts when DB crashes and Engine auto-restarts DB? | No, unless **api** itself also exits. | **No** — runtime auto-restarts fall outside this rule's scope. |
| Keeps waiting for DB healthy throughout API's lifetime? | No. | No; healthchecks/reconnects are needed at other layers. |
| Applies new image/config on `docker compose restart` alone? | No. | No; restarting containers is not recreating them to apply new config. |

**Shortest reading:** `restart` at the service level answers **"how does this container recover itself?"**; `restart: true` under `depends_on.<dependency-name>` answers **"does Compose restart the dependent service when Compose itself modifies the dependency?"**.

## 2. Container Restart Policies: `services.<service>.restart`

At the service level, Docker Compose supports common policies:

```yaml
services:
  worker:
    image: example/worker:1.0
    restart: on-failure:3
```

`example/worker:1.0` is a placeholder image. The `on-failure:3` syntax sets a maximum number of Docker Engine restart attempts when the process exits with a non-zero code.

| Restart Policy | Main Meaning | Typical Use Case |
| --- | --- | --- |
| `restart: "no"` | Do not auto-restart the container after it stops; default when omitted. | One-shot jobs, experiments needing exit-code inspection. |
| `restart: always` | Engine tries to keep the container running; if stopped manually, daemon-restart behavior differs from `unless-stopped`. | Services that must start whenever the daemon starts, per ops policy. |
| `restart: on-failure` | Auto-restart when the container process exits with a **non-zero exit code**. | Workers/jobs that can fail and should retry. |
| `restart: "on-failure:3"` | Same as `on-failure`, capped at a retry count. | Avoid infinite retries on a persistently failing task. |
| `restart: unless-stopped` | Auto-restart if the container stops unexpectedly, **unless manually stopped by an operator**. | Long-running dev/test or background services. |

Details that often trip people up:

- `restart` here **is not** a "if another service restarts, restart me too" feature.
- `on-failure` depends on **the main process exit code**. An `unhealthy` healthcheck result **does not automatically make** Docker Engine restart the container simply because this policy is set.
- With `always`, a manually stopped container is normally not restarted immediately by the policy, yet can be started again when the Docker daemon restarts; with `unless-stopped`, manual stop intent is preserved across daemon restarts.
- With `on-failure`, simply restarting the daemon does not trigger restarting a container that was already stopped earlier.
- Docker Engine enforces conditions and backoff: per documentation, restart policies are only tracked after a container has started successfully for a minimum duration, typically **10 seconds**. A container failing immediately at launch may not restart exactly as simple intuition suggests.
- Policies can be affected by container/runtime permissions and limits; verify on your actual Docker Engine.

### 2.1. YAML Note: `"no"` Should Be Quoted

Write:

```yaml
services:
  task:
    image: alpine:3.20
    command: ["sh", "-c", "echo completed"]
    restart: "no"
```

In some YAML parsers, an unquoted `no` may be interpreted as a boolean under YAML 1.1 rules. Use `"no"` to represent the **policy string** accurately. `always`, `on-failure`, and `unless-stopped` are strings, not booleans.

### 2.2. One Policy Belongs to One Container

Suppose two services exist:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped

  db:
    image: postgres:16-alpine
    restart: on-failure
```

If the DB process fails and restarts on its own, **the API is not restarted by Engine simply because the DB restarted**. It keeps running as long as the API process stays alive. If the API **itself exits** because it cannot reach the database, `api.restart: unless-stopped` can restart the **API** once the API itself has exited. That is an indirect consequence of the API failing, **not** propagation along the `depends_on` graph.

Sources: [Docker Compose services — restart](https://docs.docker.com/reference/compose-file/services/#restart) and [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/).

## 3. `depends_on.restart: true`: Coordination via Compose

Docker Compose provides long syntax for `depends_on`:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Read the `api` block as a sentence:

> "API depends on DB. On startup, wait for DB to be healthy. If DB is **updated or restarted by an explicit Compose operation**, restart API as well so the app has a chance to re-establish connections."

**Specifically, this option sits on the `api → db` dependency edge.** It is not `db`'s restart policy, nor is it a replacement for `api.restart`.

According to the Compose Specification, `depends_on.restart` was introduced in Docker Compose **2.17.0**. On older CLIs, verify support with `docker compose version` and `docker compose config --quiet` rather than assuming every machine understands the syntax.

### 3.1. What Triggers a Dependent Restart?

Typical cases:

- An operator runs `docker compose restart db`; Compose processes the DB restart and can restart the dependent API configured with `restart: true`.
- An operator performs a Compose operation that **updates/recreates** the DB service with a new configuration or image; Compose can restart the API to re-establish connections per the dependency relationship.
- Another Compose action actively modifies the dependency service and supports applying the restart relationship.

What **does not** trigger `depends_on.restart: true` by itself:

- The DB process exits on its own and **Docker Engine** restarts the DB via `db.restart: on-failure` or `unless-stopped`.
- The DB healthcheck transitions from `healthy` to `unhealthy` while the process remains running.
- Network blips, connection resets, DB deadlocks, or query failures while the DB stays alive.
- An external process outside Compose performs actions that the Compose CLI does not orchestrate along the dependency graph.

**In other words:** `depends_on.restart` is not a background controller constantly watching dependencies. Compose applies the rule within Compose-driven operations; independent Engine restarts after crashes do not trigger Compose in the background.

### 3.2. Direction: DB Restarted → API Restarted, Not Vice Versa

```text
api --depends_on--> db

api.depends_on.db.restart: true

Compose action on db  ------> May restart api
Compose action on api ------> Does not restart db because of this
```

If API restarts because API itself exited, there is no rule saying "restart DB to stay in sync." If DB depends on another service, that is a separate edge to define and evaluate in its own lifecycle.

### 3.3. The `--no-deps` Flag on Restart

Running:

```bash
docker compose restart db
```

can restart dependents configured with the corresponding restart relationship.

If you **intentionally do not want** restarting the DB to cascade to dependents, the Compose CLI offers:

```bash
docker compose restart --no-deps db
```

This is an operational tool to use deliberately. It can leave the API holding stale connections or needing to reconnect on its own; do not use it carelessly just to shorten maintenance time.

### 3.4. `depends_on.restart` Differs from `required` and `condition`

Long syntax also includes:

```yaml
depends_on:
  db:
    condition: service_healthy
    restart: true
    required: true
```

- `condition` determines **which condition the dependency must meet before the dependent service starts**.
- `restart` determines **the reaction to Compose-managed updates/restarts on the dependency**.
- `required` determines whether the dependency is mandatory; default is `true`. `required: false` allows warning instead of treating an unavailable dependency as a hard failure in supported cases. This feature was added in Docker Compose **2.20.0**.

Do not infer that `required: false` or `restart: true` makes a dependency "safely optional" for every application; the code must still handle the dependency being absent.

Sources: [Compose Specification — depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on) and [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/).

## 4. `depends_on.condition` Handles Initial Startup, Not All Subsequent Failures

Compose supports the standard conditions:

| `condition` | What Does Compose Wait For on Dependent Startup? | Appropriate When |
| --- | --- | --- |
| `service_started` | Dependency container has started. | Service is ready very quickly or the app retries on its own. |
| `service_healthy` | Dependency reports `healthy` per `healthcheck`. | DB/cache needs initialization time before dependent starts. |
| `service_completed_successfully` | Dependency runs to completion with a success exit code. | Migration/init job must finish before API runs. |

Example with a DB:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

**Limitations:**

1. `service_started` does **not** mean the DB accepts queries.
2. `service_healthy` means **the defined healthcheck passed**, not necessarily that all business logic is ready; e.g., `pg_isready` does not check migrations, SQL privileges, seed data, or network paths from the API.
3. `depends_on` enforces conditional order when Compose starts/orchestrates services, **not continuous connection management** once the API is running.
4. A container turning `unhealthy` while PID 1 stays alive **does not auto-restart** solely due to `restart: unless-stopped`.
5. The API needs **connection retries with backoff, timeouts, connection pool revalidation, and reconnect logic** if the DB drops during runtime.

### 4.1. `restart` Does Not Make a Healthcheck "Unnecessary"

With only:

```yaml
depends_on:
  - db
```

Compose knows start order yet does not necessarily wait for the DB to be truly ready. Adding `restart: true` does not replace `service_healthy`.

Conversely, adding `condition: service_healthy` does not automatically grant a restart policy after a container crashes on its own.

A **sound design** may need all three: healthcheck startup gating, coordinated restart when Compose explicitly updates dependencies, and per-container runtime restart policies. Meanwhile, reconnecting after DB loss remains the application's responsibility.

## 5. Scenario Table: What Actually Restarts?

Assume:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: example/db:1.0
    restart: on-failure
```

Both images are placeholders; the table relies on lifecycle semantics without needing runnable images.

| Event | DB | API | Deciding Mechanism |
| --- | --- | --- | --- |
| Initial `docker compose up -d` | Created/started before API. | Starts after DB satisfies `condition`. | `depends_on` startup order/condition. |
| DB exits with error code, Engine policy restarts DB | May restart. | **Does not auto-restart via `depends_on.restart`**. | `db.restart`, no Compose cascade. |
| API exits abnormally | Unaffected by API exit. | May auto-restart via `api.restart`. | Runtime policy **of the API**. |
| DB stays alive while healthcheck is `unhealthy` | Does not auto-restart solely from healthcheck. | Does not auto-restart solely from DB healthcheck. | Health status is not a restart event. |
| `docker compose restart db` | Restarted by Compose. | May restart due to `depends_on.db.restart: true`. | Compose-controlled dependency restart. |
| `docker compose restart --no-deps db` | DB restarts. | Does not restart because dependency edge is skipped in this action. | Operational `--no-deps` flag. |
| `docker compose restart api` | Does not need to restart. | Restarts API. | Targeted service restart; dependency direction does not reverse. |
| `docker compose up -d` after updating DB image/config | May recreate DB. | May restart/recreate depending on change scope and dependency edge. | Compose update/recreate; inspect actual logs/IDs. |
| `docker compose restart api` after editing API `environment` in YAML | Unrelated. | Restarts container yet **does not pick up new environment values**. | Restart differs from recreate. |
| `docker compose down` | Stopped/removed for project. | Stopped/removed for project. | Compose lifecycle teardown, not Engine restarting removed containers. |

**Do not read the table as a promise that every command creates a brand-new container.** Restart generally keeps the container ID, while recreate produces a new container. This matters when checking with `docker inspect` and logs.

## 6. Practical Example: API + PostgreSQL with Safe Configuration

Below is a Compose model closer to a real development/integration-testing stack:

```yaml
name: api-db-example

services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"
      DATABASE_NAME: appdb
    depends_on:
      db:
        condition: service_healthy
        restart: true
    networks:
      - backend

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U app -d appdb
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

This example has two runtime prerequisites **not provided in the lesson**: the `example/api:1.0` image must exist and actively connect to the DB, and `./secrets/db-password.txt` must be provisioned securely outside Git. Do not run the file as-is in production.

### 6.1. Role of Each Layer

- **Network:** API calls DB via service name `db` and **internal** port `5432`, without publishing the database port to the host.
- **Secret:** PostgreSQL receives `/run/secrets/db_password`, avoiding embedding real passwords in Compose YAML.
- **Volume:** `db_data` persists PostgreSQL 16 data across container recreation, provided paths/versions/volumes match.
- **Healthcheck:** lets Compose wait for the DB to become `healthy` before starting the API.
- **`depends_on.db.restart: true`:** when Compose performs supported maintenance/updates on the DB, Compose restarts the API so the application gets a chance to reconnect.
- **`restart: unless-stopped` on API and DB:** Engine handles unexpected exits of either individual process; it **does not** automatically cascade restarts to the other service.

### 6.2. Choosing Policies per Application

Not every service should use `restart: unless-stopped`:

- Long-running API/web servers can use `unless-stopped` or `on-failure` depending on operational expectations.
- Queue workers require evaluating **idempotency**, ack/retry semantics, and the impact of restarting mid-job.
- One-shot migrations/jobs typically need to exit cleanly rather than being forced into infinite restarts by `always`.
- Databases need volumes, backups, and proper shutdown; restart policies **are not** a data recovery plan.

An overly aggressive policy can create tight container restart loops, hide config/secret mistakes, and flood logs. Choose policies after understanding process behavior.

## 7. Hands-On Lab: Proving the Two Restart Mechanisms Differ

The lab uses **two Alpine containers** to avoid depending on a real database and secrets. `upstream` simulates a dependency capable of "self-crashing" upon detecting a marker file; `consumer` simulates an API and simply prints a line every time its main process starts.

Observation goals:

1. When **Compose explicitly restarts `upstream`**, `consumer` also restarts due to `depends_on.restart: true`.
2. When **`upstream` exits with an error code** and **Docker Engine** auto-restarts it per `on-failure`, `consumer` **does not restart merely because of the dependency edge**.
3. If self-recovery is needed for `consumer` itself, you must set `services.consumer.restart`.

### 7.1. Create a Dedicated Compose File for the Lab

Create directory `restart-semantics-lab` and file `compose.yaml`:

```yaml
name: restart-semantics-lab

services:
  upstream:
    image: alpine:3.20
    restart: "on-failure:3"
    command:
      - /bin/sh
      - -c
      - |
        echo upstream-boot
        touch /tmp/ready
        while :; do
          if [ -f /tmp/fail-once ]; then
            rm -f /tmp/fail-once
            echo upstream-exit-42
            exit 42
          fi
          sleep 1
        done
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/ready"]
      interval: 2s
      timeout: 2s
      retries: 5

  consumer:
    image: alpine:3.20
    restart: unless-stopped
    command:
      - /bin/sh
      - -c
      - |
        echo consumer-boot
        exec sleep 3600
    depends_on:
      upstream:
        condition: service_healthy
        restart: true
```

**YAML breakdown:**

- `upstream.restart: "on-failure:3"` is a **container policy** for `upstream`'s process, applying only when the process exits with a non-zero code within Engine retry limits.
- `consumer.restart: unless-stopped` is `consumer`'s **own container policy**, unrelated to `upstream` exiting as long as `consumer` keeps running.
- `consumer.depends_on.upstream.restart: true` instructs Compose to restart `consumer` after an explicit Compose operation restarts/updates `upstream`.
- `condition: service_healthy` waits for upstream's healthcheck to pass **when Compose creates/starts consumer**.
- `/tmp/ready` is a simulated health signal, not a real network application check.
- `/tmp/fail-once` intentionally makes upstream exit `42`, and is deleted before exiting to avoid repeated crashes.
- `consumer` prints `consumer-boot` each time its main process starts and sleeps long enough to observe.

**Lab limitation:** this is a simulated example. In production, real healthchecks must test actual readiness, not just file existence.

### 7.2. Validate Configuration Before Runtime

In the lab directory:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config
```

Verify in the output:

- `upstream.restart` is `on-failure:3`.
- `consumer.restart` is `unless-stopped`.
- Inside `consumer.depends_on.upstream`, both `condition: service_healthy` and `restart: true` are present.

If your CLI is too old, upgrade Compose per machine policy before running the lab. `depends_on.restart` has been supported since Compose **2.17.0**.

### 7.3. Start Both Services and Inspect Initial Logs

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 upstream consumer
```

Expect:

- `upstream` starts first.
- Once `upstream` is healthy, `consumer` starts.
- `consumer` logs show **one `consumer-boot` line** for the initial start.
- `upstream` logs show `upstream-boot`.

Do not infer ordering strictly from **log timestamp precision** when two events happen close together; `condition: service_healthy` is the declared rule.

### 7.4. Record the Consumer Container's Start Time

You can inspect the container's `StartedAt` metadata to tell whether it actually restarted.

On Linux/macOS/WSL Bash:

```bash
docker inspect --format '{{.State.StartedAt}}' \
  "$(docker compose ps -q consumer)"
```

On PowerShell, you can use:

```powershell
$consumerId = docker compose ps -q consumer
docker inspect --format '{{.State.StartedAt}}' $consumerId
```

Jot down the initial timestamp **in your notes**—no need to create a new file in the repo. You can also view `docker compose logs --tail=30 consumer`. Docker Engine keeps the same container ID when merely restarting **the same container**; `StartedAt` is the helpful indicator of a restart.

### 7.5. Scenario A — Compose Explicitly Restarts the Dependency

Run:

```bash
docker compose restart upstream
docker compose ps
docker compose logs --tail=30 upstream consumer
```

Because of `consumer.depends_on.upstream.restart: true`, Compose restarts `upstream` and also restarts `consumer` so it reboots after the dependency operation.

**Expected observations:**

- `upstream` logs another `upstream-boot`.
- `consumer` logs another `consumer-boot`.
- `consumer`'s `StartedAt` changes compared to the value recorded earlier.
- `consumer`'s container ID may stay the same because this is a **restart**, not necessarily a recreate.

Check `StartedAt` again:

```bash
docker inspect --format '{{.State.StartedAt}}' \
  "$(docker compose ps -q consumer)"
```

This is direct evidence of a **Compose-controlled restart cascade**. In this configuration, consumer restarted **not because its own process failed**, but because Compose explicitly restarted the dependency.

### 7.6. Scenario B — Upstream Exits on Its Own, Docker Engine Auto-Restarts It

Before simulating the error, let `upstream` run stably in the running state after a successful boot; on Docker Engine, restart policies enforce minimum uptime tracking before qualifying—typically at least around **10 seconds**. Do not trigger a crash the instant a container boots and assume the policy failed.

Record `consumer`'s current `StartedAt` as in the earlier step.

Then, **inside the upstream container**, create the marker requesting the main process to exit:

```bash
docker compose exec -T upstream sh -c 'touch /tmp/fail-once'
```

Upstream's loop detects the file, removes it, prints `upstream-exit-42`, and exits with code `42`. Docker Engine sees the error and restarts **upstream itself** per `restart: "on-failure:3"`.

Inspect:

```bash
docker compose ps
docker compose logs --tail=40 upstream consumer
```

Expect once Engine completes self-recovery:

- `upstream` shows a new `upstream-boot` after `upstream-exit-42`.
- `consumer` **does not gain an extra `consumer-boot` merely because Engine restarted upstream**.
- `consumer`'s `StartedAt` remains identical to before Scenario B, provided consumer itself did not error and no other Compose command touched it.

You can check upstream's restart count from Docker Engine:

```bash
docker inspect --format '{{.RestartCount}}' \
  "$(docker compose ps -q upstream)"
```

If you check too fast, you may briefly see upstream in `exited` or `restarting`; re-check `docker compose ps`/`logs` once Engine finishes. **Do not run `docker compose up -d` between triggering the error and recording the result**, as an explicit Compose operation would alter the observation.

**Lab conclusion:** `upstream.restart` recovers upstream, whereas `consumer.depends_on.upstream.restart` does not automatically cascade when Engine restarts upstream.

### 7.7. Scenario C — Using `--no-deps` When Restarting the Dependency

Try:

```bash
docker compose restart --no-deps upstream
docker compose logs --tail=30 upstream consumer
```

Expect upstream to restart while consumer does not restart along the dependency edge because the command requested **not affecting dependents**.

Use this option when you understand the impact of keeping consumer alive while its dependency restarts. With a real API/database, consumer must implement reconnect logic, or stale connections will fail.

### 7.8. Scenario D — Consumer's Own Failures Are Governed by Its Own Policy

`consumer.restart: unless-stopped` applies **to consumer itself** if its process exits unexpectedly. To test this safely, edit `consumer.command` in a **separate lab** to a script with an intentional exit and observe `RestartCount`. That is unnecessary for demonstrating `depends_on.restart`.

Do not test by killing containers or stopping daemons on stacks holding real data. In this lab, neither container has a database or secrets.

### 7.9. Cleaning Up the Lab

```bash
docker compose down
```

The lab declares no named volumes, so `down -v` is unnecessary. `down` deletes project containers; Engine restart policies **do not recreate containers deleted by Compose**. When practicing on other projects with persistent data volumes, avoid `down -v` when preserving data.

## 8. Which Signals Should You Inspect to Draw the Right Conclusion?

Container names changing or staying the same does not always tell the whole story.

| Signal | Explanation | Limitations |
| --- | --- | --- |
| `docker compose ps` | Service/container status, healthcheck if present. | Point-in-time snapshot; can miss very fast restarts. |
| `docker compose logs --timestamps` | Boot lines, timestamps, app errors. | Depends on whether the program logs accurately. |
| `docker compose ps -q api` | ID of the container currently managed by Compose. | Container **restart** can preserve ID; **recreate** changes ID. |
| `docker inspect --format '{{.State.StartedAt}}' <id>` | Timestamp when the container last started. | Requires picking the right container ID and Docker context. |
| `docker inspect --format '{{.RestartCount}}' <id>` | Docker Engine's restart counter for the container. | May not increment across Compose recreate actions; resets on new containers. |
| `docker inspect --format '{{json .HostConfig.RestartPolicy}}' <id>` | Restart policy Engine received for the container. | Does not show `depends_on.restart`, as Compose handles that. |
| `docker compose config` | Effective Compose config, including policies and `depends_on`. | Does not prove runtime executed a restart. |

**Combine two layers of evidence:** use `docker compose config` to see **what was declared**, then use logs/`StartedAt`/`RestartCount` to see **what actually happened**. Avoid concluding anything from "container is still Up" alone.

### 8.1. Checking the Actual Policy on Engine

With Bash:

```bash
docker inspect --format '{{json .HostConfig.RestartPolicy}}' \
  "$(docker compose ps -q upstream)"
```

In the lab, expect to see restart policy name `on-failure` and the matching retry limit. This is the configuration **Engine receives**, distinct from the `consumer.depends_on.upstream.restart: true` relationship sitting in the Compose model.

You can check dependency relationships with:

```bash
docker compose config
```

However, on projects with passwords/sensitive variables, **do not print full config into public CI logs**. Use `docker compose config --quiet` when only validation is needed, or inspect in a controlled manner.

## 9. Restart Is Not Recreate, and Neither Fixes Connection Bugs by Itself

### 9.1. `restart` Does Not Apply New YAML Changes

Suppose you edit:

```yaml
services:
  api:
    environment:
      FEATURE_FLAG: "enabled"
```

and then run:

```bash
docker compose restart api
```

Per Compose CLI documentation, `restart` **does not recreate the container with new configuration**, so the newly added `FEATURE_FLAG` does not take effect automatically. Use an appropriate `up` command so Compose compares and recreates containers when configuration or images change:

```bash
docker compose up -d api
```

Similarly, editing a Compose file to add `depends_on.restart: true` and merely running `restart` does not mean a running container gets "updated" with new runtime attributes like a recreate would; verify the model and state with a `config` → `up` workflow.

### 9.2. Restart Only Creates an Opportunity to Reconnect, Not a Guarantee

When the DB restarts:

- Existing TCP connections can be severed.
- The API may keep invalid connections in its pool.
- An API restarted by Compose might launch before the DB is ready for all business requests.
- An API not restarted by Compose during a runtime failure still has to reconnect on its own.

Therefore, API code should implement timeouts, backoff retries, transaction/connection-pool error handling, and dedicated health/readiness mechanisms. Do not rely on restart policies as the sole way to "fix" database connections.

### 9.3. Preserving Volumes Does Not Preserve Connections

`docker compose restart db` typically keeps the container ID and named volume, yet active client sockets can still drop. `docker compose up -d --force-recreate db` can create a new container ID while reusing the existing named volume.

If the application stores data in a database, combine proper named volumes, backups, migration policies, startup ordering, and reconnection logic; `restart` at any level **does not replace** data guarantees.

## 10. When Should You Enable `depends_on.restart: true`?

Consider it in scenarios such as:

- An API cannot reliably re-establish its connection pool on its own and needs a **coordinated restart** whenever an operator explicitly restarts the database in dev/test environments.
- A service reads configuration from a dependency at startup and needs to reload after Compose **updates that dependency**.
- An integration stack needs explicit lifecycle rules when CI swaps a mock server or Compose-managed backing service.

Avoid enabling it blindly when:

- The dependency changes often while the consumer handles reconnects/hot-reloads gracefully and restarting is unnecessary.
- The consumer runs long tasks, jobs with side effects, critical transactions, or long-lived user connections; unnecessary restarts cause disruptions.
- The main concern is runtime crashes and you expect a cascade whenever the DB auto-restarts; `depends_on.restart` **does not** address that expectation.
- A healthcheck only checks basic status while business requirements demand deeper retries and readiness.

Multi-service models should define **minimal, properly directed dependency edges**, avoiding wide cascading restart chains without real need.

### 10.1. Operational Decision Table

| Goal | Mechanism to Consider |
| --- | --- |
| API container recovers when it exits abnormally itself | `services.api.restart: unless-stopped` or suitable policy. |
| DB recovers after DB process exits with error | `services.db.restart` suited to database behavior. |
| API waits for DB readiness at start | `depends_on.db.condition: service_healthy` + DB `healthcheck`. |
| Compose restarts/updates DB and API also restarts | `depends_on.db.restart: true`. |
| DB auto-restarts via Engine while API reconnects | **Application retry/reconnect**; API's Engine policy only triggers if API exits. |
| Restart DB without touching API | `docker compose restart --no-deps db`, used deliberately. |
| Pick up environment/image/volume changes | `docker compose up -d` so Compose updates/recreates as needed, not just `restart`. |
| Resolve `unhealthy` healthcheck | Diagnose app/healthcheck; do not assume restart policies fire solely on health status. |

## 11. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| DB auto-restarts yet API does not restart | DB restarted by Engine policy, no explicit Compose operation. | Expected limit of `depends_on.restart`; implement reconnect in API. |
| `docker compose restart db` does not restart API | Missing `depends_on.db.restart: true`, older Compose CLI, different config, or `--no-deps` passed. | Check `docker compose version`, `config`, `-f`/`-p` flags, run proper command. |
| API restarts continuously after DB fails | API exits and `api.restart: always/unless-stopped` restarts it. | Check API logs, fix connection/retry/credentials, avoid blind restart loops. |
| DB reports `unhealthy` yet Engine does not restart DB | Runtime policies react to process exit, not directly to health status. | Diagnose healthcheck/app; add controlled monitoring/remediation if needed. |
| API starts before DB accepts SQL | Used short `depends_on`/`service_started`, weak healthcheck, or unfinished migration. | Use `service_healthy` with proper probe, migrations, and app retries. |
| Edited `environment` then `docker compose restart api` still shows old values | Restart preserves existing container config. | Run `docker compose up -d api` and verify recreation. |
| `restart: true` at service level causes YAML error | Service level expects a string restart policy, not a boolean. | Put `restart: unless-stopped` on service; boolean `true` belongs only under `depends_on.<dependency>.restart`. |
| `restart: unless-stopped` placed under `depends_on.db` is rejected | Dependency field expects a boolean, not a policy string. | Move policy up to service level or use `restart: true` on the dependency edge. |
| Restart cascade behaves unexpectedly in CI | CI uses different project/files/Compose version; uses `--no-deps` or altered topology. | Log version, `docker context show`, `config --quiet`, and runtime output. |
| `api` container keeps old ID yet logs a new boot | API was restarted **in the same container**, not recreated. | Check `StartedAt` and logs; do not rely solely on ID. |
| Container has a new ID after `up` | Compose recreated it due to image/config change. | Compare `config` and image; verify mounts/volumes after recreate. |
| `on-failure` didn't fire on first crash | Container didn't meet Engine tracking criteria, or exit code was 0. | Check exit code, uptime, and policy via `docker inspect`. |
| `always` and `unless-stopped` differ after daemon restart | History of manually stopped container exists. | Match policy behavior against pre-daemon-restart state. |
| `restart` recovers DB yet data is empty | Wrong volume target/project/context or data wasn't persisted. | Check named volumes, mount path, backups, and app state. |

A very helpful diagnostic question is: **"Who performed the restart this time?"** If the answer is *Docker Engine due to process exit*, do not expect `depends_on.restart` to cascade. If the answer is *the Compose CLI invoked by an operator*, check dependency edges and `--no-deps`.

## 12. Verification Workflow in CI and Stack Maintenance

For multi-service stacks, apply these steps:

1. **Select the right project:** confirm `-f`, `-p`, `--env-file`, and active Docker context.
2. **Validate syntax:** `docker compose config --quiet`.
3. **Map relationships:** which service depends on which, which edges set `restart: true`, and which readiness conditions apply.
4. **Check individual policies:** which services use `"no"`, `on-failure`, `always`, or `unless-stopped`, and whether each matches its role.
5. **Prepare data/secrets:** mount volumes to the right data dirs, provide secrets outside YAML, verify healthchecks.
6. **Launch:** `docker compose up -d`, then check `ps`/logs and run integration tests.
7. **Targeted maintenance:** if both dependency and dependent should restart, use the appropriate Compose operation; to suppress cascading restarts, consider `--no-deps`.
8. **Test real failures:** in an isolated environment, force the dependency process to exit and verify the app **reconnects on its own** without relying on `depends_on.restart`.
9. **Controlled cleanup:** `down` the right project; never use `down -v` when data must be kept.

Example commands with hypothetical CI files:

```bash
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_test \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_test \
  up -d
```

Note that `compose.ci.yaml` and `env/ci.env` must exist in a real project. Pass the same flags to `ps`, `logs`, and `down`. Never run crash-simulation labs in production or against containers holding data you need to keep.

## 13. Self-Assessment Exercises

### Question 1 — Identify the Right Restart Level

Configuration:

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
  db:
    restart: on-failure
    image: postgres:16-alpine
```

**Question:** How do the three `restart` fields differ?

**Answer:** `api.restart: unless-stopped` is API's own Engine policy; `db.restart: on-failure` is DB's own Engine policy; `api.depends_on.db.restart: true` is Compose's rule to restart API when Compose explicitly updates/restarts DB.

### Question 2 — DB Crashes and Engine Auto-Restarts It

DB exits with code `42`, and its `on-failure` policy causes Docker Engine to restart DB. API stays running normally.

**Question:** Does `depends_on.db.restart: true` force API to restart?

**Answer:** No. This is a runtime automatic restart, not an explicit Compose operation. API must reconnect if its old connections dropped.

### Question 3 — Operator Restarts DB via Compose

An operator runs `docker compose restart db` and API has `depends_on.db.restart: true`.

**Question:** What is expected?

**Answer:** Compose restarts DB and also restarts the dependent API per this rule, unless the command includes an excluding option/condition like `--no-deps`. Verify using `StartedAt`/logs rather than container ID alone.

### Question 4 — Healthcheck Failure

DB becomes `unhealthy` yet the DB process does not exit. DB has `restart: unless-stopped`.

**Question:** Does Docker Engine automatically restart DB?

**Answer:** No. Restart policies tie to container process stop/exit states, not automatically to an `unhealthy` healthcheck status.

### Question 5 — Changing Image but Only Restarting

You update `image` or `environment` in YAML and then run `docker compose restart api`.

**Question:** Is the container guaranteed to use the new image/configuration?

**Answer:** No. `restart` restarts the old container. Use `docker compose up -d api` so Compose compares and recreates when needed, then verify the actual image/config.

### Question 6 — Distinguishing `depends_on` and Retries

API depends on PostgreSQL using `condition: service_healthy` and `restart: true`. The network drops for 20 seconds after the stack is already running.

**Question:** Can you rely solely on these two fields for recovery?

**Answer:** No. The application needs timeouts/retries/backoff/reconnects. `depends_on.condition` is startup gating, and `depends_on.restart` does not monitor runtime connection loss.

### Question 7 — Choosing Policies for a Job Worker

A worker runs tasks with side effects and could be restarted mid-write. The team wants to set `restart: always` and `depends_on.db.restart: true` on all services.

**Question:** What are the risks?

**Answer:** Restarts can re-run jobs, cause duplicate side effects, or interrupt in-flight writes. You need ack/idempotency/transaction mechanisms, graceful shutdown, and to verify whether cascading restarts are actually needed rather than applying aggressive policies to every service.

### Completion Checklist

- I can point out **service-level `restart`** and **`depends_on.<dependency>.restart`** in the same file.
- I know Docker Engine restarts **one container** per its policy, while Compose restarts **dependent services** after Compose operations on a dependency.
- I do not expect `depends_on.restart: true` to cascade automatically when a dependency undergoes a runtime restart after crashing.
- I know `service_healthy` is not continuous post-startup monitoring and recovery.
- I know `docker compose restart` does not apply new YAML/image changes like a recreate operation does.
- I use `docker compose config`, `ps`, logs, `StartedAt`, and `RestartCount` to verify behavior.
- I can design application-level retry/reconnect mechanisms, pick policies matching service roles, and protect volumes/secrets during maintenance.

## References

- [Docker Docs — Compose Specification: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on) — long syntax, `restart`, `condition`, and `required`.
- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on.restart: true` examples, `service_healthy`, and explicit Compose operations.
- [Docker Docs — Compose services: restart](https://docs.docker.com/reference/compose-file/services/#restart) — container restart policies.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/) — Engine policy behavior, container exits, and daemon restarts.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — restarting services, `--no-deps` option, and limitations with config changes.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — creating/starting/recreating containers per config and image.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — validating the Compose model before running.
- [Docker Docs — Compose Deploy Specification: restart_policy](https://docs.docker.com/reference/compose-file/deploy/#restart_policy) — deploy policies, distinct from service-level `restart` and dependency restarts.
