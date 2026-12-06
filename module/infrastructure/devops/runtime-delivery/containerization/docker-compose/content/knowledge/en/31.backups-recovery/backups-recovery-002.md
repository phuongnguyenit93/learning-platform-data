# Distinguishing File Backups from Consistent Database Backups in Docker Compose

When a multi-container application stores data in a Docker **named volume** or **bind mount**, the question “is it backed up?” is often answered with “we compressed `/data` into a `.tar.gz` file.” That answer can be **valid for static files**, but **insufficient** for an active database. PostgreSQL, MySQL, SQLite, Redis, and RabbitMQ have their own mechanisms for buffer management, transactions, write-ahead logs, checkpoints, and data formats. Copying files with `cp` or `tar` while the database is continuously writing can produce a set of files that **do not belong to the same consistent point in time**, even if the copy command exits successfully and the archive opens cleanly.

A trustworthy backup must satisfy at least two things: **it is created using a mechanism with guarantees matching the data type**, and **a test restore succeeds**. For a directory of images that have stopped changing, a file-level backup with `tar` can meet the goal. For PostgreSQL accepting transactions, you should use a **logical backup** such as `pg_dump`, a PostgreSQL-supported **physical backup** such as `pg_basebackup`, or a properly documented snapshot procedure coordinated with the database. The mere existence of a Docker volume does not provide transaction consistency, backup retention, or recoverability if the host fails.

This lesson belongs to the **Backups and Recovery** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We will distinguish consistency levels when backing up files versus databases; practice a Docker Compose stack with **PostgreSQL, a transaction-generating worker, and static file backup/restore tools**; and then use a second Compose project to **restore and verify data invariants**. These examples are for development/CI and drills—they do not replace the backup/restore documentation for the specific DB version and storage infrastructure you deploy in practice.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain the differences between a **byte copy of files**, a **filesystem snapshot**, a **crash-consistent backup**, and an **application/database-consistent backup**.
2. State why `docker compose down` preserves named volumes yet is **not a backup creation operation**.
3. Choose the right approach for **static files**, **changing upload files**, **PostgreSQL under active transactions**, and **data spanning multiple services**.
4. Know the strengths and limitations of `pg_dump`/`pg_restore`, `pg_dumpall`, `pg_basebackup`, and offline database backups.
5. Understand briefly how **MVCC, WAL, and checkpoints** work and why copying active PostgreSQL files can be inconsistent.
6. Create a logical PostgreSQL dump while a worker is writing transactions and understand the meaning of a **consistent snapshot**.
7. Restore a dump into a **new project/volume** instead of overwriting original data, then verify schema, row counts, and invariants.
8. Perform a file-level backup with `tar` when the file source **has no active writers**, restore to another volume, and verify.
9. Distinguish RPO, RTO, retention, checksum verification, encryption, off-host backups, and restore drills.
10. Build a runbook that avoids leaking credentials or accidentally deleting data with `down -v`, `volume prune`, or restore operations.

**Prerequisites:** Docker Engine/Docker Desktop running Linux containers, Docker Compose plugin v2, access to `postgres:16-alpine` and `alpine:3.20` images; a POSIX shell environment (Linux, macOS, or WSL) to execute the **binary** redirection examples accurately. No Dockerfile build or host Python installation is required. All data, passwords, and project names below are **synthetic and dedicated to the lab**.

## 2. First: “Backing Up a Directory” Can Mean Many Things

The following concepts are **not equivalent**:

| Type | What Is Usually Copied | Guarantees Logical Consistency of Active Writes? | Example |
| --- | --- | --- | --- |
| **Plain file copy** | Bytes read sequentially from files | **No**, if the application continues modifying files | `cp -a`, `tar -czf` run while a writer is active |
| **Filesystem snapshot** | Filesystem/block state at a point per backend | Can give a **crash-consistent** point, not automatically application-consistent | Volume/storage snapshot via driver |
| **Cold/offline backup** | DB files after a **clean DB stop** | Can be consistent if copying full data, WAL/tablespaces, and following DB procedures | Copying data directory after clean shutdown per DB docs |
| **Logical database backup** | Schema and data exported by DB over SQL/snapshot protocol | **Yes within the tool's snapshot scope**, but does not cover external services | PostgreSQL `pg_dump -Fc` |
| **Online physical database backup** | Data files and WAL via DB-supported protocol | **Yes when following the tool and recovery process** | PostgreSQL `pg_basebackup -X stream` |
| **Coordinated multi-source application-consistent backup** | DB and files/objects/queues at one business point | Only if consistency points are designed and coordinated properly | Quiesce writers, outbox/checkpoint, coordinated snapshot/backup |

**File backup** is not inherently “wrong”: it fits static files, configuration directories, finished artifacts, investigative logs, or files when the application has been stopped properly. What is wrong is **inferring from “copy finished” that “the database can recover transactions accurately.”**

### 2.1. Example of Two Files Modified Non-Atomically

Suppose a service writes two files representing a single version together:

```text
/data/order.json       => version=17
/data/order-index.json => version=17
```

When preparing version 18, it writes `order.json` first and `order-index.json` second. A `tar` process running between the two steps may capture:

```text
order.json       => version=18
order-index.json => version=17
```

The `.tar.gz` archive still extracts cleanly, but **the two files no longer represent the same logical version**. Per-file checksums may be completely valid for each individual file yet still fail to prove *cross-file consistency*.

### 2.2. A Snapshot Is Not an SQL Transaction

A filesystem snapshot “at the same point in time” is generally understood as an image resembling a sudden **power loss** at that moment: what remains in application memory buffers may not have been flushed to disk; write ordering and data spanning multiple volumes must be evaluated separately.

- **Crash-consistent:** storage state equivalent to an abrupt failure; the database may use WAL/recovery to restore if the snapshot is complete and satisfies DB assumptions.
- **Application-consistent:** the application/database is coordinated so data is flushed and required business invariants are preserved under the backup contract.
- **Transactionally consistent:** reads against the DB snapshot observe a valid set of committed transactions at a logical point, with no “half transactions.”

**You should not claim every filesystem snapshot is corrupt**; many DBs can recover cleanly from a proper crash-consistent snapshot using WAL. However, you **must not assume** a snapshot of an arbitrary volume, or a sequential file copy, includes all data and WAL needed to restore.

## 3. Why a Running Database Differs from a Static File Directory

### 3.1. A Transaction Is Not Written as a Single File

An application transfers funds between two accounts:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE name = 'A';
UPDATE accounts SET balance = balance + 100 WHERE name = 'B';
COMMIT;
```

The business condition is that **the total balance does not change**. Before the transaction commits, a normal client using an appropriate DB snapshot will never see “subtracted from A without adding to B” as a completed transaction.

However, when reading **storage files directly** while the database is updating pages, indexes, and WAL, `tar` has no awareness of transaction boundaries. It might start copying one file at t₁, copy another at t₂, and miss new WAL segments needed for recovery.

### 3.2. Roles of MVCC, WAL, and Checkpoints in PostgreSQL

- **MVCC (Multi-Version Concurrency Control):** allows queries to see row versions appropriate for their snapshot/transaction during concurrent updates.
- **WAL (Write-Ahead Log):** records information needed to recover database state per PostgreSQL's protocol; writing data pages and committing is not simply “one file per transaction.”
- **Checkpoint:** a coordination point where dirty pages and recovery progress align; do not assume “after running CHECKPOINT, you can hot-copy PGDATA with tar.”
- **pg_dump:** connects over the DB protocol and takes a **consistent snapshot of a single database** while other transactions can continue committing.

**An important takeaway:** you do not need to stop all writers to use `pg_dump` for a logical backup within PostgreSQL's supported scope. That is a major difference from arbitrarily running `cp /var/lib/postgresql/data/...`.

### 3.3. Do Not Copy Live PGDATA and Call It a “Standard Backup”

Example — **DO NOT RUN while PostgreSQL is still running**:

```bash
# ANTI-PATTERN: do not use to back up a database accepting writes.
# docker compose cp db:/var/lib/postgresql/data ./backup-pgdata
# tar -czf pgdata.tar.gz /path/to/live/postgresql/data
```

Even if the container reports `healthy`, that does not guarantee the files being copied form a recoverable state.

A **cold physical copy** can be designed once PostgreSQL has shut down cleanly and includes all required components (data directory, WAL, tablespaces outside the root directory, permissions/metadata, and matching configuration). You must verify **compatible PostgreSQL versions**, restore to an empty target, and read the DB documentation first. A cold copy **differs** from running `tar` while the database is writing.

### 3.4. “Stop Container” and “Consistent Backup” Are Not the Same Sentence

`docker compose stop db` sends the configured stop signal to PostgreSQL. If the database receives the signal, completes shutdown cleanly, and is **truly stopped**, a cold copy may be an option. However, if the timeout expires and the process is killed, power is lost, or tablespaces exist outside the copied volume, you must re-evaluate the copy's consistency.

For production databases, prefer **native tools** or vendor-supported physical backup/snapshot procedures rather than assuming “container stopped” is always sufficient.

## 4. Common Data Types in a Compose Stack

```mermaid
flowchart LR
    U["User"] --> A["API"]
    A --> DB[("PostgreSQL\nsource of truth")]
    A --> FS[("File uploads\nnamed volume")]
    A --> C[("Redis cache")]
    A --> Q[["RabbitMQ queue"]]
    Q --> W["Worker"]
    W --> DB
```

| Data Source | Should Data Be Preserved? | Backup Approach to Evaluate | Common Traps |
| --- | --- | --- | --- |
| **Static assets from image** | Reconstructible from image/repository | Source control, image digest, artifact store | Backing up the volume does not replace source/build |
| **File uploads** | Usually **yes** | Coordinated file backup/snapshot with versioning; consider object storage | DB stores metadata at a different time than files |
| **PostgreSQL** | **Yes** | `pg_dump`, `pg_basebackup`, PITR, coordinated snapshots | Tarring live PGDATA or missing WAL/tablespaces |
| **Reconstructible Redis cache** | Cache data may **not need** backup | Rebuild from DB, depending on SLA | Confusing cache with source of truth |
| **Redis as primary data store** | **Yes** | RDB/AOF/replication and backup per Redis docs | Copying AOF/RDB files mid-write improperly |
| **RabbitMQ** | Depends on message durability and requirements | Backup/replication/quorum/definitions per RabbitMQ | Exporting definitions alone **does not** retain all messages |
| **Application config/secrets** | Must be recoverable | Git for non-sensitive config; secret manager/encrypted backup for secrets | Storing plaintext secrets in public artifacts |
| **Logs/metrics** | Per retention and audit policy | Separate log collector/backup as needed | Keeping logs without the DB cannot restore business state |

**Rule:** maintain a **catalog of data sources** before writing backup commands. One service may own multiple data types with different RPO/RTO requirements.

## 5. Choosing PostgreSQL Backup Tools by Purpose

| Method | Backup Type | Can Back Up Online During Writes? | Strengths | Main Limitations |
| --- | --- | --- | --- | --- |
| `pg_dump -Fc` | Logical, **single database** | **Yes** | Consistent snapshot; flexible restore, selective objects, limited cross-version portability | Does not back up globals/roles/cluster-wide config; large restores can be slow; not PITR |
| `pg_dumpall` | Logical cluster-wide across databases/globals | Yes, but **not automatically a single atomic snapshot across all databases** | Useful for roles, tablespaces, databases | Full logical dumps can be huge; must evaluate cross-DB consistency |
| `pg_basebackup` | Physical online backup of PostgreSQL cluster | **Yes**, when configured properly | Creates base backup suitable for recovery; optionally streams WAL | Version constraints, replication privileges, storage/retention; base backup alone is not a PITR system |
| Coordinated storage snapshot | Physical/block-level | **Possibly**, per DB/storage procedure | Fast at infra layer, useful for large volumes | Requires syncing WAL/data/tablespaces; backend-specific; must verify restore |
| Full cold copy of PGDATA | Physical offline | **No**; requires clean DB stop | Conceptually simple after clean shutdown | Requires downtime; tricky with tablespaces, permissions, versions; no default PITR |
| Uncoordinated `tar`/`cp` while DB writes | Uncoordinated file copy | Command runs, but **no consistent backup guarantee** | Should not be considered a DB backup method | Can produce unrestorable files |

### 5.1. `pg_dump` Takes a Consistent Snapshot Without “Freezing the Whole System”

`pg_dump` uses MVCC to take a consistent snapshot of **the dumped database**. This ensures committed data valid at the snapshot appears in the backup without mixing in uncommitted transactions.

However:

- Changes **committed after the snapshot point** will not be in the dump, even if the app adds thousands more rows before `pg_dump` finishes. This is **expected behavior**.
- `pg_dump` does not back up cluster **roles/globals**, credentials in external systems, uploaded files, Redis/queues, or image versions.
- Concurrent schema/DDL changes can cause locking conflicts or fail the dump; plan appropriate migration/backup windows.
- A single DB dump does not provide **point-in-time recovery (PITR)** to arbitrary timestamps.
- Dumps can contain personal data and business secrets; protect them like the primary data.

### 5.2. `pg_basebackup` and WAL for Physical Recovery

An **illustrative conceptual example, NOT runnable from the lab without configuring a replication user and `pg_hba`**:

```bash
pg_basebackup \
  -h db \
  -U replication_user \
  -D /secure-backups/base \
  -F p \
  -X stream \
  -P
```

The PostgreSQL tool backs up the physical cluster over its supported protocol, and with `-X stream` can include the required WAL accordingly. Real operations also require:

- A replication role and proper authentication method.
- Sufficient read/write permissions at the backup destination, storage capacity, bandwidth, and WAL configuration.
- Integrity of WAL archiving/retention and backup start/stop points.
- Compatible versions on restore.
- Recovery drills on a **separate** cluster.

If you need **PITR**, you must have a **base backup + WAL archiving/retention + recovery configuration**. Never promise “nightly `pg_dump` backups can recover to the exact second.”

### 5.3. Roles and Metadata Outside a Single Database

With `pg_dump -Fc -d appdb`, application data lives in the archive. However, **role definitions** and certain cluster globals sit outside that scope.

A complete workflow may back up globals separately:

```bash
# Illustration on a cluster with sufficient privileges.
docker compose exec -T db pg_dumpall -U lab --globals-only \
  > backups/globals.sql
```

This file may contain **role metadata and password hashes**; it must be encrypted, access-controlled, and handled per policy. When restoring into a new cluster, plan the creation order of roles, extensions, tablespaces, and ownership. The lab below uses `--no-owner --no-acl` to simplify restoring into a test user; it **does not fully represent production permissions**.

## 6. Safety Rules Before Starting the Lab

The lab will include:

- A PostgreSQL 16 `db` with **named volume `pg-data`**.
- A `writer` service connecting to the same PostgreSQL over **TCP/service DNS**, running balance transfer transactions and writing events; it does **not** mount PGDATA.
- A named volume `assets-data` containing static files to practice file backups with `tar`.
- A named volume `assets-restored` to test extracting **into a different target**.
- A host directory `./backups` holding the file archive and logical DB dump.
- **A second Compose project** for PostgreSQL restore validation.

**Do not** read or copy `/var/lib/postgresql/data` directly while the DB is running. Do not use real company backup files or production credentials. Only run `down -v` cleanup on **test projects explicitly authorized for deletion**.

### 6.1. File Structure

```text
backup-consistency-lab/
├── compose.yaml
├── .gitignore
├── secrets/
│   └── db_password.txt
└── backups/
    ├── assets.tar.gz        # created later
    └── labdb.dump           # created later
```

Create directories and dummy secret. Example on a **POSIX shell**:

```bash
mkdir -p secrets backups
printf 'backup-lab-password-not-real\n' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Create `.gitignore`:

```gitignore
secrets/
backups/
.env
__pycache__/
```

**Note:** `.gitignore` only prevents committing untracked files. If a real secret or backup was already committed or published, you must revoke/rotate credentials, address Git history/ACLs, and assess data exposure.

## 7. Complete `compose.yaml` for the Lab

Create `compose.yaml`:

```yaml
name: backup-consistency-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: lab
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg-data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 10s
    stop_grace_period: 30s

  writer:
    image: postgres:16-alpine
    profiles: ["load"]
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    secrets:
      - db_password
    environment:
      PGHOST: db
      PGDATABASE: labdb
      PGUSER: lab
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        i=0
        while [ "$$i" -lt 60 ]; do
          psql -v ON_ERROR_STOP=1 -c "
            BEGIN;
            UPDATE accounts SET balance = balance - 1 WHERE name = 'A';
            UPDATE accounts SET balance = balance + 1 WHERE name = 'B';
            INSERT INTO events (note) VALUES ('transfer');
            COMMIT;
          " > /dev/null
          i=$$((i + 1))
          sleep 0.25
        done
        echo "writer-completed: 60 committed transfers"

  files-seed:
    image: alpine:3.20
    profiles: ["files"]
    volumes:
      - assets-data:/data
    command:
      - sh
      - -ec
      - |
        mkdir -p /data/public
        printf 'release-v1\n' > /data/public/version.txt
        printf 'immutable-asset\n' > /data/public/banner.txt
        echo "file-seed: PASS"

  files-backup:
    image: alpine:3.20
    profiles: ["files"]
    volumes:
      - assets-data:/source:ro
      - ./backups:/backup
    command:
      - sh
      - -ec
      - |
        tar -C /source -czf /backup/assets.tar.gz .
        tar -tzf /backup/assets.tar.gz
        echo "file-backup: PASS"

  files-restore:
    image: alpine:3.20
    profiles: ["files"]
    volumes:
      - assets-restored:/target
      - ./backups:/backup:ro
    command:
      - sh
      - -ec
      - |
        tar -C /target -xzf /backup/assets.tar.gz
        test "$(cat /target/public/version.txt)" = "release-v1"
        echo "file-restore: PASS"

networks:
  backend:
    internal: true

volumes:
  pg-data:
  assets-data:
  assets-restored:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 7.1. Reading the Services and Volumes

| Component | Role | What to Remember |
| --- | --- | --- |
| `db` | PostgreSQL holding business database | Only one PostgreSQL server owns PGDATA |
| `pg-data` | Named volume for PostgreSQL | Not a backup; not automatically replicated off-host |
| `writer` | Transaction client over `db:5432` | Does not mount PGDATA directly |
| `files-seed` | Writes **sample static files** into `assets-data` | Runs and exits before backup |
| `files-backup` | Mounts `assets-data` read-only and tars to host | Valid when **no writer** is modifying source files |
| `files-restore` | Extracts into a **different named volume** | Verifies file archive independently |
| `backend.internal` | Internal connectivity between `db` and `writer` | Does not replace auth or Docker Engine trust boundaries |
| `secrets.db_password` | Mounts secret file for DB and writer | Original file stays on host; does not auto-rotate |
| `load`/`files` profiles | Keeps one-off jobs out of default startup | Invoke via `run --rm` or enable profile explicitly |

Archive files in `./backups` are written to the **lab host**, not automatically off-host backups. On real systems, transfer them to independent storage with restricted permissions and a retention schedule.

### 7.2. Why Use `$$` in Shell Scripts Inside Compose?

In `compose.yaml`, Compose evaluates variable interpolation before containers run. For example:

```yaml
export PGPASSWORD="$$(cat /run/secrets/db_password)"
i=$$((i + 1))
```

`$$` in Compose YAML produces a **single `$`** passed literally to the shell **inside the container**, ensuring `$()` and `$((...))` evaluate when `writer` runs rather than being interpolated on the host by Compose.

In regular shell scripts **not processed by Compose interpolation**, use a single `$`. Do not mechanically copy `$$` syntax into host shell scripts.

### 7.3. Security Limits of Lab Secret Files

The writer reads the secret file and exports the password into `PGPASSWORD` of the running process. That is a **convenience for a lab using a dummy password**, not an ideal production secret management model: process environments and logs/debug tools carry exposure risks. In real deployments, consider libpq password files, secret managers, least privilege, and rotation policies.

## 8. Part A — Back Up Static Files with `tar` and Restore to Another Volume

### 8.1. Preflight

From inside the `backup-consistency-lab` directory, run:

```bash
docker compose version
docker compose config --quiet
```

If Compose cannot reach the Docker Engine, fix runtime/permissions first. If `config --quiet` reports missing `secrets/db_password.txt` or directories, create them in the right location; do not use `down -v` to mask errors.

### 8.2. Initialize Assets, Back Up, and Restore

Run **in order**:

```bash
docker compose run --rm files-seed
docker compose run --rm files-backup
docker compose run --rm files-restore
```

Expected output:

```text
file-seed: PASS
./
./public/
./public/version.txt
./public/banner.txt
file-backup: PASS
file-restore: PASS
```

The order/formatting of `tar -tzf` lines may vary. What to confirm:

1. `files-seed` finished and no writers are modifying the files.
2. `files-backup` created `backups/assets.tar.gz` from a read-only source mount.
3. `files-restore` read the archive and extracted into `assets-restored`, **distinct** from `assets-data`.
4. The restored `version.txt` matches `release-v1`.

**This is a sound file-level backup** because we know the file data **stabilized before copying**, not because `tar` understands application consistency.

### 8.3. What `tar` Does Not Guarantee

- If `files-seed` runs again or another writer modifies `assets-data` during `tar`, cross-file consistency is **not automatically guaranteed**.
- `:ro` only prevents **the backup container** from writing to the source; another container with an RW mount can still modify it.
- A `tar` archive may need extra options to preserve owners, permissions, symlinks, xattrs/ACLs depending on the OS and `tar` version; do not assume all special metadata is preserved by default.
- Extracting into a **non-empty** volume can leave stale files not present in the backup. This lab expects a fresh target.
- The backup file sits on the same host machine as the source; if the host fails, both can be lost.

**If data consists of continuously changing upload files**, design writer quiescing, versioning/immutable object keys, proper snapshots, or coordination with DB metadata. Do not apply “tar continuously and hope” to critical data sources.

## 9. Part B — Generate Transactions in PostgreSQL and Perform a Logical Backup

### 9.1. Start the Database

Run:

```bash
docker compose up -d --wait db
docker compose ps
```

Expect `db` running and reporting `healthy`. If your Compose CLI does not yet support `--wait`, use `up -d db` and monitor `ps`/health/logs. `pg_isready` only proves PostgreSQL is ready to accept connections per its probe; it **does not prove the schema has been created**.

### 9.2. Create Schema and Initial Data

From a **POSIX shell**, pipe SQL via STDIN into the database container:

```bash
docker compose exec -T db psql -U lab -d labdb -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE accounts (
    name TEXT PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (name, balance)
VALUES ('A', 1000), ('B', 1000);

CREATE TABLE events (
    id BIGSERIAL PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
SQL
```

**Run this block only once on a fresh database.** If you already ran it, `CREATE TABLE accounts` will report a duplicate error; do not use `down -v` as a “quick fix” when there is data you want to keep.

Verify:

```bash
docker compose exec db psql -U lab -d labdb \
  -c "SELECT name, balance FROM accounts ORDER BY name;"

docker compose exec db psql -U lab -d labdb \
  -c "SELECT sum(balance) AS total_balance FROM accounts;"
```

Expected initial state:

```text
A = 1000, B = 1000
total_balance = 2000
```

The total balance is a useful **invariant** to verify after restore; comparing file sizes alone cannot prove transactional correctness.

### 9.3. Have the Writer Execute 60 Background Transactions

```bash
docker compose --profile load up -d writer
docker compose --profile load ps -a
docker compose --profile load logs --tail=20 writer
```

The worker executes 60 transactions; each transaction:

1. Subtracts 1 from account A.
2. Adds 1 to account B.
3. Inserts an event.
4. Commits.
5. Sleeps briefly and repeats.

Because all three statements are inside one transaction, **the database maintains the `total_balance = 2000` invariant** across committed states. The worker finishes after a short time; `ps -a` may show `Exited (0)` once completed.

**Timing note:** this exercise does not require `pg_dump` to begin on an exact transaction. If the worker already finished before the dump, the snapshot is still consistent, though you will not observe live concurrency. To test under load, start the dump immediately after `up -d writer` or run against a fresh disposable project / longer writer loop.

### 9.4. Create a Consistent Dump While the Writer May Still Be Writing

Run a **binary-safe command on a POSIX shell**, writing to a temporary file and renaming once the dump succeeds:

```bash
set -e

docker compose exec -T db \
  pg_dump -U lab -d labdb --format=custom \
  > backups/labdb.dump.partial

test -s backups/labdb.dump.partial
mv backups/labdb.dump.partial backups/labdb.dump
```

**Why is this the right database backup mechanism?**

- `pg_dump` queries PostgreSQL over the DB protocol and takes a consistent logical snapshot.
- `-Fc` (custom format) works with `pg_restore` and supports selective object restoration.
- `docker compose exec -T` **disables pseudo-TTY**: binary output is not formatted or corrupted by a TTY.
- Redirection `> backups/labdb.dump.partial` writes bytes to a file **on the host**, not inside the PGDATA volume.
- `test -s` only checks that the file is non-empty. **It does not prove restorability**; the next section verifies that.
- `mv` after success prevents leaving a partial failed dump under the official `labdb.dump` name.

**Windows:** Windows PowerShell 5.1 is not suitable for redirecting a binary stream from a native command to a file by default because it risks altering bytes. Use WSL/Linux/a verified byte-safe terminal, or a separately tested backup workflow. PowerShell 7 has varying redirection behavior across versions; do not assume all versions are binary-safe.

### 9.5. Inspect the Archive Structure

```bash
docker compose exec -T db pg_restore --list \
  < backups/labdb.dump
```

The listing should contain objects corresponding to `accounts` and `events` (and related metadata). Listing the TOC detects unreadable file formats, but **does not prove the schema/data can restore and run the application**.

To check whether the worker has completed and inspect current source data:

```bash
docker compose --profile load ps -a
docker compose --profile load logs --tail=30 writer

docker compose exec db psql -U lab -d labdb \
  -c "SELECT sum(balance) AS total_balance FROM accounts;"

docker compose exec db psql -U lab -d labdb \
  -c "SELECT count(*) AS event_count FROM events;"
```

After all 60 successful transactions, expected source data:

```text
A = 940, B = 1060, total_balance = 2000
event_count = 60
```

If the dump was taken while the writer was still running, the backup may contain **fewer than 60 events**. That is **correct and expected**: the snapshot was locked in before the worker finished. Do not treat a row-count difference between the dump and the source DB **a few seconds later** as evidence of a broken dump.

## 10. Part C — Restore into a Completely Different Compose Project

**This is the most important step in the lab.** Instead of overwriting the original database, we create project `backup-restore-check` from **the same `compose.yaml`** using a **different project name**. The new project's named volume `pg-data` is created separately by Compose; the source DB in the default project remains untouched.

### 10.1. Create an Empty Target Database

```bash
docker compose -p backup-restore-check config --quiet
docker compose -p backup-restore-check up -d --wait db
docker compose -p backup-restore-check ps
```

Expect the target PostgreSQL to be healthy. `compose.yaml` does not map `ports` for `db`, so **two PostgreSQL containers** can listen on **internal port 5432** on two separate project networks with no host port conflict.

**Do not confuse the two databases:** to operate on source, use `docker compose ...` (project `backup-consistency-lab`); to operate on target, always pass `docker compose -p backup-restore-check ...`. Changing the project name between restore and cleanup can delete the wrong volume or leave behind data requiring cleanup.

### 10.2. Restore the Custom-Format Dump

On a POSIX shell:

```bash
docker compose -p backup-restore-check exec -T db \
  pg_restore -U lab -d labdb \
  --no-owner --no-acl --exit-on-error \
  < backups/labdb.dump
```

Explanation:

- `pg_restore` reads the binary archive from **STDIN** and executes statements to create the schema and load data into the target database.
- `--no-owner --no-acl` simplifies permissions when restoring into a test cluster; it does **not** reproduce full production roles/permissions.
- `--exit-on-error` catches issues immediately instead of ignoring SQL errors.
- **The target must be a new/empty database in the lab.** Re-running the command when the schema already exists can error on duplicate objects; do not habitually add `--clean` in production.

Do not run this command against the source project unless you intentionally designed a restore scenario with verified backups and clear ownership. **Backup/restore practice must never destroy source data.**

### 10.3. Verify Logic and Invariants After Restore

```bash
docker compose -p backup-restore-check exec db \
  psql -U lab -d labdb \
  -c "SELECT name, balance FROM accounts ORDER BY name;"

docker compose -p backup-restore-check exec db \
  psql -U lab -d labdb \
  -c "SELECT sum(balance) AS total_balance FROM accounts;"

docker compose -p backup-restore-check exec db \
  psql -U lab -d labdb \
  -c "SELECT count(*) AS event_count FROM events;"
```

**Expected results:**

1. Both `accounts` and `events` tables exist.
2. Both accounts exist with non-negative balances.
3. **`sum(balance) = 2000`**, even if the dump started mid-transfer.
4. The restored event count reflects **a valid snapshot point**, possibly fewer than the final count on source.
5. Necessary IDs/keys, constraints, and sequences exist; in this lab, `events.id` is `BIGSERIAL`.

Checking invariants is far better evidence than `ls -lh backups/labdb.dump`. In real systems, also check **foreign keys, unique constraints, row counts across key tables, application smoke tests, and permissions**.

### 10.4. Clean Up the Restore-Test Project Without Touching Source

Only after verifying **project `backup-restore-check` is a disposable environment**:

```bash
docker compose -p backup-restore-check down -v
```

This deletes named volumes belonging to **the verification project**. It is **not** a general cleanup command for the source project; specifically, do not copy/paste it without `-p backup-restore-check`.

To stop the source while **preserving data and backup files**:

```bash
docker compose --profile load --profile files down
```

If after finishing the lab you want to remove **all dummy data of the source project**, do so only once you know the exact project, authorized volumes, and that archives have been moved to your desired storage:

```bash
# WARNING: can delete source pg-data, assets-data, assets-restored.
# Use only for dummy data in the lab project.
docker compose --profile load --profile files down -v
```

**Do not confuse `down -v` with backing up:** that command can **delete data**; it does not create a backup.

## 11. Scope of Guarantees and Limitations to Recognize

### 11.1. Why Passing the Invariant After Restore Still Does Not Guarantee Everything

In the lab, the `sum(balance)=2000` invariant proves partial transactional consistency. However, it **does not prove**:

- Every table, extension, role, tablespace, or upload file was backed up.
- The full recovery procedure under a total host outage meets RTO.
- The target contains transactions committed after the dump started.
- Production permissions, firewall/TLS, credential rotation, or application connectivity work.
- An external Redis/RabbitMQ instance has a snapshot matching the DB timestamp.

**Evaluate backups against the full set of requirements**, not a single successful SQL query.

### 11.2. Why a File Backup Can Be Fast While Restore Is Slow

A file copy or storage snapshot may parse less data than a logical dump. However, **RTO** depends on:

- Data size and backup download bandwidth.
- Decryption/decompression speed and disk write/IOPS.
- Volume of WAL to replay.
- Time to rebuild indexes/constraints during logical restore.
- Provisioning OS/Engine and pulling the exact image version.
- DNS, secrets, access permissions, migrations, and application verification.

The fastest backup to create is not necessarily the **fastest service recovery**. Measure via restore drills, not single-archive creation time.

### 11.3. “DB Online” and “Backup Does Not Slow Down the App” Are Two Different Things

`pg_dump` can run while the application continues writing, yet it still consumes CPU, disk I/O, bandwidth, locks, and database resources. A long or heavy dump can impact latency, retention of old row versions, and maintenance behavior. Choose windows, throttle load, and monitor impact in real systems.

## 12. Multiple Data Sources: Consistency Beyond a Single PostgreSQL

Suppose a job consists of:

1. API receives a file and saves it to named volume `uploads`.
2. API writes file metadata to PostgreSQL.
3. API publishes a message to RabbitMQ for a worker to process.

A PostgreSQL `pg_dump` is consistent **within the database**, yet a file copy of `uploads` at a different time plus a RabbitMQ definitions export does not produce a **consistent snapshot of the whole application**.

```mermaid
sequenceDiagram
    participant A as API
    participant F as Upload volume
    participant D as PostgreSQL
    participant Q as RabbitMQ
    A->>F: Write file X
    A->>D: INSERT metadata X
    Note over F,D: File and DB backups may reflect different timestamps
    A->>Q: Publish job X
```

Failure states you may encounter after restore:

- DB has a row pointing to file X, but file X is not yet in the backup.
- File X is in the backup, but DB metadata had not committed at the snapshot point.
- DB marks job `queued`, but the message does not exist in the restored broker.
- Worker already processed the message before the failure, then receives it again after restore → requires **idempotency**.

### 12.1. Approaches to Coordinate Application-Consistent Backups

Depending on RPO/RTO, organizations can:

1. **Quiesce the write path:** pause creation/modification of related data and wait for in-flight transactions to finish.
2. **Establish a logical checkpoint:** transaction ID, application checkpoint, message offset, or equivalent.
3. **Coordinated backup:** DB snapshot and file/object metadata following the same designed workflow.
4. **Ensure external data can be reconciled:** immutable object keys, versioning, transactional outbox, or event logs.
5. **Resume writers** and monitor errors after the freeze window.
6. **Test-restore the entire system**, not just the DB alone.
7. Record timestamp, scope, backup ID, image/schema version, and any excluded data.

No single `docker compose pause` or `docker compose stop` command automatically creates distributed transactions across arbitrary services. Design quiescing/checkpointing around **application semantics**.

### 12.2. Distinguishing Cache from Source of Truth

If Redis only caches data recomputable from PostgreSQL, you can usually **start with an empty cache** after restore. But if Redis holds critical state (sessions, queues, rate limits, counters not stored elsewhere), an appropriate persistence/backup strategy is required.

Similarly, a **RabbitMQ definitions export** only saves broker configuration/resources; do not treat it as a complete backup of all messages. RabbitMQ backup mechanisms require reading the docs for your version and queue types and planning message durability, replication, and replay.

## 13. RPO, RTO, and Backup Schedules: Design Backwards from Targets to Tools

- **RPO (Recovery Point Objective):** the amount of data measured in **time** acceptable to lose on restore.
- **RTO (Recovery Time Objective):** the maximum target time for the service to resume operation after an incident.
- **Retention:** how long each backup point is kept; not synonymous with RPO.
- **Recovery verification:** how to prove restored data/applications meet targets.

Illustrative examples, **not universal SLAs**:

| Need | Options to Consider | Verification Question |
| --- | --- | --- |
| Demo data easily recreated | Optional file backup or none | What loss is acceptable? Who recreates it? |
| Internal tool needing last-night restore | Periodic logical dump + off-host storage | Is data loss since the last dump acceptable? |
| Transactional DB needing low RPO | Physical base backup + WAL archiving/PITR or managed DB | Have you tested recovering to a specified timestamp? |
| Many upload files with DB metadata | Quiesce/versioning and coordinated DB–file backup | Are there orphaned rows or orphaned files after restore? |
| Recovery needed within minutes | HA/standby or managed service and DR workflow | How long do host provisioning, restore, and traffic cutover actually take? |

### 13.1. Why Daily Backups Do Not Guarantee a One-Hour RPO

If backup runs at 00:00, an incident hits at 23:59, and only the 00:00 copy exists, nearly a full day of data can be lost. **RPO must be grounded in backup/WAL schedules and tested data**, not a vague feeling that “we back up every day.”

### 13.2. 3-2-1 as a Design Guideline

You can treat **3-2-1** as a reference guideline: multiple copies, not all on the same medium/failure domain, and at least one location-independent copy. Tailor it to organizational policy, encryption, immutability, delete permissions, and retrievability when credentials or hosts are lost.

In Compose:

- A named volume is **not** an independent copy if it holds the primary data.
- `backups/labdb.dump` sitting on the **same host** is likewise not independent of host failure.
- Object storage in a different region/account or a protected backup vault may be more suitable when configured properly.
- Delete permissions of operational accounts should not allow wiping all backups unchecked if ransomware or accidental deletion is a significant risk.

## 14. Securing Backup Data and Secrets

Backups can contain **all sensitive data of the application**, sometimes even more sensitive because they span historical records and metadata broadly. You need:

- **Encryption at rest and in transit**, with separate key management per policy; never store encryption passwords in the same accessible location as archives.
- Least-privilege read/write/delete permissions. An account that writes backups should not automatically have permission to delete all versions.
- Audited retention and deletion; expired backups must be purged per data policy.
- Never upload DB dumps to public CI artifacts, tickets/chats, or repository folders.
- Never hardcode DB passwords in shell commands, Compose YAML, committed `env_file`s, or archive names.
- Never share raw `docker compose config`/`docker inspect` outputs containing sensitive details.
- Ensure restore targets have **segregated access**; never put production secrets on inadequately protected test environments.
- Maintain a **restore access** policy and log who retrieved/restored backups.

**Compose secrets do not self-backup or rotate:** if `secrets/db_password.txt` existed only on a failed host, you can lose the ability to connect even if you have the dump. Secret managers/backup vaults must be designed separately; restoring a DB in a new environment may also require creating appropriate credentials/roles rather than copying all old secrets blindly.

## 15. Verifying Backups: From “Have a File” to “Business Recoverable”

A stronger verification chain progresses through stages:

```mermaid
flowchart TD
    A["Backup job exits 0"] --> B["Archive exists, reasonable size"]
    B --> C["Verify checksum/TOC and save metadata"]
    C --> D["Restore into separate environment"]
    D --> E["Check schema, constraints, invariants"]
    E --> F["Run app smoke/integration tests"]
    F --> G["Measure actual RTO/RPO and file report"]
```

### 15.1. Evidence Matrix

| Evidence | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `tar`/`pg_dump` exits 0 | Tool detected no errors during that run | Archive will definitely restore |
| Backup file > 0 bytes | Some data was written | Data is complete or at the expected point |
| Checksum matches | Archive bytes unchanged since checksum was generated | Source data was consistent at backup time |
| `pg_restore --list` succeeds | TOC format is readable | Actual restore is error-free and app works |
| Restore into new DB succeeds | Schema/data loaded per test procedure | All business invariants/permissions are valid |
| SQL invariant + smoke pass | Tested flows operate | Every workflow, edge case, or DR target is met |
| Timed restore drill | Experimental RTO measurement exists | All incidents are guaranteed within RTO |

### 15.2. Checksums and Manifests

POSIX shells provide supporting tools, for example:

```bash
sha256sum backups/labdb.dump > backups/labdb.dump.sha256
sha256sum -c backups/labdb.dump.sha256
```

On macOS you can use `shasum -a 256` or an equivalent tool; some systems lack `sha256sum`. Keep a **manifest** with backup ID, timestamp, DB version, application schema version, image digest, tool results, checksum, storage location, retention, and restore drill outcomes.

**Checksums do not replace consistency checks.** They detect byte modifications to an archive, not whether files were captured from a valid transactional snapshot.

### 15.3. What to Test in a Production Restore Drill

1. Are the new host, Docker Engine/Compose, and networks provisioned properly?
2. Are backups and decryption keys retrievable when the old host is gone?
3. Are PostgreSQL versions, extensions, tablespaces, and encodings compatible?
4. Does the restore include all roles, privileges, schemas, sequences, and constraints?
5. Does related data outside the DB (uploads, Redis/RabbitMQ state) align?
6. Do the API and dependent services connect and pass smoke/integration tests?
7. Do user requests succeed through the new DNS/TLS/ingress?
8. What was the total time and the timestamp of the latest recovered data?
9. Who verifies correctness and authorizes traffic cutover?
10. Are audits, reports, and remediation tracked for any missed RTO/RPO points?

A database-only restore check has clear value, yet **cannot be called a full application recovery**.

## 16. Troubleshooting: Common Compose Backup/Restore Errors

| Symptom | Common Cause | Correct Remediation |
| --- | --- | --- |
| `docker compose config --quiet` fails | Missing secret file, bad YAML or path | Fix file/path; do not delete volumes |
| `pg_dump` exits with error yet creates an output file | Redirection creates file before command fails | Write `.partial`, check exit code and `pg_restore --list` |
| Custom dump corrupted on Windows | PowerShell/TTY alters binary stream bytes | Use `exec -T` with POSIX/WSL or a tested byte-safe tool |
| `pg_restore` says archive unrecognized | Wrong format, truncated, or altered bytes | Check `pg_restore --list`, checksum, and archive source |
| Restore fails with `relation already exists` | Target is not empty | Create a new project/DB; do not accidentally run `--clean` on prod |
| Restore missing roles/permissions | `pg_dump` excludes globals | Back up/restore roles and ACLs per workflow; lab uses `--no-owner` |
| Restored event count lower than current source | Dump started before writer finished | Expected snapshot behavior; compare against backup timestamp, not live DB later |
| Balance sum invariant wrong | Data/logic bug, inconsistent backup, or bad restore | Block cutover; inspect transactions and another backup |
| File `tar` succeeds but metadata drifts | Writer modified files during archive | Quiesce writers, use versioning/coordinated snapshot |
| Restored file missing while DB has metadata | File backup and DB backup at different times | Coordinate backups; reconcile manifest/outbox |
| Live PGDATA copy fails to start DB | Uncoordinated copy across timestamps | Use native backup or proper cold physical copy |
| `down -v` loses DB | Deletes project named volumes | Reset disposable data only; recover from verified backup |
| Restore project shows source data | Wrong `-p` or shared external volume | Verify project name and volume source/labels |
| Data looks lost after changing project | Named volumes are namespaced by project | Inspect old volumes; do not rush to delete |
| Backup and source lost together | Backup stored on the same host | Keep copies off-host / in another failure domain |
| Backup job suddenly slow | CPU/IOPS, locks/DDL, disk space, network | Check logs, resources, timing, and windows |
| DB restored but API fails | Wrong credentials, schema, migrations, host/service DNS | Check logs, smoke tests, extensions, and privileges |
| Secret changed but DB role password unchanged | Init DB/password file does not rotate existing cluster | Rotate role password inside DB and update clients |
| Backup passes checksum yet restore fails | Checksum checks bytes, not restorability | Run restore drills and application tests |
| Restoring onto source DB destroys data | Wrong target/project when running `pg_restore` | Always test-restore to a new DB/project; verify owner first |

### 16.1. Short Investigation Runbook

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 db
docker volume ls
docker compose exec db pg_isready -U lab -d labdb
```

When inspecting archive files:

```bash
ls -lh backups/
docker compose exec -T db pg_restore --list < backups/labdb.dump
```

Do not paste raw environment, secret, or DB dump outputs into unauthorized support channels. In production, verify the backup destination, DB hostname, and Docker context before any `restore` or `down` command.

## 17. Backup Design Checklist for Compose Services

### Identifying Data and Scope

- [ ] I listed every data source: databases, uploads, objects, caches, queues, configs, secrets.
- [ ] I know which data is the **source of truth** and which can be rebuilt.
- [ ] I know which files have active writers and require quiescing/snapshots/versioning.
- [ ] I do not treat Docker named volumes as backups.
- [ ] I do not hot-copy PGDATA with `cp`/`tar` and call it a consistent backup.
- [ ] For PostgreSQL, I chose a native tool: logical, physical/PITR, or coordinated snapshot.

### Consistency

- [ ] DB backups have transaction snapshots or physical recovery per the chosen tool.
- [ ] Across multiple DBs/files/queues, I designed a **coordinated checkpoint**.
- [ ] I understand crash-consistent snapshots differ from application-consistent ones.
- [ ] WAL/tablespaces/cluster metadata are included if required by the physical backup method.
- [ ] There is a plan for schema migrations, roles/ACLs, extensions, and version compatibility.
- [ ] Business invariants are checked, without expecting an older snapshot to match an advancing live DB.

### Lifecycle and Security

- [ ] Backups have an **off-host** copy or independent failure domain.
- [ ] Schedules/retention meet RPO and the restore path has been tested against RTO.
- [ ] Encryption, IAM/least privilege, key rotation, and auditing are in place.
- [ ] Real dumps/secrets are never stored in Git or public CI artifacts.
- [ ] Backup commands check exit codes, `.partial` files, and checksums.
- [ ] Backups from one project cannot overwrite volumes/DBs of another.
- [ ] `down -v` and `volume prune` are never in routine backup runbooks.

### Recovery and Testing

- [ ] Restores were tested in a **different environment** using distinct project IDs/volumes.
- [ ] `pg_restore --list` and actual restore succeed.
- [ ] Schema, constraints, row counts/invariants, and app smoke tests passed.
- [ ] Actual restore duration, data volume, and maximum data loss were measured.
- [ ] Owners/on-call, DNS/TLS cutover checklists, and post-drill reports exist.
- [ ] Plans exist for failed backups, missing WAL, lost secret keys, or total host loss.

## 18. Self-Check Questions with Answers

**Q1.** Can backing up an unchanging `nginx.conf` file and backing up an actively writing PostgreSQL PGDATA use the same `tar` command with the same guarantee?

**Answer:** No. Stable static files can fit `tar`; PGDATA actively updated by PostgreSQL requires database-aware backup/snapshot mechanisms.

**Q2.** Why is `tar -czf data.tar.gz /data` succeeding not enough to prove the application can recover?

**Answer:** `tar` copies files over a span of time and can capture files in mismatched states. You must check business invariants and perform an actual restore.

**Q3.** How do crash-consistent and application-consistent backups differ?

**Answer:** Crash-consistent reflects a power-loss state at the snapshot point and may need recovery; application-consistent involves coordination with the app/DB to ensure data is in a valid state under the contract.

**Q4.** PostgreSQL has WAL—can we copy arbitrary PGDATA files while the DB is writing and be sure it restores?

**Answer:** No. WAL supports recovery under specific conditions; you still need a valid physical backup method with complete WAL/tablespaces and consistent data per PostgreSQL docs.

**Q5.** What is the key advantage of `pg_dump` while the app is still doing INSERT/UPDATE?

**Answer:** It uses a consistent database snapshot, exporting committed rows valid at the snapshot point without mixing half-finished transactions.

**Q6.** Why can a dump started midway through 60 transactions validly contain fewer than 60 events?

**Answer:** Transactions committed after the snapshot do not belong to the dump. The backup represents a logical point in time, not the DB state when the dump finishes.

**Q7.** Does `pg_dump -Fc` automatically back up role definitions and all databases in the cluster?

**Answer:** No. It exports one database. Cluster globals/roles may need `pg_dumpall --globals-only` and additional steps as required.

**Q8.** When should you consider `pg_basebackup` rather than `pg_dump` alone?

**Answer:** When you need a full cluster physical backup, physical recovery, or PITR with WAL archiving; configure replication/permissions/storage properly and test restores.

**Q9.** Is `docker compose down` a backup of named volumes?

**Answer:** No. It only cleans up containers/networks and normally leaves named volumes in place. Data can still be lost if the host/volume fails or is later deleted.

**Q10.** How does `down -v` differ from `down` for PostgreSQL named volumes?

**Answer:** `down -v` can delete project named volumes, including the one holding PGDATA; use it only when intentionally resetting disposable data.

**Q11.** Why is `docker compose exec -T` important when redirecting `pg_dump -Fc` to a file on the host?

**Answer:** `-T` disables pseudo-TTY so the binary stream is not corrupted by TTY processing.

**Q12.** Why should you avoid default Windows PowerShell 5.1 redirection for custom-format dumps?

**Answer:** It can alter bytes/encoding of native output and corrupt the archive. Use a verified byte-safe path such as POSIX/WSL or an appropriate tool.

**Q13.** Why must verification restores use a new project?

**Answer:** To avoid overwriting or corrupting the source database, and to verify the backup can recover without relying on original data/containers.

**Q14.** After restore, what does the `sum(balance)=2000` invariant mean?

**Answer:** It helps confirm transactional integrity in the restored data, which is stronger than simply checking that a file exists.

**Q15.** If uploaded files and PostgreSQL metadata are backed up at different times, what can happen?

**Answer:** Rows may point to missing files, or files may lack metadata. Coordinate snapshots/backups at the application layer or use versioning and reconciliation.

**Q16.** Should backing up an empty Redis cache be considered business data loss?

**Answer:** It depends on design. If Redis only holds cache reconstructible from the DB, losing cache does not mean losing source data. If Redis is a source of truth, a dedicated persistence/backup method is needed.

**Q17.** Why does exporting RabbitMQ definitions not replace backing up messages?

**Answer:** Definitions primarily describe broker configuration/objects; message state and durability/replication have separate requirements.

**Q18.** If a backup file has a valid SHA-256 checksum, does that prove transaction consistency?

**Answer:** No. A checksum proves archive bytes have not changed relative to the checksum timestamp, not that the contents came from a valid transactional snapshot.

**Q19.** Does an SQL backup stored on the same disk as the PostgreSQL host protect against disk failure?

**Answer:** No. Copies must be stored in an independent failure domain / off-host according to RPO/RTO and data permissions.

**Q20.** Why can't RTO be measured solely by how long `pg_dump` takes?

**Answer:** RTO is the time to **restore the service**; it also includes provisioning hosts, fetching/decrypting backups, restoring, migrating, verifying data, connecting apps, and cutting over traffic.

## 19. Summary

- **File-level backups** work when files are stable or writers are properly coordinated; `cp`/`tar` **do not automatically create transaction snapshots** for changing data.
- **Filesystem snapshots**, **crash-consistent**, and **application-consistent** backups offer different guarantees; understand WAL, filesystems, and storage backends before using them for databases.
- **Actively writing PostgreSQL** should use supported database backup tools—such as `pg_dump` for logical snapshots or `pg_basebackup`/PITR for physical recovery—never arbitrary hot copies of PGDATA.
- **`pg_dump` stays consistent at its snapshot point even while writers keep committing**; thus restored row counts can be lower than the source DB checked later.
- **Proper backups require restore drills.** Checking that an archive opens is only step one; verify schemas, business invariants, permissions, and the application.
- **Use a separate Compose project/volume for restore tests** so you never damage source. The project name defines resource and cleanup scope.
- **Named volumes are not off-host copies**; `docker compose down` keeps data by default while `down -v` can delete it.
- **Cross-service consistency** (database + uploads + queues/cache) requires coordination, versioning, outboxes, or reconciliation. One `pg_dump` does not snapshot the entire system.
- **RPO/RTO, retention, encryption, permissions, and off-host storage** must be designed and tested against real data and failure scenarios, not just backup commands.
- **Do not use backups to mask concurrency bugs, migration flaws, or missing security**. Define ownership, rollback paths, and recovery procedures before incidents happen.

### Official References

- [Docker Docs — Persisting data with volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [PostgreSQL — SQL Dump](https://www.postgresql.org/docs/current/backup-dump.html)
- [PostgreSQL — File System Level Backup](https://www.postgresql.org/docs/current/backup-file.html)
- [PostgreSQL — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html)
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)
- [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html)
- [PostgreSQL — pg_dumpall](https://www.postgresql.org/docs/current/app-pg-dumpall.html)
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)

When you hear **“we have a backup file,”** ask next: **was it created while the source was writing, does the tool understand database transactions, does it cover related services' data, and has a restore been tested in an independent environment?** Only when those questions have clear evidence does a data copy become a trustworthy recovery plan.
