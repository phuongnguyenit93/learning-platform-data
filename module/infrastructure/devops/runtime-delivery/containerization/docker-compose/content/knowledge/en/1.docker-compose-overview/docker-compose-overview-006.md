# Identifying the Scopes of Development, Testing, and Single-Host Deployment

## 1. Why Distinguish These Three Scopes?

Docker Compose lets you describe a multi-container application in one or more YAML files: which services to run, how they communicate over networks, where data is stored via volumes, environment variables, healthchecks, and dependency order. The same `application + database + supporting services` pattern can appear on a developer's laptop, in a testing pipeline, or on a live server. However, **the operational goals of these three environments are not the same**, so you cannot copy every configuration choice verbatim from one environment to another.

This lesson focuses on the question: **When is Docker Compose appropriate for development, integration testing, and single-host deployment?** You will learn how to define Compose's boundaries of responsibility, choose suitable configurations for each environment, handle dependencies and data, and recognize signs that a multi-host orchestration solution is needed.

Suppose a team builds an inventory API backed by PostgreSQL. Three common needs arise:

- **Development:** developers edit code, run the API and PostgreSQL quickly, inspect logs, and debug on their personal machine.
- **Integration testing:** CI spins up an isolated stack, runs a test suite against a clean database, returns an exit code to the pipeline, and cleans up resources.
- **Single-host deployment:** a VPS or internal server runs the API and PostgreSQL long-term, preserves data across updates, and has monitoring, backups, and a recovery plan.

Compose can describe and operate all three scenarios; what must change are **policies around source code/images, exposed ports, data, secrets, lifecycle, and availability**.

## 2. What Can Docker Compose Manage, and Where Are Its Boundaries?

With `docker compose`, an operator can:

1. Declare `services`: image or build definition, command, environment, ports, healthcheck, restart policy.
2. Declare `networks`: services call each other by **service name** on the same network (e.g., `db:5432`) instead of relying on container IPs that change after recreation.
3. Declare `volumes`: decouple persistent data from the container lifecycle, which is especially critical for databases.
4. Create, observe, update, and tear down a **Compose project** via `up`, `ps`, `logs`, `exec`, `pull`, `down`.
5. Coordinate startup via `depends_on` and `healthcheck`, helping return environments to a reproducible state.

Compose generally operates against **one Docker Engine/context at a time**. It does not turn a single server into a fault-tolerant cluster: if the physical host or VPS fails, all containers on that host can stop together. `restart: unless-stopped` only restarts containers while Docker Engine remains running and the restart policy applies; it does not provision standby hosts, migrate workloads to another host, or guarantee zero data loss.

> **Selection principle:** Compose is a strong fit when managing multiple containers as one application with low operational overhead—especially on developer workstations, ephemeral test environments, and appropriately sized single-host deployments. Multi-host fault tolerance, automatic workload distribution, and automatic failover lie outside Compose's own scope.

## 3. Scope Comparison Table

| Criterion | Development | Integration Testing (CI) | Single-Host Deployment |
| --- | --- | --- | --- |
| Goal | Fast feedback on code edits, easy observation and debugging | Repeatable, isolated, and automated results | Stable service operation, updates, and recoverability |
| Application source | Typically local `build`, bind-mounted source code, hot reload | Built from commit or using CI-built image | Prefer tested, versioned images pinned by tag/digest |
| Lifecycle | Started/stopped per work session | Create → wait for ready → test → clean up | Long-running, with maintenance windows and rollback plans |
| Data | Sample data; kept or reset as needed | Fresh data per run; typically deleted after test | Persistent volumes/data; backed up with tested restores |
| Ports | Can expose debug ports on `127.0.0.1` | Avoid publishing if tests call via service name | Publish only required ports; consider reverse proxy and TLS |
| Secrets | Dedicated dev values, never committed | Ephemeral credentials provisioned by CI | Proper secrets management and strict access permissions |
| Success signal | API runs and dev workflow is convenient | Test exit code and test reports | Health, logs, metrics, stability, and recoverability |
| Host loss | Not a production outage risk | Job can simply be re-run | Single point of failure; risk must be accepted or architecture changed |

A Compose file can share the core service definitions, while keeping **environment-specific overrides** prevents mistakes like accidentally bind-mounting a source directory in production or wiping a real database volume when cleaning up tests.

## 4. Base Model and Splitting Configurations

Use a base `compose.yaml`, then layer `compose.dev.yaml`, `compose.test.yaml`, or `compose.prod.yaml` depending on context. These filenames are illustrative conventions; when using multiple files, pass them in order with `-f`. Later definitions supplement or override earlier ones according to Compose merge rules.

```mermaid
flowchart TB
    Base["compose.yaml<br/>app, db, network, volume, healthcheck"]
    Base --> Dev["compose.dev.yaml<br/>build, source mount, debug"]
    Base --> Test["compose.test.yaml<br/>test runner, ephemeral data"]
    Base --> Prod["compose.prod.yaml<br/>pinned image, restart, restricted ports"]
```

### 4.1. Illustrative Base File

```yaml
# compose.yaml
services:
  app:
    image: ${APP_IMAGE:-demo-api:dev}
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: demo
      DB_USER: demo
      DB_PASSWORD: ${DB_PASSWORD:?Must_set_DB_PASSWORD}
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Must_set_DB_PASSWORD}
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  backend:

volumes:
  db_data:
```

This is an **architectural template to adapt for real projects**, not a complete runnable application out of the box. The `demo-api:dev` image must be built in dev/test or replaced with a published image; the application image must actually include `/app/healthcheck` to verify API health (or adjust the healthcheck command accordingly). PostgreSQL uses `pg_isready` to signal that the database accepts connections.

Key points:

- `app` connects to `db` at DNS name **`db`**, internal port `5432`; there is no need to publish the database port to the host.
- `depends_on` with `service_healthy` waits for `db`'s healthcheck to succeed before creating/starting `app` under this condition. It does **not** replace migrations, schema checks, seed data, or retry logic if connections drop later.
- `db_data` is a named volume that preserves data when containers are recreated. If the volume is deleted, the data inside it is lost too; a volume **is not a backup**.
- `${DB_PASSWORD:?...}` requires the operator to supply the variable during Compose interpolation; this is a simple dev/test example. Passing passwords via `environment` can still expose them in interpolated config or container metadata, so proper secrets management is required for production.
- `backend` is a project-private network; services on the same network reach each other by service name. Only services that genuinely need connectivity should join a given network.

Before running, inspect the merged configuration:

```bash
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml config
```

The `config` command catches YAML errors, missing environment variables, and merge outcomes. Its output can display interpolated sensitive values, so **never post output containing secrets to public logs**.

## 5. Development: Optimizing the Code → Run → Debug Loop

In dev environments, iteration speed matters more than image immutability. A team working on a Node.js API can declare a dev override:

```yaml
# compose.dev.yaml
services:
  app:
    build: .
    image: demo-api:dev
    command: ["npm", "run", "dev"]
    volumes:
      - ./:/app
      - /app/node_modules
    ports:
      - "127.0.0.1:3000:3000"
```

Here:

- `build: .` uses the project's Dockerfile; the command and `/app` directory assume the Node app is structured accordingly.
- Bind-mounting `./:/app` mirrors host source edits into the container for dev tools with hot reload. Mounting `/app/node_modules` separately keeps the host's dependency folder from shadowing Linux dependencies inside the container (this pattern should be tailored per project).
- `127.0.0.1:3000:3000` publishes the API only on the host loopback interface, avoiding accidentally exposing development ports to the whole network.
- The database can persist across sessions via `db_data`; if you need clean data for tests, reset inside a **testing project** rather than wiping a shared dev volume.

Example local `.env.dev` file (never commit real values):

```dotenv
DB_PASSWORD=dev_only_password
```

Common commands:

```bash
# Build/create and start the dev stack
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml up --build -d

# Check status; follow API logs
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml ps
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml logs -f app

# Tear down the stack; keeps named volumes by default
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml down
```

**Identifying boundary:** if the priority is viewing logs immediately, reloading on file edits, opening debug tools, using sample data, and stopping at will, that is **development**. Never treat source-code bind mounts or demo passwords as production configuration.

## 6. Integration Testing: Isolated, Repeatable, and Self-Cleaning

Integration testing verifies that multiple components work together: the API genuinely connects to the database, migrations succeed, and requests create records and read them back accurately. Compose shines here because a CI runner can spin up the application's real dependencies for a single job.

### 6.1. Declaring a Test Runner

Suppose the Node project has an `npm run test:integration` script, the API serves HTTP on internal port `3000`, and `/app/healthcheck` is baked into the image.

```yaml
# compose.test.yaml
services:
  app:
    build: .
    image: demo-api:test

  test:
    build: .
    image: demo-api:test
    profiles: ["test"]
    command: ["npm", "run", "test:integration"]
    environment:
      API_BASE_URL: http://app:3000
    depends_on:
      app:
        condition: service_healthy
    networks:
      - backend
```

`test` calls the API at `http://app:3000` over the internal network, so no API port mapping to the host is needed. `profiles: ["test"]` excludes the test runner from normal `up` runs and enables it only when requested.

### 6.2. A Test Run in CI

Suppose `BUILD_ID` is a job identifier containing only valid characters for a project name, and `.env.test` holds a **test-only** password:

```dotenv
DB_PASSWORD=test_only_password
```

```bash
# Each job uses its own project name to isolate containers/networks/volumes
docker compose -p ci-1234 --env-file .env.test \
  -f compose.yaml -f compose.test.yaml --profile test \
  up --build --abort-on-container-exit --exit-code-from test

# Clean up only the ephemeral test project after saving test results
docker compose -p ci-1234 --env-file .env.test \
  -f compose.yaml -f compose.test.yaml --profile test \
  down --volumes --remove-orphans
```

In real pipelines, pass the exact same unique project name to both commands, ensure the `down` step runs even when tests fail (e.g., via CI's cleanup/finally step), and **preserve the test command's exit code** as the job result. Depending on your CI and log retention needs, save `docker compose logs` before cleaning up.

`--exit-code-from test` uses the `test` service's exit code as the exit status of `up`; `--abort-on-container-exit` terminates the run once a container stops. If you need multiple test suites or artifact collection, design orchestration steps accordingly rather than assuming one `test` service fits all needs.

### 6.3. Conditions for Reliable Tests

1. **Isolation:** use distinct project names, avoid overlapping host ports, and never point to development/production databases. Compose scopes container, network, and named volume names by project; avoid hardcoding `container_name` or using external volumes pointing to shared resources when isolation is required.
2. **Clear initial state:** use a fresh database, run migrations, and seed fixtures cleanly. A healthy database only indicates the process accepts connections, not that the schema is ready.
3. **Reproducibility:** lock dependency versions, images, and test inputs; avoid floating `latest` tags when repeatable outcomes are needed.
4. **Return status to CI:** exit `0` on pass, non-zero on failure; preserve reports/logs if needed, then clean up only the test project.

**Identifying boundary:** if the stack's lifespan equals one test run, data is expected to be discarded after the job, and it must return a machine-readable result to a pipeline, that is **integration testing**. Depending on goals, tests can run on a laptop, a CI runner, or a dedicated build host; it is testing because of its **purpose and lifecycle**, not where it runs.

## 7. Single-Host Deployment: Stability and Recovery Planning

An internal tool, client demo, or small product can fit well on a single Docker host running Compose if the organization **accepts the availability limits**. Add operational configuration:

```yaml
# compose.prod.yaml
services:
  app:
    image: ${APP_IMAGE:?Must_set_APP_IMAGE}
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"

  db:
    restart: unless-stopped
```

`APP_IMAGE` should point to a released image such as `registry.example.org/team/demo-api:1.8.3` (**illustrative** address); it can be pinned by digest to lock exact image contents. This pattern assumes a reverse proxy/TLS runs on **the host itself** and forwards requests to `127.0.0.1:3000`. If the reverse proxy also runs in Compose, place it and `app` on an appropriate network and publish only ports 80/443 on the proxy. Never accidentally expose the database port publicly.

### 7.1. Operating a Release

```bash
# Validate the merged files before applying
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config --quiet

# Pull images and apply configuration on the target host
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml pull
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml up -d --wait

# Inspect status, errors, and verify the API
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml ps
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml logs --tail=100 app
```

`up -d --wait` waits for services to reach running/healthy state as supported by Compose; you still need **external smoke tests** to verify the actual request path through the proxy, TLS, authentication, and core endpoints. Ensure the image healthcheck genuinely works: a broken healthcheck marks a healthy app as unhealthy, whereas a superficial one can miss functional failures.

### 7.2. Before Calling It a Production Deployment

| Verification Question | What Must Be Prepared |
| --- | --- |
| What if the server loses power or reboots? | Docker starts on boot; appropriate restart policies; post-incident verification runbook |
| What if the database or disk fails? | Off-volume/off-host backup schedule and **periodic restore drills**; disk usage monitoring |
| What if a bad release is deployed? | Retained previous image/tag and rollback procedure; assessment of whether DB migrations are rollback-compatible |
| Who can reach service ports? | Firewall, TLS/reverse proxy, only necessary ports open, never expose Postgres directly |
| How are passwords/tokens supplied? | Proper secrets management, restricted file/CI permissions; never commit `.env.prod` |
| Are host resources sufficient? | Headroom for CPU, RAM, disk, I/O, log rotation, monitoring, and alerting |
| Is the app ready or merely `running`? | Meaningful healthchecks, metrics/logs, smoke tests, and alerts when services fail |
| How are schema changes handled? | Controlled migration step with backups and a fallback plan |

Compose supports declaring `secrets` from files or suitable sources mounted at `/run/secrets/...` **if the application/image supports reading secrets from files**; for example, PostgreSQL supports `POSTGRES_PASSWORD_FILE`. However, when the secret source is a plaintext file on the host, Compose **does not encrypt or rotate secrets**. File permissions, delivery mechanisms, and secret backups remain operational responsibilities. Do not treat the `DB_PASSWORD` in `environment` above as a mandatory security standard for production.

### 7.3. Rollback and Fault-Tolerance Limits

If a new release introduces bugs, you can revert `APP_IMAGE` to the prior version and re-run `docker compose up -d`, **after** assessing data compatibility. When a migration has applied irreversible schema changes, simply rolling back the image is insufficient; a tested database recovery plan is needed.

Do not run `docker compose down --volumes` on a production project to "start fresh": depending on configuration, this command **deletes project-declared named volumes**, risking data loss. Even plain `down` causes downtime because it tears down containers and networks; when applying a new version, `up -d` is the standard operation.

A single host is also a shared point of failure for the application, database, and supporting services. If zero downtime on host failure, distributing replicas across multiple nodes, or automatic failover to another machine is required, design an architecture and orchestration platform accordingly; Compose alone does not provide those guarantees.

## 8. Shared Features That Mean Different Things Across Scopes

### 8.1. `depends_on` and Healthchecks

With `depends_on: condition: service_healthy`, Compose checks health status before starting the dependent service during stack startup. However:

- A `healthy` database does not mean migrations have completed; a test runner must still wait for application-level readiness.
- A healthcheck is only as good as its probe command. If an image lacks `curl`, `wget`, or the configured script, the healthcheck will fail.
- Connectivity can drop **after** the application is running. Applications need timeouts, bounded retries, and error handling; Compose does not replace connection recovery in code.

### 8.2. Networks and Ports

- `ports` maps a host port to a container port, e.g., `127.0.0.1:3000:3000`. It serves access from outside the Compose network; containers on the same network normally use `app:3000` directly.
- `expose` documents internal ports but is not required for two containers on the same network to talk to each other; do not confuse it with publishing to the host.
- Publish `5432:5432` for Postgres only when specifically needed and access-restricted. Normally, the app and test runner communicate with `db:5432` over the internal network.
- Multiple Compose projects on one host can use the same container ports, yet they **cannot bind the same host IP:port** simultaneously. This is a common cause of conflicts between concurrent CI jobs.

### 8.3. Volumes and Data Lifecycle

| Operation | Typical Outcome |
| --- | --- |
| `docker compose stop` | Stops containers without deleting named volumes |
| `docker compose down` | Removes project containers and networks; keeps named volumes by default |
| `docker compose down --volumes` | Also removes project-declared named volumes and container anonymous volumes; dangerous when holding data to keep |
| `docker compose up -d` after image/config edits | Creates or recreates needed containers; reattaches named volumes if not deleted |

Consequently, tests require aggressive cleanup to guarantee clean state, whereas production requires backup discipline and avoiding volume-destroying commands. Two environments may share **the same syntax**, yet have completely opposite data policies.

### 8.4. Environment Variables and Secrets

Distinguish three concepts:

1. `.env` files or `--env-file` primarily provide values **for Compose to interpolate** `${VARIABLE}` expressions and certain Compose settings; they do not automatically guarantee every variable appears inside containers.
2. Service-level `environment` or `env_file` determines which variables enter the container process environment.
3. `secrets` typically place values into files inside containers rather than environment variables, though overall security depends on the secret source, file permissions, and how the app consumes them.

Dev environments can use dummy passwords, CI should provision ephemeral credentials and never reuse production secrets, and production requires trusted secret sources kept out of Git, logs, and exported config output.

## 9. Practical Workflow for Identifying Scope

When asked to "dockerize the system with Compose", ask in order:

1. **Who uses the stack and for how long?** Developers per session → dev; CI per job → test; end users relying on continuous uptime → deployment.
2. **Can the data be deleted?** If yes and it must be isolated per run → test. If kept for development → dev volume. If real user data → backups/restore, volume protection, and migration planning.
3. **How does source code change?** Dev typically uses bind mounts/hot reload; test runs a specific commit; deployment uses verified versioned images.
4. **What are the access paths and security requirements?** Debug ports are typically loopback-only; tests communicate inside the network; real deployments need TLS, firewalls, and access control.
5. **If the host fails, is the resulting downtime acceptable?** If **no**, a single-host Compose stack is insufficient; evaluate multi-host topologies, storage, and recovery mechanisms.

### Scenario A: Three-Person Team Building an API on Laptops

Choose Compose for **development**: `app + db`, bind-mounted code, loopback API port, live logs, dedicated dev passwords. Data can persist in a volume for manual inspection. Cross-laptop automatic failover is unnecessary.

### Scenario B: Every Pull Request Must Run API–PostgreSQL Tests

Choose Compose for **integration testing**: unique project name per job, build from commit, tests run over internal network, database gets fresh migrations/fixtures, capture test exit code, and tear down with `down --volumes` on the test project only. Never touch dev or production data.

### Scenario C: Small Internal App Running on a Single VPS

Compose can be chosen for **single-host deployment** if host outage risk is acceptable: pinned images, restart policies, reverse proxy/TLS, secrets, backups/restore, healthchecks, log/disk monitoring, and an update plan. Compose simplifies operations, yet **it does not turn a VPS into a high-availability cluster**.

### Scenario D: Payment Service That Must Stay Up If a Host Dies

Do not treat a single-host Compose setup as sufficient. You must design cross-host fault tolerance, resilient database/storage, load balancing, and an orchestration platform or infrastructure meeting the SLA. Compose can still be valuable for developing or testing components of that system.

## 10. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API logs `connection refused` on startup | Database not ready yet or app uses `localhost` instead of `db` | Use service DNS, proper healthcheck, and app retries; check migrations |
| Second CI job fails with `port is already allocated` | Two projects publishing the same host port | Avoid publishing ports in tests; use unique project names and internal networks |
| Source edits do not reflect in container | Missing bind mount or dev process lacks hot reload | Check override config, mount path, and dev command |
| Database "lost data" after cleanup | Ran `down --volumes` on a project holding data to keep | Verify project/files before cleanup; manage backups/restore; never run this in production |
| App shows `Up` but clients cannot reach it | Superficial healthcheck, wrong port binding, or firewall/proxy/TLS misconfiguration | Inspect `ps`, `logs`, `ports`, proxy config, and test requests from outside host |
| Two environments accidentally share a database | Shared credentials, external volume, or endpoint | Separate projects, networks, data, secrets, and release pipelines |
| Deployment had `restart` configured, yet everything stopped when host died | Restart policies only operate at the container/Engine level | Evaluate multi-host failover requirements and suitable architecture |

To analyze issues, start with `docker compose ... ps`, `logs --tail=100 <service>`, `config`, and if needed `exec` into a service to test internal DNS/ports. Always pass **the same project name, env file, and `-f` set** as used during `up` so you do not inspect the wrong stack.

## 11. Scope Identification Practice Exercises

**Exercise 1.** A pipeline runs 20 branches concurrently. Each branch needs an independent PostgreSQL instance, tests decide pass/fail automatically, and port `5432` binding errors happen constantly. Identify the scope and propose how services should connect and clean up.

**Suggested Answer:** This is integration testing. Pass a unique `-p` per job, reach the database via `db:5432` inside the project network, and avoid publishing `5432` to the host unless needed. Save test results, then run `down --volumes` **for that test project only**.

**Exercise 2.** An API on a VPS must preserve sales data. Someone proposes running `docker compose down -v && docker compose up -d` on every release. Point out the risk and propose a better workflow.

**Suggested Answer:** `down -v` can delete the database volume. You need verified backups, explicitly versioned images, controlled migrations, planned `pull` and `up -d`, health/smoke checks, and rollback readiness.

**Exercise 3.** A client requires the app to keep serving even if the primary server dies. Explain why adding `restart: always` in Compose does not meet this requirement.

**Suggested Answer:** A restart policy only restarts containers on a functioning Docker Engine according to policy; it does not provision standby hosts, replicate data, reroute networking, or orchestrate failover to another host. Multi-host high availability architecture is required.

## 12. Checklist Before Adopting Compose

- [ ] Clearly identify whether the stack is for dev, test, or single-host deployment, and who owns operations.
- [ ] Services, networks, volumes, ports, and healthchecks match the target environment's requirements.
- [ ] Dependent services handle both initial readiness and subsequent connection failures.
- [ ] Test project names and resources are isolated; production data is never shared.
- [ ] Clear volume rules exist: what data is retained, when it may be deleted, and how backup/restore work.
- [ ] Images, environment variables, and secrets come from trusted sources; real credentials are never hardcoded in Git.
- [ ] Post-`up` steps include `config`, `ps`, `logs`, and functional verification.
- [ ] For production, potential downtime on host failure and triggers for moving to a fault-tolerant architecture have been documented.

**Key takeaway:** Docker Compose is an effective tool for declaring and operating multi-container stacks across all three contexts. Choosing the right scope comes down to **operational goals and requirements**: dev prioritizes the code-edit loop, test prioritizes isolation/repeatability, and single-host deployment prioritizes durable operations and recoverability; multi-host high availability must be solved at a broader architectural level.
