# Using the `service_started` Condition and Understanding Its Limitations

In the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module, application services rarely operate independently. An API needs a database, a worker needs a message broker, and a frontend needs a backend. Docker Compose lets you declare startup ordering with `depends_on`, where **`service_started`** is the baseline condition.

This condition solves part of the problem: **Compose starts the dependency before the dependent**, yet **does not wait for the application inside the dependency to be ready to serve**. A container can already be `running` while the process is still initializing, loading secrets, running migrations, or has not opened its port yet. Understanding that boundary helps prevent random `connection refused` errors when bringing up development or integration testing stacks.

This lesson walks through `service_started` syntax, compares it with `service_healthy` and `service_completed_successfully`, and provides a hands-on Nginx–Alpine–Redis stack with networks, environment variables, named volumes, and healthchecks. Afterward, you will have a diagnostic workflow and clear criteria for choosing the right readiness strategy.

## 1. Defining Dependency Relationships in Docker Compose

`depends_on` is declared under the **dependent service**. In the example below, `worker` needs Compose to process `web` first:

```yaml
services:
  web:
    image: nginx:stable-alpine

  worker:
    image: alpine:3.20
    depends_on:
      - web
    command: ["sh", "-c", "sleep 3600"]
```

This is the **short** syntax of `depends_on`. The corresponding long syntax is:

```yaml
services:
  web:
    image: nginx:stable-alpine

  worker:
    image: alpine:3.20
    depends_on:
      web:
        condition: service_started
    command: ["sh", "-c", "sleep 3600"]
```

In both configurations:

- `worker` is the *dependent* service.
- `web` is the *dependency* service that must be started first.
- With `service_started`, Compose starts the `web` container first and then starts `worker`.
- **There is no requirement for a passing healthcheck or an HTTP 200 response** under this condition.
- When stopping/removing project services along the dependency graph, Compose typically processes the dependent service before the dependency.

`depends_on` **does not automatically create network connectivity**, does not grant global DNS names automatically, and does not guarantee the application has finished reading configuration or secrets. For two services to connect directly, they still require an appropriate network, matching names/ports, and access permissions.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant C as Docker Compose
    participant W as web container
    participant P as probe container
    C->>W: Create/start web
    W-->>C: Container started/running
    Note over W: App may still be initializing
    C->>P: Start probe since service_started is met
    P->>W: HTTP request
    W-->>P: Possible connection refused
    Note over W: Nginx starts listening on :80 later
    P->>W: Retry if retry logic exists
    W-->>P: HTTP 200
```

Every orchestration step Compose performs in this diagram can happen **in the right order**, yet the first request still fails. This is not a contradiction; it reflects the difference between **container started** and **application ready**.

## 2. What Condition Does `service_started` Check?

A container has a **lifecycle status** such as created, running, or exited. If it has a `healthcheck`, it also has a **health status** such as starting, healthy, or unhealthy. These are two separate layers of information.

| Concept | What It Confirms | What It Does Not Confirm |
|---|---|---|
| Container `created` | The container object has been created. | The application process is running. |
| Container `running` / `started` | The main process has been started; the container is running. | The app has opened its port, DB is ready, or migrations finished. |
| Health `starting` | No successful/stabilized healthcheck result yet per configuration. | The service is ready for business requests. |
| Health `healthy` | The healthcheck command **of that service** currently passes criteria. | All business functionality works or will stay healthy forever. |
| Health `unhealthy` | Health checks failed per the configured threshold. | The container has stopped; it can still be running. |
| Container `exited` | The main process has terminated. | The job succeeded; you must check the exit code. |

**`service_started` only waits for the dependency to be started.** If you add a healthcheck to the `db` service while leaving `condition: service_started` on the API, Compose **does not automatically upgrade** the requirement to wait for healthy.

Database example:

1. Docker Engine starts the PostgreSQL container.
2. The entrypoint is still creating the data directory, user, database, or running init scripts.
3. The container is `running`, yet PostgreSQL may not accept connections yet.
4. Compose lets the API start because `service_started` is satisfied.
5. The API tries `db:5432` too early and receives an error.

**Do not conclude:** "I have `depends_on: [db]`, so the API definitely won't hit connection errors." `depends_on` does not replace application-level retries/reconnects when a dependency starts slowly or disconnects later.

## 3. Comparing `depends_on` Conditions

The long form of `depends_on` has three main conditions:

| Condition | What Does Compose Wait For? | Suitable Scenario |
|---|---|---|
| `service_started` | The dependency container is started. | Only basic ordering needed; dependent can wait/retry on its own or doesn't use dependency immediately. |
| `service_healthy` | The dependency has a `healthcheck` and reaches `healthy`. | Backend/API needs a technical readiness signal before launching. |
| `service_completed_successfully` | A dependency job finishes **with exit code 0**. | Finite migration/data initialization must finish before another service starts. |

Example **illustrating syntax** (not runnable standalone because the API image is fake and the database lacks initialization settings):

```yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      retries: 10

  api:
    image: example.invalid/team/api:dev
    depends_on:
      db:
        condition: service_healthy
```

The `service_healthy` condition is only helpful when the healthcheck actually measures what the dependent needs. A healthcheck command that always returns exit code 0 does not make the application ready. For `service_completed_successfully`, the dependency must be a **terminating job**; it cannot be used to wait on a standard long-running web server or database.

## 4. Lab: Intentionally Making a Container Started Before the App Is Ready

We introduce a **15-second delay between the Nginx container becoming running and the Nginx process starting to listen**. This lets us observe `service_started` without relying on a database randomly starting slowly.

The stack includes:

- **`web`**: Nginx with `sleep 15` before launching the server, an HTTP healthcheck, and a port published only to host loopback.
- **`probe`**: Alpine testing HTTP over the Compose network immediately on start; afterward keeping the container alive for further checks.
- **`cache`**: Redis with a healthcheck and a persistent named volume, illustrating a stateful component in the stack. `probe` only depends on `web` in the base lab.

### 4.1. Create `compose.yaml`

In a dedicated directory, such as `started-vs-ready-lab`, create `compose.yaml`:

```yaml
name: started-vs-ready-lab

services:
  web:
    image: nginx:stable-alpine
    command:
      - /bin/sh
      - -c
      - "sleep 15; exec nginx -g 'daemon off;'"
    ports:
      - "127.0.0.1:8093:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 20s
    networks:
      - app_net

  probe:
    image: alpine:3.20
    depends_on:
      web:
        condition: service_started
    environment:
      WEB_URL: http://web:80
    command:
      - /bin/sh
      - -c
      - |
        echo "probe: container started"
        if wget -q -O /dev/null "$${WEB_URL}"; then
          echo "probe: first HTTP request succeeded"
        else
          echo "probe: first HTTP request failed; web might not be ready"
        fi
        while true; do sleep 30; done
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

networks:
  app_net:

volumes:
  redis_data:
```

Breaking down each section:

| Configuration | Role |
|---|---|
| `name: started-vs-ready-lab` | Project identifier; networks/volumes typically receive a prefix from the project name. |
| `web.command` with `sleep 15` | Container is already `running` via the shell, yet **Nginx has not started** during the wait. |
| `probe.depends_on.web.condition: service_started` | Compose only waits for the `web` container to start, not for HTTP to be healthy. |
| `environment.WEB_URL` | Internal service address `http://web:80` for `probe` to call, without needing a host port. |
| `"$${WEB_URL}"` | `$$` prevents Compose interpolation; the shell inside `probe` reads `WEB_URL` at runtime. |
| `web.healthcheck` | Uses `wget` inside the `web` container to check HTTP on port 80. |
| `start_period: 20s` | Allows an initialization window; failed checks during this phase are not counted as normal failures. |
| `redis_data:/data` | Redis data in a named volume, independent of the dependency graph. |
| `app_net` | Shared network for service-name DNS; `depends_on` does **not** replace network membership. |

**Safety:** Nginx only publishes `127.0.0.1:8093:80` on the host. Redis publishes no ports and is used for the isolated lab. In real systems, authentication, secrets, and proper network configuration are required; Compose does not automatically secure data.

### 4.2. Pull Images and Run

In the directory containing `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose pull
docker compose up -d
docker compose ps --all
```

`docker compose pull` is run beforehand to reduce noise from image download times. It does **not** start containers. If Docker Engine is remote, images are pulled onto the target Engine.

After `up -d`, inspect logs:

```bash
docker compose logs --timestamps --tail=30 probe
docker compose logs --timestamps --tail=30 web
```

When `probe` runs while Nginx is still waiting 15 seconds, logs may show:

```text
probe: container started
wget: can't connect to remote host (172.x.x.x): Connection refused
probe: first HTTP request failed; web might not be ready
```

The exact error line varies by environment. If Compose or the machine is slow enough that `probe` calls after the 15-second window, the first request might succeed; that is a difference in **execution timing**, not a change in `service_started`'s definition. What to observe is that **Compose did not wait for Nginx to become healthy before starting `probe`**.

Once Nginx has started listening and passed its healthcheck, test again:

```bash
docker compose exec probe wget -q -O /dev/null http://web:80
docker compose ps --all
curl -I http://127.0.0.1:8093
```

From inside `probe`, use the **service name and container port `web:80`**. From the host machine, use the **published port 8093**. Container-to-container communication requires a shared network, while startup order is merely described by `depends_on`.

### 4.3. Explaining the Outcome

If `probe`'s first request fails:

1. The `web` container **has been started**, so `service_started` is satisfied.
2. The shell inside `web` is still running `sleep`; Nginx has not bound port 80 yet.
3. `probe` attempts to connect during this window and encounters an error.
4. Once Nginx starts, subsequent connection attempts can succeed.

Thus, the error above **does not prove Compose mishandled the dependency graph**. It simply shows **container started differs from application ready**. Changing IPs, publishing extra ports, or restarting repeatedly does not fix the root issue.

## 5. Replacing `service_started` with `service_healthy`

To compare, change **one place** in the `probe` service:

```yaml
  probe:
    image: alpine:3.20
    depends_on:
      web:
        condition: service_healthy
    # Keep environment, command, networks from the initial lab unchanged.
```

The snippet above is the **section to edit**, not a full service block to replace everything. With `condition: service_healthy`, Compose waits for `web`'s healthcheck to become healthy before starting `probe`.

To test from scratch in the lab while **preserving the Redis volume**, run:

```bash
docker compose down
docker compose config --quiet
docker compose up -d
docker compose logs --timestamps --tail=30 probe
docker compose ps --all
```

In this run, `probe` starts after Nginx's HTTP healthcheck succeeds. The first request reliably achieves a better outcome than with `service_started`.

**Limitations remain:** `service_healthy` only waits for the healthcheck criteria to pass at startup time. It **does not automatically guarantee** the dependency stays healthy forever, does not prove schemas/databases are valid, and does not automatically retry subsequent dependent requests. For Nginx, the healthcheck tests a URL; for databases or brokers, probes must match the real dependency.

### Designing Meaningful Healthchecks

- **HTTP services:** call a true readiness endpoint, not just verify the container is running.
- **Redis:** `redis-cli PING` confirms basic Redis responsiveness, without guaranteeing all data/ACLs.
- **PostgreSQL:** `pg_isready` reports whether the server accepts connections, without proving migrations are complete.
- **APIs:** a `/ready` endpoint can check essential components appropriately, while avoiding checks so heavy that probing overloads the application.

A healthcheck that always returns `exit 0` can cause `service_healthy` to turn green prematurely and hide underlying failures.

## 6. Retries and Reconnects Are Still Needed After Startup

`depends_on` orchestrates **one startup phase** during Compose operations. While the application runs, many events can make a dependency unreachable:

- Redis/PostgreSQL restarts due to a crash or image replacement.
- Network disruption; the DNS service remains a logical identifier, yet open TCP sockets can drop.
- The dependency turns unhealthy after the API/worker has already started.
- Secret rotation, migrations, or data permission changes cause requests to fail.
- Services are scaled or recreated, changing endpoint IPs.

Dependents should implement **timeouts, bounded retry/backoff, reconnects, and explicit error handling**. Do not assume a single passing `service_healthy` protects an application from runtime failures.

### Example of a Bounded Wait Loop

This is an **illustrative** shell snippet to wait for an HTTP endpoint provided in `WEB_URL`. It is not a command executed automatically by `depends_on`:

```sh
attempt=1
max_attempts=10

while [ "$attempt" -le "$max_attempts" ]; do
  if wget -q -O /dev/null "$WEB_URL"; then
    echo "Dependency is responding"
    break
  fi

  echo "Not ready, attempt $attempt/$max_attempts"
  sleep 2
  attempt=$((attempt + 1))
done

if [ "$attempt" -gt "$max_attempts" ]; then
  echo "Dependency did not become ready" >&2
  exit 1
fi

# Execute the main workload after this.
```

If placing this shell snippet inside a Compose `command` string, remember to **escape dollar signs with `$$`** wherever you want the container runtime shell to evaluate variables; or provide a standalone script via the image or a bind mount. Do not paste raw `sh` code into a YAML string while forgetting Compose interpolation rules.

In production, retry mechanisms typically belong in the **application or client library** with bounded attempt counts/timeouts, error tracking, and dependency status monitoring.

## 7. Other Easily Confused Concepts

### 7.1. Restart Policy vs. Restart Inside `depends_on`

| Configuration | Meaning | Does Not Solve on Its Own |
|---|---|---|
| `depends_on: web: condition: service_started` | Orders the dependency to start before the dependent. | Readiness and runtime connection failures. |
| `depends_on: web: condition: service_healthy` | Waits for web's healthcheck to become healthy before the dependent. | Ongoing health after startup. |
| `restart: unless-stopped` at the **service level** | Docker Engine rule to restart the container under applicable conditions. | Does not ensure dependencies are healthy before each runtime restart. |
| `restart: true` **inside a dependency's `depends_on`** | In supporting Compose versions, can restart the dependent when the dependency is updated/restarted via an **explicit Compose operation**. | Does not automatically handle every runtime crash/restart of the dependency. |
| Application retry/backoff | Attempts reconnection when a dependency is temporarily unavailable. | Does not replace proper networks, secrets, ports, and healthchecks. |

**Indentation matters greatly**. `restart: true` inside `depends_on` long syntax does not have the same meaning as `restart: unless-stopped` at the service level.

### 7.2. `service_completed_successfully` Is for Finite Jobs

A one-shot migration job must **terminate with exit code 0** before the API starts; `service_started` is insufficient to ensure the migration finished.

Conceptual example:

```yaml
services:
  migrate:
    image: example.invalid/team/migrations:dev
    command: ["sh", "-c", "./run-migrations.sh"]

  api:
    image: example.invalid/team/api:dev
    depends_on:
      migrate:
        condition: service_completed_successfully
```

The images and script here are **placeholders to illustrate structure**, not a directly runnable application. In real projects, migrations need idempotency, rollbacks, proper DB permissions, and failure-handling rules.

### 7.3. Shared Networks Cannot Be Inferred from Dependency Relationships

`depends_on` does not automatically connect two services to the same network. If the dependent and dependency sit on separate networks, service names may fail to resolve from the calling container. For an API to connect to a database, you still need:

- A network providing a valid connectivity path.
- Service hostnames such as `db`, without hardcoding container IPs.
- The correct port **inside the container**.
- Environment variables, secrets/credentials, and TLS configuration if needed.

Similarly, a database container starting in the right order but missing a secret file or hitting volume permission errors can still fail during application initialization.

### 7.4. Dependency Cycles and Profiles

The dependency graph needs a valid ordering. If `api` needs `worker` to start first and `worker` needs `api` to start first, that is a **dependency cycle**, which cannot be solved by changing conditions.

When using `profiles`, a dependency might not be activated in the effective configuration of an invocation. Check profile and service combinations; do not assume every service in YAML will run. In supporting Compose versions, long syntax offers `required: false` to indicate an **optional** dependency and warn when absent; do not use this option to mask the absence of a service actually needed by business logic.

### 7.5. Is Editing Compose and Running `restart` Enough?

Do not assume `docker compose restart` applies changes to `depends_on`, healthchecks, environment variables, or mounts. Restart typically restarts **existing containers with their old configuration**. After modifying `compose.yaml`, use `docker compose up -d` so Compose reconciles and recreates containers when needed. In the lab, `down` followed by `up -d` lets you observe the full startup graph from a clean state.

## 8. Diagnosing with the `docker compose` CLI

A practical verification sequence:

```bash
# Verify configuration and service names.
docker compose config --quiet
docker compose config --services

# Run the stack, including dependencies.
docker compose up -d
docker compose ps --all

# Compare startup timestamps across services.
docker compose logs --timestamps --tail=100 web
docker compose logs --timestamps --tail=100 probe

# Test real connectivity from the dependent container.
docker compose exec probe wget -q -O /dev/null http://web:80
```

| Observation | Likely Cause | Next Verification Step |
|---|---|---|
| `probe` starts after `web`, first request fails | `service_started` was met, but the web app wasn't ready yet. | Check healthcheck, HTTP listener, retries. |
| `web` running with health `starting` | Process still initializing or awaiting healthcheck. | Compare `sleep 15` against logs and status. |
| `web` unhealthy | HTTP healthcheck has not met criteria. | Check command, internal port, and Nginx logs. |
| `web` healthy yet `probe` fails | Could be wrong URL, network, DNS, permissions, or other business logic. | Check `WEB_URL`, network, dependent logs. |
| `probe` hasn't started with `service_healthy` | Compose is waiting for dependency to be healthy or dependency errored. | Check `ps --all`, `logs web`, and healthcheck. |
| Service crashes right after starting | Runtime error in process despite starting earlier. | Check exit code, logs, and restart policy. |
| Config changed yet restart shows old behavior | Container was not recreated. | Use `up -d` or appropriate recreate command. |

In Compose versions supporting `docker compose up --wait`, `up` can wait for services to reach `running` or `healthy` according to Compose's check criteria before returning. **`--wait` does not create a healthcheck on its own**, and for services without a healthcheck, `running` still does not guarantee business readiness.

To inspect detailed healthcheck status, run `docker inspect` on the **actual container ID**:

```bash
docker compose ps --all
docker compose ps -q web
```

Take the `web` ID from above and run `docker inspect` to view `State.Health`. Avoid hardcoding container names formatted as `project-service-index` because they can vary with project name, service name, or configuration. Avoid printing sensitive information in healthcheck logs.

## 9. Stack Lifecycle and Redis Data

Startup order and persistent storage are **two separate concerns**. With `cache` in the lab, write a key:

```bash
docker compose exec cache redis-cli SET lesson:startup retained
docker compose exec cache redis-cli GET lesson:startup
```

Then:

```bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:startup
```

If Redis persisted data to the `redis_data` named volume via AOF and stopped normally, the key remains intact after containers/networks are recreated. `service_started` does not determine whether data is retained; that is the role of volumes and the application's persistence mechanism.

**Do not use `docker compose down --volumes` to fix a dependency-not-ready error.** The `--volumes` flag can remove project named volumes, wiping test data without changing the semantics of `service_started`.

When stopping the stack to retest, use `docker compose down` or `stop` depending on whether you want to keep containers. In CI environments running multiple projects concurrently, verify the project name and Docker context before removing resources.

## 10. Choosing the Right Condition for Each Situation

Answer in order:

1. **Does the dependent only need to know the dependency started?** If the dependent waits/reconnects on its own or doesn't use the dependency right away, `service_started` may suffice.
2. **Does the dependent need a readiness signal before starting?** Use `service_healthy` with a healthcheck measuring the required capability.
3. **Must a finite task finish executing?** Use `service_completed_successfully` for migration/init jobs that exit 0.
4. **What if the dependency disconnects after starting?** The application still needs retries/reconnects, timeouts, and error handling; changing the condition is not enough.
5. **Are you running time-bounded CI tests?** Set wait timeouts, collect `logs`/health statuses on failure, and clean up even when tests fail.
6. **Can the services reach each other?** Check DNS/networks, container ports, and secrets; the dependency graph does not build these elements automatically.

A real stack can combine multiple conditions—for example, the DB must be healthy, migrations must complete, while the frontend only needs the API to have started. Do not apply `service_started` to every dependency just because short syntax is easy to write.

## 11. Self-Check Practice Exercises

**Exercise 1 — Reading conditions.** With `probe.depends_on.web.condition: service_started`, which event does Compose wait for? If `web` has a healthcheck, does `service_started` automatically wait for healthy?

**Exercise 2 — Reproducing a race.** Why can `web` be running while the shell is executing `sleep 15`, yet `probe` hits connection refused on HTTP? Is Compose ordering things incorrectly here?

**Exercise 3 — Comparing `service_healthy`.** Change the condition to `service_healthy`, run `down`/`up -d`, and inspect logs with timestamps. Which event causes Compose to start `probe`?

**Exercise 4 — Meaningful healthchecks.** If a healthcheck simply runs `exit 0`, why can Compose report healthy even when the API cannot connect to the database? What would be better to check?

**Exercise 5 — After startup.** When cache/DB restarts while a worker is running, does `service_started` automatically fix broken connections? Describe the retries, timeouts, and reconnects needed in the client.

**Exercise 6 — Matching the three conditions.** Choose `service_started`, `service_healthy`, or `service_completed_successfully` for: (a) ordering only, (b) waiting for DB healthcheck results, (c) migration exited with code 0.

**Exercise 7 — Networking.** Do two containers with `depends_on` on two separate networks automatically resolve each other's names? Why does `probe` in the lab use `web:80` instead of host port 8093?

**Exercise 8 — Runtime variables.** Why does the command in `compose.yaml` use `"$${WEB_URL}"` instead of `"${WEB_URL}"` so the container shell reads the variable from `environment`?

**Exercise 9 — Persistent data.** After `down` and `up -d`, why can the Redis key still exist? Why is `down --volumes` not a fix for readiness?

**Exercise 10 — CI integration.** A pipeline runs `up -d` then tests the API and fails intermittently. Design a way to wait for readiness, set a timeout, save logs on failure, and clean up even if tests fail.

### Lab Cleanup

Inside the active Compose directory:

```bash
docker compose down
```

By default, this command removes containers/networks managed by Compose while keeping the Redis named volume. If you do not want to delete test data yet, do not add `--volumes`.

## 12. Key Takeaways

- **Short-form `depends_on` corresponds to `condition: service_started`**: Compose starts the dependency before the dependent, **without guaranteeing the app is ready**.
- **Container running differs from application healthy**. `service_healthy` with an appropriate healthcheck reduces startup races, yet does not guarantee business functionality stays healthy forever.
- **`service_completed_successfully`** fits finite jobs such as migrations that finish with exit code 0.
- **`depends_on` does not replace networks, secrets, volumes, or retries**. Applications must handle dependencies losing connectivity after startup.
- **Inspect logs, healthchecks, ports, and real connections** before choosing a fix; never hardcode IPs or delete data to mask startup errors.
