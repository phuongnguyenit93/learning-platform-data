# Changing Accounts or Configuration Without Confusing It with Data Re-Initialization

In Docker Compose, editing a `POSTGRES_PASSWORD` or `POSTGRES_USER` line in `compose.yaml` and running `docker compose up -d` **does not mean PostgreSQL will automatically update passwords or recreate accounts in a database that already contains data**. The official PostgreSQL image's variables are primarily used during **the very first initialization of the database cluster**. Once the data directory already contains a valid cluster, subsequent starts generally **skip initialization**, regardless of whether the container was restarted or recreated.

This is a frequent source of confusion: operators see the new environment variable in `docker compose config` or `docker inspect`, yet applications still authenticate only with the old password; or they change `POSTGRES_DB`, do not see the new database, and think they must delete the volume to "reset." Deleting data to apply account changes is the wrong approach and can cause irreversible data loss.

This lesson belongs to the **Database and Initialization** chapter in module **DEVOPS_DOCKER_COMPOSE**. We will distinguish **bootstrap configuration, persistent state inside volumes, and runtime configuration**, practice changing passwords inside PostgreSQL rather than via init variables, create an additional role with least privilege, verify server parameter changes while preserving data tables, and outline safe workflows for multi-container stacks with services, networks, volumes, environment variables, healthchecks, and secrets.

> Illustrative scope: official `postgres:16-alpine` image, Docker Compose V2, dev/integration-test environments. Commands with sample passwords are strictly for isolated labs. Do not apply verbatim to production databases, and never copy real passwords into YAML, shell history, or CI logs.

## 1. Three Layers Commonly Confused When Managing Compose Databases

A database service has at least three state layers:

```text
           compose.yaml / .env / secrets
             │          │          │
             └────── container configuration ──┐
                                               │
                    docker compose up -d       │
                              │                │
                              ▼                ▼
                      PostgreSQL container
                       entrypoint/startup
                              │
                  Does PGDATA have a cluster?
                        │              │
                       No             Yes
                        │              │
                        ▼              ▼
                 initdb + role/db      Skip initdb
                 + init scripts        and init scripts
                        │              │
                        └──────┬───────┘
                               ▼
                      Uses cluster inside
                       named volume pgdata
                               │
                               ▼
                     PostgreSQL runtime:
                 roles, grants, DBs, tables,
                   server parameters, logs
```

**Layer 1 — Container configuration:** `environment`, `env_file`, `command`, `volumes`, and `secrets` used by Compose to build the container. These values can change when Compose applies updated configurations and recreates the container.

**Layer 2 — Persistent PostgreSQL state:** roles, password verifiers, databases, tables, data, privileges, and configuration files inside the data directory. When a **named volume** is mounted at the right path, this state persists across container replacements.

**Layer 3 — Active runtime parameters:** e.g., `max_connections`, log levels, timeouts, `pg_hba.conf`, settings passed via server command line or config files. Some parameters change via reload/SQL; others require restarting the PostgreSQL process. Runtime changes do not mean deleting the cluster.

| What Are You Changing? | Proper Mechanism to Take Effect | Need to Re-Init Cluster? |
| --- | --- | --- |
| Existing role's password | `\password <role>` in `psql` or `ALTER ROLE` per security workflow | **No** |
| Role names, new roles, privileges | `CREATE ROLE`, `ALTER ROLE`, `GRANT`/`REVOKE` | **No** |
| Creating additional databases | `CREATE DATABASE` and granting privileges | **No** |
| `POSTGRES_PASSWORD` after PGDATA exists | Updates container env only; **does not change DB password** | **No**, and changing env alone is insufficient |
| `POSTGRES_USER`, `POSTGRES_DB` after first init | Does not automatically create/rename old roles or databases | **No**, use SQL |
| Log levels, connection limits, runtime parameters | Change `postgres -c ...`, config files, or SQL; reload or restart depending on parameter | **No** |
| Cluster locale/encoding, `initdb` options | Requires constraint analysis and potentially a **new cluster + planned migration/restore** | Never "reset" casually |
| PostgreSQL major version | Follow supported upgrade procedures like `pg_upgrade` or dump/restore | Never just bump image tag and run |

## 2. How the Official PostgreSQL Image Initializes Data on First Run

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: "lab-first-boot-1"
      POSTGRES_DB: appdb
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

With `postgres:16-alpine`, the default data directory corresponds to `/var/lib/postgresql/data`. On a **fresh named volume without a cluster**, the entrypoint prepares the PostgreSQL cluster, sets up the initial admin role/database from the variables, and executes init scripts if present. Roles of the variables:

- `POSTGRES_USER`: name of the superuser created at **bootstrap**; defaults to `postgres` if omitted. Not a declaration creating a new app user on every start.
- `POSTGRES_PASSWORD`: initial password for `POSTGRES_USER` when creating a new cluster. Not a continuous password manager.
- `POSTGRES_DB`: initial database created during bootstrap (defaults based on `POSTGRES_USER` if omitted). Not a database list synchronized on every recreate.
- `POSTGRES_INITDB_ARGS`: flags for `initdb`, effective only when creating a new cluster; can determine properties not easily changed afterward.
- `POSTGRES_HOST_AUTH_METHOD`: affects initial host authentication rules generated by the entrypoint; never set `trust` in real environments to bypass passwords.

Once the volume holds a cluster, the entrypoint normally detects it and logs a message like:

```text
PostgreSQL Database directory appears to contain a database; Skipping initialization
```

It **does not** re-run `initdb`, does not recreate the default database, and does not apply a new password just because environment variables changed. Thus:

```text
First run:       PGDATA empty → bootstrap → appdb + initial role + password
Subsequent runs: PGDATA has data → start existing cluster → keep saved state
```

### `/docker-entrypoint-initdb.d` Files Are Also Bootstrap-Only

The official PostgreSQL image can run `*.sql`, `*.sql.gz`, and supported shell scripts in `/docker-entrypoint-initdb.d/` **when the cluster is initialized for the first time**.

Sample mount configuration:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./init-sql:/docker-entrypoint-initdb.d:ro
```

This is an **illustrative snippet**; full environment settings, volume definitions, and the `./init-sql` folder are needed in an actual project. Adding new SQL files to `init-sql` after the volume already contains a cluster **does not make those files run automatically on the next `up`**. For existing data, use versioned migration tools and controlled execution.

If an init script fails during bootstrap and the entrypoint exits partway, the next start may see a non-empty data directory and skip remaining scripts. Do not resolve this by deleting a volume holding real data; inspect logs, check schema state, and convert needed steps into safely repeatable migrations.

## 3. Distinguishing Compose Restart, Recreate, and "Re-Initialization"

| Command or Action | What Typically Changes | What **Does Not Happen Automatically** |
| --- | --- | --- |
| `docker compose restart db` | Stops and starts the existing container | Does not reload new YAML/env/mounts; does not delete named volumes |
| `docker compose up -d db` | Reconciles config; recreates container if needed | Does not delete or re-initialize the database stored in the volume |
| `docker compose up -d --force-recreate db` | Forces a new container from current config | Does not delete named volumes by default |
| `docker compose down` then `up -d` | Removes/recreates containers and project network | Does not delete regular managed named volumes |
| `docker compose down --volumes` | Can delete managed named volumes and anonymous volumes | **Not** a safe way to change passwords |
| Editing `POSTGRES_PASSWORD` in Compose | Updates env source for recreated container only | **Does not** update role verifier stored inside PostgreSQL |
| Editing files under `/docker-entrypoint-initdb.d` | Changes host init script source | **Does not** re-run scripts if cluster already exists |
| `ALTER ROLE` in PostgreSQL | Updates role metadata/credentials inside database | Does not automatically update client app env/secrets |

A **named volume** usually takes a physical name tied to the Compose project, e.g., project `db-lifecycle-lab` with logical volume `pgdata` uses `db-lifecycle-lab_pgdata`. If you change `-p`, switch Docker contexts, rename the volume, or change the mount target, you may see a brand-new cluster because **you pointed to a different storage location**, not because PostgreSQL "wiped data."

To know which volume is active, inspect both the effective configuration and the container's actual mounts, rather than looking solely at `docker compose ps`.

## 4. Lab: Changing Environment While Preserving the PostgreSQL Cluster

This lab has two services in a dedicated project:

- `db`: PostgreSQL 16 storing data in named volume `pgdata`, without publishing the database to the host.
- `probe`: a container with `psql` to test connections **over TCP from another service** on the same network. It stores no PostgreSQL data and holds no passwords in its environment.

In the lab, we create a marker table and read-only role, change the admin role's password, alter a PostgreSQL log parameter, and prove data survives recreation. All `lab-*` passwords are training values, **never for real data**.

### Step 1 — Create `compose.yaml`

Create a new directory dedicated to this lesson and save:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: "lab-first-boot-1"
      POSTGRES_DB: appdb
    command: ["postgres", "-c", "log_min_messages=warning"]
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

  probe:
    image: postgres:16-alpine
    command: ["sh", "-c", "exec sleep 3600"]
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend: {}

volumes:
  pgdata: {}
```

Key points before running:

1. `postgres:16-alpine` pins the major version in the lab. Upgrading major versions on real databases requires a dedicated upgrade plan, **not just bumping the tag number**.
2. `pgdata` is a **named volume**, not `./pgdata` in the project folder. Mounting to `/var/lib/postgresql/data` matches this PostgreSQL 16 image's data directory.
3. `probe` reuses the same image only because it ships with `psql`; its command is `sh -c exec sleep`, **running no database server** and receiving no data volume.
4. Both share the `backend` network so `probe` can reach hostname `db` and container port `5432`. No `ports:` mapping is required.
5. Healthcheck `pg_isready` checks whether PostgreSQL accepts connections; **it does not verify application passwords, schema validity, or role `GRANT`s**.
6. Never put passwords into application logs or print full `docker compose config` output in public pipelines. The lab uses illustrative passwords; real projects should provision via secret stores.

### Step 2 — Validate Configuration and Start the Stack

From the directory containing `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p db-lifecycle-lab -f compose.yaml config --quiet
docker compose -p db-lifecycle-lab -f compose.yaml up -d
docker compose -p db-lifecycle-lab -f compose.yaml ps
```

Expect `db` to initialize and turn healthy; `probe` starts after the healthcheck. If the image is not cached locally, Docker pulls it first. If `db` fails to turn healthy, run:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml ps -a
docker compose -p db-lifecycle-lab -f compose.yaml logs --tail=80 db
```

On a fresh volume, logs typically show `initdb` milestones and bootstrap completion. Logs can contain sensitive operational details; never publish raw logs from real databases.

### Step 3 — Create Data That Must Persist Across Recreation

Inside container `db`, use `psql` over the local Unix socket for **lab administration**. With this image and default bootstrap settings, local socket connections normally work without passing a password on the CLI. If you change `pg_hba.conf` or authentication policies, authenticate appropriately for that environment.

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -v ON_ERROR_STOP=1 \
  -c 'CREATE TABLE IF NOT EXISTS public.lab_marker (id integer PRIMARY KEY, note text NOT NULL);'

docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO public.lab_marker (id,note) VALUES (1,'persisted') ON CONFLICT (id) DO UPDATE SET note=EXCLUDED.note;"

docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'TABLE public.lab_marker;'
```

Expect record `id=1` with `note=persisted`. `ON CONFLICT` prevents duplicate rows if the lab write repeats. Always inspect actual SQL results; `up -d` exiting `0` does not prove data was written.

If using PowerShell, Bash `\` line continuations do not apply verbatim; place commands on a single line or use PowerShell's line continuation syntax. The SQL statements themselves work as literal text.

### Step 4 — Verify Initial Credentials Over TCP from `probe`

Run a command prompting interactively for the password (never putting passwords in the command string):

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -p 5432 -U postgres -d appdb -W \
  -c 'SELECT current_user, current_database();'
```

Enter lab password `lab-first-boot-1` at the prompt. Expect connection success returning `postgres` and `appdb`. Depending on your terminal, typed characters will not echo.

**Why pass `-h db` and `-W`?** `-h db` forces the client to connect **over TCP to service `db`**, simulating how an app container calls the database. `-W` instructs `psql` to prompt for a password. Running `psql` over a Unix socket inside the DB container uses local authentication rules that can differ from external TCP authentication, leading to misleading password test conclusions.

### Step 5 — Change Only `POSTGRES_PASSWORD` in the Compose File

In `compose.yaml`, change only the line:

```yaml
POSTGRES_PASSWORD: "lab-first-boot-2"
```

Keep `volumes`, project name, image, and `POSTGRES_DB` unchanged. Apply the change to `db` via controlled recreation:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml config --quiet
docker compose -p db-lifecycle-lab -f compose.yaml \
  up -d --no-deps --force-recreate db
docker compose -p db-lifecycle-lab -f compose.yaml ps -a
docker compose -p db-lifecycle-lab -f compose.yaml logs --tail=50 db
```

**Critical expectation:** the entrypoint detects an existing cluster in the data directory, so it **skips re-initialization**. Table `lab_marker` remains intact, and PostgreSQL **still retains the previous real password for role `postgres`**.

Verify the table:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'TABLE public.lab_marker;'
```

Once `db` is ready, run the `psql -h db ... -W` command from Step 4 twice: entering the password **present only in YAML** (`lab-first-boot-2`) will **be rejected** under these lab conditions, whereas the old password (`lab-first-boot-1`) still works. When evaluating a login failure, confirm the database is healthy and you are connecting to the right service so you do not confuse `connection refused` with `password authentication failed`.

This directly proves that **changing environment variables does not change accounts inside the cluster**. `docker compose restart db` does not even apply the new env; `--force-recreate` updates the container's env **without altering state saved in the volume**.

### Step 6 — Change the Password Properly Inside PostgreSQL

To synchronize PostgreSQL's password with the new test value, open interactive `psql` inside `db`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec db \
  psql -U postgres -d appdb
```

At the `psql` prompt, type:

```psql
\password postgres
```

Enter `lab-first-boot-2` twice when prompted, then quit:

```psql
\q
```

`\password` is a **`psql` meta-command** that updates a role's password interactively rather than embedding plaintext inside SQL recorded in shell history or process arguments. In production, you still need to protect terminals, transport channels, role privileges, audits, and secret stores; suppressing prompt echo alone does not eliminate all risks.

Retry over TCP from `probe`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -p 5432 -U postgres -d appdb -W \
  -c 'SELECT current_user, current_database();'
```

Now `lab-first-boot-2` succeeds, while the old password is rejected for new connections per the lab's password authentication policy. The database, tables, and rows remain intact; no `initdb` or volume deletion occurred.

**Never run this directly against a real database's superuser as a copy/paste habit.** In production, schedule credential changes, inventory clients using the role, prepare new secrets, handle connection pools, and ensure fallback admin recovery paths.

## 5. Creating or Modifying Application Accounts After Data Exists

### Renaming `POSTGRES_USER` Does Not Create a New Role

Suppose a database initially initialized with `POSTGRES_USER: postgres`. Later you edit:

```yaml
environment:
  POSTGRES_USER: app_user
```

Once the named volume holds a cluster, the entrypoint **does not re-run** superuser creation to create `app_user`. Moreover, changing this variable can break healthchecks or operational scripts expecting role `postgres`, even though the database server keeps running. Never treat editing this variable as a way to provision application accounts.

Instead, use administrative SQL for roles. A principled example:

```sql
CREATE ROLE report_user LOGIN;
GRANT CONNECT ON DATABASE appdb TO report_user;
GRANT USAGE ON SCHEMA public TO report_user;
GRANT SELECT ON TABLE public.lab_marker TO report_user;
```

These statements **create a least-privilege lab role** rather than handing superuser privileges to every application. Before running, verify the role does not already exist; `CREATE ROLE` errors if the name is taken. In automated environments, use migration/provisioning tools with state checks and execution history rather than unguarded manual SQL reruns.

### Hands-On Exercise: Creating a Read-Only Role with Its Own Password

Open `psql` on `appdb` using the lab admin role:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec db \
  psql -U postgres -d appdb
```

Inside `psql`, run:

```psql
CREATE ROLE report_user LOGIN;
\password report_user
GRANT CONNECT ON DATABASE appdb TO report_user;
GRANT USAGE ON SCHEMA public TO report_user;
GRANT SELECT ON TABLE public.lab_marker TO report_user;
\du
\q
```

`\password report_user` prompts for a test password of your choice (distinct from the superuser account). Then test TCP connectivity from `probe`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -U report_user -d appdb -W \
  -c 'SELECT id, note FROM public.lab_marker;'
```

Expect the role to read `persisted` while lacking write privileges unless explicitly granted. On fresh databases, default privileges can vary by cluster version/policy; test the role with real required SQL and review `PUBLIC` grants when security-critical.

**Note:** `GRANT SELECT ON TABLE public.lab_marker` applies only to that existing table. If an application needs read access to future tables as well, configure `ALTER DEFAULT PRIVILEGES` scoped to the **table-creating role** and schema rather than assuming a current `GRANT` propagates automatically.

### Changing a Role's Password Without Recreating the Cluster

If `report_user` already exists, you do not need to touch `POSTGRES_USER` or create a new volume. Run `\password report_user` from an appropriately privileged `psql` session, then update client secret/configs using that role and test new connections.

Changing a password **does not necessarily terminate already-authenticated open sessions**. Connection pools may continue using existing sessions until reconnect; therefore, test both **fresh connections** and behavior after pools cycle connections. Avoid declaring success solely because a long-lived connection still processes requests.

## 6. Changing `POSTGRES_DB`, Creating New Databases, or Altering Bootstrap Settings

### Changing `POSTGRES_DB` Does Not Automatically Create a Second Database

Suppose you change `POSTGRES_DB: new_appdb` on service `db` after `appdb` already holds data. That change does not tell PostgreSQL to create `new_appdb` on the existing volume. If an app switches its URL to `new_appdb` before the database is created, it can fail with:

```text
FATAL:  database "new_appdb" does not exist
```

When a new database is genuinely needed, run administrative SQL in a `psql` session **connected to another database**, e.g.:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d postgres \
  -c 'CREATE DATABASE new_appdb;'
```

This SQL errors if the database already exists; check `\l` or query catalogs before re-running. `CREATE DATABASE` creates a **new empty** database; it does not migrate tables/data from `appdb`. Renaming requires `ALTER DATABASE ... RENAME TO ...` subject to role, active-session, and dependency constraints; moving data requires a dedicated migration or backup/restore plan.

### `initdb` Properties Cannot Be Changed by Environment Variables Alone

Cluster-level attributes such as encoding/locale and initialization flags are fixed during `initdb`. Changing `POSTGRES_INITDB_ARGS` on an existing cluster does not re-apply them to existing databases. For changes affecting storage layout, collations, extensions, or major versions, verify direct PostgreSQL support and plan an upgrade/migration. **Never delete PGDATA hoping "new configs will auto-apply," because that deletes the old cluster.**

## 7. Changing Runtime Parameters While Keeping Data Intact

Unlike bootstrap variables, PostgreSQL has **server parameters** read when the server starts or reloads. In the lab, `db`'s `command` is:

```yaml
command: ["postgres", "-c", "log_min_messages=warning"]
```

Check the active setting via SQL:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'SHOW log_min_messages;'
```

Next, update `command` to:

```yaml
command: ["postgres", "-c", "log_min_messages=notice"]
```

Apply the change by recreating only the database container in the lab:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml config --quiet
docker compose -p db-lifecycle-lab -f compose.yaml \
  up -d --force-recreate --no-deps db
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'SHOW log_min_messages;'
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'TABLE public.lab_marker;'
```

Expect `SHOW log_min_messages` to switch from `warning` to `notice`, while `lab_marker` and record `persisted` remain intact. This is a **server startup-flag configuration change**, not re-bootstrapping the database.

### Not Every Parameter Applies the Same Way

PostgreSQL groups parameters with distinct semantics:

| Change Type | Example | How to Apply Properly |
| --- | --- | --- |
| Session-level setting | `SET statement_timeout = '5s';` | Applies to the current session per SQL semantics; does not affect global bootstrap. |
| Role/database defaults | `ALTER ROLE app_user SET ...` / `ALTER DATABASE ... SET ...` | Usually affects new sessions or when sessions apply defaults per setting semantics. |
| Reloadable file parameters | Certain log settings, client auth rules | Edit source then run `SELECT pg_reload_conf();` or send reload per procedure. |
| Restart-required parameters | E.g., `max_connections` | Requires a controlled PostgreSQL restart; reload alone is insufficient. |
| `postgres -c` flags from Compose | E.g., `log_min_messages=notice` in lab | Apply updated `command` via container recreation; `docker compose restart` does not re-read YAML. |
| `initdb`/cluster storage attributes | Locale/encoding or specific cluster layout | Cannot be changed via simple reload/restart; requires evaluation and separate migration. |

To see where a parameter comes from and whether a restart is pending:

```sql
SELECT name, setting, context, source, pending_restart
FROM pg_settings
WHERE name IN ('log_min_messages', 'max_connections', 'statement_timeout')
ORDER BY name;
```

`context` shows the change scope (`postmaster`, `sighup`, `user`, ...); `source` reveals whether the active value comes from defaults, config files, command-line flags, or overrides. `pending_restart` indicates whether an edited setting is waiting for a restart where applicable. Inspect **the effective value inside the database**, not just `postgresql.conf` or `docker compose config`.

`ALTER SYSTEM` writes parameters to `postgresql.auto.conf` inside `PGDATA`; those changes persist across recreates because the data directory is persistent. However, if the same parameter is also passed via `postgres -c` on the command line, **the command-line value takes precedence**. When a setting behaves unexpectedly, inspect `pg_settings.source`, config files, and the actual container command before making further edits.

## 8. Verifying Volumes and Avoiding False "Lost Database" Errors

When an app reports missing tables or roles, never assume PostgreSQL wiped data. Verify you are attached to the **right volume and right cluster**:

```bash
docker context show
docker compose -p db-lifecycle-lab -f compose.yaml ps -a
docker volume inspect db-lifecycle-lab_pgdata
docker compose -p db-lifecycle-lab -f compose.yaml ps -q db
```

Take the real container ID from the last command and plug it in:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Look for the mount with `Destination=/var/lib/postgresql/data` and check `Name`/`Source` matches named volume `db-lifecycle-lab_pgdata`. `CONTAINER_ID` is a placeholder; do not run it literally. On Docker Desktop, the Engine-reported mountpoint may live inside the VM; **there is no need and you should never manually edit internal daemon data directories**.

Verify SQL state:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb \
  -c 'SELECT current_database(), current_user;'

docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb \
  -c 'TABLE public.lab_marker;'
```

Common causes of false alarms:

- **Changed `-p`/project name:** `dev_pgdata` and `test_pgdata` are two distinct named volumes under default naming rules.
- **Changed volume source/name:** switching `pgdata:/var/lib/postgresql/data` to `new_pgdata:/var/lib/postgresql/data` attaches a different volume.
- **Changed mount target or `PGDATA`:** the entrypoint may see an unclustered path and initialize a new location. Old data may still exist, just unmounted or unread at the new path.
- **Different Docker context/daemon:** the same `compose.yaml` does not transfer volumes between laptops, Docker Desktop VMs, remote Engines, or CI runners.
- **Changed image major version:** data formats have compatibility rules; bumping major image tags is not a routine env edit.
- **Changed database URL in app:** the app may connect to a different database on the same server, seeing an empty schema while the old cluster remains untouched.

If data appears missing, **halt destructive actions and inventory volumes/backups** before running fresh creation commands. Never try `docker volume prune` or `down -v` to "fix missing data."

## 9. Healthchecks, Dependent Services, and Real Verification

In Compose, a database may define a healthcheck:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U postgres -d appdb"]
  interval: 5s
  timeout: 3s
  retries: 15
```

`pg_isready` reports whether the server accepts connections at the protocol level; it **does not** verify new passwords, role privileges, required tables/extensions, or migrated schemas. Thus `condition: service_healthy` lets an app start after the server is up, yet the app can still encounter:

```text
FATAL:  password authentication failed for user "app_user"
FATAL:  database "appdb" does not exist
ERROR:  permission denied for table ...
ERROR:  relation "..." does not exist
```

In integration testing, after `db` is healthy, execute a **real query using the app's account and endpoint**, such as from `probe`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -U report_user -d appdb -W \
  -v ON_ERROR_STOP=1 -c 'SELECT count(*) FROM public.lab_marker;'
```

If this succeeds, you verified DNS `db`, container port `5432`, role authentication, table privileges, and actual data. A production app still needs migration-version checks, transaction handling, and dependency checks; implement retry/reconnect because the database may restart or be recreated after the app is already running.

**Never put passwords in healthcheck commands**, shell history, or URI logs. If a healthcheck genuinely needs authentication, use a restricted role and secure credential mechanism; remember `docker inspect` exposes healthcheck commands and outputs.

## 10. Rotating Credentials in Multi-Service Stacks and Managing Secrets

### Do Not Treat Bootstrap Variables as a Password-Rotation API

The PostgreSQL image supports file-backed variants of several bootstrap variables, e.g.:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_admin_password
    secrets:
      - pg_admin_password
    volumes:
      - pgdata:/var/lib/postgresql/data

secrets:
  pg_admin_password:
    file: ./local-secrets/pg_admin_password

volumes:
  pgdata:
```

This is a **secret-provisioning pattern example**, not the main lab file: `./local-secrets/pg_admin_password` must be managed separately, never committed to Git, and kept off insecure environments. With local Docker Compose, secrets may rely on host file mounts, so protect the source file; **do not assume secrets are encrypted at-rest merely by declaring `secrets:`**.

`POSTGRES_PASSWORD_FILE` avoids embedding bootstrap passwords directly in plaintext env vars, but once the cluster is initialized, **editing the secret file does not automatically change the role's password**. You need SQL/role operations and matching client credential updates. That is the difference between **providing initial input** and **mutating database state**.

### Credential-Rotation Workflow When Apps Are Already Using the DB

1. **Inventory roles and clients:** which apps, workers, cron/jobs use the role; what privileges must be kept; do connection pools, backup services, or monitoring rely on it?
2. **Prepare new credentials in the secret store:** secure read permissions and distribution; never place passwords in Compose YAML or public CI commands.
3. **Update the role in PostgreSQL:** use admin tooling, protected `\password`/SQL, and proper auditing.
4. **Update client configuration:** apps reading new env/secrets must be reloaded/recreated or cycle connections as supported. `docker compose restart` does not load YAML env edits into old containers.
5. **Test fresh connections with the exact account:** verify auth, privileges, real queries, and dependent services; do not rely solely on `pg_isready`.
6. **Monitor errors and revoke old access:** ensure no client still uses the old password/role; avoid prematurely running `DROP ROLE` while object ownership or sessions remain.

When low-disruption rotation is required, consider **creating a parallel new role**, granting needed privileges, migrating clients gradually, verifying, and only then revoking the old role. For a shared role used across multiple apps, a single-step password swap can break un-updated clients. Never grant `SUPERUSER` to an app role just to silence `permission denied`.

### Should You Use `ALTER ROLE ... PASSWORD 'plaintext'`?

PostgreSQL supports `ALTER ROLE ... PASSWORD ...`, yet literal passwords in SQL can land in shell history, process args, SQL audit logs, or command monitoring. In interactive `psql`, prefer `\password role_name` or protected credential-management systems. Examples in this lesson avoid embedding real passwords in SQL statements to discourage copying unsafe habits to production.

## 11. Preserving Data Across Image, Config, and CI Changes

### Back Up Before Risky Changes

Before major upgrades, schema alterations, volume moves, or sweeping privilege changes, take a **backup and test restoring it**. For PostgreSQL, `pg_dump` creates database-level logical dumps; dump/restore plans must account for tool versions, extensions, privileges, data size, RPO/RTO, and other databases/roles.

Illustrative example exporting data **without passing a password on the command line** via the lab's local connection (Bash/Zsh/WSL2):

```bash
mkdir -p backups
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  pg_dump -U postgres -d appdb -Fc > backups/appdb.dump
```

Because `>` redirection is executed by the **host shell**, `backups/appdb.dump` lands on the machine running the CLI. On older PowerShell versions, redirecting stdout from native commands may alter binary bytes unexpectedly; never copy this command verbatim for binary backups without verifying byte-safe redirection. Use platform-compatible tooling or in-container output with `docker compose cp` instead.

`pg_dump` of one database does not back up cluster-wide roles and global objects by default; plan additional steps (e.g., appropriate tooling for globals), test restoring to a separate environment, and validate the data. An untested dump **is not a recovery guarantee**. Never store backups solely inside the same named volume at risk of deletion without copying them off-site.

### CI/Test Boundaries

In CI, assign a distinct project name per job and initialize input data explicitly. **Named volumes persist only within the active Docker daemon/storage backend**; data does not magically sync across runners. Never rely on a role or table created manually on a developer's laptop for CI tests to pass.

For migrations/seeds, prefer dedicated jobs with explicit exit codes and migration history, wait for database healthy, then test schemas using real app roles. Scripts under `docker-entrypoint-initdb.d` work well to bootstrap a **new** cluster, not to migrate an **existing** database. CI should test **both fresh-database setups** and **upgrade paths from prior data** if your software supports upgrades.

## 12. Common Troubleshooting Matrix

| Symptom | Likely Cause | Verification and Remediation |
| --- | --- | --- |
| Edited `POSTGRES_PASSWORD`, yet app still gets wrong-password error | Variable applies only at bootstrap; volume role keeps old credentials | Test TCP `psql -h db -W`, change password via `\password`, update client secret, test fresh connection. |
| `docker compose config` shows new password, yet PostgreSQL still uses old one | Container config differs from cluster role state | Compare effective env against real authentication test; do not delete volume. |
| Edited `POSTGRES_USER`, yet new role does not exist | Entrypoint does not recreate roles once PGDATA exists | Use `CREATE ROLE`/`ALTER ROLE`, grant privileges, check `\du`. |
| Edited `POSTGRES_DB`, yet new database does not appear | Default DB creation did not re-run | Check `\l`/catalog, run `CREATE DATABASE` or planned migration/restore. |
| Added `*.sql` to `docker-entrypoint-initdb.d` with no effect | Init scripts only run on fresh cluster creation | Run separate migrations for existing data; do not delete volume to force init. |
| `pg_isready` reports healthy, yet app login fails | Healthcheck does not test app password/privileges | Run TCP query with exact user/database; check auth and GRANTs. |
| Changed `postgres -c` flag then ran `restart`, no effect | Restart keeps old container command | Run `docker compose up -d` to recreate with new command; check `SHOW` and `pg_settings`. |
| Edited `postgresql.conf`, yet `SHOW` is unchanged | Parameter requires restart, not reload; or overridden by CLI/`ALTER SYSTEM` | Check `pg_settings.context/source/pending_restart` and apply properly. |
| Tables "vanished" after changing project name | New named volume created under new project prefix | Run `docker volume inspect` and verify `-p`; locate old volume before deleting anything. |
| Database empty after changing `PGDATA` or mount target | Service initialized a new path | Inspect `.Mounts`, `PGDATA`, old volume, and init logs; never overwrite/delete old cluster. |
| Changed image from PostgreSQL 16 to another major and container errors | Data directory not upgraded via supported procedure | Plan upgrade path, backup/restore/`pg_upgrade`; prepare rollback. |
| Role created yet cannot SELECT table | Missing schema `USAGE` or table privileges | Check `\du`, `\dp`, GRANTs, and default privilege policies. |
| New password works via local socket yet fails from app | Unix socket vs TCP auth rules differ, `pg_hba.conf` or client env mismatch | Test from caller container via `-h db`, inspect logs and `pg_hba`, not just `exec db psql`. |
| Connection pool keeps working even after password changed | Existing authenticated sessions stayed open without reconnecting | Test a brand-new connection; plan pool refresh/cycling. |
| `down --volumes` wiped data | Managed named volume deleted as requested | Halt further operations, locate backup/restore; avoid repeating destructive commands. |

**Debugging principle:** trace from `Docker context/project → effective config and real volume mounts → PostgreSQL logs → actual cluster/roles/DBs/tables → TCP connection as app role → runtime parameters`. Never treat every login or schema error as a reason to "re-initialize PostgreSQL."

## 13. Checklist and Self-Check Questions

- [ ] I know `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` on the official image primarily serve **first-time initialization** on an unclustered PGDATA.
- [ ] I distinguish container recreation from deleting named volumes or re-running `initdb`.
- [ ] I understand `docker compose restart` does not pick up YAML edits to environment/mounts/commands.
- [ ] I know `up -d --force-recreate` applies updated container config **without** automatically changing saved PostgreSQL accounts or passwords.
- [ ] I know how to use `\password`, `CREATE ROLE`, `GRANT`, and `CREATE DATABASE` cleanly without deleting data.
- [ ] I distinguish `pg_isready` healthchecks from auth/privilege/query tests via `psql -h db`.
- [ ] I understand `/docker-entrypoint-initdb.d` is for fresh cluster bootstrap only, not migrating existing schemas.
- [ ] I check `postgresql.conf`, `-c` flags, `pg_settings.source`, `context`, and `pending_restart` before choosing reload vs restart.
- [ ] I verify project name, named volume, mount destination, and `PGDATA` whenever a database appears missing.
- [ ] I never put real credentials into YAML, SQL history, URLs/logs, or unredacted `docker compose config` outputs.
- [ ] I plan role/secret rotation across clients, connection pools, and downtime windows, avoiding superuser for every app.
- [ ] I never use `down --volumes`, `docker volume rm`, or daemon-wide pruning to resolve credential updates.
- [ ] I keep tested backups and restores before major version upgrades, cluster moves, or breaking migrations.

**Question 1:** A database already stores data in `pgdata`. You edit `POSTGRES_PASSWORD` and run `up -d --force-recreate db`. Does the role's password change automatically? **No.** The container receives the new env, yet the entrypoint skips cluster initialization on populated PGDATA. Change the password inside PostgreSQL and update clients.

**Question 2:** Can you change `POSTGRES_USER` from `postgres` to `app_user` to create a new account on a running database? **No.** Run `CREATE ROLE app_user LOGIN`, set its password securely, and grant required `GRANT`s; avoid unnecessary superuser privileges.

**Question 3:** You add an SQL file to `/docker-entrypoint-initdb.d` and run `docker compose restart db`. Will the script run? **No** on an initialized cluster. Use controlled migrations to modify existing schemas or data.

**Question 4:** You change `command: ["postgres", "-c", "log_min_messages=notice"]` and recreate `db`, yet table `lab_marker` remains intact. Is anything wrong? **No.** Runtime server parameters take effect when the new container starts, while table data resides safely in the named volume.

**Question 5:** `pg_isready` reports healthy, yet the app cannot SELECT from a table. Did database initialization fail? **Insufficient evidence.** Connect as the exact app role/DB and inspect `GRANT`s, schema/migrations, and credentials; connection-level healthchecks do not verify query permissions.

**Question 6:** Why did changing `-p` from `dev` to `test` leave an identical service showing no data? **Typically the two projects use two different named volumes.** Check actual volume names and Docker context; never delete the old volume before verifying.

**Question 7:** A password was updated via `\password`, yet some existing connections keep working. Did the password update fail? **Not necessarily.** Already-authenticated sessions can persist; verify with a **fresh TCP connection**, cycle connection pools, and confirm clients use the new credentials.

**Conclusion:** In Docker Compose, **initial bootstrap, container configuration updates, and database state updates are three distinct tasks**. `POSTGRES_*` initializes the first cluster; named volumes keep roles, passwords, databases, and tables across recreations; modifying accounts/privileges requires controlled PostgreSQL operations, and runtime parameter updates require appropriate reloads or container recreations. Always verify from real clients against real data, secure secrets and backups, and never delete volumes just to change a credential or configuration option.
