# Evaluating Database Image Upgrades and Compatibility with Existing Data

## 1. Changing an Image Tag Does Not Automatically Upgrade Data

Suppose an application running with Docker Compose has a PostgreSQL service:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

The application has written many orders into `db_data`. One day, the team changes:

```diff
-    image: postgres:16-alpine
+    image: postgres:17-alpine
```

and runs `docker compose up -d`. Will PostgreSQL 17 automatically open PostgreSQL 16's data, convert its storage format, keep all accounts, schemas, and transactions intact, and continue serving?

**Never assume so.** PostgreSQL uses a **major-version-dependent** data directory format. A PostgreSQL 17 server cannot simply start directly against a PostgreSQL 16 data directory like a routine update. You need a supported **major upgrade procedure**, such as `pg_upgrade` under compatibility rules or a **logical dump/restore** into a fresh data directory.

Conversely, a **minor/patch update within the same major**, such as moving from one PostgreSQL 16.x release to a newer 16.x release, generally preserves compatibility with the existing data directory per PostgreSQL policy. Even then, read release notes, check extensions, configurations, and backups; "same major" **does not** mean zero operational risk.

Several pitfalls mislead operators:

- The new image pulls cleanly, yet the DB container **fails to start** due to incompatible data directories.
- The new DB container starts and reports `healthy`, yet it actually created a **fresh, empty named volume**, making old data appear "lost" to the application.
- Editing `POSTGRES_DB` or `POSTGRES_PASSWORD` in Compose does not alter databases/users in an already-initialized cluster.
- A migration passes in a fresh dev setup yet fails against a **volume holding real schemas and data**.
- Rolling back an image does not roll back schema/data changes written by the newer version.

This lesson, **"Evaluating Database Image Upgrades and Compatibility with Existing Data,"** belongs to the **Database and Initialization** chapter, module **DEVOPS_DOCKER_COMPOSE**. You will learn to evaluate how image version changes affect services, volumes, environment variables, healthchecks, dependent applications, and persistent data; and practice a PostgreSQL 16 → 17 workflow on **test data** across two isolated volumes.

**Learning outcomes:**

1. Distinguish **image**, **container**, **cluster/data directory**, **schema**, and **application data**.
2. Assess risk levels for same-major updates, cross-major upgrades, engine/fork switches, and mount path changes.
3. Understand first-run entrypoint initialization conditions and why init scripts/bootstrap variables do not automatically re-run on existing volumes.
4. Read compatibility signals such as `PG_VERSION`, server version, extension versions, configs, and image metadata.
5. Design controlled backups, restore verification, migrations, cutover, and rollbacks.
6. Run a PostgreSQL 16 → PostgreSQL 17 lab via `pg_dump`/`pg_restore`, **without directly attaching the old data directory to the new major image**.
7. Distinguish `pg_isready` readiness from migrated schemas and verified business data.

> **Data warning:** Every command in this lab is strictly for a **new, disposable Docker project**. Never switch major tags, run `down --volumes`, reset `PGDATA`, or restore over production data without verified backups, rehearsed procedures, and proper approval.

## 2. Five Layers to Separate When Upgrading a Database

### 2.1. Images Hold Software, Not Runtime Data

An image such as `postgres:16-alpine` contains PostgreSQL binaries, libraries, entrypoints, and default configurations. Images change when pulled or rebuilt, while **named volumes** hold database files independently across container recreations.

A simple mental model:

```text
Docker Compose
  |
  +-- image postgres:16-alpine
  |      +-- postgres binaries, libraries, entrypoint
  |
  +-- container db
  |      +-- postgres process
  |      +-- env, user, mounts, healthcheck, network
  |
  +-- named volume db_data
         +-- PG_VERSION
         +-- base/, global/, pg_wal/, ...
         +-- persistent database state from previous runs
```

Swapping the image does not convert volume contents; replacing the container does not create a clean database if mounts still point to the old cluster.

### 2.2. The Data Directory Holds Engine-Level State

In PostgreSQL, the data directory (e.g., `/var/lib/postgresql/data` on images 16/17 used in this lab) holds the **internal files of a PostgreSQL cluster**. It is not a CSV folder you can freely copy between major versions. `PG_VERSION` stores the major version format the cluster was initialized with.

Example:

```text
PG_VERSION = 16
Server binary = PostgreSQL 17.x
→ Cannot be treated as a pair that starts directly on the same data directory
```

**`PG_VERSION` is a signal to read, not a knob to "fix."** Never edit its contents from `16` to `17`: changing text does not convert file formats, system catalogs, or storage structures.

### 2.3. Schemas and Application Data Are Separate Layers

Even when a new engine reads a new cluster, applications can still fail because:

- Schemas lack required tables/indexes/columns.
- New migrations changed data types, constraints, or enums.
- An extension does not yet support the new server version.
- SQL queries/drivers/ORMs depend on altered behavior or syntax.
- Collations/locales and string sorting changed, affecting indexes.
- Existing rows violate constraints introduced by the new schema.

**Engine ready does not mean application ready.** Database upgrades must verify both storage compatibility and the contract between database and application.

### 2.4. Volumes Are Data Identities, Not Just YAML Keys

In Compose:

```yaml
volumes:
  db_data:
```

under project `orders-dev`, the real volume typically takes the project prefix, e.g., `orders-dev_db_data`. If you change `-p`, set `volumes.db_data.name`, or switch to `external: true`, the service may attach a **different volume**.

PostgreSQL may then initialize a brand-new cluster, giving the illusion that "database upgrade succeeded, yet data disappeared." In reality, the old data may still sit in the previous volume. Never delete old volumes or re-import data before inspecting mounts.

### 2.5. Image Tags Are Not Immutable Identities

`postgres:16-alpine` is a major+OS-variant tag; it updates over time to point to newer minor releases. `latest` or broader tags shift even more dramatically. For real-world traceability, record:

- Actual PostgreSQL server version (`SHOW server_version;`).
- Deployed image tag **and image digest/ID**.
- Compose version, resolved configuration, data path, and volume name.
- Extension versions, migration revision, and matching app version.

Never invent a fake digest and treat it as real. Digests must come from verified images/registries in your pipeline.

## 3. Image Change Evaluation Matrix

| Change Type | Example | Can Reuse Old Data Directory Directly? | Required Actions |
| --- | --- | --- | --- |
| Same major, newer minor/patch | PostgreSQL 16.x → newer 16.x | **Normally yes** per PostgreSQL policy, still check | Backup, read release notes, check extensions, controlled restart, run tests |
| Different PostgreSQL major | PostgreSQL 16 → 17 | **Do not start directly** on cluster 16 using server 17 | Choose `pg_upgrade` or logical dump/restore into a fresh 17 data directory |
| Switch base OS variant | Alpine → Debian, same PostgreSQL major | Risk of libc/locale/extension differences despite same major format | Check libc/ICU/collations, extension binaries, backup and test |
| Change `PGDATA`/mount target | `/var/lib/postgresql/data` → elsewhere | Never assume the volume mounted correctly | Read image docs, `PGDATA`, inspect mounts, trace old cluster path |
| Switch engine/fork | PostgreSQL → another engine | **No** binary data compatibility guarantee | Use supported migration, logical export/ETL, app testing |
| Change image with unpopulated volume | New image + new volume | A new cluster may be initialized | Ensure old volume was not dropped accidentally; run init/migrations separately |
| Change image while keeping populated volume | New image + existing volume | Depends on major version, path, and compatibility | Verify **before** starting; keep backup/rollback ready |

This matrix is directional guidance and **does not replace version-specific release notes**. PostgreSQL, MySQL/MariaDB, Redis, and other engines have different upgrade rules, metadata, and utilities. Do not impose PostgreSQL's `PG_VERSION` rules onto every engine.

### 3.1. Questions to Answer Before Changing Tags

1. What **exact** version is the engine currently running? What version is inside the new image?
2. Is this a same-major patch, cross-major upgrade, or OS/architecture variant shift?
3. Where does the data directory reside? Which volume attaches to that path?
4. Is the volume already initialized or empty? Is any data mounted elsewhere?
5. Are extensions, collations, encodings, configs, drivers/ORMs, and SQL compatible?
6. Is there a consistent backup that has **already been restore-tested** on another environment?
7. How long will upgrade downtime last? When must writes be blocked?
8. Post-cutover, where do new writes go? If rolling back, how are post-cutover writes handled?

Change images only once the team has answered every question relevant to its workload.

## 4. Official PostgreSQL Image Initializes Once: Understanding the Entrypoint

When a container starts using the official PostgreSQL image, the entrypoint inspects the data directory state. If the cluster **has not been initialized**, the entrypoint runs `initdb`, creates the initial role/database, and executes init scripts in `/docker-entrypoint-initdb.d` per image rules.

Once a data directory **already is a PostgreSQL cluster** with init metadata, the entrypoint does not treat it as an empty database. Init variables are not re-executed like migrations on every container startup.

### 4.1. `POSTGRES_DB`, `POSTGRES_USER`, and Passwords Are Init Variables

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

On first cluster initialization, these values apply via the image's init workflow. Once `db_data` already holds a database:

- Changing `POSTGRES_DB` in Compose **does not create or rename** databases.
- Changing `POSTGRES_USER` **does not create new users** in the old cluster.
- Changing the secret file referenced by `POSTGRES_PASSWORD_FILE` **does not update passwords** of existing roles.
- Adding new SQL scripts to `/docker-entrypoint-initdb.d` **does not run them** when a new container mounts an already-initialized data directory.

To alter roles/passwords/schemas/databases on existing data, run administrative SQL or **intentional** migrations with privilege controls and backups. Never delete volumes merely to make init scripts "start from scratch."

### 4.2. Docker Copy-Up Is Not Database Migration

When Docker attaches an empty named volume onto an image directory containing files, Docker can populate certain files via initial volume copy-up. For databases, however, creating a cluster via `initdb` is **entrypoint/process logic**, not "Docker auto-migrating a database to a new major."

Two distinct layers:

| Layer | Who Executes? | Upgrades Schema/Data of an Old Cluster to a New Major? |
| --- | --- | --- |
| Docker mount/volume populate | Docker Engine | **No** |
| Entrypoint init on fresh data directory | Image scripts and `initdb` | **No**; creates a fresh cluster |
| Application migrations | Dedicated SQL/ORM job | Transforms app schema/data across versions |
| `pg_upgrade`/logical restore | PostgreSQL tools and ops workflow | Migrates data across majors in a supported manner |

### 4.3. Data Paths Are Part of the Image Contract

`/var/lib/postgresql/data` in the examples applies to **PostgreSQL 16 and 17 images**. Newer image generations may change Dockerfiles, default `PGDATA`, mount recommendations, or versioned layouts.

Therefore, before moving to **any new major tag**, read that tag's documentation, inspect `docker compose config`, and inspect `docker inspect .Mounts`. If the mount points somewhere other than the old cluster, the entrypoint may see an empty data directory and initialize a brand-new cluster. "Container healthy" in that scenario **does not prove old data was preserved**.

## 5. Compatibility Signals: Measure Both Source and Target

### 5.1. Server Version and Data Directory Version

On a running PostgreSQL service:

```bash
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -c "SHOW server_version;"

docker compose -p pg-compat-lab exec -T db16 \
  sh -c 'cat "$PGDATA/PG_VERSION"'
```

These commands target service `db16` from Section 9's lab once the cluster is running. Expected output for the source:

```text
server_version: 16.x
PG_VERSION:     16
```

`SHOW server_version;` reflects the PostgreSQL process **currently accepting connections**. `PG_VERSION` reflects the cluster's on-disk major version. When they do not match, never try to force the server open by editing the version file.

### 5.2. Verify the Image Actually Changed

```bash
docker compose -p pg-compat-lab images
docker compose -p pg-compat-lab ps -a

# Inspect binary inside a pulled image without mounting data
docker run --rm --entrypoint postgres postgres:17-alpine --version
```

The last command **mounts no volume** and just prints PostgreSQL 17's binary version, making it safe to compare against cluster v16 before selecting a migration path.

**Do not assume** completing `docker compose pull` means running containers already use the new image: you still need `up` to update/recreate services. And `up` succeeding still does not prove data migrated cleanly — run queries and tests.

### 5.3. Extensions and Database Features

For PostgreSQL:

```sql
SELECT extname, extversion
FROM pg_extension
ORDER BY extname;

SHOW server_encoding;
SHOW lc_collate;
SHOW lc_ctype;
```

Exact details vary with version/config, but the goal is inventorying extensions and locale/encoding attributes. When using PostGIS, `pgvector`, or other native extensions:

- Confirm extension packages/binaries exist in the target image.
- Confirm extension versions support the new server major.
- Check whether extensions require `ALTER EXTENSION ... UPDATE` or dedicated migrations.
- Never copy compiled extension binaries arbitrarily between Alpine and Debian hoping they work.

For collation/ICU, OS library updates can alter string comparison/sorting rules; check version advisories for collation version checks and index rebuilds where applicable.

### 5.4. Check the Application Contract

Beyond PostgreSQL itself:

- Do drivers/ORMs support the new major version?
- Are any SQL queries or deprecated features changed?
- Do timeouts and pool sizes fit the new connection behavior?
- Do schema migrations run cleanly from the **exact existing schema version**?
- Can background jobs safely run concurrently with migrations?
- Do old and new app versions read/write the same schema simultaneously during rollout?

Never use `pg_isready` as a stand-in for these checks.

## 6. Classifying Upgrade Paths

### 6.1. Same PostgreSQL Major: Controlled Minor/Patch Update

Standard workflow once **release notes confirm compatibility**:

1. Record current server version, image digest, volume source, and available backups.
2. Take a consistent backup, test restore, and prepare rollback per support policy.
3. Drain/coordinate write traffic; schedule a maintenance window if needed.
4. Pull the chosen same-major image and update the container.
5. Check `SHOW server_version;`, DB logs, health, sample data, schemas, and extensions.
6. Run smoke/integration tests before reopening traffic.

Example using a major tag:

```bash
docker compose -p pg-compat-lab pull db16
docker compose -p pg-compat-lab up -d --wait db16
```

**Note:** tag `postgres:16-alpine` may still point to the exact same image as before; those two commands **do not prove a minor upgrade occurred**. Compare digests/IDs and `server_version` before and after. In production, use specific tags/digests tested under change control rather than relying solely on mutable tags.

### 6.2. Cross-Major PostgreSQL: Upgrade the Data, Not Just the Image

For PostgreSQL 16 → 17, two common approaches exist:

| Approach | Idea | Pros | Trade-offs |
| --- | --- | --- | --- |
| `pg_upgrade` | Upgrades the data directory using old and new binaries per PostgreSQL rules | Can speed up handling of large datasets | Requires old/new binaries, layouts, and compatibility checks; not just swapping tags |
| Logical dump/restore | Exports data/schema to a dump and restores into a new major cluster | Easy to understand, safe to test on a **new** volume, good for labs/moderate datasets | Dump/restore duration and downtime can be long; must handle roles/extensions/large objects |
| Custom migration/replication | Incrementally syncs data before cutover | Fits low-downtime requirements | Requires specialized architecture, tooling, and complex testing |

This lesson uses **logical dump/restore** because the objective is learning how to *assess compatibility and keep the source volume safe*, rather than modeling a massive production migration.

**Never run `pg_upgrade` by simply pointing a new image at an old volume.** That utility has strict binary, directory, and workflow requirements. For real clusters, follow the target major's official upgrade docs and rehearse beforehand.

### 6.3. Downtime Boundaries and Post-Dump Writes

If you take a dump at time T1 while the app keeps writing to the source DB until T2, restoring only the T1 dump **will not contain writes between T1 and T2**. At cutover, you must:

- Freeze/halt writes during the downtime window, or
- Use a dedicated change-sync mechanism (logical replication/CDC/supported tooling), then
- Confirm the final data boundary, check consistency, and switch client connections.

Never read "backup succeeded" as "migrated database has every latest transaction" if the source remained writable.

## 7. Backup and Restore: Prerequisites for Upgrade Approval

### 7.1. Backups Must Match Workload and Data Types

PostgreSQL supports logical dumps (`pg_dump`/`pg_dumpall`), physical backups with dedicated tooling, and WAL archiving/PITR. Each serves different needs:

- `pg_dump` captures a consistent logical snapshot of **one database** per PostgreSQL rules; it does not include cluster-wide global roles/tablespaces by default.
- `pg_dumpall --globals-only` exports cluster metadata such as roles, though restoring globals requires handling pre-existing roles and target privileges.
- Physical backup does not mean hot-copying a live volume folder with `cp -r` while the DB accepts writes. Consistent physical backups require PostgreSQL-supported methods and WAL management.
- With multiple databases or external assets, application-level consistency spans beyond a single dump command.

**In the lab**, there is only one small `appdb` with a simple schema, so `pg_dump -Fc` and `pg_restore` suffice for illustration. Production requires inventorying the whole cluster, roles, grants, extensions, tablespaces, jobs, logical replication slots, and external resources per architecture.

### 7.2. "Having a Dump File" ≠ "Usable Backup"

A backup can be unusable if:

- The dump errored partway or missed data.
- The file was truncated/corrupted in transit, lacks read permissions, or sits somewhere slated for cleanup.
- Only one database was dumped while the app uses others too.
- Target roles/extensions were missing, causing restore failure.
- Backups live on the same failing disk/host as the source with no off-host copy.
- Recovery has never been timed against RTO/RPO targets.

A sound criterion is **backup completed cleanly, integrity checked appropriately, restore drill succeeded on an isolated target, and business tests passed**.

### 7.3. Pre-Cutover Checklist

| Item | What to Verify |
| --- | --- |
| Versions | Source/target server versions, image digests, target major, release notes |
| Data | Actual volumes, `PGDATA`, disk usage, schema versions, sample row counts |
| Extensions | Compatible packages and versions; upgrade path if needed |
| Privileges | Roles, grants, authentication, secret rotation |
| Backups | Consistent snapshot/dump, storage location, checksum/access, restore drill |
| Write freeze | Who/what can still write during dump and cutover? |
| Migrations | Order of role/extension creation, restore, application migrations |
| Readiness | DB healthchecks, schema verification, real query tests |
| Applications | Drivers, ORMs, connection strings, pools, background jobs |
| Rollback | Point of no simple return once new writes land in target DB |

## 8. Pre-Upgrade Decision Flow

```mermaid
flowchart TD
    A["Proposed new DB image"] --> B["Identify current server version, digest, and volume/PGDATA"]
    B --> C{"Using existing cluster/data?"}
    C -->|No, clean test env| D["Initialize fresh cluster, run init/migrations/fixtures"]
    C -->|Yes| E{"Changing PostgreSQL major?"}
    E -->|No| F["Read release notes, extensions, back up, test with same data dir"]
    E -->|Yes| G["Select pg_upgrade or dump/restore/replication"]
    G --> H["Provision fresh target or supported upgrade setup"]
    F --> I["Rehearse on data copy"]
    H --> I
    D --> J["Verify schema, health, app contract, data"]
    I --> J
    J --> K{"Restore/migration/smoke tests pass?"}
    K -->|No| L["Abort cutover, keep source, revise plan"]
    K -->|Yes| M["Freeze writes/final sync, switch clients, monitor"]
    M --> N["Retain source/backups per policy and define rollback window"]
```

The decision criterion is not "is the container healthy?" — it is **is the data accurate, is the app compatible, and can rollback succeed within agreed bounds?**

## 9. Preparing the Lab: PostgreSQL 16 Source and PostgreSQL 17 Target

The lab uses **two independent services** and **two independent named volumes**:

```text
                    PostgreSQL 16 (source)
                service db16, volume db16_data
                           |
                   pg_dump -Fc
                           |
                   appdb-before.dump
                           |
                      pg_restore
                           v
                    PostgreSQL 17 (target)
                service db17, volume db17_data
```

The goal is verifying data recovery on the new major **without risking opening the original data directly with binary 17**.

### 9.1. Prerequisites and Boundaries

- Docker Engine and Docker Compose V2 running.
- Able to pull `postgres:16-alpine` and `postgres:17-alpine`.
- Create a **new** working directory `pg-compat-lab/`, never reusing a project DB holding real data.
- Consistently use project name `pg-compat-lab`.
- The lab does not publish PostgreSQL ports to the host; `db16` and `db17` share the project's default network while remaining **two separate clusters**.
- Both fresh named volumes `db16_data` and `db17_data` must not be reused from another lab/stack.
- No backend app beyond PostgreSQL is needed; query via `psql` inside containers to verify data.

**Do not use** `postgres:latest`, do not secretly swap `db16_data` into `db17_data`, and never run lab steps against production volumes.

### 9.2. Host Directory Structure

```text
pg-compat-lab/
├── compose.yaml
├── .gitignore
└── secrets/
    └── db_password.txt
```

To keep the lab self-contained, `db_password.txt` holds a **test-only password used nowhere else**. Never commit the secret file. With Bash/Zsh inside the lab folder:

```bash
mkdir -p secrets
printf '%s\n' 'lab-only-not-for-real-data' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

With PowerShell on Windows, create `secrets` via File Explorer or `New-Item`, then save `secrets/db_password.txt` as UTF-8 text containing a single line `lab-only-not-for-real-data`. Avoid production credentials and never share this file.

`.gitignore`:

```gitignore
secrets/
*.dump
```

`.gitignore` reduces accidental commits of backups and secrets **if** working inside Git, though it is not encryption or access control. Dump files still hold data and require secure storage policies.

### 9.3. `compose.yaml` — Two Services and Two Volumes

```yaml
services:
  db16:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db16_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

  db17:
    profiles: ["migration"]
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db17_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

volumes:
  db16_data:
  db17_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Configuration notes:**

1. `db16` is the source cluster using volume `db16_data`.
2. `db17` belongs to profile `migration`, starting only when selected/enabled; it uses a **separate volume** `db17_data`.
3. Both share the same **lab dummy password** to simplify testing; production needs separate migration secrets/roles and strict password policies.
4. `POSTGRES_PASSWORD_FILE` lets the official image read the password from the secret file when **initializing a fresh cluster**; it does not reset passwords on existing clusters.
5. `pg_isready -h 127.0.0.1` checks TCP acceptance after startup. This is basic readiness, **not schema or data verification**.
6. No `ports` are declared, so neither container publishes port 5432 to the host. Both services can listen on **5432 inside their respective containers**, reachable by service name on the Compose network if needed.
7. `restart: "no"` keeps the container stopped for easy inspection if an error occurs, avoiding masking startup errors inside crash loops.

### 9.4. Preflight

```bash
docker compose version
docker compose -p pg-compat-lab config --quiet
docker compose -p pg-compat-lab config --services
```

If Compose complains about a missing secret file, check `./secrets/db_password.txt`. `config` validates the model rather than proving containers boot or databases serve queries.

If project/volumes for `pg-compat-lab` already exist from earlier work, **do not treat it as a "clean" lab**. Verify data ownership first, then either choose a fresh project name used consistently across every command or stop and consult the administrator.

## 10. Lab A — Create Database and Intentional Data on PostgreSQL 16

### 10.1. Start the Source

```bash
docker compose -p pg-compat-lab up -d --wait db16

docker compose -p pg-compat-lab ps
docker compose -p pg-compat-lab logs --tail=50 db16
```

First run sees an empty `db16_data`, so the official entrypoint initializes a new PostgreSQL cluster. The server then listens, passes its healthcheck, and `up --wait` finishes.

If your CLI lacks `--wait`, use `up -d db16`, inspect `ps`/`logs`, and test `pg_isready`. **Do not start DB 17 until DB 16 is stable.**

### 10.2. Create Data with SQL

```bash
# Create test table in appdb
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE lab_orders (order_id integer PRIMARY KEY, note text NOT NULL);"

# Insert two sample rows
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_orders (order_id, note) VALUES (1, 'created-on-16'), (2, 'must-survive-upgrade');"

# Read back directly from source
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "TABLE lab_orders;"
```

Expected output:

```text
 order_id |         note
----------+----------------------
        1 | created-on-16
        2 | must-survive-upgrade
```

Spacing/formatting may vary slightly depending on `psql` output settings; verify **both IDs 1 and 2 and their `note` values**.

### 10.3. Record Current Cluster Major Version

```bash
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -c "SHOW server_version;"

docker compose -p pg-compat-lab exec -T db16 \
  sh -c 'printf "PGDATA=%s\n" "$PGDATA"; cat "$PGDATA/PG_VERSION"'

docker compose -p pg-compat-lab images
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Expected: server version starts with `16.`, `PG_VERSION` contains `16`, and the source named volume carries the project prefix (typically `pg-compat-lab_db16_data`).

**Never edit `PG_VERSION`.** It is compatibility metadata, not an upgrade button.

## 11. Lab B — Dump from Source and Verify the Backup File

### 11.1. Dump to an In-Container File, Then Copy to Host

To avoid shell encoding/byte corruption via stdout redirection — especially in Windows PowerShell 5.1 — the lab writes `pg_dump -f` inside the container and uses `docker compose cp` to extract the **binary custom-format** file:

```bash
# -Fc outputs custom format suitable for pg_restore
docker compose -p pg-compat-lab exec -T db16 \
  pg_dump -U appuser -d appdb -Fc -f /tmp/appdb-before.dump

# Inspect archive object list (not yet a restore drill)
docker compose -p pg-compat-lab exec -T db16 \
  pg_restore --list /tmp/appdb-before.dump

# Copy intact binary file to host lab directory
docker compose -p pg-compat-lab \
  cp db16:/tmp/appdb-before.dump ./appdb-before.dump
```

`appdb-before.dump` on the host is a **test backup holding data** — never commit or share it publicly. For real data, enforce access control, encryption, and storage independent of the source host/container per backup policy.

### 11.2. Do Not Rely Only on Exit Codes to Verify Backups

`pg_dump` exiting 0 and `pg_restore --list` reading the archive are only initial signals; **they do not prove all tables/roles/extensions restore cleanly**. The real proof is restoring into **PostgreSQL 17 with a fresh volume** and querying the data back.

You can record a host file checksum to detect transfer/storage corruption:

```bash
# Linux/macOS have sha256sum or shasum depending on OS
sha256sum appdb-before.dump
```

On PowerShell:

```powershell
Get-FileHash -LiteralPath .\appdb-before.dump -Algorithm SHA256
```

Checksums detect byte changes, **but do not prove the archive holds complete data or will restore**. Never skip restore testing just because a hash matches.

### 11.3. Why Not Copy the Volume Directly While PostgreSQL Writes?

A naive backup like:

```text
Running DB taking writes → recursive copy of data directories → treated as backup
```

can capture files at inconsistent moments lacking matching WAL/metadata, yielding an **unrecoverable** copy. The lab uses `pg_dump` for a small database; large datasets need PostgreSQL-supported consistent backup tools and explicit RPO/RTO designs.

## 12. Lab C — Create a Fresh PostgreSQL 17 Cluster and Restore Data

### 12.1. Inspect Image 17 Without Touching the Old Volume

```bash
docker run --rm --entrypoint postgres postgres:17-alpine --version
```

This prints only the binary version **without mounting** `db16_data`. Seeing binary 17.x against `db16_data/PG_VERSION` = `16`, never edit `compose.yaml` to point server 17 directly at `db16_data`.

### 12.2. Initialize the Target Database on Its Own Volume

```bash
docker compose -p pg-compat-lab --profile migration \
  up -d --wait db17

docker compose -p pg-compat-lab --profile migration ps
docker compose -p pg-compat-lab --profile migration \
  logs --tail=60 db17
```

Because `db17_data` is an empty fresh volume, the PostgreSQL 17 entrypoint initializes a **brand-new cluster 17**, database `appdb`, and lab role `appuser`. It **does not** read `db16_data`, since Compose mounted a separate volume.

Check:

```bash
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb -c "SHOW server_version;"

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 sh -c 'cat "$PGDATA/PG_VERSION"'
```

Expected: server version starts with `17.` and `PG_VERSION=17`. `lab_orders` does not yet exist on the target DB until restore runs.

### 12.3. Copy the Dump into the Target Container

```bash
docker compose -p pg-compat-lab --profile migration \
  cp ./appdb-before.dump db17:/tmp/appdb-before.dump

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 pg_restore --list /tmp/appdb-before.dump
```

This transfers the **test archive**, avoiding sharing a writable volume between two PostgreSQL servers. In the lab, a single backup filename suffices; production requires versions, timestamps, checksums, snapshot provenance, and privilege controls.

### 12.4. Restore into the New Database

```bash
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 pg_restore \
  -U appuser -d appdb \
  --no-owner --no-acl --exit-on-error \
  /tmp/appdb-before.dump
```

Option explanations:

- `-U appuser -d appdb`: restores using the role/db initialized on the new cluster.
- `--no-owner`: skips restoring archive object ownership; objects become owned by the restoring role per standard rules.
- `--no-acl`: skips `GRANT`/`REVOKE` statements from the archive, keeping the lab independent of specific privilege configs.
- `--exit-on-error`: aborts immediately on any SQL error rather than continuing and leaving partial output.

**Production warning:** `--no-owner --no-acl` fit **simple labs**, **not proving production access controls were preserved**. Real environments must migrate roles, grants, ownership, extensions, tablespaces, and security policies explicitly. `pg_dumpall`/`pg_restore` offer other flags as needed.

This restore command targets a **fresh target cluster without `lab_orders`**. Re-running it on an already-restored DB may throw "relation already exists." **Never fix that by automatically dropping a database holding real data.** Provision a clean target for each rehearsal or reset disposable lab data explicitly.

### 12.5. Verify Data and Schema on PostgreSQL 17

```bash
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "TABLE lab_orders;"

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "SELECT COUNT(*) AS total_orders FROM lab_orders;"

docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb \
  -c "SHOW server_version;"
```

Expected:

```text
order_id=1, note=created-on-16
order_id=2, note=must-survive-upgrade
total_orders=2
server_version=17.x
```

**This is the key learning outcome:** a PostgreSQL 17 server on a fresh 17 data directory successfully reads tables and rows exported from PostgreSQL 16 via logical restore.

Real applications require deeper checks: schema objects, constraints, indexes, extensions, roles, privileges, business queries, performance, replication/backup, collations, large objects/LOBs, timestamp handling, and API/worker connectivity.

### 12.6. Compare Source and Target Before Cutover

```bash
# Source remains PostgreSQL 16
docker compose -p pg-compat-lab \
  exec -T db16 psql -U appuser -d appdb \
  -c "SELECT COUNT(*) AS source_count FROM lab_orders;"

# Target is PostgreSQL 17
docker compose -p pg-compat-lab --profile migration \
  exec -T db17 psql -U appuser -d appdb \
  -c "SELECT COUNT(*) AS target_count FROM lab_orders;"
```

Notice `db16` and `db16_data` remain untouched as an initial safety boundary. Do not delete `db16_data` right away just because `target_count=2`; keep the source according to your rollback window and backup policy.

## 13. Why "New Cluster Initialized Cleanly" Can Fool Operators

Suppose an operator edits `compose.yaml` from:

```yaml
volumes:
  - db16_data:/var/lib/postgresql/data
```

to:

```yaml
image: postgres:17-alpine
volumes:
  - empty_new_data:/var/lib/postgresql/data
```

where `empty_new_data` is a brand-new volume. PostgreSQL 17 **initializes a new cluster and reports healthy**. Yet the app querying `lab_orders` sees no tables or data. That is not a successful migration; it is a **blank new database**.

Inspect both **`.Mounts.Name/Source/Destination`** and actual data:

```bash
docker compose -p pg-compat-lab ps -a
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Get the container ID and inspect `.Mounts`. Never assume a volume was deleted simply because a service cannot see data: it may be attached to a **different volume**.

## 14. Healthchecks, Init Scripts, and Migrations Are Three Separate Conditions

In a stack with API, Redis, and PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0  # Illustrative config, not a provided image
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 5s
      retries: 10
```

When `db` is `healthy`, all Compose knows is that the **healthcheck passed**. It does not verify schema versions or order counts.

### 14.1. Use a Migration Job When Schemas Need Updates

Dependency pattern:

```yaml
services:
  db:
    image: postgres:17-alpine
    # Declare volumes, secrets, and healthcheck per real stack.

  migrate:
    image: example/migrator:1.0  # Illustrative
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
```

In this structure:

1. DB must be healthy before migration runs.
2. Migration must **finish with exit code 0**.
3. Only then does Compose start the API per `service_completed_successfully`.

This is a **relationship pattern**, not a complete migration system. Production requires proper migration tooling, locking/idempotency, transactions, schema compatibility, backups, and rollout strategies.

### 14.2. Post-Startup Retries and Checks Remain Essential

`depends_on` mainly coordinates startup. Once the API is running, the database may restart, old connections may drop, or schemas may undergo upgrades. Applications need timeouts/retries, connection-pool reconnection, and categorized error handling.

If the database is healthy yet the API still errors:

- Verify URL/host `db:5432`, Compose network DNS, and credentials.
- Check whether schema migrations actually succeeded.
- Verify environment variables/secrets materialized when the container started.
- Run business-query checks, not just `pg_isready`.

## 15. Cutover and Rollback: Harder Than Changing an Image Tag

### 15.1. Dividing Responsibilities Before Cutover

A cutover plan should explicitly assign:

| Phase | Responsibility | Evidence |
| --- | --- | --- |
| Preflight | DBA/DevOps/app teams verify versions, backups, extensions | Review checklist, dump/restore rehearsal |
| Freeze writes / final sync | App/DB owners | Confirmed zero unexpected writers |
| Migration | Tooling and responsible operators | Migration logs, exit codes, data reconciliation |
| Cutover | Controlled switch of connection target/routing | App connects to new DB, smoke tests pass |
| Observe | Monitor errors, latency, data accuracy | Metrics/logs, critical-flow verification |
| Rollback decision | Responsible team and approvers | Decision cutoff, tracking post-cutover writes |

### 15.2. Why Rollback Is Not Simply Reverting to `postgres:16`

Once PostgreSQL 17 accepts new transactions, two data states exist:

```text
Source DB16 (at dump/cutover time):       data A
Target DB17 (post-cutover):               data A + new transactions B
```

If you point the app back to DB16 without syncing transactions B, users can **lose writes created after cutover**. Additionally, if backward-incompatible schema migrations ran, the old app may fail to read DB17.

Therefore, define:

- **Rollback window:** before accepting new writes, while restoring from backup is acceptable, or past the threshold requiring forward-fix?
- **Delta data:** if rolling back after writes occurred, is there a safe reverse-sync/recovery plan?
- **Application compatibility:** is the old app compatible with the new schema?
- **When to retire the old cluster:** never delete right after smoke tests pass; retain per retention/backup policy.

A rollback plan that ignores **post-cutover writes** is incomplete.

### 15.3. Never Use `docker compose down --volumes` as a Rollback

`down --volumes` can delete project-managed named volumes. It **does not** "revert to pre-upgrade data"; it can wipe the very source needed for recovery.

If migration fails, preserve both source and target volumes, gather logs/`inspect` data, and restore from backup **to an appropriate location** per your tested plan. Only clean up resources once confirmed the data is no longer needed.

## 16. Workflows for Dev, CI, and Single-Host Deployments

### 16.1. Local Development

For dev:

- Use isolated project names/volumes per experiment.
- Test both **fresh clusters** and **pre-populated clusters** to catch init-script once-only bugs.
- Test same-major and cross-major upgrades using **copies/dumps of dummy or anonymized data**.
- Never let one developer change a major tag and write directly to a shared team volume.
- Track versions/seeds/migrations in the repo rather than relying on "it worked on my machine last week."

### 16.2. Integration Testing and CI

A CI pipeline for DB upgrades should include at least:

1. Isolated project creation with images pinned to test versions.
2. Initializing the **source** DB version and seeding a representative dataset.
3. Taking a backup or running designed migrations.
4. Creating the **target** DB version on a separate volume and restoring/migrating.
5. Running schema checks, permission tests, and API/worker integration tests.
6. Archiving exit codes, restore logs, image/digest info, and verification artifacts.
7. Cleaning up test projects, without deleting investigation artifacts before collecting logs.

If a pipeline only stands up a clean PostgreSQL 17 and runs tests, it **has not tested the upgrade path from populated PostgreSQL 16**.

### 16.3. Single-Host Deployment

When using Compose on a single host:

- Verify free disk space for **source data, backup, and target simultaneously**. Logical restores can temporarily require more space than the dump size.
- Estimate downtime for dump/restore, index builds, and migrations.
- Check CPU/RAM/I/O to avoid OOMs or severe contention during restore.
- Never publish DB ports to the Internet just to run migrations. Run utilities on the same network or over secured channels.
- Respect `stop_grace_period` when stopping the DB to protect transactions/backups; never send `SIGKILL` just to speed up upgrades.
- Monitor disk, WAL, DB connections, replication (if any), locks, and app errors.

## 17. Diagnosing Common Upgrade Failures

| Symptom | Hypothesis to Check | Remediation |
| --- | --- | --- |
| PostgreSQL 17 fails to start on old volume | `PG_VERSION` is 16; major mismatch | Do not edit `PG_VERSION`; use `pg_upgrade` or dump/restore to fresh 17 cluster |
| New image runs yet tables disappeared | Service mounted a different volume; fresh DB initialized | Inspect mounts, project/name/PGDATA; preserve old volume, verify data |
| Changed `POSTGRES_DB` yet new DB missing | Data directory already initialized; entrypoint skipped init | Run intentional SQL/migrations |
| Changed `POSTGRES_PASSWORD_FILE` yet old password still works | Role already exists; secret file does not auto-update role passwords | Rotate password via SQL/proper procedure |
| Added SQL to `docker-entrypoint-initdb.d` yet ignored | Old volume already contains a cluster | Convert into versioned migration job |
| `pg_restore` fails with relation exists | Target not empty or job re-ran | Use a clean target for rehearsal; manage resets without blindly deleting production |
| `pg_restore` fails with role does not exist | Global roles/ownership not transferred | Back up/restore globals in order, check grants, or map roles explicitly |
| Extension fails to create | Target image lacks extension package/version | Check extension support, packaging, and migrations |
| DB healthy yet API fails | Schema/driver/config/permission incompatibility | Smoke/integration tests, verify migrations and connection strings |
| `server_version` unchanged after tag edit | Image not pulled, tag shares same digest, or container not recreated | Compare image tag/digest, run `pull`/`up`, query server |
| PostgreSQL running yet `pg_isready` fails | Healthcheck uses wrong host, role, db, or privileges | Inspect healthcheck command inside container and logs |
| Restore succeeds yet recent data missing | Dump taken while app still writing; no delta sync | Enforce write freeze/cutover and sync remaining changes |
| Old data exists yet API sees none | `DATABASE_HOST` points to new DB or different project | Check DNS/service, effective env, mounts, and dataset |
| Restored DB lacks permissions | Used `--no-owner --no-acl` in lab or skipped roles/grants | Manage production ownership and privileges separately |
| Rollback lost recent orders | Recent writes existed only in target DB | Follow rollback plan with data reconciliation; do not blindly revert connection strings |
| Hot volume copy fails to restore | Physical copy was inconsistent | Use PostgreSQL-supported backup tools and proper backup/WAL methods |
| New cluster fails to initialize | Missing secret file, wrong path/permissions, disk full | Read `logs`, `config`, mounts, disk, secrets |
| Upgrade slow or times out | Large data, index rebuilds, CPU/I/O bottlenecks, locks | Measure space/time, rehearse, monitor, adjust plan |

### 17.1. Non-Destructive Investigation Commands in the Lab

```bash
docker compose -p pg-compat-lab --profile migration config --quiet
docker compose -p pg-compat-lab --profile migration ps -a
docker compose -p pg-compat-lab --profile migration logs --tail=100 db16 db17
docker compose -p pg-compat-lab images
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab

# Source PostgreSQL server version
docker compose -p pg-compat-lab exec -T db16 \
  psql -U appuser -d appdb -c "SHOW server_version;"

# Target PostgreSQL server version
docker compose -p pg-compat-lab --profile migration exec -T db17 \
  psql -U appuser -d appdb -c "SHOW server_version;"
```

If a service has exited, `exec` cannot run; inspect `ps -a`, `logs`, and `docker inspect` before deciding to restart it.

### 17.2. Inspecting Mounts of Each Cluster

In Bash/Zsh:

```bash
old_id="$(docker compose -p pg-compat-lab ps -q db16)"
new_id="$(docker compose -p pg-compat-lab --profile migration ps -q db17)"

docker inspect --format '{{json .Mounts}}' "$old_id"
docker inspect --format '{{json .Mounts}}' "$new_id"
```

In PowerShell:

```powershell
$oldId = docker compose -p pg-compat-lab ps -q db16
$newId = docker compose -p pg-compat-lab --profile migration ps -q db17

docker inspect --format '{{json .Mounts}}' $oldId
docker inspect --format '{{json .Mounts}}' $newId
```

Expect `db16` to use `db16_data` and `db17` to use `db17_data`, both at destination `/var/lib/postgresql/data`. **Same destination does not mean same source.** If two services point to the exact same PGDATA source, stop and investigate; **never let two PostgreSQL servers write concurrently to the same cluster directory**.

### 17.3. Reading Startup Errors Promptly

Docker can create a container whose DB process exits immediately. When that happens:

```bash
docker compose -p pg-compat-lab --profile migration ps -a
docker compose -p pg-compat-lab --profile migration logs --timestamps --tail=100 db17
```

For an existing container, `docker inspect .State.ExitCode` and `.State.Error` can add context, though an empty `State.Error` does not mean the application succeeded. PostgreSQL logs are the primary source for why the server rejected a data directory, permissions, or extensions.

Do not prematurely remove/recreate containers and wipe metadata before collecting evidence.

## 18. Scenario Evaluation Exercises

### Question 1. Patch Update or Major Upgrade?

A cluster runs PostgreSQL 16.x, and the team wants a newer PostgreSQL 16.x image. Is a full dump/restore mandatory just because the minor version increased?

**Suggested answer:** Not by default. Updates within the same PostgreSQL major usually support reusing the existing data directory, yet you must still read release notes, back up, check extensions/configs, and test on representative data. Never call it "100% risk-free" or forget to verify image digests.

### Question 2. Switch 16 → 17 and Run `up`

The original volume has `PG_VERSION=16`. An operator changes the image to `postgres:17-alpine` while keeping the same mount source/target. Should this run straight in production?

**Answer:** No. PostgreSQL 17 does not use a cluster 16 directory directly like a patch update. Use `pg_upgrade` or supported logical dump/restore with backups and rehearsal.

### Question 3. Why Is the New DB Healthy Yet Missing Orders?

After bumping the tag, the admin also changed `db_data` to `db_data_v2`. The new DB is healthy, yet `orders` does not exist. Is old data definitely lost?

**Answer:** No. The container likely initialized a **fresh named volume**, while the old volume still exists. Check project name, `docker volume ls`, and `docker inspect .Mounts`, then inspect the old data source before taking action.

### Question 4. Changing Password in Env File

PostgreSQL already has a cluster on its volume. The team points `POSTGRES_PASSWORD_FILE` to a file with a new password and recreates the container. Does `appuser`'s password change automatically?

**Answer:** Not automatically. That variable applies during initial cluster creation. For existing roles, run proper password rotation/admin SQL and test connections.

### Question 5. Adding an Init Script

The team adds `/docker-entrypoint-initdb.d/002-new-tables.sql` and runs `docker compose restart db`. Will the script automatically execute against a 2-year-old database?

**Answer:** Not via the initial bootstrap hook. The volume already holds a cluster; run versioned migration jobs with data controls rather than resetting volumes to run init scripts.

### Question 6. Does a Backup Mean a File Exists?

`pg_dump -Fc` created `orders.dump`, yet the team has not tested restoring it. Is it sufficient to approve a production upgrade?

**Answer:** Not yet. Verify the dump completed cleanly, covers full scope (roles/extensions/related DBs), is uncorrupted, restores cleanly onto an isolated target, and meets business/RPO/RTO checks.

### Question 7. Two Clusters and Two Volumes

In the lab, both `db16` and `db17` listen on port 5432 inside their containers without publishing host ports. Do they conflict?

**Answer:** No, because each container has its own network namespace; clients on the Compose network call `db16:5432` or `db17:5432`. You do not need two published host ports to practice restoring.

### Question 8. Restored Data Without Roles

A custom-format dump restored cleanly with `--no-owner --no-acl` and the data looks right. Can we conclude production access permissions were preserved?

**Answer:** No. Those two flags deliberately strip archive ownership and grants in the lab. Production requires explicit plans to restore roles/permissions, secrets, and access policies.

### Question 9. Healthcheck Passed

`pg_isready` reports DB 17 healthy. The API queries `orders` and fails with "relation does not exist." Should `depends_on` be switched back to `service_started`?

**Answer:** No. `pg_isready` only checks that the database accepts connections; the schema has not been migrated/restored yet. Run proper migrations, verify schema/data, and let the API start only once business prerequisites are met.

### Question 10. Cutover Already Took New Transactions

DB17 already processed 100 new orders post-cutover. The team wants to roll back by switching the API back to the old DB16. What is the problem?

**Answer:** The new orders exist only in DB17; reverting to DB16 loses them from the system's view. You need delta data sync/reconciliation plans, defined rollback windows, and app/schema compatibility checks.

### Question 11. Image Updated Yet Server Version Unchanged

After `docker compose pull db16` and `up -d`, `SHOW server_version` still shows the old version. Is the volume refusing to update?

**Answer:** No. The registry tag may not have changed digests, the container may not have recreated, or you may be querying the wrong project/DB. Volumes do not hold PostgreSQL binaries. Compare image tag/digest, IDs, containers, and real server versions.

### Question 12. Two PostgreSQL Servers Sharing One Volume

A student suggests running `db16` and `db17` simultaneously, both mounting `db_data:/var/lib/postgresql/data`, to test if data syncs. Should you do this?

**Answer:** No. Two PostgreSQL servers must never write to the same cluster directory simultaneously, plus there is major-version incompatibility. To test a new major, create a **separate target volume** and use supported migration/restore methods.

## 19. Database Image Evaluation and Upgrade Checklist

- [ ] I know the **running server version**, image tag/digest, Engine/Compose versions, and target version.
- [ ] I classified the change: **same major**, **cross-major**, **OS variant change**, or **engine/fork switch**.
- [ ] I verified the exact project name, service, `PGDATA`, mount source, and named volume holding real data.
- [ ] I understand changing images **does not convert an old volume into a new major cluster**.
- [ ] I will never edit `PG_VERSION` or mount old data directly under a new major binary just to "try it."
- [ ] I do not confuse a fresh cluster initialized from an empty volume with an upgraded old cluster.
- [ ] I understand `POSTGRES_DB`, `POSTGRES_USER`, passwords, and init scripts serve first-run initialization, not migrating existing databases.
- [ ] I inventoried extensions, schemas, locales/collations, roles/grants, drivers/ORMs, and dependent apps.
- [ ] I have a consistent, protected backup that has **already been restore-tested** on an isolated environment.
- [ ] I measured disk/RAM needs and dump/restore/index-build times to plan downtime/RPO/RTO.
- [ ] I have a workflow to handle writes occurring between dump time and cutover.
- [ ] I keep source and target volumes separate during rehearsals; never let two PostgreSQL servers write to the same PGDATA.
- [ ] I use healthchecks for **connection-level** readiness, while running migrations and integration tests to verify schemas/business logic.
- [ ] I verify data via queries, constraints, samples/checksums, and privileges rather than relying solely on `COUNT(*)`.
- [ ] I have a rollback plan accounting for **post-cutover writes** and schema compatibility.
- [ ] I never put real passwords into Compose YAML, images, Git, logs, or unguarded shared dumps.
- [ ] I never use `docker compose down --volumes` to roll back or troubleshoot database startup errors.
- [ ] I collect logs/inspects/image digests before recreating/removing containers during an incident.

## 20. Safe Lab Cleanup and Conclusion

### 20.1. Collect Evidence Before Cleanup

Once done practicing, preserve these records:

```bash
docker compose -p pg-compat-lab --profile migration ps -a
docker compose -p pg-compat-lab --profile migration images
docker compose -p pg-compat-lab --profile migration logs --tail=30 db16 db17
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

The lab created `appdb-before.dump` on the host. It is a test backup you can use to rehearse restores again; **it is not automatically deleted** when cleaning up containers.

### 20.2. Stop Containers While Keeping Both Named Volumes

```bash
docker compose -p pg-compat-lab --profile migration down
```

By default, `down` stops and removes project containers and networks, **preserving named volumes** `db16_data`/`db17_data`. You can double-check:

```bash
docker volume ls --filter label=com.docker.compose.project=pg-compat-lab
```

Only when **certain** both volumes and the dump file are disposable lab artifacts should you run precisely scoped deletion commands. Never embed `down --volumes` into automated scripts without guards, especially in environments shared with real databases.

### 20.3. What Was Proven in the Lab?

| Observation | Meaning |
| --- | --- |
| `db16` had `PG_VERSION=16` and `lab_orders` data | The old cluster genuinely held data worth keeping |
| `pg_dump -Fc` produced a readable archive | Produced a logical export of one database |
| `db17` had `PG_VERSION=17` on a **different volume** | The new major cluster initialized independently |
| `pg_restore` into DB17 succeeded | Lab schema/data moved cleanly across major versions |
| Querying DB17 returned both orders | Required compatibility for the small dataset verified |
| DB16 still read old data | Source volume was never opened directly as a 17 data directory |

**Nothing in the lab proves** that a terabyte-scale production database with many roles/extensions, logical replication, custom collations, or continuous writes can upgrade with the same timing or procedures. Rehearse on representative copies and follow official documentation for your exact engine and version.

**Key Takeaways:** Evaluating a database image upgrade must start with **existing data**, not merely Docker tags. In PostgreSQL, **same-major minor updates** normally reuse the current data directory after checking prerequisites; **cross-major upgrades** require supported data migration methods such as `pg_upgrade` or logical dump/restore. Always verify **image/binary versions, `PG_VERSION`, exact volumes, init semantics, extensions, schemas, restore-tested backups, and post-cutover data**. A `healthy` container only proves the healthcheck passed; it does not prove old data stayed intact or applications are compatible. Good procedures preserve a **safe path back**, not merely getting a new container started.
