# Practicing `stop`, `restart`, and `down` Without Corrupting Data

> **Chapter:** Processes and Graceful Shutdown  
> **Module:** DEVOPS_DOCKER_COMPOSE — Declaring and operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-testing stacks; handling dependencies, secrets, persistent data, and runtime issues.

When maintaining a Docker Compose stack, we routinely run `docker compose stop`, `docker compose restart`, or `docker compose down`. All three commands interrupt running processes, yet **they do not have the same effect on containers, networks, volumes, and data**. Using the wrong command can wipe files stored only in the container's writable layer, cut off in-flight jobs mid-way, or even delete named volumes if `-v` is added unintentionally.

Even when a named volume survives, "data was not deleted" **does not mean** the data was written consistently or backed up for recovery. Safe stopping requires combining three layers:

1. **Processes receive the stop signal and have time to complete critical work.**
2. **Applications/databases use transactions, durable writes, and correctly mounted data paths.**
3. **Operators pick the right command, verify state, and maintain proper backups/restores.**

This lesson explains the exact mechanics of `stop`/`restart`/`down`, walks through a **PostgreSQL + `SIGTERM`-handling worker** lab, and provides an operational workflow suitable for development, integration-testing, and real runtime environments.

## 1. Objectives and Prerequisites

After completing this lesson, you will be able to:

1. Distinguish `stop`, `start`, `restart`, `up`, `down`, `down -v`, and `kill` with respect to container lifecycle and data.
2. Describe the **stop signal → wait window → forced termination** sequence and the roles of `stop_signal` and `stop_grace_period`.
3. Explain the role of PID 1, `exec`, shell traps, and `init: true` for signal forwarding and child reaping.
4. Distinguish data in the **writable layer**, **named volumes**, **bind mounts**, **anonymous volumes**, and **tmpfs** across stops and recreations.
5. Execute a sample PostgreSQL transaction and verify data survives `stop/start`, `restart`, and `down/up`.
6. Practice stopping a worker with a `SIGTERM` handler and read logs to confirm signal delivery.
7. Draft a checklist before stopping databases/workers and design graceful shutdown for active requests and jobs.
8. Identify risks that restart policies, healthchecks, and named volumes **do not solve by themselves**, especially backups and data integrity.

**Prerequisites:** Docker Engine or Docker Desktop running, Docker Compose V2 available with Linux containers enabled:

```bash
docker compose version
docker version
```

The lab uses `postgres:16-alpine` and `alpine:3.20`. Initial execution may require registry access to pull images. All passwords and sample data are **synthetic**; never run these examples against a production database.

## 2. Understanding Safe Shutdown from Docker to the Application

### 2.1. `stop` Does Not Remove the Container

On Linux containers, a stop command such as `docker compose stop SERVICE` typically causes Docker to send the **stop signal** to the container's main process—`SIGTERM` by default unless configured otherwise by the image or service. Docker waits for the process to exit during the allowed window. If the container does not stop in time, Docker may force termination with **`SIGKILL`**.

```text
Operator
   |
   +-- docker compose stop service
   |
   v
Docker Engine sends stop signal (usually SIGTERM)
   |
   v
Does the process in the container catch the signal?
   |
   +-- Yes, handles gracefully
   |      |
   |      +-- Stop taking new work
   |      +-- Commit / roll back active transactions
   |      +-- Ack/nack queues per app semantics
   |      +-- Flush/close resources and exit
   |      |
   |      v
   |   Container stopped
   |
   +-- No, or takes too long
          |
          +-- Stop grace period expires
          |
          v
       Forced termination (SIGKILL)
          |
          v
       Must rely on recovery, transactions, and durable storage
```

**`SIGKILL` cannot be caught by a process to run cleanup.** Thus, an application that only writes data inside a signal handler without crash-recovery capability is still unsafe. You must combine transactions, write-ahead logs where applicable, idempotency, and externalized storage.

### 2.2. Compose Options

```yaml
services:
  worker:
    image: example/worker:demo
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

This snippet is illustrative because `example/worker:demo` is not a real provided lab image. Meaning:

- `stop_signal` picks the right stop signal for the application. Default is typically `SIGTERM` on Linux; some programs or images use a different signal.
- `stop_grace_period` sets the maximum shutdown window before Docker forces termination; Compose typically defaults to **10 seconds** when unspecified.
- Never set `stop_grace_period: 0s` merely to speed up operations on databases or active workers.
- Base wait durations on request, transaction, and job completion times **under realistic load**, while keeping a clear upper bound.

CLI flags like `docker compose stop -t 5` can override the timeout for that single invocation. During operations, verify the flags supported by your Compose version and avoid accidentally applying a timeout shorter than your database runbook requires.

### 2.3. Graceful Shutdown Does Not Guarantee Zero System-Wide Disruption

Compose can stop containers in dependency order and Docker can grant processes time to handle signals, yet **local Compose does not automatically provide load-balancer draining, transaction coordinators, or failover**. HTTP applications must stop accepting new requests; workers must stop pulling new messages; clients need timeouts and retries when backends disconnect briefly.

A well-handled stop signal lowers risk; **it does not promise zero downtime** for a single-instance service.

## 3. PID 1, Shells, and Signals: Why Won't the Program Stop?

### 3.1. Exec Form and Shell Form Are Not Always Equivalent

When launching the app process directly:

```yaml
services:
  api:
    image: example/api:demo
    command: ["my-api", "--config", "/etc/my-api/config.yaml"]
```

Docker can send the stop signal straight to the main process. By contrast, with a shell wrapper:

```yaml
services:
  api:
    image: example/api:demo
    command: ["/bin/sh", "-c", "my-api --config /etc/my-api/config.yaml"]
```

the shell can sit in front as the managing process. Depending on the shell and invocation, signals sent to the shell are **not guaranteed** to reach the child application properly. That can prevent the API from running cleanup before Docker forces termination.

When no shell logic is needed, prefer list-form commands running the app directly. If you must use a shell wrapper for a single main process, consider:

```yaml
services:
  api:
    image: example/api:demo
    command: ["/bin/sh", "-c", "exec my-api --config /etc/my-api/config.yaml"]
```

`exec` replaces the shell with `my-api`, eliminating an unnecessary shell layer between Docker and the application. **Never** place `exec` and expect subsequent cleanup commands in the same shell script to run afterward: the shell has already been replaced.

### 3.2. When a Shell Truly Must Manage Multiple Processes

A PID 1 script must handle stop signals, manage children, and wait for them to finish. Minimal template:

```sh
#!/bin/sh

shutdown() {
  echo "STOP_REQUESTED"
  # Tell child processes to stop intake and wait properly.
  exit 0
}

trap shutdown TERM INT

echo "WORKER_STARTED"
while :; do
  sleep 1 &
  wait
done
```

This example demonstrates only **receiving a signal and exiting**; real applications must meaningfully stop child processes running active jobs. Never mistake a sample script calling `exit 0` for proof that real-world transactions completed.

### 3.3. What Does `init: true` Help With?

```yaml
services:
  worker:
    image: example/worker:demo
    init: true
```

When supported by Docker Engine, `init: true` injects a tiny init process as PID 1 to **forward signals** and reap terminated child processes. It helps programs that spawn child processes, yet **does not turn an app without a shutdown handler into a graceful one**. The app still must stop its own work cleanly.

On Windows containers or specialized runtimes, signals and `init` support can differ from Linux. The lab below intentionally targets **Linux containers**.

## 4. Behavior Matrix for `stop`, `restart`, and `down`

Suppose a container holds three files:

- `/tmp/in-container.txt` inside the **writable layer** (unmounted).
- `/var/lib/postgresql/data/...` inside a **named volume**.
- `/app/output/result.txt` on a **bind mount** pointing to a host directory.

| Command | Container After Command | Writable Layer | Named Volume | Host Bind Mount |
|---|---|---|---|---|
| `docker compose stop` | **Stopped, container kept** | **Kept** | **Kept** | **Kept** |
| `docker compose start` | Starts **the same container** | **Kept** | **Kept** | **Kept** |
| `docker compose restart` | Stops then starts **the same container** | **Kept** | **Kept** | **Kept** |
| `docker compose up -d` | Creates/starts; may recreate if config/image changed | **Depends on whether recreated** | **Kept** if reattaching same volume | **Kept** at host path |
| `docker compose up -d --force-recreate` | Removes/replaces old container with a new one | **Old writable layer lost** | **Kept** if same volume mounted | **Kept** |
| `docker compose down` | **Stops and removes containers**, usually removes project networks | **Lost** | **Kept by default** | **Kept** |
| `docker compose down -v` | Same as `down`, plus deletes command-scoped volumes | **Lost** | **May be deleted** | **Host source files not deleted** |
| `docker compose kill` (default SIGKILL on Linux) | Process terminated without normal graceful stop window | Kept if container is not removed | Kept at mount level, though app may need recovery | Kept at file level, though writes may be partial |

**Key limits to remember:**

1. `stop` and `restart` do not delete writable-layer files because the container **is still the same container**. However, they do not guarantee **in-progress writes** finished cleanly.
2. `down` deletes the container, destroying the old writable layer. Declared named volumes remain by default; data inside them **is not automatically a backup**.
3. `down -v`/`down --volumes` can delete **named volumes declared in the Compose project's `volumes` section** and anonymous volumes attached to removed containers. Volumes marked `external: true` are excluded from this deletion. Never pass `-v` by default when tearing down stacks with valuable data.
4. Anonymous volumes behave differently from named volumes across recreations; some recreates reuse anonymous volumes, whereas `down` followed by `up` does not automatically reattach an old anonymous volume. Never use anonymous volumes for databases needing stable lifecycles.
5. `tmpfs` is ephemeral memory storage; do not expect contents to survive container stops, even across `start`.
6. `down` does not delete host bind sources, though processes inside the container **could have already modified or deleted host files** if mounted writable.

### 4.1. Persistence Does Not Equal Integrity or Recoverability

| Concept | Question Asked | Related Tools / Policies |
|---|---|---|
| **Persistence** | Does data survive replacing the container? | Named volumes / bind mounts / storage backends |
| **Consistency** | Is data in a valid state after stop/crash? | Transactions, WAL, fsync, app shutdown, recovery |
| **Durability** | Are committed writes persisted per DB guarantees? | DB settings, filesystem, storage, write sync |
| **Recoverability** | Can we restore if the volume/host breaks or is deleted? | Consistent backups, tested restores, off-host copies |
| **Availability** | Can requests keep serving when an instance stops? | HA, rolling deploys, reconnects, load balancers |

**Conclusion:** Running `docker compose stop` cleanly does not prove a database has backups; having the right named volume does not stop buggy apps from writing corrupt business data.

## 5. PostgreSQL Data: Why Transactions and Proper Shutdown Matter

### 5.1. PostgreSQL and Active Writes

PostgreSQL uses transactions and a write-ahead log (WAL) to preserve consistency and recover from process/host interruptions under supported storage conditions. On a controlled shutdown signal, the database can complete its required shutdown steps. On `SIGKILL` or power loss, it performs crash recovery at next startup.

However:

- Never treat WAL on the same disk as an independent backup.
- Never treat an uncommitted transaction as successfully saved.
- When an application spans multiple systems (DB plus external queues/APIs), SQL transactions do not automatically cover external side effects.
- Recovery depends on PostgreSQL configuration, filesystem/storage integrity, and failure modes; never claim "zero data loss ever" solely from restarts.

### 5.2. A Safer SQL Operation Needs an Explicit Outcome

```sql
BEGIN;

CREATE TABLE IF NOT EXISTS shutdown_lab (
  id integer PRIMARY KEY,
  note text NOT NULL
);

INSERT INTO shutdown_lab (id, note)
VALUES (1, 'committed-before-stop')
ON CONFLICT (id)
DO UPDATE SET note = EXCLUDED.note;

COMMIT;
```

The lab executes this SQL using `psql -v ON_ERROR_STOP=1`. If the SQL statement fails, you must see the error instead of a script printing "success" and exiting 0. Reusing the same `id` with `ON CONFLICT` also keeps the test idempotent across reruns.

**Do not treat `CREATE TABLE IF NOT EXISTS` as a complete production migration strategy**: a table may exist with an outdated schema. Production requires versioned migration history, locking, and backup/restore procedures.

### 5.3. What Order Should API/Workers and Databases Stop In?

For an application handling live traffic:

1. Stop accepting new requests/jobs or drain the instance from load balancers **if infrastructure supports it**.
2. Allow active requests/transactions to finish or roll back cleanly within the allotted deadline.
3. Stop workers/APIs before stopping the database to reduce tasks trying to write to a shutting-down DB.
4. Stop the database using a valid stop signal and adequate grace period.
5. Verify status and shutdown logs; **never use `kill -9` out of habit**.

Compose uses `depends_on` and typically stops services in reverse dependency order, yet **does not replace** stopping traffic intake or draining jobs in the application. During production maintenance, follow verified runbooks rather than relying solely on Compose ordering.

## 6. Lab: Persistent PostgreSQL Data and a `SIGTERM`-Handling Worker

The lab has two services:

- `db`: PostgreSQL 16 persisting data on named volume `pg_data`, localhost TCP healthcheck, 45-second stop grace period.
- `worker`: Alpine shell running a safe loop, trapping `SIGTERM`, logging **illustrative markers only**, and exiting 0; depends on `db` being healthy.

The lab **does not publish PostgreSQL's port to the host**, uses no real data, installs no extra packages, and executes no external side effects. The YAML password is a dummy test string—never copy it to real projects.

### 6.1. Create a Dedicated Project

Create directory `compose-graceful-data-lab` with this layout:

```text
compose-graceful-data-lab/
  compose.yaml
  backup/
```

On Bash:

```bash
mkdir -p compose-graceful-data-lab/backup
cd compose-graceful-data-lab
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-graceful-data-lab/backup
Set-Location compose-graceful-data-lab
```

### 6.2. Create `compose.yaml`

```yaml
name: compose-graceful-data-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-real-password
      POSTGRES_DB: labdb
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s
    stop_grace_period: 45s
    restart: "no"

  worker:
    image: alpine:3.20
    init: true
    command:
      - /bin/sh
      - -c
      - |
        trap 'echo WORKER_RECEIVED_SIGTERM; echo WORKER_EXITED_GRACEFULLY; exit 0' TERM
        echo WORKER_STARTED
        while :; do
          sleep 1 &
          wait
        done
    depends_on:
      db:
        condition: service_healthy
    stop_grace_period: 15s
    restart: "no"

volumes:
  pg_data: {}
```

**Technical notes:**

- `postgres:16-alpine` stores primary data at `/var/lib/postgresql/data` in this setup. Never change the mount path without verifying image version specifics.
- Do not force `stop_signal: SIGTERM` on PostgreSQL merely because `SIGTERM` is Docker's usual default: the official PostgreSQL image may set its own stop signal (often `SIGINT` for fast controlled shutdown). Inspect the image/container's effective signal and DB engine docs before overriding.
- `POSTGRES_PASSWORD` here is a **public dummy lab value**. Real environments require proper secrets management; never commit credentials to Compose files or logs.
- `init: true` helps forward signals and reap child processes for `worker`. The shell script still needs `trap` to exit cleanly on signal receipt.
- The `sleep 1 & wait` loop keeps `worker` alive while allowing `wait` to be interrupted by `SIGTERM`; the script logs markers and exits. It is **not a complete production queue-consumer implementation**.
- `restart: "no"` keeps stop tests easy to observe without auto-restart policies immediately bringing containers back up while inspecting stopped states.
- `depends_on: db: condition: service_healthy` ensures `worker` starts after `db` passes its healthcheck during `up`. It **does not guarantee** the DB stays healthy afterward.

CLI examples using trailing `\` line continuations follow **Bash/WSL** syntax. In PowerShell, put `docker compose exec ... psql ... -c "SQL"` on one line or use PowerShell's line-continuation syntax instead of copying Bash's `\`. All single-line `docker compose up/stop/start/restart/down` commands work identically in both shells.

### 6.3. Validate Configuration and Start Up

From the directory containing `compose.yaml`:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps -a
docker compose logs --no-color --tail=30 db worker
```

Expect `db` to reach `healthy` and `worker` to log `WORKER_STARTED`. On first boot, PostgreSQL may take a moment to initialize its data directory; Compose waits for `db`'s health condition before starting `worker`.

If `db` fails to turn healthy, inspect `docker compose logs db` and check the image, host filesystem, timeouts, and volume permissions. Never run `down -v` to "fix" the DB before understanding the cause.

### 6.4. Write a Committed Transaction

Run SQL directly inside the `db` container without publishing port 5432:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "BEGIN; CREATE TABLE IF NOT EXISTS shutdown_lab (id integer PRIMARY KEY, note text NOT NULL); INSERT INTO shutdown_lab (id, note) VALUES (1, 'committed-before-stop') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note; COMMIT;"
```

Expected output reports table creation, insert, and `COMMIT`. Verify:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM shutdown_lab ORDER BY id;"
```

Expected:

```text
 id |         note
----+-----------------------
  1 | committed-before-stop
```

This is a harmless marker proving the data committed inside the database. Never use a single query result to claim backups exist or the system is power-loss safe.

### 6.5. Take a Lab Backup Before Testing Lifecycle Operations

For real databases, having a verified backup is essential before risky changes. In the lab, create a **custom-format dump** to illustrate separating a backup copy from the named volume.

```bash
docker compose exec -T db pg_dump -U lab -d labdb \
  -Fc -f /tmp/labdb-before-stop.dump
docker compose cp db:/tmp/labdb-before-stop.dump ./backup/labdb-before-stop.dump
```

`pg_dump` writes the file to `/tmp` inside the running container; `docker compose cp` copies it out to `./backup/` on the CLI host. Using `cp` avoids redirecting a **binary dump** stream with `>` in Windows PowerShell 5.1, where shell encoding can corrupt binary files.

**Do not confuse copying the file with testing a restore.** In real projects, you must:

- Protect backup files since they may contain sensitive business data.
- Store copies on storage with appropriate retention and access controls, ideally isolated from the primary data's failure domain.
- Verify backup completeness and **test restoring into an isolated database** without overwriting the source database.
- Choose a backup method suited to the DB engine, version, size, and RPO/RTO targets.

`/tmp` is only for short-lived lab exports, never reliable long-term backup storage.

## 7. Testing `stop` and `start`: Keeping the Same Container

### 7.1. Record Container IDs Before Stopping

```bash
docker compose ps -q db
docker compose ps -q worker
```

Save both IDs for comparison. `stop`/`start` do not recreate containers unless another remove/recreate action occurs.

### 7.2. Stop `worker` First and Observe Signal Delivery

```bash
docker compose stop worker
docker compose ps -a worker
docker compose logs --no-color --tail=20 worker
```

Expected logs show `WORKER_RECEIVED_SIGTERM` and `WORKER_EXITED_GRACEFULLY`, while the container shows `exited` or `stopped` depending on display format.

**Meaning:** The worker detected the stop request and ran its sample handler. In real queue applications, you must still verify active messages completed, rolled back, or acked properly—not merely check for a clean log line.

### 7.3. Stop the Database with Graceful `stop`

```bash
docker compose stop db
docker compose ps -a
docker compose logs --no-color --tail=40 db
```

Docker grants PostgreSQL up to `stop_grace_period: 45s`, unless overridden by command flags or external circumstances. Inspect shutdown logs rather than assuming "clean stop" solely because the container left `docker compose ps`.

Official PostgreSQL logs normally show receiving the shutdown request and database system shutdown. Exact wording varies with version, workload, and timing; do not expect every log line to match verbatim.

### 7.4. Start the Same Containers Again

```bash
docker compose start db
docker compose ps -a db
```

Once `db` is healthy, check the marker:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM shutdown_lab ORDER BY id;"
```

The row `committed-before-stop` should still be present. If `psql` fails to connect right after `start`, do not jump to assuming data loss: the database may still be booting. Wait for the healthcheck and logs, then re-run the query.

Start `worker` once DB is ready:

```bash
docker compose start worker
docker compose ps -a
docker compose ps -q db
docker compose ps -q worker
```

Both container IDs should match the IDs recorded earlier. This proves `stop/start` keep **the exact same containers** and existing data volume mounts.

## 8. Testing `restart`: Stopping and Starting the Same Container

The command:

```bash
docker compose restart db
docker compose ps -a db
```

stops and starts the **existing `db` container** using its configured stop mechanics. Once ready, verify:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT count(*) AS row_count FROM shutdown_lab;"
```

Expected `row_count = 1`. The `db` container ID stays unchanged during a normal `restart`, and `pg_data` remains mounted.

### 8.1. `restart` Is Not `recreate`

`docker compose restart` **does not automatically apply** edits in `compose.yaml` such as `environment`, `volumes`, or image tags. After modifying the Compose file, run `docker compose up -d` so Compose compares configs and recreates containers when needed.

This explains why an app can continue using stale environment variables or mounted secret files after `restart`, depending on configuration. For secret rotation, establish a verified source-update and reload/recreate workflow.

### 8.2. Restarting the Database Does Not Guarantee Clients Reconnect Automatically

In the lab, `worker` only logs; it holds no PostgreSQL connections. In real apps, when `db` restarts:

- Open TCP connections can break.
- APIs/workers need bounded retry/reconnect logic and handling for interrupted transactions.
- `depends_on.condition: service_healthy` assists readiness only during Compose-orchestrated startup; it does not keep connections healthy forever.
- Some Compose workflows with `depends_on.<dependency>.restart: true` can restart dependent services where supported, yet **do not replace** application reconnect logic.

Do not restart the database arbitrarily to fix a single client bug when the client itself can be fixed.

## 9. Testing `down` Then `up`: Replacing Containers While Keeping Named Volumes

### 9.1. Stop and Remove Project Containers

```bash
docker compose down
docker compose ps -a
```

`down` normally stops containers in dependency order and **removes** containers and networks managed by the Compose project. For the lab:

- The old `db` and `worker` containers are gone.
- Named volume `pg_data` survives because **`--volumes` was not passed**.
- Backup file `backup/labdb-before-stop.dump` on the host remains intact.
- Any file in the container's writable layer (such as temporary `/tmp/labdb-before-stop.dump`) vanished with the old container.

Inspect Docker volumes:

```bash
docker volume ls
```

The actual volume name usually carries a project prefix like `compose-graceful-data-lab_pg_data`. Do not hard-code physical volume names if the project name changes.

### 9.2. Create Fresh Containers

```bash
docker compose up -d
docker compose ps -a
```

Compose creates new containers and reattaches the existing named volume. PostgreSQL detects the existing data directory and opens the existing database rather than bootstrapping a fresh database from `POSTGRES_*` variables.

Once DB is healthy:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM shutdown_lab ORDER BY id;"
```

`committed-before-stop` should still appear, while container IDs after `down/up` **normally differ** from IDs before `down`. This proves data lives on the volume, not merely in the old container's writable layer.

### 9.3. Why Is `down -v` Dangerous?

**Never run the command below on a stack holding data you need to keep:**

```bash
# DATA-DESTRUCTIVE COMMAND: consider only for isolated labs
# after verifying project name, volumes, and recovery plan.
docker compose down --volumes
```

In this lab, `--volumes` deletes the project-managed named volume `pg_data`. On the next `up`, PostgreSQL initializes an empty data directory **missing the `shutdown_lab` table**. That happens because the volume was deleted, **not** because PostgreSQL "fails to persist data on `down`."

Never use `down --volumes` to troubleshoot healthcheck, permission, or SQL errors on real data. External volumes follow separate rules, yet you should never assume all data is safe when passing `-v`.

### 9.4. Finishing the Lab

Stop and remove containers/networks while **keeping** data for further inspection:

```bash
docker compose down
```

You can retain the lab volume and backup or clean them up separately once certain they are **lab-only resources with no real data**. Never run `docker volume prune` or `docker system prune --volumes` on a shared Docker Engine merely to tidy up one lab.

## 10. Comparing Riskier Ways to Stop

### 10.1. `docker compose kill` and `SIGKILL`

```bash
# DO NOT run against a database holding important data:
docker compose kill db
```

`docker compose kill` defaults to a hard signal on Linux (usually `SIGKILL`). Processes get no time to run stop handlers as they do with `stop`. For PostgreSQL, WAL supports crash recovery after an unclean exit, yet intentionally killing a database is not a routine maintenance practice.

If a container refuses to stop, check logs, verify process/signal/timeout settings, inspect I/O, and only then escalate according to your runbook. Never "try kill just to see" in production.

### 10.2. Expiring `stop_grace_period`

An app that catches `SIGTERM` yet runs a batch longer than the wait window can be forcibly terminated by Docker. The fix is **not merely** raising the timeout:

- Bound the max runtime of a single unit of work.
- Stop claiming new jobs/requests immediately upon signal receipt.
- Save state/checkpoints/transactions for safe retries.
- Size `stop_grace_period` to measured cleanup durations.
- Design idempotency to recover when **forced termination still occurs**.

### 10.3. Do Not Confuse `restart: always` with `docker compose restart`

`restart: always`, `restart: unless-stopped`, and `restart: on-failure` are **Engine policies** reacting when the main process exits under defined conditions. `docker compose restart` is an **explicit operator command** to stop and start a service.

If an operator runs `docker compose stop`, Docker does not immediately relaunch the container just because `restart: always` is set. When the Docker daemon restarts after a manual stop, `always` and `unless-stopped` can diverge: `always` can bring the container back up, whereas `unless-stopped` honors the manual stop. During maintenance, verify the active policy.

### 10.4. Sudden Power Loss Differs from Coordinated `stop`

When a host loses power, processes get no `SIGTERM` or cleanup window. When Docker Engine returns, containers with restart policies may come back up, yet data integrity still relies on transactions, filesystems, storage hardware, and crash recovery. You cannot verify power-loss resilience merely because `docker compose stop` works cleanly.

For high-reliability environments, test recovery in a sandbox, monitor WAL/checkpoints, verify backups, and consider replication/HA. Never pull power or `SIGKILL` a production database just to "prove" resilience.

## 11. Stopping Workers/Consumers Without Losing or Duplicating Work

Consider an order-processing queue worker:

```text
Receive message M
    |
    +--> Begin transaction
    |      |
    |      +--> Write DB
    |      +--> Commit
    |
    +--> Ack message
    |
    +--> Wait for next message
```

If the worker receives `SIGTERM` mid-way, ensure:

1. **Stop pulling new messages** to shrink remaining work.
2. **Complete or roll back** the active message's transaction.
3. **Ack only after durable completion** of required actions per queue/app semantics.
4. If unable to finish in time, let the message requeue/nack per broker mechanics—**never fake an ack to silence errors**.
5. Enforce **idempotency keys** or unique constraints so redelivered messages do not duplicate business side effects.

A shutdown handler logging `WORKER_EXITED_GRACEFULLY` proves only **that the handler ran**, not that any requirement above was met. Real tests must simulate in-flight messages, graceful stops, replays, and inspect DB/queue results.

For consumers with side effects outside the DB—like calling payment APIs—design API transactions, outboxes, and idempotency; Docker Compose does not provide distributed transactions simply by stopping containers in order.

## 12. Runbook for Stopping Stacks with Real Data

Each system has its own policies, yet checking in this order avoids common mistakes.

### 12.1. Before Stopping

1. **Confirm the right environment**: Docker context, Compose project name, `-f`/`--env-file` paths, service, and target host. Never run commands in the wrong project.
2. **Locate where data lives**: `docker inspect` database mounts; verify named volumes, bind sources, and the exact path the app writes to.
3. **Confirm the intended action**: temporary pause (`stop`), process reload (`restart`), image/config update (`up` with possible recreate), or stack teardown (`down`).
4. **Ensure valid backups**: use DB-appropriate tools for consistent backups; verify storage location, access controls, and restore readiness.
5. **Announce and drain traffic/jobs**: pause ingest/dequeue or drain instances via load balancers so no new writes enter while backends stop.
6. **Verify timeouts**: check grace periods for apps/workers and DBs, long-transaction completion, healthchecks, and signal handlers.

Example read-only inspection commands **that avoid exposing secrets**:

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=50
docker compose ps -q db
```

When checking mount/stop settings on a container, query specific fields:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker inspect --format 'stop-signal={{.Config.StopSignal}} state={{.State.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

`.Config.StopSignal` can be empty when using the default; never treat an empty string as "Docker sends no signal." Avoid posting full `docker inspect` or `docker compose config --environment` outputs on public tickets since they can leak credentials or sensitive paths.

### 12.2. During Stop

```bash
# Example order when app/worker depend on db:
docker compose stop worker
docker compose stop api
docker compose stop db
```

`api` here is an **illustrative service in a larger stack**, absent from the two-service lab. In real projects, target only existing services following your dependency graph. Occasionally a worker needs an API to finish tasks; base stop order on real architecture.

Never send `SIGKILL` to every container simultaneously. Read logs after stopping, verify processes exited within grace periods, and mark maintenance status.

### 12.3. When Starting Again

```bash
docker compose start db
# Start apps/workers only after the database is ready,
# verified by healthchecks and functional queries.
```

With `docker compose up -d`, `depends_on.condition: service_healthy` coordinates initial readiness when declared and supported. However, `docker compose start` on an existing container does not apply YAML edits. When changing images, configs, or secrets, follow a deployment workflow **with recreation and backups** rather than `restart` alone.

### 12.4. After the Operation

- Confirm services/processes are `running` and `healthy` per healthcheck.
- Test DB connectivity, check schema/migration version, and run a non-sensitive functional read query.
- Verify workers resume pulling jobs with no missed or duplicated messages.
- Monitor recovery logs, error rates, latency, queue lag, and restart counts.
- Confirm data durability (when recreated) **and** backup/restore compliance.
- Record the action, timestamps, outcome, and rollback/recovery plan.

## 13. Troubleshooting When `stop`/`restart`/`down` Causes Issues

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Container takes very long to stop | Process ignores `SIGTERM`, leftover children, hung I/O, or long transactions | Check PID 1, signals, `stop_grace_period`, and logs |
| `stop` times out and forces kill | Cleanup exceeds deadline or app hangs | Fix shutdown handler, bound jobs, tune grace period properly |
| Worker logs lack `SIGTERM` marker | Shell missed/dropped signal, process exited early, or logs unflushed | Check `command`, `exec`/`init`, traps, and timeouts |
| `restart` ignores new env/image | `restart` only stops/starts the existing container | Apply config with `up -d`, verify recreate |
| Files survive `stop/start` yet vanish on `down/up` | Files lived in old container's writable layer | Mount named volume/bind at the right data path |
| `down/up` loses PostgreSQL schema | Data missed named volume path, used anonymous volume, or changed project/volume name | Check Compose `volumes`, `inspect` mounts, and actual volume names |
| `down -v` wiped the DB | Project-scoped volumes were deleted | Halt changes; restore from backup if available |
| DB logs recovery after abrupt restart | Prior unclean shutdown or host/process kill | Read PostgreSQL logs, verify recovery and consistency |
| API fails DB calls after `restart db` | Stale connection pool lost sockets without reconnecting | Implement retries/timeouts and check readiness after recovery |
| Message processed twice after restart | Inconsistent worker ack or broker redelivery | Use idempotency/transactions/outbox and proper ack order |
| Named volume exists yet data is corrupt | Buggy app writes, failed migration, or transaction bug | Restore from backup if needed; fix logic rather than just restarting |
| Docker daemon boots yet service stays down | Restart policy / manual stop state, or container removed | Inspect `restart`, `stop`/`down` history, and Engine state |
| Host folder empty on Docker Desktop | Data lives in a named volume inside VM/daemon | Use Docker volume tooling and proper backups |
| `psql` fails to connect right after `start` | DB still booting/recovering, not yet healthy | Wait for readiness and inspect logs; never delete volume hastily |

### 13.1. Quick Investigation Flow

```text
Missing data after stop/restart/down?
   |
   +-- Does the old container still exist?
   |      |
   |      +-- Yes --> check process state, mounts, app data path
   |      |
   |      +-- No --> old writable layer is gone
   |
   +-- What mount type holds the file/database?
   |      |
   |      +-- Named volume --> check volume name and project/daemon
   |      +-- Bind mount   --> check host path and permissions
   |      +-- Anonymous    --> was the exact volume reattached?
   |      +-- Tmpfs        --> ephemeral; not preserved across stop
   |
   +-- Data exists yet cannot be read?
          |
          +-- Check DB startup, permissions, schema, recovery logs
          +-- Do not delete volume or run ad-hoc migrations blindly
          +-- If corrupted: execute verified restore procedure
```

### 13.2. Actions to Avoid Before Identifying Root Cause

- Never reflexively run `docker compose down -v` or `docker volume prune`.
- Never edit database files directly inside a volume `Mountpoint` while the DB is running.
- Never repeat `kill -9` to "speed up" stopping transactions.
- Never live-copy a running PostgreSQL data directory expecting a consistent backup.
- Never commit credentials in YAML or share full `docker inspect` output publicly.
- Never change mount paths or major DB versions casually during image upgrades.
- Never assume data is safe merely because a container shows `running`.

## 14. Frequently Asked Questions

### 14.1. "Does `docker compose restart db` wipe the database?"

Normally **no**, provided PostgreSQL stores data in a named volume or bind mount at the right path and nothing else goes wrong. `restart` stops and starts the same container without removing volumes. However, it **can interrupt active transactions and connections**; use graceful shutdown, client reconnects, and proper backups.

### 14.2. "Does `docker compose stop` delete files in the writable layer?"

Not on its own: the container remains, so its writable layer remains. Those files can be lost when the container is **removed/recreated**, such as after `down`/`up`, because the writable layer belonged to the old container. Never store important uploads or databases in the writable layer.

### 14.3. "Does `docker compose down` delete named volumes?"

**Not by default.** `down` removes project-managed containers and networks while declared named volumes normally survive. However, `down --volumes` can delete project-scoped named volumes. External volumes follow separate rules. Always check Docker context, project name, and real data before running teardown commands.

### 14.4. "If we have a named volume, can we kill the DB with `SIGKILL` anytime?"

No. Volumes preserve file lifecycles across container replacements; they **do not guarantee** active writes committed or backups exist. PostgreSQL has WAL/crash recovery, yet that does not replace proper shutdowns or data-recovery planning.

### 14.5. "Do we need to stop the Docker daemon to test `unless-stopped`?"

Not in this lab. Restarting the daemon on a shared host can disrupt other projects. To test `always`/`unless-stopped` across daemon restarts, use an isolated test machine/VM and follow Docker administration runbooks.

### 14.6. "Why did `docker compose restart` fail to update environment variables?"

Because it restarts the **existing container** using its current container configuration. To apply changes from `compose.yaml` or update images, run `docker compose up -d` to inspect the model and recreate when needed; always account for writable layers and volumes before recreating.

## 15. Pre- and Post-Stop Checklist

- [ ] I selected the right Docker context, Compose project, and target service.
- [ ] I know whether I need **`stop`**, **`restart`**, **`up`/recreate**, or **`down`** and understand their differences.
- [ ] I **never** pass `down -v` when data must be kept or without verified backups/restores.
- [ ] Critical application/database data lives on a volume/bind mount **at the exact right path**, not the writable layer.
- [ ] Consistent backups exist under a retention policy and can actually be restored—not just "the volume is still there."
- [ ] Processes receive the stop signal and run graceful handlers; PID 1, shells, and children are structured properly.
- [ ] `stop_grace_period` covers critical cleanup within bounds; `SIGKILL` is not the default for DB maintenance.
- [ ] Workers stop taking new jobs and handle acks/rollbacks/idempotency and message replay semantics.
- [ ] APIs stop taking new traffic at shutdown, or use proper infrastructure draining.
- [ ] Databases and dependent services have a verified startup and shutdown order.
- [ ] I know `restart` does not reload updated Compose config; recreating can discard the writable layer.
- [ ] Restart policies do not fix corrupt data, unhealthy probes, or application logic bugs.
- [ ] I checked logs, Docker container status, healthchecks, and exit codes rather than only "is it running."
- [ ] After startup, I verified a non-sensitive DB query or functional check succeeded.
- [ ] I monitored queue lag, retries, connection errors, and transaction state afterward.
- [ ] I avoided leaking secrets, editing volume filesystems directly, or pruning Docker volumes outside project scope.

**Self-Check Questions**

1. Why does `stop/start` keep the writable layer while `down/up` typically loses the old writable layer?
2. How does Docker's signal-and-timeout stop sequence proceed? What can happen after the grace period expires?
3. Why can `/bin/sh -c "my-app"` handle signals differently from `exec my-app`?
4. What does `init: true` help a container process with, and why does it not replace a shutdown handler?
5. Why is inserting one PostgreSQL row in a transaction and seeing it after `restart` insufficient proof that you have a backup?
6. If you run `docker compose down -v` on a PostgreSQL stack using a named volume, what specific risk must you warn against?
7. Why can a worker process the same message twice after restarting even with graceful shutdown enabled?
8. What is the difference between `docker compose restart` and `docker compose up -d` after changing an image or environment variable?
9. Why should you stop workers/APIs from taking new requests before stopping PostgreSQL?
10. After a database restarts, why do APIs still need retry/reconnect logic despite `depends_on: condition: service_healthy`?
11. Why should you not directly copy a running PostgreSQL data directory and treat it as a valid backup?
12. When a container stop hangs past its expected duration, what should you inspect before resorting to `SIGKILL`?

## Official References

- [Docker Compose CLI — stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Compose CLI — start](https://docs.docker.com/reference/cli/docker/compose/start/)
- [Docker Compose CLI — restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — cp](https://docs.docker.com/reference/cli/docker/compose/cp/)
- [Compose Specification — services: stop_grace_period, stop_signal](https://docs.docker.com/reference/compose-file/services/#stop_grace_period)
- [Compose Specification — services: init](https://docs.docker.com/reference/compose-file/services/#init)
- [Compose Specification — services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker — Stop containers](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker Engine — Volume storage](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [PostgreSQL — Reliability and Write-Ahead Log](https://www.postgresql.org/docs/current/wal-reliability.html)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)

**Takeaway:** `stop` stops the **existing container**, `restart` stops and starts **that same container**, and `down` stops **and removes** project containers and networks while usually keeping named volumes; `down -v` can wipe volume data as well. Safe shutdown begins with **`SIGTERM`, a grace period, and a proper handler**, continues with **proper transactions and storage**, and ends with **data verification plus backup/restore**. Never equate "the container stopped," "the volume still exists," and "the data is guaranteed uncorrupted."
