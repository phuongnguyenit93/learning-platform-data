# Aligning Image Versions with Restored Data Formats

A data backup is only useful when the system can **read and serve the data accurately after recovery**. With Docker Compose, that requires reconciling at least two things often confused with one another: **the software version inside the container image** and **the data format stored in the backup or named volume**. For example, changing `image: postgres:16-alpine` to `postgres:17-alpine` and running `docker compose up -d` **does not** automatically convert a PostgreSQL version 16 data directory into version 17 format. The new container may refuse to start because the on-disk cluster belongs to a different major version.

The reverse trap exists too: you save a logical dump with `pg_dump -Fc`, then use an overly old `pg_restore` to read the newer archive, or restore SQL with incompatible extensions/collations onto a different image. Both failures can occur even when the Compose file is valid, the image pulls cleanly, the volume mounts properly, and the database container briefly shows `running`.

This lesson belongs to the **Backups and Recovery** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will learn how to **record actual versions of the image, server, client backup tools, and data formats**, pick the right restore strategy, verify data with SQL instead of trusting healthchecks alone, and use Compose to run **two independent projects** for safe restore testing. This supports building reproducible dev/integration stacks with services, networks, named volumes, environments, secrets, and healthchecks.

> **Safety rule:** This lab uses two strictly test-only databases and never touches production data. Never change the major image on a **real PostgreSQL volume**, never use `down --volumes` to “fix” version errors, and never copy an active PGDATA directory with `cp`/`tar` and call it a valid backup. Illustrative commands serve as instructional documentation and **have not been executed against a Docker runtime in STEP 4**.

## 1. Three Version Layers That Must Match Semantically

In a Compose stack, `image` describes the software source used to create the container, while a named volume holds data **outside the container's writable layer lifecycle**.

```text
                 compose.yaml
               image: postgres:16-alpine
                        │
                  Docker Engine
                        ▼
           ┌────────────────────────┐
           │ PostgreSQL container   │
           │ server binary 16.x     │
           │ pg_dump / pg_restore   │
           └────────────┬───────────┘
                        │ reads/writes PGDATA
                        ▼
           ┌────────────────────────┐
           │ named volume pgdata    │
           │ PG_VERSION = 16        │
           │ data files + WAL       │
           └────────────────────────┘

               Independent backup:
           pg_dump -Fc → archive file
                           │
                compatible pg_restore
                           ▼
                   new target DB
```

Three layers to record separately:

1. **Image and runtime:** image name/tag, image ID/digest if available, OS/architecture, PostgreSQL server version, and installed extensions.
2. **Physical data:** PGDATA in a named volume or physical base backup, major version via `PG_VERSION`, and matching control/WAL metadata.
3. **Logical data:** SQL file or `pg_dump` archive, archive format, `pg_dump` version that created it, `pg_restore` version reading it, and required SQL/extensions/roles/collations at target.

**Changing an image does not automatically convert data.** Compose can recreate the container from a new image while continuing to mount the **same volume**. If PostgreSQL major version changes, the new server typically refuses to read the old cluster; manually editing `PG_VERSION` **does not** transform internal files, catalogs, WAL, or index structures.

### Questions to Answer Before Every Restore

| Question | Required Evidence | Why Does It Matter? |
| --- | --- | --- |
| What image is actually running? | `docker inspect` on container, recorded image ID and tag/digest | YAML may have been edited without recreating the container |
| What is the actual PostgreSQL server version? | `SHOW server_version`, `SHOW server_version_num` | An image tag does not replace querying the running server |
| What major format is on the volume? | `PGDATA/PG_VERSION`, PostgreSQL metadata | A newer major image cannot automatically read an older major data dir |
| What kind of backup is it? | Physical base backup/PGDATA vs. logical SQL/custom archive | Compatibility rules and restore procedures differ completely |
| Which tool created the logical dump? | `pg_dump --version`, archive header | An overly old client cannot properly handle a newer server |
| Which tool reads the archive? | `pg_restore --version`, test `--list` | An older tool may fail to understand archives from newer versions |
| Does target DB already hold data? | Inventory/project/volume/schema and write approval | Restore can create, overwrite, or drop objects |
| Does target have matching roles, extensions, and locale? | Target server catalog/configuration | Restoring a valid file can still fail or change semantics |

## 2. Distinguishing Image Tags, Image Digests, Server Versions, and `PG_VERSION`

### An Image Tag Is a Reference Name, Not Strong Version Proof

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
```

`postgres:16-alpine` expresses that you want the **PostgreSQL major 16** line on an Alpine variant, yet this tag can be updated over time to point to newer minor releases or base images. Two people pulling the same tag at different times may get **different image IDs/digests**. Tags like `latest` or `postgres:alpine` can even jump major versions silently, making them unsuitable as the recovery anchor for persistent volumes.

In environments demanding strict reproducibility, pair a clear upgrade policy with **pinned image digests** and store approved manifests/release records. Pinning a digest reproduces the exact image artifact, though it **does not automatically prove** extension compatibility or accurate data restore.

### Four Ways to Inspect an Exact Version

```bash
# (1) Which image created the container? Fetch real ID from ps -q db.
docker compose -p restore-src -f compose.yaml ps -q db

# Replace CONTAINER_ID with the observed value; do not run literal placeholder.
docker inspect CONTAINER_ID \
  --format 'configured={{.Config.Image}} image_id={{.Image}}'

# (2) What metadata does the daemon hold for the image?
docker image inspect postgres:16-alpine \
  --format 'os={{.Os}} arch={{.Architecture}} digests={{json .RepoDigests}}'

# (3) Binary version inside the actual container
docker compose -p restore-src -f compose.yaml exec -T db \
  postgres --version

# (4) Server version reported over SQL
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c 'SHOW server_version;'
```

`docker inspect .Config.Image` reports the image name saved when creating the container; `.Image` is the exact image ID. `RepoDigests` may be empty for locally built images or when metadata is absent, so never fabricate a digest. Docker Engine's `ServerVersion` from `docker info` is **not** the PostgreSQL version inside the container.

To inspect the physical data format of the existing cluster:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION
```

With a newly initialized PostgreSQL 16 and the mount target used in the lab below, expected content:

```text
16
```

**Critically important:** `PG_VERSION` is purely an indicator of the major data format, **not a version conversion tool**. Never open the file and change `16` to `17` to “fix an error.” A reliable restore must follow database-supported procedures.

## 3. Two Backup Categories with Completely Different Compatibility Rules

| Property | Physical Backup / PGDATA / WAL | Logical Backup via `pg_dump` |
| --- | --- | --- |
| Contents | Cluster internal files, catalogs, WAL per snapshot/base-backup method | Schema, data, SQL/database objects exported |
| Format nature | Tightly coupled to PostgreSQL major version and physical environment | Represented at SQL/archive level for logical restore/migration |
| Typical tools | `pg_basebackup`, PITR/WAL archive, **consistent** storage snapshot | `pg_dump`, `pg_dumpall`, `pg_restore`, `psql` |
| Recovery method | Create/restore data dir for compatible binary; replay WAL if needed | Create target DB, then run SQL or `pg_restore` to rebuild objects |
| Changing PostgreSQL major | **Cannot** simply attach old PGDATA to a newer image | Common strategy for upgrading to a newer major version; verify SQL/extensions |
| Consistency while server runs | Must use PostgreSQL-supported backup/snapshot method | `pg_dump` takes a consistent logical snapshot within the dumped DB scope |
| Cluster-wide roles / tablespaces | Included in physical cluster | Single-DB `pg_dump` file **does not include all global roles/tablespaces** |
| Selective schema backup | Unsuitable for extracting a single schema | Supports `pg_dump -n lab_data`, minding external dependencies |
| Previewing contents | PostgreSQL/backup metadata tools | `pg_restore --list` for custom/tar/directory archives |
| Safe test recovery | Isolated test cluster/volume/host | New database, separate project/volume, SQL verification |

### Physical: Major Compatibility and Strict Consistency Requirements

`/var/lib/postgresql/data` in the official PostgreSQL 16 image holds the physical cluster. If a backup is a valid PostgreSQL 16 physical copy, recovery normally requires compatible PostgreSQL 16 binaries, complete WAL components, and matching platform/filesystem/extension conditions. Newer minor releases **within the same major** are generally supported upgrade paths by PostgreSQL, though release notes and testing remain necessary; never assume minor downgrades or switching libc/architecture arbitrarily is safe.

**Never** run `tar -czf data.tar.gz /var/lib/postgresql/data` on a **running database** and treat it as a consistent physical backup. Copying files across varying timestamps yields unrecoverable data images. Use `pg_basebackup`, WAL archiving/PITR, dedicated PostgreSQL backup tools, or database-supported consistent snapshots. Stopping the DB cleanly via `docker compose stop db` enables an approved cold copy workflow, though ownership, metadata, WAL, and restore verification still apply.

### Logical: Tool Compatibility and Newer SQL/DDL Take Center Stage

A `pg_dump -Fc` output is a **custom archive**, not a PGDATA directory. `pg_restore` reads the archive and issues SQL or connects to the server to rebuild objects/data. Following normal upgrade paths, a logical dump from an older server can restore onto a newer server; **the reverse—from newer server to older server—is not supported by default**.

Key rule: `pg_dump` **cannot dump a server with a higher major version than itself**. Use a `pg_dump` matching or newer than the source server per PostgreSQL's supported matrix. For `pg_restore`, the tool version must understand the archive format created by `pg_dump`; an older tool can fail with `unsupported version in file header`.

Even when the tool reads the archive cleanly, SQL statements may depend on **extension versions, roles, collations, encodings, privileges, data types, cross-schema objects, or PostgreSQL features**. Thus, `pg_restore --list` succeeding **is not** proof that restore will succeed.

## 4. Image–Backup–Restore Decision Matrix

| Data Source | Target / Tool | Initial Assessment | Safe Action |
| --- | --- | --- | --- |
| PGDATA major `16` | Compatible PostgreSQL `16.x` image | Same major; typically suitable in-place path | Check release notes, back up, test on a clone before minor bump |
| PGDATA major `16` | PostgreSQL `17.x` image mounting **same volume** | **Directly incompatible** | Keep volume 16 untouched; follow `pg_upgrade` runbook or logical dump → **new** DB 17 |
| PGDATA major `17` | PostgreSQL `16.x` image | **Direct read unsupported** | Restore from proper-major backup or valid rollback plan |
| Custom archive from `pg_dump 16` | `pg_restore 16` → server 16 | Simple lab path | Restore to new DB; assert schema/data/permissions |
| Custom archive from `pg_dump 16` | `pg_restore 17` → server 17 | Viable major-upgrade path | Verify extensions, DDL, locales, integration tests |
| Custom archive from `pg_dump 17` | `pg_restore 16` | Older tool may fail to read archive or hit SQL incompatibilities | Do not treat as rollback; use supported backup/conversion path |
| Source server major 17 | `pg_dump 16` | Backup client **too old** | Use `pg_dump 17` or a supported newer client |
| Plain-text SQL dump | `psql` into different major | No archive header barrier, still carries SQL risks | Review DDL/extensions, test on fresh DB, verify results |
| Logical PostgreSQL backup | MySQL/MariaDB image | **Different database engine/format** | Needs dedicated migration solution, never direct image swap |

This table shows **typical compatibility directions**, not a blanket claim that every minor/platform/extension pair works out of the box. Reliable upgrades require an **application and extension compatibility matrix**, release notes, restore rehearsals, and rollback plans.

### Three Pairs of Concepts Easily Confused

1. **Image tag version ≠ running server version.** Editing `compose.yaml` without recreating the container leaves the old binary running.
2. **Having a named volume ≠ having a valid physical backup.** A live named volume is just primary storage; recovery from host loss requires a consistent copy in a separate failure domain.
3. **Readable archive ≠ application-usable data.** Restore commands can exit 0 while missing roles, extensions, indexes, matching collations, or while clients connect to the wrong DB/project.

## 5. Safe Lab: Two Compose Projects and Two Independent Volumes

We will use **one Compose file** to run two **separate** PostgreSQL 16 clusters on a test Docker Engine, then stream a dump through the CLI host from source to target:

```text
                       Docker CLI Host
                    backups/lab_data.dump
                       ▲             │
                pg_dump -Fc          │ pg_restore
                       │             ▼
   ┌────────────────────┐      ┌────────────────────┐
   │ project restore-src│      │ project restore-dst│
   │ db: PostgreSQL 16  │      │ db: PostgreSQL 16  │
   │ pgdata (source)    │      │ pgdata (new target)│
   │ isolated network   │      │ isolated network   │
   └────────────────────┘      └────────────────────┘

  No shared volumes; no published host ports.
  Source is never overwritten during restore testing.
```

**Lab prerequisites:** Docker Compose V2 / Engine in a dedicated learning or QA environment; ability to pull `postgres:16-alpine`; Bash/Zsh/WSL2 shell to preserve binary bytes during redirection; disk capacity for two named volumes. On Windows PowerShell 5.1, stdout redirection of native programs **can alter binary bytes**; use Bash/WSL2 or a platform-verified binary-safe mechanism instead of copying `>`/`<` commands verbatim there.

### 5.1. Lab File Structure

```text
image-restore-lab/
├── compose.yaml
├── backups/
│   ├── lab_data.dump          # appears after pg_dump
│   └── lab_data.dump.sha256   # appears after checksum generation
└── secrets/
    └── db_password.txt
```

From the new lab folder, using Bash/Zsh/WSL2:

```bash
mkdir -p backups secrets
printf 'restore-lab-password-only\n' > secrets/db_password.txt
```

**Never commit** real passwords or backups containing real data to Git. In this lab, the fixed password string is strictly an instructional example. Production backups require data classification, encryption, restricted read access, retention, and off-host copy controls.

### 5.2. Write Complete `compose.yaml`

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab_admin
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_admin -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

  client:
    image: postgres:16-alpine
    profiles: ["tools"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: appdb
      PGUSER: lab_admin
    secrets:
      - db_password
    networks:
      - data_net
    depends_on:
      db:
        condition: service_healthy
    command: ["psql", "--version"]

networks:
  data_net:
    internal: true

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Why this configuration fits the restore goal:**

- Both `db` and `client` use PostgreSQL major `16` so the client tool understands the lab server and archive.
- `client` only starts when explicitly targeted; profile `tools` keeps it out of `up -d db`.
- Without `ports`, two DBs across two projects can both listen on container port `5432` on **separate networks** without host port collisions.
- `pgdata` is a **per-project** managed named volume. Projects `restore-src` and `restore-dst` normally create distinct `restore-src_pgdata` and `restore-dst_pgdata`; avoid `external: true` or fixed `volumes.name`.
- `data_net.internal: true` restricts traffic to project services. It is not a full sandbox if daemon/credentials grant broader access.
- `POSTGRES_PASSWORD_FILE` only bootstraps credentials when PostgreSQL initializes a **new cluster**; modifying the secret file on an existing cluster does not rotate the role's password.
- Healthcheck `pg_isready` only verifies the server accepts connections—**not that tables restored, app passwords work, or data is accurate**. We run separate SQL assertions below.

**Important:** `POSTGRES_USER=lab_admin` creates a bootstrap role with cluster admin privileges for the lab. Real environments should separate administrative and least-privilege application roles, backing up globals/GRANTs appropriately.

### 5.3. Preflight Before Creating Two Volumes

```bash
docker context show
docker compose version
docker compose -p restore-src -f compose.yaml config --quiet
docker compose -p restore-dst -f compose.yaml config --quiet
docker compose ls --all
```

Before running, verify the Docker context/daemon is indeed a **lab machine** and that project names `restore-src`/`restore-dst` do not belong to someone else or another workload on that daemon. `config --quiet` checks the Compose model; it **does not** validate volume ownership or prove the environment is test-only.

### 5.4. Start Source and Create Sample Data

```bash
docker compose -p restore-src -f compose.yaml up -d db
docker compose -p restore-src -f compose.yaml ps -a
```

Wait for DB to be healthy. Then create a **dedicated schema `lab_data`** so the lab's logical dump does not depend on restoring cluster globals, owners, or objects in `public`:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'CREATE SCHEMA IF NOT EXISTS lab_data;'

docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'CREATE TABLE IF NOT EXISTS lab_data.restore_probe (id integer PRIMARY KEY, marker text NOT NULL);'

docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_data.restore_probe (id, marker) VALUES (1, 'source-row-A'), (2, 'source-row-B') ON CONFLICT (id) DO UPDATE SET marker = EXCLUDED.marker;"
```

Verify source data:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

Expected:

```text
 id |    marker
----+--------------
  1 | source-row-A
  2 | source-row-B
```

This is a **lab fixture**, not sensitive data. If reusing an old volume, other data may exist; do not delete volumes merely because a test failed a precondition. Use a fresh test project or confirm test data reset is permitted.

## 6. Capture a “Version Profile” Before Exporting Backup

Before taking a backup, capture enough metadata so someone else knows **which binaries are needed to restore**. These commands target the `db` container of `restore-src`:

```bash
# Actual PostgreSQL server version
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -At \
  -c "SELECT current_setting('server_version'), current_setting('server_version_num');"

# Versions of dump/restore tools inside the container
docker compose -p restore-src -f compose.yaml exec -T db \
  pg_dump --version

docker compose -p restore-src -f compose.yaml exec -T db \
  pg_restore --version

# Identify current physical cluster format
docker compose -p restore-src -f compose.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION
```

Expect both server and tools on line `16.x`, and `PG_VERSION` printing `16`. Check the actual image ID via `docker compose ps -q db` followed by `docker inspect` as shown in Section 2. If the tag was updated between pulls, minor versions may differ while major stays 16 in this lab.

### Metadata to Accompany Backups in Real Operations

| Attribute | Lab Example | Why It Matters on Restore |
| --- | --- | --- |
| Snapshot timestamp | Timestamp when dump succeeded | Estimates data age / RPO |
| Origin | Docker context + project `restore-src` + DB `appdb` | Prevents restoring into wrong DB |
| Image | `postgres:16-alpine` + image ID/digest | Reproduces compatible tools/runtime |
| PostgreSQL server major/minor | `16.x` / `PG_VERSION=16` | Guides physical restore vs. logical migration |
| Dump tool | `pg_dump 16.x` | Assesses archive format and source compatibility |
| Archive format | PostgreSQL `custom` | Selects `pg_restore` rather than `psql -f` |
| Dump scope | Schema `lab_data`, no globals | Indicates if other roles/extensions/schemas are needed |
| Encoding, locale, collation | Read from catalog/database config | Affects sorting/comparisons/indexes |
| Extensions and versions | `pg_extension` | Target needs matching packages/extensions |
| Backup hash | SHA-256 of dump file | Detects altered copies |
| Restore test outcome | Job ID, target DB, assertions | Proves the backup is usable |

**Never record sensitive values** such as passwords or private keys in metadata or reports; record only technical identifiers and protect paths and logs per policy.

## 7. Export a Logical Backup via `pg_dump -Fc` and Inspect the Archive

### 7.1. Dump the Lab Schema into a Custom Archive

From the folder holding `compose.yaml`, in **Bash/Zsh/WSL2**:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  pg_dump -U lab_admin -d appdb \
  --format=custom --schema=lab_data \
  --no-owner --no-acl > backups/lab_data.dump
```

Breakdown:

- `exec -T` disables pseudo-TTY so **the binary archive is not corrupted** when streamed over stdout.
- `pg_dump` runs **inside the source DB container**, matching the source server's major version. It connects via the lab image's local Unix socket; under stricter auth rules, supply valid credentials.
- `--format=custom` is equivalent to `-Fc`; target must read it with `pg_restore`, **never** pass it directly to `psql -f`.
- `--schema=lab_data` exports only this schema and its objects/data. Cross-schema dependencies (extensions, roles, foreign objects…) **may be omitted**.
- `--no-owner --no-acl` lets the lab restore under `lab_admin` on the new target without requiring source owners or GRANTs. **Do not use these flags thoughtlessly in production** when ownership/ACLs must be preserved.
- `> backups/lab_data.dump` is handled by the **shell running the CLI**. If the Docker daemon is remote, the backup file lands on the client/runner executing redirection, not automatically on the PostgreSQL host.

**Critical trap:** If `pg_dump` fails yet the shell already created a 0-byte or truncated target file, **never treat file existence as a successful backup**. Check the command exit code, reasonable size, header, and ideally test-restore. In CI scripts, enable `set -e` / check exit codes and capture errors in protected logs without leaking data.

### 7.2. Inspect Metadata with `pg_restore --list`

We have the `client` service on the same major 16. Run a one-off container passing the archive over stdin:

```bash
docker compose -p restore-src -f compose.yaml \
  run --rm -T --no-deps client pg_restore --list \
  < backups/lab_data.dump
```

Typical output looks similar to:

```text
;
; Archive created at ...
;     dbname: appdb
;     TOC Entries: ...
;     Format: CUSTOM
;     Dumped from database version: 16.x
;     Dumped by pg_dump version: 16.x
;
; ... SCHEMA - lab_data ...
; ... TABLE lab_data restore_probe ...
; ... TABLE DATA lab_data restore_probe ...
```

**Do not hardcode the entire output**: versions, timestamps, TOC counts, and formatting vary by PostgreSQL release. Look for **custom format**, source/tool versions, and expected objects/table data.

`pg_restore --list` confirms the archive is valid enough to read its **table of contents**; it **does not verify the full payload is uncorrupted**, does not connect to target, and does not prove data is queryable after restore. It is a good preflight check, **not a substitute for a restore drill**.

### 7.3. Record and Verify Checksums on Transfer

```bash
sha256sum backups/lab_data.dump > backups/lab_data.dump.sha256
sha256sum -c backups/lab_data.dump.sha256
```

Expect `OK` if bytes remained intact. When transferring through object storage or a backup server, compute the hash at source and compare on the received copy to detect unintended changes. SHA-256 does not prove a PostgreSQL archive is **business-consistent**, and a hash file sitting beside the backup **cannot prevent malicious tampering**; enforce access controls, integrity/signatures, and retention.

## 8. Restore into a **New** Compose Project and Volume

### 8.1. Create an Isolated Target

To avoid overwriting source data, reuse **the same Compose file** with a different project name:

```bash
docker compose -p restore-dst -f compose.yaml up -d db
docker compose -p restore-src -f compose.yaml ps -a
docker compose -p restore-dst -f compose.yaml ps -a
```

Expect both databases `healthy` on two distinct named volumes. You can verify:

```bash
docker volume inspect restore-src_pgdata
docker volume inspect restore-dst_pgdata
```

Without `ports`, they do not collide on host port `5432`. Each project gets its own project-scoped network; source and target **do not** see each other via service DNS `db`. This establishes a restore testbed **without altering or overwriting source**.

**Safety check:** Before restoring, confirm `restore-dst` belongs to the lab and the target database **contains no data needing preservation**. `-p restore-dst` is not absolute protection if pointed at the wrong context/daemon or if another job reused that project name.

### 8.2. Check Target Server and Choose Compatible Tools

```bash
docker compose -p restore-dst -f compose.yaml exec -T db \
  postgres --version

docker compose -p restore-dst -f compose.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION

docker compose -p restore-dst -f compose.yaml exec -T db \
  pg_restore --version
```

With a fresh volume and the right lab image, expect target major `16` across the binary, archive reader, and PGDATA. If `PG_VERSION` is not `16` or the target volume holds unknown data, **do not force restore**; inspect the project, mounts, and inventory.

### 8.3. Restore the Archive into Target `appdb`

Because `POSTGRES_DB: appdb` created an empty database on target during bootstrap, restore schema `lab_data` into it:

```bash
docker compose -p restore-dst -f compose.yaml exec -T db \
  pg_restore -U lab_admin -d appdb \
  --no-owner --no-acl --exit-on-error \
  < backups/lab_data.dump
```

In this lab, this is the **first restore into a fresh target**, so `--clean` is unnecessary. The command must return exit code `0`. `--exit-on-error` stops immediately on SQL errors rather than logging a cascade of errors and returning a confusing status.

**Do not blindly re-run the exact command against a DB that already has the schema:** a second run will error on existing objects. `pg_restore --clean --if-exists` actively drops objects listed in the archive, which is dangerous if the target is not genuinely disposable. The safest practice is **using a fresh target project/volume per restore run**, or explicitly dropping/recreating an **owned test database** after verifying scope.

### 8.4. Verify Data After Restore, Not Just Healthchecks

```bash
docker compose -p restore-dst -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'

docker compose -p restore-dst -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT count(*) AS restored_rows FROM lab_data.restore_probe;'
```

Expect exact markers `source-row-A` and `source-row-B`, and `restored_rows=2`. Compare with the same query on source:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

If target returns both rows accurately, you have **proof that the lab schema's data restored**. Still, that is not full production recovery: the lab did not back up the whole cluster, roles, tablespaces, extension dependencies, WAL, or the application. Real stacks spanning multiple DBs/services/queues need a cross-component consistency plan.

### 8.5. Verify Target Persistence Across Container Lifecycle

```bash
docker compose -p restore-dst -f compose.yaml down
docker volume inspect restore-dst_pgdata
docker compose -p restore-dst -f compose.yaml up -d db

docker compose -p restore-dst -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

Expect markers to remain because named volumes are not deleted by ordinary `down`. This proves **data persistence inside the volume on the same daemon**—not that a backup exists off-host or survives disk failure.

## 9. When a Major Upgrade Is Needed: Logical Restore to a Fresh PostgreSQL 17

Suppose the goal is upgrading the application from PostgreSQL 16 to 17. **Do not** change `db.image` in `restore-src` to `postgres:17-alpine` while mounting **`restore-src_pgdata`** holding a 16 cluster. PostgreSQL 17 will not convert a 16 directory into 17; the version mismatch error is proper data-protection behavior.

### Controlled Major-Upgrade Lab Scenario

1. Leave source project `restore-src` untouched on PostgreSQL 16 and its volume.
2. Create a **copy** of `compose.yaml` for the test target, e.g., `compose.pg17.yaml`.
3. In the copy, update **both** `db.image` and `client.image` to `postgres:17-alpine`. Keep the network/volume/secret structure, using a **new** project name `restore-v17`.
4. Start the new target database; verify `postgres --version` and `PG_VERSION=17`.
5. Use `pg_restore` version 17 on target to read the archive created by `pg_dump` 16.
6. Check schemas, row counts, query plans/index behavior, extensions/locales/collations, and run application tests.
7. Cut over only after verified backups and an appropriate rollback plan. Never delete the 16 volume prior to acceptance.

The snippet below shows **only the two changed `image` fields** in the copied file, not a full Compose file:

```yaml
services:
  db:
    image: postgres:17-alpine
  client:
    image: postgres:17-alpine
```

After creating the **complete `compose.pg17.yaml`** as described above:

```bash
docker compose -p restore-v17 -f compose.pg17.yaml config --quiet
docker compose -p restore-v17 -f compose.pg17.yaml up -d db
docker compose -p restore-v17 -f compose.pg17.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION

docker compose -p restore-v17 -f compose.pg17.yaml exec -T db \
  pg_restore -U lab_admin -d appdb \
  --no-owner --no-acl --exit-on-error \
  < backups/lab_data.dump

docker compose -p restore-v17 -f compose.pg17.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

In a simple system without special extensions, restoring 16 → 17 into a new DB is a **sound way to rehearse a logical upgrade**. However, never assume every business schema restores seamlessly: objects using older extensions, internal functions, locales/collations, or behavior changed across major versions may need migrations.

### `pg_upgrade` Is a Distinct Path, Not a Tag Swap

PostgreSQL provides `pg_upgrade` for major upgrades using both old and new binaries with required checks and transformations per product documentation. Production upgrades also involve extension checks, cluster versions, data paths, disk space, downtime/cutover, and rollback planning. It is **completely different** from pointing a newer image directly at old PGDATA. In this lesson we choose **logical dump/restore to a fresh volume** because it is easier to observe and gives learners clearer safety boundaries.

Specifically, rolling back after the application **has written data to server 17** is not as simple as running PostgreSQL 16 again against the 17 volume. Rollback requires a data strategy: keep source snapshots/backups, limit writes during cutover, reconcile changes, or use a product-supported reverse-migration plan. Never promise “changing the tag back to 16” is a safe rollback.

## 10. Extensions, Collations, Encodings, and Architecture Are Also Compatibility Data

Even when source and target share the same major version, other layers can break restores or alter behavior.

### Extensions and Shared Libraries

A dump may contain `CREATE EXTENSION`, types, functions, or operators tied to extensions. On target:

- Extension packages and shared libraries might be **absent** in a fresh `postgres:16-alpine` or custom image.
- Extension versions may differ; newer versions might require `ALTER EXTENSION ... UPDATE` per compatibility docs.
- Extensions may depend on distro/libc, CPU architecture, or the PostgreSQL major ABI.
- An older extension might not support a newer major version, causing an upgrade to fail despite a valid archive format.

List source extensions with SQL:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c 'SELECT extname, extversion FROM pg_extension ORDER BY extname;'
```

This lab uses only PostgreSQL built-ins, but production must **record the extension list** and ensure the target image installs matching versions before restoring.

### Encoding, Locale, and Collation Affect Indexes and Sorting

Across Alpine (musl), Debian (glibc), or different OS releases, locale/collation behavior can vary. A database initialized under a different collation provider or version may produce unexpected sort orders or unique index behavior. On physical clusters, PostgreSQL can warn on collation version mismatches; depending on the case, you may need **`REINDEX`** or refreshing the collation version per docs **after evaluating impact**.

Inspect database configuration:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c 'SHOW server_encoding;'

docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c "SELECT datname, datcollate, datctype FROM pg_database WHERE datname = 'appdb';"
```

In real systems, also inspect collation providers (`libc`/ICU) and collation versions on supported PostgreSQL releases, especially when changing OS/image variants or major versions. **Never blindly run `REINDEX` or alter collations in production** without a backup, downtime/locking estimates, and an approved procedure.

### CPU Architecture, Endianness, and Image Platform

Images may be pulled for `amd64` or `arm64` depending on host and manifest. Logical SQL dumps are typically more portable across architectures, though data types, extensions, and encodings still require testing. **Physical backups are not portable across arbitrary architectures, endianness, or ABIs**. Docker supporting multi-architecture images **does not** mean PGDATA files can be swapped freely across platforms.

Record both the image digest/platform and `SELECT version()` output whenever restoring across developer laptops, CI runners, and remote production hosts.

## 11. Common Restore Errors and How to Diagnose Them

| Symptom | Possible Cause | Safe Action |
| --- | --- | --- |
| New PostgreSQL container fails to start with old volume | PGDATA major 16 vs. image major 17, or corrupted cluster data | **Never edit `PG_VERSION`.** Keep old volume, compare binaries/backups, pick valid migration |
| `database files are incompatible with server` | Physical cluster wrong major/format | Restore on matching major or execute a controlled upgrade |
| `pg_restore: unsupported version in file header` | `pg_restore` too old or corrupt archive | Compare dump/restore tool versions, check hash, use compatible tool |
| `pg_dump: server version mismatch` and tool aborts | `pg_dump` older major than server | Use `pg_dump` matching or newer supported major |
| `pg_restore --list` PASSES yet restore fails | SQL/role/extension/permission/locale error or dirty target | Inspect first SQL error via `--exit-on-error`, fix dependency, retry on fresh DB |
| `role "old_owner" does not exist` | Dump has owner/ACL missing on target | Restore globals/roles or apply **intentional** re-ownership |
| `extension ... is not available` | Target image lacks required extension package | Build/use target image with matching extension before restore |
| `schema "lab_data" already exists` | Second restore into uncleaned DB or colliding objects | Stop; confirm target is disposable, use fresh DB or explicit clean plan |
| Restore finishes yet row count = 0 | Dumped wrong DB/schema, `--schema-only`, or wrong table filter | Inspect archive TOC and query source/target |
| Source and target see same data then “mix” | Shared project name, external volume, or network | Check Docker context, `-p`, mount sources, volume labels, DB identity |
| `ps` healthy yet app reports missing tables | Healthcheck only ran `pg_isready`, restore missed schema | Assert tables/data with SQL, run integration tests |
| New DB initializes empty data instead of reading backup | Changed volume name, PGDATA path, or project/context | Locate proper volume/backup and mount metadata; avoid writing further |
| Collation/index warnings after switching from `postgres:16-alpine` | Changed locale provider/libc/ICU or extension ABI | Review release notes/collation versions and plan `REINDEX` |
| Dump file is 0 bytes or truncated | `pg_dump` failed, broken stream, or PowerShell altered bytes | Check exit code, byte-safe redirection, hash, and test restore |
| Slow restore or out of disk | Large data/indexes, insufficient WAL/temp/space | Assess capacity and monitoring before restore; never delete source volume |
| `down --volumes` wiped data volume by mistake | Cleanup on wrong project or scope | Halt changes, preserve evidence, follow backup/incident runbook; never prune further |

### Layered Diagnostic Flow

```text
Physical or logical archive?
   │
   ├── PGDATA / physical backup
   │      ├─ matching major and binary?
   │      ├─ consistent backup/snapshot + complete WAL?
   │      └─ matching platform / extensions / locale?
   │
   └── pg_dump custom / SQL
          ├─ backup metadata, checksum, readable TOC?
          ├─ pg_dump/pg_restore version supports archive?
          ├─ target DB/schema/roles/extensions ready?
          └─ restore exit 0 + SQL assertions + app E2E?
```

If you suspect a backup is unusable, **never use it to overwrite the source database**. Provision a fresh clone target, collect step-by-step diagnostic logs, and keep the original backup immutable.

## 12. Backup RPO/RTO, Reproducibility, and Limits of Image Pinning

Recovering a real Compose stack generally requires at least three artifact groups:

1. **Application and configuration:** Compose files/overrides, image digests, non-secret env vars, port/network mappings, and startup/healthcheck settings.
2. **Data:** consistent DB backups, required volumes, uploads/object storage, WAL/PITR data if applicable, and queue or external service data as needed.
3. **Identity and access:** secrets, roles, certificates, backup encryption keys, IAM/GRANTs, and approved distribution paths.

Having a database backup without its encryption key or compatible roles/extensions can still make recovery impossible. Conversely, having all Compose files and images without off-host data copies cannot recover from losing the disk holding PGDATA.

### RPO and RTO in the Context of Versions

- **RPO** is the maximum data loss in time the organization accepts. Yesterday's `pg_dump` does not contain today's transactions. If a lower RPO is needed, evaluate WAL archiving/PITR or replication along with corresponding consistency requirements.
- **RTO** is the target time to restore operations. It includes pulling the right image, provisioning host/volumes, building networks, supplying secrets, restoring the DB, verifying schema, and resuming traffic. An incompatibility between image 17 and PGDATA 16 can blow past RTO even when the backup data is intact.
- **Restore drills** on isolated targets must measure both duration and data/app correctness—not merely show `pg_dump completed` on a dashboard.

### Version Manifest Accompanying Every Backup

A manifest can record:

```yaml
# Illustrative governance metadata, NOT a Compose file.
backup_type: postgres-custom-archive
source_db: appdb
source_schema: lab_data
source_server_major: 16
dump_tool_major: 16
archive_file: lab_data.dump
restore_test_target_major: 16
restore_test_result: PASS
image_reference: postgres:16-alpine
# Store actual image digest and checksum after verification.
```

Record `PASS` only after an actual restore drill with assertions finishes; in this lesson, the manifest is an **illustrative template**, not output from running Docker. In production, add timestamps, creator/job ID, real digest/checksum, backup scope, encryption/retention, server settings, and E2E results per procedure.

## 13. Safe Image Transition Workflow When Data Already Exists

Changing `image:` on a stateful service must be treated as a **data change**, not just an application image swap:

1. **Pre-change inventory:** image ID/digest, server version, `PG_VERSION`, volume source/size, extensions, database roles, encoding/locale, and disk space.
2. **Define upgrade scope:** minor within same major, new major, distro/platform swap, or extension update. Each carries distinct risks.
3. **Determine valid backup types:** logical archives can restore forward; physical backups must match binary/major, WAL, and platform.
4. **Preserve source:** keep independent backups and source state long enough for rollback; never edit PGDATA directly or run `down --volumes`.
5. **Create a new target:** dedicated Compose project/volume for restore rehearsal; never attach production external volumes.
6. **Use version-appropriate tools:** `pg_dump`/`pg_restore`/`pg_upgrade` per product docs and compatibility rules.
7. **Verify beyond CLI exit codes:** data counts/logical hashes, constraints, indexes, permissions, extensions, app queries, and traffic smoke tests.
8. **Controlled cutover:** manage writes, connection draining, replication catch-up or downtime; record actual RPO/RTO.
9. **Planned rollback:** know which data copy is authoritative and how post-cutover writes are handled; never just revert the image tag.
10. **Cleanup after acceptance:** remove test volumes/backups per retention and ownership; never prune the entire daemon or delete source early.

### Checklist Before Editing `image:`

| Check | Question to Answer |
| --- | --- |
| Image | Will the tag change minor, major, base distro, or architecture? Is the digest approved? |
| Server | What are current `SELECT version()` and `server_version_num`? |
| Volume | What is `PG_VERSION`, and is the PGDATA mount target exact? |
| Extensions | Does the target image have compatible libraries, migration scripts, and required versions? |
| Backup | Physical or logical? Is there an off-host copy, verified hash, and passing restore drill? |
| Tooling | Are `pg_dump`/`pg_restore`/`pg_upgrade` the right major and supported for this transition? |
| Data | Are roles, GRANTs, encoding, locale, indexes, sequences, schemas, and globals accounted for? |
| Cutover | Who stops writes, verifies app E2E, and authorizes rollback? |
| Cleanup | Do any commands touch `down --volumes` or external volumes without authorization? |

## 14. CI Restore Testing Without Touching Real Data

A backup/restore test pipeline should:

- Use a test-environment Docker daemon/runner with a unique project name per job; never mount production PGDATA or use production cloud/DB credentials.
- Pull approved image/tool versions from the registry; log actual image IDs/digests rather than just `latest`.
- Spin up a source fixture with deterministic schema and data, run `pg_dump` with a compatible binary, and verify exit codes.
- Compute checksums, check archive headers, and store backups in a protected artifact store if testing across environments.
- Spin up a **new** target on a separate volume, restore with the right tool version, and fail fast on SQL errors.
- Assert results with SQL and exercise an app flow against the target DB; verify roles, extensions, and privileges when in scope.
- Run a **negative test**: try reading an incompatible test backup with an overly old tool inside a sandbox to confirm the pipeline does not false-pass; **never** test major mismatches on real PGDATA.
- Save secret-free evidence, measure restore duration, and evaluate against target RTO/RPO.
- Clean up only job-owned volumes/projects; never run `docker volume prune` on a shared daemon.

### Minimum Pass/Fail Criteria for the Lab

| ID | Check | PASS Condition |
| --- | --- | --- |
| V-01 | Source binary/version | PostgreSQL server major 16 and `PG_VERSION=16` |
| V-02 | Archive | `pg_dump` exits 0, non-empty file, `pg_restore --list` readable |
| V-03 | Transfer integrity | SHA-256 hash of received file matches source file |
| V-04 | Target isolation | `restore-src_pgdata` and `restore-dst_pgdata` are separate volumes |
| V-05 | Restore | `pg_restore --exit-on-error` exits 0 on fresh target |
| V-06 | SQL data | Exactly 2 markers with expected IDs and values |
| V-07 | Persistence | `down/up` on target preserves both markers |
| V-08 | Cross-major rehearsal | Fresh target 17 reads archive 16; SQL/app assertions pass if supported |
| V-09 | Safety | Source never deleted, overwritten, or accidentally changed PGDATA major |

**Distinguishing outcomes:** `docker compose ps` reporting `healthy` reflects only the configured healthcheck; a brand-new, empty PostgreSQL 17 can also report `healthy` even though **no data was restored**. `pg_restore` exiting `0` proves only that the tool threw no errors; **SQL and application-level verification** prove the data is usable.

## 15. Debunking Common Misconceptions

**“I pinned `postgres:16-alpine`, so I can restore any PGDATA 16 on any machine.”** Not necessarily. Matching major version is critical, yet architecture, OS, libc, collation, extensions, WAL, and backup method can still differ. Pin digests and test restores in a target-equivalent environment.

**“The new image is 17; I just need to edit `PG_VERSION` from 16 to 17.”** Never. That file only records the major marker; editing text does not migrate catalogs, WAL, or data formats. Use `pg_upgrade` or a logical migration to a new 17 cluster following supported procedures.

**“Docker named volumes survived `down`, so I have a backup.”** No. Volumes only persist data across container lifecycles; disk failure, accidental deletion, or host loss still destroys data. You need independent backups and restore drills.

**“`pg_restore --list` opened the dump, so all my data is safe.”** No. Reading the TOC does not validate the full payload, privileges, extensions, indexes, or application behavior. Perform an actual restore and verify data.

**“I can run `pg_dump 15` against server 16 and restore into server 17.”** Not per `pg_dump` rules: clients do not support dumping servers of a higher major version. Use `pg_dump 16` or an appropriate newer version.

**“A PostgreSQL 17 dump is guaranteed to restore into PostgreSQL 16 if I use `pg_restore 17`.”** No. A tool reading the file does not make newer server SQL and data types backward-compatible with an older server. Major rollbacks require an explicit strategy.

**“Source and target both use container port 5432, so they will collide.”** Not when neither database publishes a host port; each container has its own network namespace, and each project has its own network and service DNS.

**“`--no-owner --no-acl` is convenient, so I should always enable it in production restores.”** No. It strips real ownership and GRANT semantics. Use it only when target permission architecture is planned and privileges are explicitly re-applied.

**“I have the dump file, so I don't need to record image/tool versions.”** That slows incident investigation and risks trial-and-error during recovery. Useful backups always record origin, format, versions, and compatibility test status.

## 16. Checklist Before Declaring “Data Has Been Restored”

- [ ] Verified Docker context/daemon and project names for both source and target.
- [ ] Recorded **image tag, image ID/digest, architecture, and PostgreSQL server version** before backup/upgrade.
- [ ] Distinguished PGDATA/physical backups from SQL/plain/custom archives.
- [ ] Read `PG_VERSION` on the real volume when handling physical data; **never edited it manually**.
- [ ] On major changes, never attached a PostgreSQL 16 volume directly to a 17 image as an “upgrade.”
- [ ] Selected `pg_dump` no older than the source server; ensured `pg_restore` can read the archive.
- [ ] Accounted for extensions, roles, ACLs, schema dependencies, encoding, collation, and platform.
- [ ] For physical backups, used `pg_basebackup`/consistent snapshots/WAL properly—never arbitrary live PGDATA copies.
- [ ] Logical backup exited cleanly, remained byte-intact, and had its hash verified.
- [ ] `pg_restore --list` succeeded, followed by a **test restore** on a separate target.
- [ ] Target database/volume is fresh or authorized for overwrite; never passed `--clean` on unverified targets.
- [ ] Asserted SQL/row counts/markers post-restore and tested the application against the target DB.
- [ ] Checked extension ABI and locale/collation/index semantics on major/distro shifts.
- [ ] Kept off-host backups and measured restore drills against RTO/RPO targets.
- [ ] Prepared cutover, write controls, and post-version-change data rollback plans.
- [ ] Never used `down --volumes` or `prune` to “fix” a PostgreSQL container failing to start due to version mismatch.

### Self-Check Questions

**Q1:** The image runs `postgres:17-alpine`, while the volume contains `PG_VERSION=16`. Is changing `PG_VERSION` to 17 a quick fix? **No.** Preserve the volume, switch back to a compatible 16 binary, or use a major-upgrade process such as logical restore or `pg_upgrade`.

**Q2:** You have a custom archive created by `pg_dump 16`. Can you blindly use `pg_restore 15` without testing? **No, and it may fail** because older tools may not understand newer archive formats or SQL; pick a compatible tool, typically matching or newer per supported paths.

**Q3:** Two Compose projects `restore-src` and `restore-dst` share `compose.yaml` with logical volume `pgdata`. Is data shared by default? **No.** Managed volumes usually receive project prefixes; verify actual names and mounts rather than assuming.

**Q4:** `pg_restore --list` returns exit `0`, yet after restore the table lacks both markers. Can this be marked PASS? **No.** Readable metadata is only preflight; actual data and schemas must be asserted on target.

**Q5:** Does `pg_dump -n lab_data` save all cluster roles, tablespaces, and extensions outside the schema? **No.** Dumping one schema is a scoped subset, not a full cluster backup; inventory and restore external dependencies separately.

**Q6:** Why does `> backups/lab_data.dump` write on the CLI machine when `docker compose exec -T db pg_dump` targets a remote Engine? **Because shell redirection executes on the client host**, while `pg_dump` runs inside the container and streams data over stdout.

**Q7:** Is a `healthy` target PostgreSQL enough to prove a backup finished restoring? **No.** The `pg_isready` healthcheck succeeds even on an empty DB. Inspect restore logs, SQL assertions, and business E2E checks.

**Q8:** If data was restored from 16 to 17 and the app wrote new transactions on 17, can you roll back by setting `image` back to 16? **No.** Major 17 on-disk data cannot be read by major 16; you need a rollback/cutover strategy and write reconciliation.

**Q9:** A backup sits on the same hard drive as the Docker volume; what happens if that drive fails? **Both primary data and backup can be lost.** Keep backups off-host / in a separate failure domain and rehearse restores.

**Q10:** A PostgreSQL 16 dump reads cleanly on target PostgreSQL 17, yet a target extension is missing. Is the restore compatible? **Not yet.** Prepare the proper extension version and test schemas, functions, indexes, and the application on target.

**Conclusion:** Restoring data in Docker Compose is not simply pulling an image and attaching a named volume. **Binary versions, PGDATA major formats, backup types, archive creation/reading tools, and data dependencies** must all be verified before bringing a system up. For PostgreSQL, distinguish **physical backups needing matching clusters/binaries** from **logical dump/restore supporting major upgrades into a fresh database**. Record image/tool versions and checksums, restore into an isolated Compose project/volume, verify SQL/applications, and maintain rollback plans plus off-host backups. **A healthy container is not proof of accurate data recovery; a verified restore drill is the evidence that counts.**
