# Inspecting Services with `docker compose ps`, `logs`, and Real HTTP Requests

## Lesson Objectives

After spinning up your first Compose application, seeing `docker compose up -d` succeed **is not enough to conclude the application works properly**. This lesson walks through verification across three layers:

1. **Containers and services:** `docker compose ps` tells you whether each container has been created, is running, has exited, or what its health status is.
2. **Processing flow:** `docker compose logs` shows how services started up and whether any configuration, dependency, or connection errors occurred.
3. **User-facing results:** HTTP requests via `curl` or a browser prove the port is published, the application receives requests, and it returns the expected data.

You will also learn how to use `docker compose exec` to isolate internal connection issues, understand the limitations of healthchecks, and establish a repeatable verification workflow for development or integration testing environments.

> Practice scope: Docker Compose v2 (`docker compose` command), Docker Engine running, machine able to pull images from the registry. Example commands run in the directory containing `compose.yaml`. On Windows PowerShell, you can use `curl.exe` instead of `curl` to avoid the `curl` alias in some PowerShell versions.

## 1. Building an End-to-End Testable Two-Service App

To make verification meaningful, we use a small stack consisting of:

- **`web`:** Nginx receiving HTTP from the user's machine on `127.0.0.1:8080`, providing a `/healthz` endpoint and forwarding `/` requests to the API.
- **`api`:** the `traefik/whoami` image returning request details and the container's hostname, confirming requests traversed the Compose internal network.
- **`appnet`:** a dedicated network so `web` reaches `api` by hostname `api`. Only `web` publishes a port to the host machine.

~~~mermaid
flowchart LR
    Client["Browser / curl<br/>127.0.0.1:8080"] -->|"HTTP"| Web["web: Nginx<br/>port 80"]
    Web -->|"/healthz answered at web"| Health["HTTP 200 ok"]
    Web -->|"/ forwarded to api:80"| Api["api: whoami<br/>port 80"]
    Api -->|"Hostname + request info"| Web
~~~

Create the following directory structure using an editor or terminal:

~~~text
first-compose-check/
├── compose.yaml
└── nginx/
    └── default.conf
~~~

### 1.1. The `compose.yaml` File

~~~yaml
name: first-compose-check

services:
  api:
    image: traefik/whoami:v1.11.0
    networks:
      - appnet

  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - appnet
    depends_on:
      api:
        condition: service_started
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

networks:
  appnet:
~~~

Explanation of key lines:

| Component | Functionality to Verify |
|---|---|
| `services.api`, `services.web` | Two services with distinct names for filtering with `ps` and `logs`. |
| `ports` | Host machine reaches Nginx via port 8080; the `127.0.0.1` prefix allows access only from the host machine. |
| `networks.appnet` | Nginx reaches the API via `http://api:80` using internal DNS; the API does not need to publish a port. |
| `volumes` of `web` | Mounts the Nginx config file from the host into the container in read-only mode (`:ro`). This is a **bind mount**, not a persistent data named volume. |
| `depends_on: condition: service_started` | Compose starts `api` before `web`, but **does not guarantee the API is ready to answer HTTP yet**. |
| `healthcheck` | Docker checks the internal `/healthz` endpoint to evaluate Nginx's own health. |
| `${WEB_PORT:-8080}` | Host port can be overridden via the `WEB_PORT` variable; defaults to 8080. |

### 1.2. The `nginx/default.conf` File

~~~nginx
server {
    listen 80;
    server_name _;

    access_log /dev/stdout;
    error_log /dev/stderr warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        proxy_pass http://api:80;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

`location = /healthz` responds directly from Nginx. Meanwhile, `location /` sends the request to `api`. These two routes are very useful for distinguishing **Nginx is still working** from **the entire web → API chain is working**.

Note: if `./nginx/default.conf` does not exist yet or was accidentally created as a directory, Docker may report a mount error and the `web` container will fail to start. Make sure to create it as a **file** before running.

## 2. First Step: Check Status with `docker compose ps`

In the `first-compose-check/` directory, run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

- `docker compose config` prints the configuration after variable interpolation and validates the Compose structure.
- `docker compose up -d` creates the network, pulls images if needed, and runs the services in the background.
- `docker compose ps` shows the project's containers, statuses, and published ports.

Example **format** of the output (container names and columns may vary by Compose version):

~~~text
NAME                        SERVICE   STATUS              PORTS
first-compose-check-api-1   api       Up                  80/tcp
first-compose-check-web-1   web       Up (healthy)        127.0.0.1:8080->80/tcp
~~~

### How to Read the Signals

| Information in `ps` | Meaning | What Cannot Be Concluded Yet |
|---|---|---|
| `Up` or `running` | The container's main process is running. | Whether HTTP endpoints are actually responding. |
| `Up (starting)` | Container has a healthcheck and is still in the startup/evaluation phase. | Not enough basis to conclude the service is broken. |
| `Up (healthy)` | The declared healthcheck succeeded. | That dependent services are also healthy or end-to-end business logic works. |
| `Up (unhealthy)` | Healthcheck attempts failed past the threshold. | Specific root cause; need to read logs and test requests. |
| `Exited (1)` or another code | The process inside the container terminated. | Must read logs to find the error; the exit code is only a clue. |
| `127.0.0.1:8080->80/tcp` | Host port 8080 forwards to port 80 of `web`. | Whether the expected HTTP route returns the right data. |

Follow-up investigation commands:

~~~bash
docker compose ps -a
docker compose ps web
docker compose ps api
docker compose port web 80
~~~

`ps -a` includes exited containers, helpful when a service disappears from default `ps`. `docker compose port web 80` shows the actual host address/port bound to port 80 of `web`.

**Distinction:** In the example above, only `web` has a published port. `api` may display `80/tcp` in the output, but that is **not** port 80 opened on the host. You cannot test the API from the host via `http://127.0.0.1:80` unless you explicitly declare a port mapping.

## 3. Second Step: Read Logs to Understand What Happened

Use `logs` for the whole stack, by service, or by time window:

~~~bash
docker compose logs --tail=50
docker compose logs --tail=100 --timestamps web
docker compose logs --tail=100 --timestamps api
docker compose logs -f --tail=20 web api
~~~

- `--tail=50` or `--tail=100` fetches the most recent lines, avoiding being overwhelmed by long logs.
- `--timestamps` adds timestamps to correlate with when requests were sent.
- `logs web` shows only containers belonging to the `web` service; `logs api` shows only `api`.
- `-f` follows new logs continuously. Pressing `Ctrl+C` only stops log watching and **does not stop the stack**.

Typically, Nginx writes startup info and requests to **stdout** and errors to **stderr**; Compose collects those streams. When you request `/` or `/healthz`, `web` access logs will appear if the configuration is using the file above properly.

Abbreviated access log example (timestamps and IPs may differ):

~~~text
web-1 | 172.XX.0.1 - - [..] "GET /healthz HTTP/1.1" 200 ...
web-1 | 172.XX.0.1 - - [..] "GET / HTTP/1.1" 200 ...
~~~

If `web` logs report `host not found in upstream "api"`, check the `api` service and the `appnet` network. If logs report `connect() failed ... while connecting to upstream`, Nginx received the request but could not connect to the API process at the configured address. If `api` logs show the process exited, the error to resolve is in the API first.

A service might print nothing during normal operation; **empty logs do not by themselves prove a service is broken**. Conversely, a `listening` or `started` line does not prove users can reach the application. Always verify with real requests.

## 4. Third Step: Send Real HTTP Requests

### 4.1. Check Nginx Using the Health Endpoint

On the host machine, try:

~~~bash
curl -i http://127.0.0.1:8080/healthz
~~~

Expected output looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
...

ok
~~~

`-i` displays both HTTP response headers and the body. If using PowerShell where `curl` is an alias, run:

~~~powershell
curl.exe -i http://127.0.0.1:8080/healthz
~~~

Status `200` and body `ok` prove that the connection from the host to Nginx via port mapping works, and that the `/healthz` location answers correctly. This is a local test of **`web`**; it does not pass through `api`.

If you change `WEB_PORT`—for example, by creating a `.env` file with `WEB_PORT=8081` and running `docker compose up -d`—update the URL in `curl` to `http://127.0.0.1:8081/healthz`. Use `docker compose port web 80` to find the published port instead of guessing.

### 4.2. Check the Path from Host Through Web to API

~~~bash
curl -i http://127.0.0.1:8080/
~~~

Expected result:

- HTTP status code `200 OK`.
- Body containing information provided by the `api` service, such as `Hostname: ...` and request details. Specific contents vary by container.
- Nginx logs contain a matching `GET / ... 200` request.

You can also open `http://127.0.0.1:8080/` in a browser. Look at the **returned content** to verify the API, rather than just seeing that a page loaded. For another application's API endpoints, success might be `201`, `204`, or a JSON response matching a schema rather than always `200`.

**Why are both URLs needed?**

| Case | `GET /healthz` | `GET /` | Interpretation |
|---|---|---|---|
| Stack working properly | `200` | `200`, body from `api` | Nginx, port mapping, and internal web → API connection all work. |
| API stopped or not ready | May still be `200` | Usually `502 Bad Gateway` | Nginx itself is healthy, but the service chain breaks at the upstream. |
| Web not running or wrong mapping | Cannot connect | Cannot connect | Never reaches the application's HTTP handling layer. |
| Wrong path or route config | May be `200` | May be `404` or unexpected content | HTTP responded, but routing or application logic is wrong. |

**Distinguishing connection errors from HTTP status codes:** `curl: (7) Failed to connect` indicates a TCP connection could not be established to the endpoint; `HTTP/1.1 502 Bad Gateway` indicates the client received an HTTP response from Nginx, but there was an upstream problem. These two situations call for different investigation paths.

## 5. Isolating Internal Network and Service Issues

When the host reaches `/healthz` successfully but `/` returns an error, check from **inside the `web` container**:

~~~bash
docker compose exec web nginx -t
docker compose exec web wget -qO- http://api:80/
docker compose logs --tail=50 api web
~~~

- `nginx -t` validates syntax and configuration loadability in the running Nginx container.
- `wget -qO- http://api:80/` sends a request across the Compose network from `web` to `api`, bypassing host port mapping. The `nginx:1.27-alpine` image includes BusyBox `wget` for this test.
- `logs` lets you compare errors logged by Nginx and the API during the same test attempt.

If requests **from `web` to `api`** succeed while requests **from the host to `web`** fail, prioritize checking published ports, bind address, the HTTP client on the host, or Nginx proxy configuration. If the internal request also fails, prioritize checking `docker compose ps -a` for `api`, DNS for service `api`, the shared network, and whether the service is actually listening on port 80.

Docker Compose automatically provides service DNS within shared networks; `api` does not need `ports` for `web` to call it. The hostname `api` is only meaningful inside the Compose network (or where corresponding DNS is configured) and does not resolve by default from the host machine.

### Step-by-Step Diagnostic Workflow

~~~mermaid
flowchart TD
    Start["docker compose up -d"] --> Ps["docker compose ps -a"]
    Ps --> Running{"Are web and api still running?"}
    Running -->|No| Logs["Read logs of failing service<br/>fix startup cause"]
    Running -->|Yes| Health["curl /healthz on host"]
    Health --> Reach{"HTTP 200 and body ok?"}
    Reach -->|No| Port["Check port web 80,<br/>logs web, nginx -t"]
    Reach -->|Yes| Request["curl / on host"]
    Request --> Result{"Valid API response?"}
    Result -->|Yes| Pass["End-to-end check PASS"]
    Result -->|No| Internal["exec web wget http://api:80/<br/>inspect web and api logs"]
~~~

Read the diagram from top to bottom: conclusions at each step must be based on **concrete observations**, not on `up -d` returning exit code 0.

## 6. Common Scenarios and Resolution Guidance

| Symptom | First Check | Appropriate Resolution |
|---|---|---|
| `docker compose up -d` fails to bind port 8080 | `docker compose port web 80` and startup error message | Change `WEB_PORT` to a free port or stop the process occupying the port. |
| `web` shows `Exited` or is missing | `docker compose ps -a`, `docker compose logs web` | Verify `nginx/default.conf` exists, is a regular file, and has valid Nginx config. |
| `web` is `Up (unhealthy)` | `docker compose logs web`, call `/healthz` | Check the healthcheck, internal port 80, and whether the actual endpoint returns `200`. |
| `/healthz` succeeds but `/` returns `502` | `docker compose logs web api` | Check whether `api` is running, verify `proxy_pass http://api:80`, and test `wget` from `web` to `api`. |
| `curl` reports `Connection refused` | `docker compose ps`, `docker compose port web 80` | Check if `web` is still running and whether the host/port URL is correct. |
| Result is `404` or unexpected page | `curl -i` and `docker compose exec web nginx -t` | Check request path, routing, and the actual config file mounted into Nginx. |
| No API logs visible when calling `/` | `docker compose logs web` then inspect response body | Not every image logs every request; prioritize response evidence and relevant error logs. |
| Edited `compose.yaml` then ran `restart`, but port/vars stayed old | `docker compose config`, `docker compose ps` | Run `docker compose up -d` so Compose applies changes that require recreating containers. |

### Startup Order Does Not Equal Application Readiness

In the example, `depends_on.api.condition: service_started` only instructs that the API container be started before Nginx; it does not wait until the API can answer HTTP requests. The `web` healthcheck only calls `/healthz` in Nginx, so `web` can easily be `healthy` even while `api` is down.

In real systems, if you need to wait on a dependency, declare an appropriate `healthcheck` for that dependency and use `depends_on: condition: service_healthy` at initialization. Even then, services still need timeouts/retries because a dependency can lose connectivity **after** the system starts. `ps` and healthchecks are operational signals, while business requests provide end-to-end proof.

## 7. Applying This When a Stack Has Databases, Volumes, Environment Variables, and Secrets

The initial app above does not yet include a database, secrets, or named volumes. When expanding Compose into a development/integration testing stack, keep the `ps → logs → request` workflow and add the corresponding checks:

| Added Component | Evidence to Verify |
|---|---|
| Database | `db` service is running/healthy, initialization logs have no errors, and the application performs **a real query or read/write operation** successfully. |
| Named volume for DB | Create test data, run `docker compose down` then `up -d`, confirm data persists. **Do not run `down -v`** if you want to keep the volume. |
| Environment variables | Use `docker compose config` to verify required interpolated values; remember Compose's `.env` differs from `env_file` passing variables into containers. Do not print secrets to the terminal during checks. |
| File-mounted secrets | Verify the service is granted the right secret, the file path exists, and the application has read permission; avoid displaying password contents in logs, test commands, or screenshots. |
| Cache or message queue | A running service is only the starting condition; test `PING`, publish/consume, or an actual application behavior that depends on that service. |

For automated integration tests, you can script the checks: `docker compose up -d`, wait for healthchecks or retry HTTP requests until ready, run the tests, then `docker compose down` in cleanup. If you need to keep logs when tests fail, collect `docker compose ps -a` and `docker compose logs` **before** running `down`. Do not treat a fixed `sleep` command as proof that the application is ready.

## 8. Hands-On Practice with Clear Pass Criteria

### Exercise A — Three-Layer Verification

Run sequentially:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=30 web api
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
docker compose logs --tail=30 web
~~~

**Pass** when `web` and `api` are running; `web` reaches `healthy` status after startup; `/healthz` returns `200` with `ok`; the `/` request returns the info body from `api`; and `web` logs record the corresponding requests. While the healthcheck is still `starting`, check again after a few healthcheck intervals.

### Exercise B — Controlled Failure Induction

In this lab environment, run:

~~~bash
docker compose stop api
docker compose ps -a
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
docker compose logs --tail=30 web api
~~~

Observe: `web` can still be `healthy` and `/healthz` still `200`, while `/` no longer gets a proper response from the API (typically `502`). This demonstrates why checking `ps` or a single healthcheck alone is insufficient.

Restore the API and retest:

~~~bash
docker compose start api
docker compose ps
curl -i http://127.0.0.1:8080/
~~~

### Exercise C — Testing When Changing Ports

Change `WEB_PORT` to `8081` via an environment variable or `.env` file, then run:

~~~bash
docker compose config
docker compose up -d
docker compose port web 80
~~~

Use the URL with the new port in `curl` or your browser. Compare with the result when still using the old URL. The goal is to understand that **port unreachability** errors can be independent of process status inside the container.

### Cleanup After Practice

~~~bash
docker compose down
~~~

This command stops and removes the project's containers and network; the example has no named volumes. If you later add a database with a named volume, `down` normally keeps the volume while `down -v` removes volumes managed by the project.

## Self-Check Questions

1. `docker compose up -d` succeeds and `ps` shows `web` is `Up`. Can we conclude users can access the site yet? What should we check next?
2. Why can `/healthz` return `200` while `/` still returns `502`?
3. How do you prove the `web` service can connect to `api` when `api` publishes no ports to the host?
4. If requests on the host report `Connection refused`, in what order would you inspect `ps`, `port`, and `logs`?
5. When adding MariaDB to a stack, is a single `ps` showing `healthy` enough to confirm data persists after container recreation? What test would you design?

**Key takeaway:** `docker compose ps` describes **container status**, `docker compose logs` provides the **execution trace**, and real HTTP requests and business operations verify **application usability**. Combining all three gives reliable verification results for a Compose stack.
