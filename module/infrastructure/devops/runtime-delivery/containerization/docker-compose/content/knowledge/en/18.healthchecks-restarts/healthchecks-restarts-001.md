# Declaring a healthcheck using a command appropriate for the image

## 1. Why can a running container still not be ready?

When using **Docker Compose** to spin up a multi-container stack, `docker compose up -d` may report that a container is already in the **Up** state, yet:

- The API has not opened its port yet because it is still loading configuration, loading a model, or initializing a database connection pool.
- PostgreSQL is still starting up or recovering, so it does not accept normal connections yet.
- The Redis process is running, but clients cannot connect to the Redis server.
- Nginx is running, but the main endpoint returns an HTTP error code.
- A healthcheck using `curl` fails with `curl: not found` even though the server is serving requests: **the image does not contain the curl program**.

Docker Engine knows that the container's main process is running, but that alone **does not tell you whether the application is able to serve traffic**. A `healthcheck` is a check command executed on a schedule **inside the container**, returning an exit code to Docker to classify health.

This lesson belongs to the **Health and Restarts** chapter in the **DEVOPS_DOCKER_COMPOSE** module. The focus is on **choosing a healthcheck command that actually exists in the image, checking the right port/endpoint, and reflecting readiness**. After that, you will use healthchecks for `depends_on`, inspect results with the Docker CLI, and distinguish healthchecks from restart policies. The examples are tied to a development/integration-testing stack with services, networks, volumes, environments, healthchecks, secrets, and dependencies.

> **Principle:** a healthcheck written in valid YAML that invokes a **binary that does not exist in the image**, uses the wrong shell, or checks the wrong URL can cause the container to be marked `unhealthy` even when the application is running normally. Verify the **probe command from inside the exact image/container** before concluding that the application is broken.

## 2. The three health states and what produces them

When a container has an effective healthcheck, Docker tracks an additional state:

| State | Meaning | Does it mean the container has stopped? |
|---|---|---|
| `starting` | No healthy conclusion yet; usually the phase right after start/restart | No |
| `healthy` | Most recent probe succeeded; the healthcheck command's exit code is `0` | No |
| `unhealthy` | Probes failed consecutively up to the `retries` threshold after the `start_period` condition | **No** — the main process may still be running |
| No health state | No effective healthcheck declared, or the healthcheck has been disabled | Cannot infer readiness from health state |

A normal container still has runtime states `running`, `exited`, or `restarting`. Health is a **separate evaluation axis** and does not replace process state.

### Healthcheck exit codes

| Exit code | Docker interpretation |
|---|---|
| `0` | Probe succeeded: the container is considered healthy |
| `1` | Probe failed |
| `2` | Reserved per the Dockerfile reference; **do not use** as an intentional probe exit code |
| Other non-`0` codes | Not successful; error details may appear in the health log |

Because Docker relies on the **exit code**, a command that prints `OK` but still returns an error code is not considered healthy. Conversely, a command that always returns `0` even when the API is broken is a **false-success healthcheck**.

Conceptual example:

```sh
# Wrong: prints a message but always forces success
curl -f http://127.0.0.1:8000/ready || true

# More sensible if the image actually has curl:
curl -fsS http://127.0.0.1:8000/ready || exit 1
```

The second line must be paired with choosing the right readiness endpoint, because an HTTP 200 from a static page does not necessarily mean the application can handle business operations.

### State lifecycle

```mermaid
flowchart TD
    Create["Docker creates container with healthcheck"]
    Starting["Health: starting"]
    Check{"Run probe command<br/>exit code 0?"}
    Healthy["Health: healthy"]
    Count["Increment consecutive failures<br/>outside grace period"]
    Unhealthy["Health: unhealthy"]
    Create --> Starting --> Check
    Check -->|"Yes"| Healthy
    Healthy --> Check
    Check -->|"No"| Count
    Count -->|"Below retries"| Check
    Count -->|"Reached retries"| Unhealthy
    Unhealthy --> Check
    Check -->|"Probe succeeds again"| Healthy
```

During `start_period`, Docker does not count probe failures toward the failure count for concluding unhealthy; **the probe still runs**, rather than waiting for the entire period to elapse before checking. Once a probe succeeds during this period, Docker considers the container to have finished starting up, and subsequent failures can be counted normally.

**There is no default "unhealthy → auto-restart" step** in the diagram. Normal Docker restart policies react to the process/container **exiting**, not merely to a failing healthcheck.

## 3. Declaring a healthcheck in compose.yaml

### 3.1. A minimal correct example for a Python image

```yaml
services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
```

Why is this command appropriate?

1. The `python:3.12-alpine` image definitely has the `python` interpreter, because it is the core component of the image.
2. `urllib.request` belongs to the **Python standard library**, requiring no installation of `curl`/`wget`.
3. The probe calls `127.0.0.1:8000` **inside the container**, where the Python HTTP server is listening.
4. When the endpoint is unreachable or returns an HTTP error such as 404/500, `urlopen` can raise an exception and Python exits with a non-`0` code.
5. The request's `timeout=2` is shorter than Docker's `timeout: 3s`; the probe will not hang indefinitely waiting on the network.

This pattern only checks a simple Python HTTP server. For a real API, you should call a **dedicated readiness endpoint** defined by the application, rather than assuming root `/` indicates that the database/queue/serving capability is ready.

### 3.2. Healthcheck fields

| Field | Example | Meaning |
|---|---|---|
| `test` | `["CMD", "python", "-c", "..."]` | Command run **inside the container**, determining success/failure via exit code |
| `interval` | `5s` | Time interval between checks during the normal phase |
| `timeout` | `3s` | Maximum time for a single probe execution; exceeding it counts as failure |
| `retries` | `3` | Number of consecutive failures required to mark `unhealthy` |
| `start_period` | `20s` | Grace period for startup; failures during this period usually do not count toward the threshold |
| `start_interval` | `2s` | Check cadence during the startup phase; requires a supporting Compose/Engine version |
| `disable` | `true` | Disables the service/image healthcheck when intentionally needed |

The Dockerfile reference lists typical default values for healthcheck as `interval=30s`, `timeout=30s`, `retries=3`, and `start_period=0s`. When a startup probe needs its own cadence, the default `start_interval` in modern Engines is around `5s`, though support depends on the version.

**Version note:** `start_interval` is supported by Compose starting from **Docker Compose 2.20.2**; Docker Engine requires **25.0+** for the corresponding option. In older environments, omit this field and set `start_period`/`interval` appropriately.

Example adding `start_interval` only after verifying versions:

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 30s
  start_interval: 2s
```

`start_period` is **not** a fixed delay before the first probe; it is a failure-exemption period. `start_interval` enables faster checks during that period.

### 3.3. Do not calculate deadlines with a rigid formula

A configuration of `interval: 5s`, `retries: 3` does not guarantee that the unhealthy state will appear after exactly 15 seconds. Actual timing also depends on each probe's execution time, `timeout`, `start_period`, `start_interval`, startup behavior, and the scheduler.

If you are setting a wait budget for CI, use `docker compose up --wait --wait-timeout N` with a realistic time budget, rather than assuming "interval × retries" is an exact deadline.

## 4. Choosing CMD vs. CMD-SHELL based on the image

Compose supports the following forms of `healthcheck.test`.

### 4.1. CMD: invoke an executable directly, without a shell

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
```

Docker locates the `redis-cli` program inside the container and passes the `ping` argument. It does not go through `/bin/sh -c`, so:

- There is no shell expansion such as `$VARIABLE`, pipes `|`, `&&`, `||`.
- The image does not need to have a shell.
- Quoting and exit codes are easier to control.
- **You must still ensure the executable exists in the image**, along with any required libraries/runtime.

For the official Redis image, `redis-cli` is the right tool; a simple healthcheck can rely on this command's exit code. When Redis is configured with authentication/TLS, the probe must be designed accordingly; do not put a literal password in the command where it can be exposed via metadata/logs.

### 4.2. CMD-SHELL: use the container's shell

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
```

Docker invokes a shell inside the container to execute the command string. On Linux, this is typically `/bin/sh`; the shell configuration can be affected by the image/Engine.

Advantages: can use pipes, conditional operators, redirection, and runtime environment variables.

Disadvantages:

- If the image **has no shell** (for example, distroless images), `CMD-SHELL` will fail.
- `wget`/`curl`/`grep` **are not guaranteed to be available**, even when the image has a shell.
- If chaining multiple commands, you must ensure the exit code reflects **the actual check result**, avoiding cases where the last command accidentally always returns 0.

**A test string written directly** is equivalent to the `CMD-SHELL` form:

```yaml
healthcheck:
  test: "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"
```

Do not use this string without first checking that the image has `/bin/sh` and `wget`.

### 4.3. NONE syntax and disable

When an image already has a `HEALTHCHECK` in its Dockerfile but you **intentionally do not want to use it**:

```yaml
services:
  worker:
    image: an-image-with-healthcheck:approved
    healthcheck:
      disable: true
```

Or use `test: ["NONE"]` per the Compose Specification. This is a **conceptual pattern** and requires a real image to run.

Disabling a healthcheck does not make an application "healthier"; it only removes the evaluation signal. Avoid using `disable: true` as a long-term workaround for a broken probe command; adjust the command to match the image and readiness goal.

### 4.4. HEALTHCHECK in Dockerfile vs. healthcheck in Compose

An image may already carry a healthcheck from its Dockerfile:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD /usr/local/bin/healthcheck
```

If the Compose service does not declare `healthcheck`, Docker uses the image's configuration when creating the container. When Compose declares `healthcheck`, it can **override** the image's default check.

Inspect image metadata:

```bash
docker image inspect python:3.12-alpine \
  --format '{{json .Config.Healthcheck}}'
```

Once a container exists:

```bash
docker inspect <container-id> --format '{{json .Config.Healthcheck}}'
```

The second command uses the `<container-id>` placeholder; replace it with the actual ID. For an image that does not declare `HEALTHCHECK`, image metadata may be empty; that does not prevent Compose from adding a healthcheck to the container.

## 5. Choosing commands based on what is actually in the image

**There is no single "standard healthcheck command" that works for every image.** Base it on the runtime and binaries provided by the image.

### 5.1. Recommendation table by image type

| Image/workload | Typically suitable tool | Example test | Limitations to know |
|---|---|---|---|
| Python HTTP API | `python` + `urllib.request` | `CMD python -c ...` calling `/ready` | The URL/timeout and endpoint must belong to the actual application. |
| Node.js HTTP API | `node` + built-in `http`/`https` modules | `CMD node -e ...` | No curl needed; script must return the right exit code and handle timeouts. |
| Nginx Alpine | `wget` if present in the image | `CMD-SHELL wget -q -O /dev/null ...` | Check `command -v wget`; not all Nginx images are identical. |
| Redis official image | `redis-cli` | `["CMD","redis-cli","ping"]` | PING does not prove all cache logic, auth, and data are valid. |
| PostgreSQL official image | `pg_isready` | `CMD-SHELL pg_isready ...` | Checks that the server **accepts connections**, does not verify credentials or schema. |
| MySQL/MariaDB | `mysqladmin` or an appropriate healthcheck program, if present | Image-supported probe | Binary names, options, and auth differ across images/versions. |
| Distroless/scratch image | Application binary or helper built into the image | `["CMD","/app/healthcheck"]` | Usually **has no shell/curl/wget**; the probe must be pre-packaged. |
| Non-HTTP worker | Internal side-effect-free check | Health binary/flag or worker state | Do not artificially force an HTTP endpoint just to have a probe. |

These rows are **selection patterns**, not proof that every tag of each image contains those commands. Slim, Alpine, distroless, and custom-built images can differ significantly.

### 5.2. Python: use the standard library instead of installing curl

Suppose the application actually has `/ready` on container port 8000:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
  interval: 5s
  timeout: 3s
  retries: 3
```

Advantage: leverages the interpreter and standard library already present in the Python image. **No** need to install `requests` or `curl` just for the healthcheck.

It only succeeds when the endpoint returns an actual HTTP success. If the endpoint returns 404, Python exits non-zero. This is a useful signal if the path is right, but a **false negative** if the application does not define `/ready`.

### 5.3. Node.js: use the built-in runtime

Suppose a Node.js service listens on `127.0.0.1:3000` inside the container and has a `/ready` endpoint returning 200:

```yaml
healthcheck:
  test:
    - CMD
    - node
    - -e
    - "const http=require('http'); const req=http.get('http://127.0.0.1:3000/ready',r=>{r.resume();process.exit(r.statusCode===200?0:1)}); req.setTimeout(2000,()=>req.destroy(new Error('timeout'))); req.on('error',()=>process.exit(1));"
  interval: 10s
  timeout: 3s
  retries: 3
```

`node` is the tool expected to be present in a Node.js image. The illustrative script uses the built-in `http` module and evaluates specifically for HTTP status 200. Adjust HTTPS/port/path for the real application.

This is JavaScript code inside a YAML string, not a `CMD-SHELL` command. It does not require `curl` or `/bin/sh`.

### 5.4. Nginx: do not assume curl is present by default

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
  interval: 10s
  timeout: 3s
  retries: 3
```

This pattern is suitable **if the Nginx image has a shell and wget**. In some Alpine images, BusyBox provides `wget`; in minimal or custom images, it may be absent.

Verify beforehand by running a command inside a running container:

```bash
docker compose exec web sh -c 'command -v wget'
```

If the image has no `sh`, this check will not run either—read the Dockerfile/base image or use an appropriate health binary. Do not default to installing packages directly into a running container; manual modifications are lost on recreate and make environments hard to reproduce.

### 5.5. Redis: redis-cli PING

```yaml
services:
  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
```

The `redis-cli ping` command in the Redis container suits Redis without authentication configured in a lab; the expected output when the server is ready is `PONG`. Docker relies on the **exit status**, not just the printed text.

For production Redis using AUTH/ACL/TLS, design a probe aligned with security policy; do not put `redis-cli -a password-literal` in Compose or expose secrets in the process list/logs.

### 5.6. PostgreSQL: pg_isready

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data: {}
```

This is a **design pattern**; you must create a valid secret file before running it, and never commit real passwords to Git.

Why are there `$$POSTGRES_USER` and `$$POSTGRES_DB`? Compose interpolates host `$...` variables when reading YAML; `$$` escapes the dollar sign so the **shell inside the container** expands the runtime variables `POSTGRES_USER`/`POSTGRES_DB`.

**Important limitation of pg_isready:** per PostgreSQL documentation, a valid username, password, or database name is not required to answer whether the server accepts connections. It does not prove that the application can log in successfully, that migrations have run, or that data is valid. To test business functionality, use a **separate integration test**, rather than turning the healthcheck into a heavy or data-mutating query.

`-h 127.0.0.1` selects a TCP connection inside the container. Using `pg_isready` without `-h` can use a Unix-domain socket; the right choice depends on your readiness goal and how PostgreSQL is configured.

## 6. Choosing the right target: process alive, liveness, or readiness?

Although Docker Engine only maintains a single **health status** for a container, you still must define **what is being measured**.

### 6.1. Three layers of checks

| Check type | Question | Example | Risk if misused |
|---|---|---|---|
| **Process running** | Is PID 1 still running? | `docker compose ps` | Does not guarantee the service accepts requests. |
| **Liveness** | Can the process still perform minimal work? | Internal loop / heartbeat | Checking too many dependencies can cause false negatives and restart loops. |
| **Readiness** | Is the instance ready to accept real work? | HTTP `/ready`; DB accepts connections | An overly shallow probe can be healthy while the app cannot serve business logic. |

A Compose healthcheck is commonly used as a **readiness gate** for `depends_on: condition: service_healthy`. Therefore, the endpoint should reflect **sufficient readiness for dependent services**, without being overly heavy or causing side effects.

### 6.2. Choosing address, port, and protocol from the container's perspective

Suppose the port configuration is:

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18080:8000"
```

When writing a healthcheck for **the api service itself**, the URL is typically:

```text
http://127.0.0.1:8000/ready
```

**Not** `http://127.0.0.1:18080/ready`. Port `18080` is the **published host port**, whereas the API process inside the container listens on **8000**.

Similarly, a healthcheck inside the `db` container should not call `localhost:15432` just because the host publishes `15432:5432`. It needs to check `5432` or the appropriate socket inside the container.

### 6.3. Using service names when checking from another container

A `client` container on the same Docker network can call:

```text
http://api:8000/ready
cache:6379
db:5432
```

However, a healthcheck runs **inside the container being checked**. Therefore, the local address `127.0.0.1:8000` is usually suitable for checking that service, avoiding unnecessary reliance on DNS or routing through another container.

If the application only binds to a specific interface or socket, adjust the endpoint accordingly. `127.0.0.1` is not magic that makes an app listening on the wrong port accessible.

### 6.4. Do not put the entire dependency graph into one healthcheck

For example, if an API healthcheck continuously calls the database, Redis, object storage, and an external API to decide health, then when one dependency has an issue, **all services can be marked unhealthy simultaneously** and create noise during investigation. Measure only the essential conditions for the instance to be ready for work, with a bounded timeout and without adding significant load to the system.

A good healthcheck typically:

- **Does not write/delete data**, run migrations, create users, or cause side effects.
- **Is fast and lightweight**, creating minimal expensive connections.
- Does not return secrets or sensitive stack traces.
- Has a reasonable timeout threshold so it does not hang.
- Matches the running image itself, without relying on unbundled debug tools.

## 7. Startup with dependencies: depends_on and service_healthy

Example where an API needs PostgreSQL to be ready:

```yaml
services:
  api:
    image: your-api-image:dev
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s
```

This is a **conceptual example** and will not run as-is if the API image does not exist and the database lacks init/password configuration.

Compose distinguishes the following conditions:

| `depends_on.condition` | Meaning |
|---|---|
| `service_started` | Dependency has been started; **does not wait** for health check |
| `service_healthy` | Waits for dependency to reach `healthy` per its healthcheck |
| `service_completed_successfully` | Waits for dependency to be a job that exits successfully; suited for migrations/one-off tasks |

`depends_on: service_healthy` helps **reduce race conditions when creating/starting** services via Compose. It **does not**:

- Guarantee the database stays healthy after the API starts.
- Automatically restart the API when the database turns unhealthy.
- Replace retry/backoff and timeouts in API code.
- Verify credentials/schema/migrations if the DB healthcheck is just `pg_isready`.
- Guarantee all business requests of the API are ready.

### restart: true in depends_on is not a restart policy

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

`depends_on.db.restart: true` means Compose can restart the dependent service when **performing an explicit Compose operation** on the dependency (such as restart/update). It is **not** an instruction to automatically restart the API whenever the DB is merely marked unhealthy or the daemon restarts the container on its own.

It also differs from `services.api.restart: unless-stopped` — which is the **restart policy of the API container when its process exits**, per Docker Engine rules.

## 8. Restart policies do not replace healthchecks

Example:

```yaml
services:
  api:
    image: your-api-image:dev
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
```

The two declarations perform **two independent roles**:

| Mechanism | Observes | Typical reaction |
|---|---|---|
| `healthcheck` | Probe result inside the container | Sets `starting`, `healthy`, `unhealthy` state |
| `restart: no` | Container exits | Does not auto-restart under policy |
| `restart: on-failure` | Main process exits with non-0 code | Engine may auto-restart per policy |
| `restart: always` | Container exits | Engine may restart, with specific rules for manual stop |
| `restart: unless-stopped` | Container exits / Engine restarts | Auto-restarts unless intentionally stopped per policy |
| `depends_on: condition: service_healthy` | Dependency reaches healthy when Compose starts dependent | Coordinates initial startup order |

**An `unhealthy` state alone does not cause Docker Engine to kill or restart a container.** If you want health-based self-healing, you need a dedicated monitoring/orchestration solution; do not promise that `restart: always` will solve every unhealthy case.

When probes fail repeatedly while the process is still running, the priority investigation steps are **reading the health log, reproducing the probe command, and checking actual liveness/readiness**; do not blindly delete named volumes or change restart policies just to clear the red indicator.

## 9. Lab: choosing an image-appropriate command and observing healthy → unhealthy → healthy

The lab has three services:

- `web` uses the `python:3.12-alpine` image, running an HTTP server on container port **8000**; the healthcheck uses the **Python stdlib** to check a `/ready.txt` file served over HTTP.
- `cache` uses the `redis:7.4-alpine` image; the healthcheck uses `redis-cli ping` bundled with the image. Redis has a named volume to illustrate persistent data.
- `probe` uses Python and only starts after `web` and `cache` reach `healthy` initially. It demonstrates a **startup dependency**.

Use demo data only on a development Docker Engine. No secrets or database are needed in this lab; the PostgreSQL with secrets example is shown separately because it requires proper data handling and permissions.

### 9.1. Directory structure and readiness file

Create a separate practice directory:

```text
health-image-lab/
├── compose.yaml
└── site/
    └── ready.txt
```

The `site/ready.txt` file contains only plain text:

```text
ready
```

On Bash/Zsh:

```bash
mkdir -p site
printf 'ready\n' > site/ready.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path site
Set-Content -Path site/ready.txt -Value 'ready' -Encoding Ascii
```

Make sure the `site` directory **exists** before running Compose; the lab uses the long syntax `create_host_path: false` to catch a wrong source path.

### 9.2. Complete compose.yaml

```yaml
name: health-image-lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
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
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 2
      start_period: 10s

  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_healthy
      cache:
        condition: service_healthy

volumes:
  cache_data: {}
```

**Explanation of key choices:**

- The Python HTTP server runs with `--bind 0.0.0.0` to serve on container interfaces.
- Docker publishes `127.0.0.1:18080:8000`. However, the healthcheck calls **`127.0.0.1:8000` inside the container**, not host port 18080.
- The probe uses `CMD python -c ...`, requiring neither a shell nor installing `curl`.
- `urllib.request.urlopen` opens the real URL; when `ready.txt` is missing, the server returns 404, Python receives an HTTP error, and the healthcheck exits non-zero.
- `cache` uses the `redis-cli` binary already inside the Redis image; Redis **does not publish ports to the host** because services on the same default network can call each other directly if needed.
- `cache_data` is a named volume, so a regular `down` does not delete data.
- `depends_on` only waits for **initial** readiness. An already running `probe` will not be automatically stopped by Docker when `web` becomes `unhealthy`.

### 9.3. Preflight and startup

Inside the `health-image-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d --wait --wait-timeout 60
docker compose ps
```

`docker compose config --quiet` checks syntax/model, but **does not guarantee the Python code, Redis binary, or endpoint exist**. You only know for sure when the probe runs.

`--wait` waits for services to reach running/healthy state as supported by Compose; for services without a healthcheck, the running state **does not mean business readiness**. `--wait-timeout 60` caps the wait at the CLI level and does not reset each healthcheck's `timeout`.

If your Compose version does not support `--wait` or `--wait-timeout`, use `docker compose up -d` and then inspect `docker compose ps`, `docker inspect`, and logs in the following steps.

### 9.4. Observing healthy and verifying commands inside the image

Run:

```bash
docker compose ps
docker compose logs --tail=40 web
docker compose logs --tail=40 cache
```

When the healthchecks succeed, `web` and `cache` are expected to show `healthy`; `probe` only needs to be running since it defines no healthcheck of its own.

Test the exact command executed inside `web`:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).status)"
```

Expected output: `200`. Check Redis:

```bash
docker compose exec cache redis-cli ping
```

Expected output: `PONG`.

To verify the path from the **host** when Docker Engine runs locally:

```bash
curl http://127.0.0.1:18080/ready.txt
```

Expected output: `ready`. On PowerShell:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/ready.txt').Content
```

With a remote Docker Engine, the published loopback port 18080 belongs to the **remote Engine host**, and does not automatically appear on the laptop running the CLI.

### 9.5. Triggering unhealthy without stopping the application

In the lab directory, **delete only the demo readiness file** on the host, not the bind-mounted directory.

Bash/Zsh:

```bash
rm site/ready.txt
```

PowerShell:

```powershell
Remove-Item -LiteralPath site/ready.txt
```

The Python HTTP server **is still running on port 8000** and can still return a directory listing at `/`. However, the URL `/ready.txt` returns 404, so the healthcheck command fails. After enough probe attempts (and outside `start_period`), Docker is expected to mark `web` as `unhealthy`.

Observe:

```bash
docker compose ps
docker compose logs --tail=30 web
```

**Do not expect the `web` container to restart automatically.** You will still see `Up (unhealthy)` because the Python HTTP server's PID 1 has not exited. `probe`, which started earlier, is not automatically stopped just because `web` became unhealthy.

To check the exact probe failure code, run manually:

```bash
docker compose exec web python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
```

The command will print an HTTP 404 traceback and exit with a non-`0` code. This is an intentional failure in the lab, not an image or Docker Engine bug.

### 9.6. Reading the health log from Docker inspect

On Bash/Zsh, while the service is running:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{json .State.Health}}'
```

On PowerShell:

```powershell
$id = docker compose ps -q web
docker inspect $id --format '{{json .State.Health}}'
```

The `State.Health` field contains the status, consecutive failure count, and recent probe entries, including `Start`, `End`, `ExitCode`, and `Output`. Docker caps the amount of output stored per probe; keep output concise and never print tokens/secrets.

`docker compose logs web` primarily shows **stdout/stderr of the main process**, such as the Python server's request logs; to read healthcheck exit codes and stderr, **`docker inspect .State.Health`** is usually more useful.

You can inspect the effective healthcheck configuration:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{json .Config.Healthcheck}}'
```

This command helps detect whether `CMD`/`CMD-SHELL`, interval, and timeout match the intended configuration.

### 9.7. Restoring the readiness file without recreating the container

Recreate `site/ready.txt`:

Bash/Zsh:

```bash
printf 'ready\n' > site/ready.txt
```

PowerShell:

```powershell
Set-Content -Path site/ready.txt -Value 'ready' -Encoding Ascii
```

Check again:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).status)"
docker compose ps
```

After the next successful probe, `web` is expected to return to `healthy`. Because the lab **bind-mounts the entire `site` directory**, creating/deleting the file on the host is reflected inside the container directory without having to remount a single file. Docker does not need to create a new container just to change health status.

**Key takeaway:** health can transition **healthy → unhealthy → healthy** within **the same running container**. A healthcheck is a continuous evaluation check, not a repair or auto-restart command for the service.

### 9.8. Safe cleanup

```bash
docker compose down
```

`down` normally removes containers and networks managed by the project, **without removing the named volume** `cache_data`. The following command is **for awareness only**—do not run it if you want to keep data:

```bash
docker compose down -v
```

`down -v` can delete the named volume and Redis contents. Never use it as a fix for a healthcheck with a wrong endpoint or missing binary.

## 10. When a healthcheck fails: layered diagnosis

An `unhealthy` failure should be analyzed in order:

1. **Does the command exist in the image?** For example, `curl` missing, `/bin/sh` missing.
2. **Is the test syntax right?** `CMD` does not support pipes/shell expansion; `CMD-SHELL` needs a shell and proper quoting.
3. **Is it hitting the right endpoint/port inside the container?** Do not use the host published port instead of the container port.
4. **Is the server listening on the right address/protocol?** HTTP/HTTPS, IPv4/IPv6, Unix socket, TLS.
5. **Does the probe return the right exit code?** Do not mask errors with `|| true`, and do not merely print `OK`.
6. **Is the timing reasonable?** `timeout` might be too small, or `start_period` too short for DB init.
7. **Is the app actually not ready?** Check app logs, DB, network, config/secrets, volumes.
8. **Is there a false negative due to file permissions or dependencies?** The probe runs as the container user and might lack permission to read a required file.
9. **Have healthcheck changes been applied to a new container?** Changing `healthcheck.test`/interval in Compose is a container spec change and usually requires `docker compose up -d` to recreate the service.
10. **Is sensitive information appearing in probe output/logs?** Keep logs minimal and avoid passing passwords/secrets as command-line arguments.

### Symptom and troubleshooting table

| Symptom | Likely cause | How to check |
|---|---|---|
| `exec: "curl": executable file not found` | Image lacks curl | Use an existing runtime (Python/Node), an image-native tool, or add a helper in the Dockerfile. |
| `/bin/sh: not found` | Distroless/scratch image has no shell | Use `CMD` pointing to an existing binary; do not use `CMD-SHELL`. |
| Probe returns HTTP 404 | Wrong path or endpoint not implemented | Test the URL inside the container; choose a real readiness endpoint. |
| Probe calls `localhost:18080` while app listens on `8000` | Confusing host published port with container port | Call `127.0.0.1:8000` inside the container. |
| `pg_isready` succeeds but API cannot log into DB | pg_isready only measures connection acceptance | Verify credentials, role, DB name, and schema with an appropriate integration test. |
| Redis healthcheck fails after enabling AUTH | `redis-cli ping` lacks auth or TLS config | Design an authorized probe via a secure secret mechanism; do not hard-code passwords. |
| Container stays `starting` for a long time | Long startup or probe not yet succeeding | Inspect logs, `start_period`, endpoint response, timeout, dependencies. |
| Container is `unhealthy` but still `Up` | Healthcheck does not auto-restart PID 1 | Read the health log and investigate; restart policies do not rely on unhealthy alone. |
| `depends_on service_healthy` keeps API from starting | Dependency probe has not succeeded | Fix the healthcheck/dependency; do not simply drop the condition to hide the error. |
| `--wait` times out in CI | Service did not become running/healthy in time | Read the health log, adjust the CI budget, or fix readiness. |
| Probe uses a pipe and is always healthy | Shell pipeline exit code does not reflect the check | Check exit codes; avoid `|| true`, consider `pipefail` if the shell supports it. |
| Dockerfile HEALTHCHECK is right but Compose behaves differently | Compose can override the image's healthcheck | Inspect `.Config.Healthcheck` on the container and the interpolated YAML. |
| Edited healthcheck YAML but state did not change | Old container not recreated or config not applied | `docker compose config --quiet`, `docker compose up -d SERVICE`, inspect. |
| Heavy healthcheck causes high CPU/I/O | Probe runs too frequently or does business work | Lower frequency/simplify the probe; avoid data writes and heavy queries. |

## 11. Advanced configuration: timeouts, shell expansion, and secrets

### 11.1. Escaping variables when using CMD-SHELL

Compose normally interpolates `$VAR`/`${VAR}` from the host environment when reading YAML. If you want the shell inside the container to expand the **runtime environment**, escape the dollar sign with `$$`:

```yaml
services:
  db:
    image: postgres:17-alpine
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
```

At runtime, the shell receives `$POSTGRES_USER` and `$POSTGRES_DB`, then resolves their values inside the container.

If you accidentally write `$POSTGRES_USER` (one dollar) directly in Compose YAML, the host value may be interpolated beforehand, causing the probe to check the wrong user/db or an empty value.

With `CMD`, there is no automatic shell expansion:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "$$POSTGRES_USER"]
```

This is **not** a way to pass runtime variable values into the `-U` argument, because `CMD` does not run a shell to expand `$POSTGRES_USER`. Use a valid static argument, `CMD-SHELL` with a shell, or a helper binary that reads environment variables itself.

### 11.2. Do not put secrets directly into probes

A healthcheck can be stored in container configuration; its brief output also appears in `docker inspect .State.Health`. Therefore:

- Do not write literal passwords or tokens in `healthcheck.test`.
- Do not use `echo "$$SECRET"`, `set -x`, or print URLs containing credentials inside a probe.
- Do not pass passwords as command arguments if avoidable; process lists/debug logs can expose them.
- If authenticated access must be checked, use a secure secret-loading mechanism supported by the application and minimize output.
- If checking a PostgreSQL server only requires port liveness/readiness, `pg_isready` does not require sending a password in the command.

### 11.3. Healthchecks can impact resources

Healthchecks run periodically, so a probe that opens expensive connections, decompresses data, scans an entire DB, or calls external systems can become a **source of load** and trigger cascading failures.

Pick a moderate `interval`, bounded `timeout`, `retries` that avoid transient false negatives, and `start_period` long enough for real startup. Ask: "If this command runs thousands of times a day per replica, what is the cost?"

### 11.4. Do not rely on healthchecks to manage the entire lifecycle

A healthcheck does not replace:

- Restart policies when the main process dies.
- Logging, metrics, tracing, and alerting.
- Application-level retry/backoff when dependency connections drop.
- Migration jobs with `service_completed_successfully`.
- Backup/restore for named volumes and databases.
- Real secret rotation in the database or identity provider.
- Integration tests verifying responses, data consistency, and access permissions.

## 12. Checklist for designing an image-appropriate healthcheck

Before finalizing a healthcheck in Compose, verify:

1. **What image is being used?** Tag/digest, OS, architecture, shell, and runtime may differ from previous environments.
2. **Which executables are definitely present?** `python`, `node`, `redis-cli`, `pg_isready`, or a custom health binary; do not assume `curl` exists.
3. **CMD or CMD-SHELL?** If shell operators/runtime variables are needed, a shell is required; if the image has no shell, use `CMD`.
4. **Which endpoint represents readiness?** Correct port **inside the container**, path, HTTP status, or protocol.
5. **Does the exit code reflect failure?** `0` only on success; do not accidentally swallow exceptions.
6. **Are timeout and startup times reasonable?** Especially for DB init, migrations, and cold starts.
7. **Is the probe idempotent and lightweight?** Does not write/delete data or harm the system when repeated.
8. **Does it expose sensitive data?** Does not print tokens, passwords, or certificate private keys.
9. **Is `depends_on` used for the right purpose?** Waiting for healthy at startup; the service must still handle retries later.
10. **Have you tested it inside the actual container?** Check `docker compose exec`, `docker inspect .State.Health`, and actual logs.
11. **Were healthcheck changes applied?** When modifying the container spec, use `docker compose up -d` rather than just `restart`.
12. **Are backups/important data protected?** Do not run `down -v` when a healthcheck reports unhealthy.

## 13. Self-check exercises

### Question 1 — CMD calling a missing binary

A service uses a minimal Python image, yet its healthcheck is:

```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://127.0.0.1:8000/ready"]
```

The container reports unhealthy, while calling the API from another machine still returns 200. What is a plausible hypothesis?

**Answer:** The Python image likely **does not have curl installed**. Docker runs the healthcheck **inside the container**, not using curl on your laptop. Check the binaries inside the image; switch to Python's `urllib.request` or bundle a valid tool into the image.

### Question 2 — Wrong port in the healthcheck

Compose declares:

```yaml
ports:
  - "127.0.0.1:18080:8000"
```

Should the API container's own healthcheck call `localhost:18080` or `localhost:8000`?

**Answer:** `localhost:8000`, because that is the application port **inside the container**. `18080` is the published host port.

### Question 3 — CMD-SHELL and shell operators

Why is `["CMD","curl","-f","http://localhost/","||","exit","1"]` not equivalent to `["CMD-SHELL","curl -f http://localhost/ || exit 1"]`?

**Answer:** `CMD` invokes the executable directly and passes every subsequent element as an argument, without understanding the `||` operator. `CMD-SHELL` uses a shell to evaluate the expression.

### Question 4 — When is start_period helpful?

A database takes about 30 seconds to initialize a new volume. Do probe failures during the first 15 seconds always make the container unhealthy after `retries: 3`?

**Answer:** Not necessarily. If `start_period` is long enough, failures during the grace period are normally not counted toward the threshold. However, the probe still runs, and an early successful probe ends the failure-protection period.

### Question 5 — Does unhealthy trigger auto-restart?

An API container has:

```yaml
restart: always
healthcheck:
  test: ["CMD", "/app/healthcheck"]
```

The probe fails three times, the container is `unhealthy`, yet PID 1 is still running. Does Docker auto-restart it just because of unhealthy?

**Answer:** **No** in standard Docker Compose/Engine. Restart policies relate to the container exiting; healthchecks update a separate state. Health-based self-healing requires an additional monitoring/orchestration mechanism.

### Question 6 — Does pg_isready verify real login?

A PostgreSQL healthcheck using `pg_isready -U app -d appdb` returns 0. Does that confirm the API can definitely log in and migrations are finished?

**Answer:** No. `pg_isready` measures whether the server is accepting connections; per PostgreSQL docs, the username/database do not even have to be valid to get a ready result. Separate integration tests are needed to verify auth/schema.

### Question 7 — Does depends_on monitor forever?

`api` declares `depends_on.db.condition: service_healthy`. After the API is already running, the DB turns unhealthy. Does Compose automatically stop the API and wait for the DB to become healthy again?

**Answer:** No. `service_healthy` coordinates startup; afterward, the application must have proper retry/backoff and monitoring.

### Question 8 — CMD needing environment variable expansion

You write:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "$$POSTGRES_USER"]
```

Can you expect `pg_isready` to receive the container's current username?

**Answer:** No, because `CMD` does not run a shell to expand `$POSTGRES_USER`. Choose a fixed environment-appropriate username, use a helper that reads variables, or use `CMD-SHELL` with `$$POSTGRES_USER` in YAML.

### Question 9 — Finding facts instead of guessing

`docker compose ps` shows `Up (unhealthy)`, while `docker compose logs web` has no clear error. What else should you inspect?

**Answer:** Check `docker inspect <container-id> --format '{{json .State.Health}}'` to read the probe's exit codes/output/timestamps; then test-run the exact healthcheck command from inside the container to verify binaries, ports, and endpoints.

---

## References

- [Docker Docs — Compose Specification: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Dockerfile HEALTHCHECK and exit codes](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — docker compose up, --wait, and --wait-timeout](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [PostgreSQL Docs — pg_isready: connection readiness status](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)

**Key takeaway:** a good healthcheck must **run inside the exact image**, check the **right internal port/endpoint**, return an **exit code reflecting readiness**, and have appropriate `interval`/`timeout`/`start_period`. Pick `python` for Python images, `node` for Node, `redis-cli` for Redis, and `pg_isready` for PostgreSQL where appropriate; never assume every image has `curl` or a shell. The `unhealthy` state **does not auto-restart the container**; `depends_on: service_healthy` helps wait at startup, but the application must still handle later dependency failures. Always verify with `docker inspect .State.Health` and test the probe inside the container before changing restart policies or volume data.
