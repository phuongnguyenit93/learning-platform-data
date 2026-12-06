# Distinguishing a running process from working application functionality

## Learning objectives

When running a multi-container Docker Compose stack, `docker compose ps` may report a service as **Up/Running**, yet the browser still receives HTTP 503, the API cannot connect to the database, or workers fail to process the queue. Those two observations do not contradict each other: **a running process** and **properly working application functionality** are different states.

In the **Health and Restarts** chapter, this lesson focuses on the boundary between process state, Docker healthchecks, service readiness, and the result of a business check. It lays the foundation for operating Docker Compose in development or integration-testing environments: declaring services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and diagnosing failures when a component breaks while its container stays alive.

After this lesson, you will be able to:

- Distinguish **container running**, **healthcheck healthy/unhealthy**, **readiness**, and **business correctness**.
- Explain why an alive PID 1 does not mean a port is listening, HTTP returns the right response, or the database can execute queries.
- Write meaningful healthchecks using `CMD`/`CMD-SHELL`, and choose `interval`, `timeout`, `retries`, and `start_period`.
- Use `docker compose ps -a`, `docker inspect`, `docker compose logs`, and HTTP/SQL checks to verify each layer.
- Understand the limit of `restart`: **Docker Engine does not auto-restart a container merely because its healthcheck reports `unhealthy`**.
- Know that `depends_on: condition: service_healthy` only coordinates startup conditions and does not automatically fix later dependency failures.
- Run a Python HTTP server lab to reproduce: running + healthy + working business logic; running + unhealthy; running + healthy yet broken business logic; and process death with restart.
- Design a CI smoke-test step that does not report PASS solely because `docker compose up -d` or `docker compose logs` exited 0.

> Examples target Docker Compose v2 running Linux containers. Certain CLI flags or healthcheck properties may differ across Docker Engine, Compose versions, and platforms. Check `docker compose version`, `docker compose config`, and `docker compose ps` on your actual machine.

## 1. Four levels of observation, four different questions

### 1.1. Is the process/container still running?

Docker Engine tracks the container lifecycle and the main process (PID 1). A container can be in states such as `created`, `running`, `exited`, or `restarting`. When `running`, we only know the container's main process has not terminated; Docker has not verified that the service is handling business requests properly.

Example of a process that can run forever:

~~~yaml
services:
  demo:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "sleep 3600"]
~~~

The `demo` container may show `Up` in `docker compose ps`, yet there is no HTTP server on port 80, no database connection, and no testable application functionality.

**Running is a process-lifecycle signal, not a certification of product correctness.**

### 1.2. Is the healthcheck succeeding?

A `healthcheck` is a command Docker Engine executes periodically inside the container. If it returns exit code `0`, that check passes; a non-`0` exit code or exceeding timeout counts as a failure. Based on check history and configured thresholds, Docker reports health states such as `starting`, `healthy`, or `unhealthy`.

Example:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
~~~

In this example, the HTTP server listens on port 8000 inside the container. The check issues an HTTP request to **that same container's loopback**, not the host port. If the server returns an HTTP error, `urllib.request.urlopen` causes Python to exit non-zero and the healthcheck fails.

This healthcheck is better than `echo ok` because it tests observable functionality. Even so, it still checks **only the specific endpoint it called**, and does not guarantee other features work.

### 1.3. Is the application truly ready to accept requests?

Readiness asks: "Can the application accept and process the promised class of requests right now?" A service might:

- Have its process started while still loading configuration.
- Have an HTTP socket open while running migrations.
- Answer `/health/live` while the DB connection pool is still uninitialized.
- Accept TCP while lacking credentials to access a downstream service.

In Compose, one design pattern is exposing a `/health/ready` endpoint and having the healthcheck hit it. When another service must wait, `depends_on.condition: service_healthy` can be used. Still, whether readiness is accurate **depends on the quality of the endpoint's logic**.

### 1.4. Is the business functionality working properly?

An application may return HTTP 200 on `/health/ready` while `/orders` returns 503 due to a broken database table or `/checkout` returns wrong results from a logic bug. Hence you also need **smoke tests** or **integration tests**:

~~~bash
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
~~~

Checking only the status code of `/health/ready` does not let you conclude `/orders` works.

### Four levels in one table

| Level | Question | Typical tools | What is NOT guaranteed |
|---|---|---|---|
| Process/container | Is PID 1 still running? | `docker compose ps -a`, `docker inspect .State.Status` | HTTP/TCP serving and valid data. |
| Docker health | Is the periodic healthcheck passing? | `docker compose ps`, `docker inspect .State.Health.Status` | All application features working. |
| Readiness | Is the app ready to receive the intended traffic? | `/health/ready`, DB healthcheck, suitable dependency checks | Every business transaction succeeding. |
| Business correctness | Do user or integration flows succeed? | HTTP/API tests, SQL queries, test jobs, content assertions | Other untested flows. |

~~~mermaid
flowchart TD
    A["Container running<br/>PID 1 is alive"] --> B{"Healthcheck passes?"}
    B -->|No| C["running + unhealthy<br/>Process alive but probe failing"]
    B -->|Yes| D["running + healthy"]
    D --> E{"Business smoke test passes?"}
    E -->|No| F["healthy yet business broken<br/>Probe checking too little"]
    E -->|Yes| G["Tested functions work<br/>At time of observation"]
~~~

**No arrow offers a permanent guarantee**: right after a check passes, a dependency or network link can fail. Ongoing monitoring and fault-tolerance mechanisms remain necessary at runtime.

## 2. How are Docker healthchecks declared?

A common configuration:

~~~yaml
services:
  api:
    image: example/api:dev
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8000/health/ready >/dev/null || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

**This is an illustrative snippet, not a verbatim runnable lab**: `example/api:dev` is a placeholder image, and `curl` only works if the image has that tool installed. A healthcheck needs binaries/dependencies **already present inside the image**. Never assume minimal images include `curl`, `wget`, `bash`, or `ping`.

### Field meanings

| Field | Meaning | Key notes |
|---|---|---|
| `healthcheck.test` | Probe command inside the container; exit `0` is success. | Must measure relevant behavior; never print credentials. |
| `interval` | Scheduled interval between checks per Engine semantics. | Too short adds load; too long delays failure detection. |
| `timeout` | Max duration for one probe run. | Too short causes false negatives under high machine/CI load. |
| `retries` | Consecutive failures required before marking `unhealthy`, per Engine rules. | One failure does not immediately mark unhealthy. |
| `start_period` | Initialization phase given special treatment for failures. | Not a "forced sleep." An early passing probe can end the grace period as handled by the Engine. |
| `start_interval` | On supporting Compose/Engine versions, a separate check cadence during startup. | Do not use without verifying version; the lab does not depend on it. |

### `start_period` does not mean waiting the full duration

Suppose:

~~~yaml
healthcheck:
  interval: 5s
  timeout: 3s
  retries: 3
  start_period: 30s
~~~

This does **not** mean the container must sleep 30 seconds before being allowed to become healthy. Docker Engine can run probes during startup; if a probe succeeds early, health can transition to `healthy` before `start_period` expires. Failures during the grace period follow the Engine's startup rules, and should not be used to infer an "exact guaranteed timestamp" when health switches to unhealthy.

### `CMD` vs. `CMD-SHELL`

Exec form without a shell:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"
~~~

Shell form:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/health/ready || exit 1"]
~~~

- `CMD` executes the binary and arguments directly, without expanding pipes, redirects, or `&&`.
- `CMD-SHELL` lets a shell evaluate operators like `||`, `&&`, and `>`, but requires the image to contain an appropriate shell.
- In YAML, if a shell script needs **runtime** container variables, distinguish Compose interpolation from the shell: `$$VAR` may be needed so Compose preserves `$` for the shell inside the container.

Do not use `CMD-SHELL` out of habit when a clear exec command works.

### Avoid "always pass" healthchecks

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "echo 'everything is fine'"]
~~~

This probe only proves a shell can run and print text; it never touches the HTTP server, database, or data path. With a running process whose functionality is broken, Docker will still report healthy.

A good healthcheck should verify the **exact signal of the health target**: an open listening socket, a readiness endpoint with proper logic, or a controlled lightweight query. It must be fast, safe, and free of unintended data mutations.

## 3. Self-contained lab: one process, three endpoints with distinct meanings

This lab is designed so learners actively induce states and **verify them through direct observation**.

We use:

- `app`: Python HTTP server serving `/health/live`, `/health/ready`, and `/orders`.
- `smoke`: Alpine job calling both readiness and the business endpoint.
- `backend`: internal network so `smoke` calls `app:8000` by service name.
- `app_data`: named volume preserving a demo record across container recreations.
- `restart: unless-stopped`: demonstrating that restart policies react to **process exit**, not solely to a healthcheck reporting `unhealthy`.

The app writes two temporary marker files on startup: `/tmp/lab-ready` and `/tmp/lab-business-ok`. We will delete each marker from the container to simulate different failure layers **without killing the process**.

### 3.1. Directory structure

~~~text
health-lab/
├── compose.yaml
├── app.py
└── .env
~~~

No extra Python packages beyond the standard library are needed. The examples use `python:3.12-alpine` and `alpine:3.20`; network access may be needed to pull images the first time.

### 3.2. Writing `app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

READY = Path("/tmp/lab-ready")
BUSINESS = Path("/tmp/lab-business-ok")
ORDERS = Path("/data/orders.txt")

# Lab-only failure simulation mechanism; do not put into production.
READY.write_text("ready\n", encoding="utf-8")
BUSINESS.write_text("business-ok\n", encoding="utf-8")

# Data is stored on a named volume, so it is not deleted when merely recreating the container.
ORDERS.parent.mkdir(parents=True, exist_ok=True)
if not ORDERS.exists():
    ORDERS.write_text("demo-order-001\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]

        if path == "/health/live":
            self.respond(200, "process-is-running\n")
        elif path == "/health/ready":
            if READY.exists():
                self.respond(200, "ready\n")
            else:
                self.respond(503, "not-ready\n")
        elif path == "/orders":
            if BUSINESS.exists() and ORDERS.exists():
                self.respond(200, ORDERS.read_text(encoding="utf-8"))
            else:
                self.respond(503, "business-unavailable\n")
        else:
            self.respond(404, "not-found\n")

    def log_message(self, fmt: str, *args) -> None:
        print("%s - %s" % (self.client_address[0], fmt % args), flush=True)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "development")
    print(f"app mode={mode}; listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Three endpoints intentionally check **three different conditions**:

| Endpoint | Condition to return 200 | Meaning in the lab |
|---|---|---|
| `GET /health/live` | HTTP process still receives and answers requests. | Process/server can serve HTTP at a minimal level. |
| `GET /health/ready` | `/tmp/lab-ready` file still exists. | Simulates the app being ready to accept requests. |
| `GET /orders` | `/tmp/lab-business-ok` and `/data/orders.txt` exist. | Simulates working business functionality. |

**Design note:** Marker files are a simulation tool for learning states, not a production healthcheck. In real systems, readiness must rely on meaningful conditions—such as initialized DB/queue/clients or ability to fulfill requests—and business outcomes require real tests.

### 3.3. Writing `compose.yaml`

~~~yaml
name: health-lab

services:
  app:
    image: python:3.12-alpine
    working_dir: /opt/lab
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
      - app_data:/data
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - backend
    depends_on:
      app:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /dev/null http://app:8000/health/ready
        wget -q -O /dev/null http://app:8000/orders
        echo "smoke passed"

networks:
  backend:

volumes:
  app_data:
~~~

Details to read carefully:

- `app` publishes internal port 8000 to `127.0.0.1:8080` on the host, unless `WEB_PORT` interpolates differently.
- The healthcheck runs **inside the `app` container**, calling `127.0.0.1:8000`. It does not need host port 8080.
- `smoke` publishes no ports; it uses service DNS `app` on the `backend` network.
- `depends_on: condition: service_healthy` makes Compose wait for `app`'s healthcheck when orchestrating `smoke` startup.
- `smoke` belongs to the `tests` profile, so it does not run during a default `docker compose up -d`.
- `restart: unless-stopped` is **`app`'s container restart policy**, used for comparison against health status.
- `app_data` is a named volume; when the process crashes or the container is recreated, `orders.txt` persists as long as the volume is not deleted.
- Source file `./app.py` is bind-mounted read-only. Create this file before running `up`; if a directory is mounted by mistake or Python syntax is invalid, the app will fail to run properly.

Create a `.env` file with non-sensitive content:

~~~dotenv
WEB_PORT=8080
APP_MODE=development
~~~

`.env` provides values for Compose to interpolate `WEB_PORT`/`APP_MODE`. Only `APP_MODE` is injected into the runtime environment because it is declared under `services.app.environment`; `WEB_PORT` is only used for host port mapping.

### 3.4. Validate configuration before running

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

Verify that `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period`, port mappings, networks, volumes, and `restart` are parsed by Compose as expected.

**Remember:** `docker compose config -q` succeeding only proves the YAML model is valid. It does not run healthchecks, prove `app.py` can be imported or that mounted files have the right file type, nor guarantee the host port is free.

### 3.5. Start up and check normal state

~~~bash
docker compose up -d app
docker compose ps -a
docker compose logs --tail=50 app
docker compose port app 8000
~~~

Right after container start, health status may be `starting`, then transition to `healthy` once the first probe succeeds. Transition timing depends on the healthcheck schedule and execution speed; do not guess an exact fixed number.

With `WEB_PORT=8080`, test:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
~~~

All three endpoints are expected to return `HTTP 200`. The body of `/orders` is:

~~~text
demo-order-001
~~~

If using another host port, check `docker compose port app 8000` and substitute the actual port in the URL. From another container on the same network, the address remains `http://app:8000`, not `localhost:8080`.

Run the smoke test:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Expected:

~~~text
smoke passed
~~~

The `smoke` job only passes if **both the readiness and business endpoints** succeed. `app` being healthy according to Docker does not run this job automatically or prove all tests pass.

## 4. Scenario 1: Process running yet application unhealthy

Keeping `app` running, delete the readiness marker inside the container:

~~~bash
docker compose exec -T app rm -f /tmp/lab-ready
~~~

Now hit both endpoints:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
~~~

**Expected outcome:**

- `/health/live` still returns HTTP `200` because the Python process and HTTP server are running.
- `/health/ready` returns HTTP `503` because the readiness marker was deleted.
- The container stays in the `running` state, yet after consecutive healthcheck failures, Docker marks it `unhealthy`.

Observe:

~~~bash
docker compose ps -a
docker compose logs --tail=40 app
~~~

**This is the key point:** `unhealthy` is a **health** state, not the `exited` process state. One container can simultaneously be **running** and **unhealthy**.

### Why does it not turn unhealthy immediately?

In the lab, the healthcheck runs with `interval: 5s`, `retries: 3`, and `start_period: 5s`. The Engine must observe consecutive scheduled probes per the grace rules before flipping state. Hence right after deleting the file, `docker compose ps` can briefly still show `healthy`.

To inspect detailed health status (Bash/Linux/macOS/WSL syntax):

~~~bash
cid="$(docker compose ps -q app)"
docker inspect --format '{{.State.Status}} / {{.State.Health.Status}}' "$cid"
~~~

Illustrative output once probes have recorded failures:

~~~text
running / unhealthy
~~~

To view the most recent probe history:

~~~bash
docker inspect --format '{{json .State.Health.Log}}' "$cid"
~~~

The health log can contain probe command output. In real environments, do not publish its contents if the probe could print URLs containing tokens, credentials, or sensitive data.

### Does it auto-restart when `unhealthy`?

**No—the `unhealthy` state alone does not cause Docker Engine to auto-restart a container under standard restart policies.** In the lab `restart: unless-stopped` is enabled, yet the Python process is still running. The Engine sees no reason to restart the process merely because the healthcheck fails.

Never build operational logic assuming `restart: always` or `restart: unless-stopped` will self-heal a wedged app whose PID 1 remains alive. If health-based self-recovery is needed, you need a dedicated monitoring/orchestration mechanism, or the app must exit deliberately in a controlled way when unable to serve—after carefully evaluating data-loss and restart-loop risks.

Restore the marker **without restarting the container**:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
curl -i http://127.0.0.1:8080/health/ready
docker compose ps
~~~

HTTP readiness immediately returns `200`, while Docker's health status returns to `healthy` when the next probe succeeds. Distinguish the moment the app recovers from the moment the Engine updates the health status.

## 5. Scenario 2: Container healthy yet business functionality fails

This scenario is harder to spot if you only glance at `docker compose ps`.

Make sure the readiness marker is present:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
~~~

Then delete **only the business-functionality marker**:

~~~bash
docker compose exec -T app rm -f /tmp/lab-business-ok
~~~

Check:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
docker compose ps -a
~~~

Results:

| Observation | Expected result | Reason |
|---|---|---|
| `/health/live` | HTTP 200 | Python HTTP server is still running. |
| `/health/ready` | HTTP 200 | Readiness marker still exists. |
| Docker health status | `healthy` once new probe passes | Healthcheck **only calls readiness**. |
| `/orders` | HTTP 503 | `lab-business-ok` marker was deleted. |
| `docker compose ps -a` | Container remains running/healthy | Process and probe do not measure orders functionality. |

Now run the smoke test:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

The `smoke` job fails when `wget` hits `/orders` and receives HTTP 503. Because `/health/ready` still passes, Compose satisfies `service_healthy` for the job and executes it normally. **Smoke failing** reveals that the healthcheck does not cover the orders feature.

### Should the healthcheck be changed to check every endpoint?

**Not necessarily.** An overly deep healthcheck can mark a service unhealthy over a brief failure in a secondary feature, causing cascading failures or heavy check load. Better to define clear goals:

- Liveness: can the process still respond, or does it need a restart?
- Readiness: can the service receive the traffic routed to it?
- Business test: is an important business flow accurate?
- Monitoring/alerting: when should an operator be paged or a self-healing mechanism triggered?

In the lab, `/orders` is checked by the **smoke job**, not the periodic healthcheck. In real applications, base readiness on practical serving requirements and maintain a separate business test suite at an appropriate frequency/cost.

Restore business functionality:

~~~bash
docker compose exec -T app touch /tmp/lab-business-ok
curl -i http://127.0.0.1:8080/orders
docker compose --profile tests run --rm -T smoke
~~~

This is an artificial lab "fix." For a real database, you cannot recover from a broken migration/schema simply by touching a marker file.

## 6. Scenario 3: Process dies and restart policy kicks in

After seeing that `unhealthy` does not auto-restart, simulate a **process exit** in the lab container.

The app specifies:

~~~yaml
restart: unless-stopped
~~~

This is a restart policy applied by Docker Engine to the **container lifecycle**. When the container's main process terminates unexpectedly and policy conditions are met, the Engine can restart the container.

### Practicing process crash simulation in the lab

**Only perform this on this test project; never run it on production containers.** First ensure the app has been running long enough for the restart policy to take effect:

~~~bash
docker compose ps -a
~~~

Simulate the process being killed with an uncatchable signal:

~~~bash
docker compose exec -T app sh -c 'kill -KILL 1'
~~~

The `exec` command may return non-zero or drop its connection when PID 1 is killed; that is **expected** in a crash test. With `restart: unless-stopped`, Docker Engine restarts the container after the main process terminates. Observe:

~~~bash
docker compose ps -a
docker compose logs --tail=80 app
~~~

Once the container restarts, `app.py` recreates the markers in `/tmp` and starts the HTTP service. Meanwhile, `/data/orders.txt` remains on the `app_data` named volume. Once the container is healthy again:

~~~bash
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
~~~

**Note:** Docker restart policies have rules regarding how long a container must run successfully before restarts are monitored, manual stops, and daemon state. Do not assume every process that exits immediately on start will restart endlessly on a fixed schedule; inspect actual state and restart history.

### `docker compose stop` vs. a process crash

When you run:

~~~bash
docker compose stop app
~~~

that is an **intentional stop**. Docker does not simply treat it as a crash to immediately restart under `unless-stopped`. Afterward, you can deliberately run:

~~~bash
docker compose start app
~~~

Restart policies and operator commands have distinct semantics; do not use killing PID 1 as a substitute for `docker compose stop` in normal operations.

### Healthcheck failure and PID 1 exit are two different signals

| Event | Docker health | Container lifecycle | Standard `restart: unless-stopped` |
|---|---|---|---|
| `/health/ready` returns 503, PID 1 running | Transitions to `unhealthy` after threshold | Still `running` | **Does not auto-restart solely because unhealthy.** |
| `/orders` returns 503 while readiness is 200 | May remain `healthy` | Still `running` | Does not auto-restart. |
| PID 1 killed/crashed | Old health is no longer an active state | Transitions through exited/restarting/running per policy | May restart when policy and conditions are satisfied. |
| Operator runs `docker compose stop app` | Periodic probes stop while container is stopped | Deliberately `exited` | Not treated as a crash for immediate restart. |
| Operator runs `docker compose restart app` | Health passes through initialization again | Container intentionally restarted | This is a CLI action, not an automated reaction to unhealthy. |

## 7. Restart policies and healthchecks are two different mechanisms

Common service-level `restart` values:

~~~yaml
services:
  app:
    image: example/app:dev
    restart: "no"
~~~

~~~yaml
services:
  app:
    image: example/app:dev
    restart: on-failure
~~~

~~~yaml
services:
  app:
    image: example/app:dev
    restart: always
~~~

~~~yaml
services:
  app:
    image: example/app:dev
    restart: unless-stopped
~~~

These are **selectable option examples**, not four declarations placed side by side under a real service.

| Policy | Primary intent | Key notes |
|---|---|---|
| `"no"` | Do not auto-restart when process exits. | Useful for one-off jobs or tests needing to inspect exit code. |
| `on-failure` | Restart when process exits with non-0 code. | Can accept a retry limit like `on-failure:3` per runtime support. |
| `always` | Try to keep container running per Docker restart policy rules. | Intentional stops and daemon restarts have specific semantics; not health-based restarting. |
| `unless-stopped` | Similar "keep running" intent, but respects intentional stops across daemon restarts. | Commonly used for long-running services on local Docker Engine. |

**None of the policies in this table inherently read the `unhealthy` state to restart a container.** If self-healing based on readiness or health status is required, you need an external mechanism, or the app must deliberately exit when unable to serve after assessing data-loss/restart-loop risks.

### Do not confuse with `depends_on.<dependency>.restart`

Advanced configurations may write:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

`depends_on.db.restart: true` coordinates restarting **the dependent service** when Compose performs certain explicit operations on the dependency, depending on capabilities/versions. It is not `services.api.restart` and **does not turn Docker healthchecks into an unhealthy auto-restart system**.

If the DB crashes and Docker Engine restarts it, the API's connection pool is not automatically repaired merely by `depends_on`. The API needs proper timeouts, retries, and reconnect logic.

## 8. `depends_on` waits for healthy at startup, not forever

In the lab, `smoke` declares:

~~~yaml
services:
  smoke:
    depends_on:
      app:
        condition: service_healthy
~~~

Compose waits for `app` to become healthy before starting `smoke`. Once `smoke` or an API is running, `app`'s health can still turn unhealthy later. Compose does not become a service mesh or continuous orchestrator simply because `depends_on` is configured.

Realistic DB example:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/api:dev
    environment:
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an **architectural snippet**, not a verbatim runnable stack because `example/api:dev` is a placeholder. In real applications, the API and DB also need a shared network if not using the matching default network, the API needs least-privilege credentials, and the code must read secret files/variables properly.

Distinguish:

- MariaDB `running`: database process has started, though initialization may not be done.
- MariaDB `healthy`: the image's healthcheck script considers the DB ready per the selected checks.
- API can query successfully: credentials are valid, schema exists, network/DNS work, and SQL privileges suffice. This cannot be inferred solely from DB healthy.

If the database is healthy when the API starts but later loses connectivity, `depends_on` does not resolve it. The API needs retry/reconnect strategies at the application layer. If you change the MariaDB image or secrets while a populated named data volume exists, account/password initialization is not re-applied as on an empty volume; that is a database administration task, unfixable by healthchecks alone.

## 9. Liveness, readiness, business tests, and common design mistakes

### 9.1. When liveness is too deep

If liveness checks a third-party API or database outside the service's control, a brief network blip may be mistaken for "process needs restart" even when restarting helps nothing. On a platform that restarts on liveness failure, this can trigger restart loops, flush caches, and pile load onto a struggling dependency.

Local Docker Compose does not auto-restart on unhealthy, yet **separating liveness and readiness meanings remains essential** for sound monitoring and operations.

### 9.2. When readiness is too shallow

Readiness running just `echo OK` or a GET `/` returning a static page can report healthy while the app cannot handle real requests. In the lab, `/health/ready` could return 200 even after `/orders` broke. That illustrates a probe that does not cover the business surface.

Clearly define the **minimum conditions required to accept traffic**. For an API needing a DB for most requests, readiness might check basic DB reachability without running expensive full queries every few seconds.

### 9.3. When healthchecks create load or side effects

Never put data writes, migrations, email sending, or order creation inside periodic healthchecks. Docker runs healthchecks continuously; a non-idempotent probe can cause unwanted business side effects.

Good probes usually share these traits:

- Do not create/modify business data, or only run strictly controlled operations.
- Fast, bounded by a timeout, and low resource usage.
- Return reliable exit codes.
- Never print secrets or URLs containing tokens.
- Recover automatically without manual resets when a dependency recovers from a transient outage.
- Run using tools **available inside the image** and as the actual container user.

### 9.4. When there is no healthcheck

If an image has no `HEALTHCHECK` and the Compose file does not declare one, the container can be `running` with **no** `healthy/unhealthy` status under `.State.Health`. Do not conclude "no health status means healthy." It simply means **no probe is configured**.

Compose can override or disable a healthcheck inherited from the image:

~~~yaml
services:
  app:
    image: example/app:dev
    healthcheck:
      disable: true
~~~

Or use `test: ["NONE"]` where needed for compatibility. Disabling must have a valid reason—for instance, the image's built-in probe does not fit the current runtime configuration and has been replaced by another check. **Never disable a healthcheck just to make `ps` look clean** while the real app remains broken.

## 10. Observing properly with Compose and Docker CLI

### 10.1. Static configuration vs. runtime state

Before running:

~~~bash
docker compose config -q
docker compose config
~~~

`config` describes the **effective model**: which endpoint the healthcheck targets, what intervals apply, and what restart policy is set. It does not start containers.

After bringing up the stack:

~~~bash
docker compose up -d app
docker compose ps -a
docker compose logs --tail=100 app
~~~

`ps -a` shows whether the container is running or exited; when a healthcheck exists, status can display `starting`, `healthy`, or `unhealthy`. Read logs to see how the app process started and handled requests.

### 10.2. `docker inspect` for detailed health status

In Bash, obtain the container ID from Compose:

~~~bash
cid="$(docker compose ps -q app)"
docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{.State.Health.Status}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
~~~

If a container has no healthcheck, `.State.Health` may not exist; do not assume `.State.Health.Status` works on every image.

In `.State.Health.Log`, Docker can record exit codes, start/end timestamps, and text printed by the probe. If a probe uses verbose shell logging or prints credentials, the health log can contain them too. Avoid pasting raw `docker inspect` output or health logs into public systems without reviewing them first.

### 10.3. HTTP tests must check status, not merely run `curl`

For example:

~~~bash
curl -i http://127.0.0.1:8080/health/ready
~~~

lets you inspect status 200 or 503. In CI, calling only `curl -i` may fail to abort the script as intended when HTTP returns an error; use:

~~~bash
curl -fsS http://127.0.0.1:8080/health/ready
curl -fsS http://127.0.0.1:8080/orders
~~~

The `-f` flag makes `curl` exit non-zero on 4xx/5xx HTTP statuses, while `-sS` quiets progress output while still printing errors. For other applications, verify both status codes and response content, not merely "TCP connected."

To verify across the network from another container:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

The lab's job tests both readiness and orders functionality. Only a successful run proves those two specific requests passed at that moment.

## 11. When unhealthy yet not restarting: how to handle it?

This is an operational problem, not a Compose syntax bug. Follow this workflow:

1. Check `docker compose ps -a` to see if the process is running and what the health status is.
2. Check `docker compose config` to confirm the healthcheck and restart policy.
3. Test **the exact endpoint the healthcheck calls**, over the appropriate path from inside the container.
4. Inspect logs and healthcheck output without exposing sensitive data.
5. Determine whether the fault lies in the process, dependency, network/DNS, credentials, volumes, data, or the probe itself.
6. Fix the root cause. Restart only when restarting is an appropriate measure after assessing data impact.
7. Re-verify both health status **and** business requests.

### Quick diagnosis table

| Symptom | Possible cause | Resolution |
|---|---|---|
| `ps` reports running yet HTTP cannot connect | Server not listening, wrong internal `127.0.0.1` bind, wrong host port mapping, or network issue. | Check `docker compose port`, `logs`, listening sockets, and internal probes. |
| `running (unhealthy)` yet `restart: always` has no effect | Restart policies react to process exit, not health status. | Diagnose probe/app; do not assume the Engine will auto-restart. |
| `/health/live` 200, `/health/ready` 503 | Process alive but app not ready or dependency failing. | Inspect readiness logic and dependencies. |
| `/health/ready` 200, `/orders` 503 | Probe too shallow or separate business bug. | Run integration/smoke tests, check logs, and query real dependencies. |
| `healthy` yet host `curl` fails | Probe runs inside container, whereas host routes/ports/firewalls differ. | Check `ports`, `docker compose port`, bind IP, HTTP scheme, and Docker Desktop networking. |
| No `healthy/unhealthy` in `ps` | Image/service lacks healthcheck or disabled it. | Check Dockerfile/Compose healthcheck and inspect state. |
| Healthcheck always 503 during startup | Slow app init, dependency unready, or wrong probe endpoint. | Inspect logs, `start_period`, timeout, and actual readiness condition. |
| Probe fails `command not found` | `curl`/`wget`/`bash` missing from image. | Use available tools, add to a controlled image, or probe via app code. |
| Probe times out under heavy CI load | Timeout too low or app/host unusually slow. | Investigate load cause, performance, and tune threshold with evidence. |
| Healthcheck passes yet DB data lost after recreate | Health does not manage persistent data; mount/volume wrong or deleted. | Check named volumes, `down -v`, app write path, backup/restore. |
| `smoke` job does not run on `up -d` | Job belongs to profile `tests`. | Invoke `docker compose --profile tests run --rm -T smoke` explicitly. |
| `up -d` exits 0 yet tests fail | `up -d` only completes container startup, not business requests. | Run smoke tests and preserve the test exit code. |
| Container keeps crashing/restarting | Process exits non-zero, bad app config, or unready dependency. | Inspect `ps -a`, `logs`, restart policy, and exit cause; do not mask by raising retries forever. |
| Changed `.env` yet container uses old variables | Container not recreated with updated config. | `docker compose config` then `docker compose up -d`; plain `restart` does not update environment. |

### Layered investigation diagram

~~~mermaid
flowchart TD
    A["App not serving properly"] --> B["docker compose ps -a"]
    B --> C{"Container running?"}
    C -->|No| D["Check exit code, logs,<br/>restart policy, and startup error"]
    C -->|Yes| E{"Has healthcheck?"}
    E -->|No| F["Add meaningful probe<br/>and test real requests"]
    E -->|Yes| G{"Healthy?"}
    G -->|No| H["Test health endpoint,<br/>inspect health log and dependency"]
    G -->|Yes| I["Run smoke/integration test"]
    I --> J{"Business correct?"}
    J -->|No| K["Read logs, DB/queue,<br/>schema, credentials, data"]
    J -->|Yes| L["Record pass scope<br/>and keep monitoring"]
~~~

## 12. Combining healthchecks with secrets, networks, and volumes

In a stack with an API, database, and worker, Compose components address distinct responsibilities:

| Mechanism | Responsibility | Does NOT replace |
|---|---|---|
| `healthcheck` | Periodically check an app signal and mark healthy/unhealthy. | Full business testing, backups, or auto-restarting on unhealthy. |
| `restart` | Control Engine reaction when container process exits per policy. | Readiness, DB connectivity, or fixing logic bugs. |
| `depends_on.condition: service_healthy` | Wait for dependency healthy when starting dependent service. | Continuous retry/reconnect after startup. |
| `networks` | Connectivity, DNS scoping, and direct service-to-service traffic. | Health, authentication, or application permissions. |
| `environment`/`env_file` | Supply runtime configuration to containers. | Proof that credentials work or a secret store. |
| `services.<name>.secrets` | Supply secret files to specific services. | Automatic credential rotation/revocation, SQL permissions. |
| `volumes` | Preserve data across container lifecycles when mounted properly. | Health, DB consistency, or tested backups. |
| Smoke/integration test | Verify a real flow, exit code, and data result. | Continuous monitoring of all flows. |

### Practical example: DB healthy is not enough

If an API requires MariaDB, a DB healthcheck can confirm the server finished startup and accepts connections per the image's tool. Yet the API can still fail because:

- `DB_HOST` is wrong or the API is not on the same network as the DB.
- The `db_password` secret was not granted to the API, or the app does not read `/run/secrets/db_password`.
- The SQL account lacks permissions on the required tables.
- The schema has not been migrated.
- Data resides in the wrong volume, or the database already held old data and new credentials were not rotated.
- The API has an application bug even though the DB is healthy.

A meaningful test should traverse **host/gateway → API → DB → business outcome** (or from a smoke container on the same network), rather than stopping at a green health status.

## 13. Limits of Compose compared to a full monitoring/orchestration system

Docker Compose suits a development stack, test environment, or multi-container application on a single host according to deployment capabilities. However, do not assume it provides all production orchestration and observability features.

- Compose lets you **declare and inspect healthchecks**; it has no built-in alert system sending emails/chats whenever health turns unhealthy.
- Restart policies in Docker Engine manage process/container lifecycles; they are not an orchestrator replacing nodes, rescheduling replicas to other hosts, or shifting traffic away when readiness fails.
- `depends_on` provides ordering/conditions at startup orchestration time, not an eternal healthy-dependency contract.
- `docker compose ps` shows point-in-time status; the app can fail right afterward.
- Health events can be observed via Docker Engine and integrated into separate monitoring, but you must design alerting, runbooks, and recovery workflows if your application needs them.

Never set up a "restart whenever unhealthy" script without diagnosing root causes: a full DB disk, bad password, or unavailable remote dependency will not be fixed by continuous restarts and can harm the system.

## 14. CI testing workflow: never pass solely because containers are running

A reliable test workflow includes:

1. Validate the model with `docker compose config -q`.
2. Start required services.
3. Wait for readiness via healthcheck when Compose supports it, or poll endpoints with bounded retries and explicit timeouts.
4. Run real smoke/integration tests and **capture the exit code**.
5. On failure, collect `ps -a`, `logs`, and health status.
6. Clean up the project without losing the test exit code.

### 14.1. Simple Bash example

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d app || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=100 app
fi

docker compose down || true
exit "$rc"
~~~

The command `docker compose --profile tests run --rm -T smoke` verifies readiness and `/orders`. If either endpoint fails, the job exits non-zero and the script reports failure, even though `docker compose up -d app` succeeded earlier.

`docker compose logs` succeeding only means reading logs succeeded; never use the exit code of `logs` in place of the smoke test's exit code.

### 14.2. `up --wait` and its limits

Supporting Docker Compose v2 versions provide:

~~~bash
docker compose up -d --wait
~~~

Depending on version support, this command waits for services to reach appropriate `running`/`healthy` states before returning. It is useful for avoiding tests while services are not yet ready per healthchecks.

However, `up --wait` **does not run the `/orders` business request**, does not verify SQL with the API's credentials, and does not prove backups exist. A separate smoke test is still required.

### 14.3. Do not rely solely on `sleep 30` to wait for readiness

A script like:

~~~bash
docker compose up -d
sleep 30
curl -fsS http://127.0.0.1:8080/orders
~~~

may work on a laptop yet fail on heavily loaded CI or waste time when the service is ready sooner. It is better to use meaningful healthchecks and bounded retry logic. When using retries, preserve the **failure exit code after the final attempt**—never write a loop that exits `0` even when every request fails.

## 15. Practice labs and analysis questions

### Exercise A — Identifying the four states accurately

In the `health-lab` lab, answer:

1. If the app process is running yet `/health/ready` returns 503, what is `.State.Status`?
2. If Docker health reports `unhealthy`, does that mean `.State.Status` has changed to `exited`?
3. If Docker reports `healthy`, is `/orders` guaranteed to return 200?
4. If the process is actually killed, via which two distinct mechanisms do the Docker restart policy and Docker healthcheck react?

**Pass criteria:** Distinguish process lifecycle, health status, and business outcome.

### Exercise B — Failing readiness without killing the process

Run:

~~~bash
docker compose exec -T app rm -f /tmp/lab-ready
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
docker compose ps -a
~~~

**Pass criteria:** Explain why health transitions to unhealthy after check intervals while the process remains running, and why `restart: unless-stopped` does not restart the app in this case.

Restore:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
~~~

### Exercise C — Failing business logic while health stays green

Run:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
docker compose exec -T app rm -f /tmp/lab-business-ok
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
docker compose --profile tests run --rm -T smoke
~~~

**Pass criteria:** Readiness returns 200 while orders returns 503; smoke job exits non-zero. State why this demonstrates the healthcheck does not cover all business logic rather than a `docker compose ps` bug.

### Exercise D — Testing restart policy with a process crash

Only on the lab container:

~~~bash
docker compose exec -T app sh -c 'kill -KILL 1'
docker compose ps -a
docker compose logs --tail=50 app
~~~

**Pass criteria:** Describe why the Engine restarts the container after process exit and why this differs from `running + unhealthy`. Verify `orders.txt` still exists on the named volume after the app comes back up.

### Exercise E — Choosing a healthcheck tailored to the image

You have a Python image with `python` available, but without `curl`. Propose a `healthcheck.test` using `urllib.request`, and determine sensible `interval`, `timeout`, `retries`, and `start_period` for dev/test. Explain the risks of a healthcheck calling an expensive endpoint or merely running `echo ok`.

### Exercise F — Analyzing "Healthy yet checkout broken"

An application exposes:

~~~text
GET /health/ready -> 200
POST /checkout -> 500
GET /metrics -> 200
~~~

Show why `docker compose ps` can report healthy, and design an integration test checking checkout results without creating unwanted real orders. List failure hypotheses to inspect: database, permissions, transactions, schema, external services, test data, and business code.

### Exercise G — Diagnosing database failures

An API uses `depends_on: db: condition: service_healthy` yet still fails to write data. List the investigation steps: network/DNS, `DB_HOST`, runtime secrets, secret file read permissions, SQL login, schema migrations, volumes, disk space, logs, real queries, and post-startup retries.

**Pass criteria:** Neither conclude "DB is healthy so it cannot be a DB error," nor try to fix it with blind restarts.

### Exercise H — Preserving the true exit code in CI

Modify the Bash script in section 14 to print logs when `smoke` fails and still return non-zero to the pipeline. Test the case where `/orders` returns 503 while the app is healthy. **Pass criteria:** CI reports FAIL, not PASS merely because `docker compose down` succeeded.

## 16. Review questions

1. What does a `running` container tell you, and what does it **not** guarantee?
2. From what source is the `healthy` health status determined? Why can it diverge from the functionality users rely on?
3. How does `start_period` differ from "sleeping N seconds before checking"?
4. How do `CMD` and `CMD-SHELL` differ when writing healthcheck commands?
5. Why can `curl` run on the host and a healthcheck run inside the container produce different results?
6. Why do Docker restart policies `always`/`unless-stopped` not auto-restart a container solely because it is `unhealthy`?
7. When the app is running yet `/health/ready` returns 503, which commands inspect the process, health, and HTTP response?
8. If `/health/ready` returns 200 while `/orders` returns 503, should you fix the probe, write business tests, or both? Based on what reasoning?
9. What does `depends_on: condition: service_healthy` accomplish at startup? Does it automatically reconnect the API if the DB dies later?
10. Should a service without a healthcheck be assumed healthy simply because `ps` shows Up?
11. When the database is `healthy`, why can SQL credentials or schemas still cause API errors?
12. Why are `docker compose up -d` and `docker compose logs` exiting 0 insufficient to conclude integration tests passed?
13. Why should secrets never be stored in healthcheck output or logged URL query parameters?
14. If you change `APP_MODE` in `.env` and only run `docker compose restart app`, does the runtime environment pick up the new value?
15. How do healthchecks, restart policies, named volumes, and runtime secrets solve different goals?

**Key takeaway:** **Alive process ≠ healthy app ≠ working business logic.** In Docker Compose, `running` describes container lifecycle, `healthy/unhealthy` reflects **the declared healthcheck command**, and whether a feature actually works must be verified with real requests/queries. `restart` reacts to process lifecycles per Docker policy, and **does not self-heal a container that is running yet unhealthy**. Combine meaningful healthchecks, proper timeouts/retries, `depends_on` for startup, smoke tests, and runtime observation to build a reproducible and diagnosable stack.
