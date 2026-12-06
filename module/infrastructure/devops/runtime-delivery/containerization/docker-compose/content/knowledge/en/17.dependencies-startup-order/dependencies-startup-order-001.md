# Understanding `depends_on` for Describing Service Relationships in Docker Compose

## Learning Objectives

A multi-container application typically has dependency relationships: an API needs a database, a web gateway needs an API, a test task needs the web service to be ready, or an initialization step must finish running before the main application starts. If all containers are started without describing these relationships, the application may fail because a dependency has not been created yet, is not listening on its port yet, or has not completed data initialization.

In Docker Compose, `depends_on` helps **describe dependency relationships between services**. From that model, Compose knows the order in which to create/start and stop/remove services, and with the long syntax it can wait for a specific condition such as a dependency reaching the `healthy` state or a job completing with a success exit code.

The most important takeaway to learn from the very start is:

> **`depends_on` describes startup order and conditions; it does not automatically create network connectivity, does not guarantee every business operation will succeed, and does not automatically resolve all dependency failures throughout the application's runtime.**

After this lesson, you will be able to:

- Read `depends_on` as a **directed dependency graph** between services.
- Write both short and long syntax; explain `service_started`, `service_healthy`, and `service_completed_successfully`.
- Distinguish between the *running* (`running`), *ready* (`healthy`), and *successfully completed* (`exit 0`) states.
- Understand startup order and reverse-dependency shutdown order; avoid relying on declaration order in YAML.
- Build a hands-on stack consisting of MariaDB, an initialization job, an HTTP API, and a smoke test job, complete with networks, volumes, runtime secrets, and healthchecks.
- Validate configuration effectiveness, inspect steps with `docker compose ps -a` and `logs`, and handle errors in CI.
- Identify the limitations of `depends_on`, including restart policies, environment variables, Docker DNS, dependencies losing connectivity after startup, and Compose options across different versions.

> Examples use Docker Compose v2 (`docker compose`) with Docker Engine running Linux containers. Advanced fields such as `depends_on.restart` and `depends_on.required` require a sufficiently recent Compose version; always verify `docker compose version` and `docker compose config` on your actual environment.

## 1. Dependency Relationships Are a Graph, Not YAML Line Order

Suppose a stack has the following services:

- `db` stores data.
- `init` creates resources needed by the API.
- `api` serves HTTP and requires `db` and `init`.
- `smoke` calls the API to verify behavior.

We say **api depends on db and init**, and **smoke depends on api**.

~~~mermaid
flowchart TD
    DB["db<br/>MariaDB"]
    INIT["init<br/>init job"]
    API["api<br/>HTTP server"]
    SMOKE["smoke<br/>integration test"]
    DB -->|"wait for DB healthy"| API
    INIT -->|"wait for job exit 0"| API
    API -->|"wait for API healthy"| SMOKE
~~~

How to read the arrows: a dependency must reach the required condition before the downstream service starts. Here `db` and `init` are **two independent branches** that Compose can process in parallel; there is no guarantee that `db` always starts before `init` or vice versa.

A few foundational rules:

1. `depends_on` is placed **under the dependent service**, not under the dependency service. `api.depends_on.db` means **api waits for db**, not db waits for api.
2. Relationships form a **dependency graph**. A cycle such as `api → worker → api` is an invalid startup dependency configuration and must be redesigned.
3. Do not rely on a service's position in `compose.yaml`. Placing `api` at the top or bottom of the file does not replace `depends_on`.
4. When Compose orchestrates teardown while considering dependency relationships, dependent services are typically stopped/removed **before** their dependencies: for example, the API stops before the database.
5. A dependency relationship **does not automatically provide environment variables**, passwords, volume mount permissions, or network membership. Those mechanisms must be declared separately.

### Distinguishing Three Questions

| Question | Primary Mechanism | Why They Are Not the Same |
|---|---|---|
| Which service should be started first? | `depends_on` | Describes orchestration relationships between services. |
| Can two services find each other and exchange TCP/HTTP traffic? | `networks`, DNS service names, and the app listening on a port | Being in the same project or having `depends_on` does not necessarily mean sharing a network. |
| Is the dependency actually ready to serve requests? | `healthcheck`, connection/transaction probes, application retries | A running process does not mean the database/schema/API is ready. |

## 2. Short Syntax: Waiting for a Service to Start

The most basic form:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      - db

  db:
    image: mariadb:11.4
~~~

This is a **snippet illustrating the relationship**, not a standalone runnable project because the image `example/api:dev` is illustrative only. When Compose starts the API together with its dependencies, it must start `db` first. When stopping/removing the related services, the API must be processed before the DB.

The short form is essentially equivalent to the `service_started` condition in long syntax:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_started
~~~

**Do not infer:** that `db` is already accepting SQL connections when its state transitions to `running`. MariaDB may still be initializing the datadir, running upgrades, setting up accounts, and creating schemas.

If the API immediately opens a connection and exits due to `Connection refused`, Compose has fulfilled the **started** condition, yet **the application still fails**. That is why startup order must be distinguished from readiness.

### Shutdown Order Example

Suppose:

~~~yaml
services:
  gateway:
    depends_on:
      - api

  api:
    depends_on:
      - db

  db:
    image: mariadb:11.4
~~~

With runnable service definitions in place, the dependency chain is `gateway → api → db`. Compose ensures dependencies are processed before dependents during startup, while during stack stop/teardown it orchestrates in reverse order: handling `gateway` before `api`, then `db`.

This helps reduce the chance of the gateway calling an API that is shutting down or the API writing to a DB that has already stopped. However, **it does not replace graceful shutdown**: the application still needs to handle SIGTERM, finish in-flight transactions, and stop accepting requests properly.

## 3. Long Syntax: Describing Conditions to Satisfy

When requirements go beyond "has started running," use the mapping form:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
~~~

Each dependency has its own condition; the API should only be started once its required dependencies have satisfied their respective conditions.

### Three Core Conditions

| `condition` | What Does Compose Wait For? | Suitable For | Does Not Guarantee |
|---|---|---|---|
| `service_started` | The dependency has been started according to Compose semantics. | Services that do not need special readiness, or apps with good retries. | Does not guarantee the port, DB, API, or data is ready. |
| `service_healthy` | The dependency reaches `healthy` according to its **healthcheck**. | Databases, HTTP APIs, caches that need initialization time. | Does not guarantee all functionality/credentials are valid; only as accurate as the healthcheck content. |
| `service_completed_successfully` | A job-style dependency has finished **successfully (exit code 0)**. | Migrations, seeds, bootstrap/one-shot jobs. | Does not guarantee the job performed business logic correctly if the script returns exit 0 erroneously. |

### 3.1. `service_healthy` Requires a Meaningful Healthcheck

For Compose to know the DB is healthy, the service must have an appropriate healthcheck:

~~~yaml
services:
  db:
    image: mariadb:11.4
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy
~~~

The `healthcheck.sh` command in the example is a utility built into suitable official MariaDB images; when changing images/versions, verify the actual available tool. A healthcheck is only useful if it measures what the dependent actually needs.

**Distinguish:**

- `running`: the main process has started.
- `healthy`: recent healthcheck runs passed the required check.
- `business-ready`: the API can open a connection using real credentials, verify the schema, and execute queries/transactions; this may require deeper checks than a healthcheck.

If a healthcheck only runs `echo ok`, Compose can wait for the healthy state, but that does not prove the database or HTTP service is working.

### 3.2. `service_completed_successfully` Is for One-Shot Jobs

An initialization task differs from a long-running service:

~~~yaml
services:
  init:
    image: alpine:3.20
    command: ["/bin/sh", "-ec", "echo preparing; exit 0"]

  api:
    image: example/api:dev
    depends_on:
      init:
        condition: service_completed_successfully
~~~

The `init` job is designed to run to completion and exit. Exit code `0` indicates success by convention; a non-zero exit code leaves the successful completion condition unsatisfied.

Do not use `service_completed_successfully` to wait for MariaDB, a web server, or a worker daemon designed to run continuously. Those services should not exit successfully just so the API can start.

Also do not treat an initialization script's **exit 0** as automatic proof that a migration is correct. The script must check for errors and return accurate exit codes, produce proper logs, and ensure idempotency across repeated runs.

## 4. Lab: Database + Init Job + API + Smoke Test

This hands-on lab creates a reproducible stack on a development machine:

- `db`: MariaDB with runtime secrets, a named volume, and a healthcheck.
- `init`: an Alpine-based job that writes an initialization file to a named volume and exits `0`.
- `api`: a Python HTTP server that only starts after `db` is healthy and `init` has completed successfully.
- `smoke`: a job in the `tests` profile that waits for `api` to be healthy and then sends an HTTP request to verify the created file.

**Note on the lab's intentional limitation:** The API is demonstrated with Python's HTTP server and **does not perform SQL queries yet**. The `api → db` relationship demonstrates Compose waiting for the DB healthcheck; for real business testing, you must use an API/driver that connects to and authenticates with SQL. This model properly separates startup conditions from business readiness.

### 4.1. Project Structure

~~~text
depends-on-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

Create two separate password files using an appropriate random value generator. For example, on Linux/macOS/WSL with OpenSSL:

~~~bash
mkdir -p secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Do not use the same short password for the application account and root. The files must have restricted read permissions for the host/daemon and must not be committed to Git.

In `.gitignore`:

~~~gitignore
secrets/
.env.local
~~~

In `.env` (containing only non-sensitive values):

~~~dotenv
WEB_PORT=8080
~~~

### 4.2. Full `compose.yaml` File

~~~yaml
name: depends-on-lab

services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: lab
      MARIADB_USER: lab
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  init:
    image: alpine:3.20
    network_mode: "none"
    restart: "no"
    volumes:
      - site_data:/seed
    command:
      - /bin/sh
      - -ec
      - |
        mkdir -p /seed
        printf '%s\n' 'initialized-by-init-job' > /seed/index.html
        echo "init completed"

  api:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      APP_MODE: development
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    volumes:
      - site_data:/srv:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /tmp/index.html http://api:8000/
        grep -q "initialized-by-init-job" /tmp/index.html
        echo "smoke passed"

networks:
  backend:

volumes:
  db_data:
  site_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

In this configuration, `smoke` has a profile so it does not run during a normal `docker compose up -d`. The goal is to keep a test job that can be explicitly invoked after the stack is ready.

### 4.3. Interpreting the Relationships in the Lab

~~~mermaid
flowchart LR
    DB["db<br/>healthcheck"] -->|"service_healthy"| API["api<br/>HTTP :8000"]
    INIT["init<br/>exit 0"] -->|"service_completed_successfully"| API
    API -->|"service_healthy"| SMOKE["smoke<br/>one-shot test"]
~~~

| Service | Has `depends_on`? | Condition Before Starting |
|---|---|---|
| `db` | No | Not constrained by another service in this model. |
| `init` | No | Not constrained; can start in parallel with DB. |
| `api` | Yes: `db` and `init` | DB is healthy **and** init completed successfully. |
| `smoke` | Yes: `api` | API is healthy; job only runs when profile is explicitly enabled/targeted. |

**Why does `init` have `network_mode: "none"`?** The `init` job only writes a file to a named volume and does not need network communication. This configuration clarifies that **`depends_on` relationships do not require services to share a network**. `init` provides data through a volume, not over TCP/HTTP. Conversely, `api` and `db` are both on `backend` so the API can reach the DB using the service name `db`.

**Why do both DB and init relate to api?** They represent two fundamentally different conditions: DB is a long-running server needing readiness, while init is a task that must terminate successfully.

### 4.4. Validating Configuration Before Startup

From the lab directory:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

When Compose understands the long syntax, the effective model for `api` should retain these conditions:

~~~yaml
depends_on:
  db:
    condition: service_healthy
  init:
    condition: service_completed_successfully
~~~

The output of `docker compose config` may be normalized and include default fields depending on the version. What matters is that **the relationships and conditions remain accurate**.

`docker compose config -q` returning `0` does not prove MariaDB has created the schema or that secret files can be mounted on Docker Engine. Runtime verification is still required next.

### 4.5. Starting the Stack

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db init api
~~~

A reasonable progression:

1. Compose creates the network, named volumes, and required containers.
2. `db` starts; MariaDB may take time to initialize the datadir, user, and database.
3. `init` runs its command to write `/seed/index.html` to the `site_data` volume and exits with code `0`.
4. Compose waits for `db` to become healthy and `init` to complete successfully before starting `api`.
5. `api` mounts the `site_data` volume at `/srv` and the HTTP server serves `index.html`.
6. `smoke` does not run automatically because it belongs to the `tests` profile.

In `docker compose ps -a`, a **normal** result shows `db`/`api` running (and reaching healthy after a few intervals), while `init` shows `Exited (0)`. Do not mistake `init` having exited for an issue: that is the expected outcome of a **one-shot job**.

### 4.6. Testing the HTTP Endpoint and Network

From the host:

~~~bash
docker compose port api 8000
curl -i http://127.0.0.1:8080/
~~~

If `WEB_PORT` is not overridden, the `/` request should return HTTP `200` and a body containing:

~~~text
initialized-by-init-job
~~~

If Compose publishes a different host port, use the output of `docker compose port api 8000` instead of guessing the port. For instance, `127.0.0.1:8090` means you must access `http://127.0.0.1:8090/`. Do not use `localhost:3306` inside the API to connect to MariaDB: inside a container, `localhost` refers only to that container itself. The logical DB address is `db:3306` on the `backend` network.

Try verifying DNS and TCP connectivity from the API using Python's standard library:

~~~bash
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"

docker compose exec -T api python -c "import socket; s=socket.create_connection(('db',3306),timeout=5); print('db TCP reachable'); s.close()"
~~~

These two tests prove that the API can resolve the hostname and open a TCP connection to the DB. They do **not** verify SQL authentication or schema correctness; to complete a real application integration test, you need a database query using a valid driver and credentials.

### 4.7. Running the Smoke Test After the API Is Healthy

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Expected output:

~~~text
smoke passed
~~~

The `smoke` job runs on the `backend` network, accesses `http://api:8000/`, and checks the file created by `init`. It does not use host port 8080. This is a direct illustration of two distinct mechanisms:

- `depends_on: api: condition: service_healthy` orchestrates when the smoke job starts.
- `wget` and `grep` determine **whether the test actually passes**, via the job's exit code.

`--rm` removes the smoke container after the job finishes, but it does not delete the `site_data` named volume or the `db_data` database volume. To inspect the full status after the test, use `docker compose ps -a` and the `logs` of long-running services.

### 4.8. Stopping the Stack and Data Notes

~~~bash
docker compose down
~~~

A normal `down` cleans up containers and networks for the project, **preserving the named volumes** `db_data` and `site_data`. Do not use `down -v` if you want to keep database data or init job files between runs.

If `init` runs again, the script writes to the same path `/seed/index.html` and may overwrite the old file. In real systems, migration/seed jobs must be designed to be **idempotent** (running multiple times does not corrupt data), with proper locking/transactions and rollback mechanisms when needed. `depends_on` does not provide those guarantees on its own.

## 5. How Do `service_started`, `service_healthy`, and `service_completed_successfully` Differ in Practice?

### Scenario A — API Fails Because DB Is Only `running`

~~~yaml
services:
  api:
    depends_on:
      - db
~~~

If MariaDB is not ready when the API connects, the API may receive `Connection refused`, `timeout`, or an SQL error. The short syntax is not invalid; its condition is simply at the `service_started` level.

Ways to handle this:

- Define a proper DB healthcheck and use `condition: service_healthy` when the API truly needs the DB ready before starting.
- Implement retry/backoff when the API opens connections to tolerate slow DB startup and post-startup disruptions.
- Verify credentials, DNS, network, and SQL privileges; a passing healthcheck does not automatically guarantee the application user has query permissions.

### Scenario B — Initialization Job Returns a Non-Zero Exit Code

~~~yaml
services:
  init:
    image: alpine:3.20
    command: ["/bin/sh", "-ec", "echo init failed; exit 23"]

  api:
    image: example/api:dev
    depends_on:
      init:
        condition: service_completed_successfully
~~~

This is an error simulation example, not the main lab configuration. Because `init` returns `23`, it did not complete successfully; Compose cannot consider the API's condition satisfied. Inspect `docker compose ps -a` and `docker compose logs init` instead of changing the API to `service_started` just to get it running.

Key lesson: a job **is expected to terminate**, but it must terminate with the **correct exit code**. A process exit code is different from a healthcheck status; a one-shot job does not need to remain `healthy` after completion.

### Scenario C — Overly Shallow Healthcheck

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "echo ok"]
~~~

If a healthcheck always returns `0`, the container may be marked healthy even though the API is not listening on HTTP or the database is not accepting queries. `depends_on` only trusts the status reported by the healthcheck; it does not infer readiness on its own.

For HTTP services, check an appropriate endpoint; for databases, use the engine's healthcheck utility; and for critical business requirements, test authentication/queries where appropriate. Design healthchecks to be fast, use timeouts, and avoid printing credentials to logs.

## 6. `depends_on` Does Not Automatically Create Networks, Volumes, or Secrets

In practice, dependent services may rely on various mechanisms:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - backend

  db:
    image: mariadb:11.4
    networks:
      - backend
    volumes:
      - db_data:/var/lib/mysql

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is only a **snippet illustrating mechanisms**, not a complete MariaDB stack: the database still needs proper init/credential configuration, and the API image must exist and actively read `DB_PASSWORD_FILE`. The takeaway is:

| Concern | Which Property Solves It? | Does `depends_on` Handle It? |
|---|---|---|
| API startup order after DB | `depends_on` | **Yes**, this is its primary purpose. |
| DB and API can resolve each other's names | `networks` and Docker DNS | **No**. |
| API knows the DB hostname | `environment.DB_HOST` | **No**. |
| API can read the password | `services.api.secrets` + secret source + file-reading code | **No**. |
| DB data is preserved across recreate | `volumes.db_data` | **No**. |
| DB readiness is measured | `healthcheck` | **No**, though the `service_healthy` condition relies on it. |
| API tolerates DB disconnection after startup | Retries, reconnects, timeouts in the application | **No**. |

Specifically, `depends_on` does not pass `DB_HOST` or passwords from the DB container to the API. On the same Compose network, the hostname should be the **service name** `db`, not a static container IP. Runtime secrets provide credentials, while named volumes persist data; do not conflate these three responsibilities.

## 7. Shutdown Order and Long-Running Lifecycle Limitations

Compose can orchestrate startup and stop/removal according to dependency relationships, but startup ordering is only **one phase** in an application's lifecycle.

### 7.1. When the DB Restarts Automatically After a Failure

Suppose after the API is already running, MariaDB crashes and Docker Engine restarts the DB due to its restart policy. `depends_on` **is not a watchdog that automatically restarts the API**, nor does it guarantee all connections in the API's pool remain valid.

The API needs:

- Timeouts on connections and queries.
- Retries with backoff and a maximum attempt count or time limit.
- Connection pool recovery when old sockets break.
- Healthchecks and readiness probes reflecting serving capability.
- Circuit breakers or graceful degradation if a dependency temporarily fails, depending on system requirements.

**A healthy status at startup is not a contract that the dependency will remain healthy forever.**

### 7.2. `stop_grace_period` and Graceful Shutdown

If the API needs time to finish in-flight requests or flush data, you can configure:

~~~yaml
services:
  api:
    image: example/api:dev
    stop_grace_period: 30s
    depends_on:
      - db
~~~

Compose can stop the API before the DB based on the dependency relationship, but the API process still needs to handle stop signals and release resources. `stop_grace_period` sets the wait time before forceful termination as supported by the runtime; it does not write the application's shutdown logic for you.

For stateful services, designing **proper shutdown** is just as important as **proper startup**. Do not rely on `depends_on` to replace transaction commits, queue acknowledgments, or data policies.

## 8. Two Advanced Options: `restart` and `required` in Long Syntax

Beyond `condition`, sufficiently recent Docker Compose v2 versions support additional relationship options.

### 8.1. `depends_on.<service>.restart: true`

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

Meaning of `restart: true` **inside `depends_on`**: when Compose performs a supported explicit update/restart operation on a dependency, Compose can restart the dependent so it re-establishes connections.

Do not confuse this with the policy:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

These two `restart` fields serve different roles:

| Location | Meaning |
|---|---|
| `services.api.depends_on.db.restart: true` | Orchestrates restarting the API **following a controlled Compose operation on the DB**, when supported by the implementation. |
| `services.api.restart: unless-stopped` | Docker Engine policy for the API container when its process exits or the daemon restarts, according to runtime rules. |

`depends_on.restart: true` **does not trigger when the runtime automatically restarts a dependency after a crash**. It should not be used in place of application-level retry/reconnect logic. This option requires a supporting Compose version (introduced in the Compose v2 line around v2.17), and exact behavior should be verified with actual Compose commands.

### 8.2. `depends_on.<service>.required: false`

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      metrics:
        condition: service_started
        required: false

  metrics:
    image: alpine:3.20
    profiles: ["observability"]
    command: ["/bin/sh", "-c", "sleep 3600"]
~~~

The intent of `required: false` is to mark a dependency as **optional**; Compose may warn if the dependency is not started/available rather than treating it as a mandatory dependency under implementation-supported conditions. This suits observability components or auxiliary features, not a mandatory database required for the API to serve business logic.

Keep in mind:

- `required` defaults to `true`.
- `required: false` is supported in newer Docker Compose v2 versions (around v2.20 and later); verify with `docker compose config -q` and your version's documentation.
- If the `metrics` service is disabled by a profile, the `profiles`/`depends_on` combination should be tested against your exact Compose version; an optional relationship does not make every profile configuration automatically valid.
- **The API application must still function when metrics is absent.** If the code still treats metrics as mandatory, `required: false` merely shifts the error from Compose to runtime.

**Do not use `required: false` for a DB just to mask a healthcheck failure.** Bypassing a dependency condition will not fix a system that cannot handle requests without the DB.

## 9. Profiles, Running Individual Services, and the Effective Dependency Graph

Compose may contain test, debug, or observability jobs that you do not want to start during normal runs.

Example from the lab:

~~~yaml
smoke:
  profiles: ["tests"]
  depends_on:
    api:
      condition: service_healthy
~~~

When running:

~~~bash
docker compose up -d
~~~

the `tests` profile is not active, so `smoke` does not start automatically.

When you want to run the job:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Compose applies the profile and dependency relationships appropriate for the invoked command. The model must be valid after profile selection; if a required service is disabled by an incompatible profile, enable the corresponding profile or redesign the relationship.

### `run --no-deps` Skips Automatically Starting Dependencies

If you want to run a service **without having Compose automatically start its dependencies** in an intentional scenario, `docker compose run` provides the `--no-deps` option in supporting versions:

~~~bash
docker compose --profile tests run --rm -T --no-deps smoke
~~~

In the lab, if the API is not running yet, the job may fail because it cannot reach `api:8000`. This **does not prove `depends_on` is broken**; you explicitly instructed the run command not to start dependencies automatically.

Use `--no-deps` when dependencies are already managed by another process or when you intentionally want to test behavior when a dependency is missing. Do not use it as the default for integration tests without a step that brings up the underlying services.

### Targeting One Service Can Pull In Its Dependencies

When you run:

~~~bash
docker compose up -d api
~~~

Compose can create/start the dependencies `db` and `init` according to the effective graph, even though you did not list their names in the command. This is the benefit of declaring relationships explicitly instead of writing manual scripts like "start db; sleep 10; start api".

If you want to change relationships between environments, use additional Compose files and inspect `docker compose -f compose.yaml -f compose.test.yaml config`. Do not rely on an override file that only adds environment variables to fix a dependency the application code actually requires.

## 10. How to Verify and Diagnose Startup Issues

### 10.1. Essential Inspection Commands

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 db init api
docker compose port api 8000
~~~

Each command answers a different question:

| Command | What It Answers | What It Does Not Prove |
|---|---|---|
| `config -q` | Are the YAML and Compose relationships valid structurally? | Is the database running and healthy? |
| `config` | Is `depends_on` accurate after Compose parses/merges files? | Did the healthcheck and init job actually succeed? |
| `ps -a` | Which containers are running, exited, healthy/unhealthy? | Do all business requests succeed? |
| `logs db init api` | What errors did the related processes and healthchecks report? | Does the `logs` command's exit code represent business results? |
| `port api 8000` | Where is port 8000 inside the API published on the host? | Is HTTP ready and returning the right content? |
| `curl /` and real SQL tests | Does the HTTP/SQL path meet requirements? | Only verifies the scope of the specific endpoint/test called. |

A common mistake is seeing `docker compose logs` return exit code `0` and concluding the application has no errors. `logs` succeeding means the operation of **reading logs** succeeded; the log contents themselves may contain critical errors.

### 10.2. Common Failure Table

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| API starts before DB is ready | Using short syntax or `service_started` while API lacks retries. | Add a meaningful healthcheck and `service_healthy`; add retries in the API. |
| API does not start because DB is unhealthy | DB healthcheck fails, timeout/retries too low, or DB hasn't finished init. | Check `ps -a`, `logs db`, healthcheck script, secret files, and named volume. |
| API waits on init forever or Compose reports dependency did not complete successfully | `init` exited non-zero or the job command is still running. | Check `docker compose ps -a`, `logs init`, and process exit code; do not blindly change the condition. |
| Init job exited 0 but application still fails | Job reported success without doing the right work or wasn't idempotent. | Check artifacts, files/DB schema, and script contents. |
| API is healthy but API's DB queries fail | API healthcheck only checks HTTP, not DB credentials/SQL. | Run an authenticated query and check DB configuration in the app. |
| API cannot resolve `db` | API and DB are not on the same network or wrong hostname. | Check `service.networks`, Docker DNS, service name, and `socket.gethostbyname`. |
| API lacks password file despite waiting for DB healthy | `depends_on` does not grant secrets. | Check `services.api.secrets`, top-level `secrets`, `_FILE` paths, and permissions. |
| Changing password file still leaves API authentication rejected | Old DB on volume retains old account/password, or app doesn't reload secret. | Perform proper rotation on both DB and consumer, not just editing the source file. |
| One service restarts and another does not reconnect | `depends_on` does not automatically repair connection pools after runtime failures. | Add retry/reconnect; distinguish Engine `restart` from `depends_on.restart`. |
| Enabling tests profile causes Compose to report invalid dependency | Effective profile/dependency graph is inconsistent. | Check `--profile`, `config --profiles` if available, and mandatory `depends_on`. |
| Smoke job does not run on `up -d` | Job belongs to the `tests` profile, disabled by default. | Explicitly run `--profile tests run --rm -T smoke`. |
| `docker compose up -d` succeeds but integration tests fail | `up` only creates/starts the stack, it does not test business endpoints. | Use smoke tests and verify exit codes, logs, healthchecks, and real SQL/HTTP. |

### 10.3. Layered Investigation Workflow

~~~mermaid
flowchart TD
    A["Dependent does not start<br/>or request fails"] --> B["docker compose config<br/>Check names, depends_on, condition"]
    B --> C{"Does dependency have a container?"}
    C -->|No| D["Check profiles, up command,<br/>--no-deps, and resource creation errors"]
    C -->|Yes| E{"Is condition satisfied?"}
    E -->|No| F["service_started: process?<br/>service_healthy: healthcheck?<br/>completed: exit code?"]
    E -->|Yes| G["Check network/DNS,<br/>secrets, volumes, and app logs"]
    G --> H["HTTP/TCP/SQL or real business operation"]
    H --> I{"Test passes?"}
    I -->|No| J["Retries/permissions/schema/<br/>requests and dependency runtime"]
    I -->|Yes| K["Mark stack ready<br/>within scope of the test"]
~~~

## 11. Using `depends_on` Reliably in CI Pipelines

A common mistake in CI is running only:

~~~bash
docker compose up -d
echo "Integration test passed"
~~~

A successful `up -d` does not mean test jobs ran or every dependency served requests properly. The `depends_on` graph handles **ordering**, but CI must still execute checks and preserve the **test exit code**.

### 11.1. Recommended Test Workflow for the Lab

With Bash:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose up -d api || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=120 db init api
fi

docker compose down || true
exit "$rc"
~~~

Explanation:

1. `up -d api` pulls in dependencies `db` and `init` and checks their conditions.
2. Only if startup succeeds does the `smoke` job run and test HTTP over the network.
3. The `rc` variable preserves the exit code of `up` or `smoke`; subsequent log collection or cleanup **does not mask test failures**.
4. `down` preserves named volumes by default; in CI you may clean up data according to environment policy, but do not automatically add `-v` when data needs to be protected.
5. If pipelines run in parallel, assign a distinct project name to each job and consider dynamic/distinct host ports to avoid conflicts.

When running scripts with `set -e` or piping through `tee`, be careful to preserve exit codes; a succeeding log or cleanup command must never turn a failed test report into a pass.

### 11.2. Caution with `up --exit-code-from` When Using an Init Job

Another Compose option in testing is `up --exit-code-from SERVICE`, which typically implies abort-on-container-exit mode. This works well for stacks where you strictly control which test service exits and needs monitoring.

In this lab, however, **`init` intentionally exits `0` before `api` starts**. Casually combining `docker compose up --exit-code-from smoke` (with the profile) alongside a one-shot init job can cause abort-on-container-exit to trigger prematurely when `init` finishes. Therefore, to observe `service_completed_successfully` clearly, it is cleaner to **start dependencies in detached mode first and then use `run --rm` for smoke** as shown above.

If you choose `up --exit-code-from` in a real system, design the service set, stop conditions, and job completion behavior accordingly; do not assume this flag is equivalent to `docker compose run --rm SERVICE`.

### 11.3. How Does `up --wait` Help?

Supporting Compose v2 versions provide:

~~~bash
docker compose up -d --wait
~~~

This option waits for orchestrated services to reach a running/healthy state according to Compose's capabilities and model, rather than returning as soon as container creation completes. For stacks containing one-shot jobs, verify behavior on your specific version and do not treat it as a replacement for verifying job exit codes and business requests.

**Do not confuse:**

- `depends_on.condition: service_healthy`: constrains a **dependent service** to wait for a specific dependency to become healthy before starting.
- `up --wait`: adjusts when the **CLI command returns** after waiting for started services' statuses.
- Smoke test/SQL test: confirms that a **business or integration behavior** actually succeeded.

## 12. Good Design Principles

### 12.1. Only Declare Truly Necessary Dependencies

Not every service needs `depends_on` pointing to every other service. A dashboard that only reads logs can run independently; a worker that does not need the web gateway should not depend on the gateway just to "look tidy."

Unnecessary dependencies make the graph harder to understand, increase startup time, and allow failures in unrelated services to block startup elsewhere. Map out actual request flows before adding edges to the graph.

### 12.2. Do Not Turn `depends_on` into Fixed Delays

For example, using:

~~~yaml
command: ["/bin/sh", "-c", "sleep 30; start-app"]
~~~

may work occasionally, but it is **not a reliable readiness mechanism**: on fast machines you waste time, and under heavy CI load 30 seconds may still not be enough.

It is better to use healthchecks that reflect readiness along with consumer retry logic. Also do not inflate `start_period`/`retries` excessively to hide schema or credential errors; inspect logs first to find the root cause.

### 12.3. Design Clear and Idempotent One-Shot Jobs

For migration/seed jobs:

- Scripts must return exit code `0` **only when requirements are fulfilled**.
- Return non-zero when unable to proceed; do not append `|| true` after critical commands and report success.
- Use locks or mutual exclusion mechanisms if multiple jobs could operate on the same database.
- Distinguish between "skipped because already completed" and "skipped due to error."
- Avoid overwriting persistent data when a project restarts or a job re-runs.

`service_completed_successfully` manages the **completion condition**, not migration idempotency.

### 12.4. Separate Healthchecks from Business Behavior Where Appropriate

An HTTP `/healthz` endpoint might only indicate the process is listening. If the system needs a database to serve requests, decide whether a readiness endpoint should check the DB, balancing against excessive load or dependency cascades. Combine:

- Liveness: does the process need to be restarted?
- Readiness: can the service accept requests?
- Business tests: do real workflows work?

Docker Compose healthchecks typically reflect container state and provide one check definition per service; separating these layers is an application design decision, not separate `depends_on` conditions.

### 12.5. Protect Secrets and Data

Do not put plaintext DB passwords in `environment` just for a quick lab. When using images that support `*_FILE`, provide secrets to the appropriate services and secure the source files. With MariaDB, named volumes persist data; do not wipe them with `down -v` if you still need the data, and do not expect editing a password file to automatically update credentials in an already-initialized DB.

Use explicit networks to restrict service traffic and avoid publishing the DB to the host unless required. `depends_on` helps with ordering, not security.

## 13. Hands-On Exercises

### Exercise A — Draw the Dependency Graph

Given the configuration:

~~~yaml
services:
  gateway:
    depends_on:
      - api
  api:
    depends_on:
      - db
      - cache
  worker:
    depends_on:
      - db
  db:
    image: mariadb:11.4
  cache:
    image: redis:7-alpine
~~~

This is a snippet describing relationships; other images/services need full definitions to run. Draw the graph, identify which services can start in parallel, and explain a sensible shutdown order.

**Acceptance criteria:** `db` and `cache` have no dependency edge between them; do not impose a strict order between them. `gateway` depends on the API, while `worker` does not need to depend on the gateway.

### Exercise B — Distinguish Started and Healthy

In the lab, temporarily change the API's condition on DB to:

~~~yaml
depends_on:
  db:
    condition: service_started
  init:
    condition: service_completed_successfully
~~~

Predict how the API might start before the DB is healthy. Then restore `condition: service_healthy` and observe `docker compose ps -a` alongside `logs db api`.

**Acceptance criteria:** Explain why DB readiness cannot be guaranteed solely from the process having started. Do not modify secret files or delete the named volume to simulate this test failure.

### Exercise C — Create a Controlled Failing Init Job

In a **copy of the test lab**, change the `init` command to terminate with `exit 17` instead of `0`. Recreate the stack following safe project procedures, then inspect:

~~~bash
docker compose ps -a
docker compose logs --tail=80 init api
~~~

**Acceptance criteria:** Explain why `service_completed_successfully` is not satisfied and why the API should not be considered eligible to start under the condition. Restore the correct command afterward; do not use `down -v` if you want to keep the data volume.

### Exercise D — Prove Networks Are Not Created by `depends_on`

In the test lab, temporarily remove `backend` from `api.networks` or move the API to a network not shared with the DB, while keeping `depends_on: db: condition: service_healthy`. Once the configuration is valid and the services start, test:

~~~bash
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"
~~~

**Acceptance criteria:** Explain why Compose can satisfy the startup relationship while the API cannot resolve or connect to the DB across separated networks. Restore the configuration and re-verify when done.

### Exercise E — Write a CI Test That Preserves Exit Codes

From the lab, write a Bash script that runs `docker compose up -d api`, followed by `docker compose --profile tests run --rm -T smoke`. When the test fails, collect `ps -a` and `logs`, clean up the project, and finally return the **test's exit code**.

**Acceptance criteria:** The script must not report PASS simply because `logs` or `down` succeeded.

### Exercise F — Distinguish Two Meanings of `restart`

Compare:

~~~yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

**Acceptance criteria:** Explain that `services.api.restart` is enforced by the Docker runtime, while `depends_on.db.restart` ties to explicit Compose operations on the dependency; neither replaces retry/reconnect logic when the DB loses connectivity.

### Exercise G — Review a Production Stack

An API depends on a DB, Redis, and an optional telemetry service. Categorize them:

- The DB must be healthy before creating the API; the API still needs retries if the DB fails later.
- Redis may need a healthcheck aligned with business objectives.
- Telemetry can be declared as an optional dependency in supporting versions or excluded from the startup graph, provided the app tolerates telemetry being absent.
- Migrations must be a job with proper exit codes, schema versioning, concurrency control, and rollback.
- DB data needs appropriate named/external volumes; passwords via secrets; networks segmented according to actual traffic flows.

**Acceptance criteria:** Provide a rationale for each dependency edge; do not add dependencies merely because services run together in the same project.

## Review Questions

1. When writing `api.depends_on: [db]`, which service is the dependent and which is the dependency?
2. How does Compose use `depends_on` relationships to orchestrate startup and shutdown? Does it dictate an order between two completely independent dependencies?
3. How does the short syntax differ from `condition: service_healthy`?
4. Which types of jobs suit `service_completed_successfully`? Why is it unsuitable for a long-running database server?
5. If the DB was healthy when the API started but crashes later, does `depends_on` automatically repair the API's connection pool?
6. Why does an API need `DB_HOST=db` and a shared network with the DB despite having `depends_on`?
7. Why are top-level `secrets` and `depends_on` alone insufficient for the API to read the DB password?
8. How do `depends_on.restart: true` and `services.api.restart: unless-stopped` differ?
9. Does an `init` job exiting `0` guarantee the schema is correct? If not, what is responsible for verifying it?
10. Why does `docker compose config -q` returning `0` not prove the entire stack is ready?
11. Why must you be careful with `up --exit-code-from` and abort-on-container-exit mode when a one-shot init job is present?
12. In CI, how would you combine `up`, `ps`, `logs`, and a smoke test job without masking exit codes?
13. When might `required: false` be useful, and why should it not be used to bypass a mandatory database?
14. Distinguish the roles of healthchecks, restart policies, timeouts/retries, and application readiness in a multi-container system.

**Key takeaway:** `depends_on` is Docker Compose's description of the **dependency relationship graph**. Short syntax only provides basic startup orchestration; long syntax lets you wait for dependencies to be `service_started`, `service_healthy`, or `service_completed_successfully`. However, **dependencies starting in the right order does not mean the entire application works properly**. Combine networks, environments, secrets, volumes, healthchecks, retries, and real HTTP/SQL checks to build a reproducible, diagnosable development or integration testing stack.
