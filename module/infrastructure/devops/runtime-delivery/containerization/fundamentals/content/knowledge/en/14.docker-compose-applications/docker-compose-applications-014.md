# Viewing Logs, Executing Commands, and Updating a Single Service in a Stack

When an application runs with Docker Compose, each service can manage one or more containers. Operators need to identify which service is failing, read logs at the right scope, execute diagnostic commands inside containers, and update a single component without unnecessarily disrupting the rest of the stack.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners practice managing container lifecycles, runtime configuration, networking, and storage. This lesson focuses on three routine operational tasks in Compose: inspecting logs, executing commands in containers, and deploying updates to a single service within a stack.

## 1. Distinguishing Project, Service, and Container in Operations

Compose uses three related yet distinct concepts:

| Concept | Operational Meaning | Example |
|---|---|---|
| Project | Resource group for one Compose deployment | `payments-prod` |
| Service | Component declaration in the Compose file | `api`, `worker`, `db` |
| Container | Specific instance created by Docker Engine from a service | `payments-prod-api-1` |

A service can have multiple container instances when scaled. Consequently, "viewing API service logs" causes Compose to aggregate logs from all containers belonging to that service. When investigating a specific replica, you must identify the corresponding container.

Commands in this lesson assume you are in the directory containing the Compose file. If the file has a different name or path, pass `-f` to specify the file and `-p` to select the right project:

~~~bash
docker compose -f deploy/compose.yaml -p payments-prod ps
~~~

The project name must stay consistent across commands. Forgetting `-p` or running from a different directory can cause Compose to pick a different project name and target the wrong set of resources.

## 2. Checking Stack Status Before Reading Logs

Start with overall status:

~~~bash
docker compose ps
~~~

This lists containers in the project, their service names, status, published ports, and health status if configured. To include stopped containers:

~~~bash
docker compose ps --all
~~~

Common statuses:

- `Up` or `running`: the container process is executing.
- `Exited`: the main process has terminated; check the exit code and logs.
- `Restarting`: the container is repeating a restart cycle.
- `healthy`: the health check is passing.
- `unhealthy`: the health check has failed past the configured threshold.
- `starting`: the health check is in its initial startup phase.

A container in `running` state is not necessarily ready to serve. Check health checks, logs, and dependency connectivity. Conversely, a failing health check does not automatically cause Docker to restart the container.

To see the service names recognized by Compose:

~~~bash
docker compose config --services
~~~

This is useful for confirming exact service names before running commands such as `logs`, `exec`, or `up`.

## 3. Viewing Logs for the Entire Project or a Single Service

View logs for all services:

~~~bash
docker compose logs
~~~

View logs for only the API:

~~~bash
docker compose logs api
~~~

Follow new logs in real time:

~~~bash
docker compose logs --follow api
~~~

You can use `-f` as shorthand for `--follow`. Press Ctrl+C to stop following; this terminates only the terminal log viewer, not the container.

When a stack has many services, filter logs by service to reduce noise:

~~~bash
docker compose logs -f api worker
~~~

This follows logs for the two specified services. When inspecting database logs over a slice of history, select the service and limit lines:

~~~bash
docker compose logs --tail=100 db
~~~

## 4. Filtering Logs by Time and Formatting

Compose provides several useful options during investigations:

| Option | Effect |
|---|---|
| `--tail=100` | Fetch only the last 100 lines per container |
| `--since=10m` | Fetch logs starting from 10 minutes ago |
| `--since=2026-12-01T08:00:00` | Fetch logs from the specified timestamp |
| `--until=2026-12-01T08:30:00` | Limit logs up to the specified timestamp |
| `--timestamps` | Prepend timestamps to each line |
| `--no-color` | Strip ANSI colors for saving or processing output |
| `--follow` | Continue streaming new log lines |

Example fetching API logs from the last 15 minutes:

~~~bash
docker compose logs --since=15m --tail=200 --timestamps api
~~~

Follow uncolored logs for API and worker:

~~~bash
docker compose logs --follow --no-color --timestamps api worker
~~~

If logs are shipped by external collectors, timestamps may come from the application, the Docker logging driver, or the collector. Standardize timezones and synchronize clocks across hosts to correlate events accurately.

## 5. Inspecting Logs for a Specific Replica

When a service is scaled, service logs merge output from multiple containers. First list the containers:

~~~bash
docker compose ps api
~~~

To retrieve container names for a service:

~~~bash
docker compose ps --all --format json api
~~~

JSON format works well in scripts, though exact fields vary by Compose version. You can take a container name shown by `docker compose ps` and call Docker directly:

~~~bash
docker logs --since=10m --tail=100 payments-prod-api-2
docker logs --follow payments-prod-api-2
~~~

`payments-prod-api-2` is an example; substitute the real container name. `docker logs` targets a single container, whereas `docker compose logs api` targets the service.

On Compose versions supporting `--index`, you can select an instance by ordinal index:

~~~bash
docker compose logs --index 2 api
~~~

An index applies only to the service's container list at query time. When containers are recreated or scaled, do not treat the index as a durable identifier. When recording investigation evidence, capture the container ID or container name alongside the timestamp.

## 6. Where Logs Come From and Why Logs Can Be Missing

`docker compose logs` reads logs stored by Docker Engine for containers via the logging driver. It primarily shows data written by the application to `stdout` and `stderr`.

If an application writes logs to an internal file such as `/var/log/app.log`, those lines will not appear in `docker compose logs`. In that situation:

- Configure the application to log to `stdout`/`stderr` per container best practices.
- Run a log agent/collector reading the file if file-based logging is required.
- Check Docker's logging driver and log retention limits.

Some logging drivers do not support retrieval via `docker logs` in the same way. Behavior depends on the driver and daemon configuration. If logs are missing, verify that the application writes to `stdout`/`stderr`, check the active logging driver, and inspect log collection pipelines.

Do not assume Docker retains logs indefinitely. Logging drivers may rotate logs or ship them to external backends. Configure rotation and retention to avoid filling disks while retaining enough history for investigations.

## 7. Executing Commands Inside a Running Container with `exec`

`docker compose exec` starts a new process inside an active container of a service:

~~~bash
docker compose exec api sh
~~~

If the image includes Bash:

~~~bash
docker compose exec api bash
~~~

This opens a shell inside the API container. Exit the shell with `exit`; the container's main process continues running.

You can run a command directly without opening an interactive shell:

~~~bash
docker compose exec api printenv APP_ENV
docker compose exec api id
docker compose exec api pwd
~~~

Example verifying internal DNS resolution if the image includes the tool:

~~~bash
docker compose exec api getent hosts db
~~~

The service name `db` must exist on a shared network. If the image lacks `getent`, `curl`, `psql`, or a shell, attach a dedicated diagnostic container to the same network rather than installing extra tools into production images arbitrarily.

## 8. Useful Options for `compose exec`

| Option | Meaning |
|---|---|
| `-i`, `--interactive` | Keep stdin open; typically enabled by default |
| `-t`, `--tty` | Allocate a pseudo-TTY; typically enabled by default |
| `-T`, `--no-TTY` | Disable pseudo-TTY, suitable for scripts/CI |
| `-u`, `--user` | Run command as the specified UID/GID or user |
| `-w`, `--workdir` | Choose working directory |
| `-e`, `--env` | Add environment variables for the exec'd process |
| `--index` | Target a specific container instance when a service has multiple replicas |

Example running a command without allocating a TTY:

~~~bash
docker compose exec -T api ./bin/check-config
~~~

This fits pipelines or piped output. Leaving default TTY enabled in CI can inject control sequences or alter stdin handling unexpectedly.

Run a command as the application user:

~~~bash
docker compose exec --user 10001:10001 api id
~~~

Select a working directory:

~~~bash
docker compose exec --workdir /app api ls -la
~~~

Run a command with a temporary variable scoped only to the exec'd process:

~~~bash
docker compose exec -e LOG_LEVEL=debug api ./bin/diagnose
~~~

The variable is passed only to the new command; it does not alter the main process's environment or update long-lived container settings.

## 9. How `exec` Differs from `run`

Both `exec` and `run` execute commands associated with a service, yet they have different lifecycles:

| Criterion | `docker compose exec` | `docker compose run` |
|---|---|---|
| Target | Currently running container of the service | Creates a new one-off container from service config |
| New container | No | Yes |
| Typical use | Debugging, inspection, admin commands inside live instance | Migrations, imports/exports, one-off tasks |
| When command finishes | Service container stays running | One-off container exits; auto-removed with `--rm` |
| Ports | Shares network/ports of the existing container | Does not publish service ports by default; `--service-ports` available |

Example running a migration inside the existing API container:

~~~bash
docker compose exec api ./bin/migrate
~~~

Running a migration in a one-off container:

~~~bash
docker compose run --rm --no-deps api ./bin/migrate
~~~

`run` creates a fresh container using the service's configuration while overriding the command with the specified command. `--no-deps` prevents Compose from starting the service's dependencies automatically. If the migration requires the database, verify the database is already ready beforehand.

With `docker compose run`, ports declared on the service are not published to the host by default. Pass `--service-ports` only if publishing those ports is genuinely needed:

~~~bash
docker compose run --rm --service-ports api ./bin/dev-server
~~~

Never use `run` to apply persistent configuration changes to a service. One-off commands suit bounded tasks; service updates require the service update workflow.

## 10. Choosing the Right Command for Each Task

| Task | Suitable Command |
|---|---|
| Follow API logs | `docker compose logs -f api` |
| View recent database logs | `docker compose logs --since=10m --tail=200 db` |
| Open a shell in running API | `docker compose exec api sh` |
| Check env of a new process | `docker compose exec api printenv APP_ENV` |
| Run a one-off migration | `docker compose run --rm --no-deps api ./bin/migrate` |
| Rebuild API image | `docker compose build api` |
| Pull new API image | `docker compose pull api` |
| Update only API | `docker compose up -d --no-deps api` |
| Update API and rebuild image | `docker compose up -d --no-deps --build api` |
| Restart current API process | `docker compose restart api` |

Choosing the right command prevents inadvertently spawning new containers when you only intended to inspect state or run diagnostics.

## 11. Updating a Single Service in a Stack

Suppose a project has these services:

~~~yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "8080:80"
    depends_on:
      - api

  api:
    image: registry.example.com/team/payments-api:1.4.0
    environment:
      APP_ENV: production
    depends_on:
      - db

  worker:
    image: registry.example.com/team/payments-worker:1.4.0
    depends_on:
      - db

  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

If only the API needs an update, there is no reason to recreate `proxy`, `worker`, and `db`. Compose allows scoping `up` to a target service.

### 11.1. Rebuilding a Service's Image

When the API's source code or Dockerfile changes:

~~~bash
docker compose build api
docker compose up -d --no-deps api
~~~

The first command builds the image for `api`. The second applies the new image by recreating the API container if needed. `--no-deps` prevents Compose from starting or updating `api`'s declared dependencies during this operation.

These can be combined:

~~~bash
docker compose up -d --no-deps --build api
~~~

This is convenient in development or when pipelines build on the deployment host. In production, teams often build and scan images in CI, push them to a registry, and deploy by digest so artifacts are unambiguously pinned.

### 11.2. Pulling a New Image from a Registry

If the image was built and pushed in CI:

~~~bash
docker compose pull api
docker compose up -d --no-deps api
~~~

`pull` downloads the declared image for `api`. `up` recreates the container to use the new image. If using mutable tags like `latest`, record the actual digest for traceability. For controlled releases, prefer immutable digest references.

Example referencing an image by digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/payments-api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Replace the placeholder string with the real digest from the registry. Never fabricate digests or rely solely on mutable tags to prove artifact immutability.

### 11.3. Updating Runtime Configuration of a Single Service

When modifying `environment`, mounts, `healthcheck`, or service settings in the Compose file, run:

~~~bash
docker compose up -d --no-deps api
~~~

Compose compares the current configuration against the existing container and recreates `api` when needed to apply changes. `docker compose restart api` only restarts the existing container and does not apply new environment variables or mount definitions from the Compose file.

If the change is strictly to the contents of a mounted file and the application supports live reload, recreation might not be necessary. Verify mount semantics and the application's reload behavior first.

## 12. Role and Limits of `--no-deps`

The `--no-deps` flag tells Compose not to automatically start or manage dependent services when acting on the target service. It is useful when:

- The database and dependencies are already running stably.
- You only want to deploy the API.
- You want to prevent Compose from modifying other services in the stack.
- Operational steps have already verified dependency readiness.

Example:

~~~bash
docker compose up -d --no-deps api
~~~

This flag does not verify that dependencies are healthy, nor does it keep the API from needing dependencies at startup. Before using it, confirm:

- Dependencies already exist and are running.
- Health checks or connectivity probes report ready.
- The API changes are compatible with the current database/schema version.
- No simultaneous updates to dependency networks, secrets, or volumes are needed.

If the change requires a database migration, plan the migration separately. Never assume `--no-deps` runs migrations or guarantees schema compatibility.

## 13. Updating a Service with Multiple Replicas

If a service is scaled:

~~~bash
docker compose up -d --scale api=3
~~~

When updating the image or configuration, Compose can recreate the service's containers to match desired state. However, Compose on a single Engine provides no cluster control plane or rolling-update/high-availability guarantees like a multi-node orchestrator.

Before updating a multi-replica service:

- Verify the application is stateless or stores state in a shared backend.
- Ensure a suitable reverse proxy/load balancer distributes requests.
- Ensure health checks reflect real readiness to serve.
- Ensure enough host capacity exists to create replacement containers.
- Verify connection draining, session handling, and shutdown timing.
- Understand behavior when one or more replicas recreate concurrently.

Never assign the same fixed host port across multiple replicas. Typically only a proxy publishes host ports; internal APIs communicate over the Compose network.

## 14. Post-Update Verification

Do not conclude a deployment succeeded merely because `up` exited with `0`. Check status and logs:

~~~bash
docker compose ps api
docker compose logs --since=5m --tail=200 api
~~~

Inspect image and container creation timestamp:

~~~bash
docker compose ps --format json api
docker inspect --format '{{.Image}} {{.Created}} {{.State.Status}}' payments-prod-api-1
~~~

Replace the container name with the actual name. Confirm the container uses the expected image and status.

Check health:

~~~bash
docker inspect --format '{{json .State.Health}}' payments-prod-api-1
~~~

If the image declares no healthcheck, the health field may be absent. Use a dedicated endpoint or smoke test in that case.

Verify the application through the proxy-published endpoint:

~~~bash
curl --fail --show-error http://localhost:8080/health
~~~

The path and port are examples; use your real endpoint. Beyond a health endpoint, run a smoke test covering a critical business flow and confirm the API communicates with the database, cache, or broker.

Points to confirm:

1. New containers run the expected image/version/digest.
2. Environment, mounts, and secret references are applied.
3. Health checks report `healthy` or readiness criteria pass.
4. Logs show no startup, migration, or authentication errors.
5. New requests flow through the proxy to the API.
6. Dependencies and non-target services continue operating cleanly.
7. There are no restart loops or abnormal error spikes.

## 15. Rolling Back a Service

If a new image causes issues, revert to the previous image version/digest in the Compose file and run `up` again for the target service:

~~~bash
docker compose up -d --no-deps api
~~~

A rollback workflow should include:

1. Recording the image digest and configuration of the failing release.
2. Identifying the previously verified image version/digest.
3. Updating the image reference in the deployment config.
4. Recreating only the API service.
5. Checking health, logs, and smoke tests.
6. Verifying dependencies and schemas remain compatible with the older release.

If the newer release already ran schema migrations that are not backward-compatible, rolling back the image alone may not suffice. Plan data recovery or backward-compatible migrations. Never delete database volumes to work around an application bug.

## 16. Safely Running Admin and Migration Commands

Commands executed inside containers can modify data or system state. Before running:

- Confirm the exact project and service.
- Confirm whether you are in development, staging, or production.
- Assess whether the command affects databases, queues, files, or secrets.
- Prefer read-only commands when purely investigating.
- Use one-off containers for bounded tasks when appropriate.
- Record output and exit code.

Example running a one-off migration:

~~~bash
docker compose run --rm --no-deps api ./bin/migrate
~~~

If the migration requires a database, confirm the database is ready before running. If migrations must execute exactly once per release, integrate them into a controlled pipeline step and prevent multiple API replicas from running migrations concurrently unless the migration tool handles coordination.

Example read-only verification query:

~~~bash
docker compose exec -T db psql -U app -d payments -c 'SELECT now();'
~~~

This command assumes the database image includes `psql` and credentials are supplied appropriately. Avoid passing passwords directly on command lines whenever possible.

## 17. Troubleshooting When `logs` or `exec` Misbehave

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `docker compose logs api` produces no output | App logs to a file or uses a different logging driver | Check `stdout`/`stderr` and logging driver |
| Service not found | Wrong service name or wrong Compose project/file | `docker compose config --services`; check `-f` and `-p` |
| `exec` reports container is not running | Container has exited or service was not created | `docker compose ps --all`; inspect logs and exit code |
| Cannot open Bash | Minimal image lacks Bash | Use `sh` if present or run a diagnostic container |
| CI script hangs or throws TTY error | Pseudo-TTY enabled in non-interactive environment | Use `docker compose exec -T` |
| `exec` runs yet main app misses new variable | `-e` applies only to the exec'd process | Update service configuration and recreate |
| `up` updates dependencies unexpectedly | Omitted `--no-deps` or dependency config changed | Review plan and target specific service |
| New API starts yet requests fail | Dependency unready, incompatible schema, or wrong config | Check health, logs, smoke test, and dependencies |
| Expected replica container missing | Incorrect scale or project name | Check `docker compose ps`, `docker compose up --scale` |
| Rolled back image still fails | Schema or data already changed | Check migrations and backward compatibility |

When comparing logs across multiple services, add timestamps and use the same time window:

~~~bash
docker compose logs --since=20m --timestamps api db worker
~~~

This helps correlate event ordering across the API, database, and worker. Protect log output because logs may contain tokens, emails, personal data, or other sensitive details.

## 18. Operational Workflow for a Service in a Stack

A practical step-by-step sequence:

1. Confirm the right project, Compose files, and service name.
2. Check stack status with `docker compose ps`.
3. Inspect recent logs of the service and relevant dependencies.
4. Use `exec` to inspect environment or process state if the container is running.
5. Use `run --rm` for one-off tasks needing a separate container.
6. Identify the type of change: source/image, environment, mounts, secrets, or command.
7. Build or pull the new image if required.
8. Update only the target service with `up -d --no-deps <service>` when dependencies need no changes.
9. Verify containers, image, health, logs, and smoke tests.
10. Roll back the service if verification fails, checking data compatibility.

Example command sequence updating an API from a registry image:

~~~bash
docker compose ps
docker compose logs --since=10m --tail=100 api
docker compose pull api
docker compose up -d --no-deps api
docker compose ps api
docker compose logs --since=5m --tail=200 api
~~~

This is an illustrative sequence. In production, follow your release process, verify image digests, coordinate backups/migrations when needed, and monitor post-deploy behavior.

## 19. Key Takeaways

- `docker compose logs` reads logs by project or service; add `--since`, `--tail`, `--timestamps`, and `--follow` during investigations.
- Compose logs primarily capture `stdout`/`stderr` and depend on the logging driver.
- Services can have multiple containers; target a specific replica when investigating deeply.
- `docker compose exec` runs a command inside a running service container.
- `docker compose run --rm` creates a one-off container for migrations or bounded tasks.
- Use `-T` when running `exec` in scripts or CI without a TTY.
- `docker compose restart` does not apply new environment or mount definitions.
- Use `build` or `pull`, followed by `up -d --no-deps <service>`, to update a single service when dependencies do not need changes.
- `--no-deps` does not check dependency health; verify readiness before updating.
- Verify updates via status, image, health, logs, and smoke tests—never rely solely on deployment command exit codes.
- Compose on a single Engine does not guarantee rolling updates or multi-node failover.
- Rollbacks must account for images, configuration, and schema/data compatibility.

By combining `logs`, `exec`, and scoped service updates, operators can diagnose failures faster, run administrative commands with control, and roll out changes focused on a single stack component. Compose supports these operations on the current Engine; multi-node rollouts and failover remain the domain of broader orchestration platforms.
