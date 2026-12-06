# Distinguishing Declared Resources from In-Container Application Behavior

## Objectives and Context

In the **Service Definitions** chapter of the **DEVOPS_DOCKER_COMPOSE** module, learners use Docker Compose to describe a multi-container application: which service runs from which image, how networks connect, which volumes attach, which environment variables or secrets are passed, which services depend on others, and how healthchecks run. These declarations help build reproducible development or integration-testing stacks.

However, there is a crucial boundary: **Compose declares how containers are prepared and operated; the program running inside each container determines most of the application's actual behavior**. Writing `ports: ["8080:80"]` does not make a program listen on port 80. Declaring `environment: {CACHE_HOST: cache}` does not make a program connect to Redis. Mounting a volume at `/data` does not automatically cause all program data to be written to `/data`.

After this lesson, you will be able to:

- Explain the difference between **desired configuration** in Compose YAML and **actual runtime state/behavior** when containers run.
- Accurately analyze the roles of `image`, `build`, `command`, `entrypoint`, `ports`, `environment`, `volumes`, `networks`, `depends_on`, `healthcheck`, `restart`, and `secrets`.
- Use Compose commands to verify, in order, the parsed configuration, created containers, running processes, and actual responses returned by the application.
- Practice on a Python HTTP + Redis stack and intentionally inject faults to tell apart Compose responsibilities from application responsibilities.

## 1. Three Layers to Distinguish When Reading `compose.yaml`

Picture the same application across three layers:

~~~mermaid
flowchart TD
    A["Compose YAML Declaration<br/>image, ports, environment, volumes..."]
    B["Docker Engine Creates Resources<br/>containers, networks, volumes, runtime config"]
    C["Process Inside Container<br/>opens sockets, reads vars, accesses files, handles requests"]
    D["Observable Results<br/>HTTP responses, logs, data, health"]
    A -->|"docker compose up"| B
    B -->|"starts entrypoint / command"| C
    C --> D
    E["docker compose config<br/>checks declaration layer"] -.-> A
    F["docker compose ps / inspect<br/>checks runtime layer"] -.-> B
    G["logs / exec / HTTP request<br/>checks application"] -.-> C
~~~

1. **Compose model:** tells Docker which resources to create and which configuration to pass into containers.
2. **Container runtime:** Docker Engine creates containers, networks, volumes, mounts, and port-publishing rules; launches the main process from the image as configured.
3. **Application behavior:** the program's source code decides whether it reads environment variables, which port it listens on, whether it writes to the volume, and whether it connects to other services.

A **valid** YAML file does not prove an application **works properly**. `docker compose config` can succeed even when a container exits right after starting, an HTTP port returns errors, or the app fails to reach its database.

## 2. Comparison Table: What Each Declaration Actually Guarantees

| Compose declaration | What Compose / Docker does | What it does NOT automatically guarantee |
| --- | --- | --- |
| `image: nginx:alpine` | Uses the image to create the container | That the app is configured to meet all your requirements |
| `build: .` | Builds an image per build configuration | That source builds cleanly in every environment or the app runs properly |
| `command:` / `entrypoint:` | Chooses the startup command/process | That the process won't crash, handles signals properly, or stays running |
| `ports: ["8088:8000"]` | Publishes host port 8088 to container port 8000 | That any program is actually listening on port 8000 |
| `expose: ["8000"]` | Declares metadata about a container port; does not publish to host | That a socket is open or access between containers is restricted |
| `environment:` / `env_file:` | Injects variables into the container process's environment | That the app knows about or uses those variables |
| `volumes:` | Mounts a volume/bind mount at the specified path | That the app writes its data to that mounted path |
| `networks:` | Attaches the container to the chosen networks | That the app establishes TCP sessions or application protocols |
| `depends_on:` | Orders creation/startup; can wait for healthy state | That the dependency stays available for the entire lifecycle |
| `healthcheck:` | Runs the probe command and records health status | That all business logic works or the container self-heals |
| `restart:` | Applies a restart policy on supported exit events | That app bugs are fixed or containers auto-restart solely for being unhealthy |
| `secrets:` | Exposes declared secrets to the service via supported mounts | That the app reads the secret, authenticates, or encrypts data end-to-end |

This table is a practical lens to avoid equating "declared" with "successfully used."

## 3. Image, Build, Command, and Entrypoint: What Does the Container Actually Run?

### 3.1. `image` Only Chooses the Execution Foundation

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Compose uses `nginx:alpine` to create the container. The image includes a filesystem, metadata, binaries, and default `ENTRYPOINT`/`CMD` instructions. Compose does not invent custom Nginx configurations or your business web pages; when needed, you must supply the right config files, a custom image, or supported parameters.

Similarly:

~~~yaml
services:
  api:
    image: python:3.12-alpine
~~~

A Python image provides the interpreter; **it does not contain your API**. You must supply source code and a suitable run command, or build a dedicated application image.

### 3.2. `build` Defines How to Create an Image, Not How the App Behaves

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
~~~

`build` tells Compose to use the build context and Dockerfile to build an image. The build may succeed while the program still fails at runtime due to missing environment variables, an absent database, the wrong listening port, or bugs in source code.

### 3.3. `command` and `entrypoint` Control the First Process

Example of a task that merely prints a message and exits:

~~~yaml
services:
  job:
    image: alpine:3.21
    command: ["sh", "-c", "echo job-completed"]
~~~

Container `job` may enter `exited (0)` right after printing `job-completed`. That is **normal behavior for a completed task**, not a Compose failure.

Two fields to distinguish:

- `entrypoint` can override the image's default ENTRYPOINT, choosing the initial program invoked.
- `command` can override the default CMD; when paired with an entrypoint, it typically provides arguments/commands per the image's convention.
- For commands needing shell expansion, pipes, or redirects, invoke a shell explicitly—e.g., `command: ["sh", "-c", "echo hello > /tmp/out"]`. Compose does not implicitly interpret every `command` string as a shell command.
- If overriding `entrypoint`, inspect the image first because overriding can skip essential image initialization logic.

Whether the main process exits, catches stop signals, and shuts down cleanly depends on the program itself; `stop_grace_period` only grants time for the program to handle shutdown.

## 4. `ports` Does Not Open a Port Inside the Application

Consider:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "8088:8000"
~~~

The two numbers have different roles:

~~~text
Browser on host: localhost:8088
              |
        Docker publishes port
              |
Container api: port 8000 <--- Python HTTP server must actually listen here
~~~

- **8088** is the published port on the host machine.
- **8000** is the target port **inside the container**.
- Python must listen on port 8000 and an appropriate interface address—typically `0.0.0.0`—to accept connections coming from outside the container itself.

If you change it to:

~~~yaml
ports:
  - "8088:9000"
~~~

while Python still listens on 8000, Compose creates the container and publishes the port successfully, yet accessing `localhost:8088` still fails because **no process is serving container port 9000**.

If the application binds only to `127.0.0.1` **inside the container**, it usually cannot accept connections forwarded to the container's network address from the host or other containers. You must adjust the **application's** listening address; changing `ports` alone cannot fix it.

### `expose` Does Not Launch a Server Either

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    expose:
      - "8000"
~~~

`expose` is container-port metadata; it neither publishes to the host, makes a program listen, nor acts as a firewall restricting access to only that port. Containers on the same Compose network can reach whatever ports a process actually opens even without `expose`, depending on network and app configuration.

## 5. Environment Variables: Compose Passes Values, the App Decides Whether to Use Them

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_MESSAGE: "Hello"
      CACHE_HOST: cache
~~~

Both variables appear in the `web` container's environment, yet default Nginx **does not automatically alter its HTML pages because `APP_MESSAGE` is set**, nor does it connect to a `cache` service merely because `CACHE_HOST` exists.

For a variable to take effect, one of the following is required:

- The application explicitly **reads** `APP_MESSAGE` or `CACHE_HOST` and uses its value.
- An entrypoint or startup script translates the variables into concrete configuration the app understands.
- A config/template tool renders config files from those variables before starting the app.

Therefore, read each image/application's documentation to see **supported variable names and their exact semantics**.

### Distinguishing Compose Interpolation from Container Environment Variables

~~~yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "${HOST_PORT:-8088}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

`${HOST_PORT}` is **interpolated by Compose before container creation** to pick the host port. `HOST_PORT` **does not automatically appear inside the container's environment** unless also declared in `environment:` or `env_file:`. Conversely, `APP_MODE` is injected into the container via `environment:`, yet Python only uses it if the source code reads that variable.

`.env` primarily supplies values for Compose interpolation. Service-level `env_file:` injects **variables into the container environment**. Both can work together, yet they are not synonymous.

## 6. Volumes: Data Persists Only When the Program Writes to the Right Path

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Compose creates/mounts the named volume `cache_data` at `/data`. Redis with `--appendonly yes` uses AOF persistence at its data path, so data survives container recreation **when data files actually live inside the mount**.

If a program instead writes to `/tmp/state.json` or another directory outside the mount, mounting a volume at `/data` **does not protect** that data when the container is removed. Likewise, configuring a bind mount `./uploads:/uploads` does not make an application automatically start saving uploads to `/uploads`.

| Situation | Data state |
| --- | --- |
| `docker compose stop` | Container and volume remain; container writable layer remains too |
| `docker compose down` | Container is removed; named volumes are kept by default |
| `docker compose down -v` | Compose-managed named/anonymous volumes and their data can be deleted |
| Recreating container without a suitable volume | Data in the old container's writable layer is gone |
| Using a bind mount from a host directory | Files in the host directory are not automatically deleted by `down -v` |

A volume mount can shadow files already present in the image at the mount point. Verify the actual path, write permissions, process user, and how the app flushes data. **"Having a volume" is an infrastructure prerequisite, not a backup guarantee or proof that data was saved.**

## 7. Networks and Dependencies: Having a Route Does Not Mean Apps Communicate

Services in a Compose project join a shared default network. Example:

~~~yaml
services:
  web:
    image: nginx:alpine
  cache:
    image: redis:7-alpine
~~~

On the default network, `web` can resolve hostname `cache` by service name. However, default Nginx **does not know it should talk to Redis**; your application or proxy/driver configuration must actively open a connection to `cache:6379`.

### `depends_on` Controls Order, Not Application Retry Logic

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      cache:
        condition: service_started

  cache:
    image: redis:7-alpine
~~~

`service_started` only asks Compose to start `cache` first in startup order; it **does not prove Redis is ready to serve requests**.

A stronger option:

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
~~~

During `docker compose up`, Compose waits for `cache`'s healthcheck to turn healthy before starting dependent services with this condition. Still, `web` needs retry and connection-error handling because Redis could drop connections **after `web` has started**.

And even though `web` depends on `cache`, Compose does not transfer data, call APIs, or turn Nginx into a Redis client on its own.

## 8. Healthchecks, Running State, and Business Behavior

A container can remain `running` because its main process hasn't exited, while still failing to serve HTTP or suffering logic errors.

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
~~~

The healthcheck runs a Python command **inside the container** to make an HTTP request to container loopback on port 8000. If it fails enough times, Docker records status `unhealthy`.

Distinguish:

- **Running:** the main process is still alive.
- **Healthy:** the configured healthcheck recently succeeded.
- **Business-correct:** critical features actually return valid results, which must be verified separately.

A passing `GET /` check **does not prove** all endpoints, database transactions, or external APIs are healthy. Moreover, `unhealthy` **does not cause Compose to automatically restart a container by default**. `restart: unless-stopped` reacts to container process exit, not a failing healthcheck while the process keeps running.

## 9. Secrets: Having a Secret File Does Not Mean the App Reads It

Compose can declare a secret from a source file and grant a service access:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "test -r /run/secrets/api_token && echo secret-file-available"
    secrets:
      - api_token

secrets:
  api_token:
    file: ./api-token.txt
~~~

Here, `api-token.txt` must exist at the specified path before running. Compose provides the secret file at `/run/secrets/api_token` by default. The sample command only **checks whether the file is readable** without printing its value; a real application must actively open the file or be configured to point to that path.

Note: Compose `secrets` does not automatically teach an image/app how to use secrets, nor does it guarantee the host source file is encrypted or lifecycle-managed properly. Never put real passwords into examples, logs, or publicly committed Compose files.

## 10. Lab: One Compose Stack, Two Separate Responsibilities

This experiment uses a Python HTTP service and Redis to observe **simultaneously**:

1. Compose passes `APP_MESSAGE` into the container; **Python code reads this variable** to build its HTTP response.
2. Compose also passes `CACHE_HOST=cache`, yet the Python code **does not read it or connect to Redis**.
3. Compose publishes host port `8088` to container `8000`; Python **actively listens** on `0.0.0.0:8000`.
4. Compose attaches a Redis volume; Redis **actively writes data** to `/data`.
5. Healthchecks and `depends_on` verify/order startup; they do not replace application logic.

**Prerequisites:** Docker Engine/Desktop running, `docker compose version` succeeding, registry connectivity to pull images, and host port 8088 free. Create a dedicated lab directory containing only this `compose.yaml`.

### Step 1: Create `compose.yaml`

~~~yaml
name: declared-vs-runtime-lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import os
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                message = os.getenv("APP_MESSAGE", "default-message")
                data = (message + "\n").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    environment:
      APP_MESSAGE: "Hello from Docker Compose"
      CACHE_HOST: cache
    ports:
      - "8088:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

This is a minimal experiment requiring no Dockerfile. Python runs inline code via `command`; Redis uses an official image with AOF persistence. Service `web` has no Redis client library or code calling Redis, so **do not infer it connected to `cache`** just from `CACHE_HOST` and `depends_on`.

### Step 2: Validate YAML and Start

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=30 web
~~~

`config --quiet` validates syntax/Compose model and interpolation values; `config` prints the resolved configuration. `up -d` creates/starts containers and resources. `ps` displays status; both containers may take a few seconds to become healthy.

### Step 3: Verify HTTP Behavior and Environment Variables

On the host, open `http://localhost:8088/` in a browser or run:

~~~bash
curl http://localhost:8088/
~~~

Expected output:

~~~text
Hello from Docker Compose
~~~

This output is produced by Python **reading `APP_MESSAGE` and sending the HTTP response**. Inside the container, verify:

~~~bash
docker compose exec web printenv APP_MESSAGE
docker compose exec web printenv CACHE_HOST
~~~

The outputs are `Hello from Docker Compose` and `cache`, respectively. Yet `CACHE_HOST` is still just a string in the environment; no Redis connection is automatically created because of it.

### Step 4: Prove Redis Actually Persists Data

~~~bash
docker compose exec cache redis-cli PING
docker compose exec cache redis-cli SET lesson_key "redis-data"
docker compose exec cache redis-cli GET lesson_key
~~~

Expect `PONG`, `OK`, and `"redis-data"`. Redis processes the commands while the volume simply provides the storage path.

Tear down and bring the stack back up:

~~~bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson_key
~~~

Data in named volume `redis_data` persists by default after `down`. Had the app written outside the mount point, having the volume would not produce this result.

### Step 5: Intentionally Inject a "Valid YAML, Unreachable App" Error

In `web`, change only `ports:` to:

~~~yaml
ports:
  - "8088:9000"
~~~

**Keep the Python command untouched** (still listening on port `8000`), then run:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
~~~

Configuration remains valid and the container keeps running, yet `http://localhost:8088/` fails because host port 8088 now forwards to **container port 9000**, where Python is not listening. Even `web`'s healthcheck may keep reporting healthy because it probes **container port 8000 directly**.

This is an important demonstration: **valid YAML + running container + healthy healthcheck still does not prove the host port works as intended**.

Change it back to:

~~~yaml
ports:
  - "8088:8000"
~~~

Then run `docker compose up -d` to apply the fix and re-test HTTP.

### Step 6: Edit a Variable—Does the App Actually Use It?

Change `APP_MESSAGE`:

~~~yaml
environment:
  APP_MESSAGE: "New message"
  CACHE_HOST: cache
~~~

Run:

~~~bash
docker compose up -d
curl http://localhost:8088/
~~~

The response changes to `New message` because Python **reads** `APP_MESSAGE` on each request and the container was recreated with the new environment value.

Now change only `CACHE_HOST` to `some-other-name`. Compose injects the new value into the container after `up -d`, yet the HTTP response **does not change**: the Python code neither uses `CACHE_HOST` for HTTP output nor queries Redis. Declaring a variable does not generate application behavior by itself.

### Step 7: Clean Up the Lab Environment

When done, run:

~~~bash
docker compose down
~~~

This preserves named volumes. Only if you no longer need the test data and have confirmed the exact lab project:

~~~bash
docker compose down -v
~~~

`-v` deletes named volumes managed by the project, so never run it carelessly on databases or files you need to preserve.

## 11. Diagnostic Workflow: Check Each Layer in Order

When a system fails to behave as expected, ask these questions rather than staring only at `compose.yaml`.

| Question to answer | How to check | Conclusion you can draw |
| --- | --- | --- |
| Did Compose parse files and variables right? | `docker compose config` | Resolved model after merging/interpolation; **does not** prove runtime works |
| Were service containers created/started? | `docker compose ps -a` | Status `running`, `exited`, `healthy`, published ports |
| What is the process doing? | `docker compose logs web` | Startup logs, requests, app errors written to stdout/stderr |
| Did the variable enter the container? | `docker compose exec web printenv APP_MESSAGE` | Variable exists in environment; **does not** prove code used it |
| Does the port respond inside the container? | Healthcheck or appropriate internal HTTP check | Process serves the internal endpoint |
| Does the host port accept connections? | `curl http://localhost:8088/` | Reachable via published port from host |
| Is the dependent service truly ready? | `docker compose ps` and that service's healthcheck/logs | Health per the configured probe |
| Is data written inside the mount? | Query app before/after `down`–`up`, inspect volume | Persists properly per path/design |
| Was the secret provided and read by the app? | Verify secret file exists and check safe app logs | Verifies delivery only; never print secret values |

Each answer is scoped strictly to **the layer checked**. Seeing a variable in `printenv` does not prove the program uses it; seeing Redis healthy does not prove the API uses Redis successfully.

## 12. Common Mental Mistakes and How to Fix Them

### Mistake 1: "If the port is published, the app must be reachable"

**What is wrong:** port publishing is only a network mapping. The program must listen on the matching container port/interface and finish initializing. Check `command`, logs, and healthchecks, then test the endpoint inside the container before testing from the host.

### Mistake 2: "Declaring `environment` gives the app that feature"

**What is wrong:** variables are merely inputs. The image/app must support that variable name or source code must read it. Cross-check image docs, source code, and configs generated at startup.

### Mistake 3: "`depends_on` means services will always stay connected"

**What is wrong:** `depends_on` orchestrates lifecycle and can wait for healthy at startup, but it does not implement retries, timeouts, circuit breakers, or reconnects in your program.

### Mistake 4: "Container running means API healthy"

**What is wrong:** a process can stay alive without serving requests or while returning wrong responses. Design proper healthchecks and add functional tests, logs, and metrics.

### Mistake 5: "Adding a volume guarantees data persistence"

**What is wrong:** you must mount the exact path the program writes to, grant write permissions, and ensure the app flushes data. Know how `down` differs from `down -v` and back up critical data.

### Mistake 6: "Declaring a secret means the app authenticates automatically"

**What is wrong:** secrets are delivered as files as configured, while code or entrypoints must read and use them with the right protocol. Compose secrets do not replace organizational secret management.

### Mistake 7: "`restart: always` fixes healthy/unhealthy errors"

**What is wrong:** restart policies act on container lifecycle exit conditions supported by Docker; they do not fix program logic and do not automatically restart a container merely because its healthcheck turned unhealthy.

## 13. Self-Check Exercises

1. **A service declares `ports: ["9000:8080"]`, but the app inside listens on 7000. Why is `localhost:9000` unreachable?**  
   Because Docker forwards traffic to container port 8080, where nothing is listening. You must fix either the port mapping or the app's listening port.

2. **Compose passed `DATABASE_URL`; why is the API still using its default database?**  
   The app might not read that variable, the variable name may be wrong, or the entrypoint/config prioritizes another source. Check docs and source code.

3. **Service A has `depends_on` B with `condition: service_healthy`. Does A still need retry logic when calling B?**  
   Yes. B can lose connectivity after A starts; an initial healthcheck does not guarantee permanent connectivity.

4. **Redis mounts a named volume at `/data`, yet the app actually writes to `/other`. Does that volume protect data in `/other`?**  
   No. Mount at the actual write path or adjust the application configuration.

5. **The container is `running` and `printenv` shows `APP_MESSAGE`, yet the HTTP page did not change. What should you check?**  
   The HTTP handler code, response-building logic, request port/context, how the program loads configuration, and whether the container was recreated to pick up the new variable.

6. **To confirm a service works properly, should you stop checking after `docker compose config`?**  
   No. Inspect `ps`, `logs`, healthchecks, and test actual requests/data.

**Key takeaway:** Compose describes and establishes **operating conditions**; the process inside each container determines how configuration is read, how sockets are bound, how requests are handled, where data is written, and how errors are handled. Building reproducible stacks requires verifying both the **Compose configuration** and **actual application behavior**.

## References

- Docker Docs — [Compose file reference — services](https://docs.docker.com/reference/compose-file/services/): `image`, `build`, `command`, `entrypoint`, `ports`, `environment`, `volumes`, `depends_on`, `healthcheck`, `restart`.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default network, service discovery, and host/container ports.
- Docker Docs — [Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, `env_file`; distinction from variable interpolation.
- Docker Docs — [Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) and [storage overview](https://docs.docker.com/engine/storage/): mounts and persistent data.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-based secrets for services.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/), [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/), and [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): validating config, starting, and tearing down stacks.
