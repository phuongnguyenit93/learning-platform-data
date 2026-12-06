# Backup, Restore, and Data Consistency Verification

## 1. Context and Objectives

A container can be stopped, deleted, and recreated while the application continues working as before **provided critical data resides in persistent storage and remains intact**. Yet using Docker volumes or bind mounts **does not automatically create backups**. If a disk fails, an accidental deletion command runs, the app writes corrupted data, or the volume gets deleted, data can still be lost. For an actively writing database, even compressing the entire data directory into a `tar.gz` file does not guarantee a restorable backup.

A reliable workflow must answer three questions:

1. **What is backed up, and in what state?** Config files, volume data, databases, transaction logs, metadata, and relationships between components.
2. **Where, how fast, and how recently can it be restored?** RPO/RTO targets, backup storage locations, service startup order, and access permissions.
3. **How do you prove the restored data is valid?** Archive and checksum checks, database openability, business consistency rules, and test application execution.

This lesson belongs to the **Persistent Storage** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, covering Docker Engine architecture, images, containers, volumes, BuildKit/Dockerfiles, Compose, resource management, supply chain security, and deployment/operations troubleshooting.

After studying this lesson, you will be able to:

- Distinguish data in a container's writable layer from **named volumes**, **bind mounts**, and **tmpfs**.
- Explain the differences among **backup**, **snapshot**, **replication**, and **image**.
- Choose an appropriate consistency mechanism: halting writes, application-provided logical backups, consistent snapshots, or physical backups with transaction logs.
- Test backing up and restoring a **Docker named volume containing static files** without touching live production data.
- Analyze why directly copying a live database directory can yield an unusable backup.
- Build a plan around RPO, RTO, backup retention, off-site storage, access controls, and encryption.
- Verify checksums, file permissions, business data, referential integrity, and restore operations.
- Design periodic recovery drills with reviewable evidence.

## 2. Where Does Docker Store Data?

### 2.1 Data Lifecycle Depends on Mount Type

| Storage location | Characteristics | Remains after container removal? | Risks to manage |
| --- | --- | --- | --- |
| **Container writable layer** | Writable layer belonging to the container, managed by storage driver | Usually **no** once container is deleted | Unsuitable for data that must persist long-term |
| **Named volume** | Docker Engine manages name and storage area via driver | **Yes**, as long as the volume is not deleted and backend holds data | Volume deletion, disk error, host loss, data corruption, driver errors |
| **Anonymous volume** | Volume with Engine-generated ID, lacking a user-chosen name | May survive, yet easily forgotten or cleaned up by flags | Hard to identify; automating retention and restore is harder |
| **Bind mount** | Maps a path on the host running the Docker daemon | Yes if host path retains data | Host permissions, wrong path, host storage, external edits/deletions |
| **tmpfs mount** (Linux) | Data in memory, not persistent storage | **Not** retained across lifecycle as persistent storage | Lost on stop/restart; never use for primary data backup |

On Docker Desktop, volumes and Linux container filesystems may live inside a Desktop-managed Linux/VM layer. They **do not automatically become off-device copies**. On a remote Docker Engine, a bind mount points to a path **on the Engine host**, not automatically a directory on the machine running the Docker CLI.

Example PostgreSQL container with a named volume:

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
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

This example only illustrates PostgreSQL 17's mount path and Compose secret usage—not a complete production setup. Secret files must be created and managed securely outside source control. **The database directory inside the volume is persistent data, not a backup.**

### 2.2 Data and Copy Pipeline Diagram

```mermaid
flowchart TD
    APP["Application container"] -->|"Read/write"| VOL["Named volume or bind mount"]
    VOL --> HOST["Storage on Docker host / volume driver"]
    HOST -->|"Consistent backup"| BAK["Versioned backup"]
    BAK --> OFF["Isolated repository with encryption/retention"]
    OFF -->|"Restore drill"| REST["Independently restored volume or database"]
    REST --> TEST["Verify checksums, data, application"]
    TEST --> EVIDENCE["RPO/RTO report and results"]
```

A solid backup path separates the **live serving source** from the **recovery copy**. If both the source volume and backup files sit on the same disk/host, a single disk failure can wipe out both.

### 2.3 Docker Operations Frequently Misunderstood

- `docker stop` and `docker rm` do not auto-delete attached named volumes unless an explicit volume-removal operation is run; the container's writable layer behaves differently.
- `docker compose down` normally removes project containers/networks **without deleting named volumes**; **`docker compose down --volumes` can delete project-declared named volumes and related anonymous volumes**. Verify Compose specifics before running.
- `docker volume rm` deletes a specified volume when conditions allow; `docker volume prune` can delete many unreferenced volumes. **Never treat these commands as "cleaning up backup files."**
- `docker commit` creates an image from container filesystem changes where supported, **excluding contents of mounted volumes**. It is not a way to back up databases or volumes.
- `docker cp` transfers files between container and host, **without guaranteeing consistency of actively written data**. A successful copy proves bytes were transferred, not that the copy can recover the app.

**Rule:** images package software and build configs; volumes/bind mounts hold data needing persistence; backups store a **trusted recovery copy** at an intentional location and point in time.

## 3. Backup, Snapshot, Replication, and Consistent Data

### 3.1 Choosing the Right Concept

| Mechanism | Purpose | What is not yet guaranteed |
| --- | --- | --- |
| **Full backup** | Provides a recoverable copy of data at a defined point in time | Consistency if the source changes mid-copy |
| **Incremental/differential backup** | Reduces copied data relative to a base copy | Depends on the chain and ability to restore the entire set |
| **Storage snapshot** | Captures fast point-in-time volume/filesystem state | Not automatically application-consistent or cross-volume consistent |
| **Replication** | Maintains one or more continuously updated copies | Deletions/corruption replicate too; does not replace historical backups |
| **Database logical backup** | Exports schema/records using database semantics | Excludes full server state, global roles, external files, or WAL history |
| **Physical backup + transaction logs** | Recovers database via engine mechanisms, potentially supporting point-in-time recovery | Requires synchronized backup/logs and compatible tools/versions |
| **Image registry** | Distributes binaries and build files | Does not store live data inside named volumes or external databases |

For instance, PostgreSQL replication improves availability, yet if a user accidentally drops a table, that command is recorded and replicated to the replica. A live syncing replica **is not an immutable history** to rewind to before the deletion.

### 3.2 Three Levels of Consistency

**Crash-consistent:** a copy equivalent to the system losing power at one moment, where storage/transaction logs may require recovery. Block/filesystem snapshots consistent at the I/O layer do not necessarily reflect completed application transactions.

**Application-consistent:** a backup created after the application coordinates flushing memory/buffers or via backup APIs that produce a logically consistent state. Specific methods depend on the software.

**Business-consistent:** after restore, business invariants hold: no paid order lacks its corresponding record, and data across databases, object storage, and queues matches recovery policy.

A backup with a valid checksum can still be an **exact copy of already inconsistent data**. Verification must span multiple layers.

### 3.3 Data Spanning Multiple Volumes or Services

A single order may touch an API, database, queue, object storage, and upload directory. Backing up only the database at 10:00 and upload files at 10:30 may not form a self-consistent business state.

When data must stay synchronized across multiple sources:

1. Identify **consistency boundaries** and business commit order.
2. Prefer per-system transaction/backup features, or implement coordinated snapshots/quiesce mechanisms.
3. Record checkpoints, transaction IDs, log sequence numbers, timestamps, and data versions for each backup.
4. Design tested replay, deduplication, reconciliation, or ordered recovery steps.
5. Never treat "taken at the same wall-clock time" as sufficient proof of distributed consistency.

## 4. Do Not Tar an Actively Writing Database Directory and Call It a Backup

### 4.1 Common Mistake With `tar` and Named Volumes

A command like:

```bash
docker run --rm \
  --mount type=volume,src=db_data,dst=/source,readonly \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  tar -czf /backup/db-data.tar.gz -C /source .
```

**May succeed in producing a tar file**, yet while the database writes, different files get read at different instants. Transaction logs, data files, index files, and metadata end up inconsistent with one another. Mounting `readonly` in the helper only stops the helper from writing to the source; **it does not stop the primary database from writing**.

Therefore, **never use the snippet above to hot-back up PostgreSQL, MySQL, MongoDB, or storage engines with custom protocols** unless the software and storage have a verified consistent snapshot/backup procedure.

Some databases can recover from crash-consistent snapshots, yet requirements and recoverability depend on engine documentation, flush/freeze steps, and transaction log setup—not merely assuming `tar` exiting cleanly means it works.

### 4.2 Options for Creating a Consistent Backup Point

| Data source | Approaches to consider | Trade-offs |
| --- | --- | --- |
| Infrequently changing file directory | Pause write tasks, back up files, resume writes | May introduce a brief maintenance window |
| Upload files still being written | Pause/coordinate writes, save metadata and backup in sync | Need to handle in-flight uploads |
| PostgreSQL | `pg_dump`/`pg_restore` for logical backup; physical backup/WAL for PITR | Logical vs. physical differ in scope and capabilities |
| MySQL/MariaDB | Engine-supported dump/snapshot/physical backup tools | `--single-transaction` helps for transactional tables, does not cover all DDL/engines |
| SQLite | Backup API or `.backup` / `VACUUM INTO` where appropriate | Do not blindly copy `.db` while active `-wal`/`-shm` writes occur |
| Storage-plugin-managed volume | Driver/cloud-integrated snapshots/backups | Verify snapshot consistency, retention, region, and permissions |
| Multiple services | Coordinated quiesce/transaction checkpoints and ordered recovery | More complex; requires end-to-end testing |

**Docker does not replace the database engine in deciding what constitutes a valid transaction.** Docker supplies volumes, containers, networks, and tooling to run the backup workflow.

### 4.3 `docker pause` Is Not a Consistent Snapshot

On Linux, `docker pause` freezes process execution using cgroup freezer support. It **does not automatically flush** OS page caches, transactions, or in-memory application state to disk, nor does it coordinate across multiple databases/services. Using pause as a backup mechanism without a proven methodology can yield unrecoverable snapshots.

When safe hot backups are unavailable, **stopping the application and waiting for graceful shutdown** before backing up a static volume is simpler, at the cost of downtime. Choose based on RTO/RPO and workload characteristics rather than assuming every scenario requires stopping containers.

## 5. Defining RPO, RTO, and Protection Scope

### 5.1 Two Distinct Objectives

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time. For example, a 15-minute RPO requires a strategy able to restore data to a point no older than 15 minutes before the incident under defined conditions.

**Recovery Time Objective (RTO)** is the target duration to restore service after an incident. It encompasses detection, decision, fetching the backup, running restore, verifying correctness, and resuming traffic.

```mermaid
flowchart LR
    BP["Available recovery point"] --> I["Incident time"]
    I --> D["Detection + decision"]
    D --> RS["Data restore + service startup"]
    RS --> VA["Consistency check + open traffic"]
    BP -.->|"Data loss window: RPO"| I
    I -.->|"Recovery duration: RTO"| VA
```

RPO/RTO are **committed targets**, not automatically achieved merely by scheduling backups. Measure them in restore drills.

### 5.2 Choosing a Strategy by Workload

| Workload | Example targets | Strategies to consider |
| --- | --- | --- |
| Infrequently changed config files | RPO days, RTO hours | Back up on change, versioned copies, restore tests |
| Application file uploads | RPO hours/minutes per business need | Periodic backups + metadata sync, file completeness checks |
| Simple database | RPO 24 hours, RTO hours if acceptable | Periodic logical dumps, verification, and test restores |
| Critical transactional database | RPO minutes, strict RTO | Physical backup + WAL/binlog/PITR, replicas, and proper automation |
| Multi-system services | Transaction-linked RPO/RTO | Ordered restore runbooks, cross-source checkpoints/reconciliation |

For instance, **backing up a database once per day** normally fails a 15-minute RPO. Lowering RPO requires transaction logs, incremental backups, or database-native mechanisms. Simply running `tar` more frequently on a live directory never solves consistency.

### 5.3 Inventorying Assets to Protect

Before selecting backup commands, document:

- Service name, owner, criticality, RPO, and RTO.
- Container paths with volumes/bind mounts; volume names/drivers and **the actual host/region** holding data.
- Database engine, version, schema/migrations, users/roles, and extensions.
- Upload files, object storage, certificates, encryption keys, queue metadata, and systems outside Docker.
- Secrets required for recovery, stored in a dedicated secret vault accessible during outages.
- Backup format/version, checksums, encryption, schedule, and retention.
- Recovery workflow and acceptance criteria per service.

Docker Compose files and Dockerfiles recreate software, **not live volume contents**. Complete recovery requires deployment configs, exact image digests, needed secrets/certs, and data.

## 6. Reliable Backup Architecture: Separating Copies From Source

### 6.1 The 3-2-1 Rule and Enhancements

A standard reference rule is **3-2-1**: maintain at least three copies of data (including original), across two different storage media/locations, with at least one copy off-site. Where ransomware risk is high, add **immutable/offline** copies or separate administrative credentials.

Do not turn this into mechanical counting: three files on the same disk or under the same admin credentials can all be wiped together. Evaluate **failure domains**:

- Host/disk, rack, region, and cloud account.
- Delete/write permissions on the backup repository.
- Ransomware, lost encryption keys, misconfigured replication.
- Retention windows and accessibility during broad outages.
- Offline/immutable copies and unlock procedures during recovery.

### 6.2 A Verified Backup Pipeline

```mermaid
flowchart TD
    DATA["Application + named volume / DB"] --> C["Establish consistent backup point"]
    C --> CAP["Controlled dump / snapshot / copy"]
    CAP --> VAL["Verify archive, checksum, metadata"]
    VAL --> ENC["Encrypt and store off-site / immutable"]
    ENC --> MON["Monitor backup schedule and retention"]
    ENC --> R["Periodic restore into isolated environment"]
    R --> TEST["Verify data + business checks"]
    TEST --> REC["Record RPO/RTO results, refine runbook"]
```

A backup job returning **exit code 0** is only the first check. Confirm the file is non-empty, complete, passes checksum verification, extracts cleanly, and most importantly **is restorable**.

### 6.3 Retention and Backup Chains

An illustrative retention policy might keep:

- Daily backups for 7 days.
- Weekly backups for 4 weeks.
- Monthly backups for 6 months.
- Long-term archives per legal or business requirements.

These are **illustrative numbers**, not universal standards. Incremental backups and transaction logs carry dependencies: deleting a base backup or required WAL segment breaks recovery for subsequent points. Retention must be managed by tools aware of the **recovery chain**, never blindly deleting files by age.

## 7. Practice A: Backing Up a Named Volume With Static Data

**Objective:** create data in a named volume, halt writes, back up via `tar`, compute SHA-256, and restore into a **new named volume**, untouched production data.

**Prerequisites:** Docker Engine Linux containers running on a test machine, CLI connected to **local Engine**, writable lab directory, and ability to pull `alpine:3.21`. Examples use **POSIX shell** (Linux/macOS, Bash/sh) with `$(pwd)`; PowerShell requires its own path/quoting conventions. Under a **remote Docker context**, bind mounts reference paths on the **remote Engine host**, not your laptop. Do not run verbatim against a remote context or unverified host paths.

### Step 1 — Prepare Directory and Check Volume Names

Inside a dedicated lab directory:

```bash
docker context show
docker version
mkdir -p ./backups
docker volume ls --filter name=backup-src-010
docker volume ls --filter name=backup-restore-010
```

If volumes with these names already exist, **stop the lab and pick two distinct names**. Never delete unverified volumes that could hold someone else's data.

### Step 2 — Create Source Data

```bash
docker volume create backup-src-010

docker run --rm \
  --mount type=volume,src=backup-src-010,dst=/data \
  alpine:3.21 \
  sh -c 'printf "backup-lab-version-1\n" > /data/note.txt; printf "order=42\n" > /data/orders.txt'

docker volume inspect backup-src-010
```

This creates two small files inside the volume via a temporary container. Once the container exits, **the named volume persists** because no volume removal occurred. Data here **stopped being written** before backup, making `tar` valid for this example.

There is no need to access `/var/lib/docker/volumes/...` directly; physical paths depend on Engine/driver and are not a portable backup API.

### Step 3 — Back Up the Volume Read-Only

```bash
docker run --rm \
  --mount type=volume,src=backup-src-010,dst=/source,readonly \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  tar -czf /backup/backup-src-010.tar.gz -C /source .
```

Explanation:

- `src=backup-src-010,dst=/source,readonly` lets the helper read the volume without modifying source contents.
- Bind-mounting `./backups` writes the compressed archive to the **Engine host's lab directory**.
- `tar -czf` builds a gzip archive of the files in `/source`.
- This is a **static** backup, not a safe pattern for live writing databases.

Before running, make sure the target directory has no critical backup with the same name: `tar -czf` overwrites existing files. Real systems need timestamped/ID-based filenames and policies against overwriting finalized backups.

### Step 4 — Verify the Archive and Generate a Checksum

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  sh -c 'cd /backup && tar -tzf backup-src-010.tar.gz && sha256sum backup-src-010.tar.gz > backup-src-010.tar.gz.sha256'
```

`tar -tzf` verifies the compressed archive can be read and lists entries. `sha256sum` creates a fingerprint of the **backup file** at that point.

Verify against the saved checksum:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup,readonly" \
  alpine:3.21 \
  sh -c 'cd /backup && sha256sum -c backup-src-010.tar.gz.sha256'
```

An `OK` result means the archive currently matches the recorded checksum. **If the archive was already corrupted prior to hashing**, the checksum still matches. SHA-256 does not validate logical/DB consistency; it detects byte changes relative to a trusted recorded hash.

### Step 5 — Restore Into Another Volume

Create a brand-new target volume:

```bash
docker volume create backup-restore-010

docker run --rm \
  --mount type=volume,src=backup-restore-010,dst=/data \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup,readonly" \
  alpine:3.21 \
  tar -xzf /backup/backup-src-010.tar.gz -C /data
```

This extracts into a **new volume**, leaving the source data untouched. Never substitute a production volume name for `backup-restore-010` during testing.

**Untrusted archive warning:** extracting an archive can overwrite files, create symlinks, or contain malicious paths. Only restore archives you created/verified into empty volumes/directories, inspecting entry lists before extraction. Use least-privilege procedures, path confinement, and metadata checks when handling external archives.

### Step 6 — Compare Source and Restored Data

```bash
docker run --rm \
  --mount type=volume,src=backup-src-010,dst=/data,readonly \
  alpine:3.21 \
  sh -c 'sha256sum /data/note.txt /data/orders.txt'

docker run --rm \
  --mount type=volume,src=backup-restore-010,dst=/data,readonly \
  alpine:3.21 \
  sh -c 'cat /data/note.txt /data/orders.txt; sha256sum /data/note.txt /data/orders.txt'
```

Compare hashes **for the corresponding paths** and displayed contents; both volumes must match. This is a byte-level verification of two sample files, not a substitute for checking permissions/ownership, app health, or database consistency on complex restores.

For real backups, record file lists, checksums, sizes, owner/mode, symlinks, hardlinks, and extended attributes/ACLs if needed by the app; do not assume `tar`/target filesystems preserve every metadata attribute identically across platforms/drivers.

### Step 7 — Clean Up Only the Lab Objects

Only after verifying and confirming **both volumes belong strictly to this lab**, remove them:

```bash
docker volume rm backup-src-010 backup-restore-010
```

Removing volumes **destroys data in those two volumes**. If you want to keep the archive to practice restoring again, leave `./backups` intact. Never run `docker volume prune` or `docker system prune` on a shared Engine.

### Step 8 — Key Takeaways

1. The container that created the data was deleted, yet the named volume retained data until `volume rm` ran.
2. The backup was stored as an independent file with a checksum and used to populate a new volume.
3. Checking the archive and hash is only part of verification.
4. In environments with continuous writes, establish a **consistent backup point** before copying.
5. Storing backups on the same host does not satisfy off-site requirements; move them to an independent location with encryption and retention.

## 8. Practice B: Databases Must Be Backed Up Using Application Semantics

### 8.1 PostgreSQL: Logical Dump

With PostgreSQL, `pg_dump` creates a consistent logical snapshot **scoped to the target database** as supported by PostgreSQL, even while the application keeps running. This is often suited for backing up a single moderately sized database or for migrations/inspection.

Example **assuming** an existing container `pg-primary`, database `appdb`, and `postgres` role with read access:

```bash
mkdir -p ./backups
docker exec --user postgres pg-primary \
  pg_dump --format=custom --dbname=appdb > ./backups/appdb.dump
```

This uses a **POSIX shell with proper binary redirection**. Dump data streams via `docker exec` stdout and the **client shell's** `>` writes to the file. If the container runs on a remote Engine, the byte stream travels over the CLI connection to the local machine rather than saving into the database volume.

**Note for Windows PowerShell 5.1:** `>` redirection of native commands can alter encoding and corrupt binary backup files. Do not run binary dump redirection directly this way; use a binary-safe shell/runner, or have the tool write to a file inside the container and copy the binary cleanly via `docker cp` under controlled procedures.

Prerequisites:

- Real container/database/user names.
- PostgreSQL access permissions and compatible `pg_dump` version relative to the server.
- Client filesystem capacity and write permissions.
- Credentials supplied securely; never embed passwords in commands/logs/source.
- Dump exit status checked and output stored in a secure backup repository.

`pg_dump` **does not automatically include** cluster-global objects such as roles/tablespaces, other databases, external uploaded files, or PITR capability. Those require supplemental backups such as `pg_dumpall --globals-only` per workflow and/or physical backups + WAL.

### 8.2 Restoring Into an Independent PostgreSQL Test Instance

Assuming a dedicated **PostgreSQL test instance** in container `pg-restore-test` with an empty `appdb` database and a user authorized to create schemas/objects:

```bash
docker exec -i --user postgres pg-restore-test \
  pg_restore --dbname=appdb --no-owner --no-acl --exit-on-error \
  < ./backups/appdb.dump
```

`pg_restore` reads the custom dump from stdin when no input file is specified, matching binary streaming in POSIX shells. Never run this example to overwrite a production or populated database: object collisions or unintended data changes can occur.

After restore, verify:

- `pg_restore` exited cleanly without ignoring errors.
- Schemas/tables/sequences, extensions, and app permissions match expectations.
- Row counts, foreign keys, unique constraints, and critical invariants hold.
- A test app connects and executes controlled read/write simulations.
- Database version, collation, timezone, locale, and plugins match.
- The backup actually holds data up to the expected recovery point.

When restoring multiple databases, cluster globals, or **PITR**, follow specialized PostgreSQL procedures; a single dump file is insufficient.

### 8.3 PostgreSQL Physical Backup, WAL, and PITR

For transactional systems requiring tight RPO, you may need:

1. A consistent physical base backup supported by PostgreSQL.
2. **WAL archiving/streaming** to recover state to a chosen timestamp or transaction.
3. Storing the base backup and required WAL sequence in a repository with proper retention/replication.
4. Tested recovery tools/versions verifying timelines and recovery targets.
5. Failover/switchover procedures distinct from backups to meet both RPO and RTO.

Never "raw-copy" `PGDATA` from a live server without PostgreSQL coordination. Physical backup verification tools (such as `pg_verifybackup` where applicable) check file structure against the backup manifest, yet **do not replace** restore drills or business-logic validation.

### 8.4 MySQL, SQLite, and Other Data Systems

**MySQL/MariaDB:** use dump/physical backup tools matched to your storage engine and version. For InnoDB, some tools support transactional snapshots like `--single-transaction`, though concurrent DDL, non-transactional tables, and binary logs/PITR require separate handling.

**SQLite:** databases may use journals/WAL. While the application runs, use the **SQLite backup API**, `sqlite3 .backup`, or `VACUUM INTO` per version/capabilities and tested workflows. Never copy just `.db` while discarding `-wal`/`-shm` haphazardly.

**Search indexes/caches/queues:** not all data requires backup. If rebuildable from a source of truth, rebuild in a controlled way; however, unprocessed messages, unique state, or critical checkpoints must still be protected by design.

## 9. Verifying Integrity at Three Levels

### 9.1 File and Archive Level

Checks:

- Backup file exists, has reasonable size, and is not abnormally empty.
- Archive reading/extraction tools report no errors.
- SHA-256 checksum or backup tool integrity checks match.
- Path listings and critical metadata are logged.
- File transferred completely without truncation from disk exhaustion or dropped connections.

**Valid checksum ≠ valid business data.** If a logic bug already existed in the source, the checksum only confirms stored bytes match what was hashed.

### 9.2 Database and Filesystem Level

After restore:

- Run consistency/integrity checks supported by the database engine.
- Check schema migration versions, primary/foreign key constraints, indexes, and sequences.
- Check ownership, ACLs, permissions, SELinux contexts, or filesystem metadata if the app depends on them.
- Compare logical row counts or aggregate values against the recovery point; keep in mind live databases diverge afterward.
- Confirm the database boots cleanly with no WAL/recovery log errors or corruption.
- Check external files match database record versions and references.

A query like `SELECT COUNT(*)` on a massive table can be expensive and still miss corruption. Pick meaningful, lightweight checks suited to the restore environment.

### 9.3 Application and Business Level

Example for an ordering system:

1. Test app starts with an image/version compatible with the restored schema.
2. Query representative orders and payment statuses.
3. Reconcile records with invoice/receipt PDFs in object storage or volumes.
4. Verify sensitive fields decrypt cleanly with valid keys.
5. Ensure the restore environment sends no real emails, processes no real charges, and calls no live external APIs.
6. Outcomes match the committed recovery point and RPO.

A successful restore drill must exercise critical application flows, not merely confirm `tar.gz` extracts without error.

## 10. Docker Compose and Lifecycle During Recovery

### 10.1 Preserving Volumes Across Container Recreations

```yaml
services:
  app:
    image: registry.example.com/team/app:1.0
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data:
```

This uses a placeholder image. In Compose, **actual volume names** typically receive the project prefix unless `name:` or `external: true` is configured. Check `docker volume ls` and `docker compose config` before choosing a volume to back up or restore.

`docker compose up -d --force-recreate` recreates containers while reusing old named volumes. Meanwhile, `docker compose down --volumes` can delete named volumes, causing data loss without backups. Never treat `down --volumes` as safe cleanup for stateful stacks.

### 10.2 Ordered Recovery

Example runbook:

1. Stop/coordinate writes to stateful services using application mechanisms.
2. Take and preserve a final snapshot/backup of the current broken state **if needed for forensics**.
3. Provision a **new volume** or separate target storage for restoration; avoid overwriting production volumes before approval.
4. Verify backup checksums and access permissions.
5. Restore using the proper tool (`tar` for static files, `pg_restore`/physical recovery for DB).
6. Verify data, permissions, DB state, and transaction logs.
7. Update Compose/mount configuration or data pointers to reference the restored volume.
8. Start dependencies, database, and app in dependency and readiness order.
9. Run smoke tests and business reconciliation; only then admit new traffic/queues.
10. Record timestamps, recovery point, versions/digests, and cutover sign-off.

Never cut production over to a restored volume solely because the container shows `running`. When migrating across hosts, check volume drivers, ownership, networks, and storage backends; named volumes on one Engine/driver do not automatically appear on another.

### 10.3 Do Not Confuse Restart Policies With Data Recovery

`restart: always` or `unless-stopped` in Compose handles container process restarts per policy. They **do not** take snapshots, verify consistency, protect volumes, or repair corrupted databases from backups.

During data corruption incidents, crash-loop restarts can worsen damage or overwrite forensic evidence. Halt restart loops per incident response and recover from a verified source.

## 11. Volume Snapshots, Consistency, and Multiple Backends

### 11.1 Snapshots Can Be Nearly Instantaneous, yet Insufficient Alone

Some volume drivers or cloud block stores support filesystem/block snapshots. Snapshots are fast and useful for large datasets, yet:

- A snapshot may only be **crash-consistent**, uncoordinated with the database engine.
- It may require flush/quiesce and coordination with checkpoints/transaction logs.
- Snapshotting multiple independent volumes does not automatically form a **consistency group**.
- Snapshots in the same region/tenant as the source may fail off-site requirements.
- Block-level snapshots do not guarantee matching application versions/schemas on restore.
- Recovery procedures must be tested on an independent host/cluster as required.

Never copy and paste snapshot commands across AWS EBS, Azure Disk, GCP Persistent Disk, ZFS, LVM, or other volume plugins without verifying platform compatibility.

### 11.2 Backing Up Volumes Using External Drivers

A named volume does not necessarily reside in `/var/lib/docker/volumes` on the host. It may be backed by NFS, cloud storage, SAN, or plugins. In those setups:

- The backend may provide native snapshot/backup APIs far more reliable than `tar` inside a helper container.
- Mounting may require specific credentials, network paths, or access policies.
- Data/metadata sync semantics depend on the driver.
- Snapshot/restore lifecycle differs from deleting container/volume names in Docker Engine.

Document the **volume driver, storage endpoint, storage location, credentials/accounts**, and recovery workflow per backend type.

### 11.3 File Permissions and Identity

When restoring into a non-root container, files need matching UID/GID and permissions. An app running `USER 10001:10001` may fail to read restored files owned by `root` or directories restricted to another group.

Never fix this by setting mode `777` everywhere. Check owner/mode, ACLs, SELinux/AppArmor, and mounts; adjust minimally per application permissions. Backups from another host/remote may have different numeric UIDs; include an identity-mapping plan when restoring across environments.

## 12. Securing Backups and Recovery Secrets

Backups can contain **the application's entire sensitive dataset**, even inside obscurely named tarballs or dumps. Therefore:

- **Encrypt in transit and at rest** using organization-managed tools/KMS.
- **Keep encryption keys separate from backups** with key recovery/rotation plans; losing the key equals losing the data.
- **Least privilege:** backup accounts need read on source and write to target; delete permissions on backups must be strictly tighter.
- **Tamper/deletion protection:** immutable retention, object lock, or offline/air-gapped copies where warranted.
- **Keep secrets out of images/CI logs:** use Docker/Compose secrets, secret managers, or approved runtime injection.
- **Never share dumps over insecure channels:** SQL/dump files can contain password hashes, tokens, customer details, or PII.
- **Audit:** log who/what triggered backups, versions, timestamps, outcomes, and access events.
- **Isolate restore tests:** block restored apps from sending real emails, modifying production data, or holding overly broad credentials.
- **Expire old backups per policy:** honor privacy rules and storage limits rather than retaining backups indefinitely without justification.

Backups stored in a cloud account reachable with the same full-delete credentials as production remain vulnerable to credential compromise. Consider **access-control** failure domains, not solely geographic ones.

## 13. Monitoring Backups and Restores in Operations

### 13.1 Required Metrics

| Metric or signal | Meaning | Action on anomaly |
| --- | --- | --- |
| Time since last successful backup | Is the backup schedule slipping? | Alert when approaching RPO/buffer limits |
| Backup duration | Growing beyond maintenance windows? | Inspect I/O, CPU, network, DB, and storage |
| Backup size | Unexpectedly dropped to 0 or spiked? | Check failing jobs, source data, or retention |
| Upload/encryption/checksum failures | Is the backup complete? | Never mark success if any step failed |
| Readability/downloadability of backup | Is the backup store reachable? | Check permissions, retention, network, KMS |
| Restore drill success rate | Can stored copies actually recover? | Investigate backup/version compatibility and runbook |
| Restore duration | What is the actual RTO? | Optimize parallelism, restore strategy, infrastructure |
| Restored recovery point | What is the actual RPO? | Review full/incremental/log schedules |
| DB integrity/app smoke tests | Is restored data usable? | Do not shift traffic until passing |

A dashboard showing only "backup job succeeded" without tracking when the last restore test succeeded is insufficient. Schedule restore drills and log evidence.

### 13.2 Backups Need Operational Metadata Too

Each backup should carry an operational record:

```yaml
backup_id: example-2026-11-30T020000Z
workload: orders-db
source_environment: production
source_engine: docker-host-a
source_database_engine: postgresql
backup_kind: logical-dump
application_version: "1.4.2"
database_version: "17.x"
started_at_utc: "2026-11-30T02:00:00Z"
completed_at_utc: "2026-11-30T02:03:42Z"
recovery_point_utc: "2026-11-30T02:00:00Z"
checksum_algorithm: sha256
checksum: "<actual-recorded-value>"
encrypted: true
storage_location: "<approved-backup-repository>"
restore_test_status: pending
```

This is an **illustrative schema**, not a mandatory standard format. `recovery_point_utc` must reflect the backup/tool's consistency semantics; never blindly assume job start time equals the recovery point. `database_version` and exact image digests must be recorded in real operations.

### 13.3 Runbooks Must Have Clear Ownership

At a minimum, define:

- Who owns the data source and authorizes starting recovery.
- Who is permitted to view/download/decrypt backups.
- Who supplies keys/credentials if the primary environment is lost.
- Who blocks new traffic/writes during restoration.
- Who signs off on data integrity and reopens the system.
- Who documents actual RPO/RTO, post-mortems, and improvements.

Never depend on a single personal laptop or a single keyholder to recover critical services.

## 14. Common Incidents and Handling

| Symptom | Possible cause | Diagnosis / Remediation |
| --- | --- | --- |
| Container recreated, data vanished | Data sat in writable layer, different anonymous volume, or wrong mount | `docker inspect` mounts, `docker volume ls`, Compose project/volume name |
| `docker compose down --volumes` wiped data | Named volume removed by command | Restore from backup; lock down runbooks and permissions |
| Tar file exists, yet database restore fails | Backed up live data directory with inconsistent transactions/WAL | Use DB-native backup or engine-consistent snapshot |
| Backup SHA-256 matches, yet app fails | Logic/schema/permission error or wrong timestamp backed up | Restore drills, schema/integrity checks, and app smoke tests |
| Volume backed up on host A missing on host B | Named volumes belong to separate drivers/backends, not auto-transferred | Check volume driver and transfer/restore artifact properly |
| Scheduled backup succeeds with 0-byte file | Shell pipeline swallowed exit code, disk full, or auth failure | Check size, exit codes, archive validation, and alerting |
| Dump file corrupted when captured on Windows | Text encoding conversion in PowerShell 5.1 redirection | Use binary-safe transfer/copy or POSIX runner |
| Database opens, yet roles/permissions missing | Logical dump captured DB only, omitting cluster globals or ownership | Back up/restore globals and required grants |
| Database recovered to wrong point in time | Missing WAL/binlogs or recovery target metadata | Check full + log chain, PITR restore tests |
| Restored DB lacks uploaded files | DB and file backups were out of sync | Design consistency points, metadata/transaction correlation |
| Both backup and source wiped together | Shared host/disk/admin credentials | Separate off-site/immutable/credentials and test DR |
| Restoring into new image hits schema mismatch | App version/schema migration diverges from backup | Pin compatible runtime image/digest, run controlled migrations |
| Non-root app cannot read restored files | UID/GID/ACL/SELinux mismatch | Compare ownership and mount permissions, adjust minimally |
| Archive fails extraction or CRC check | Corrupted file, partial transfer, disk full | Compare SHA-256 and transfer logs, fetch another copy |
| Restore too slow, breaches RTO | Oversized backup, weak network, CPU/I/O bottleneck | Measure end-to-end, optimize format/parallel restore/snapshots |
| Volume deleted, Docker image still exists | Image does not hold mounted volume data | Recover from backup; do not expect `docker pull` to recreate data |
| Cannot decrypt backup | Lost key/credentials, KMS/permission changes | Key escrow/rotation/DR plan for keys and access |
| Healthcheck green, yet records missing | Healthcheck does not prove data correctness | Verify business invariants and representative queries |
| `docker volume prune` deleted needed volume | Volume was unreferenced by containers at prune time | Restrict prune in production, track/retain volumes formally |

### 14.1 Investigation Flow When a Backup Fails to Restore

```mermaid
flowchart TD
    FAIL["Restore failed"] --> FILE{"Is archive/file readable?"}
    FILE -->|"No"| TRAN["Check checksum, transport, storage, alternate copy"]
    FILE -->|"Yes"| TOOL{"Right tool and version?"}
    TOOL -->|"No"| VER["Use compatible runtime/DB tool"]
    TOOL -->|"Yes"| CONS{"Database/filesystem consistent?"}
    CONS -->|"No"| LOG["Check snapshot, WAL, backup chain, choose recovery point"]
    CONS -->|"Yes"| APP{"App tests and permissions valid?"}
    APP -->|"No"| FIX["Check permissions, schema, deps, external data"]
    APP -->|"Yes"| PASS["Record RPO/RTO, sign off"]
```

During incidents requiring forensics, avoid immediately running cleanup commands or restoring over the source volume. Capture metadata, identify a known-good backup, and provision an isolated recovery environment where infrastructure allows.

## 15. Real-World Scenario: Recovering a Service With API, PostgreSQL, and Uploads

Suppose an invoicing system consists of three components:

1. An API container packaged via Dockerfile running image digest `api@sha256:...`.
2. PostgreSQL storing customer records, invoices, and transaction states in a named volume.
3. Uploaded files/PDFs stored in object storage or a separate named volume.

When a faulty deployment writes corrupted metadata, decide:

- Can **code** be rolled back while keeping the schema/data?
- Must the database be restored to before the faulty transactions?
- Will upload files created after the recovery point become orphaned if the database rolls back?
- Might emailed/exported invoices be re-sent or receive duplicate numbers?
- Which API image version matches the restored schema?
- Who authorizes reopening new invoice generation?

### 15.1 Controlled Recovery Scenario

**Before the incident:** the organization maintains logical dumps or physical base backups + WAL, upload backups, recovery-point records, and image digests, with regular restore drills.

**When an incident occurs:**

1. Stop accepting new writes and record the detection timestamp.
2. Select the target recovery point and assess business impact of data lost back to that point.
3. Restore the database **in an isolated environment** using engine-appropriate methods.
4. Restore/reconcile matching upload files without relying solely on wall-clock timestamps.
5. Verify constraints, invoices, payments, sequence numbers, and data outside the DB.
6. Run smoke tests using an app image digest compatible with the schema.
7. Review actual RPO/RTO and obtain owner approval before cutover.
8. Reopen service per procedure, monitor, and reconcile delayed/duplicate transactions.

**Never simply run `docker compose down && docker compose up -d` and call it data recovery.** Restarting the app manages process lifecycles; it does not restore valid records.

### 15.2 If the Entire Docker Host Is Lost

Recovering on another host requires:

- Release images still pullable from the registry by digest for the right platform.
- Compose/deployment configs under version control and secrets/configs securely retrievable.
- New named volumes provisioned with the right driver/storage class.
- Encrypted backups downloaded and decrypted with authorized credentials.
- Data restored in the right format/application version.
- DNS, firewalls, published ports, external DB/queue links, and monitoring updated.
- RPO/RTO and business checks confirmed after startup.

A backup sitting solely in `./backups` on the lost host cannot recover another host; that is why backups must live outside the source's failure domain.

## 16. Checklists Before Accepting a Backup Workflow

### Before Enabling a Backup Schedule

- [ ] Identify every place data is written: writable layer, named volume, bind mount, database, object storage, and external services.
- [ ] Define RPO/RTO and owner per workload.
- [ ] Choose an application-consistent backup mechanism—no casual hot-copying of live database files.
- [ ] Record database versions, Docker image digests, schemas, backup tools, and dependencies.
- [ ] Define retention aligned with full/incremental/log chains and legal requirements.
- [ ] Store backups outside the source failure domain with tamper/deletion protection where warranted.
- [ ] Maintain recovery plans for credentials and encryption keys.
- [ ] Verify exit codes, file sizes, checksums, and key metadata.
- [ ] Maintain a runbook and isolated restore environment—never overwrite production during tests.
- [ ] Schedule restore drills and alert on failures.

### After Each Backup Run

- [ ] Job finished with no swallowed errors, and backup files/manifests are complete.
- [ ] Recovery point and source versions recorded accurately.
- [ ] Checksum/integrity manifest stored safely.
- [ ] File uploaded off-source with encryption and retention applied.
- [ ] Copy remains readable using authorized workflows/credentials.
- [ ] No silently failed backup shows green on dashboards.
- [ ] Base backups/WAL segments needed by active incremental chains remain intact.

### After a Restore Drill

- [ ] Restored to isolated resources with matching versions and permissions.
- [ ] Verified files/archives, schemas/constraints, application behavior, and linked data.
- [ ] Confirmed zero side effects on production: emails, payments, queues, and networks.
- [ ] Measured RPO/RTO meets targets, or remediation plan created.
- [ ] Reports, logs, and errors archived; authorized owner signed off.
- [ ] Runbook updated to reflect what actually happened, not just theory.

## 17. Self-Check Questions

1. **Is a named volume a backup?** No. It stores data outside the container writable layer, yet can still be deleted, corrupted, or lost with the host/storage.
2. **Does `docker commit` save mounted volume contents?** No. Images do not capture mounted volume data that way.
3. **Why is `docker compose down --volumes` dangerous for databases?** It can delete named volumes holding data.
4. **Does mounting a volume read-only and running `tar` while PostgreSQL writes guarantee consistency?** No. The database can still mutate data/WAL mid-read.
5. **What is the difference between crash-consistent and application-consistent?** One reflects an abrupt power-loss state; the other uses application coordination or native backup mechanisms for logical consistency.
6. **Does replication replace point-in-time backups?** No. Bugs/deletions replicate straight to replicas.
7. **Is a 15-minute RPO met by running one dump each night?** No. You need backup/log strategies meeting that window.
8. **Does RTO only measure archive extraction time?** No. It spans detection, decision, restoration, verification, and reopening service.
9. **Why does a matching SHA-256 not prove the data is valid?** A hash confirms bytes match the stored fingerprint, not transactional/schema/business consistency.
10. **Why restore into a different volume in the lab?** To verify without risking the source, compare both, and allow retries.
11. **Does `pg_dump` include all roles and all databases in a cluster?** Not by default; handle globals and other objects separately.
12. **When is WAL/PITR needed?** When recovering a database to granular timestamps and tight RPOs within engine capabilities.
13. **Why can PowerShell 5.1 redirection corrupt binary dumps?** It can process native output as text/encoded streams instead of preserving raw bytes.
14. **Is a backup on the same disk as the original volume safe enough?** No. Disk/host failure can wipe both.
15. **Why can a restore succeed yet the API still fail?** Schema migrations, filesystem permissions, secrets, external dependencies, off-DB files, or app version mismatches.
16. **What must be stored to recover onto a new host?** Backups, deployment configs, image digests, secrets/keys, storage drivers, and tested runbooks.
17. **Is a block-level snapshot guaranteed consistent between a database and uploaded files?** No. Coordinated checkpoints/reconciliation are required.
18. **Why shouldn't old backups be deleted purely by file age?** Doing so can break incremental/WAL chains or violate rollback/legal-hold requirements.
19. **What value does a restore drill add over checking that backup jobs report success?** It proves fetching, restoring, verifying, and booting the app actually meet targets in practice.
20. **If the image registry is intact but the volume is lost, can `docker pull` recover the data?** No. Images are software artifacts; data requires proper backups.

**Key takeaway:** Docker volumes and bind mounts **decouple data from container lifecycles**, yet **are not backups**. A durable strategy requires **application-consistent copies stored outside the source failure domain, integrity verification, and regular restore drills**. Only after measuring RPO/RTO and confirming data and app behavior post-restore can you trust that a system can truly recover from an incident.
