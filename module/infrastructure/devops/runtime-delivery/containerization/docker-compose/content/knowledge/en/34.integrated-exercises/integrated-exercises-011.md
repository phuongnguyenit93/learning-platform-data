# Backing Up and Restoring a Database into a New Project

## Lab Objectives

In the **Integrated Practice** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you will apply Docker Compose to declare and operate multi-container applications with **services, networks, volumes, environment variables, secrets, healthchecks, and dependencies**. This lesson focuses on an operational task with measurable results: **backing up PostgreSQL from Compose project A and restoring that data into a brand-new Compose project B**.

Both projects can share the same image, Compose file, and `db` service name, yet they **must have distinct namespaces, containers, networks, named volumes, and passwords**. The backup archive acts as a controlled bridge from source to target — never reattaching the source volume to the new project.

### Scenario

An "orders" application runs PostgreSQL inside Compose project `lab-source`. The database holds two orders. You will:

1. Seed sample data into the source.
2. Record a pre-backup data fingerprint.
3. Use `pg_dump -Fc` to produce a logical archive in the host backup directory.
4. Generate a checksum to detect archive tampering or corruption.
5. Insert an extra order into the source **after** taking the backup.
6. Create a brand-new `lab-target` project with its own database password and volume.
7. Verify the target is genuinely empty.
8. Verify the checksum and run `pg_restore` into the target with explicit confirmation.
9. Compare the target against the source state **before** the backup.
10. Verify the current source still retains the new order and the target did not accidentally share the source volume.
11. Clean up projects accurately without inadvertently deleting named volumes or backup artifacts.

~~~mermaid
flowchart LR
    S["Project lab-source<br/>source db + pgdata"] -->|"pg_dump -Fc"| B["Archive appdb-ID.dump<br/>SHA-256 on host"]
    B -->|"verify checksum"| R["Restore job of lab-target"]
    R --> T["Project lab-target<br/>target db + pgdata"]
    S -. "No shared container/network/volume" .- T
~~~

**Mandatory result:** After the post-backup write, the source holds **3 orders**, whereas the target restored from the earlier archive holds **2 orders**. Both projects use separate named volumes and independent database passwords.

### What You Will Learn

- Why `docker compose down`, `restart`, `up --force-recreate`, and `docker commit` are **not database backup methods**.
- How **project names** differ from service names, container names, and physical volume names.
- Using `-p` and `--env-file` to deploy the **exact same Compose model** as two isolated environments.
- Why `--env-file` feeds **interpolation**; only variables declared in `environment` enter the container.
- Granting distinct secrets per service instead of hardcoding passwords in YAML or CLI arguments.
- Using healthchecks to wait for PostgreSQL to accept connections without confusing readiness with data correctness.
- Running a one-off backup container connecting over the Docker network, **never copying a live PGDATA directory**.
- Using `pg_dump` custom format, `pg_restore --list`, SHA-256 checks, and restoring into an empty database.
- Recognizing scope limits: a single-DB logical dump does **not** automatically capture cluster globals, file uploads, external volumes, or continuous point-in-time recovery.
- Designing pre-restore guardrails: right target, empty target, valid checksum, explicit operator confirmation.
- Verifying data with stable row counts and fingerprints rather than merely checking container `running` status.
- Adapting this workflow to CI/staging or separate hosts with access controls, off-host backup storage, and restore drills.

## 1. Defining "Restoring into a New Project" Precisely

Each Compose project owns an isolated resource namespace. Given the same file:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
~~~

these commands:

~~~bash
docker compose -p lab-source up -d db
docker compose -p lab-target up -d db
~~~

create **two** `db` containers and **two** separate named volumes, typically named along the lines of:

~~~text
lab-source-db-1          -> lab-source_pgdata
lab-target-db-1          -> lab-target_pgdata
~~~

These names are illustrative. Always inspect actual physical object names in Docker using `docker compose ps` and `docker volume ls`.

Conditions required for real separation:

- Do not hardcode `container_name: shared-db`.
- Do not set `volumes.pgdata.name: fixed_shared_name` or `external: true` pointing to the same volume.
- Do not bind mount the same host directory as `PGDATA` into both containers.
- Do not use `network_mode: host` or attach both projects to a shared network unintentionally.
- Do not publish the same host IP/port for two PostgreSQL instances running concurrently.
- Do not accidentally reuse the same `-p`, `COMPOSE_PROJECT_NAME`, or secret files across source and target.

Having one `compose.yaml` does not automatically isolate projects. **The `-p` flag explicitly chooses the namespace** and takes high precedence in determining the project name. In modern Compose, named volumes are typically project-scoped; however, this is a naming/organizational boundary, not a security boundary against anyone holding administrative Docker Engine access.

### New Project vs. Cloning a Volume

| Approach | Outcome | Is it restoring into a new project? |
| --- | --- | --- |
| `docker compose -p lab-source restart db` | Restarts the **same** container | No |
| `docker compose -p lab-source up -d --force-recreate db` | New container, reuses source volume | No |
| `docker compose -p lab-target up -d db` | Creates **new, initially empty** DB/container/volume | Provisions infrastructure, **contains no data yet** |
| Mounting `lab-source_pgdata` into target | Target uses **live source data**, risking write conflicts | **Unsafe**, wrong approach |
| Source logical dump → archive → verify → restore into empty target DB | Data transferred safely via PostgreSQL tooling | **Correct** |
| Raw PGDATA backup/restore via proper physical backup/PITR workflow | File/cluster-level recovery with dedicated tooling | Valid in another architecture, **not this lab** |

## 2. Scope and Consistency of `pg_dump`

`pg_dump` creates a logical PostgreSQL database export from a consistent transaction snapshot of selected objects, even while the database serves concurrent transactions. That differs completely from running `tar` directly on `/var/lib/postgresql/data` while the database is writing.

This lesson uses:

~~~bash
pg_dump --host=db --username=labadmin --dbname=labdb \
  --format=custom --file=/backups/appdb-ID.dump
~~~

- `--format=custom`, abbreviated `-Fc`, creates an archive designed for `pg_restore`.
- It backs up **one database** (`labdb`); it does not back up every database in the PostgreSQL cluster.
- The archive captures schemas, tables, rows, and sequences in scope; it excludes Docker named volumes and external files outside the DB.
- Cluster-wide globals such as roles and tablespaces must be handled separately, e.g., via `pg_dumpall --globals-only` when needed.
- Logical dumps can restore to another cluster subject to version/extension/schema constraints; they are **not physical copies** of PGDATA.
- Periodic dumps alone do not provide **point-in-time recovery**. If your RPO is 5–15 minutes, evaluate WAL archiving/PITR, managed DB backups, or equivalent mechanisms.
- Restoring an archive from an untrusted source can execute arbitrary SQL in the target DB; restore only verified, reviewed archives in authorized environments.

### Why Match the PostgreSQL Major Version Across Both Projects?

The lab uses `postgres:17-alpine` for source, backup client, target, and restore client to avoid version-mismatch pitfalls while learning. In practice:

- The `pg_dump` client may hit limitations if the source server is **newer** than the client.
- Restoring onto an **older** server is not guaranteed compatible with a dump from a newer server.
- Required extensions must be installed and compatible on the target.
- Collations/locales, encodings, roles, privileges, schemas, tablespaces, and extensions may require dedicated planning.
- Pin image tags/digests carefully; major tags do not pin patch builds, so production needs disciplined image lifecycle management.

**Do not** conflate migrating across projects with performing a PostgreSQL major version upgrade. Keep backup/restore drills separate from database upgrades.

## 3. Lab Structure Design

Create a fresh project directory on your **Docker Engine sandbox**:

~~~text
compose-db-restore-lab/
├── compose.yaml
├── env/
│   ├── source.env
│   └── target.env
├── .private/
│   ├── source/
│   │   └── db_password
│   └── target/
│       └── db_password
├── scripts/
│   ├── seed.sh
│   ├── fingerprint.sh
│   ├── add-after-backup.sh
│   ├── backup.sh
│   ├── check-empty.sh
│   └── restore.sh
├── backups/
└── .gitignore
~~~

**Run lab commands inside this directory only** — never against a production project or context. Example commands use a POSIX shell (Linux/macOS/WSL), host Python 3 to generate secrets, and Docker Engine running Linux containers.

### 3.1. Prepare Directories

~~~bash
mkdir -p env scripts backups .private/source .private/target
chmod 700 backups .private .private/source .private/target
~~~

`.gitignore`:

~~~gitignore
.private/
backups/
*.dump
*.sha256
.env.local
~~~

Note that `.gitignore` prevents untracked files from being staged accidentally; it **neither encrypts files** nor **purges secrets already committed earlier**.

### 3.2. Distinct Passwords per Project

Generate two random passwords without printing their values:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

for role in ("source", "target"):
    path = Path(".private") / role / "db_password"
    if path.exists():
        raise SystemExit(f"Refusing to overwrite {role} password")
    path.write_text(secrets.token_urlsafe(36) + "\n", encoding="utf-8")
    # Local Docker Compose lab: file-backed secrets bind mount into
    # the PostgreSQL image running under non-root UID postgres.
    # Parent directories already enforce 0700 permissions on POSIX hosts.
    path.chmod(0o644)
    print(f"Provisioned {role} password: [REDACTED]")
PY
~~~

**Why `0644` in the lab?** Local Compose uses bind-mounted file-backed secrets; the official PostgreSQL image drops privileges to the `postgres` process when reading passwords. A `0600` file owned by host root may be unreadable by a non-root container process. In this lab, **host parent directories are locked down with `0700`**, while granted services read the file through the mount. This is **not a production permission pattern to copy blindly**. Production should use a secret manager, configure explicit owners/ACLs/UID/GID, and match host/daemon security; never store world-readable password files in public folders, and never use `chmod 777`.

**Critical rule:** the source project's secret file is **distinct from** the target's secret file. Even though both containers read `/run/secrets/db_password`, their contents differ. Never store passwords in Compose YAML or `env/*.env`.

### 3.3. Non-Secret Env Files

`env/source.env`:

~~~dotenv
LAB_ROLE=source
LAB_PASSWORD_FILE=./.private/source/db_password
~~~

`env/target.env`:

~~~dotenv
LAB_ROLE=target
LAB_PASSWORD_FILE=./.private/target/db_password
~~~

The Compose CLI uses `--env-file` to **interpolate** `${LAB_ROLE}` and `${LAB_PASSWORD_FILE}`. It **does not inject the whole env file into containers automatically**; the Compose file below explicitly specifies which variables enter `services.<name>.environment`.

**Precedence warning:** host/CI shell variables sharing the same name can override values from `--env-file`. Before running, check host env vars and the rendered model; in particular, make sure `target` never picks up `.private/source/db_password`.

## 4. One Compose Model, Two Isolated Projects

Create `compose.yaml`:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: labadmin
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - db_net
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U labadmin -d labdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 30s
    restart: unless-stopped

  sql:
    image: postgres:17-alpine
    profiles: [tools]
    entrypoint: ["/bin/sh"]
    command: ["/scripts/fingerprint.sh"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: labdb
      PGUSER: labadmin
      LAB_ROLE: ${LAB_ROLE:?LAB_ROLE is required}
    secrets:
      - db_password
    volumes:
      - ./scripts:/scripts:ro
    networks:
      - db_net
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  backup:
    image: postgres:17-alpine
    profiles: [backup]
    entrypoint: ["/bin/sh", "/scripts/backup.sh"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: labdb
      PGUSER: labadmin
      LAB_ROLE: ${LAB_ROLE:?LAB_ROLE is required}
    secrets:
      - db_password
    volumes:
      - ./scripts:/scripts:ro
      - ./backups:/backups
    networks:
      - db_net
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    restart: "no"

  restore:
    image: postgres:17-alpine
    profiles: [restore]
    entrypoint: ["/bin/sh", "/scripts/restore.sh"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: labdb
      PGUSER: labadmin
      LAB_ROLE: ${LAB_ROLE:?LAB_ROLE is required}
    secrets:
      - db_password
    volumes:
      - ./scripts:/scripts:ro
      - ./backups:/backups:ro
    networks:
      - db_net
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    restart: "no"

volumes:
  pgdata:

networks:
  db_net:
    internal: true

secrets:
  db_password:
    file: ${LAB_PASSWORD_FILE:?LAB_PASSWORD_FILE is required}
~~~

**Review the design carefully before running:**

| Component | Purpose | Invariant to preserve |
| --- | --- | --- |
| `db` | Long-running PostgreSQL container | No DB port published on host |
| `pgdata` | Named volume holding `PGDATA` | Distinct volume per project; no fixed physical name |
| `db_net` | Internal Compose network | `db` resolved via project DNS; no unintended network sharing |
| `db_password` | File secret chosen per source/target env | Exposed only to explicitly granted services |
| `sql` | One-off seeding/query/fingerprint tool | In `tools` profile; not started by default |
| `backup` | One-off `pg_dump` | Allowed only on source; `./backups` mounted writable |
| `restore` | One-off `pg_restore` | Allowed only on target; `./backups` mounted **read-only** |
| `LAB_ROLE` | Soft script guardrail | Lab guard only, **does not replace IAM** |
| `depends_on.service_healthy` | Compose waits for DB readiness during orchestration | Does not replace auth, data, or schema checks |
| `restart: unless-stopped` | Restarts DB after process crash or host reboot per policy | Does not replace backups or HA |

**Why omit `name:` and `container_name:`?** The lab requires choosing `-p lab-source` or `-p lab-target` explicitly. Sharing one file prevents hardcoding a single project name. Named volumes stay scoped by project because neither `external` nor a fixed `name` is set.

**Why set `internal: true`?** PostgreSQL clients only communicate internally here. Omitting host port 5432 avoids collisions between source and target and reduces exposure. Compose network isolation **does not replace host/Docker daemon authorization**.

**Why place `sql`, `backup`, and `restore` in profiles?** Running `docker compose up -d` starts only `db` by default; one-off tools never run unintentionally as daemons. Targeting a profiled service directly with `docker compose run ... backup` works without enabling the profile stack-wide.

**Why fix the PostgreSQL major version?** So the drill focuses on **cross-project data transfer** rather than application or DB version upgrades.

### 4.1. Recognizing Real-World Risks in Lab Credentials

To keep the lab concise, both source and target databases initialize `POSTGRES_USER=labadmin`. In the official Postgres image, that role is created with high administrative privileges at cluster init. The backup job uses it: **this is a sandbox simplification, not least-privilege production practice**.

For staging and production, separate:

- DBA/admin credentials for initialization, restores, and migrations.
- A backup reader role permitted only to dump necessary objects per PostgreSQL policy.
- A backup uploader identity permitted only to write artifacts to an isolated store.
- A restore operator holding approval and write privileges solely on the **restore target**, never source credentials.
- Independent key/secret managers and retention/delete privileges.

Extension sections at the end detail how to narrow privileges and secure archives. Never carry a `labadmin` superuser straight into a real backup pipeline.

## 5. Write the Data-Handling Scripts

All scripts below mount read-only into PostgreSQL client containers at `/scripts`. Invoked via `/bin/sh` from the defined image, they **do not require** custom Dockerfiles or installing `psql` on the host.

The scripts enforce deliberate guardrails:

- `seed.sh` and `add-after-backup.sh` run only with `LAB_ROLE=source`.
- `check-empty.sh` and `restore.sh` run only with `LAB_ROLE=target`.
- `backup.sh` requires a valid `BACKUP_SET` and refuses to overwrite prior artifacts.
- `restore.sh` additionally requires `CONFIRM_RESTORE=YES` and a passing checksum.
- `restore.sh` verifies the target contains no business tables before applying anything.
- None of the scripts print passwords, and none call `down --volumes`.

**Note:** `LAB_ROLE` is a lab safety rail to catch operator mistakes, **not a trusted authentication or access-control mechanism**. Anyone with Docker daemon privileges can alter environment variables, containers, and mounts. Production needs IAM, a secret manager, target allowlists, and external approvals.

### 5.1. `scripts/seed.sh` — Populate Source Data Once

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "source" ]; then
    echo "Refuse to seed: target project is not source" >&2
    exit 64
fi

export PGPASSWORD="$(cat /run/secrets/db_password)"

# Deliberately omit IF NOT EXISTS: re-running on an already seeded DB must fail.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
CREATE SCHEMA app;

CREATE TABLE app.orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_no TEXT NOT NULL UNIQUE,
    total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
    state TEXT NOT NULL
);

INSERT INTO app.orders (order_no, total_cents, state)
VALUES
    ('PO-1001', 12500, 'paid'),
    ('PO-1002', 20800, 'pending');
SQL

echo "Source seeded with two example orders"
~~~

With `POSTGRES_USER=labadmin`, the official image initializes admin role `labadmin` on a fresh database; this lab uses dummy data. Never seed production via an unapproved script using an admin user.

`psql -X` ignores personal `.psqlrc` configs; `-v ON_ERROR_STOP=1` exits non-zero on SQL errors rather than returning false success. Omitting `IF NOT EXISTS` on `CREATE SCHEMA app` **catches duplicate seeding** instead of silently inserting extra rows.

### 5.2. `scripts/fingerprint.sh` — Comparable Measurement Across Projects

~~~sh
#!/bin/sh
set -eu

export PGPASSWORD="$(cat /run/secrets/db_password)"

psql -X -A -t -v ON_ERROR_STOP=1 -c "
SELECT
    count(*)::text
    || '|'
    || COALESCE(sum(total_cents), 0)::text
    || '|'
    || md5(
        COALESCE(
            string_agg(
                order_no || ':' || total_cents::text || ':' || state,
                '|' ORDER BY order_no
            ),
            ''
        )
    )
FROM app.orders;
"
~~~

The script outputs **one line**:

~~~text
<row_count>|<total_cents_sum>|<md5_of_sorted_business_fields>
~~~

Meaning:

- `row_count` catches missing or extra orders.
- `total_cents_sum` catches mismatches in order totals.
- `md5` here is a **demo fingerprint for comparing query outputs**, **not backup encryption or a tamper-proof signature**.
- `ORDER BY order_no` makes concatenation order deterministic regardless of row scan order.
- Never rely on this fingerprint as cryptographic proof of real-world data integrity: production verification also inspects constraints, grants, sequences, attachments, schemas, encoding/bytes, and business invariants.

With initial seed data, `row_count=2` and `total_cents_sum=33300`. Compute the MD5 digest from actual output; **do not guess the hash upfront**.

### 5.3. `scripts/add-after-backup.sh` — Mutate the Source Deliberately

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "source" ]; then
    echo "Refuse to mutate: project is not source" >&2
    exit 64
fi

export PGPASSWORD="$(cat /run/secrets/db_password)"

psql -X -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO app.orders (order_no, total_cents, state)
VALUES ('PO-1003', 7600, 'created');
SQL

echo "Source now has a post-backup order"
~~~

Run this **only after creating and verifying the backup**. It raises source to 3 rows totaling `40900`. A proper point-in-time restore yields 2 rows totaling `33300` on the target.

### 5.4. `scripts/backup.sh` — Create Archive, Verify Catalog, and Hash

~~~sh
#!/bin/sh
set -eu
umask 077

if [ "${LAB_ROLE:-}" != "source" ]; then
    echo "Refuse backup: LAB_ROLE must be source" >&2
    exit 64
fi

: "${BACKUP_SET:?BACKUP_SET is required}"

if ! printf '%s' "$BACKUP_SET" |
    grep -Eq '^[0-9]{8}T[0-9]{6}Z$'; then
    echo "Invalid BACKUP_SET; expected YYYYMMDDTHHMMSSZ" >&2
    exit 64
fi

name="appdb-${BACKUP_SET}.dump"
archive="/backups/$name"
part="${archive}.part"
checksum="${archive}.sha256"

# Refuse to overwrite an existing backup or leftover partial file.
if [ -e "$archive" ] || [ -e "$part" ] || [ -e "$checksum" ]; then
    echo "Backup set exists or has stale partial artifact" >&2
    exit 73
fi

# Never echo the password; read from the service-scoped secret.
export PGPASSWORD="$(cat /run/secrets/db_password)"

# Clean up .part on failure; final filename appears only after dump completes.
trap 'rm -f "$part"' EXIT HUP INT TERM

pg_dump \
    --host="$PGHOST" \
    --username="$PGUSER" \
    --dbname="$PGDATABASE" \
    --format=custom \
    --file="$part"

# Checks only that the catalog is readable, not a full restore drill.
pg_restore --list "$part" >/dev/null

mv "$part" "$archive"

# Hash relative filename; cd into /backups when verifying.
(cd /backups && sha256sum "$name" > "$name.sha256")

echo "Backup ready: $name"
echo "Checksum ready: $name.sha256"
~~~

**Design highlights:**

- `pg_dump` reaches `db` across the internal Compose network without host port 5432.
- `--format=custom` produces a structured archive compatible with `pg_restore`.
- Temporary `.part` suffix prevents operators from mistaking an in-progress dump for a finished backup.
- `umask 077` restricts permissions on newly written artifacts across container/host staging depending on platform.
- `trap` deletes `.part` on failure; if renaming succeeds while checksum generation fails, the state is **incomplete and must not be published as valid**. Handle incomplete artifacts per runbook rather than skipping them.
- `sha256sum` detects file alteration relative to a **trusted** checksum. Anyone able to tamper with both archive and hash can recompute the hash; production needs authenticated manifests and immutable off-host storage.
- Backups stored solely under `./backups` on the sandbox host are **not safe against host or disk loss**.

**Theoretical limit:** `pg_dump` captures a transactionally consistent snapshot of one database, yet it **does not** save cluster-wide roles/passwords, uploaded files in other volumes, external data sources, or full application state.

### 5.5. `scripts/check-empty.sh` — Refuse Restoring into Populated DBs

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "target" ]; then
    echo "Refuse empty-target check: LAB_ROLE is not target" >&2
    exit 64
fi

export PGPASSWORD="$(cat /run/secrets/db_password)"

# A fresh target project will not have schema app.
app_schema_count="$(
    psql -X -A -t -v ON_ERROR_STOP=1 -c \
      "SELECT count(*) FROM pg_namespace WHERE nspname='app';"
)"

# Excluding system schemas, a fresh target DB has no business tables.
user_table_count="$(
    psql -X -A -t -v ON_ERROR_STOP=1 -c \
      "SELECT count(*) FROM pg_tables
       WHERE schemaname NOT IN ('pg_catalog', 'information_schema');"
)"

if [ "$app_schema_count" != "0" ] ||
   [ "$user_table_count" != "0" ]; then
    echo "Refuse restore: target has an app schema or user tables" >&2
    exit 75
fi

echo "Target verification: empty application schema/data"
~~~

**Do not treat this check as absolute safety certification.** A database could still hold custom extensions, functions, roles, or objects even with zero tables in `pg_tables`. In production, restore into a **fresh cluster/database with verified provenance**, audit inventory/ownership, and require explicit target approval before writing.

### 5.6. `scripts/restore.sh` — Check Role, Archive, Hash, and Target

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "target" ]; then
    echo "Refuse restore: LAB_ROLE must be target" >&2
    exit 64
fi

if [ "${CONFIRM_RESTORE:-}" != "YES" ]; then
    echo "Refuse restore: set CONFIRM_RESTORE=YES explicitly" >&2
    exit 64
fi

: "${BACKUP_SET:?BACKUP_SET is required}"

if ! printf '%s' "$BACKUP_SET" |
    grep -Eq '^[0-9]{8}T[0-9]{6}Z$'; then
    echo "Invalid BACKUP_SET; expected YYYYMMDDTHHMMSSZ" >&2
    exit 64
fi

name="appdb-${BACKUP_SET}.dump"
archive="/backups/$name"
checksum="/backups/$name.sha256"

if [ ! -r "$archive" ] || [ ! -r "$checksum" ]; then
    echo "Archive or SHA-256 manifest missing or unreadable" >&2
    exit 66
fi

# Verify backup bytes before first write to target database.
(cd /backups && sha256sum -c "$name.sha256")

# Check custom-format TOC. Source/trust still must be verified out-of-band.
pg_restore --list "$archive" >/dev/null

# Never drop existing schemas/tables just to force a restore.
sh /scripts/check-empty.sh

export PGPASSWORD="$(cat /run/secrets/db_password)"

pg_restore \
    --host="$PGHOST" \
    --username="$PGUSER" \
    --dbname="$PGDATABASE" \
    --no-owner \
    --no-acl \
    --single-transaction \
    --exit-on-error \
    "$archive"

echo "Restore complete: $name"
~~~

**Why pass `--no-owner --no-acl` to `pg_restore`?** With custom-format archives, these flags apply at restore time: objects are owned by the target user rather than attempting to recreate all source owners and grants. That simplifies cloning into a fresh database with distinct credentials, though it **does not reconstruct production privilege models**. Real deployments need a dedicated roles/ACL/extension plan.

**Why `--single-transaction --exit-on-error`?** Wrapping restore statements inside one transaction prevents leaving a half-restored database on SQL errors when supported. However, not all restore objects or advanced workflows fit single-transaction mode; test against your actual schema and PostgreSQL version.

**Important:** `CONFIRM_RESTORE=YES` is a simple manual confirmation guard, not strong authorization. Production needs project/context/cluster verification plus operator approvals external to the container environment.

## 6. Validate the Compose Model Before Running

### Step 1 — Verify Docker Engine and Both Configurations

From the `compose-db-restore-lab` directory:

~~~bash
docker compose version
docker context show

docker compose -p lab-source \
  --env-file env/source.env config --quiet

docker compose -p lab-target \
  --env-file env/target.env config --quiet
~~~

List services, networks, and volumes:

~~~bash
docker compose -p lab-source --env-file env/source.env \
  config --services

docker compose -p lab-source --env-file env/source.env \
  config --volumes

docker compose -p lab-target --env-file env/target.env \
  config --volumes
~~~

Both models are expected to define logical volume `pgdata`, yet deploying under separate project names provisions distinct physical volumes.

### Step 2 — Verify Secret Sources Do Not Mix

In this **lab containing no plaintext tokens in the model**, you can inspect:

~~~bash
docker compose -p lab-source --env-file env/source.env config

docker compose -p lab-target --env-file env/target.env config
~~~

Cross-check:

- Source sets `LAB_ROLE=source` on `sql`, `backup`, and `restore`.
- Target sets `LAB_ROLE=target`.
- Source top-level secret points to `.private/source/db_password`.
- Target top-level secret points to `.private/target/db_password`.
- Each project's `db` sets `POSTGRES_PASSWORD_FILE=/run/secrets/db_password`.
- `backup` writes to `./backups`; `restore` mounts the same directory `:ro`.
- `db` attaches only to the internal network, publishing no host ports.

**Security:** Never print raw `docker compose config` in production CI if it includes sensitive interpolated vars, secret paths, or internal hostnames. Use `config --quiet` for validation and extract safe fields when reviewing. Also check host shell variables matching `LAB_ROLE` or `LAB_PASSWORD_FILE` to prevent overriding env-file inputs.

### Step 3 — Ensure No Existing Containers Belong to Either Project

~~~bash
docker compose -p lab-source --env-file env/source.env ps --all
docker compose -p lab-target --env-file env/target.env ps --all
docker compose ls --all
~~~

A first-time run should show zero containers for `lab-source` or `lab-target`. If either project **already exists**, do not delete or reuse it blindly: verify whether it holds prior lab state or another team's workload.

**Rename projects if needed** only after verifying the new names are free and updating all commands consistently. Never claim a running project name belonging to someone else.

## 7. Run Source, Take Backup, and Provision Target Project

This is the main lab workflow. Run all commands against your **Docker Engine sandbox** from the directory containing `compose.yaml`. Stay in the same shell session to keep `SOURCE_AT_BACKUP` and `BACKUP_SET` variables intact.

### Step 1 — Start PostgreSQL in the Source Project

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  up -d db

docker compose -p lab-source \
  --env-file env/source.env \
  ps --all
~~~

Wait for `db` to report `healthy`. If it stays `starting`, inspect logs and wait within reasonable bounds:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  logs --tail=50 db
~~~

**Note:** `pg_isready` reports that the server accepts connections; it **does not prove** business tables exist or passwords match. Subsequent SQL execution tests those separately.

No PostgreSQL host port is published: the `sql` client container connects via `PGHOST=db` over the `lab-source` network. No `localhost:5432` host connection is needed.

### Step 2 — Seed Two Sample Orders

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps sql /scripts/seed.sh
~~~

Expected log output:

~~~text
CREATE SCHEMA
CREATE TABLE
INSERT 0 2
Source seeded with two example orders
~~~

Here:

- `run` creates a **one-off container** from service `sql`.
- `--rm` removes the one-off container on exit.
- `-T` disables pseudo-TTY allocation for cleaner script/CI output.
- `--no-deps` avoids unexpectedly starting/recreating dependencies; we explicitly started and verified `db` in Step 1.
- `sql` uses `entrypoint: ["/bin/sh"]`, so `/scripts/seed.sh` executes as a shell script argument.
- `LAB_ROLE=source` enters Compose service `environment` via interpolation from `--env-file env/source.env`.

Re-running `seed` against an already seeded project fails on `CREATE SCHEMA app`; this intentional design **prevents silent duplicate inserts**.

### Step 3 — Record Pre-Backup Source Fingerprint

~~~bash
SOURCE_AT_BACKUP="$(
  docker compose -p lab-source \
    --env-file env/source.env \
    run --rm -T --no-deps sql /scripts/fingerprint.sh
)"

printf 'source-at-backup=%s\n' "$SOURCE_AT_BACKUP"
~~~

Output format:

~~~text
source-at-backup=2|33300|<md5-digest>
~~~

The actual MD5 digest is a 32-character hex string computed from the sample rows.

If this reports `relation "app.orders" does not exist` or rejects the password, **do not take a backup yet**: verify project, database, schema, and source secret.

### Step 4 — Generate a Unique Backup ID and Run One-Off Backup Job

~~~bash
BACKUP_SET="$(date -u +%Y%m%dT%H%M%SZ)"
printf 'backup-set=%s\n' "$BACKUP_SET"
~~~

Then:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  backup
~~~

On success, output looks like:

~~~text
Backup ready: appdb-20261130T091500Z.dump
Checksum ready: appdb-20261130T091500Z.dump.sha256
~~~

Actual timestamps reflect execution time; **do not copy the example timestamp** into restore commands if it differs from your shell variable.

**Why `-e BACKUP_SET`?** It controls the artifact filename for the **one-off container**, not a secret. Passing it via runtime CLI avoids exporting entire env files into containers. The script validates its format to prevent path traversal into filenames.

**Why run `backup` under the source project?** When connecting to hostname `db`, the container must join the **`lab-source`** network. Running with `-p lab-target` by mistake would connect the client to **`db` in target** despite identical service names. The `LAB_ROLE` guardrail rejects backups under the wrong role.

### Step 5 — Inventory Artifacts Without Printing Secrets or Dump Bytes

~~~bash
ls -lh backups/
~~~

Expect at least:

~~~text
appdb-<BACKUP_SET>.dump
appdb-<BACKUP_SET>.dump.sha256
~~~

On a Linux host with read access to the output files:

~~~bash
(cd backups && \
  sha256sum -c "appdb-${BACKUP_SET}.dump.sha256")
~~~

Expected:

~~~text
appdb-<BACKUP_SET>.dump: OK
~~~

**Real-world permission caveat:** a backup container may create artifacts owned by **root** with restrictive modes inside the bind mount; the host user might lack read permissions even though `ls` lists the files. If host-side hash verification returns `Permission denied`, **never set `chmod 777` on the folder**. Step 10 verifies the checksum automatically **inside the restore container** under matching container permissions. On real hosts, configure output UID/GID/ACLs or dedicated verified uploader identities.

On macOS, `shasum -a 256 -c` substitutes for `sha256sum -c` if checksum formatting matches; Docker Desktop also adds a file-sharing layer whose permissions require checking.

**An archive sitting solely in `./backups` on the same host is not a DR plan.** Production must ship artifacts to off-host object storage or a backup repository with encryption, retention, integrity checks, and separated read/delete permissions.

### Step 6 — Mutate the Source **After** Creating the Backup

Now insert a new order:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps sql /scripts/add-after-backup.sh
~~~

Re-measure:

~~~bash
SOURCE_NOW="$(
  docker compose -p lab-source \
    --env-file env/source.env \
    run --rm -T --no-deps sql /scripts/fingerprint.sh
)"

printf 'source-before=%s\n' "$SOURCE_AT_BACKUP"
printf 'source-now=%s\n' "$SOURCE_NOW"

test "$SOURCE_NOW" != "$SOURCE_AT_BACKUP" &&
  echo "PASS: source changed after backup"
~~~

Expected:

~~~text
source-before=2|33300|<digest-A>
source-now=3|40900|<digest-B>
PASS: source changed after backup
~~~

If both fingerprints match, you lack proof of a distinct recovery point; verify `add-after-backup.sh` actually ran against source and committed SQL.

**Important:** Do not update or overwrite the old archive after this step. The backup must preserve the pre-third-insert state.

### Step 7 — Start the New Project with a Fresh Named Volume

First verify `lab-target` holds no existing containers or real data volumes:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  ps --all

docker volume ls \
  --filter "label=com.docker.compose.project=lab-target"
~~~

Once confirmed as a fresh disposable lab target:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  up -d db

docker compose -p lab-target \
  --env-file env/target.env \
  ps --all
~~~

Target uses the same `postgres:17-alpine` image and `labdb` database name, yet reads its **secret password from `.private/target/db_password`**. Because the new volume is empty, PostgreSQL initializes a fresh cluster with role `labadmin` and database `labdb`. Schema `app` is absent because no init SQL scripts are mounted on `db`.

Once target becomes `healthy`:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps sql /scripts/check-empty.sh
~~~

Expected:

~~~text
Target verification: empty application schema/data
~~~

**If target already contains tables/schemas, do not run `restore.sh` and never run `down --volumes` just to bypass the guardrail.** Determine why that volume/project exists, who owns the data, and provision an approved fresh sandbox target.

### Step 8 — Prove Both Volumes and Networks Are Distinct

Filter by Compose project labels:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=lab-source"

docker volume ls \
  --filter "label=com.docker.compose.project=lab-target"

docker network ls \
  --filter "label=com.docker.compose.project=lab-source"

docker network ls \
  --filter "label=com.docker.compose.project=lab-target"
~~~

Typically:

~~~text
lab-source_pgdata
lab-target_pgdata
lab-source_db_net
lab-target_db_net
~~~

Exact physical names vary by Compose version and project name. **What matters is confirming source and target do not point to the same volume or network**, not matching example strings character for character.

Compare service configuration:

~~~bash
docker compose -p lab-source --env-file env/source.env \
  config --volumes

docker compose -p lab-target --env-file env/target.env \
  config --volumes
~~~

Both print logical volume `pgdata`. That **does not contradict** having separate physical volumes; `config --volumes` lists logical model names, whereas `docker volume ls`/`inspect` shows actual Engine objects.

### Step 9 — Verify Backup Delivery Path

In this lab, source and target share the **same host project folder**, so both mount `./backups`. That is an **intentional artifact-transfer path**:

~~~text
source backup container
       |
       v
Docker host ./backups/appdb-ID.dump
       |
       v
target restore container (read-only mount)
~~~

Nothing else is shared: source and target `pgdata` remain distinct named volumes, both `db` services sit on separate networks, and passwords differ.

If source and target run on **two different Docker hosts**, identically named `./backups` bind mounts will not copy files across hosts. In that case you must:

1. Upload the archive and checksum from the source host to an authorized repository.
2. Verify checksum, signature, and provenance upon receipt at the target host.
3. Decrypt using an authorized restore identity.
4. Stage the archive at `/backups` on the approved **target host/runner**.
5. Only then execute `pg_restore`.

Never transmit database dumps over chat, issue trackers, or public CI artifacts.

### Step 10 — Restore into the New Target Project

Final pre-restore verification:

~~~bash
docker context show

docker compose -p lab-target \
  --env-file env/target.env \
  ps --all
~~~

All of these must hold:

- Active context points to the intended sandbox Engine.
- `-p lab-target` matches the verified target project name.
- `--env-file env/target.env` selects the target password file.
- Target PostgreSQL is `healthy` and `app` has not been seeded.
- Archive `appdb-$BACKUP_SET.dump` and its checksum exist in `./backups`.
- The backup came from your controlled source project, not an arbitrary origin.
- You reviewed the impact of creating new schemas/data and hold restore authorization on target.

Run **once**:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Expected output:

~~~text
appdb-<BACKUP_SET>.dump: OK
Target verification: empty application schema/data
Restore complete: appdb-<BACKUP_SET>.dump
~~~

Guardrail sequence inside the script:

1. Verify `LAB_ROLE=target`.
2. Verify operator explicitly passed `CONFIRM_RESTORE=YES`.
3. Validate `BACKUP_SET` ID format.
4. Check archive and checksum readability.
5. Verify SHA-256 and `pg_restore --list`.
6. Check target contains no existing business schemas/tables.
7. Execute `pg_restore`.

**Not every error rolls back automatically outside the SQL transaction boundary.** Applications with external side effects, migrations, extensions, or multiple databases need broader restore and cutover procedures.

### Step 11 — Compare Pre-Backup Fingerprint Against Restored Target

~~~bash
TARGET_RESTORED="$(
  docker compose -p lab-target \
    --env-file env/target.env \
    run --rm -T --no-deps sql /scripts/fingerprint.sh
)"

printf 'source-at-backup=%s\n' "$SOURCE_AT_BACKUP"
printf 'target-restored=%s\n' "$TARGET_RESTORED"
printf 'source-now=%s\n' "$SOURCE_NOW"

test "$SOURCE_AT_BACKUP" = "$TARGET_RESTORED" &&
  echo "PASS: target matches source at backup time"

test "$SOURCE_NOW" != "$TARGET_RESTORED" &&
  echo "PASS: source post-backup changes were not replayed"
~~~

Expected:

~~~text
source-at-backup=2|33300|<digest-A>
target-restored=2|33300|<digest-A>
source-now=3|40900|<digest-B>
PASS: target matches source at backup time
PASS: source post-backup changes were not replayed
~~~

**This is the core acceptance check of the lab.** A healthy container and exit 0 from `pg_restore` **are not enough**. You must prove target data matches the snapshot and post-backup source writes were preserved cleanly on source.

### Step 12 — Re-Read Source to Prove It Was Not Overwritten

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps sql /scripts/fingerprint.sh

docker compose -p lab-source \
  --env-file env/source.env \
  ps --all

docker compose -p lab-target \
  --env-file env/target.env \
  ps --all
~~~

Source is expected to still hold **3 orders**, and target **2**. Both PostgreSQL containers remain managed under independent projects.

If source unexpectedly drops back to 2 rows after restoring target, that indicates a **critical misconfiguration**: same project name, shared volume, wrong DB connection, or accidental restore into source. Halt further writes and inspect mount and project metadata.

## 8. Lab Results Table to Record

Use this template to record observed evidence; **never mark "PASS" before running the commands**:

| Check | Expected | Actual result |
| --- | --- | --- |
| Docker context | Correct sandbox Engine | ... |
| Source project | `lab-source`, DB healthy | ... |
| Target project | `lab-target`, DB healthy | ... |
| Distinct project names | `lab-source != lab-target` | ... |
| Physical `pgdata` volumes | Two separate volumes | ... |
| Secret sources | Two distinct password files | ... |
| Source pre-backup | `2 / 33300 / digest A` | ... |
| Archive | Custom-format dump exists, catalog readable | ... |
| Checksum | `sha256sum -c` returns OK | ... |
| Source post-backup | `3 / 40900 / digest B` | ... |
| Target pre-restore | No app schema or business tables | ... |
| Target restore | Exit 0, no SQL errors | ... |
| Target fingerprint | Matches `source-at-backup` | ... |
| Source intact | Still 3 rows | ... |
| Role guardrails | Seed/restore under wrong role rejected | ... |
| Post-`down` persistence | Volumes kept as expected without `-v` | ... |

For CI audit trails, log **exit codes, timestamps, names/IDs, and safe metrics**; never log passwords or real-data dump contents.

## 9. Negative Tests (Rejecting Wrong Operations)

A solid backup/restore exercise proves **guardrails block** mistakes, not just happy-path runs.

Use **dummy tokens, lab databases, and sandbox projects only**. The commands below are designed to **fail safely**; no data is lost as long as guardrails remain intact.

### 9.1. Attempt Seeding on Target — Must Reject

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps sql /scripts/seed.sh
~~~

Expected:

~~~text
Refuse to seed: target project is not source
~~~

Exit code must be non-zero. If target accepts the seed, inspect `LAB_ROLE` propagation and `seed.sh` before continuing.

### 9.2. Attempt Restoring via Source Project — Must Reject

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Expected:

~~~text
Refuse restore: LAB_ROLE must be target
~~~

The script halts **before** reading any archive or executing SQL. If unblocked, stop and investigate model/script drift.

### 9.3. Attempt Restoring Without Confirmation — Must Reject

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  restore
~~~

Expected:

~~~text
Refuse restore: set CONFIRM_RESTORE=YES explicitly
~~~

Even on the right target, operators must assert explicit intent. In CI/production, approvals need stronger controls than an env var: RBAC/allowlists, identity, tickets, and audit logs.

### 9.4. Attempt Repeat Restore — Must Reject Because Schema Exists

After Step 10's real restore succeeded, run only on the lab target:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

SHA-256 passes, yet `check-empty.sh` rejects it because schema `app` exists:

~~~text
Refuse restore: target has an app schema or user tables
~~~

The script **never drops or deletes** existing schemas or records. A repeat restore belongs only on an approved **fresh/empty target**.

### 9.5. Attempt Restore with Missing Archive — Must Reject Before Writing

Pick a synthetic timestamp guaranteed absent in the lab:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET=19990101T000000Z \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Expected:

~~~text
Archive or SHA-256 manifest missing or unreadable
~~~

Never create a dummy archive to bypass the test. If an archive with that ID happens to exist, pick another nonexistent ID.

### 9.6. Tests You **Should Not** Run on Valuable Data Projects

- Never run `docker compose down --volumes` just to check whether the DB "really gets wiped."
- Never mount `lab-source_pgdata` into target to "skip dumping."
- Never intentionally corrupt the sole backup file or source secret.
- Never test `pg_restore --clean` against a source database.
- Never add `DROP SCHEMA app CASCADE` to a restore script just to allow repeat runs.
- Never pull un-anonymized production dumps onto developer machines for testing.
- Never run host/daemon-destructive tests when testing a single DB project.

Simulate risky scenarios in dedicated sandboxes using disposable data with verified backup and rollback plans.

## 10. Cleaning Up the Right Project Without Wiping Data

### 10.1. Distinguishing `stop`, `down`, and `down --volumes`

| Action | Containers | Compose-managed networks | Named volume `pgdata` | Host backup files |
| --- | --- | --- | --- | --- |
| `stop` | Kept in stopped state | Normally preserved | Kept | Kept |
| `down` | Removed | Project networks removed | **Preserved by default** | Kept |
| `down --volumes` | Removed | Removed | **Deletes** project-declared named volumes and container anonymous volumes | Kept, because `./backups` is a bind-mounted host folder |
| Host deletion of `./backups` | Unaffected directly | Unaffected | Unaffected | **Deletes artifacts**; requires retention policy |

**Do not confuse backups with the source named volume.** Backups are `appdb-ID.dump` archives on the host; `pgdata` holds live PostgreSQL storage.

### 10.2. Choose One Path After the Lab

To inspect both DBs further, **do not clean up** right away. Simply stop them:

~~~bash
docker compose -p lab-source --env-file env/source.env stop db
docker compose -p lab-target --env-file env/target.env stop db
~~~

Once finished and ready to remove containers/networks while **preserving data**:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  --profile tools --profile backup --profile restore \
  down

docker compose -p lab-target \
  --env-file env/target.env \
  --profile tools --profile backup --profile restore \
  down
~~~

Named volumes remain and reattach when starting the same projects again:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=lab-source"

docker volume ls \
  --filter "label=com.docker.compose.project=lab-target"
~~~

### 10.3. Delete Volumes Only When Data Is Completely Disposable

If, and **only if**, everything is confirmed newly created lab data needing no retention:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  --profile tools --profile backup --profile restore \
  down --volumes

docker compose -p lab-target \
  --env-file env/target.env \
  --profile tools --profile backup --profile restore \
  down --volumes
~~~

**This command destroys data** and is not required to complete the lab. Never run it out of habit. For any PostgreSQL instance holding real data, confirm backups/restores, ownership, and approvals prior to cleanup.

`./backups` and `.private` **are not deleted by `down --volumes`**. Manage retention, secret rotation, and secure deletion per host policy.

### 10.4. How to Re-Run the Lab from Scratch

To repeat with fresh empty source and target environments:

1. Confirm both projects are **your own sandbox**.
2. Stop/remove the right projects, removing named volumes **only** after verifying data is disposable.
3. Retain or archive old backups per policy; never overwrite an existing backup set ID.
4. Recreate projects (no password regeneration needed unless rotating).
5. Seed the source once.
6. Use a new `BACKUP_SET`.
7. Record the fresh fingerprint and restore into an empty target.
8. Verify actual data; never treat `config --quiet` as proof of a fresh DB.

**Data recovery and environment resets are distinct workflows.** Keep lab resets separate rather than altering `restore.sh` to wipe existing tables on repeat runs.

## 11. Methodical Troubleshooting

### 11.1. Common Scenarios

| Symptom | Likely cause | Check and resolution |
| --- | --- | --- |
| `docker compose config` reports `LAB_ROLE is required` | Missing `--env-file` or unset variable | Supply the matching `env/source.env` or `env/target.env` |
| Target model points to source secret path | Shell `LAB_PASSWORD_FILE` overrides env file, or wrong file chosen | Inspect model safely, check shell env vars and secret source; do not proceed |
| Two projects appear to share one DB | Reused `-p`, `COMPOSE_PROJECT_NAME`, or fixed top-level `name` | Inspect `docker compose ls --all` and `-p` flags across commands |
| Source and target share a volume | Used `external` or fixed `volumes.name`, or shared host PGDATA bind | Run `docker volume inspect`, fix topology, halt writes |
| `db` healthy yet SQL auth fails | Wrong password file, different role password, wrong DB name | Verify `POSTGRES_PASSWORD_FILE`, secret grant, current credentials |
| Editing password file doesn't update existing DB password | Official image runs init credentials only on empty data dirs | Rotate role password via DB SQL/procedure; never wipe the volume |
| Container gets `Permission denied` reading secret | Bind-mounted secret mode/UID/GID mismatch | Check host permissions and container UID; never `chmod 777` |
| `pg_isready` healthy yet `app.orders` missing | Healthcheck verifies connections only | Run `seed.sh` once on source and verify via SQL |
| Re-running `seed.sh` says `schema app already exists` | Source already seeded | Do not re-seed; verify state with `fingerprint.sh` |
| `seed.sh` rejected on target | `LAB_ROLE=target` | Guardrail working properly; never flip `LAB_ROLE` to bypass |
| Backup produces no output file | Job failed, bad host mount, disk full, or permission error | Check `run` exit code, logs, `./backups` perms, and model mount path |
| Backup reports `already exists` | Reused `BACKUP_SET` or leftover `.part` | Investigate old file, then use a new ID without overwriting |
| `sha256sum -c` fails | Archive altered/corrupted or mismatched manifest | Abort restore, verify backup origin, re-fetch trusted artifact |
| Host cannot read backup file | Rootful container created restrictive file mode | Check owner/perms; verify checksum inside restore container, align policy |
| `pg_restore --list` fails | Not a valid custom dump or file corrupted | Inspect archive, hash, versions, and backup logs |
| Restore fails `Target verification ...` | Target already has app schema/tables | Do not wipe data; provision an empty target or use an approved migration plan |
| Restore fails due to missing extension/role | Dump references objects absent on target | Inspect TOC, extension versions, cluster globals, and role/ACL plans |
| Restore hits ownership/ACL errors | Source roles missing on target | Pass `--no-owner --no-acl` where appropriate; re-grant per policy |
| Restore SQL fails despite passing checksum | Checksum verifies bytes only; schema/version/permissions conflict | Inspect `pg_restore` stderr, test on fresh DB, never hand-edit binary dumps |
| Target has 3 rows instead of 2 | Restored newer backup, target already seeded, or wrong project | Compare `BACKUP_SET`, fingerprints, DB/volume identity |
| Source still has 2 rows instead of 3 | Forgot `add-after-backup.sh` or ran it on wrong target | Inspect guardrail/logs and source SQL row count |
| Source loses data when restoring target | Shared project/volume or wrong endpoint/credentials | Halt operations, gather metadata, initiate incident response |
| `run sql` cannot find script | `./scripts:/scripts:ro` mount wrong cwd/path | Run from project root; check `config` and mount target |
| `docker compose run` unexpectedly starts DB | Omitted `--no-deps` on a service with `depends_on` | Start `db` explicitly first, then pass `--no-deps` |
| Hostname `db` fails to resolve | Containers on different networks or wrong service name | Inspect `networks` and `db` DNS lookup from client container |
| `pg_dump`/`pg_restore` version incompatibility | Mismatched client/server major versions | Pin matching major version in lab; check vendor compatibility matrix |
| Source backup missing on target host | Separate host filesystems | Transfer via trusted store; verify SHA/signature, path, permissions |
| Source DB rejects writes after reboot | Full disk/volume or ongoing PostgreSQL recovery | Inspect DB logs and storage/quota; never delete PGDATA |
| `down --volumes` wipes target | Ran destructive cleanup | Restore from backup, audit permissions, strengthen guardrails |
| Dump contains sensitive data | Unsanitized production data exported to unmanaged staging host | Isolate, encrypt, restrict access, audit, rotate exposed secrets |
| Right files yet wrong Docker daemon | Context points to remote host | Run `docker context show` and require change approval before writes |

### 11.2. Non-Destructive Observation Commands

~~~bash
# Correct Docker Engine and both Compose projects?
docker context show
docker compose ls --all

# Which containers belong to each project?
docker compose -p lab-source --env-file env/source.env ps --all
docker compose -p lab-target --env-file env/target.env ps --all

# What is happening inside PostgreSQL?
docker compose -p lab-source --env-file env/source.env \
  logs --tail=50 db

docker compose -p lab-target --env-file env/target.env \
  logs --tail=50 db

# Are services, profiles, and named volumes configured properly?
docker compose -p lab-source --env-file env/source.env \
  config --quiet

docker compose -p lab-target --env-file env/target.env \
  config --volumes

# Check physical volume names via project labels.
docker volume ls --filter "label=com.docker.compose.project=lab-source"
docker volume ls --filter "label=com.docker.compose.project=lab-target"

# List artifacts only; never cat dump files or passwords.
ls -lh backups/
~~~

When commands output resolved environments, secret sources, host mount paths, or credentials, capture only necessary fields and restrict audience access. Never paste raw production `docker inspect` or `docker compose config` outputs into public channels.

### 11.3. When the Database Rejects Connections After Changing Secrets

A classic official PostgreSQL image pitfall:

~~~text
Run 1: pgdata initialized with POSTGRES_PASSWORD_FILE=old_password
Run 2: secret file updated to new_password
Run 3: docker compose restart db
Result: existing cluster still expects the initial role password
~~~

With an existing `PGDATA` volume, the entrypoint skips re-initializing roles. Rotate passwords properly via PostgreSQL `ALTER ROLE` and update client credentials rather than wiping volumes to force re-init.

In this lab, source and target start with **brand-new volumes**, so each initializes with its respective password. Once data exists, changing a secret file does not automatically rotate existing cluster credentials.

## 12. Extending the Lab for Real-World Scenarios

### 12.1. Moving from Admin Backups to a Read-Only Backup Role

The core lab uses `labadmin` for learner reproducibility. In real environments, provision a dedicated backup role with scoped privileges:

~~~sql
GRANT CONNECT ON DATABASE appdb TO backup_reader;
GRANT USAGE ON SCHEMA app TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO backup_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA app TO backup_reader;
~~~

Also configure `ALTER DEFAULT PRIVILEGES` for the object-creating role on future objects; RLS, extensions, large objects, and specialized metadata may require audited additional grants. Never assign `SUPERUSER` merely to silence a permission error.

Separate `backup_reader_password` from admin secrets and grant it **only to the `backup` service**. Target restores use separate identities and approvals. Anyone holding backup-role credentials can still read data within `SELECT` scope, so audit access and protect dumps accordingly.

### 12.2. When Source and Target Run on Different Hosts

The lab shares `./backups` because both projects run on a **single sandbox Docker host**. Copying across hosts requires:

1. Complete backup artifact with valid catalog, SHA-256, and source metadata.
2. Off-host repository with TLS and encryption-at-rest (plus immutability per threat model).
3. Write-only uploader identity separated from delete permissions.
4. Authorized target reader identity permitted to decrypt/download in the target environment.
5. Integrity and publisher identity verification (signature/attestation) upon download.
6. Verification of target image, PostgreSQL version, extensions, locale, roles, and data storage.
7. Restore drill into an isolated database before cutover.
8. Auditing restore duration, recovery-point data delta, and approvers.

Never assume `-p lab-target` on host B can magically read Docker volumes from host A.

### 12.3. When One DB Is Not Enough to Recover the Application

Multi-tier applications often span:

- PostgreSQL: orders and file references.
- File uploads: another named volume or object storage.
- Redis: cache, sessions, or queues.
- Configs, certs, and secrets: separate stores.
- Container images and schema migrations: release artifacts.

A database dump is **not automatically synchronized** with external assets. When APIs write both DB records and separate files, establish a **consistency point** across DB backups and upload snapshots, or rely on object versioning, outbox patterns, and reconciliation. Never label same-timestamp archives an atomic snapshot without a proven synchronization mechanism.

### 12.4. When RPO/RTO Are Stricter Than This Lab

| Requirement | Limit of periodic `pg_dump -Fc` | Further direction |
| --- | --- | --- |
| 10-minute RPO on busy DB | Daily dumps lose hours of writes | Base backup + WAL/PITR or managed DB equivalent |
| Restore huge DB in 15 min | Logical restore may be slow | Physical backups, snapshots, parallel restore, warm standby |
| Multi-host / multi-project | Local backup files stay on one host | Off-host repository, versioned artifacts, IAM |
| Zero data loss | Dumps never guarantee zero RPO | Synchronous replication, transaction semantics, DR architecture |
| Deletion or ransomware | Local dumps vulnerable if sharing host/identity | Immutable/offline copies, encryption, least privilege |
| Full app reconstruction | DB alone is insufficient | Compose release, image digests, configs, secrets, uploads, smoke tests |

### 12.5. Going from Empty-DB Restore to Application Cutover

This lab restores data only and **does not shift traffic**. Real deployments also require:

1. Verifying DB and dependent data consistency.
2. Testing login, reads/writes, row-level permissions, and performance.
3. Stopping all client writes to source prior to cutover.
4. Planning DNS, gateway, and connection-string migration.
5. Resolving transactions committed after the recovery point to prevent split-brain.
6. Setting an approved cutover window, rollback path, and observation period.
7. Confirming target secrets and app permissions never share source credentials unintentionally.
8. Recording actual RPO/RTO measurements post-cutover.

**Never equate a successful DB restore with having migrated the application to the new project.** The target stack still needs app services, networks, secrets, and properly routed connections.

## 13. Lab Evaluation Checklist

1. **Docker context** verified as an authorized sandbox.
2. Both project names explicit: `lab-source` and `lab-target`.
3. Shared Compose file avoids hardcoded `container_name` or fixed `name` collisions.
4. Both projects use `pgdata` named volumes mapping to **distinct physical objects**.
5. Both projects use isolated networks with no host-published PostgreSQL ports.
6. `healthcheck` present while recognizing it does not validate schema or SQL data.
7. `env/source.env` and `env/target.env` reference separate secret files with no literal passwords.
8. Only services needing secrets are granted `db_password`.
9. Docker socket is not mounted into backup or restore containers.
10. `./backups` host permissions restricted and excluded from Git.
11. `seed.sh` ran once on source, creating exactly **2** orders.
12. Pre-backup `fingerprint.sh` returned row count **2**, sum **33300**.
13. Backup used PostgreSQL logical `-Fc` dump rather than raw PGDATA copy.
14. Backup ran from **lab-source**, connecting to hostname `db` on its network.
15. `BACKUP_SET` uses a unique, well-defined format.
16. Archive named `appdb-ID.dump` with companion `.sha256`.
17. `.part` files never exposed as completed backups.
18. Archive catalog readable via `pg_restore --list`.
19. Backup checksummed and verified **before restore**.
20. `add-after-backup.sh` updated source to **3** orders, sum **40900**.
21. Target provisioned fresh with **distinct volume and password**, without reattaching source PGDATA.
22. Target passed empty-check before writes.
23. Restore required `CONFIRM_RESTORE=YES` and `LAB_ROLE=target`.
24. Restore never auto-dropped existing schemas/tables.
25. Restore used `--no-owner --no-acl` appropriately for lab scope.
26. Post-restore target fingerprint **equals** source fingerprint at backup time.
27. Current source fingerprint **differs** from target due to post-backup order.
28. Source retained all data across the target restore.
29. Negative tests blocked target seeding, source restoring, unconfirmed restores, and repeat restores.
30. Neither `down --volumes` nor `prune` used as "cleanup" mid-backup workflow.
31. Scope limits recognized: single-DB dump excludes cluster roles, uploads, secrets, and external services.
32. Extension path understood for off-host backups, RBAC, encryption, PITR, restore drills, and cutover.

## 14. Self-Check Questions

**Q1.** Why use `-p lab-source` and `-p lab-target`?  
**A:** To create two separate Compose projects from one shared file and service layout, isolating containers, networks, and named volumes.

**Q2.** If both projects define service `db`, do they share one PostgreSQL container?  
**A:** No. Service names are project-scoped; distinct `-p` names spin up separate containers and networks.

**Q3.** If you hardcode `volumes.pgdata.name: shared_pgdata`, is data still isolated?  
**A:** No. Both projects would point to the same physical volume; always review physical names and `external` settings.

**Q4.** Does `--env-file env/target.env` automatically pass every variable into container processes?  
**A:** No. It provides interpolation values; only variables listed in `services.*.environment` or `env_file` enter container environments.

**Q5.** Can source and target secrets share container target path `/run/secrets/db_password`?  
**A:** Yes. The in-container path matches, while the **host source files differ** per interpolated environment.

**Q6.** Why omit publishing PostgreSQL ports to the host?  
**A:** Same-project backup/restore clients reach `db:5432` via Compose service DNS; publishing host ports is unnecessary and creates port conflicts and extra exposure.

**Q7.** Does healthy `pg_isready` prove `app.orders` exists?  
**A:** No. It only indicates the server accepts connections; run SQL and schema checks separately.

**Q8.** Why avoid `tar` directly on a running PostgreSQL `PGDATA` directory?  
**A:** Raw file copies during active DB writes lack transactional consistency; use `pg_dump` or protocol-compliant physical backup tools.

**Q9.** What does `pg_dump -Fc` output?  
**A:** A custom-format logical archive of the target database meant for `pg_restore`.

**Q10.** Does `pg_dump` automatically back up cluster-wide roles and tablespaces?  
**A:** No. Plan cluster globals separately when needed.

**Q11.** Why avoid hardcoding passwords in YAML?  
**A:** They leak easily in Git, configs, and logs; pass per-service secrets with independent sources and rotation.

**Q12.** Is `LAB_ROLE=source/target` strong access control?  
**A:** No. It is only a lab guardrail; real operations require DB grants, host/IAM controls, and approvals.

**Q13.** Why write to a `.part` suffix during backup creation?  
**A:** To distinguish incomplete temporary files from finalized archives ready for consumption.

**Q14.** What does SHA-256 verify, and what does it not protect against?  
**A:** It detects byte corruption/modification relative to a trusted manifest; it does not replace signatures or immutability if an attacker can alter both archive and checksum file.

**Q15.** Does a readable `pg_restore --list` catalog prove the data can actually be restored?  
**A:** Not yet. Perform a real restore into an isolated target and validate schema, data, and application behavior.

**Q16.** Why must restore verify that the target is empty?  
**A:** To avoid overwriting existing data and to catch accidental project or volume mistakes prior to any database mutation.

**Q17.** What is the purpose of `--no-owner --no-acl` during restore?  
**A:** To avoid reapplying source object owners and grants inside a cloned target; production privileges should be provisioned explicitly.

**Q18.** After the post-backup insert in the lab, how many orders are on source?  
**A:** Three orders totaling 40900 cents after running `add-after-backup.sh`.

**Q19.** How many orders should target hold after restore?  
**A:** Two orders totaling 33300 cents, matching the pre-backup source fingerprint.

**Q20.** If target shows 3 orders right after restore, what should you check?  
**A:** Archive ID, backup timing, pre-existing target data, and whether project names, networks, or volumes were accidentally shared.

**Q21.** Why capture fingerprints before and after backup?  
**A:** To prove the restored target reflects the exact recovery point rather than merely containing some rows.

**Q22.** Does `docker compose down` delete named volume `pgdata` by default?  
**A:** No; only `down --volumes` removes project-managed named volumes.

**Q23.** Does `down --volumes` delete host files in `./backups`?  
**A:** No, under named-volume cleanup semantics; bind-mounted host directories follow host lifecycle policies.

**Q24.** Do two different Docker hosts automatically share `./backups` by running the same Compose file?  
**A:** No. Transfers between hosts require controlled off-host artifact shipping and verification at the destination.

**Q25.** Why avoid putting production dumps on developer laptops for testing?  
**A:** Dumps can expose PII or embedded credentials; require authorization, secure environments, encryption, and synthetic/anonymized data.

**Q26.** Does finishing a target restore automatically cut application traffic over to target?  
**A:** No. You still need app configs, secrets, gateway/DNS updates, and a cutover plan.

**Q27.** Does periodic `pg_dump` alone provide PITR?  
**A:** No. You need base backups plus WAL archiving or an equivalent RPO-aligned solution.

**Q28.** Why use different passwords for source and target?  
**A:** Credential isolation limits cross-environment blast radius and catches misconfigured secret mounts immediately.

**Q29.** Why aren't different project names an absolute security boundary?  
**A:** Anyone managing the host or Docker daemon controls all projects, and external volumes or networks can still be shared.

**Q30.** What final evidence proves completion of the exercise?  
**A:** Valid archive and hash, isolated projects/volumes, target fingerprint matching pre-backup source (`2/33300`), live source still `3/40900`, passing negative tests, and non-destructive cleanup.

**Remember:** **Restoring into a new project = transferring data via a verified backup/restore workflow while provisioning fresh containers, networks, volumes, and credentials for the target project.** Never mistake changing `-p` for copying data, never share PGDATA across projects, and never run `down --volumes` as a routine "refresh" step inside a backup workflow.

## References

- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): project names, `-p` precedence, and resource scoping.
- Docker Docs — [Use volumes in Docker Compose](https://docs.docker.com/compose/how-tos/volumes/): named volumes and Compose lifecycle behavior.
- Docker Docs — [Docker Engine volumes](https://docs.docker.com/engine/storage/volumes/): volume lifecycle, backup, restore, and migration.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): project networks and service-name DNS.
- Docker Docs — [Manage secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): source files, `/run/secrets`, and per-service grants.
- Docker Docs — [Startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `service_healthy`.
- Docker Docs — [Use profiles](https://docs.docker.com/compose/how-tos/profiles/): one-off services and profile activation.
- Docker Docs — [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): `--rm`, `--no-deps`, `-e`, and one-off service execution.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): model validation, interpolation, service/volume inspection.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): limits of `down` and risks of `--volumes`.
- PostgreSQL 17 Docs — [`pg_dump`](https://www.postgresql.org/docs/17/app-pgdump.html): transaction-consistent logical dumps, custom format, single-database scope.
- PostgreSQL 17 Docs — [`pg_restore`](https://www.postgresql.org/docs/17/app-pgrestore.html): archive TOC, `--single-transaction`, `--exit-on-error`, `--no-owner`, `--no-acl`.
- PostgreSQL 17 Docs — [`pg_dumpall`](https://www.postgresql.org/docs/17/app-pg-dumpall.html): backing up cluster-wide global roles.
- PostgreSQL 17 Docs — [Continuous archiving and PITR](https://www.postgresql.org/docs/17/continuous-archiving.html): WAL archiving and point-in-time recovery.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): `POSTGRES_PASSWORD_FILE`, DB initialization, versioned data directories.
