# Distinguishing a Running Container from a Ready Service

## 1. "The Container Is Running" Does Not Mean the Application Is Usable

A Docker Compose stack often consists of multiple interdependent processes: an API needs a database, a worker needs a message broker, and a test runner needs the API to respond over HTTP. Beginners often equate two statements:

- **Container is running:** Docker Engine has started the main process inside the container; the container status is `running`.
- **Service is ready:** The application has completed its necessary initialization steps and is capable of serving operations that another service is about to perform.

These two statements are **not equivalent**. A PostgreSQL container may be running while the database is still initializing its cluster; an API may be running while waiting for migrations or connection pools; a web server may have launched its process without listening on its port yet; a broker may accept TCP connections before finishing configuration loading.

Example:

```text
00:00  Docker creates container "db"
00:01  PostgreSQL process starts → container RUNNING
00:04  Database prepares data, checks configuration
00:07  Database accepts connections → can be considered READY per check criteria
00:08  API starts connecting to database
```

If the API is launched at `00:01` and tries to connect immediately, it can fail even though `docker compose ps` reports the database as `Up` or `running`. This is a **startup race condition**: container creation/execution outpaces the application's ability to serve requests.

This lesson belongs to the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module, where you learn to declare and operate multi-container stacks using services, networks, volumes, environment variables, healthchecks, and Compose commands. The immediate goal is to identify the boundary between **process lifecycle** and **application readiness**.

After this lesson, you will be able to:

1. Explain the differences among `created`, `running`, `healthy`, `unhealthy`, and `exited` states.
2. Predict the behavior of `depends_on` with `service_started` versus `service_healthy`.
3. Create healthchecks that accurately reflect dependency conditions, not merely confirm process existence.
4. Practice with a slow-starting backend and two clients to observe the outcomes.
5. Use `docker compose up --wait` appropriately; distinguish **waiting for readiness** from **waiting for a job to exit**.
6. Design safe startup flows for development, integration testing, and single-host deployment: with input validation, retries, timeouts, logging, and data persistence strategies.

> **Scope:** This lesson uses Docker Compose V2 on a local Docker Engine. Examples are specifically crafted to illustrate readiness; healthy status does not replace business testing, secret protection, migrations, or production monitoring.

## 2. Three Layers That Must Be Checked Separately

### 2.1. Container Lifecycle — Docker Observes the Main Process

Docker Engine tracks the main process (`PID 1`) of a container. Observable states include:

| Container Status | Interpretation | What Is **Not Yet** Guaranteed |
| --- | --- | --- |
| `created` | Container has been created, but the process has not started | No application is serving |
| `running` | Main process is still active | Application is listening on a port, able to reach a DB, or handling requests |
| `restarting` | Container is in a restart cycle | Service is serving continuously |
| `exited` | Main process has terminated with an exit code | Task succeeded; exit code must be inspected |
| `paused` | Container is paused | Application can handle requests normally |

`docker compose ps -a` displays both running and stopped containers. `docker inspect` provides `.State.Status`, `.State.Running`, `.State.ExitCode`, and other details.

**Running is a process signal, not a business guarantee.** Docker cannot infer "PostgreSQL has finished creating the schema" merely because the `postgres` process exists.

### 2.2. Health — Docker Executes a Check You Define

A container can declare a **healthcheck**. When configured, Docker periodically runs a command inside the container to self-test a predefined condition.

| Health Status | Meaning |
| --- | --- |
| `starting` | Healthcheck has not reached a final verdict yet; common right after service startup |
| `healthy` | Most recent healthchecks passed according to Docker's evaluation rules |
| `unhealthy` | Sufficient consecutive check failures per the healthcheck policy |
| No health status | Image/service does not declare an active healthcheck |

Health status does not replace container status. A container can be **`running (unhealthy)`**: the process is still alive, but the healthcheck command has failed consecutively.

When an application starts successfully:

```text
Container status: running
Health status:    starting → healthy
```

When readiness fails:

```text
Container status: running
Health status:    starting → unhealthy
```

A healthcheck is only as good as **the criteria you write**. For instance, `test -f /app/started` may report healthy even while the API rejects all requests. An HTTP request to a `/ready` endpoint is more useful when that endpoint actually verifies mandatory dependencies.

### 2.3. Business Readiness — The Application Is Ready for Specific Operations

Even when Docker reports `healthy`, a business operation can still fail if the healthcheck does not verify the relevant condition.

For example:

- `pg_isready` reports PostgreSQL is accepting connections, yet **does not prove** the schema has been migrated or test data has been seeded.
- HTTP `GET /health` returns 200, yet an order-creation request can still fail if the message broker or payment dependency is unavailable.
- Redis replies `PONG`, yet the application might lack permissions on keys or lack required data.

Therefore, distinguish:

1. **Alive/liveness:** Is the process alive and considered operational?
2. **Ready/readiness:** Can it accept specific requests required by other systems?
3. **Business correctness:** Does the business workflow actually produce the right result?

Not every system needs three separate endpoints. What matters is not attributing broader meaning to a healthcheck than what it actually measures.

## 3. `depends_on` Controls Order, While Condition Determines What to Wait For

Docker Compose lets you declare service dependencies with `depends_on`. Consider an API needing Redis:

```yaml
services:
  api:
    image: example/api:1.0  # Illustrative only, not a lab image
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
```

The short list syntax instructs Compose to start `cache` before `api`. It **does not mean Compose waits for Redis to be ready to answer PING**. The semantically equivalent condition is `service_started`.

### 3.1. Waiting for `service_started`

Written explicitly:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      cache:
        condition: service_started

  cache:
    image: redis:7-alpine
```

Compose only ensures the dependency has been **started**, not that the application inside the dependency has finished initializing or is serving reliably.

This is not a Docker Compose bug. A container orchestrator cannot automatically know what "ready" means for each application unless you declare an appropriate check.

### 3.2. Waiting for `service_healthy`

When you need Redis ready according to specific criteria:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
```

Compose will **wait for `cache` to reach the `healthy` health status** before starting the dependent `api` service. In this example, the check runs `redis-cli ping` inside the Redis container.

**Notes:**

- The `service_healthy` condition requires the dependency to have an **active healthcheck** so Compose can confirm its status; otherwise, the configuration lacks an appropriate health signal.
- It only coordinates the startup/creation phase during Compose operations. Redis can lose connectivity **after** the API is already running.
- All connections in the application should still implement proper timeouts and retries rather than assuming a dependency stays healthy forever.

### 3.3. Waiting for `service_completed_successfully` Is a Different Case

A finite job such as a migration must **finish successfully** before the API runs:

```yaml
services:
  migrate:
    image: example/migrator:1.0
    restart: "no"

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Here Compose waits for `migrate` to **exit with code 0**. It is neither `service_started` nor `service_healthy`. Both images are explanatory placeholders; real runs require valid images/commands.

### 3.4. Condition Selection Table

| Condition in `depends_on` | What Does Compose Wait For on the Dependency? | When to Use | Does Not Guarantee |
| --- | --- | --- | --- |
| `service_started` | Dependency container has been started | Process ordering when the app handles readiness itself | Connection to the dependency will succeed |
| `service_healthy` | Dependency's healthcheck reaches `healthy` | API needs DB/cache/broker ready per probe | Dependency remains healthy forever, or business data is valid |
| `service_completed_successfully` | Dependency job stops with exit code 0 | Finite migrations, seeds, or preflight jobs | Long-running services are also ready |

**Do not use `service_completed_successfully` for PostgreSQL or a web server designed to run indefinitely.** Compose could wait forever if the service never terminates normally. Conversely, do not use `service_healthy` to evaluate a batch job that actually needs to finish and return a result.

## 4. Writing Meaningful Healthchecks

### 4.1. Basic Structure

Example HTTP service with the `wget` utility:

```yaml
services:
  web:
    image: nginx:stable-alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
```

Explanation:

- `test`: command run **inside the container** to evaluate status. Exit code `0` typically means the healthcheck passed; non-zero reports failure.
- `interval`: time between checks per Engine policy.
- `timeout`: time limit for each check.
- `retries`: number of consecutive failures needed for the container to be marked `unhealthy` under Docker rules.
- `start_period`: grace period right after starting. Failures during this window do not count toward the failure threshold; **if an early check succeeds, Docker may begin counting subsequent failures immediately even within the start period**.

`start_period` **is not a sleep command** and does not guarantee a service takes "a full 10 seconds to become ready." If the probe succeeds right away, the container can become `healthy` before 10 seconds elapse.

### 4.2. `CMD` vs. `CMD-SHELL`

With `CMD`:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
```

Docker runs the program and arguments via exec directly. The example above **always succeeds**, so it is only useful for illustrating syntax; it is **not** a healthcheck fit for production.

With `CMD-SHELL`:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /run/app/ready.flag"]
```

Docker executes the command via the container's shell, allowing comparisons, pipelines, and shell operators. However, the image must include a shell and the invoked utilities. Distroless images may **lack `sh`, `curl`, or `wget`**; in that case, use tools present in the image, a check command provided by the application, or design the probe around the runtime's capabilities.

### 4.3. Do Not Only Check "Does the Process Exist"

Weak-signal healthchecks:

```yaml
healthcheck:
  test: ["CMD-SHELL", "ps aux | grep app"]
```

This command can return a false positive because `grep` itself appears in the process list, and it does not prove the app can handle requests.

More meaningful checks:

| Service | Example Check | Limitations to Remember |
| --- | --- | --- |
| HTTP API | `GET /ready` returns success code, with timeout | Endpoint must check real dependencies without becoming too heavy |
| PostgreSQL | `pg_isready -U appuser -d appdb` | Accepting connections does not prove migrations/seeds finished |
| Redis | `redis-cli ping` | PONG does not guarantee all app commands will succeed |
| Broker | Readiness command/endpoint supported by the broker | Must verify the right vhost/cluster/credentials if needed |
| Worker | Check worker is connected to broker and registered to consume | Does not mean all future jobs will certainly succeed |

A healthcheck can be defined in a Dockerfile or overridden by a Compose service's `healthcheck`. If an image already includes an effective healthcheck, you do not necessarily have to redeclare it; however, understand its actual behavior before relying on `service_healthy`.

### 4.4. Probe Security

Avoid letting healthchecks print passwords, tokens, or connection strings containing secrets into logs. Do not put real credentials directly in YAML if they can leak through repositories or `docker compose config`. For real systems, consider runtime secret mechanisms and a readiness endpoint designed to return **minimal sensitive information**.

A passing healthcheck does not replace PostgreSQL authentication, TLS, network isolation, or data backups. It only states that **the specific probe just succeeded**.

## 5. Preparing the Lab: Intentionally Slow-Starting Backend

To observe the difference without relying on how fast or slow a machine initializes a database, the lab uses a **Python HTTP backend that intentionally delays 12 seconds** before opening its port. During that interval, the Python process is already running, but HTTP is not serving yet.

Two clients:

- `client-started`: waits only for the backend container to be **started**, then attempts HTTP **once**.
- `client-healthy`: waits for the backend to be **healthy**, then attempts the same HTTP request.

The two runs use **two different project names** so the backend from the first run does not remain an already-healthy container for the second run.

### 5.1. Requirements

- Docker Engine running and Docker Compose V2 functional.
- Machine able to pull `python:3.12-alpine` and `busybox:1.36`.
- Create a **dedicated** directory for the lesson, such as `compose-readiness-lab/`.
- The lab uses internal networking only; **no host port publishing**, no real database, and no named volumes are created.

### 5.2. Create `compose.yaml`

```yaml
services:
  backend:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import time
        from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

        print("Backend process started; warming up", flush=True)
        time.sleep(12)
        print("Backend HTTP ready on port 8000", flush=True)
        server = ThreadingHTTPServer(
            ("0.0.0.0", 8000),
            SimpleHTTPRequestHandler,
        )
        server.serve_forever()
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/",
              timeout=2,
          ).close()
      interval: 2s
      timeout: 3s
      retries: 10
      start_period: 3s
    networks:
      - labnet

  client-started:
    image: busybox:1.36
    profiles: ["started"]
    depends_on:
      backend:
        condition: service_started
    command:
      - sh
      - -c
      - |
        echo "Client after service_started: testing HTTP once"
        if wget -q -O /dev/null http://backend:8000/; then
          echo "REQUEST_OK"
          exit 0
        else
          echo "REQUEST_FAILED_EARLY"
          exit 10
        fi
    restart: "no"
    networks:
      - labnet

  client-healthy:
    image: busybox:1.36
    profiles: ["healthy"]
    depends_on:
      backend:
        condition: service_healthy
    command:
      - sh
      - -c
      - |
        echo "Client after service_healthy: testing HTTP once"
        if wget -q -O /dev/null http://backend:8000/; then
          echo "REQUEST_OK"
          exit 0
        else
          echo "REQUEST_FAILED"
          exit 11
        fi
    restart: "no"
    networks:
      - labnet

networks:
  labnet:
```

### 5.3. Why Does This Example Separate the Two States?

**`backend`:**

- Runs Python as the main process. Docker can report the container as `running` as soon as Python begins executing.
- Python prints `Backend process started; warming up` and then **sleeps 12 seconds** before creating the HTTP listener on `0.0.0.0:8000`.
- The healthcheck uses Python `urllib.request` (built into the image) to call `http://127.0.0.1:8000/` **from inside the backend container itself**.
- Before the HTTP listener appears, the probe typically fails to connect; once the server is serving, the probe succeeds and the container becomes `healthy`.

**`client-started`:**

- Has `condition: service_started`, so it does not wait for the healthcheck to succeed.
- Sends **one** request with no retries. If the backend is not ready yet, the job prints `REQUEST_FAILED_EARLY` and exits with code `10`.
- Uses `profiles: ["started"]` so it only runs in its dedicated experiment.

**`client-healthy`:**

- Has `condition: service_healthy`, so Compose must wait for the backend's healthcheck to pass before starting the client.
- Sends the same HTTP request; expected outcome is `REQUEST_OK` and exit code `0`.
- Uses a separate `healthy` profile to avoid accidentally starting both clients at once.

**`networks.labnet`:** All three services share the same network. Clients call `http://backend:8000/` by **service name and container port**, rather than the client's `localhost`, and without needing `ports` published to the Docker host.

**`restart: "no"`:** The clients are finite jobs, letting us inspect their exit codes after they stop. This differs from a restart policy for a long-running web server.

> The 12-second duration was chosen to make the startup error easy to observe, though container scheduling timing varies across hosts. The purpose is to demonstrate the mechanism; if `client-started` happens to run after the backend is ready and also succeeds, that **does not make `service_started` a readiness guarantee**. Observe log ordering and states rather than judging from a single run.

## 6. Experiment A — Container Started, HTTP Not Ready Yet

### 6.1. Preflight

In the directory containing `compose.yaml`:

```bash
docker compose -p ready-started --profile started config --quiet
docker compose version
```

`config --quiet` validates the Compose model before creating resources. Because the lab contains no real secrets, you can view the full configuration via `docker compose -p ready-started --profile started config` if needed for reference.

### 6.2. Starting the Client That Depends on `service_started`

```bash
# Select only client-started; Compose starts the required backend automatically
docker compose -p ready-started --profile started up -d client-started

# Wait for the client job to finish; wait waits for container stop, not healthy
docker compose -p ready-started --profile started wait client-started

# View final status of the entire project and logs
docker compose -p ready-started --profile started ps -a
docker compose -p ready-started --profile started logs backend client-started
```

When startup unfolds in the expected order:

1. Docker starts the `backend` container; Python logs `Backend process started; warming up`.
2. The `backend` container is `running`, yet HTTP port 8000 is **not listening yet**.
3. Compose sees the dependency is **started**, and starts `client-started`.
4. The client sends a request to `backend:8000` too early; the request fails, and the client prints `REQUEST_FAILED_EARLY` and exits with code **10**.
5. After the configured delay, the backend opens its HTTP listener and the healthcheck later becomes `healthy`.

**Nature of the failure:** The service DNS name may be right, the network connected, and the image running—yet the application is not ready. Adding `ports:`, `expose:`, or changing hostnames **will not fix** readiness timing in this case.

### 6.3. Reading Status and Exit Code at the Right Layer

`docker compose ps -a` shows that the client has `exited`, but to read the exact client exit code from Docker Engine on bash/zsh:

```bash
cid="$(docker compose -p ready-started --profile started ps -a -q client-started)"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

On PowerShell:

```powershell
$cid = docker compose -p ready-started --profile started ps -a -q client-started
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' $cid
```

When the request fails as expected, the output looks like `exited 10`. `docker compose wait` returns because **the client stopped**; do not treat its return as proof that the client **succeeded**.

Check the backend's health on bash/zsh:

```bash
bid="$(docker compose -p ready-started ps -q backend)"
docker inspect --format '{{.State.Status}} / {{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$bid"
```

If run immediately after `up`, you may see `running / starting`; if run after the backend serves HTTP and the probe passes, you may see `running / healthy`. **The same container** transitions through those health statuses while `.State.Status` remains `running`.

### 6.4. Do Not "Fix" a Race Condition by Assuming Requests Will Get Lucky

If you run the client again once the backend is healthy, it may succeed even with `service_started`. That is not proof the old configuration was right: the dependency container **has simply already passed its slow startup phase**. To evaluate systematically, test on a **fresh** stack, observe wait times, and use appropriate conditions.

## 7. Experiment B — Waiting for `service_healthy` Before Running the Client

This run uses a different project name `ready-healthy` so a new backend goes through the slow startup from the beginning.

```bash
docker compose -p ready-healthy --profile healthy config --quiet

# Compose brings up backend, waits for healthcheck healthy, then starts client-healthy
docker compose -p ready-healthy --profile healthy up -d client-healthy

# Client is a short job; wait for it to finish
docker compose -p ready-healthy --profile healthy wait client-healthy

docker compose -p ready-healthy --profile healthy ps -a
docker compose -p ready-healthy --profile healthy logs backend client-healthy
```

**Expected** results:

- `backend` starts the Python process first, failing healthchecks while sleeping.
- After Python opens the HTTP port and the probe passes, Docker reports `backend` as **healthy**.
- Only then does Compose start `client-healthy`; it calls `http://backend:8000/` successfully and prints `REQUEST_OK`.
- `client-healthy` exits with code **0**; `backend` continues running.

Read the exit code:

```bash
cid="$(docker compose -p ready-healthy --profile healthy ps -a -q client-healthy)"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

When the condition is met, the result contains `exited 0`.

### Comparing the Two Runs

| Observation | Run A: `service_started` | Run B: `service_healthy` |
| --- | --- | --- |
| Backend before client is allowed to start | Container has started | Backend healthcheck succeeded |
| Could the backend still be sleeping/initializing? | **Yes** | No longer in the pre-probe phase per lab design |
| When does the client try HTTP? | Immediately upon start under the weaker condition | After health succeeds |
| Typical outcome observed in lab | `REQUEST_FAILED_EARLY` / exit 10 | `REQUEST_OK` / exit 0 |
| Long-term guarantee after client runs? | No | **Also no**; backend can fail later |

What you learn is not "that `service_started` always fails," but that **`service_started` does not guarantee readiness, whereas `service_healthy` requires health evidence before starting dependents**.

### Cleaning Up Both Lab Projects

Because the lesson creates no volumes, after reading logs and collecting results:

```bash
docker compose -p ready-started --profile started down
docker compose -p ready-healthy --profile healthy down
```

The two commands target separate project names so they will not touch other Compose stacks. `down --volumes` is unnecessary. Never run similar cleanup commands against a project containing a production PostgreSQL database without verifying the project name and persistent data.

## 8. `docker compose up --wait`: Waiting for Running or Healthy State

In addition to `depends_on`, Compose V2 offers the `--wait` flag on `up`:

```bash
docker compose -p ready-check up -d --wait --wait-timeout 60 backend
```

In this example:

- `up` starts the `backend` container.
- `-d` runs in the background; `--wait` also implies detached mode in supporting Compose versions.
- `--wait` waits for services to reach **running/healthy** according to Compose criteria: services with a healthcheck must become healthy, while services without a healthcheck may satisfy the requirement once running.
- `--wait-timeout 60` sets a 60-second wait limit; exceeding it may report a failure.

With `backend` in the lab, Compose must wait for the HTTP healthcheck, not just for the Python process to become running.

After the command finishes successfully:

```bash
docker compose -p ready-check ps
docker compose -p ready-check logs --tail=30 backend
docker compose -p ready-check down
```

### `up --wait` Is Not the Same as `depends_on: service_healthy`

| Tool | Which Condition Is It Waiting For? | Where Does It Apply? |
| --- | --- | --- |
| `depends_on: service_started` | Dependency has started | Ordering constraint before a dependent service starts |
| `depends_on: service_healthy` | Dependency reports healthy | Readiness constraint before a dependent service starts |
| `up -d --wait` | Started services reach running/healthy | CLI flag waiting for stack/services to be ready before returning control |
| `docker compose wait job` | Job container stops | Waits for **completion**, not readiness |
| `service_completed_successfully` | Finite dependency exits with code 0 | Lets the next service run after a successful job |

If a service **has no healthcheck**, `up --wait` **does not invent** a deep application check; `running` may be enough for the command to return. Therefore, for services that genuinely need readiness, declare an appropriate healthcheck.

**Trap with short-lived jobs:** `up --wait` is not a reliable way to wait for a batch job to **complete successfully**. A job can be `running` before finishing its work, or exit before Compose observes it meeting the wait condition. For jobs, use `service_completed_successfully`, check exit codes, use `docker compose wait` combined with inspect, or use `up --exit-code-from <job>` / `run --rm <job>` depending on your CI workflow.

## 9. When a Dependency Is Healthy and Later Becomes Unhealthy

This is a very important limitation of `depends_on`.

Suppose:

1. Redis becomes `healthy`.
2. Compose starts the API thanks to `depends_on: service_healthy`.
3. The API starts handling requests.
4. A network outage occurs or Redis hangs, and Redis's health status turns `unhealthy`.

Compose **does not automatically stop the API and recreate it immediately just because a dependency is no longer healthy**. `depends_on` primarily handles **ordering and conditions when services are started by Compose**; it is not a controller that remediates all subsequent state changes.

Similarly, Docker Engine does not automatically restart a container **solely because its health status turns unhealthy** if the main process is still running. A typical restart policy relies on container lifecycle/exit events; health-driven recovery requires another mechanism that is explicitly designed and verified.

### 9.1. Writing Clients with Timeouts and Retries

Even when a dependency is healthy at API startup, connections can still fail due to restarts, network partitions, resource limits, or DNS changes when containers are recreated.

Pseudo-code:

```text
for attempt in 1..MAX_ATTEMPTS:
    try:
        connect to database with connection timeout
        perform a small required operation
        success → continue
    catch transient connection error:
        if attempts exhausted → fail with clear error
        wait with capped exponential backoff + jitter

start application listeners only after mandatory initialization
```

Principles:

- Enforce a **maximum number of attempts** or deadline; never retry indefinitely and mask failures.
- Distinguish transient errors from unrecoverable ones (wrong credentials, incompatible schema).
- Keep timeouts so requests never hang forever.
- Avoid a "thundering herd" when multiple replicas start simultaneously by using backoff and jitter.
- Log status clearly without printing secrets.

### 9.2. `depends_on.restart: true` Is Not General Auto-Recovery

In Compose long syntax you may see:

```yaml
depends_on:
  db:
    condition: service_healthy
    restart: true
```

`restart: true` **inside `depends_on`** relates to Compose performing explicit dependency update/restart operations and restarting the dependent service accordingly. It **does not** mean "if the DB crashes or turns unhealthy, the API will always restart automatically," and it is **different** from `restart: unless-stopped` at the service level. Check your Compose version and test the desired behavior instead of treating it as a substitute for retries.

## 10. Real-World Pattern: PostgreSQL, API, and Migration

The Python lab makes the mechanism clear. In a real stack, dependencies might be PostgreSQL and an API. An illustrative configuration:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: example_only_not_for_production
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    networks:
      - backend

  api:
    image: example/private-api:1.0   # Illustrative image, not guaranteed to exist
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:
```

**Key points explained:**

- The PostgreSQL container can be `running` before `pg_isready` succeeds.
- `api` waits for `db`'s healthcheck to succeed when bringing up the stack.
- The API connects via DNS `db:5432` on the `backend` Compose network, not the API container's `localhost`, and without publishing PostgreSQL ports to the host.
- PostgreSQL data in the `db_data` named volume can persist across `up/down`; existing data **is not automatically reinitialized** simply by changing the image or variables.
- `pg_isready` does not confirm the schema has been migrated. If the API requires a specific schema version, a separate migration job or controlled initialization process is needed.

**Security note:** The password in the example is a **dummy value for explanation**, not for production. Do not commit or print real passwords in YAML, `docker compose config` output, or logs. When deploying, use an appropriate secret mechanism and manage access permissions.

### 10.1. Migrations Must Complete, Not Merely "Have Started"

A design with a `migrate` job can require both conditions:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Healthcheck and volume similar to the example above.

  migrate:
    image: example/private-migrator:1.0  # Illustrative
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/private-api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Meaning:

1. Compose waits for the database to become **healthy** before launching migration.
2. Migration runs and **must exit with code 0**.
3. Only then is the API allowed to start according to the declared constraint.

This is a **structural pattern**; the application/migration images in the example are not provided so it cannot be run verbatim. In production, migrations must be written idempotently where appropriate, with locking/concurrency protection, proper backups, and a rollback/schema-compatibility plan.

## 11. Integration Testing and CI: Avoiding Tests Running Before Readiness

In CI, flaky "sometimes passes, sometimes fails" tests often happen because the test runner executes immediately after `docker compose up -d` without checking readiness.

A better workflow:

1. Choose a unique project name for each CI job, such as `-p ci-4821`, to namespace containers/networks/volumes per project.
2. Supply valid images and environment variables; protect secrets in CI and do not print them to logs.
3. Start dependent services using `up -d --wait --wait-timeout ...` when they have appropriate healthchecks.
4. Run required migrations/seeds/fixtures after the database is ready; do not infer a complete schema from `pg_isready`.
5. Run the test runner with its exit code propagated accurately to CI; save logs and artifacts before cleanup.
6. Run cleanup even when tests fail, without letting the cleanup command's exit code mask the test result.

Command skeleton example (assuming a Compose file with valid `db` and `api` services):

```bash
# Wait for brought-up services to reach running/healthy
docker compose -p ci-4821 up -d --wait --wait-timeout 90 db api

# Run dedicated tests and let the test runner determine the exit code
docker compose -p ci-4821 run --rm test

# Collect logs for analysis
docker compose -p ci-4821 logs --no-color --timestamps db api

# Clean up the right project in the CI system's finally/always step
docker compose -p ci-4821 down
```

This is a **workflow pattern**, not runnable commands if `test` is not declared in Compose or the `api` image is a placeholder. In real CI, ensure cleanup runs in an **always** step and the exit code of `run --rm test` is preserved.

### Host Ports Do Not Prove Readiness

Even if `docker compose ps` shows `0.0.0.0:8080->3000/tcp`, that primarily proves Docker configured the **port mapping**. It does not prove the API has bound port 3000 or is handling requests successfully.

For a test runner on the same Compose network, access `http://api:3000` using the **service name and container port** rather than publishing a fixed host port. This helps multiple concurrent CI jobs run with fewer conflicts.

## 12. Diagnosing When a Container Is Running but the Service Is Not Ready

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `docker compose ps` shows running but API DB connection is refused | DB is still initializing, not listening yet, or not accepting connections | Add a real healthcheck, use `service_healthy`, and add retries |
| `depends_on` short list used, yet API still starts too early | Short list only enforces startup order | Switch to long syntax with `condition: service_healthy` |
| `up --wait` returns too quickly for an unusable service | Service has no active healthcheck | Add a readiness probe; do not treat `running` as sufficient |
| Health status stays `starting` | Probe hasn't passed yet, still within grace period, or misconfigured | Inspect logs, test healthcheck command in image, check `start_period` |
| Health status is `unhealthy` even though app process is running | Probe failing, app not ready, or wrong command/path/port | Check `docker inspect .State.Health`, logs, and test the endpoint |
| Healthcheck fails with `curl: not found` | Image lacks the `curl` utility | Use a tool available in the image or an application-provided check |
| HTTP healthcheck returns 200 but business tests fail | Endpoint is too shallow; dependencies or schema not ready | Improve readiness check, run migrations/seeds, run business checks |
| `depends_on: service_healthy` does not restart API when DB turns unhealthy later | Condition primarily applies when Compose starts services | Add retries, timeouts, and monitoring/recovery mechanisms |
| `wait backend` blocks terminal even though backend is healthy | `docker compose wait` waits for **container stop** | Use `up --wait` to wait for readiness |
| Job finishes yet CI reports PASS | Only waited for container stop without reading exit code | Check `.State.ExitCode` or use `--exit-code-from` / `run --rm` |
| Test connecting to `localhost:5432` from API container fails | `localhost` is the API container itself, not PostgreSQL | Use service name `db:5432` on the shared network |
| Edited healthcheck YAML then ran `restart`, behavior unchanged | Restart does not recreate containers to apply new configuration | Run `docker compose config` then `up -d`, verify new container |
| DB becomes healthy slowly first time, quickly on later runs | Volume already contains data so initial bootstrap is skipped | Test both clean init and upgrade paths; manage volumes safely |
| Container repeatedly restarts and never becomes ready | PID 1 exits, restart policy, or bad config | Check `ps -a`, logs, exit code, and resource limits |

### Non-Destructive Inspection Command Set

```bash
# Check the Compose model after interpolation
docker compose -p ready-healthy --profile healthy config

# Both running and stopped containers
docker compose -p ready-healthy --profile healthy ps -a

# Follow backend and client logs
docker compose -p ready-healthy --profile healthy logs --tail=100 backend client-healthy

# Get backend ID to inspect status
docker compose -p ready-healthy ps -q backend

# Check CLI version and supported flags
docker compose version
docker compose up --help
```

When querying Docker inspect, `.State.Health.Log` can hold recent healthcheck results if the container has a healthcheck. Only share logs or `docker compose config` with authorized parties; they may contain paths, endpoints, or sensitive values printed by the application.

### Distinguishing DNS, Listener, and Readiness Errors

If a client's request to `http://backend:8000/` fails, investigate in order:

1. **Network:** Are client and backend on the same Docker network? Are service names accurate?
2. **DNS:** Does the service name `backend` resolve from the client?
3. **Listener:** Has the backend bound `0.0.0.0:8000` (or the appropriate container IP), or only `127.0.0.1` inside the backend?
4. **Readiness:** The listener accepts requests, but has the backend met its business conditions?
5. **Auth/config:** Are secrets, database permissions, schema, and runtime variables correct?

Do not fix a readiness issue by adding `ports` to the host if the client is already on the same network. `ports` publishes host ports; service-to-service traffic uses **container ports** and DNS names on the Compose network.

## 13. Self-Check Exercises

### Question 1. Running Does Not Mean Ready

The PostgreSQL container is `running`, yet the API fails to connect to `db:5432` during the first 5 seconds. Can you conclude the PostgreSQL container is broken?

**Suggested answer:** Not yet. A running container process does not mean the database is accepting connections. Check the healthcheck, DB logs, listening status, and connection configuration; use `service_healthy`, timeouts, and retries.

### Question 2. Short Syntax of `depends_on`

```yaml
services:
  api:
    depends_on:
      - db
```

What does Compose wait for on `db`?

**Suggested answer:** Primarily for `db` to **start**, not for the database to become healthy. Long syntax `condition: service_healthy` requires a healthcheck to wait for readiness.

### Question 3. Healthcheck with Wrong Criteria

An API has healthcheck `test: ["CMD", "true"]`. The container reports `healthy`. Can this signal be used to prove the API serves HTTP?

**Suggested answer:** No. The probe always succeeds without testing HTTP. Healthy only reflects the test command, so you need a meaningful probe such as a request to `/ready` with an appropriate timeout and criteria.

### Question 4. Wait for Migration or Wait for Database Healthy?

An API requires the database to be migrated, yet `pg_isready` succeeds as soon as PostgreSQL accepts connections. Is `depends_on: db: condition: service_healthy` alone enough?

**Suggested answer:** Not necessarily. You need a migration/seed job to complete—for instance, a migration service depending on the database being healthy, and the API depending on the migration with `service_completed_successfully`—alongside schema compatibility checks and retries.

### Question 5. `up --wait` Without a Healthcheck

A Python service sleeps 20 seconds before opening an HTTP listener, with no healthcheck. Is `docker compose up -d --wait` guaranteed to wait until HTTP is ready?

**Suggested answer:** No. For a service without a healthcheck, `running` can be enough for `--wait` to finish. Add an HTTP healthcheck or another readiness check step.

### Question 6. What Is `docker compose wait` Waiting For?

A developer runs `docker compose wait backend` on a continuously running web server. The command does not return control even though health is `healthy`. Why?

**Suggested answer:** `compose wait` waits for **the container to stop**, not for readiness. To wait for running/healthy, use `up --wait`; to wait for a batch job to finish, use `wait` with a finite job and check its exit code.

### Question 7. Dependency Fails After API Is Already Running

The API started after Redis became healthy. Half an hour later, Redis turns unhealthy. Does Compose automatically restart the API because of `depends_on: condition: service_healthy`?

**Suggested answer:** Not by default. That condition coordinates when Compose starts services; the system needs retries, timeouts, health monitoring, and an appropriate recovery policy when a dependency fails later.

### Question 8. Comparing the Two Projects in the Lab

In `ready-started`, the client exits with code 10; in `ready-healthy`, the client exits with 0. Where does the difference come from if both call `http://backend:8000/`?

**Suggested answer:** The difference lies in the `depends_on` condition: `service_started` lets it run once the container starts while the backend may still be sleeping; `service_healthy` waits for the HTTP healthcheck to pass. Actual outcomes can depend on timing, but the semantic guarantees differ.

### Question 9. Does a Healthcheck Automatically Prevent Corrupt Data?

PostgreSQL is healthy, yet a failed migration left the schema only partially updated. Docker reports the DB as healthy. What does that prove?

**Suggested answer:** It only proves the declared DB check passed (usually connection acceptance). Schemas/transactions/migrations must be controlled by a dedicated workflow with backups and data checks; a healthcheck does not replace business compatibility testing.

## 14. Checklist When Designing Multi-Service Startup

- [ ] I distinguish **container running** from **service meeting readiness**.
- [ ] I do not treat the short-list `depends_on` syntax as a mechanism for waiting until a database is ready.
- [ ] I use `condition: service_healthy` when a dependency genuinely needs to reach health before another service runs.
- [ ] Dependencies have healthchecks **executable inside the image** that measure useful conditions.
- [ ] I distinguish `running`, `healthy`, `unhealthy`, and `exited` when inspecting `ps`/`inspect`.
- [ ] I include timeouts, retries, and clear error reporting for connections that might drop after startup.
- [ ] I do not treat `up --wait` as a complete business verification if a service lacks a healthcheck.
- [ ] I use `service_completed_successfully` or appropriate exit-code mechanisms for finite migration/test jobs.
- [ ] I do not use `docker compose wait` to wait for a web server to become healthy.
- [ ] I do not expose unnecessary host ports just so two services on the same network can communicate.
- [ ] I do not place production passwords in healthchecks/YAML/logs; I use proper secrets management.
- [ ] I manage database/seed volumes and migrations separately, rather than deleting data to fix every startup error.
- [ ] I test both **cold starts** and starts with existing data, especially in integration testing.
- [ ] I use consistent project names, `-f` file sets, env sources, and Docker contexts when checking, starting, and cleaning up stacks.

**Key takeaway:** **`running`** indicates the main process is active; **`healthy`** indicates the healthcheck you defined passed. With Docker Compose, **`service_started` only waits for startup**, whereas **`service_healthy` waits for the dependency to reach health before the dependent service starts**. Even when healthy, applications still need retries, timeouts, migration controls, and post-startup failure monitoring. Designing these boundaries properly helps multi-container stacks avoid race conditions, reduces flaky CI tests, and enables more reliable deployments.
