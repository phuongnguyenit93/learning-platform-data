# `depends_on`, `healthcheck`, and the Difference Between Startup Order and Service Readiness

In the **Running Multi-Container Applications with Docker Compose** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. When an application consists of an API, database, cache, and worker, containers typically have dependencies on one another. Docker Compose can orchestrate startup order, while healthchecks allow observing each service's readiness state.

Creating a container or starting its process does not mean the service inside is ready to accept requests. A database may still be running recovery, applying migrations, or initializing schemas; an API may still be loading configuration and opening connection pools. If the application starts immediately while its dependency is merely running, initial connections can fail.

Compose provides `depends_on` to express dependency relationships and `healthcheck` to test service health. You must understand precisely which condition Compose waits for, because startup order, `running` state, and `healthy` state are distinct concepts.

## 1. Distinguishing Created, Running, Healthy, and Ready

A container can pass through multiple states:

- **Created:** the container exists, but its main process has not started.
- **Running:** the main process is executing. This state does not prove the application has finished initializing.
- **Healthy:** the configured healthcheck has succeeded for the specified number of times and intervals.
- **Unhealthy:** the healthcheck has failed enough consecutive times per configuration.
- **Exited:** the main process has terminated; it may have succeeded or failed depending on the exit code.

Readiness is an application-level concept: whether a service can currently accept the type of requests it needs to handle. A good healthcheck tests a condition close to the readiness required by dependent services, rather than merely confirming the container has a running process.

For example, a database may already have opened its TCP port while still replaying WAL logs or before finishing database/schema creation. A bare TCP probe could report success too early. Conversely, an overly deep healthcheck that depends on unrelated external systems can mark a service unhealthy even when it can still serve valid requests.

| State / Concept | Meaning | Sufficient for Other Services to Start Using It? |
| --- | --- | --- |
| Created | Container exists | No |
| Running | Main process is executing | Not necessarily |
| Healthy | Current healthcheck succeeded | Possibly, if the probe checks the right condition |
| Ready | Application confirms it can serve | This is the desired condition |
| Unhealthy | Healthcheck failed per policy | Requires investigation; process may still be running |
| Exited | Main process terminated | No, unless it is a job designed to run to completion |

A healthcheck is solely a check signal defined by the operator. Compose cannot automatically know what constitutes business readiness if the probe does not test it.

## 2. Short-Form `depends_on` Only Defines Startup Order

Short syntax:

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

When running Compose, `db` is started before `api`. When stopping the stack, Compose stops dependent services first and then stops their dependencies in reverse order.

However, short form only guarantees startup order. Compose does not wait for the database to finish recovery, accept application connections, or become healthy. Once the `db` container has been started, Compose can proceed to start `api` even if PostgreSQL is not yet ready for queries.

~~~mermaid
sequenceDiagram
    participant C as Docker Compose
    participant DB as Database Container
    participant API as API Container
    C->>DB: Create and start
    DB-->>C: Process running
    C->>API: Create and start
    API->>DB: Connect
    DB-->>API: May not be ready yet
    Note over DB,API: Short-form depends_on does not wait for readiness
~~~

Short form is useful for expressing relationships and start/stop ordering, yet applications still need to handle an unready dependency. Do not treat short-form `depends_on` as a readiness gate.

## 3. Long-Form `depends_on` and Dependency Conditions

Compose supports long syntax to specify the exact dependency state to wait for:

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
~~~

Common conditions:

| Condition | What Does Compose Wait For? | Suitable Use Case |
| --- | --- | --- |
| `service_started` | Dependency has been started | Basic ordering relationship |
| `service_healthy` | Dependency has a healthcheck and reached `healthy` | API requiring a database or another service to be ready |
| `service_completed_successfully` | Dependency exited with exit code `0` | Migrations, seeds, or data-preparation jobs |

If `condition` is omitted in long syntax, the default behavior corresponds to `service_started`.

### `service_started`

Compose waits only until the dependency container is started. This behaves like short syntax and does not check readiness.

### `service_healthy`

Compose waits for the dependency's healthcheck to pass before starting the dependent service. The dependency must have a healthcheck defined in its Dockerfile image or Compose service config.

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
~~~

In this example, Compose waits for `db`'s healthcheck to succeed before starting `api`. If the database fails to become healthy within the allowed checks, startup of the dependency chain can fail instead of launching `api` as though the database were ready.

### `service_completed_successfully`

This condition suits one-off services that run and exit cleanly, such as database migrations:

~~~yaml
services:
  migrate:
    image: orders-api:1.0
    command: ["./app", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  api:
    image: orders-api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
~~~

This flow means:

1. Database starts and reaches `healthy`.
2. `migrate` service executes the migration command.
3. Compose waits for `migrate` to exit with code `0`.
4. Only then is `api` started.

If `migrate` exits with a non-zero code, Compose does not treat the dependency as completed successfully and will not start `api` based on that state. Migrations must be designed to be idempotent or use locking to prevent unintended concurrent runs.

## 4. What Does `healthcheck` Inspect?

A healthcheck is a command or program run periodically inside the container. Docker records the command's result in the container's health state.

A healthcheck typically includes these fields:

| Field | Meaning |
| --- | --- |
| `test` | Check command; can use `CMD`, `CMD-SHELL`, or `NONE` |
| `interval` | Duration between checks |
| `timeout` | Maximum time allowed for a single check |
| `retries` | Consecutive failures before transitioning to `unhealthy` |
| `start_period` | Initial startup window during which failures follow grace-period rules |

Choose values based on the service's actual startup time. Too short an `interval` creates unnecessary load; too short a `timeout` causes false failures under load; too short a `start_period` can mark an application `unhealthy` before initialization finishes.

### Healthcheck Exit Codes

For standard healthcheck commands:

- Exit code `0`: check succeeded; container is marked `healthy`.
- Exit code `1`: check failed.
- Exit code `2`: reserved status; should not be returned by normal healthchecks.

The command must terminate quickly and return an accurate exit code. A healthcheck script can probe TCP, an HTTP endpoint, or a database query, while avoiding printing credentials or sensitive data to logs.

## 5. `CMD` vs. `CMD-SHELL` in Healthchecks

Compose supports list syntax for healthchecks:

~~~yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
~~~

`CMD` executes the program directly without invoking a shell. This works cleanly when the command and arguments are fixed.

`CMD-SHELL` runs the command through the container's default shell:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
~~~

`CMD-SHELL` is useful when shell expansion, pipelines, or conditionals are needed. However, a shell must exist inside the image. Minimal images may lack `/bin/sh` or tools like `curl`, `wget`, and `nc`. Never write a healthcheck relying on tools that are not installed.

You can disable a healthcheck inherited from an image with an appropriate disable setting, but only do so after understanding the impact on dependent services.

## 6. Designing a Healthcheck for PostgreSQL

PostgreSQL provides `pg_isready` to test whether the server is accepting connections. Example:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: local-lab-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
~~~

`pg_isready` verifies that the server accepts connections, but does not replace checking user credentials or verifying application schema state. Depending on the situation, an application may also need a lightweight query using real credentials.

Never store production passwords in committed Compose files. The example above illustrates a lab setup only; production should use a proper secret mechanism.

### Business-Readiness Healthchecks

If the API requires tables already created by migrations, the probe can run a lightweight check or use an application readiness endpoint. Separate liveness and readiness endpoints in application design:

- Liveness answers whether the process is still alive.
- Readiness answers whether the service can accept traffic.

Docker Compose tracks only a single health state per container and does not provide two independent probes like Kubernetes. You can design a health endpoint matching Compose's model while staying clear on what that probe represents.

## 7. Designing a Healthcheck for an HTTP Service

If the application exposes a readiness endpoint, the healthcheck can call it:

~~~yaml
services:
  api:
    image: orders-api:1.0
    healthcheck:
      test: ["CMD", "./app", "healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
~~~

This command assumes the image includes a `./app` binary with a `healthcheck` subcommand. The probe should check conditions required to serve requests, not merely whether the process exists.

If the image lacks an HTTP client tool, you can:

- Use a small utility already present in the image to call the endpoint.
- Bundle a tiny probe binary into the image.
- Use a healthcheck script tested alongside the application.
- Provide a dedicated health subcommand built into the application itself.

Do not install a large suite of tools just for healthchecks if a smaller option exists. Also avoid probes that hit heavy endpoints or create new data on every check.

## 8. Healthcheck Does Not Automatically Restart Unhealthy Containers

This is an easy point to misunderstand: Docker records `healthy`/`unhealthy` status, yet a failing healthcheck does not automatically stop or restart the container.

Restart policies such as `always`, `unless-stopped`, or `on-failure` govern container lifecycle when the main process exits. If the process stays alive while the healthcheck fails, the container can remain `running` (`unhealthy`) indefinitely.

| Mechanism | Reaction |
| --- | --- |
| Healthcheck | Records `healthy`/`unhealthy` status |
| Restart policy | Acts when the container process exits per policy |
| `depends_on` `condition: service_healthy` | Uses health status to gate startup of dependent services |
| Orchestrator/controller | May trigger recovery actions based on health/readiness per its own mechanisms |

Compose is not an automated orchestrator replacing Kubernetes. It does not continuously restart dependent services just because a dependency turns `unhealthy` after the stack is already running.

To recover when a dependency drops, applications should retry, reconnect, and handle transient failures. External monitoring or automation can alert or coordinate actions, but do not rely on a standalone healthcheck as full self-healing.

## 9. `depends_on` Does Not Replace Application Retries

Even when Compose waits for a dependency to report `healthy` at startup, the dependency can still lose connectivity later due to restarts, network interruptions, failovers, or maintenance.

Therefore, applications must:

- Retry connections when dependencies are unavailable.
- Use exponential backoff and jitter so multiple instances do not retry in lockstep.
- Cap retry duration or apply an appropriate circuit breaker policy.
- Rebuild connection pools when the database reconnects.
- Handle transient request errors without blindly re-executing non-idempotent operations.
- Expose readiness so traffic stops arriving when an essential dependency is down.
- Log with context while never exposing credentials.

Example pseudocode:

~~~text
attempt = 0
while connection_failed:
    delay = min(base_delay * 2^attempt, max_delay) + random_jitter
    wait(delay)
    attempt = attempt + 1
    try_connect_again()
~~~

Retries help applications withstand race conditions and transient failures. `depends_on` only coordinates initial startup within the scope Compose knows about dependencies.

## 10. Startup Order and Shutdown Order

Compose uses `depends_on` relationships to determine dependency startup order. When stopping or removing a project, dependent services are typically stopped before the dependencies they rely on.

Example:

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

Start order: `db` before `api`. Stop order: `api` before `db`. This gives the application a chance to stop sending queries before the database shuts down.

However, stop ordering does not replace graceful shutdown inside the application. The API must handle `SIGTERM`, stop accepting new requests, finish in-flight requests within a bounded time, close connection pools, and exit cleanly. The database also needs sufficient time to flush and close files.

Compose lets you configure `stop_grace_period` per service. If a process has not exited before the deadline, Docker may send `SIGKILL`. Choose durations matching your application's shutdown behavior.

## 11. Complete Example: Database, Migration, and API

The example below defines three services: PostgreSQL, a migration job, and an API. The API starts only after the database is healthy and the migration completes successfully.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: local-lab-password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
    stop_grace_period: 1m

  migrate:
    image: orders-api:1.0
    command: ["./app", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  api:
    image: orders-api:1.0
    command: ["./app", "serve"]
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    healthcheck:
      test: ["CMD", "./app", "healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
    restart: unless-stopped

volumes:
  pgdata:
~~~

Assumptions in this example:

- Image `orders-api:1.0` provides `./app` with `migrate`, `serve`, and `healthcheck` subcommands.
- The PostgreSQL image includes `pg_isready`.
- The password is a lab placeholder; production must use secrets.
- The migration exits with code `0` on success and non-zero on failure.
- The API implements connection retries and graceful shutdown.

Launch:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 db migrate api
~~~

You can instruct Compose to wait until services are running or healthy:

~~~bash
docker compose up -d --wait --wait-timeout 120
~~~

Depending on the Docker Compose version, `--wait` support and status display can vary. This flag is useful in CI/CD, though it does not replace solid healthchecks and application-level retries.

## 12. Healthchecks in Dockerfiles vs. Compose

A Dockerfile can define a default healthcheck for the image:

~~~dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
~~~

Compose can override an image's inherited healthcheck:

~~~yaml
services:
  web:
    image: custom-nginx:1.0
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1/"]
      interval: 10s
      timeout: 2s
      retries: 5
~~~

To disable an inherited healthcheck:

~~~yaml
services:
  web:
    image: custom-nginx:1.0
    healthcheck:
      disable: true
~~~

Disable it only when health status is not needed or an alternative observability mechanism exists. If another service relies on `condition: service_healthy`, disabling the healthcheck prevents that dependency condition from being satisfied as expected.

## 13. Observing Health Status and Investigating Failures

Check service status:

~~~bash
docker compose ps
~~~

Inspect container health details:

~~~bash
docker inspect orders-db --format '{{json .State.Health}}'
~~~

View service logs:

~~~bash
docker compose logs --tail=200 db
docker compose logs --tail=200 api
~~~

Docker stores history for several recent healthcheck runs inside the health state, including exit codes and output. Inspect that output to see whether a probe failed due to DNS, connection refused, authentication, timeout, or an application error code.

Diagnostic questions:

1. Is the container currently running?
2. Is a healthcheck declared, and can it execute the required binary?
3. Does the probe run in the expected network namespace with the right hostname/port?
4. Is the service still inside `start_period`?
5. Are `timeout` and `retries` appropriate for startup duration?
6. Does the probe check real readiness or merely process existence?
7. Do application logs show config, migration, or dependency connection errors?
8. Does the application retry if a dependency drops after startup?

### Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API starts before DB is ready | Short-form `depends_on` only guarantees startup order | Use `service_healthy` and a healthcheck |
| DB running yet API cannot connect | DB process started but is not yet accepting queries | Check healthcheck and readiness |
| Healthcheck always unhealthy | Missing `curl`/`wget`/`pg_isready` or wrong command | Verify tools in image and test the probe manually |
| DB healthy yet API still errors | Probe checks server only, not required schema/credentials | Build a suitable readiness check and retry in app |
| Migration failed yet API still started | Missing `service_completed_successfully` or migration returned wrong exit code | Gate dependency and return accurate exit codes |
| Container unhealthy yet does not restart | Healthcheck does not auto-restart processes | Use app recovery/monitoring or an appropriate orchestrator |
| Compose waits too long | Slow startup, bad probe, or poorly tuned retries/timeout | Inspect health logs; tune `start_period` and `timeout` |
| Healthcheck adds high load | Probe runs too frequently or triggers heavy queries | Use a lightweight endpoint and raise `interval` |

## 14. Limitations of `depends_on` and `healthcheck`

`depends_on` orchestrates only dependencies declared within the same Compose application. It does not manage external dependencies such as managed databases, third-party APIs, or external message brokers. For external dependencies, the application must implement its own retry and readiness checks.

A healthcheck is also not complete monitoring. It runs inside the container and tests a simple condition. A service may report `healthy` to its probe while failing a business flow; conversely, a probe might turn `unhealthy` due to an optional secondary dependency.

Avoid creating dependency cycles—for instance, `api` depending on `db` while `db` requires `api` to become healthy. Dependency graphs should be directed and acyclic so startup order is well defined.

If multiple replicas run migrations, ensure there is only one migration coordinator or a migration tool with locking. `depends_on` is not a distributed lock and will not prevent another pipeline from running migrations concurrently.

Compose does not replace a production orchestrator when multi-node scheduling, self-healing, rolling updates, separate readiness/liveness probes, autoscaling, or advanced orchestration policies are required.

## 15. Startup Dependency Design Checklist

| Question | What to Confirm |
| --- | --- |
| Which dependency must start first? | Declare `depends_on` on the right service |
| Is startup order enough, or must it wait for readiness? | Choose `service_started` or `service_healthy` |
| Does the dependency have a healthcheck? | Probe must execute cleanly inside the image |
| Does the probe verify what clients actually need? | Prefer real readiness, not just process presence |
| Can startup take a long time? | Tune `start_period`, `interval`, `timeout`, and `retries` |
| Is there a one-off migration/seed job? | Use `service_completed_successfully` |
| Does migration signal failure via exit code? | Block API startup if migration fails |
| Does the application retry? | Handle slow dependencies or post-startup disconnects |
| Is shutdown graceful? | Handle `SIGTERM` and configure `stop_grace_period` |
| Are health and logs observed? | Check `compose ps`, `inspect`, and `logs` |
| Are there dependencies outside Compose? | Handle readiness and retries in application code |
| Can multiple replicas/jobs run concurrently? | Design locking or a migration coordinator |

## Common Misconceptions

**"Short `depends_on` guarantees the database is ready."** Short syntax only ensures the dependency starts first. To wait for health, use `condition: service_healthy` and define a healthcheck.

**"A running container means the application is ready."** The process may still be recovering, migrating, or loading data. `running` and `healthy` are separate states.

**"A failed healthcheck will automatically restart the container."** Docker records `unhealthy` but does not restart the process solely because a healthcheck failed. Restart policies primarily react when the process exits.

**"`service_healthy` guarantees all business queries will succeed."** A healthcheck only tests whatever condition is written in the probe. Probes must align closely enough with the readiness dependent services need.

**"`depends_on` handles all connection errors across the entire lifecycle."** Compose orchestrates startup. Applications still need retry/reconnect logic if dependencies drop later.

**"Migrations can safely run concurrently because Compose has `depends_on`."** `depends_on` provides no distributed locking. Migrations require concurrency safeguards and proper error handling.

**"`docker compose up --wait` replaces healthchecks."** `--wait` can only wait on states Compose can observe. To know a service is healthy, a proper healthcheck is required.

## Conclusion

`depends_on` expresses relationships between services and the order in which Compose starts or stops them. Short form waits only until the dependency starts; long form can wait for `service_healthy` or `service_completed_successfully`. `healthcheck` runs a test command inside a container and updates its `healthy`/`unhealthy` status, without automatically restarting the container when the probe fails.

For reliable stack startup, decide which condition each dependency requires, write healthchecks that meaningfully verify readiness, use migration jobs with `service_completed_successfully` when appropriate, and tune startup timeouts. Applications must still retry and reconnect because dependencies can drop after the stack is running. Combining Compose orchestration, healthchecks, graceful shutdown, and application-level resilience cleanly separates startup ordering from readiness to serve.
