# Using `service_completed_successfully` for One-Shot Initialization Jobs

> **Chapter:** Dependencies and Startup Order  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-testing stacks, handling dependencies, secrets, persistent data, and runtime failures.

In a Compose stack with an API, PostgreSQL, and a worker, there are tasks that **must complete before the application serves requests**: creating schemas, running database migrations, loading seed data, configuring access permissions, or initializing directory structures. These tasks are not continuous servers. They are typically **one-shot initialization jobs** within a deployment run: once finished, they **exit with code 0** on success or a **non-zero code** on failure.

If you only write `depends_on: [db]`, Compose orders container creation/startup, yet does not require the database to be ready, let alone require migrations to have succeeded. To express the right dependency contract, Compose provides **`depends_on.<service>.condition: service_completed_successfully`**. Downstream services only start after the dependent job service **finishes running successfully** while Compose resolves the dependency chain.

This lesson shows how to use that condition properly alongside `service_healthy` for databases, handle error exit codes, understand recreate lifecycles, and design safe repeatability. A self-contained PostgreSQL lab demonstrates both the **success path** and the **failure path** without using real data or credentials.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `service_started`, `service_healthy`, and `service_completed_successfully` by the **condition signal** Compose waits on.
2. Design a `db → init → app` graph: database passes its healthcheck, initialization job exits with code 0, and only then does application startup open.
3. Write a job that executes one finite task, returns a **reliable exit code**, and does not silently ignore SQL/shell errors.
4. Explain why `service_completed_successfully` **does not guarantee "exactly once"** across every `up`, `down`, recreate, scale, or CI retry.
5. Inspect `exited (0)`/`exited (nonzero)` statuses, logs, container IDs, and the dependency graph; know how to retry after job failure.
6. Plan idempotency, transactions/locks, and rollbacks for real-world migrations.
7. Avoid confusing `depends_on`, healthchecks, restart policies, `docker compose run --rm`, and other orchestrator mechanisms.

**Prerequisites:** Docker Compose V2, Docker Engine or Docker Desktop running and able to pull the Linux image `postgres:16-alpine`:

```bash
docker compose version
docker version
```

`docker compose version` confirms Compose V2 is active. Verify support in your exact Compose version using `docker compose config --quiet`; overly old Compose versions or alternative implementations may not recognize this long-syntax condition.

## 2. The Problem: Starting in Order Is Not Enough

Suppose an API needs an `accounts` table created by a migration before handling requests:

```text
Missing condition scenario:

db container started -----> API starts
         |
         +-- PostgreSQL still initializing data / not accepting TCP yet
         |
         +-- Nobody has run the migration creating the accounts table yet

Result: API may hit connection errors or "relation does not exist".
```

Short-list `depends_on` only declares an ordering relationship between services:

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      - db
```

Compose ensures the `db` container starts before `app` during startup, **without** waiting for PostgreSQL to accept authenticated connections or for schemas to exist. This snippet explains structure only and is not a runnable stack because the image and `db` service are not fully declared.

Adding a migration service with only short-form ordering still does not solve the problem:

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      - init
```

`init` might have just been *started* and still be executing SQL while `app` already launches. What the real application needs is: **init has finished successfully**, not merely "init has started running."

## 3. Three Conditions in `depends_on` Long Syntax

| Condition | What Does Compose Wait For Before Starting the Dependent Service? | Suitable Use Cases |
|---|---|---|
| `service_started` | Dependency service has been started in Compose order; **does not guarantee readiness** | Services with no readiness signal to wait on, or clients with retries |
| `service_healthy` | Dependency service container reaches **healthy** per `healthcheck` | Databases, caches, message brokers needing connection readiness |
| **`service_completed_successfully`** | Dependency service **finishes running with exit code = 0** | Migrations, schema bootstrap, seed/init jobs, data preparation jobs |

A typical graph:

```text
               Docker Compose up
                      |
                      v
              +---------------+
              | db            |
              | long-running  |
              +---------------+
                      |
             service_healthy
                      |
                      v
              +---------------+
              | init          |
              | one-shot job  |
              +---------------+
                 |          |
            exit 0       exit != 0
                 |          |
                 v          v
       service_completed   condition not
           successfully    satisfied
                 |          |
                 v          v
              +------+    app gate stays
              | app  |    closed on startup
              +------+
```

In YAML:

```yaml
services:
  init:
    depends_on:
      db:
        condition: service_healthy

  app:
    depends_on:
      init:
        condition: service_completed_successfully
```

This is a **dependency pattern**: `init` runs only once `db` is healthy, and `app` waits for `init` to complete successfully. In real projects, each service still needs appropriate images/builds, commands, environment variables, secrets, volumes, networks, and healthchecks.

### 3.1. `service_started` Does Not Replace Readiness

A container can be `running` while the internal application is still preparing certificates, loading configuration, running recovery, or initializing listeners. A short `depends_on` or `condition: service_started` does not prove it is ready for requests.

### 3.2. `service_healthy` Waits for a Healthcheck Signal

Example for PostgreSQL:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
  interval: 3s
  timeout: 3s
  retries: 20
  start_period: 5s
```

Checking over **the database container's TCP localhost** avoids confusion with PostgreSQL temporarily listening only on a Unix socket during some image initialization stages. `pg_isready` primarily confirms the server accepts connections; **it does not guarantee the password has full privileges, migrations ran, or schemas exist**. The init job must still execute authenticated SQL checks and handle errors itself.

### 3.3. `service_completed_successfully` Is a "Completion Gate," Not a Healthcheck

An init job should:

- Have a **clear start and end**.
- Finish its task and **exit 0**.
- On failure, **exit non-zero**, rather than keeping the process alive with `sleep infinity` to hide errors.
- Not require the job container to remain healthy forever after finishing.

A job designed as an infinitely running daemon is **unsuitable** for `service_completed_successfully` because it never reaches a completion point to open the gate.

## 4. Declaring Long Syntax Correctly

An example specifying the startup contract clearly:

```yaml
services:
  db:
    image: postgres:16-alpine
    # database env, volume, healthcheck...

  init:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    # command that runs SQL and exits

  app:
    image: example/app:demo
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
```

**Explaining YAML placement:**

- `depends_on` belongs **inside the dependent service**; e.g., `app` depends on `init`, not placed under `init` pointing to `app`.
- `condition` belongs **under the dependency service name** (here `init`), not as a sibling property of `depends_on`.
- `restart: "no"` at the **`init` service level** is the job container's restart policy. It is not the `depends_on.restart` option.
- `service_completed_successfully` is a Compose Specification condition string, not a `healthy`/`unhealthy` health status.
- Do not put the init job in an infinite wait loop; if the backend fails, the job should return a failure code so operators notice.

### 4.1. Two Other Easily Confused Properties

Compose long syntax also has properties such as:

```yaml
services:
  app:
    depends_on:
      db:
        condition: service_healthy
        restart: true
        required: true
```

**`depends_on.<name>.restart: true`** refers to Compose proactively restarting the dependent after supported Compose operations that update/restart the dependency; it **does not mean** "whenever the database crashes and auto-restarts, Compose will restart app." Nor is it the job's restart policy.

**`required: false`** marks a dependency as optional in supporting Compose versions, usually for optional services. **Do not use it for a migration job that the app truly must wait on**, as that breaks the gate's purpose. `required: true` is the default for mandatory dependencies.

Some long-syntax keys were added across different Compose V2 versions; if your team uses multiple environments, standardize on a tested CLI version and avoid assuming behavior from older Compose releases.

## 5. What Does "One-Shot" Mean? Not Exactly-Once

The phrase "one-shot initialization job" means **the process terminates after executing its task**, rather than running for the lifetime of the application. It does **not automatically** mean:

- Runs only once in the entire history of the database.
- Runs only once across all machines, project names, or CI jobs.
- Will not re-run after containers are removed, recreated, or images/configs change.
- Compose maintains a ledger of "this migration version already ran" inside PostgreSQL.
- Two separate deployments pointing at the same DB are automatically locked against colliding.

Situations where the job can execute again:

| Situation | Impact to Expect |
|---|---|
| Initializing a new Compose project | A new job container is created and may run |
| `docker compose down` followed by `up` | Containers were removed; job can run again even if DB named volume remains |
| `up --force-recreate` or changing job image/config | Job container may be recreated and its command executed again |
| Manually deleting the job container then running Compose | No old container completion status remains to rely on |
| CI retry or another runner targeting the same project/backend | Independent job executions can occur |
| Operator runs `docker compose run --rm init` | Creates a separate **one-off container**; does not promise the graph job runs only once |

**Core principle:** Design init jobs for **at-least-once possible execution** and **idempotency** wherever possible: running repeatedly does not produce wrong results, duplicate data, or broken schemas.

### 5.1. Simple Idempotency Example

```sql
CREATE TABLE IF NOT EXISTS bootstrap_marker (
  id integer PRIMARY KEY,
  label text NOT NULL
);

INSERT INTO bootstrap_marker (id, label)
VALUES (1, 'ready')
ON CONFLICT (id)
DO UPDATE SET label = EXCLUDED.label;
```

Running twice still leaves **one row with `id = 1`** and the desired value. This example fits the lab, yet **does not replace** a real application's migration versioning system.

### 5.2. Why Real Migrations Need Extra Safeguards

Migrations can involve multi-step schema/data changes spanning application versions. A `CREATE TABLE IF NOT EXISTS` migration might hide an existing table with the wrong structure. In production:

- Use a migration tool with a **schema history/version ledger** (depending on your stack).
- Use **transactions** where supported; for non-transactional steps, design recovery for mid-flight failures.
- Guard concurrent runs using a **migration lock/advisory lock** or a verified orchestration mechanism.
- Plan the order **schema migration → application rollout → data backfill** for forward/backward compatibility.
- Back up, test restores, and prepare rollback plans when data changes break compatibility.

Compose does not create database transactions or distributed locks simply because you declare `service_completed_successfully`.

## 6. Exit Code Is the Most Important Contract of an Init Job

Compose relies on the job container **exiting with code 0**. A script that logs `echo "migration failed"` and still runs `exit 0` tricks Compose into treating initialization as successful.

### 6.1. Recommended Shell Script Pattern

```sh
#!/bin/sh
set -eu

# Do real work: check connectivity, run controlled migrations.
run_migrations

# If run_migrations fails and returns non-zero,
# set -e terminates the script instead of continuing.
echo "INITIALIZATION_SUCCEEDED"
```

This is an **illustrative pattern**; `run_migrations` must exist in the deployed image/script. In many shells, `set -e` has exceptions in places like `if` conditions, `&&`/`||`, and pipelines; do not treat it as an infallible guard against swallowing errors.

### 6.2. PostgreSQL `psql` Must Fail on SQL Errors

`psql` has the `-v ON_ERROR_STOP=1` option:

```bash
psql -h db -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE IF NOT EXISTS bootstrap_marker (id integer PRIMARY KEY, label text NOT NULL)"
```

When SQL fails, this option makes `psql` stop and return the client's error status. If you only log errors while the script continues and the final command succeeds, the shell may exit `0` even though the migration broke.

Avoid patterns like this when you want the gate to fail accurately:

```sh
# WRONG example for error control; do not use in real migrations:
psql -h db -U lab -d labdb -c "INVALID SQL" || true
echo "done"
```

`|| true` converts an SQL failure into expression success, letting the process exit 0. Similarly, a trailing `; echo done` can mask a prior exit code if the script fails to propagate errors properly.

### 6.3. Do Not Hide Failures with Infinite Retries

An init job can retry connecting a bounded number of times, but if the backend never becomes ready, the job should **exit non-zero** with enough diagnostic context. Letting the job sleep forever or restart indefinitely prevents `service_completed_successfully` from ever opening the gate while leaving automation/CI without a useful stopping point.

## 7. Hands-On Lab: `db healthy → init exit 0 → app start`

The lab uses **three services** in a single `compose.yaml` and one **named volume**. No PostgreSQL installation on the host is needed. Both database and client are containers in the Compose project.

Observation goals:

1. PostgreSQL must be **healthy** before `init` runs.
2. `init` creates a marker table and **exits with code 0**.
3. `app` starts only after `init`'s `service_completed_successfully` condition is met, then verifies the table itself.
4. If `init` is intentionally forced to return code 17, `app` **must not pass the gate** during that startup run.

All names and passwords in this lab are **dummy data for learning**. Never use them in environments with real data.

### 7.1. Directory Structure

Create a dedicated directory:

```text
compose-one-shot-init-lab/
  compose.yaml
```

The lab's PostgreSQL data will reside on the Compose-managed `db_data` named volume. No external migration files are needed since the small SQL statements are embedded directly in the init service's command.

### 7.2. Create `compose.yaml`

```yaml
name: compose-one-shot-init-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-real-secret
      POSTGRES_DB: labdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s

  init:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
      LAB_INIT_FAIL: "${LAB_INIT_FAIL:-false}"
    command:
      - /bin/sh
      - -ec
      - |
        if [ "$$LAB_INIT_FAIL" = "true" ]; then
          echo "SIMULATED_INIT_FAILURE" >&2
          exit 17
        fi

        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS bootstrap_marker (id integer PRIMARY KEY, label text NOT NULL)" \
          -c "INSERT INTO bootstrap_marker (id, label) VALUES (1, 'ready') ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label"

        echo "INIT_SUCCEEDED"

  app:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 -At \
          -c "SELECT label FROM bootstrap_marker WHERE id = 1" \
          | grep -qx "ready"
        echo "APP_STARTED_AFTER_INIT"
        sleep 3600

volumes:
  db_data: {}
```

**Role of each service:**

| Service | Workload Type | Condition Waited On | Expected Outcome |
|---|---|---|---|
| `db` | Long-running PostgreSQL | None | Ready via TCP healthcheck |
| `init` | One-shot job | `db: service_healthy` | Creates/updates table, prints `INIT_SUCCEEDED`, then **exited (0)** |
| `app` | Simulated long-running app | `db: service_healthy` and `init: service_completed_successfully` | Verifies marker via SQL, prints `APP_STARTED_AFTER_INIT`, then sleeps |

**Why use the same PostgreSQL image for `db`, `init`, and `app`?** `postgres:16-alpine` includes `psql`, demonstrating a self-contained dependency graph without needing a Dockerfile or installing extra packages. In real projects, the application uses its own image, and migration jobs may share the application's release image to prevent version drift.

**Why does `db` have a volume?** PostgreSQL preserves data across container recreates within the same Compose project. That lets us test re-running the job against existing data. Do not run `down -v` unless you mean to delete the volume.

**Why escape `$$LAB_INIT_FAIL`?** Inside `compose.yaml` values, `$$` tells Compose to preserve a literal `$` so the **container shell** evaluates `$LAB_INIT_FAIL`. Writing `$LAB_INIT_FAIL` directly in the YAML command would make Compose interpolate it from the **host** environment, testing the wrong layer.

**Why use `restart: "no"`?** The job needs to finish and leave an exit code behind. Avoid automatic continuous restarts that obscure failures. This is the init container's restart policy, not an exactly-once guarantee.

### 7.3. Validating Configuration Before Running

In the lab directory:

```bash
docker compose config --quiet
docker compose config
```

`config --quiet` catches model and YAML errors. `config` displays the interpolated model so you can verify `service_healthy`, `service_completed_successfully`, and `LAB_INIT_FAIL`.

**Attention:** The lab intentionally displays a dummy password in YAML. In real stacks, `docker compose config` can expose secrets from `environment`, `env_file`, or interpolation sources; never post raw output to public tickets or logs.

If Compose reports `service_completed_successfully` is unsupported, verify `docker compose version` and use a suitable Compose V2 version rather than removing the condition "just to get it running," which would lose the contract waiting on migration success.

### 7.4. Starting the Entire Stack

```bash
docker compose up -d
docker compose ps -a
docker compose logs --no-color db init app
```

On the first run, Docker may pull the image and PostgreSQL initializes the database inside the named volume. Compose processes the dependency graph in order:

1. Create/start `db`.
2. Wait for `db`'s healthcheck to transition to `healthy`.
3. Run `init`. If SQL succeeds, init prints `INIT_SUCCEEDED` and **exits with code 0**.
4. Once successful completion is satisfied, start `app`. App reads the table and prints `APP_STARTED_AFTER_INIT`.

`docker compose ps -a` should show something like:

```text
db    running (healthy)
init  exited (0)
app   running
```

This is an **illustration of expected states**, not exact Docker output; container names, timestamps, and formatting vary by Compose version.

### 7.5. Verifying Init Completed and App Sees the Data

```bash
docker compose logs --no-color init
docker compose logs --no-color app
docker compose ps -a init app
```

Check two milestones:

- `init` logged `INIT_SUCCEEDED` and terminated with **exit code 0**.
- `app` logged `APP_STARTED_AFTER_INIT`, meaning in this lab it successfully read the marker.

You can query the database directly from the `db` container via `psql`:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -c "SELECT id, label FROM bootstrap_marker"
```

Expect the table to contain one row:

```text
 id | label
----+-------
  1 | ready
```

In the lab, querying via the `db` container's socket uses the local authentication setup configured by the PostgreSQL image. In real deployments, verify environment-specific authentication methods and query permissions instead of treating this query pattern as a general security practice.

### 7.6. Testing Re-Execution and Verifying Idempotency

In a lab project containing no real data, stop/remove containers while **keeping the named volume**:

```bash
docker compose down
docker compose up -d
docker compose ps -a
docker compose exec -T db psql -U lab -d labdb \
  -c "SELECT count(*) FROM bootstrap_marker"
```

`count(*)` must still be `1`. That comes from SQL `ON CONFLICT` and `CREATE TABLE IF NOT EXISTS` in the demo job, **not because Compose guarantees once-forever execution**.

Note: `docker compose down` preserves the `db_data` **named volume** by default. Using `down -v` deletes the lab's DB data; do not pass that flag unless you want to wipe data.

## 8. Testing the Failure Path: `init` Exits 17 and Blocks `app`

To observe the failure gate cleanly, the lab provides `LAB_INIT_FAIL`. When set to `true`, the `init` script exits with code `17` **before running SQL**.

### 8.1. Stop the Old Stack, Preserving the Volume

```bash
docker compose down
```

This ensures no leftover `app` container is still running, preventing the illusion that it ran even though the new startup run is blocked at the gate.

### 8.2. Running the Test on Bash

```bash
LAB_INIT_FAIL=true docker compose up -d
docker compose ps -a
docker compose logs --no-color init
```

`up` is expected to **report it could not complete starting the entire graph**, because `init` exited non-zero. Afterward, `ps -a` shows `init` failed and `app` was not started in this run; exact output formatting varies by Compose version.

### 8.3. Equivalent Test on PowerShell

```powershell
$env:LAB_INIT_FAIL = "true"
docker compose up -d
docker compose ps -a
docker compose logs --no-color init
Remove-Item Env:LAB_INIT_FAIL
```

The final command clears the test variable in PowerShell. If your shell session previously held an important value for this variable, save and restore it rather than removing it.

### 8.4. Interpreting the Failure

`init` prints:

```text
SIMULATED_INIT_FAILURE
```

and terminates with code `17`. Compose **cannot consider `service_completed_successfully` satisfied**, even though `db` remains healthy. That is the exact purpose of the gate: preventing the application from relying on an initialization step known to have failed.

**Do not assume the DB lacks the table:** the named volume still holds `bootstrap_marker` from the earlier successful run. The gate checks **success of the job in the current flow**, not the entire historical state of the database.

### 8.5. Restoring the Lab

After observing, unset the simulated failure variable, clean up old containers, and run again:

```bash
docker compose down
docker compose up -d
docker compose ps -a
docker compose logs --no-color init app
```

Once `LAB_INIT_FAIL` is no longer set, `init` exits 0 and `app` starts. If your shell environment still has `LAB_INIT_FAIL=true`, clear or change it before running because shell variables take high precedence in Compose interpolation.

**In real systems:** before retrying, check where the job stopped and what side effects occurred. Never blindly retry a destructive schema migration or a bootstrap job that sends emails/payments unless idempotency has been designed in.

### 8.6. Cleaning Up the Lab

```bash
docker compose down
```

This removes project containers and networks while leaving the `db_data` named volume intact by default. To delete the **lab-only** volume, confirm the exact project and that no data needs keeping, then follow an approved volume cleanup procedure. Never make `docker compose down -v` a habit on stacks with real databases.

## 9. Boundaries `depends_on` Does Not Handle Automatically

### 9.1. Startup Gating vs. Continuous Availability

`depends_on` orchestrates part of the **service creation/startup chain**. Once `app` is running:

- `db` can crash, restart, lose connectivity, or become `unhealthy`.
- Credentials can expire; secret files can be rotated.
- Network disruptions can occur; the DB can fail over to a new primary.
- A previously successful init job **does not prove** the schema remains valid after changes outside Compose.

`service_completed_successfully` **is not** continuous monitoring that "init is still valid" or "app will automatically restart if the DB turns unhealthy." Applications still need timeouts, bounded retries, circuit breakers, graceful degradation, and appropriate readiness checks.

### 9.2. Good Healthchecks Must Measure What the App Needs

`pg_isready` reports whether the database accepts connections, not whether migrations ran. Conversely, `init` exiting 0 does not mean the API is listening on HTTP or a worker is consuming a queue.

A responsible verification chain:

```text
db healthcheck: server accepts connections
          |
          v
init SQL: schema/data bootstrap verified
          |
          v
app startup: app reads schema and starts
          |
          v
app healthcheck: HTTP/readiness/queue connectivity per function
```

These layers complement one another rather than replacing one another.

### 9.3. `--no-deps` Can Bypass the Dependency Contract

A command like:

```bash
docker compose up -d --no-deps app
```

explicitly skips starting dependencies automatically. Do not use it to "work around" a failing init condition in a fresh deployment; `app` could end up running without a DB/schema or in a broken state. This flag is only appropriate when operators know for certain that dependencies were prepared independently and the system performs additional checks.

### 9.4. `docker compose run --rm init` Is Not the Job in the `up` Graph

`docker compose run --rm init` creates a **one-off** container to execute the service command. It may start dependencies per Compose behavior, yet **it should not be treated as proof that the project's `init` succeeded for subsequent `up` runs**.

This command is useful for manual migrations, provided you document who may run it, which migration version runs, which backend is affected, and how to prevent concurrent execution with automated deployments. Avoid re-running a risky migration just to force `app` to start.

### 9.5. Restart Policy Is Not a Migration Retry Policy

These two settings:

```yaml
services:
  init:
    restart: "no"

  app:
    depends_on:
      init:
        condition: service_completed_successfully
        restart: true
```

do not mean the same thing. `init.restart` is the container's restart policy. `app.depends_on.init.restart` controls Compose's reaction to certain Compose-orchestrated operations on the dependency. **Never configure an infinite restart loop to mask a repeatedly failing job**.

### 9.6. Do Not Equate Compose with Distributed Orchestrators

Compose primarily orchestrates containers tied to a single Docker Engine/project. It does not automatically provide distributed locks or singleton job guarantees across multiple hosts/clusters. When moving an architecture to Kubernetes, Swarm, or another platform, re-verify **job semantics, startup ordering, readiness, retries, and migration ownership** for the new tool.

## 10. Common One-Shot Initialization Patterns

| Task | Why Fit for a One-Shot Job? | Success Criteria to Prove |
|---|---|---|
| **Database migrations** | Applies required schema versions before release | Migration framework completes, schema version matches, no SQL errors |
| **Reference data seeding** | Loads roles/currencies/country codes/lookup tables | Unique constraints, upserts, or ledgers prevent duplicate records |
| **Creating buckets/queues/topics** | Dependent services need resources to exist | API returns success or resource already exists with compatible config |
| **Preparing authorized certificates or key material** | App needs files with right permissions/format | Files exist, valid format, restricted read permissions; never print keys |
| **Syncing initial configuration** | Config must be at the right version before app startup | Target version published; rollback/partial failures handled |
| **Running test environment preflight** | Test runner needs DB fixtures and mocks ready | Exits 0 when fixtures are consistent; errors return non-zero |

**Not every task needs a separate job.** Simple applications can initialize schemas at startup if the flow is well-designed and controlled. However, separating migrations into their own job makes success/failure status and deployment ordering easier to observe.

### 10.1. Do Not Confuse with `/docker-entrypoint-initdb.d`

Some database images (such as the official PostgreSQL image) execute initialization scripts only when the **data directory is empty** during initial database creation. That is a different mechanism:

- Those scripts run during **first-time DB bootstrap**.
- Once a named volume contains a database, recreating the container **does not re-run** those bootstrap scripts automatically.
- An `init` service with `service_completed_successfully` is a **separate job in the Compose graph**, which may re-run whenever the job container is replaced depending on the deployment workflow.

Therefore, "volume first-boot" scripts cannot replace versioned application migrations, and conversely a non-idempotent bootstrap step must not be placed in an init job that can run repeatedly.

### 10.2. Split Schema Migrations and Data Backfills When Durations Differ

Adding a column may finish quickly, while backfilling millions of rows can take hours. If the app only requires the new schema and does not strictly need to wait for the entire backfill, split the phases and design release-compatible data handling instead of forcing `app` to block on a long job unnecessarily.

If the app genuinely must wait for backfill completion before reading, gating can make sense, provided you account for CI timeouts, resources, rollbacks, monitoring, and downtime impact.

## 11. Workflow for Handling a Failed Init Job

Do not start by deleting volumes or running `up --force-recreate` repeatedly. Determine **where it failed and whether retrying is safe**.

### 11.1. Diagnostic Steps

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=100 db init app
```

Check:

1. Is `db` healthy? Could the healthcheck have the wrong host/port, user/database, or missing binary?
2. Has `init` **started**, or is it still waiting on `db` healthy?
3. Did `init` **exit (0)** or exit non-zero? Does the exit code reflect an actual SQL/credential error?
4. Does the script use `set -e`, `psql -v ON_ERROR_STOP=1`, and verify critical steps?
5. Did the job partially modify schemas or data? Is there a lock/version ledger or transaction?
6. Was `app` blocked by the gate, or did it start and fail for another reason?
7. Do the Compose CLI version and project name match the expected environment?

### 11.2. Common Failure Table

| Symptom | Possible Cause | Action |
|---|---|---|
| `app` starts before migrations finish | Used short `depends_on` or `service_started` | Use `condition: service_completed_successfully` on the job dependency |
| `init` starts before DB is ready | Missing `service_healthy` or DB healthcheck doesn't measure properly | Add proper healthcheck and condition to `init` |
| `init` runs forever, `app` never starts | Job runs a daemon/infinite sleep or unbounded retry loop | Make job finite with bounded retries/timeouts |
| SQL log shows errors yet `init` exited 0 | Script swallowed error (`|| true`), missing `ON_ERROR_STOP`, wrong exit code | Fix script to propagate error codes |
| `init` exited non-zero, `app` is blocked | Expected behavior of the gate | Read logs, fix root cause, assess partial side effects before retrying |
| `db` healthy yet `psql` migration auth fails | `pg_isready` does not prove permissions/password | Check identity/credentials, scope, and real SQL connectivity |
| `down`/`up` re-runs `init` | Old job container was removed; Compose keeps no permanent once-ledger | Make job idempotent, use migration history/locks |
| Seed inserts duplicate rows on retry | Missing unique keys/upserts/transactions | Design upserts and data constraints |
| Two CI jobs migrate the same DB concurrently | No distributed lock or isolated test environments | Separate DBs/projects or use supported migration locking |
| `init` reads stale secret after rotation | Container not recreated, mount/cache not refreshed | Re-provide secret in a controlled way; verify with auth check without printing value |
| Job exits 0 yet schema is wrong | Command simply echoed success or skipped verification | Add schema/version check driving the exit code |
| `docker compose run --rm init` ran yet `up` still handles `init` | One-off container and `up` graph are not a single global execution | Do not use `run` as a ledger; track migrations in the backend |
| Used `--no-deps app` and app failed | Intentionally skipped dependency startup | Run full graph or verify dependencies are ready outside Compose |

### 11.3. A Safe Retry Strategy

When a job fails:

1. Halt automatic retries if the task has hard-to-reverse side effects.
2. Read logs and exit codes; identify which SQL steps partially succeeded.
3. Verify data/volumes/secrets/networks before making changes.
4. Fix the **actual root cause**: migration script, DB privileges, readiness ordering, or configuration.
5. Use migration ledgers/transactions/locks so retries do not duplicate effects.
6. Intentionally recreate or rerun the **job**, then wait for exit 0 before starting dependents.
7. Run application checks and confirm no inconsistent state remains.

In the lab, you can use `docker compose down` followed by `docker compose up -d` to build a fresh graph over the same named volume. In production, this also stops the database and app, so do not treat it as a general-purpose fix.

## 12. Security, Persistent Data, and Reproducibility

### 12.1. Never Put Real Credentials in YAML or Logs

Passwords in this lab are dummy strings to keep the example self-contained. In real environments:

- Prefer secret managers/Compose secrets and `*_FILE` mechanisms when supported by the image.
- Never hardcode tokens/passwords in `compose.yaml`, `Dockerfile ARG/ENV`, Git-committed migration scripts, or CLI commands saved to shell history.
- Never enable `set -x` around commands using credentials; never print connection strings containing passwords.
- Never expose raw `docker compose config` or `docker inspect` output if configuration holds sensitive values.
- Do not confuse deleting a job container with revoking a secret.

### 12.2. Named Volumes Persist Data; They Do Not Guarantee Backups

In the lab, `db_data` persists independently of job/app container lifecycles. This allows testing idempotency across `down`/`up`. In production, however:

- Named volumes do not automatically provide verifiable backup/restore.
- A broken migration can write corrupted data **into the persistent volume itself**.
- Do not solve a failed migration with `docker compose down -v` unless it is an isolated test environment and you intentionally want to wipe data.
- Perform consistent backups and test restores prior to risky migrations.

### 12.3. CI Must Separate Initialization from Testing

An integration test pipeline typically looks like:

```text
docker compose config --quiet
           |
           v
docker compose up (db -> init -> app)
           |
           v
Verify app healthy / integration tests
           |
           v
Collect logs, test artifacts (no secrets)
           |
           v
Clean up containers/networks/volumes per policy
```

Decide explicitly whether test data should be preserved to investigate failures. For independent CI jobs, use isolated project names and volumes so two jobs never write to the same database. Init jobs **are not automatically serialized across multiple projects** simply by using `service_completed_successfully`.

## 13. Checklist for One-Shot Initialization Implementation

- [ ] The task is genuinely **finite**, not a daemon meant to run continuously.
- [ ] The job is declared as a dedicated **service**, with an explicit `command` and an authoritative exit code.
- [ ] Database/broker dependencies have proper `healthcheck`s and the job uses `condition: service_healthy` where needed.
- [ ] The application depends on the job with **`condition: service_completed_successfully`**, not merely `service_started`.
- [ ] Scripts do not swallow errors, stop on SQL/command failures, and return non-zero exit codes.
- [ ] The job can **re-run safely** or uses a migration version ledger/lock to prevent duplicate effects.
- [ ] I do not expect Compose to guarantee exactly-once execution across recreates, CI runners, or daemons.
- [ ] I know fixing a failed job requires checking side effects before retrying/recreating.
- [ ] `restart: "no"` on the job and `depends_on.restart` are understood as two different concepts.
- [ ] I do not use `required: false` or `--no-deps` to skip a mandatory migration.
- [ ] The app still implements retries/timeouts/readiness checks if dependencies fail **after** the startup gate opens.
- [ ] Images and migration tools match the application's version/schema, without mixing migrations from other releases.
- [ ] Proper backup/restore exists before migrations touching persistent data.
- [ ] No passwords/tokens are printed in production Compose YAML, logs, CI, or image builds.
- [ ] I ran `docker compose config --quiet`, `ps -a`, read logs, and verified exit codes before confirming deployment success.

**Self-Check Questions**

1. What is the difference between `service_started` and `service_completed_successfully` for a migration job?
2. Why does `init` depend on `db: service_healthy`, while `app` depends on `init: service_completed_successfully`?
3. What discrepancy in the Compose graph is caused by a job that prints "Migration failed" and then runs `exit 0`?
4. Why must you use `psql -v ON_ERROR_STOP=1` and propagate shell errors to the exit code?
5. If `init` exited (0), does that guarantee `db` remains healthy at every future moment?
6. Why can `docker compose down` followed by `up` re-run the job even though PostgreSQL's volume preserved data?
7. Is `CREATE TABLE IF NOT EXISTS` enough to make all production migrations idempotent and concurrency-safe?
8. How does `restart: "no"` on a job differ from `depends_on.init.restart: true`?
9. When an init job fails, why should you not immediately delete the named volume to retry?
10. Why does `docker compose run --rm init` not create an exactly-once ledger for subsequent `docker compose up` runs?

## Official References

- [Compose Specification — services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose Specification — services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Compose Specification — services: restart](https://docs.docker.com/reference/compose-file/services/#restart)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [PostgreSQL — psql documentation](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL — pg_isready documentation](https://www.postgresql.org/docs/current/app-pg-isready.html)

**Key takeaway:** Use `service_completed_successfully` to accurately express **"the initialization job must finish with exit code 0 before the app starts"**. Pair `service_healthy` for dependencies requiring readiness, write jobs with reliable exit codes and idempotency, and verify via `docker compose ps -a`, logs, and SQL/application checks. **Compose orchestrates order for a startup run; it does not automatically guarantee exactly-once execution, transactions, migration locks, or continuous availability afterward.**
