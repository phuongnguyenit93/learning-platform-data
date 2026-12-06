# Understanding Image-Specific Initialization Script Execution Conditions

## Objectives and Real-World Scenario

In the **Database and Initialization** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a multi-container stack can include a database, API, worker, internal networks, named volumes, secrets, and healthchecks. We often want the very first deployment to create the database, schema, and a few sample records so development or integration testing works right away.

A familiar approach is mounting SQL files into `/docker-entrypoint-initdb.d/`. However, after editing the SQL and running `docker compose up -d` again, many developers are surprised that table structures and data **do not change**. The reason: **Compose does not define a rule to automatically run SQL in that directory**. That mechanism is determined by **each database image's entrypoint**, which typically runs only when **the data directory has not yet been initialized**.

Questions this lesson answers:

- Why does the first `up` run scripts while subsequent `up` commands do not?
- Does changing the image tag, container ID, or SQL source cause scripts to re-run?
- Do PostgreSQL, MySQL, MariaDB, MongoDB, and Redis use the same files, variables, and paths?
- If the second script fails after the database is already created, does restarting automatically resume it?
- Does `depends_on: condition: service_healthy` guarantee all seed records and migrations are complete?
- How do you apply **migrations** on a database with existing data without deleting its volume?
- When does `down --volumes` help reset a lab, and when is it a data-destructive operation?

After this lesson, you will be able to explain **image-specific initialization mechanisms**, distinguish **one-time bootstrap** from **repeatable migrations**, inspect actual state via logs and SQL, and build a PostgreSQL lab in Docker Compose featuring a named volume, secret file, healthcheck, and one-off services to verify or upgrade schemas.

**Core principle:** `docker compose up` creates/starts containers; the **image entrypoint** decides when to initialize the database. Whether data exists depends on the **actual data directory** (usually on a volume), not whether the container is new or old.

## 1. Distinguishing Five Frequently Conflated Concepts

| Concept | Who Executes It? | Role |
|---|---|---|
| `docker compose up` | Docker Compose | Creates/starts/recreates containers, networks, and volumes per the model |
| `ENTRYPOINT`/`CMD` | Docker Engine running the program defined by the image | Starts the database process and accompanying image prep logic |
| Init scripts `/docker-entrypoint-initdb.d` | **Entrypoint of images that support it** | Creates schema/seed during **initialization of a fresh data directory** |
| Application migrations | Migration tool or dedicated service/job | Makes controlled schema and data changes **on an existing database** |
| `depends_on` + healthcheck | Compose and Docker Engine | Coordinates startup order/health waiting; **does not re-run init SQL** |

Additionally, `init: true` in Compose is an **init process/PID 1** feature for signal handling and zombie reaping. It is **not** a flag for running `initdb`, SQL seeds, or migrations.

~~~mermaid
flowchart TD
    A["docker compose up -d"] --> B["Docker creates container and mounts volume"]
    B --> C["Database image entrypoint"]
    C --> D{"Is data directory considered<br/>already initialized by image?"}
    D -->|"No"| E["Create database cluster / system tables"]
    E --> F["Run image-supported scripts<br/>in order"]
    F --> G["Start main database server"]
    D -->|"Yes"| G
    G --> H["Healthcheck / app connects"]
    H --> I["Separate migration if needed"]
~~~

**Key takeaway:** `/docker-entrypoint-initdb.d` is merely a **convention of images that implement it**. Mounting a file there does not create a "universal Compose event hook."

## 2. Init Script Execution Conditions Are Decided by Each Image

You cannot apply one list of file extensions or one data condition across all database images. Check the **documentation for the exact image name, tag, and entrypoint**.

| Official Image / Example | Typical Data Path | Initialization and Script Mechanism | Key Considerations |
|---|---|---|---|
| `postgres:17-alpine` | `/var/lib/postgresql/data` | Entrypoint runs `initdb`, then processes `.sql`, `.sql.gz`, `.sh` in `/docker-entrypoint-initdb.d` when no cluster exists | Fresh data directory only; executable `.sh` is executed, non-executable `.sh` may be sourced |
| `mysql:8.4` | `/var/lib/mysql` | MySQL image supports `.sh`, `.sql`, and compressed SQL formats per version in the same init directory | `MYSQL_*` variables creating databases/users apply to fresh data; they do not modify old data by default |
| `mariadb:11` | `/var/lib/mysql` | MariaDB has an entrypoint supporting init SQL/shell in formats listed in image docs | `MARIADB_*` variable names, upgrade options, and behavior differ from MySQL by version |
| `mongo:8` | `/data/db` | MongoDB image can run `.sh`, `.js` in `/docker-entrypoint-initdb.d` when creating a new instance | JavaScript runs via `mongosh`; `MONGO_INITDB_DATABASE` picks default DB for JS scripts, does not create collections unless script does |
| `redis:7-alpine` | Usually `/data` when persistence is configured | Do not assume any default SQL/`docker-entrypoint-initdb.d` hook like PostgreSQL | Seed keys via Redis CLI or a controlled job; AOF/RDB persistence is separate |

**Table scope:** These are documented conventions of the official images, **not a global contract for every image bearing a database name**. Third-party images, custom builds, or new tags can change entrypoints, accepted files, environment variables, default users, and data paths.

### 2.1. PostgreSQL: Creates Cluster Then Runs Recognized Files

For the official PostgreSQL image, the typical workflow when the data directory is uninitialized:

1. Entrypoint reads variables such as `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD`, or supported `*_FILE` variants.
2. Runs `initdb` to create the PostgreSQL cluster.
3. Starts a temporary PostgreSQL server to apply initialization.
4. Processes supported files in `/docker-entrypoint-initdb.d` sorted by filename.
5. Stops the temporary server and starts the main PostgreSQL server.

Per PostgreSQL image documentation, `.sql` files run with `psql`; `.sql.gz` files are decompressed and run; executable `.sh` files are invoked as scripts, while `.sh` files without the execute bit may be **sourced** by the entrypoint shell. File permissions and script types therefore truly matter.

**PostgreSQL version note:** This lab intentionally uses `postgres:17-alpine` and mounts data at `/var/lib/postgresql/data`. Newer PostgreSQL tags, especially **PostgreSQL 18+**, introduce notable changes to default volume/`PGDATA` path layouts in the official image. **Do not copy tag 17's mount path verbatim to tag 18 without reading that image/tag's documentation.**

### 2.2. MySQL: Also Has an Init Directory, Not Identical to PostgreSQL

The official MySQL image supports initializing databases/users from variables like:

~~~yaml
environment:
  MYSQL_DATABASE: appdb
  MYSQL_USER: appuser
  MYSQL_PASSWORD_FILE: /run/secrets/mysql_password
  MYSQL_ROOT_PASSWORD_FILE: /run/secrets/mysql_root_password
~~~

This is only a **MySQL-image syntax snippet**, not a complete Compose stack. `MYSQL_*` names cannot be substituted with `POSTGRES_*` when using PostgreSQL.

Per MySQL image docs, a fresh instance can process `.sh`, `.sql`, `.sql.gz`, `.sql.bz2`, `.sql.xz`, and `.sql.zst` in `/docker-entrypoint-initdb.d` (verify exact support for your tag). Once the data directory holds a database, init variables like `MYSQL_DATABASE` generally **do not alter** the existing database.

### 2.3. MariaDB: Similar to MySQL, Still Check MariaDB Docs

MariaDB uses a separate image and `MARIADB_*` variables. MariaDB docs describe fresh database initialization and running scripts in `/docker-entrypoint-initdb.d` with supported extensions such as `.sh`, `.sql`, `.sql.gz`, `.sql.xz`, and `.sql.zst`.

Do not assume MySQL and MariaDB images share **every variable**, **every upgrade behavior**, **every privilege map**, or **every extension** just because their SQL dialects are close.

### 2.4. MongoDB: JavaScript Scripts Differ from SQL

With the official MongoDB image, `.sh` and `.js` files in `/docker-entrypoint-initdb.d` are processed when initializing a new instance. `.js` files run via `mongosh` in modern versions; `MONGO_INITDB_DATABASE` sets the default database for JS scripts (defaulting per docs to `test` if unset).

Illustrative example of a MongoDB script creating data:

~~~javascript
db.createCollection("bootstrap");
db.bootstrap.insertOne({ key: "seed", state: "v1" });
~~~

This is **not PostgreSQL/MySQL SQL**. Setting `MONGO_INITDB_DATABASE=appdb` does not guarantee collections and documents exist without commands creating them.

### 2.5. Redis: Choose a Suitable Seeding Mechanism Yourself

Redis does not support SQL. With the official Redis image, do not mount `seed.sql` into `/docker-entrypoint-initdb.d` expecting automatic execution. To seed Redis, choose a concrete workflow: a job calling `redis-cli` over the network after Redis is ready, loading a controlled snapshot, or idempotent initialization in application logic.

**In summary:** the "run once" condition is **implemented by the image entrypoint checking data state**, not by Docker Compose recognizing a file named `01_init.sql`.

## 3. "First Time" Means First Time for the **Data Directory**, Not the Container

Suppose a PostgreSQL Compose service:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro

volumes:
  db_data:
~~~

If named volume `db_data` already exists with an initialized PostgreSQL cluster, creating a **new container** still attaches the **old data directory**.

| Action | Container | Named Volume / Cluster | Do Init Scripts Auto Re-Run? |
|---|---|---|---|
| `docker compose up -d` with unclustered volume | New | New | **Yes**, if image detects uninitialized state |
| `docker compose restart db` | Restarts same container | Still old data | **No**, if cluster already exists |
| `docker compose up -d --force-recreate db` | New container | Still mounts old named volume | **No** |
| `docker compose down`, then `up -d` | New container | Default named volume kept | **No** |
| Editing or adding `./initdb/*.sql`, then `up` | May keep/recreate container | Old cluster still present | **No** just because file changed |
| `docker compose down --volumes`, then `up` | New container | Compose named volume may be deleted and recreated | **Yes** if data directory is genuinely fresh |
| Changing `-p` project or volume name | Container of different project | May use a **different volume** | May initialize on the new volume |
| Using `external: true` on an existing clustered volume | Varies | External data retained | No if cluster already exists |

**Do not state "`down -v` always makes every init script re-run"**: external volumes are not deleted, host bind mounts are not deleted by `down -v`, volumes may be in use by other containers, and images may have their own data-detection criteria.

### How Does PostgreSQL Recognize an Existing Cluster?

In the official PostgreSQL image entrypoint, existing cluster detection checks markers in `PGDATA`, especially the `PG_VERSION` file. Consequently, a directory that is **not completely empty** yet **lacks a valid cluster** can fail initialization instead of being treated as healthy existing data.

**Never delete `PG_VERSION` to force init scripts to run.** That is not a safe migration operation; doing so can corrupt the cluster and cause subsequent startups to fail.

### `docker compose up -V` Is Something Else

`up -V`/`--renew-anon-volumes` requests recreating **anonymous volumes**, not deleting a database's named volume. If PostgreSQL data lives in a **named volume**, `up -V` is not a way to reset schemas.

## 4. Init Conditions Also Depend on Entrypoint, Command, and Mounts

Beyond whether old data exists, check **which startup program the image is actually running**.

### 4.1. Do Not Accidentally Override the Image's Standard Entrypoint

This configuration:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    entrypoint: ["sh", "-c", "exec postgres"]
~~~

can **bypass the official entrypoint logic** that prepares `PGDATA`, creates users/databases, and runs init scripts. This is an example **not to use** for fresh PostgreSQL initialization. Meanwhile, passing image-supported flags via `command:` still goes through the standard entrypoint as long as `entrypoint` is not overridden.

When init scripts fail to run, inspect:

~~~bash
docker compose config
docker inspect --format '{{json .Config.Entrypoint}}' <DB_CONTAINER_ID>
docker inspect --format '{{json .Config.Cmd}}' <DB_CONTAINER_ID>
~~~

Obtain the real ID from `docker compose ps -q db`; do not run `inspect` with a placeholder. Cross-check against the image/tag in use.

### 4.2. Misconfiguring Either Mount Path

- `./initdb:/docker-entrypoint-initdb.d:ro`: SQL files from the host go into the image's **script directory**.
- `db_data:/var/lib/postgresql/data`: PostgreSQL writes real data into the lab image/tag's **data directory**.

If you mount init scripts at `/tmp/initdb`, the image will not auto-run them when its entrypoint only scans `/docker-entrypoint-initdb.d`. If you mount the volume to a **path other than the real `PGDATA`**, you may think data is persisted while it is actually written elsewhere.

Run:

~~~bash
docker compose config --quiet
docker compose config
docker compose ps -q db
~~~

then run `docker inspect` on the actual container to verify `Mounts[].Source`, `Mounts[].Destination`, and `Type`.

### 4.3. File Types, Filenames, and Read Permissions

Name files cleanly:

~~~text
initdb/
├── 01_schema.sql
├── 02_seed.sql
└── 03_optional.sh
~~~

Numeric prefixes determine execution order when the image processes multiple files. For `.sh` scripts, watch out for:

- Execute bits and whether the image executes or sources the script.
- Whether the shebang/interpreter exists inside the image.
- Read permissions on bind-mounted files.
- LF vs CRLF line endings, especially when authoring shell scripts on Windows.
- Exit codes: a failing script can terminate the entrypoint mid-initialization.

**Do not assume every image handles `.sql.bz2` or `.js` identically.** Consult the **Initializing a fresh instance / Initialization scripts** documentation for the exact image.

### 4.4. Initialization Environment Variables Are Not Migrations

With official PostgreSQL, these variables:

~~~yaml
environment:
  POSTGRES_USER: labapp
  POSTGRES_DB: labdb
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

are used by the entrypoint to set up the cluster and initial account/database **during first init**. Once the database exists, changing `POSTGRES_USER`, `POSTGRES_DB`, or the secret password contents **does not change existing users/databases/passwords**.

Changing a real password requires a secure SQL administration procedure coordinated with clients and secret rotation. Adding schema objects requires migrations or controlled SQL — never volume resets.

## 5. Mid-Init Failure: Why Restart Is Not "Resume"

A major risk when bootstrapping with multiple scripts:

~~~text
01_schema.sql    -> succeeded, cluster/tables created
02_seed.sql      -> syntax error
03_grants.sql    -> never ran
~~~

In the official PostgreSQL image, the entrypoint can **exit immediately when a script fails**. However, the PostgreSQL cluster and partial SQL objects have already been created on the volume. The next restart sees that the cluster already exists, so it **skips the entire init directory** rather than resuming from `02_seed.sql`.

~~~mermaid
flowchart TD
    A["Fresh named volume"] --> B["initdb creates cluster"]
    B --> C["01_schema.sql succeeds"]
    C --> D["02_seed.sql fails"]
    D --> E["Entrypoint exits / container errors"]
    E --> F["restart / up again with same named volume"]
    F --> G["Cluster already exists: skips init scripts"]
    G --> H["Database may run<br/>but schema/seed incomplete"]
~~~

Key points to remember:

- **`initdb` succeeding does not mean every SQL script succeeded.**
- Multi-file SQL is not automatically one atomic transaction; earlier files may already have committed.
- If the service has a restart policy, it may restart the container, but it will not repair or resume aborted scripts.
- Healthchecks like `pg_isready` can indicate PostgreSQL accepts connections **without proving schemas/seeds are complete**.
- Never delete the data directory to fix a broken script if real data exists or no backup is available.

### When Partial Initialization Is Detected

1. **Stop dependents** needing the incomplete schema to prevent writing bad data.
2. **Collect logs** from the entrypoint, identify the failing script, and gather evidence of which objects exist in the DB.
3. **Classify the environment:** completely reproducible lab or a database holding data to keep?
4. **Fresh disposable lab:** fix the script, verify the exact project/volume, then intentionally reset the volume.
5. **Real/retained data:** take a consistent backup, fix via controlled migration or administrative SQL, and verify afterward.
6. **Prevent recurrence:** use scripts that fail immediately on error, verify idempotency, test against fresh volumes in CI, and adopt a migration strategy.

## 6. Healthchecks and Dependencies: Measure the Right Readiness Level

Example:

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U labapp -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
~~~

`service_healthy` keeps Compose from **starting the API before the DB passes its healthcheck**. Yet keep the distinction clear:

- `pg_isready` checks if the server accepts connections; it **does not execute `SELECT` to verify tables/seeds**.
- In the PostgreSQL image, the temporary init server listens on a **Unix socket**. Therefore the lab specifies `-h 127.0.0.1` to probe **TCP on loopback**, avoiding mistaking the temporary server for the main server. Even so, it does not replace schema verification.
- Overly aggressive healthchecks or complex seed queries running every few seconds can generate load and cascading false failures.
- On a database with an existing cluster left from a mid-init failure, PostgreSQL can start normally and `pg_isready` can report healthy even when a table is missing.

If the API requires a specific schema version, you need **controlled migrations** and/or a dedicated schema/seed verification step. Compose also provides:

~~~yaml
depends_on:
  migrate:
    condition: service_completed_successfully
~~~

`service_completed_successfully` fits a **one-off migration service** in a properly designed model, provided that service runs and exits with code 0 after migrating. That is an **application workflow**, distinct from init scripts handled by the database image itself.

**Do not place a migration service solely in an optional profile while forcing an always-active API to depend on it**: when the profile is off, the model can fail due to a missing dependency.

## 7. Lab: PostgreSQL Init Scripts Run Only on a Fresh Named Volume

The lab uses **PostgreSQL 17** to demonstrate stable data mount paths and `.sql` script behavior:

- **`db`**: PostgreSQL with named volume `pg_data`, password from a Compose secret file, loading SQL on fresh data, healthcheck.
- **`verify`**: a PostgreSQL client container verifying seed data over the Docker network, then exiting (`test` profile).
- **`migrate`**: a PostgreSQL client container running SQL migrations **on demand**, outside the init directory (`maintenance` profile).

Both `verify` and `migrate` receive the secret file to authenticate to the database; no PostgreSQL port is published to the host.

### Prerequisites and Boundaries

- Docker Engine/Desktop running, `docker compose version` works, able to pull `postgres:17-alpine`.
- Do not use a production database, real credentials, or project/volume names serving another application.
- Practice inside a dedicated directory `image-init-lab/`.
- `mkdir`/`printf` commands in examples target POSIX shells (Linux/macOS/WSL). On Windows PowerShell, create files via an editor ensuring UTF-8 encoding.
- `verify` and `migrate` are **one-off jobs**; run them via `docker compose run --rm` to capture exit codes and clean up temporary containers afterward.

### Step 1: Create Source Files

Structure:

~~~text
image-init-lab/
├── compose.yaml
├── .gitignore
├── .private/
│   └── db_password
├── initdb/
│   ├── 01_schema.sql
│   └── 02_seed.sql
└── migrations/
    └── 001_post_init.sql
~~~

Create directories on POSIX:

~~~bash
mkdir -p .private initdb migrations
printf '%s\n' 'local-lab-password-only' > .private/db_password
~~~

The value above is a **dummy password strictly for the lab**; do not reuse it in real environments.

`.gitignore`:

~~~gitignore
.private/
.env.local
.env.production
~~~

**`.gitignore` does not protect secrets already committed** and does not replace host file permissions. For production, use proper secret sources and rotation policies.

### Step 2: Write the First Script `initdb/01_schema.sql`

~~~sql
CREATE SCHEMA IF NOT EXISTS demo;

CREATE TABLE IF NOT EXISTS demo.bootstrap_events (
    event_key TEXT PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Schema `demo` and table `bootstrap_events` are the lab's business objects. `IF NOT EXISTS` makes object creation repeatable if needed, yet **does not turn the init process into automatic migrations**.

### Step 3: Write `initdb/02_seed.sql`

~~~sql
INSERT INTO demo.bootstrap_events (event_key, note)
VALUES ('seed', 'seed-v1')
ON CONFLICT (event_key) DO NOTHING;
~~~

The script sorts after `01_schema.sql` by filename so the table already exists before seeding.

**Why `ON CONFLICT DO NOTHING`?** It prevents duplicate rows if an administrator **deliberately** re-runs the SQL. However, when an old named volume already has a cluster, **the entrypoint still skips the init directory**; idempotent SQL does not make init files re-run automatically.

### Step 4: Write a Separate Migration `migrations/001_post_init.sql`

~~~sql
BEGIN;

INSERT INTO demo.bootstrap_events (event_key, note)
VALUES ('migration', 'applied-v1')
ON CONFLICT (event_key)
DO UPDATE SET note = EXCLUDED.note;

COMMIT;
~~~

This is a **minimal demo migration** to contrast on-demand execution against "fresh-data-only" init scripts. In real systems, use a versioned migration tool (Flyway, Liquibase, Alembic, Django, Rails, etc.) or controlled DDL workflows with backups, transactions, and rollback strategies.

### Step 5: Create `compose.yaml`

~~~yaml
name: image-init-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: labapp
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U labapp -d labdb"
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 30s

  verify:
    image: postgres:17-alpine
    profiles: [test]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        actual="$$(psql -X -v ON_ERROR_STOP=1 -h db -U labapp -d labdb -Atc "SELECT note FROM demo.bootstrap_events WHERE event_key='seed';")"
        if [ "$$actual" != "seed-v1" ]; then
          echo "seed verification failed" >&2
          exit 1
        fi
        echo "seed-ok"

  migrate:
    image: postgres:17-alpine
    profiles: [maintenance]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    volumes:
      - ./migrations:/migrations:ro
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        exec psql -X -v ON_ERROR_STOP=1 -h db -U labapp -d labdb -f /migrations/001_post_init.sql

secrets:
  db_password:
    file: ./.private/db_password

volumes:
  pg_data:
~~~

**Reading the configuration by layer:**

| Declaration | Meaning |
|---|---|
| `db.image: postgres:17-alpine` | Selects **PostgreSQL 17 entrypoint and init mechanism** |
| `db.volumes: pg_data:/var/lib/postgresql/data` | Preserves cluster on **named volume** across regular recreate/down |
| `db.volumes: ./initdb:/docker-entrypoint-initdb.d:ro` | Supplies host SQL seed files where the entrypoint scans during init |
| `POSTGRES_USER`, `POSTGRES_DB` | User/database created during **initial cluster creation** |
| `POSTGRES_PASSWORD_FILE` | Entrypoint reads password from secret file per image convention |
| `db.healthcheck` | Checks PostgreSQL accepts TCP on loopback; does not replace schema checks |
| `verify.profiles: [test]` | Excluded from default `up`; targeted via `run --rm verify` |
| `migrate.profiles: [maintenance]` | Migration runs only when explicitly targeted or profile enabled |
| `depends_on.condition: service_healthy` | Waits for DB healthy before running one-off client |
| `secrets.db_password.file` | Host file provisioned by Compose to services listing it |

**Explaining `$$`:** In Compose YAML, `$$(...)` and `$$actual` preserve the `$` until the **shell inside the container** runs. Writing `${VAR}` directly in a Compose string causes Compose to interpolate host variables prematurely; `$$` prevents unintended double-layer interpolation.

**Security:** `labapp` in the PostgreSQL image is created via `POSTGRES_USER` and carries administrative privileges in the cluster during init. This is a demo choice to reduce setup steps, **not a production least-privilege pattern for an ordinary application**. Production should use minimal-privilege app users and separate migration roles.

### Step 6: Verify Model and Source Mounts

In the lab directory:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

`config --services` without profiles usually lists `db`; `config --profiles` lists `test` and `maintenance`. If `COMPOSE_PROFILES` is set in your shell environment, verify it to avoid unintentionally enabling both jobs during normal operations.

Double-check:

- `./initdb` actually contains **two** SQL files.
- `./migrations` contains the script to run **post-init**.
- `.private/db_password` exists and is readable by Docker.
- Image is `postgres:17-alpine`, data mounts at `/var/lib/postgresql/data`.
- No host port 5432 is published, so the database is not unnecessarily exposed.

**Never post full `docker compose config` output into public CI logs** if a real project interpolates credentials; the lab uses a secret file so the model shows the path rather than the password value.

### Step 7: First Run on a Fresh Volume

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 db
~~~

With an **unclustered `image-init-lab_pg_data` named volume**, the PostgreSQL entrypoint creates the database, executes `01_schema.sql` then `02_seed.sql`, and starts the main PostgreSQL server.

Log output may indicate executing `/docker-entrypoint-initdb.d/01_schema.sql`, `02_seed.sql`, and initialization completion. Do not use logs as the sole proof: querying actual database data is more reliable.

If you have already run the lab under the same project/volume name, it is **no longer the first run with respect to data**, even in a fresh source folder. Verify volume names and actual data; do not run `down -v` before confirming there is no data you want to keep.

### Step 8: Verify Schema and Seed Actually Exist

Directly inside the DB container (the lab uses local Unix socket connectivity here):

~~~bash
docker compose exec db psql -U labapp -d labdb -c "SELECT event_key, note FROM demo.bootstrap_events ORDER BY event_key;"
~~~

Expected result contains one record:

~~~text
 event_key |  note
-----------+---------
 seed      | seed-v1
~~~

Use a client container from another service:

~~~bash
docker compose run --rm verify
~~~

Because `verify` is targeted directly, it runs even when the `test` profile is not enabled globally. It waits for `db` healthy and connects via service name `db`. It prints **`seed-ok`** and exits with code 0; if the table is missing or seed mismatches, it returns a non-zero error.

This is a minimal integration test distinguishing **PostgreSQL ready** from **expected schema/seed present**.

### Step 9: Prove `down → up` Does Not Re-Run Scripts

Stop the project **without `--volumes`**:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=image-init-lab"
~~~

PostgreSQL's named volume is kept by default. Bring it back up:

~~~bash
docker compose up -d
docker compose run --rm verify
docker compose logs --tail=40 db
~~~

Expect `verify` to still print `seed-ok`. That reflects **preserved old data**, not proof that `02_seed.sql` just re-ran. If desired, inspect the DB logs confirming the image detected an existing database and skipped initialization.

### Step 10: Add a New Script Without Deleting the Data Directory

Create **`initdb/03_late.sql`** after the database is already initialized:

~~~sql
INSERT INTO demo.bootstrap_events (event_key, note)
VALUES ('late-init', 'should-not-run-on-old-volume')
ON CONFLICT (event_key) DO NOTHING;
~~~

Confirm the file sits inside the directory bind-mounted to `/docker-entrypoint-initdb.d`. Then **intentionally recreate the container**:

~~~bash
docker compose up -d --force-recreate db
docker compose ps
~~~

Check:

~~~bash
docker compose exec db psql -U labapp -d labdb -Atc "SELECT COUNT(*) FROM demo.bootstrap_events WHERE event_key='late-init';"
~~~

**Expect `0`.** Even with a brand-new container and `03_late.sql` present, the old named volume already has a cluster; the image does not re-run `/docker-entrypoint-initdb.d`.

If you see `1`, check whether the volume is really the old one, whether someone ran SQL manually, or whether the project name changed. Never draw conclusions solely from `up` printing "Recreated."

### Step 11: Explicitly Apply a Migration on the Existing Database

We want to insert data into the existing database **without deleting the volume**. Run the one-off `migrate` service:

~~~bash
docker compose run --rm migrate
~~~

This uses `psql`, the secret provisioned to `migrate`, and the SQL at `/migrations/001_post_init.sql`.

Verify:

~~~bash
docker compose exec db psql -U labapp -d labdb -c "SELECT event_key, note FROM demo.bootstrap_events ORDER BY event_key;"
~~~

Expected:

~~~text
 event_key |    note
-----------+------------
 migration | applied-v1
 seed      | seed-v1
~~~

`late-init` is absent because the file added to the **init directory** did not auto-run. `migration` is present because we **explicitly ran** the migration.

**Note:** the lab migration script uses `ON CONFLICT DO UPDATE`, so re-running `docker compose run --rm migrate` will not create duplicate records. Do not assume all production SQL migrations are idempotent; use version tracking and concurrency controls when deploying multiple revisions.

### Step 12: Distinguish "Existing Data" from "Using Fresh Data"

Record the volume name:

~~~bash
docker volume ls
docker volume inspect image-init-lab_pg_data
~~~

If you change the project name:

~~~bash
docker compose -p image_init_other config --volumes
~~~

this only **views logical volume names** in the model; if you start project `image_init_other`, its named volume typically gets a different physical name and the database may initialize from scratch. Thus "SQL magically re-ran after `up`" sometimes actually means **using a new volume**.

Do not start an extra project just to observe without checking host ports, volume names, external resources, and data policies.

### Step 13: Reset **Only the Lab** to Watch Init Scripts Run on a New Volume

At this point `initdb/03_late.sql` exists yet did not run on the old volume. Once **certain all lab data can be discarded**, run:

~~~bash
docker compose down --volumes
docker compose up -d
~~~

Assuming no external volumes or other host data mounts exist in the lab, Compose creates a fresh named volume; PostgreSQL re-initializes, this time running **three scripts**:

~~~text
01_schema.sql
02_seed.sql
03_late.sql
~~~

Verify:

~~~bash
docker compose exec db psql -U labapp -d labdb -Atc "SELECT event_key FROM demo.bootstrap_events ORDER BY event_key;"
~~~

Expected result:

~~~text
late-init
seed
~~~

The `migration` record is **absent** in the new cluster because the migration file resides in `./migrations` and is not auto-scanned by the entrypoint. To get that migration, you must **explicitly run the job again**:

~~~bash
docker compose run --rm migrate
~~~

That directly demonstrates the difference between **image-based bootstrap** and **application-managed migrations**.

**Important warning:** `down --volumes` can delete the `pg_data` named volume and lose written schemas/data. Use it only in reproducible labs; never use it as a fix for init errors or schema upgrades in production.

### Step 14: Clean Up the Environment

If you want to keep the PostgreSQL data for further practice:

~~~bash
docker compose down
~~~

If you want to destroy only the lab data, after verifying the exact Docker context, project name, and volume:

~~~bash
docker compose down --volumes
~~~

Host files `initdb/*.sql`, `migrations/*.sql`, and `.private/db_password` **are not deleted by `down -v`**. Host credential files should be cleaned up/revoked per your policy; do not equate Docker volume cleanup with secret management.

## 8. Key Pitfalls When Changing Images or Tags

### 8.1. Data Directory Paths Can Change Across Major Versions

Even with the same `postgres` image name, tags 17 and 18 have image/data mount conventions you must verify. If you bump the tag while keeping an incompatible mount path, the database may create a cluster outside the intended volume or fail to start as expected.

Do not just edit:

~~~yaml
image: postgres:18
~~~

and assume everything else stays valid. Read the **tag 18 docs**, plan the PostgreSQL upgrade, verify volume paths, backup/restore or `pg_upgrade`, and check file permissions. **Changing an image tag is not an automatic database version upgrade process.**

### 8.2. Mounted SQL Files Do Not Automatically Execute

Check three layers:

1. Are the files **actually inside the container** at the exact init path?
2. Does the image/tag **support the extension** and have read permissions on the files?
3. Is the data directory in a state **considered uninitialized by the entrypoint**?

Even when all three hold, a script can still hit SQL errors or exit partway through. Inspect logs and query results.

### 8.3. Bind-Mounting SQL Files Does Not Replace the Database Volume

A `./initdb/01_schema.sql` file on the host persists across any `down`; that has **nothing to do with** whether PostgreSQL data in `pg_data` is retained or deleted. The two mounts have distinct lifecycles:

- **Script bind mount:** merely the command source for seeding during init.
- **DB named volume:** holds the actual cluster; governs whether data survives create/recreate.

### 8.4. Do Not Use Init Scripts to "Migrate on Startup"

If you add column `users.status` to `01_schema.sql` in the repository, brand-new environments will create the updated table, while environments **with existing databases** keep the old schema. This causes schema drift across dev, CI, and production.

Create **versioned migrations**, run them before applications requiring that schema, and verify completion. Never edit an old version's init file expecting it to run on active databases.

## 9. Designing Safer Separate Migrations for Production

A startup workflow can look like:

~~~mermaid
flowchart LR
    D["Database running/healthy"] --> M["One-off migration"]
    M -->|Exit 0| A["API / worker"]
    M -->|Non-zero exit| F["Halt deploy, investigate"]
~~~

**Diagrammatic example**, not a drop-in replacement for the lab file:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U labapp -d labdb"]

  migrate:
    image: example/application-with-migrations:1.0
    command: ["./manage.py", "migrate"]
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/application-with-migrations:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

`example/application-with-migrations:1.0` is an **illustrative name**, not a runnable image. Actual `migrate` mechanics depend on language, framework, schema management tool, credentials, and deployment schedule.

Points to prepare:

- Migrations run once on schedule with **version tracking**, preventing unsafe concurrent execution.
- Use a DB account with appropriate privileges; do not use the image's superuser merely for convenience.
- Have tested backup/restore ready before data-breaking changes.
- Do not place migrations in an optional profile if the API strictly depends on them and that profile can be skipped.
- Never print passwords or sensitive connection strings in CI logs.
- Applications still need connection retries; healthchecks/`depends_on` do not guarantee dependencies never drop after startup.
- Plan rollbacks that may require forward-fix migrations; DDL cannot always be reversed cleanly.
- For large datasets, evaluate locks, downtime, old/new version compatibility, and execution time.

**Development seeds, migrations, and business data are three separate scopes.** Demo seeds usually belong only to fresh environments; migrations must operate on databases with existing data; business data must be preserved even when containers/images change.

## 10. Security During Database Initialization

### 10.1. Do Not Hard-Code Real Credentials in Compose/SQL

Avoid:

~~~yaml
environment:
  POSTGRES_PASSWORD: "my-production-password"
~~~

Real values can appear in Git, Compose config, container inspect, or logs. The lab uses:

~~~yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
secrets:
  - db_password
~~~

With top-level `secrets.db_password.file`, `db` and client services receive the secret as needed.

However, **local file-backed Compose secrets do not automatically create an encrypted vault**. Protecting source files, host permissions, Docker Engine admin access, and CI pipelines remains necessary.

### 10.2. Init SQL May Run with Very High Privileges

In the official PostgreSQL image, init SQL is typically executed as `POSTGRES_USER`, an account with strong administrative privileges during cluster creation. Therefore, never place untrusted external SQL into `/docker-entrypoint-initdb.d`.

Review seed/migration files as **code with authority to modify DB data and structure**. A read-only mount prevents the container from writing back to host files, **not the SQL inside from altering the database**.

### 10.3. Do Not Share Volumes Between Test and Production Data

Project name, volume name, and `external:` settings determine where data actually resides. If multiple projects share a fixed `name:` for a named volume, `down -v` in one project can endanger another environment.

Verify:

~~~bash
docker context show
docker compose ls --all
docker compose config --volumes
docker volume ls
docker volume inspect <ACTUAL_VOLUME_NAME>
~~~

Only substitute placeholders with verified volume names. **Never delete volumes by guessed names**, and never run Engine-wide prune commands to fix an init error.

### 10.4. Never Log Secrets or Sensitive Data When Debugging

`docker compose logs db` can include printed SQL, database errors, and shell script output. Do not enable `set -x` in `.sh` scripts containing password variables. When using `psql`, enable SQL error reporting while avoiding embedding passwords in `-c` or CLI flags.

Record init failures by filename, error code, **sanitized** SQL statement, or schema status — never by dumping credentials or full data exports into public logs.

## 11. Troubleshooting Common Issues

| Symptom | Possible Cause | Verification and Fix |
|---|---|---|
| Added `03_late.sql` and ran `up`, no new record appears | Data directory already has a cluster; entrypoint skipped init scripts | `docker compose logs db`, check named volume and query; use migrations for existing DBs |
| `--force-recreate db` still did not re-run SQL | Only container was recreated; named volume kept | Check `docker volume inspect` and `Mounts`; do not delete production volumes |
| Seed data still exists across `down` then `up` | Named volume still exists | Expected behavior, not script re-execution |
| `down --volumes` lost tables/data | DB volume was deleted | Restore from backup if available; reset labs only when permitted |
| Init script ran first time, then DB failed to start | SQL/shell script error, wrong file permissions/format | Read entrypoint logs and actual error; possible partial init |
| Fixed broken SQL and restarted, tables still missing | Data directory already created before script failed | No automatic resume; run repair migration or reset lab |
| `.sql` file not visible inside container | Bind mount wrong source/target or wrong Compose directory | Check `docker compose config`, `inspect .Mounts` |
| `.sql` file present yet ignored even on fresh volume | Image does not support init directory/extension or entrypoint overridden | Check image/tag docs and actual `Entrypoint` |
| Shell script hits permission denied | Wrong read/execute permissions, shebang, or CRLF | Fix permissions and line endings; check image source/execute rules |
| `POSTGRES_DB` changed yet new DB does not appear | Init variables do not modify existing cluster | `CREATE DATABASE` or controlled migration/admin workflow |
| `POSTGRES_PASSWORD_FILE` changed yet client cannot log in | Changing host secret does not change existing DB role password | Perform safe SQL rotation, coordinate secret/clients |
| `pg_isready` healthy yet API reports missing tables | Healthcheck does not verify schema/seed correctness | Run SQL verification; manage migrations before API |
| API fails at init even though DB container is running | Not ready yet; `depends_on` only used `service_started` | Use `service_healthy`, timeouts/retries, and schema checks if needed |
| Changing PostgreSQL tag broke mount path | Differences in `PGDATA`/volume layout across major tags | Consult exact tag docs; plan backup and DB upgrade |
| `docker compose exec db psql` fails | Container not running, wrong user/db, or auth permissions | `ps`, `logs`, `pg_isready`, `POSTGRES_*`, secret |
| Running migration twice causes duplicate key | Non-idempotent SQL migration without version tracking | Use migration tool, transactions, and concurrency locks |
| `verify` did not run on default `up -d` | Service is in `test` profile | Target `docker compose run --rm verify` or enable profile |
| MongoDB `.js` script fails when written as `.sql` | MongoDB image uses JavaScript/`mongosh` | Use JS syntax and `MONGO_INITDB_DATABASE` per docs |
| Redis seed in `initdb.d` does not run | Redis image lacks an equivalent default SQL hook | Use an init job/`redis-cli` or appropriate snapshot loading |
| CI passes yet database has wrong schema | Checked only container health, not data | Add a verify service checking schema/seed and exit codes |

### Non-Destructive Diagnostic Sequence

~~~bash
# 1. Right Docker context/project and model?
docker context show
docker compose ls --all
docker compose config --quiet
docker compose config

# 2. Is DB running or failing initialization?
docker compose ps -a
docker compose logs --tail=100 db

# 3. Which named volumes exist?
docker compose config --volumes
docker volume ls

# 4. Is DB responding and does schema match?
docker compose exec db pg_isready -h 127.0.0.1 -U labapp -d labdb
docker compose exec db psql -U labapp -d labdb -c "SELECT event_key, note FROM demo.bootstrap_events ORDER BY event_key;"

# 5. Does the one-off verifier exit cleanly?
docker compose run --rm verify
~~~

Steps 4/5 use the exact user, DB, and table of the **PostgreSQL lab**. If the query throws "relation does not exist," that may itself be the symptom of **incomplete initialization** — do not immediately run `down -v`.

## 12. Checklist When Designing Bootstrap for a New Database Image

1. **Identify the image/tag** and read entrypoint documentation for that exact version.
2. **Identify the actual data directory**, mount named volume/bind mount at the right path; watch for major-version differences.
3. **Identify init condition:** which file/marker makes the image treat the database as existing?
4. **Identify init directory and supported file formats**; do not extrapolate from PostgreSQL to Redis/MongoDB.
5. **Order scripts explicitly** with `01_`, `02_` prefixes; check permissions, interpreter, and line endings.
6. **Use suitable demo credentials/secret files**, never hard-coding real passwords.
7. **Test on fresh data** using queries/assertions to verify schema/seed, not just container running status.
8. **Test on existing data:** recreate/down/up must not accidentally reset schemas.
9. **Simulate init failures** in an isolated lab and define how to handle partial states.
10. **Separate migrations from init**, with versioning, idempotency/rollback, and on-demand execution.
11. **Design targeted healthchecks:** DB accepting connections does not mean schema is valid.
12. **Verify project/volumes before cleanup**; use `down --volumes` only when data destruction is authorized.
13. **Keep logs and secrets safe**, never printing tokens/passwords/customer SQL data.
14. **Document restore steps** and data ownership across dev/test/staging/production.

## 13. Knowledge Self-Check

**Q1.** Does Compose automatically understand and execute every file in `/docker-entrypoint-initdb.d`?  
**Answer:** No. Each image's entrypoint decides whether that directory is supported, which file types are recognized, and when they run.

**Q2.** With `postgres:17-alpine`, why might `docker compose up -d --force-recreate db` not re-run SQL?  
**Answer:** The container is recreated, yet it still attaches the named volume containing an already-initialized PostgreSQL cluster.

**Q3.** Does `docker compose down` delete PostgreSQL's named volume by default?  
**Answer:** No. Data persists, so init generally does not run again on the next `up`.

**Q4.** Does adding `03_late.sql` after first init make PostgreSQL automatically run the new file on restart?  
**Answer:** No. Explicit migrations/SQL operations are required for existing databases.

**Q5.** PostgreSQL script `02_seed.sql` fails after `01_schema.sql` succeeds. Will restarting definitely re-run `02_seed.sql`?  
**Answer:** No. The data directory may already register as initialized, causing the entrypoint to skip all init scripts; inspect for partial state.

**Q6.** Does `pg_isready` succeeding prove table `demo.bootstrap_events` was created and seeded?  
**Answer:** No. It indicates the server accepts connections; run queries to verify schema and data.

**Q7.** Does changing `POSTGRES_DB` or the secret password and restarting create a new DB or rotate passwords on an existing cluster?  
**Answer:** No. Those are init-time settings; changing an existing DB requires appropriate administrative/migration actions.

**Q8.** Can a MongoDB `.js` file be used just like a PostgreSQL `.sql` script?  
**Answer:** No. MongoDB supports JavaScript/`mongosh` per its own image entrypoint.

**Q9.** Does the official Redis image automatically run `seed.sql` inside `/docker-entrypoint-initdb.d` like PostgreSQL?  
**Answer:** Do not assume so. Redis needs its own seeding mechanism such as `redis-cli`, a job, or snapshots.

**Q10.** When do you use `service_completed_successfully` in Compose?  
**Answer:** When a dependent must wait for a one-off job like migrations to finish successfully within a properly designed model.

**Q11.** Does `POSTGRES_PASSWORD_FILE` mean Compose encrypts the host source file?  
**Answer:** No. It is an image convention for reading a password from a file; you must still secure the host/secret file and Docker Engine access.

**Q12.** Why did the lab intentionally use `postgres:17-alpine` instead of an unpinned major-version tag?  
**Answer:** To tie the data mount path to a specific tag's semantics; data/PGDATA storage conventions can change across major versions.

**Q13.** Is `down --volumes` a safe way to upgrade schemas in production?  
**Answer:** No. It can delete database volumes and all data; use controlled migrations instead.

**Q14.** In the lab, why did `docker compose run --rm migrate` add the `migration` record onto existing data?  
**Answer:** Because it is a client service executing SQL **on demand**, independent of the PostgreSQL image's fresh-data-directory condition.

**Q15.** When `03_late.sql` runs after `down -v` and `up`, what does that prove?  
**Answer:** With a new cluster, the image re-enters the init branch and processes existing scripts; the condition is **data state**, not when the file was created.

**Q16.** If `config --quiet` succeeds, is that enough to confirm SQL init succeeded?  
**Answer:** No. That checks the Compose model without running the database; you must inspect logs and run actual queries.

**Key Takeaways:** **Initialization script execution is database-image behavior**, typically running only when the data directory lacks a database. Named volumes preserve data across normal restart/recreate/down cycles; modifying SQL does not re-trigger init. **Migrations are a separate workflow on existing databases**, requiring versioning, permissions, testing, and backups.

## References

- Docker Official Image — [PostgreSQL: Initialization scripts](https://github.com/docker-library/docs/blob/master/postgres/README.md): `/docker-entrypoint-initdb.d`, SQL/shell, empty data directory condition, and mid-init failure risks.
- Docker Docs — [PostgreSQL guide: initialization and data persistence](https://docs.docker.com/guides/postgresql/): init scripts, mounts, storage, tag-specific data path notes.
- Docker Official Image — [MySQL](https://github.com/docker-library/docs/blob/master/mysql/README.md): `MYSQL_*` variables, init script formats, fresh-instance initialization only.
- Docker Official Image — [MariaDB](https://github.com/docker-library/docs/blob/master/mariadb/README.md): `MARIADB_*` variables, entrypoint, and init directory.
- Docker Official Image — [MongoDB](https://github.com/docker-library/docs/blob/master/mongo/README.md): `.js`, `.sh`, `MONGO_INITDB_DATABASE`, fresh instances.
- Docker Official Image — [Redis](https://hub.docker.com/_/redis): Redis configuration, persistence, and entrypoint; not an SQL-init image.
- Docker Docs — [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.condition: service_healthy`, execution ordering.
- Docker Docs — [Compose Workload Specification](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): `service_completed_successfully` for migration jobs.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): provisioning credentials per service.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/) and [`docker volume ls`](https://docs.docker.com/reference/cli/docker/volume/ls/): data lifecycles and controlled volume deletion.
