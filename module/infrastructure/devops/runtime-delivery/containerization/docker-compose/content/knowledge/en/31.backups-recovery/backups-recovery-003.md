# Setting Backup Timing, Scope, and Access Permissions

## Objectives and Operational Scenario

In the **Backups and Recovery** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a Docker Compose stack may include an API, PostgreSQL, Redis, workers, named volumes, configs, secrets, and external services. Compose helps create and run containers, but it **does not decide the backup schedule, which data belongs in the same recovery set, or who is allowed to read/delete backup data**.

Suppose the API writes order metadata to PostgreSQL and attachments to the `uploads_data` volume. If you only run `pg_dump` on the database, after restore you will have records pointing to missing files. If you raw-copy an actively writing PostgreSQL directory, the data may be inconsistent. If backups stay on the same host as the source, a disk failure can wipe both. If every developer can download the archive, backups become a leak vector for sensitive data.

This lesson addresses three decisions directly tied to **scope, timing, and permissions**:

1. **When to back up?** Define RPO, RTO, write windows, backup cadence, consistency points, and trigger events.
2. **What to back up?** Inventory all business data, files, DB metadata, configs, and external dependencies; define what is intentionally **excluded** from archives.
3. **Who can do what?** Separate permissions for reading source data, running backups, writing to the repository, decrypting, restoring, changing retention, and deleting copies.

After this lesson, you will be able to build a backup policy matrix for a multi-container application; operate a PostgreSQL + uploads backup set; verify checksums, DB reader permissions, and isolated restores; and recognize the limits of backups stored only on the Docker host.

**Lab scope:** Docker Compose V2 on a Linux Docker Engine, PostgreSQL 17, and Alpine. Use only dummy credentials and data. Do not launch Docker or manipulate real systems based solely on examples read here.

## 1. RPO, RTO, and Protected Data Points

**RPO — Recovery Point Objective** is the maximum acceptable age of data upon recovery. **RTO — Recovery Time Objective** is the maximum time to bring the service back to an acceptable operating state.

Hypothetical target examples:

| Asset | Reference RPO | Reference RTO | Strategy to Evaluate |
| --- | --- | --- | --- |
| Orders in PostgreSQL | 15 minutes | 60 minutes | Physical base backup + WAL/PITR, or equivalent managed DB backup |
| Uploaded files | 60 minutes | 2 hours | Versioned object storage/snapshot or file backup synced with DB metadata |
| Redis holding only rebuildable cache | All keys may be lost | 15 minutes to warm | Not strictly necessary to back up cache; still preserve configuration |
| Redis holding critical queues/sessions | Per business need | Per SLA | RDB/AOF, queue acknowledgements, replay, dedicated backup |
| Compose YAML and non-secret configs | Per release | 30 minutes | Git, image digests, artifact registry, release metadata |
| Secrets | Per credential lifecycle | Per key recovery process | Vault/KMS, rotation, store version references instead of plaintext |

Numbers are illustrative only. A daily backup at 02:00 **does not meet a 15-minute RPO**. Even a backup every 15 minutes can violate it if jobs run long, fail, haven't uploaded off-host, or the actual restore point is older than expected.

### Four Timestamps to Record Explicitly for Each Copy

~~~mermaid
flowchart LR
    A["Job starts"] --> B["Consistency point / DB snapshot"]
    B --> C["Archive creation finished"]
    C --> D["Checksum, off-host upload complete"]
    D --> E["Restorable per policy"]
~~~

Distinguish:

- `started_at`: scheduler started the job.
- `consistency_at`: timestamp or transactional snapshot reflected by the data.
- `finished_at`: local archive creation finished.
- `available_off_host_at`: copy reached a separate failure domain and was verified.

**Do not record “backed up at 02:30” if the data in the copy actually corresponds to 02:00.** A filename timestamp does not guarantee it is the consistency point.

### Schedule Design Goals

- Choose a cadence shorter than the RPO threshold, leaving room for job failures/retries.
- Measure actual time to read source, compress, upload, checksum, and restore.
- Avoid peak transaction windows if backups impact latency.
- Consider full/incremental schedules, WAL/binlogs, and engine-specific versioned snapshots.
- Prevent overlapping backup jobs with locks and unique artifact set names.
- Alert when the **last verified and off-host copy** is overdue, not just when cron fails to run.
- Align UTC/timezones, retention, and maintenance windows.

## 2. Backup Scope: Not Equivalent to “Copy Every Volume”

~~~mermaid
flowchart TD
    A["Multi-tier Compose application"] --> D["PostgreSQL: transactions + metadata"]
    A --> U["uploads_data: original files"]
    A --> R["Redis: cache / queue"]
    A --> C["Compose model, config, image digest"]
    A --> S["Secrets in vault"]
    D --> B["Engine-aware DB backup"]
    U --> F["File backup / object versions"]
    R --> P["Separate policy by data type"]
    C --> V["Git / release artifact"]
    S --> K["Vault/KMS reference + key recovery"]
    B --> M["Backup set, manifest, restore verification"]
    F --> M
~~~

| Resource | What Needs Protection? | Appropriate Method | Common Gaps |
| --- | --- | --- | --- |
| PostgreSQL | Schemas, records, sequences, extensions, large objects if used | Logical `pg_dump`; physical backup + WAL/PITR when needed | Single-DB `pg_dump` omits cluster roles/tablespaces |
| MySQL/MariaDB | Transactions, schemas, routines/events/triggers | Engine-appropriate backup tool, binlogs if needed | Dump lacks transaction consistency or required flags |
| Redis | Identify rebuildable cache vs. sole source data | Cache can be skipped; queues/sessions need RDB/AOF/backup | Calling all Redis “disposable cache” |
| Uploaded files | Original files, directory structure, ACLs/xattrs if needed | Versioned object store or file backup/snapshot | DB has metadata but files are missing |
| Bind mounts | Host data/config | Host path backup or config management | Folders outside project root overlooked |
| Named volumes | Service-owned data | App tools and backups in appropriate format | Running `tar` directly on live PGDATA |
| External volumes / managed DB | Assets outside Compose ownership | Provider/storage backups | Assuming `docker compose down` manages every resource |
| Compose YAML, overrides | Model, profiles, deploy config, digests | Source control and release artifacts | Final resolved file differs from base due to `-f`/interpolation |
| Docker images | Exact deployable code version | Registry/digests, reproducible builds | Relying on mutable tags |
| Secrets | Credentials, private keys | Separate Vault/KMS backup and rotation | Putting plaintext values into backup zips |
| Logs/audit | Events kept for investigation/compliance | Central logging/retention | Container logs lost on removal |
| Networking/ports | Connectivity and exposure config | IaC/Compose + inventory | Not contained in database dumps |

### Scope Manifest as a Contract

An *illustrative* sample:

~~~yaml
backup_set: "20261130T020000Z"
project: "orders-staging"
source:
  postgres:
    service: db
    scope: "application databases/schemas"
    method: "logical-or-physical"
  uploads:
    logical_volume: uploads_data
    method: "snapshot-or-file-archive"
excluded:
  - ephemeral_cache
  - container_writable_layers
secret_policy:
  plaintext_values_in_archive: false
  references_recorded_separately: true
requires:
  - db_artifact
  - uploads_artifact
  - checksums
  - recovery_test
~~~

This is **not** a production backup manifest. In production, add tool/database versions, consistency timestamp, archive checksums, off-host location, encryption key reference, retention/legal hold, restore verification status, schema version, and the creator/automation identity.

### Things Not to Bundle Arbitrarily

- Do not copy `/var/lib/postgresql/data` directly while Postgres is running and call it a logical/consistent backup.
- Do not use `docker commit` to back up a named volume; mounted volume data is not saved into images as a backup replacement.
- Do not include `.private/`, `.env.production`, SSH keys, or Kubernetes/cloud credentials in an artifact developers can download.
- Do not assume logs/images/caches share the same retention as personal data.
- Do not automatically delete source volumes to “test the restore procedure.”

## 3. Consistency: DB Data and Files Have Different Transaction Domains

PostgreSQL can use a transaction snapshot while `pg_dump` reads. However, files in `uploads_data` **do not participate** in that transaction.

~~~text
DB snapshot:       02:00:00 UTC
DB dump finished:  02:06:00 UTC
Files tar started: 02:06:10 UTC
Files tar ended:   02:10:00 UTC
~~~

If the application writes or deletes files between these timestamps, the two archives can contradict each other. **Giving them the same backup set name does not turn two jobs into an atomic snapshot.**

Practical strategies:

1. **Controlled write quiesce:** block new write requests, let in-flight requests/jobs finish, wait for DB commits and filesystem flushes, then create the artifact set.
2. **Coordinated app/storage snapshot:** use snapshot/freeze APIs per DB + filesystem capabilities and verify the consistency point.
3. **Versioned immutable objects:** DB stores object versions, backup selects the matching version range and can reconcile.
4. **Transactional outbox/reconciliation:** keep enough metadata to detect orphaned files or DB references missing files after restore.
5. **Choose PITR** if recovery must get closer to an incident than periodic full dumps allow.

Do not stop Postgres and then run `pg_dump -h db` against a stopped container. For an online logical dump, Postgres must serve connections; you quiesce **application writers**, not shut down the database before dumping.

### What Can and Cannot `pg_dump` Do?

~~~bash
pg_dump -h db -U backup_reader -d appdb \
  --format=custom --no-owner --no-acl \
  -f /backup/appdb.dump
~~~

`pg_dump` can create a consistent dump of one database within the selected scope; custom format supports `pg_restore`, TOC listing, and selective restore. However:

- It does not automatically dump all databases in a cluster.
- It does not include cluster-global roles/tablespaces (requires separate policy, e.g., `pg_dumpall --globals-only` where appropriate).
- Passing `--schema=lab` only backs up that schema, without guaranteeing tables, functions, large objects, or extension dependencies elsewhere.
- RLS and `SELECT` privileges can affect dump success or completeness.
- `--no-owner --no-acl` eases sandbox restores, requiring production permissions to be re-applied separately.
- It does not replace WAL/PITR when RPO requires fine-grained timestamps.

For file volumes, `tar -czf` should only be used with a snapshot, stopped writers, or when the application permits eventual consistency; check ownership, metadata, symlinks, and ACLs if business logic depends on them.

## 4. Copy Access Permissions: Read, Create, Decrypt, Restore, and Delete Must Be Separated

| Role | Source DB | Source Uploads | Backup Staging | Off-Host Vault | Restore Target DB | Delete/Retention |
| --- | --- | --- | --- | --- | --- | --- |
| DB backup job | Scoped `CONNECT/USAGE/SELECT` | No | Write new artifact | Not directly, unless needed | No | No |
| File backup job | No | Read-only mount | Write new artifact | Not directly | No | No |
| Uploader | Not needed | Not needed | Read artifacts to upload | Put new object/prefix for ENV | No | No |
| Restore operator | Not needed | Not needed | Read approved copies | Get/decrypt per approval | Write to approved target | No |
| Retention operator | Not needed | Not needed | Not needed | Policy/delete per role | No | Yes, subject to legal hold |
| Key/security admin | Not by default | Not by default | Not needed | Manage keys/identities | Not by default | Separate privileges |
| Developer/test | Test resources only | Test | Test-only | Test-only | Test-only | Test-only |

**Local Compose does not provide this entire IAM system on its own.** You need PostgreSQL roles, host permissions/ACLs, container users, object storage policies, encryption/KMS, CI identities, and Docker daemon permissions.

### Narrower PostgreSQL Privileges Than SUPERUSER

Example for an application schema:

~~~sql
GRANT CONNECT ON DATABASE appdb TO backup_reader;
GRANT USAGE ON SCHEMA app TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO backup_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA app TO backup_reader;
~~~

For future objects, set `ALTER DEFAULT PRIVILEGES` for **the role that actually creates tables**, rather than assuming one statement covers the entire database.

`backup_reader` can read sensitive data within its granted scope. **Never** grant superuser just to “make sure the dump works” without knowing why permissions were missing.

### Filesystem and Backup Repository Permissions

On a POSIX host in the lab:

~~~bash
mkdir -p .private backups
chmod 700 .private backups
~~~

Inside the backup job:

~~~sh
umask 077
# Create new files inside the protected staging directory
~~~

However, understand:

- A rootful container writing to a bind mount may create root-owned files on the host; Docker Desktop/rootless/Windows ACLs have different semantics.
- `read_only: true` on rootfs does not make a `/backup-out` bind mount read-only.
- A backup job can still delete archives in staging if given write access; **staging is not immutable storage**.
- Mounting `/var/run/docker.sock` grants high privileges over the Docker daemon; backup jobs do not need it.
- SHA-256 detects corruption when the checksum comes from a trusted source, but an attacker could alter **both the file and the checksum**; use signed manifests, immutability, or separate key policies if tamper resistance is required.

### Off-Host Copies, Encryption, and Retention

A production-grade backup typically requires:

1. Storage **off-host/off-site or in a separate failure domain**, not on the same disk as the source.
2. TLS/encryption in transit and encryption at rest; keys must not sit alongside plaintext archives.
3. Upload accounts restricted to putting objects in a specific prefix/project, without permission to delete history where supported by the platform.
4. Object Lock/WORM/immutable or offline copies when ransomware is in your threat model.
5. Read/decrypt permissions belonging to restore operators under approval; delete/retention permissions kept independent.
6. Auditing of all accesses and restores; never log secret values.
7. Testing restores with currently accessible keys; an encrypted backup with a lost key is unrecoverable.
8. Retention/legal hold aligned with regulations and backup chains; never delete an incremental base still referenced by chain members.

The “3-2-1” model can be a helpful starting point, yet copy count alone does not prove RPO/RTO, immutability, or restorability.

## 5. Lab: Two Data Sources, Two Backup Jobs, Two Separate Restore Targets

This lab creates:

- `db`: PostgreSQL 17, one database `labdb` with schema `lab` and table `orders`; volume `postgres_data`.
- `file_writer`: one-off tool creating a file on `uploads_data`.
- `backup_db`: one-off job using PostgreSQL user `backup_reader` with only SELECT/USAGE in schema `lab`, exporting a custom-format dump.
- `backup_files`: one-off job mounting source uploads **read-only**, creating a `tar.gz` archive.
- `restore_db`: separate PostgreSQL on volume `restore_pgdata`, **not using** the source volume.
- `restore_files`: extracts into separate `restore_uploads_data`, **not overwriting** source uploads.

Both artifacts share a UTC timestamp `BACKUP_SET`; that is a **grouping label**, not proof of an atomic snapshot. Because the lab has no continuously writing API/worker, we **intentionally make no further writes** while both backup jobs run.

### 5.1. Directories and Demo Secrets

Requires Docker Compose V2 and Linux containers, ability to pull `postgres:17-alpine` and `alpine:3.21`, plus Python 3 on the host to generate demo passwords. No DB port is published to the host.

~~~text
backup-scope-lab/
├── compose.yaml
├── initdb/
│   └── 01_setup.sh
├── .private/
│   ├── db_admin_password
│   ├── backup_reader_password
│   └── restore_password
├── backups/
└── .gitignore
~~~

~~~bash
mkdir -p initdb .private backups
chmod 700 .private backups
~~~

`.gitignore`:

~~~gitignore
.private/
backups/
*.dump
*.tar.gz
*.sha256
~~~

Generate **three distinct passwords** without printing their values:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

root = Path(".private")
root.mkdir(exist_ok=True)
for name in ("db_admin_password", "backup_reader_password", "restore_password"):
    path = root / name
    if path.exists():
        raise SystemExit(f"Refusing to overwrite: {name}")
    path.write_text(secrets.token_urlsafe(36) + "\n", encoding="utf-8")
    # Local Compose lab: PostgreSQL entrypoint drops privileges to user postgres,
    # so the bind-backed secret file must be readable inside the container.
    # Parent directory .private stays locked at 0700 on a POSIX host.
    path.chmod(0o644)
    print(f"Created {name}: [REDACTED]")
PY
~~~

The lab uses passwords generated from a narrow URL-safe character set for the bootstrap SQL below. With **local file-backed Compose secrets**, the source file may be bind-mounted with host permissions while the PostgreSQL entrypoint drops privileges from root to user `postgres`. Thus the lab sets the source file to `0644` **inside a host `.private` folder locked to `0700`** so the non-root PostgreSQL process can read the provided secret. This is purely a compatibility choice for a single-user POSIX lab host: do not scatter `0644` files outside private directories in production. In real environments, prefer a secret manager or verified ownership/ACL/UID/GID, appropriately restricted file modes, and dedicated host permissions; never `chmod 777` to work around errors. `.gitignore` does not encrypt data or remove previously committed secrets; if a secret is exposed, rotate/revoke it.

### 5.2. Bootstrap PostgreSQL and Read-Only Privileges

Create `initdb/01_setup.sh`:

~~~sh
#!/bin/sh
set -eu
backup_pw="$(cat /run/secrets/backup_reader_password)"

# Accept only lab token_urlsafe characters before embedding into SQL.
case "$backup_pw" in
  ""|*[!A-Za-z0-9_-]*)
    echo "Invalid lab backup password format" >&2
    exit 1
    ;;
esac

psql -X -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" <<SQL
CREATE SCHEMA lab;
CREATE TABLE lab.orders (
    id BIGSERIAL PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO lab.orders(note) VALUES ('before-backup');

CREATE ROLE backup_reader LOGIN PASSWORD '$backup_pw';
GRANT CONNECT ON DATABASE labdb TO backup_reader;
GRANT USAGE ON SCHEMA lab TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA lab TO backup_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA lab TO backup_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE lab_admin IN SCHEMA lab
    GRANT SELECT ON TABLES TO backup_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE lab_admin IN SCHEMA lab
    GRANT SELECT ON SEQUENCES TO backup_reader;
SQL

unset backup_pw
echo "Lab schema and restricted backup_reader provisioned"
~~~

The official PostgreSQL image runs `/docker-entrypoint-initdb.d/*.sh` only when **initializing a new cluster**. Once `postgres_data` already holds a cluster, editing bootstrap scripts or secret files will not trigger them to re-run. Ensure LF line endings; on POSIX, you can `chmod +x initdb/01_setup.sh` to execute it as a shell script, or let the entrypoint source it per official image rules.

**Security limitation:** The lab script validates that the password contains only `token_urlsafe` characters before interpolating into SQL via stdin; **do not apply this SQL string interpolation pattern to arbitrary input**. Production requires reviewed provisioning/secret rotation workflows that avoid logging SQL statements containing passwords or exposing them in argv. This role has no superuser or write privileges, though it can still read data inside schema `lab`.

### 5.3. Compose Configuration: Source Services and One-Off Backups

Create `compose.yaml`:

~~~yaml
name: backup-scope-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: lab_admin
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_admin_password
    secrets:
      - db_admin_password
      - backup_reader_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_admin -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 20s

  file_writer:
    image: alpine:3.21
    profiles: [tools]
    volumes:
      - uploads_data:/uploads
    entrypoint: ["/bin/sh", "-ec"]
    command: ["echo before-backup > /uploads/report.txt"]
    restart: "no"

  backup_db:
    image: postgres:17-alpine
    profiles: [backup]
    depends_on:
      db:
        condition: service_healthy
    secrets:
      - backup_reader_password
    volumes:
      - ./backups:/backup-out
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    environment:
      PGCONNECT_TIMEOUT: "5"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        umask 077
        printf '%s' "$${BACKUP_SET:-}" |
          grep -Eq '^[0-9]{8}T[0-9]{6}Z$' ||
          { echo "Invalid BACKUP_SET" >&2; exit 64; }
        export PGPASSWORD="$$(cat /run/secrets/backup_reader_password)"
        name="labdb-lab-$${BACKUP_SET}.dump"
        final="/backup-out/$${name}"
        part="$${final}.part"
        test ! -e "$${final}" ||
          { echo "Archive exists; no overwrite" >&2; exit 73; }
        trap 'rm -f "$${part}"' EXIT
        pg_dump -h db -U backup_reader -d labdb \
          --schema=lab --format=custom \
          --no-owner --no-acl --file="$${part}"
        pg_restore --list "$${part}" >/dev/null
        mv "$${part}" "$${final}"
        (cd /backup-out && sha256sum "$${name}" > "$${name}.sha256")
        echo "DB backup created: $${name}"
    restart: "no"

  backup_files:
    image: alpine:3.21
    profiles: [backup]
    network_mode: "none"
    volumes:
      - uploads_data:/source:ro
      - ./backups:/backup-out
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        umask 077
        printf '%s' "$${BACKUP_SET:-}" |
          grep -Eq '^[0-9]{8}T[0-9]{6}Z$' ||
          { echo "Invalid BACKUP_SET" >&2; exit 64; }
        name="uploads-$${BACKUP_SET}.tar.gz"
        final="/backup-out/$${name}"
        part="$${final}.part"
        test ! -e "$${final}" ||
          { echo "Archive exists; no overwrite" >&2; exit 73; }
        trap 'rm -f "$${part}"' EXIT
        tar -czf "$${part}" -C /source .
        mv "$${part}" "$${final}"
        (cd /backup-out && sha256sum "$${name}" > "$${name}.sha256")
        echo "Uploads backup created: $${name}"
    restart: "no"

  restore_db:
    image: postgres:17-alpine
    profiles: [restore]
    environment:
      POSTGRES_USER: restore_admin
      POSTGRES_DB: restorelab
      POSTGRES_PASSWORD_FILE: /run/secrets/restore_password
    secrets:
      - restore_password
    volumes:
      - restore_pgdata:/var/lib/postgresql/data
      - ./backups:/backup-in:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U restore_admin -d restorelab"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  restore_files:
    image: alpine:3.21
    profiles: [restore]
    network_mode: "none"
    volumes:
      - ./backups:/backup-in:ro
      - restore_uploads_data:/restore
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        printf '%s' "$${BACKUP_SET:-}" |
          grep -Eq '^[0-9]{8}T[0-9]{6}Z$' ||
          { echo "Invalid BACKUP_SET" >&2; exit 64; }
        archive="/backup-in/uploads-$${BACKUP_SET}.tar.gz"
        test -r "$${archive}" ||
          { echo "Archive missing" >&2; exit 66; }
        tar -xzf "$${archive}" -C /restore
        echo "Restored file content:"
        cat /restore/report.txt
    restart: "no"

volumes:
  postgres_data:
  uploads_data:
  restore_pgdata:
  restore_uploads_data:

secrets:
  db_admin_password:
    file: ./.private/db_admin_password
  backup_reader_password:
    file: ./.private/backup_reader_password
  restore_password:
    file: ./.private/restore_password
~~~

**`$` characters in Compose:** The container shell needs `${BACKUP_SET}`, while Compose interpolates `$` variables in YAML before creating containers. Therefore inside the job's `command`, write **`$${BACKUP_SET}`** so it passes through as `${BACKUP_SET}` to the shell. Similarly, `$$(...)` keeps command substitution inside the container. Avoid putting secrets into interpolated variables so they are not exposed via `docker compose config`.

**Scope and permission boundaries:**

- `backup_db` receives only `backup_reader_password`, connects to DB over the network, and does **not** mount `postgres_data`.
- `backup_files` mounts only `uploads_data:/source:ro`, has no DB password, and has no network.
- `restore_db` uses an independent `restore_pgdata` volume; its admin password **differs** from source.
- `restore_files` extracts into `restore_uploads_data`, never overwriting source uploads.
- `./backups` is host staging writable by backup jobs, **not immutable or off-host**.
- `--schema=lab` creates an **intentional partial logical dump**, not the entire DB/cluster.
- Backup/restore services use profiles so they do not start alongside core `db` on a default `up -d`.

### 5.4. Compose Preflight Before Writing Data

~~~bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --profiles
docker compose config --services
docker compose config --volumes
~~~

Confirm the secret source paths, that source and restore volumes **differ**, that backup mounts match expectations, that backup roles do not receive the admin secret, and that no database port is published. In the lab you may view full `docker compose config`; in real environments, avoid printing interpolated models containing sensitive credentials or paths.

`config --quiet` does not prove backup jobs can read secrets, connect to PostgreSQL, or produce valid archives; inspect logs and test at runtime.
### 5.5. Run the Database and Seed Sample Data

Inside `backup-scope-lab`:

~~~bash
docker compose up -d db
docker compose ps --all
docker compose logs --tail=50 db
~~~

PostgreSQL creates the cluster and runs `01_setup.sh` on initial init. Wait for DB to become healthy, then query the table:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -Atc \
  "SELECT id, note FROM lab.orders ORDER BY id;"
~~~

Expected:

~~~text
1|before-backup
~~~

Create the demo file inside the uploads named volume:

~~~bash
docker compose --profile tools run --rm --no-deps file_writer
docker compose --profile tools run --rm --no-deps \
  file_writer "cat /uploads/report.txt"
~~~

Expected: `before-backup`.

**Lab consistency condition:** From here until both archives are created, no other application or user writes to PostgreSQL or uploads. If other writers exist, you must stop or coordinate them first, rather than merely hoping the two backup commands run fast enough.

### 5.6. Verify `backup_reader` Before Creating a Copy

Read role attributes (without printing passwords):

~~~bash
docker compose exec db psql -U lab_admin -d labdb -c \
  "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole
   FROM pg_roles WHERE rolname = 'backup_reader';"
~~~

Expect the role to exist and `rolsuper`, `rolcreatedb`, `rolcreaterole` all equal `f`.

A read-privilege check:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -Atc \
  "SELECT has_table_privilege(
    'backup_reader', 'lab.orders', 'SELECT'
   );"
~~~

Expected: `t`. Do not treat a single `SELECT` as sufficient proof that the role can back up an entire production database. The lab uses a simple schema without RLS or out-of-scope large objects.

### 5.7. Set an ID and Run One Backup Set

On a POSIX shell, generate a UTC timestamp:

~~~bash
BACKUP_SET="$(date -u +%Y%m%dT%H%M%SZ)"
printf 'BACKUP_SET=%s\n' "$BACKUP_SET"
~~~

Example format `20261130T020000Z`. Do not reuse an old example label if actually running on a different day. A backup set consists of two archives sharing **the same ID**, though that does not automatically make it an atomic snapshot.

Create the PostgreSQL dump using `backup_reader`:

~~~bash
docker compose --profile backup run --rm \
  -e BACKUP_SET="$BACKUP_SET" backup_db
~~~

Create the uploads archive from the read-only source mount:

~~~bash
docker compose --profile backup run --rm --no-deps \
  -e BACKUP_SET="$BACKUP_SET" backup_files
~~~

Example output:

~~~text
DB backup created: labdb-lab-20261130T020000Z.dump
Uploads backup created: uploads-20261130T020000Z.tar.gz
~~~

The job refuses to overwrite if the target file already exists. Re-running with the **same** `BACKUP_SET` will fail; that is an intentional guardrail. A real automated schedule needs locks, unique run IDs, retry policies, and handling for failed/partial backup sets.

The files will reside in `./backups` on the Docker host that ran the command. Depending on Docker Engine/rootless/Desktop, bind-mounted files may appear with different owners/permissions on the host. **Do not use `chmod 777`**; solve ownership or staging integration properly.

### 5.8. Verify Checksums and Catalog

List artifacts:

~~~bash
ls -lh backups/
~~~

Expect four files sharing the same backup ID:

~~~text
labdb-lab-<BACKUP_SET>.dump
labdb-lab-<BACKUP_SET>.dump.sha256
uploads-<BACKUP_SET>.tar.gz
uploads-<BACKUP_SET>.tar.gz.sha256
~~~

Verify hashes on the host:

~~~bash
(cd backups && \
  sha256sum -c "labdb-lab-${BACKUP_SET}.dump.sha256" && \
  sha256sum -c "uploads-${BACKUP_SET}.tar.gz.sha256")
~~~

Expect two `OK` lines. Checksums were generated using **relative filenames** inside `/backup-out`, so verifying inside the host `backups` directory resolves the files properly. On macOS without `sha256sum`, use `shasum -a 256 -c` per `.sha256` file; both tools accept the common checksum format used in this lab.

**Important:** `pg_restore --list` inside the job checks that the custom-format catalog is readable. Checksums detect file modifications relative to a trusted source hash. **Neither proves the backup restores cleanly.**

The TOC listing command will use `restore_db` in the next step because that service mounts `./backups` **read-only**; do not re-run `backup_db` just to inspect the TOC, as it is a backup creation job with overwrite protection.

### 5.9. Write New Data **After** the Backup Point

Now allow source modifications to prove restore returns to the older snapshot.

Insert a row into the source database:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -c \
  "INSERT INTO lab.orders(note) VALUES ('after-backup');"
~~~

Replace the source file with new content:

~~~bash
docker compose --profile tools run --rm --no-deps \
  file_writer "echo after-backup > /uploads/report.txt"
~~~

Inspect current data:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -Atc \
  "SELECT COUNT(*) FROM lab.orders;"

docker compose --profile tools run --rm --no-deps \
  file_writer "cat /uploads/report.txt"
~~~

Expect the source database to have **2 rows** and the source file to contain `after-backup`. Backup artifacts remain at the state **before** those two changes.

### 5.10. Restore the Database into a Different Container/Volume

Start **only** the restore database service:

~~~bash
docker compose --profile restore up -d restore_db
docker compose --profile restore ps --all
docker compose --profile restore logs --tail=30 restore_db
~~~

Remember `restore_db` has database name `restorelab` and volume `restore_pgdata`. It **does not use** source `labdb` or `postgres_data`.

Inspect the dump catalog:

~~~bash
docker compose --profile restore exec restore_db \
  pg_restore --list "/backup-in/labdb-lab-${BACKUP_SET}.dump"
~~~

Expect objects corresponding to schema `lab`, table `orders`, table data, and sequence.

Restore the dump into the fresh, empty `restorelab` database:

~~~bash
docker compose --profile restore exec -T \
  -e BACKUP_SET="$BACKUP_SET" restore_db sh -ec '
    set -eu
    printf "%s" "$BACKUP_SET" |
      grep -Eq "^[0-9]{8}T[0-9]{6}Z$"
    archive="/backup-in/labdb-lab-${BACKUP_SET}.dump"
    test -r "$archive"
    pg_restore \
      --username=restore_admin \
      --dbname=restorelab \
      --no-owner --no-acl \
      --single-transaction --exit-on-error \
      "$archive"
  '
~~~

Never use `--clean` or drop a live database just to “test restore.” Source data must be preserved. `--single-transaction` and `--exit-on-error` are suitable for catching/rolling back SQL errors in simple restore scenarios; that does not mean every production restore can run in a single transaction.

Verify the restored database:

~~~bash
docker compose --profile restore exec restore_db \
  psql -U restore_admin -d restorelab -Atc \
  "SELECT COUNT(*) FROM lab.orders;"
~~~

Expect **`1`**. Source `labdb` still has **2 rows**. If restore fails with “schema already exists,” you may be re-running against a **non-empty** target; do not rush to add `--clean` on an unverified target.

### 5.11. Restore Uploads into a Separate Volume

Using the same `BACKUP_SET`:

~~~bash
docker compose --profile restore run --rm --no-deps \
  -e BACKUP_SET="$BACKUP_SET" restore_files
~~~

The job extracts the created archive **only into `restore_uploads_data`** and prints:

~~~text
Restored file content:
before-backup
~~~

Verify the source file still holds the new content:

~~~bash
docker compose --profile tools run --rm --no-deps \
  file_writer "cat /uploads/report.txt"
~~~

Expect `after-backup`.

This is the minimal restore drill matching the lesson goals:

- Both DB and uploads from **the same backup set** restore into independent targets.
- Source DB/uploads **are not overwritten**.
- The older snapshot does not contain changes made after the backup timestamp.
- The backup job does not require the source database's admin secret.
- The restore operator uses separate credentials for the restored database.

**Limitation:** The lab has no application logic linking `orders` to file paths, so the test has not verified real cross-asset referential integrity. In production, verify DB references ↔ files, file checksums, read permissions, extension/schema compatibility, authentication, and the application after restore.

### 5.12. Verify `backup_reader` Lacks `INSERT` Permission

Only on the lab database, you can run a statement designed to **be denied**, using the secret password without printing it:

~~~bash
docker compose --profile backup run --rm --no-deps \
  --entrypoint /bin/sh backup_db -ec \
  'export PGPASSWORD="$(cat /run/secrets/backup_reader_password)";
   psql -X -v ON_ERROR_STOP=1 -h db -U backup_reader -d labdb \
   -c "INSERT INTO lab.orders(note) VALUES ('\''not-allowed'\'');"'
~~~

Expect `permission denied for table orders`. A non-zero exit indicates the permission check succeeded; if the `INSERT` succeeds, stop and check grants, role membership, or which object was targeted.

Do not run failing-write tests against production data, and never pass admin credentials to a backup job just to “make verification easier.”

### 5.13. Properly Scoped Cleanup

Once results are collected:

~~~bash
docker compose --profile tools --profile backup \
  --profile restore down
~~~

`down` removes containers and networks while **preserving named volumes** `postgres_data`, `uploads_data`, `restore_pgdata`, and `restore_uploads_data` by default.

**Only when confirming everything is disposable lab data**, you may choose:

~~~bash
docker compose --profile tools --profile backup \
  --profile restore down --volumes
~~~

`down --volumes` can delete both source and restore data; do not use it to “reset” backups in real environments. `./backups` and `.private` files on the host **are not automatically deleted by this command**; they have **separate** lifecycles, retention, and credential cleanup.

## 6. Turning Local Backups into Production Policy

### 6.1. Scheduling and Preventing Overlap

Local Compose **has no built-in hourly backup scheduler**. Use cron, systemd timers, cloud schedulers, or a trusted pipeline invoking one-off jobs.

A **conceptual** systemd timer example:

~~~ini
[Unit]
Description=Schedule backup for Compose application

[Timer]
OnCalendar=*-*-* 02:00:00 UTC
Persistent=true
RandomizedDelaySec=10min

[Install]
WantedBy=timers.target
~~~

An associated service unit:

~~~ini
[Unit]
Description=Run one controlled Compose backup set
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
WorkingDirectory=/srv/approved-project
ExecStart=/usr/local/sbin/backup-stack-with-lock
~~~

**Do not copy or enable in production** without implementing a real wrapper script and permissions. The wrapper must:

1. Verify the right Docker context, project, Compose files, and source data.
2. Check source read permissions and acquire a lock preventing concurrent backup runs.
3. Construct a unique `BACKUP_SET` (UTC + run ID if needed).
4. Place the application into its consistency window or take a planned snapshot.
5. Run each job and verify exit codes, sizes, catalogs, and hashes.
6. Write an accurate manifest with start, finish, and consistency timestamps.
7. Upload artifacts to **off-host** storage and verify checksums/key policies at destination.
8. Only update `last_successful_backup` once **every required artifact** is present.
9. Release quiescing safely even if a job fails.
10. Emit alerts/metrics; do not treat scheduler exit status as restore proof.
11. Clean temporary staging after confirming off-host storage received and retained the copy.
12. Periodically run restore drills, not just `pg_restore --list`.

`Persistent=true` catches up missed runs when a host returns from downtime; it **does not** recover data lost alongside the host. Schedules must account for storage paths and failure domains, not just cron times.

### 6.2. Backup Chains and Retention

Sample retention for discussion:

| Copy Type | Example Retention | Purpose |
| --- | --- | --- |
| Hourly | 48 copies | Recover from recently detected errors |
| Daily | 14 days | Detect errors over multiple days |
| Weekly | 8 weeks | Multi-month history |
| Monthly | 12 months | Long-term policy requirements |
| Immutable/offline | Per threat model | Resist deletion/tampering by compromised accounts |

Real schedules vary widely. Never delete a base backup while incremental/WAL chains still depend on it. Retention must also honor **legal holds, data deletion policies, and encryption key lifecycles**.

**Do not grant `DELETE` across all copies to the daily upload account.** When pruning is needed, use a separate audited principal constrained by retention/immutability policies. Never run `docker volume prune` or `docker system prune` on a shared Docker Engine as an automated backup step.

### 6.3. Encryption, Checksums, and Signatures Are Not the Same

- **SHA-256:** detects file differences relative to a trusted checksum; does not stop an attacker who alters both file and checksum.
- **Encryption at rest:** protects backup contents if storage is accessed without authorization, depending on key policy.
- **TLS in transit:** protects archives during transport.
- **Signatures/authenticated manifests:** detect unauthorized modification if the signing key is protected independently.
- **Immutable/WORM storage:** restricts deletion/modification during retention if enforced by the platform.
- **Restore drills:** verify backups can actually recreate the system and data, not merely decompress.

A well-encrypted dump whose **key is lost** is unrecoverable. Conversely, a backup with only a checksum shared publicly still creates a personal data exposure risk.

### 6.4. Key and Secret Processes Do Not Belong in Plain Backup Zips

A release manifest can record:

~~~yaml
backup_set: "20261130T020000Z"
project: "orders-staging"
image_revision: "reviewed-digest"
config_revision: "reviewed-git-commit"
secret_reference: "vault/path/version-permitted-to-log"
backup_key_reference: "kms/key-alias"
plaintext_secret_values: false
restore_test_status: pending
~~~

Do not store plaintext passwords or private keys just to “make restores faster.” If restoring a database requires credentials, design a **recoverable secret vault and token-issuance permissions** separately. Specifically, changing `POSTGRES_PASSWORD_FILE` on the host does not automatically change role passwords inside an existing database; credential rotation requires a server-side step.

## 7. Runbook for Selecting a Recovery Point and Controlled Operations

During an incident:

1. **Classify:** application logic bug, dropped DB, lost files, ransomware, host disk failure, or bad deploy?
2. **Prevent further damage:** stop writes/traffic within the right scope as needed and preserve evidence; never run `down --volumes`.
3. **Identify backup set / consistency point:** locate the latest valid set prior to the incident meeting RPO.
4. **Verify artifacts and keys:** archives, hashes, off-host objects, decrypt permissions, and legal hold status.
5. **Verify scope:** DB/schemas, globals, files, configs, images, secrets, and external dependencies.
6. **Restore into a sandbox first** when permitted, avoiding overwriting source data or shared external volumes.
7. **Business verification:** row counts, file presence, DB refs ↔ uploads checks, checksums, permissions, HTTP/SQL smoke tests.
8. **Measure actual RTO** from incident start until users can work.
9. **Plan cutover:** DNS/gateway, application shutdown, connection pools, cache warming, migration compatibility.
10. **Record results and audit:** approver, operator, artifacts/versions, data loss bounds, rollback path.
11. **Keep the original** if still needed for investigation or until a policy-compliant replacement exists.
12. **Postmortem:** update schedules, scope, permissions, monitoring, and retention from the root cause.

### Actions Prohibited Without Authorization and a Plan

- Do not run `pg_restore --clean` against a production DB based on a guessed service name.
- Do not extract untrusted `tar.gz` archives into source volumes; archives can contain unsafe paths/symlinks.
- Do not modify PGDATA directly from another container.
- Do not copy production dumps onto unapproved laptops or dev CI.
- Do not decrypt entire backups and paste them into logs or tickets.
- Do not delete incremental bases or the sole restorable copy to reclaim disk space.
- Do not treat a validly formatted `.dump` file as proof that the system has been recovered.

## 8. Monitoring and Proof of Success

A strong backup pipeline exposes measurable signals:

| Signal | Question Answered |
| --- | --- |
| `last_restore_usable_backup_at` | When was the latest actually retrievable and restorable backup created? |
| `consistency_at` | What point in time does the backed-up data represent? |
| `archive_complete` | Are all required artifacts free of `.part` extensions and validly sized? |
| `checksum_verified` | Do source and off-host copies have matching checksums? |
| `off_host_verified` | Was the object successfully read from an independent failure domain? |
| `encrypted_and_key_available` | Can it be decrypted and is the key still valid? |
| `retention_lock` | Is the copy protected from premature deletion? |
| `restore_drill_result` | Did the restore and smoke tests pass? |
| `RTO_measurement` | Did the recovery time meet the target? |
| `backup_reader_privileges` | Does the backup account hold only scoped privileges? |
| `source_impact` | How much I/O or DB latency did the backup add? |

Example manifest — **purely illustrative, not actual lab output**:

~~~json
{
  "backup_set": "20261130T020000Z",
  "consistency_point": "application-writers-quiesced",
  "artifacts": [
    "labdb-lab-20261130T020000Z.dump",
    "uploads-20261130T020000Z.tar.gz"
  ],
  "checksum_verified": true,
  "off_host_verified": false,
  "restore_drill": "pending",
  "secret_values_in_archive": false
}
~~~

Do not flip `off_host_verified` to `true` when you only have `./backups` on the same host. Do not report `restore_drill: passed` merely because checksums matched. Every status must reflect executed actions and stored evidence.

## 9. Failure Matrix and Diagnostic Methods

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Only DB backed up; restore missing files | Scope excluded uploads | Inventory/back up volumes/object storage and verify consistency |
| `pg_dump` permission denied | Role lacks SELECT/USAGE/sequence or blocked by RLS | Grant narrow object privileges; avoid defaulting to SUPERUSER |
| Backup role can INSERT | Overly broad role/grants | Revoke privileges, audit role inheritance and backups |
| `pg_dump -n lab` missing objects | Scope limited to one schema | Expand scope/back up whole DB as appropriate; check globals |
| PGDATA `tar` archive fails to restore | Raw DB copied while writing | Use engine-aware backups or proper snapshot recovery |
| Two artifacts with same ID have drifted data | Writers stayed active | Quiesce/snapshot/versioned objects; establish real consistency point |
| Overlapping backup schedules | Job runs longer than cadence without lock | Locking, timeouts, and unique IDs; never overwrite |
| 0 B or `.part` backup file | Interrupted job or full disk | Exit checks, temp rename, alerts, controlled retries |
| SHA OK yet restore fails | Format/schema/version mismatch or incomplete archive | Restore drills, catalog/extension/roles audit |
| Host dump lost with disk | No off-host copy | Upload to separate failure domain; test fetch/decrypt |
| Backup operator can delete history | IAM failed to separate write/delete | Append-only/object lock and separate retention role |
| Cannot decrypt backup | Lost KMS key or permission | Key recovery, rotation runbook, periodic tests |
| Backup prints passwords | Debug `echo`/`set -x`/arguments | Use secrets, disable tracing, rotate leaked credentials |
| Wrong Docker context | CLI connected to different Engine | `docker context show`, project labels, approvals |
| Redis cache backed up while orders lost | Misclassified data sources | Prioritize systems of record and dependency mapping |
| Upload restore overwrites new content | Restored into source volume | Restore to new volume; controlled diff/cutover |
| Forgot external DB/storage | Looked only at `docker volume ls` | Inventory assets outside Compose |
| Backup finished but not off-host | Upload or encryption step failed | Report success only after off-host verification |
| `down -v` deleted source data | Confused cleanup with backup | Restore from managed copy; avoid destructive cleanup |
| Retention deleted base backup prematurely | Ignored incremental/WAL chain | Chain-aware retention, legal hold, and restore tests |
| Backup job uses Docker socket | Granted excessive daemon privileges | Orchestrate from trusted scheduler; never mount socket |
| Host secret file unreadable | Local file-backed secret UID/GID/mode | Inspect actual permissions; choose appropriate secret provider |
| DB role password changed in file but auth fails | Database role not rotated | Rotate in DB and synchronize client credentials |
| Slow backup impacting production | I/O, compression, snapshots, full scans | Stagger schedules, rate limits, performance metrics |
| Job succeeds yet RPO missed | Measured by schedule instead of restorable point | Track consistency timestamp and off-host status |
| Nobody authorized to restore | Over-segregated duties without on-call/runbook | Approve restore access, key recovery, and drills |
| Old backups still hold sensitive data | Missing retention/deletion policy | Legal review, data lifecycle, and secure erasure |

### Read-Only Investigation Commands

~~~bash
docker context show
docker compose config --quiet
docker compose ps --all
docker compose config --volumes
docker volume ls --filter "label=com.docker.compose.project=backup-scope-lab"
docker compose logs --timestamps --tail=50 db

# Check whether role has excessive privileges without printing passwords.
docker compose exec db psql -U lab_admin -d labdb -c \
  "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole
   FROM pg_roles WHERE rolname = 'backup_reader';"

# Inspect local artifacts; DO NOT cat dumps or secrets.
ls -lh backups/
~~~

In production, full `docker compose config` or `docker inspect` can print sensitive paths, env values, and mount metadata. Use filters and proper permissions; do not post raw output to public channels.

## 10. Checklist for Reviewing Timing, Scope, and Permissions

1. **Every data type has a clear owner and classification**: DB, uploads, cache, queues, configs, secrets.
2. **RPO/RTO are approved by accountable owners**, not chosen unilaterally by DevOps.
3. **Cadence and consistency points** match data change rates.
4. **Schedules measure up to off-host verified**, not just `pg_dump` exit 0.
5. **Timezones/UTC are explicit** in backup filenames, manifests, logs, and schedulers.
6. **Overlap is prevented** with locks, timeouts, unique backup IDs, retries, and alerts.
7. **Source asset inventory is complete**, including volumes, bind mounts, and external services.
8. **DB backups use engine-aware tools**, never tarring active PGDATA directly.
9. **Full/incremental/WAL/PITR** chosen based on RPO and actual recoverability.
10. **DB–uploads consistency** enforced via quiesce/snapshot or versioned design.
11. **Least-privilege backup reader**, verified on schemas, tables, and sequences.
12. **File backup jobs mount sources read-only**, unable to modify source files.
13. **Docker socket is never mounted** into backup containers.
14. **Backup writers cannot delete history** or alter retention.
15. **Restore operators hold separate target permissions**, not default production write access.
16. **Secrets have a separate lifecycle**, never stored plaintext in public archives/configs.
17. **Staging backup directories use restricted host permissions**, never `chmod 777`.
18. **Copies are moved off-host**, avoiding a shared host/disk failure domain.
19. **Encryption and key recovery exist**, without storing keys alongside plaintext data.
20. **Checksums/signatures and immutable/offline copies** are used where needed.
21. **Never mark success while `.part` files remain or catalog/hash checks are missing.**
22. **Retention tracks chains and legal holds**, never deleting an in-use base backup.
23. **Last-success monitoring and alerts** cover backup age, I/O, size, and upload failures.
24. **Restore drills target a separate environment**, comparing row counts, files, and metadata.
25. **Restore drills verify business functionality**, not only formats/checksums.
26. **Image/config/schema versions are recorded** to redeploy the matching stack version.
27. **Rollback/cutover plans exist** without accidentally overwriting source.
28. **Production restore test permissions require approval and auditing.**
29. **Never use `down --volumes` or `prune` in routine backup workflows.**
30. **Re-review backup scope whenever adding services, schemas, volumes, or external dependencies.**

## 11. Self-Check Questions

**Q1.** How do RPO and RTO differ?  
**Answer:** RPO is the acceptable age of recovered data; RTO is the maximum acceptable time to restore the service.

**Q2.** Why does a daily backup not automatically meet a 15-minute RPO?  
**Answer:** Gaps between backup points can span hours; you need incremental/log/PITR mechanisms or an appropriate cadence.

**Q3.** Does sharing a `BACKUP_SET` name create an atomic snapshot of DB and uploads?  
**Answer:** No. You must quiesce writers, take coordinated snapshots, or use an equivalent consistency mechanism.

**Q4.** Why is `pg_dump` better suited than tarring a running PGDATA?  
**Answer:** `pg_dump` uses a PostgreSQL-managed transaction snapshot, whereas raw file copies of live DB files are not automatically consistent.

**Q5.** Does `pg_dump --schema=lab` back up the entire cluster?  
**Answer:** No, only objects within that scope of a single database, excluding globals and other roles.

**Q6.** What happens if a DB backup holds upload paths but the files are missing?  
**Answer:** Restore can yield broken references; you must back up files and validate links.

**Q7.** Is a Docker named volume already an off-host backup?  
**Answer:** No. It is live storage sharing the same failure domain when using the local driver.

**Q8.** Does `backup_reader` need superuser?  
**Answer:** Not by default; prefer scoped CONNECT/USAGE/SELECT, evaluating exceptions for RLS or specific objects.

**Q9.** Why separate backup writer and delete/retention permissions?  
**Answer:** A compromised backup account cannot easily wipe or alter the entire copy history.

**Q10.** What does mounting uploads `:ro` block?  
**Answer:** It prevents the job from writing to the source mount; it does not stop it from altering a writable staging output.

**Q11.** Does SHA-256 prove an archive was not tampered with?  
**Answer:** Not if an attacker can alter both the archive and the checksum; authenticated manifests/immutability are required.

**Q12.** Why write `.part` and then `mv`?  
**Answer:** To avoid treating an incomplete, mid-write file as a finished artifact.

**Q13.** Is passing `pg_restore --list` enough to declare a backup restore-ready?  
**Answer:** No; you must test restoring and verify data/business workflows.

**Q14.** In the lab, the source DB has 2 rows after backup—how many rows does the old restore have?  
**Answer:** 1 row, because the backup was taken before the subsequent INSERT.

**Q15.** Why restore the DB into `restore_pgdata`?  
**Answer:** To avoid overwriting or corrupting data in the source `postgres_data`.

**Q16.** Why does `restore_files` not mount source uploads as its target?  
**Answer:** Restoring could overwrite newer files; use an isolated volume, verify, and cut over in a controlled manner.

**Q17.** What risk does `down --volumes` carry?  
**Answer:** It can delete both source and restore named volumes, including data that must be kept.

**Q18.** Is a file-backed Compose secret a KMS?  
**Answer:** No. You must protect host source files and manage keys/rotation via dedicated systems.

**Q19.** Why avoid passing passwords in command-line arguments?  
**Answer:** Process inspection, logs, and automation metadata can expose the value.

**Q20.** Can the lab's DB backup job execute `INSERT`?  
**Answer:** Not under the configured grants; an `INSERT` test as `backup_reader` is expected to fail with permission denied.

**Q21.** Why might a Redis cache not need backups?  
**Answer:** If it holds purely reconstructible cache; critical queues/sessions must be reclassified.

**Q22.** When a host loses a disk, how much does a backup folder on the same host help?  
**Answer:** Not reliably, because the backup shares the failure domain; an off-host copy is required.

**Q23.** Why should metadata record secret references rather than secret values?  
**Answer:** To avoid creating an archive/manifest that leaks credentials; vaults and rotation must stay separate.

**Q24.** Who should be allowed to restore into production?  
**Answer:** Approved restore operators with auditing and scoped target privileges—not every backup writer by default.

**Q25.** Is systemd timer `Persistent=true` enough to guarantee RPO?  
**Answer:** No; it catches up missed runs, but cannot recover lost data or un-uploaded copies.

**Q26.** Why must overlapping backup jobs be prevented?  
**Answer:** To prevent I/O contention, overwriting artifacts, inconsistent points, and misleading last-success states.

**Q27.** Can an encrypted backup be restored if the key is lost?  
**Answer:** No. Key recovery must be exercised during restore drills.

**Q28.** Is a successful SQL restore enough to consider the application recovered?  
**Answer:** No; you must verify uploads, ACLs, schemas, secrets, health, and business flows.

**Q29.** Why must job start time and consistency point be tracked separately?  
**Answer:** Backups can take a long time; data freshness reflects the snapshot time, not when the file finished writing.

**Q30.** Should production dumps be brought into dev CI for testing convenience?  
**Answer:** Not by default; dumps can contain sensitive data and require authorized environments or synthetic/anonymized data.

**Remember:** A reliable backup is an **artifact set with an explicit consistency point, sufficient scope to recover the business, segregated read/write/delete permissions, off-host storage, integrity/immutability, key recovery, and a verified restore drill**. Docker Compose helps run jobs wired to the right services and volumes, but it does not replace RPO/RTO design, IAM, scheduling, backup storage, or a recovery plan.

## References

- Docker Docs — [Use volumes in Compose](https://docs.docker.com/compose/how-tos/volumes/): named volumes, source ownership, and data lifecycles.
- Docker Docs — [Docker Engine volumes](https://docs.docker.com/engine/storage/volumes/): backing up, restoring, and migrating volumes.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-backed secrets and per-service grants.
- Docker Docs — [Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): separating one-off backup/restore jobs from the default stack.
- Docker Docs — [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): running one-off containers, `--rm`, and environment flags.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): impact of `--volumes` and default named volume preservation.
- PostgreSQL Docs — [`pg_dump`](https://www.postgresql.org/docs/current/app-pgdump.html): consistent logical dumps, custom format, privileges, and schema selection.
- PostgreSQL Docs — [`pg_restore`](https://www.postgresql.org/docs/current/app-pgrestore.html): catalog listing, restores, transactions, and error handling.
- PostgreSQL Docs — [`pg_dumpall`](https://www.postgresql.org/docs/current/app-pg-dumpall.html): cluster-wide backups and global objects.
- PostgreSQL Docs — [Continuous archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html): base backups, WAL, and point-in-time recovery.
- PostgreSQL Docs — [`GRANT`](https://www.postgresql.org/docs/current/sql-grant.html) and [`ALTER DEFAULT PRIVILEGES`](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html): least-privilege read access.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): initialization scripts, `POSTGRES_PASSWORD_FILE`, and PGDATA.
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF and durability.
