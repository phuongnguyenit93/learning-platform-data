# Understanding Single-Service Commands and Dependency Scope in Docker Compose

In multi-container projects, we often want to run just one component: starting an API to debug, running a database query task, or updating an admin UI without bringing up the entire application. A command like `docker compose up -d api` looks like it only touches `api`, yet Docker Compose **may start dependent services that `api` requires**. Conversely, running `docker compose up -d db` does not mean Compose automatically starts every service that uses the database.

This lesson belongs to the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is understanding **the scope of targeted objects** and **the scope of processed dependencies** when using `up`, `run`, `exec`, `start`, and `--no-deps`. Understanding this enables reproducible development/integration-testing stacks, avoids launching unnecessary services, prevents running tasks before the database is ready, and lets you troubleshoot issues without disrupting other containers.

## 1. Distinguishing the Specified Service from Dependent Services

Suppose `compose.yaml` has three services: `web`, `api`, and `db`. It declares that `web` needs `api`, and `api` needs `db`:

```mermaid
flowchart LR
    WEB["web"] -->|"depends_on"| API["api"]
    API -->|"depends_on"| DB["db"]
```

Arrows point from the **dependent service** to the **service it needs**.

If you call:

```bash
docker compose up -d web
```

Compose treats `web` as the **requested target**, then resolves the entire dependency chain `web → api → db`. If containers do not exist yet, all three services are included. The appropriate order prepares `db` before `api`, and then `web`, adhering to the declared dependency conditions.

If you call:

```bash
docker compose up -d db
```

Compose only needs `db` and any dependencies that **`db` itself** declares (if any). It **does not walk the graph backward** to pick `api` and `web` just because those two services depend on `db`.

If you call:

```bash
docker compose up -d --no-deps web
```

Compose targets running `web`, **skipping the automatic startup of dependent services**. Running `api` and `db` containers are not stopped by this command, but if they are not running yet, `web` can run into connection errors. `--no-deps` alters **Compose's startup scope**; it does not remove `depends_on` from the file and does not eliminate application-level connection requirements.

### Quick Orientation Table

| Command | Directly Requested Service | Can Dependent Services Auto-Start? | When to Use |
| --- | --- | --- | --- |
| `docker compose up -d` | Enabled services in the project | Yes | Standing up the stack for normal operation |
| `docker compose up -d web` | `web` | **Yes**, following `web`'s dependencies | Bringing up only the needed branch of the stack |
| `docker compose up -d --no-deps web` | `web` | **No** | Updating/running standalone when dependencies are already ready or managed elsewhere |
| `docker compose up -d db` | `db` | Only `db`'s own dependencies | Starting the database first without starting its consumers |
| `docker compose run --rm job ...` | One-off container of `job` | **Yes**, per dependencies, unless using `--no-deps` | Testing, migrations, admin tasks |
| `docker compose exec web ...` | New process inside **running** `web` container | **Does not create new service branches** | Debugging an already active service |
| `docker compose start web` | Previously created `web` container | Not used to stand up a new dependency branch | Starting stopped containers back up |

In the table, “dependencies” primarily refers to `depends_on` relationships declared in `compose.yaml`. Compose also recognizes certain relationships through `links`, `volumes_from`, or `network_mode: "service:..."`; however, in new projects you should describe dependencies explicitly with `depends_on` when startup coordination is needed.

## 2. Why Does Specifying One Service Pull In Dependencies?

Docker Compose orchestrates **services** as components of the same project. When declaring:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:16-alpine
```

`depends_on: [db]` indicates that `api` requires `db` before starting. If you run only `api`, Compose may need to start `db` to satisfy the declared relationship.

**Key distinctions:**

1. **Merely sharing a network does not create a dependency.** Two services share a network to communicate, yet Compose does not infer that one must start before the other.
2. **A hostname in an environment variable does not create a dependency.** `DATABASE_URL=postgres://db:5432` does not make Compose start `db` if a dependency declaration is missing.
3. **Dependencies are directional.** `api depends_on db` does not mean `db depends_on api`.
4. **Dependencies can be transitive.** If `web depends_on api` and `api depends_on db`, standing up `web` makes Compose consider both the `api` and `db` branches.
5. **A service can depend on multiple services.** For example, an API needs both a database and Redis; starting the API processes both branches if declared.

A service-targeting command is not an absolute isolation switch. It selects the **starting point in the graph**, while Compose determines which related components must be prepared to satisfy declarations.

## 3. Startup Order Differs from Readiness

The short dependency syntax:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
```

makes Compose bring up `db` before `api`, yet **a “running” container does not mean the database is already accepting queries**. PostgreSQL may take time to initialize its data store while the API attempts to connect too early.

The long syntax addresses certain cases:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12
```

This is a **relationship illustration snippet**, not a complete runnable PostgreSQL setup; appropriate database initialization variables must still be provided.

| Condition | What Does Compose Wait For? | Example |
| --- | --- | --- |
| `service_started` | Dependent service has started | Simple cache when no healthcheck exists |
| `service_healthy` | Dependent service reports healthy per `healthcheck` | PostgreSQL accepting connections |
| `service_completed_successfully` | Dependent service ran to completion with exit code 0 | Migration job finishing before API |

**Limitation:** `service_healthy` is only as good as the **check's quality**. `pg_isready` verifies PostgreSQL responds at the connection-acceptance level, not that schemas or business data are correct. If the database restarts after the API is already running, `depends_on` does not replace application timeouts, retries, and connection-recovery logic.

For a one-off migration job, relationships can be expressed as:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: example/migrator:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
```

The graph is `api → migrate → db`. When targeting `api` with `up`, Compose processes this branch according to the respective conditions. This is an **explanatory template**, not a runnable file since example images and init variables are not provided. In real stacks, migration jobs must be idempotent or safeguarded against accidental re-runs during redeployments.

## 4. `up SERVICE` and `up --no-deps SERVICE`

Basic syntax:

```bash
docker compose up [OPTIONS] [SERVICE...]
```

`docker compose up` can create or recreate containers, networks, and related resources per configuration. Selecting one service makes Compose handle that service **and its required dependencies**. If a service's configuration/image changes, `up` can recreate its container to apply the change while preserving mounted volumes.

**Dependencies are not always recreated.** If a dependent service is already running with matching configuration, Compose can keep its existing container. Avoid thinking “running `up api` always deletes and recreates the database”.

`--no-deps` means **do not automatically start services declared as dependencies**. For instance, updating Adminer alone while PostgreSQL is already managed and ready:

```bash
docker compose up -d --no-deps adminer
```

It fits when:

- Only a single long-running service's image/config changed.
- Dependencies were already started and verified separately.
- The operator wants to prevent Compose from touching dependencies in this run.

It is **inappropriate** if the database is stopped and Adminer needs to connect immediately; nor does it verify PostgreSQL is healthy. Skipping dependency startup does not make application connection errors vanish.

If you only need to wait for a service to reach running/healthy state, modern Compose also supports `docker compose up --wait db` (combinable with `--wait-timeout`). This helps verify the database before running `--no-deps` for a dependent app.

## 5. `run SERVICE`: A Task Container, Not a Replacement for `up`

Syntax:

```bash
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

`run` creates **a new container running a one-off command**, inheriting most settings from the service: image, environment, networks, and mounts. It does not turn the service's running container into a task, nor does it necessarily publish host ports declared on the service.

Differences from `up SERVICE`:

| Aspect | `up -d service` | `run --rm service command` |
| --- | --- | --- |
| Goal | Maintain service per configuration | Execute a one-off command |
| Primary container | Compose-managed container serving as service instance | New **one-off** container |
| Launch command | Per declared `command`/`entrypoint` | CLI `command` overrides service `command`; `entrypoint` still applies unless overridden |
| Dependencies | Can start per relationships | Can start per relationships; `--no-deps` skips |
| Service `ports` | Applied | **Not auto-published**, unless using `--service-ports` or `-p` |
| Lifecycle | Managed via `up`, `stop`, `start`, `down` | Can use `--rm` to remove container upon command exit |
| Common uses | Web, API, database, worker | Migrations, test commands, admin CLI |

Sample examples:

```bash
docker compose run --rm cli-tool --version
docker compose run --rm --no-deps cli-tool --version
```

Both target `cli-tool`, yet the first may prepare dependencies while the second does not. If the CLI command needs a database that isn't running yet, `--no-deps` can fail. In CI, `-T` can be added to `run` to disable TTY when no interactive terminal exists.

**Be careful with `--service-ports`:** running a one-off container from a web service while publishing the same host port as a running web container can cause port contention. Compose avoids publishing `ports` by default on `run` specifically to prevent this class of conflict.

## 6. `exec` and `start`: Existing Containers vs. Services Needing Creation

`docker compose exec db ...` runs a **new process inside the running container** of service `db`. This command does not tell Compose to bring up dependency branches:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT 1;"
```

The prerequisite is that the `db` container is already running and has `psql`. If the service is not running, `exec` errors out; it does not turn into `up`.

`docker compose start db` only **restarts a previously created container that is currently stopped**. It creates no new container and does not replace `up` when configuration changed or the stack has never been stood up.

`docker compose restart db` **restarts the container**, without applying configuration changes that require container recreation. With `depends_on.restart: true`, certain Compose operations acting on a dependency can trigger dependent services to restart as well; that is a specific feature and **not synonymous** with container restart policies. When configuration updates are needed, use `docker compose up -d SERVICE` with the desired scope.

Commands like `logs`, `ps`, and `config` are strictly for observation or validation; they do not start dependencies:

```bash
docker compose config
docker compose ps -a
docker compose logs --tail=50 db
```

## 7. Hands-On Lab: PostgreSQL, Adminer, and a One-Off `psql` Tool

This lab uses three services to clearly show what gets started when specifying **a single service name**.

- `db`: PostgreSQL 16, with a named volume for persistence and a healthcheck.
- `adminer`: web UI for database management, depending on `db` reaching `healthy`.
- `psql`: CLI tool using the PostgreSQL image, depending on `db`, running only when invoked directly via `run`. Uses `profiles: [tools]` so it does not auto-run on default `up`.

### 7.1. Create the Two Configuration Files

Directory structure:

```text
dependency-lab/
├── compose.yaml
└── .env
```

**`compose.yaml` file:**

```yaml
name: dependency-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Please set DB_PASSWORD in .env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - backend

  adminer:
    image: adminer:4
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

  psql:
    image: postgres:16-alpine
    entrypoint: ["psql"]
    environment:
      PGHOST: db
      PGUSER: demo
      PGDATABASE: demo
      PGPASSWORD: ${DB_PASSWORD:?Please set DB_PASSWORD in .env}
    depends_on:
      db:
        condition: service_healthy
    profiles:
      - tools
    networks:
      - backend

networks:
  backend:

volumes:
  pgdata:
```

**`.env` file** (local practice only):

```dotenv
DB_PASSWORD=local-demo-change-me
```

In this example, `DB_PASSWORD` is interpolated by Compose from environment variables or `.env`. PostgreSQL reads `POSTGRES_PASSWORD` when initializing empty data; the `psql` service uses `PGPASSWORD` to log in. Never commit real passwords to Git, and do not treat `.env` as a secure secrets mechanism. In real systems, manage secrets via appropriate tools; `docker compose config` can display interpolated environment values.

No `ports` are declared on `db`, because `adminer` and `psql` reach PostgreSQL via hostname `db` on internal port `5432` over the `backend` network. Adminer's port `8080` is published only on host loopback.

### 7.2. Predict the Graph Before Running

```mermaid
flowchart TD
    A["adminer (web UI)"] -->|"service_healthy"| DB["db (PostgreSQL)"]
    P["psql (profile tools)"] -->|"service_healthy"| DB
    DB --- V["pgdata (named volume)"]
```

Expected service set per command:

| Command | Compose Branch Evaluated | Expected Result from Clean State |
| --- | --- | --- |
| `up -d adminer` | `adminer → db` | `db` becomes healthy then `adminer` runs; `psql` does not run |
| `up -d db` | `db` | Database only (does not auto-start Adminer) |
| `up -d --no-deps adminer` | `adminer` only | Does not auto-stand up DB; UI can run yet cannot log into DB |
| `run --rm psql -c "SELECT 1;"` | `psql → db` | Starts `db` if needed, runs one `psql` container, removes it when done |
| `run --rm --no-deps psql -c "SELECT 1;"` | One-off `psql` container only | Connects only if `db` was already prepared and ready otherwise |

Depending on current state and Compose version, you may see varying pull, create, start, or recreate steps. What matters is **service scope** and **dependency conditions**, not output line counts.

### 7.3. Validate and Run Only Adminer

Open a terminal in `dependency-lab`:

```bash
docker compose config --quiet
docker compose config
docker compose up -d adminer
docker compose ps
```

Observe: `db` and `adminer` are created/running; `psql` is not running since it was not targeted and belongs to profile `tools`. Compose waits for `db`'s healthcheck before starting `adminer` due to `depends_on.condition: service_healthy`.

Open `http://localhost:8080` on the machine running Docker, choose PostgreSQL, and sign in with:

| Adminer Field | Value |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `demo` |
| Password | `local-demo-change-me` |
| Database | `demo` |

If login succeeds, Adminer reached the database by service name on the internal network, independent of Compose-generated container names.

### 7.4. Run a One-Off `psql` Command

Once `db` is ready, run:

```bash
docker compose run --rm psql -c "SELECT current_database();"
```

`psql` has `profiles: [tools]`, yet when calling the service **explicitly** via `run`, Compose can use that service without enabling the profile for the whole stack. Because `psql depends_on db`, the command also evaluates the `db` dependency before executing the task.

When the SQL command completes, the one-off `psql` container is removed via `--rm`. Containers `db` and `adminer` can keep running. Check:

```bash
docker compose ps
docker compose logs --tail=30 db
```

This is a clean pattern for administrative operations and one-off test checks. To run SQL **inside the existing database container** rather than creating a one-off container, use:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

The difference: `run` creates a new container from the `psql` service; `exec` spawns a process inside the running container of service `db`.

### 7.5. Try `--no-deps` When the Database Is Already Ready

Tear down the stack's containers/network after the prior steps:

```bash
docker compose down
```

Named volume `pgdata` is preserved by default. Bring up only the database and **wait for it to become healthy** using `--wait`:

```bash
docker compose up --wait db
docker compose ps
```

Then start only Adminer while skipping automatic dependency startup:

```bash
docker compose up -d --no-deps adminer
docker compose ps
```

Adminer can still reach the database because `db` was already running and ready **from the previous step**. This is the intentional use case for `--no-deps`: you have actively managed dependency state yourself.

Next try `psql` without auto-starting dependencies:

```bash
docker compose run --rm --no-deps psql -c "SELECT 1;"
```

The command succeeds if `db` is still ready and credentials match. If you stop `db` and run it again, Compose will **not** automatically start `db` when `--no-deps` is present; the `psql` command can fail with DNS errors, timeouts, or connection refused depending on container/network state. That is the natural consequence of skipping dependency preparation, not a Compose syntax bug.

### 7.6. Clean Up the Lab Environment

```bash
docker compose down
```

`down` stops/removes project-managed containers and networks while preserving named volume `pgdata` by default. **Do not use `docker compose down -v` unless you intentionally want to wipe the volume and practice PostgreSQL data.** Note that changing the project name can lead to a different actual named volume prefixed with the new project name.

## 8. Practical Impact Scope

Choosing the right command should be based on intent, not just “wanting fewer containers”.

| You Want To | Appropriate Command | Limitation to Know |
| --- | --- | --- |
| Stand up the app branch needed to run UI | `docker compose up -d adminer` | Usually includes `db` dependency; excludes unrelated services |
| Stand up PostgreSQL only | `docker compose up -d db` | Does not automatically start DB consumers like Adminer |
| Update Adminer when DB is already healthy | `docker compose up -d --no-deps adminer` | Will not auto-start DB if DB is stopped |
| Run an SQL statement via temporary container | `docker compose run --rm psql -c "SELECT 1;"` | One-off container; dependencies are still evaluated |
| Run SQL without touching dependency startup | `docker compose run --rm --no-deps psql -c "SELECT 1;"` | Must ensure DB is already ready beforehand |
| View status | `docker compose ps` | Observation only, starts nothing |
| Debug running PostgreSQL | `docker compose exec db sh` | Fails if `db` container is not running |
| Start a stopped container | `docker compose start db` | Creates nothing if container does not exist |
| Apply new image/config for one service | `docker compose up -d SERVICE` | Can recreate container when needed, unlike `restart` |
| View interpolated configuration | `docker compose config` | Does not verify image pullability or working host network/ports |

In CI, you can separate “stand up dependencies”, “wait for healthy”, “run task”, “read exit code”, and “clean up stack” steps for easier failure analysis. In development environments, using `up -d <service>` with properly declared dependencies is usually less risky than passing `--no-deps` out of habit.

## 9. Common Misconceptions and Errors

| Symptom / Misconception | Cause | Resolution |
| --- | --- | --- |
| “I only ran `up -d adminer`, why did DB start too?” | `adminer depends_on db`, so Compose resolves the dependency branch | Expected behavior per config; use `--no-deps` **only when** DB is managed separately |
| “Running `up -d db` should pull Adminer up too” | Dependencies are directional and do not traverse backward | Target `adminer` explicitly when opening the UI |
| “Two services on the same network mean Compose auto-starts both” | Networks provide connectivity, not startup ordering | Declare `depends_on` for components needing coordination |
| “`depends_on` guarantees the database is always ready” | Default waits only for started state; does not ensure business readiness | Use `service_healthy`, proper healthchecks, and app retries |
| “`--no-deps` means the API doesn't need the DB” | Only skips starting dependencies | Ensure external DB or pre-start it; keep valid connectivity |
| “`run --rm psql` will reuse the `db` container” | `run` creates a one-off container from the chosen service | Use `exec db ...` when wanting to run commands inside existing `db` |
| “`run web` should open web ports like `up web`” | `run` does not publish service ports by default | Use `--service-ports` when truly needed, avoiding host port collisions |
| “`start adminer` works even if `up` never ran” | `start` only uses pre-existing containers | Use `up -d adminer` to create if nonexistent |
| “Edit config then `restart` is enough” | `restart` does not apply updates needing container recreation | Use `up -d` with appropriate scope |
| “`up -d` not starting `psql` is a bug” | `psql` is in `profiles: [tools]`, not a default background service | Call `docker compose run --rm psql ...` or enable the profile intentionally |
| “Healthy DB means every query succeeds” | `pg_isready` healthcheck only tests connection readiness | Verify schemas/migrations and access permissions separately |
| “Cleaning with `down -v` won't affect data” | `-v` deletes Compose-managed named volumes | Use only when intending to discard data; back up if needed |

A brief diagnostic workflow:

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
```

If a command did not start dependencies, inspect the **`depends_on` graph**, active profiles, and whether `--no-deps` was passed. If dependencies are running yet the application still errors, switch to inspecting **healthchecks, networks, environment variables, service names, data, and app logs**. The same symptom—“cannot connect to database”—can stem from two completely different layers: orchestration never started the DB, or the DB started yet is not ready.

## 10. Self-Check Exercises

**Question 1.** A stack has `web depends_on api` and `api depends_on db`. If no containers exist yet, which services must `docker compose up -d web` consider?

**Answer:** `web`, `api`, and `db`. Relationships are processed along the dependency chain. Exact readiness ordering depends on each service's `depends_on` conditions and healthchecks.

**Question 2.** Does running `docker compose up -d db` make `web` and `api` run too?

**Answer:** Not merely because they depend on `db`. Compose evaluates dependencies directionally from the chosen service toward services it requires, not backward to all dependent consumers.

**Question 3.** Two services share network `backend` without `depends_on`. Will Compose infer `api` needs `db` because the API uses hostname `db`?

**Answer:** No. Sharing a network provides connectivity and name resolution; it is not a startup-order declaration.

**Question 4.** Does `docker compose up -d --no-deps api` delete running database containers?

**Answer:** No. `--no-deps` stops Compose from **auto-starting** dependencies for this command; running DB containers are not stopped by it. However, if the DB is not running yet, the API can still fail to connect.

**Question 5.** How does `docker compose run --rm psql -c "SELECT 1;"` differ from `docker compose exec db psql -c "SELECT 1;"`?

**Answer:** `run` creates a one-off container from service `psql`'s configuration and deletes it upon completion; it can prepare dependencies. `exec` runs a new process inside `db`'s running container without creating a one-off container.

**Question 6.** Why is `docker compose run web` usually unreachable on host ports listed in `ports:` unlike `up web`?

**Answer:** `run` does not publish `ports` mappings by default to avoid port collisions with other services. You can use `--service-ports` or `-p` when a one-off container genuinely needs published ports.

**Question 7.** If `db` has a healthcheck and `adminer depends_on db: condition: service_healthy`, is Adminer guaranteed to work at all times after `up`?

**Answer:** No. Compose waits for healthy during dependency creation/startup. Connections can still drop or the database may lack schemas/permissions for actual operations; applications must handle errors and retries appropriately.

**Question 8.** Is running `docker compose start api` without ever calling `up` enough to create and run both API and DB?

**Answer:** No. `start` only starts previously created containers. Use `up -d api` so Compose creates resources and handles required dependencies.

## 11. Key Takeaways

1. **The service name after a command is the direct target**, yet `up SERVICE` and `run SERVICE` can start **the target's dependencies**.
2. **Dependencies are directional and can be transitive.** Starting a database does not automatically bring up its consumers.
3. **`--no-deps` limits automatic dependency startup**; it does not make an app work when a dependency is missing.
4. **Short `depends_on` addresses ordering**; `service_healthy` and `service_completed_successfully` wait for specific conditions, without replacing application recovery logic.
5. **`up` manages long-lived services; `run` runs one-off tasks; `exec` runs commands inside running containers; `start` only restarts existing containers.**
6. **Use `config`, `ps`, and `logs`** to verify which branch started before troubleshooting networking, data, or secrets.

### Official Docs for Command Cross-Reference

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)

Mastering dependency scope when targeting a single service enables intentional stack operations: running only the needed branch while ensuring startup prerequisites, cutting redundant operations, and keeping workflows reproducible from developer machines to integration testing.
