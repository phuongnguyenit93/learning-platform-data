# Volumes and Data

## Avoiding Mistaking Data Survival for Proof of a Backup

A Docker Compose learner might run **docker compose down**, bring the stack back up, and see PostgreSQL, Redis, or application data still intact. That observation proves data **survived a container replacement operation**, yet **does not prove a backup exists**. If the volume is deleted, the Docker disk fails, bad writes corrupt data, or ransomware encrypts the data directory, no independent recovery point necessarily exists.

This is a critical operational boundary in the **Volumes and Data** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module's goal is declaring and operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and troubleshooting so development or integration testing environments are reproducible. **Reproducibility of containers from images and Compose does not equal recoverability of business data generated inside containers.**

Core message throughout this lesson:

> **Surviving data proves persistence under the conditions tested; a backup is only trustworthy when you have a suitable copy independent of the failure origin and verified to be restorable.**

This lesson guides you through distinguishing persistence from backup; evaluating failures that volumes cannot protect against; running a PostgreSQL lab with a **named volume**; creating a logical dump via **pg_dump** and copying the artifact out of the volume; then restoring into **a separate Compose project** to verify the data. Steps are presented as a practical walkthrough and were not executed on a live Docker Engine while authoring this document.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **container writable layers**, **named volumes**, **bind mounts**, **backup artifacts**, and **recovery points**.
2. Explain why **restart**, **recreate**, **docker compose down**, or data surviving several restarts **does not prove recoverability after volume loss**.
3. Identify failure domains to defend against: accidental volume deletion, host/disk failure, logical corruption, ransomware, upgrade errors, and lost configs/secrets.
4. Define **RPO**, **RTO**, data scope, and criteria for a usable backup.
5. Create a PostgreSQL logical backup to a file independent of the named volume and manage artifacts using checksums, metadata, storage location, and access controls.
6. Test **restore** in an isolated Compose project, comparing restored data against the snapshot at backup time.
7. Distinguish a consistent database backup from raw-copying the data directory while the service is writing.
8. Choose safe cleanup practices rather than using **down -v** or **docker volume rm** reflexively.

### 2. What Do Volumes Solve, and What Do They Not Solve?

An image holds programs, libraries, and an initial filesystem to create containers. A container gets its own writable layer, yet that layer is normally **unsuitable for long-term business data**: when a container is removed and recreated, changes sitting solely in the old container's writable layer are not carried into the new container.

Docker volumes move data out of a single container's writable-layer lifecycle. In Compose, for example:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
~~~

PostgreSQL's **/var/lib/postgresql/data** path in this example sits on a **named volume**. When the `db` container is recreated using the same volume, previously written data remains usable. That is **persistence**: data outlives containers.

However, if the named volume remains on a failed host or storage system, recoverability can still be zero. A volume does not automatically keep historical versions prior to deletion, nor does it hold a copy on an independent storage location.

| Component | What it provides | What it does not guarantee by itself |
|---|---|---|
| **Container writable layer** | Space for processes to write unmounted files | Does not preserve data across container removal/recreation |
| **Named volume** | Data decoupled from writable layer, typically reused on recreate | Does not create historical snapshots, off-host copies, or restore points |
| **Bind mount** | Mounts host directory/file into container | Data can still corrupt, be deleted, or die with host; not a backup |
| **Image** | Packages application to launch new containers | Does not contain runtime database transactions inside volumes |
| **Healthcheck** | Probes basic process liveness/readiness signals | Does not prove backups exist or data can restore |
| **Backup artifact** | Exported/copied data produced for a defined recovery method | Still needs consistency, integrity, scope, permissions, and independent storage |
| **Restore test** | Evidence a specific recovery procedure works | Valid only for the tested version, dataset, and scenario |

**Remember:** A RAID disk, host-mounted volume, or data surviving restarts **can improve availability**, yet never solves recovering an earlier state before corruption or deletion. Nor does replication always replace backups: accidental deletes or bad transactions replicate straight to replicas.

### 3. Why Are "Data Still Exists" Tests Insufficient?

Suppose a database service runs in an integration testing environment. After writing data, you run:

~~~bash
docker compose down
docker compose up -d
~~~

Data staying intact is the expected outcome when the named volume is remounted. Yet that test only checks one path:

~~~mermaid
flowchart TD
    A["Write data to named volume"] --> B["Remove/recreate container"]
    B --> C["Remount the same old volume"]
    C --> D["Data is still readable"]
    D --> E["Valid conclusion: persistence works"]
    D -. "Does NOT imply" .-> F["Independent copy exists and restore is tested"]
~~~

Compare across failure scenarios:

| Scenario | Does data on current volume survive? | Are backups still needed? |
|---|---|---|
| **docker compose restart db** | Usually yes | Yes, to defend against other failures |
| **docker compose up --force-recreate db** with same named volume | Usually yes | Yes |
| **docker compose down**, then **up** same project | Named volume kept by default, so usually yes | Yes |
| **docker compose down -v** with project-managed volume | Can be deleted | **Yes**; need a restorable copy |
| Accidental table drop or bad migration | Volume exists, yet data is wrong | **Yes**, need a point before the mistake |
| Disk failure or lost Docker data-root | Local volume may be lost | **Yes**, ideally with a copy in another failure domain |
| Malware with write access to both volume and adjacent backup folder | Both live data and local copy can be damaged | Need appropriately isolated/protected copies |
| Database replicated to another node | Replicas may receive the same logical error | Need backups / point-in-time recovery per goals |
| Backup file created yet never restore-tested | Unknown if actually recoverable | **Must be verified** |

**Never draw a stronger conclusion from a test than what it actually measures.** A healthy healthcheck only proves the probe command passed at that moment. Data surviving recreate only proves the volume persisted across that recreate. Claiming "we have backups" requires additional evidence.

### 4. What Evidence Makes a Backup Trustworthy?

A backup workflow can be evaluated across layers:

1. **Concrete artifact exists:** dump files, snapshot sets, or backup objects exist in a known location.
2. **Right scope:** includes databases/tables, user data, uploaded files, and required metadata; omits no dependencies needed at restore.
3. **Consistent:** produced via a workload-appropriate mechanism. For live PostgreSQL, **pg_dump** for a single database uses a logically consistent snapshot; randomly copying files of an actively writing PostgreSQL instance provides no such guarantee.
4. **Independent of expected failure origins:** not merely a file sitting inside **the same volume** or on the same threatened disk.
5. **Verifiable integrity:** metadata/checksums and checks to detect missing, altered, or truncated files.
6. **Restorable:** a **restore test** ran in a separate environment verifying schema and key business data.
7. **Accessible during incidents:** required permissions, decryption keys, runbooks, compatible software versions, and accountable owners.
8. **Meets timing targets:** recovery point and restore duration satisfy agreed **RPO/RTO**.

For example, a **labdb.dump** file sitting in **./backups** on the same laptop is **a useful local backup artifact for testing restores**, yet **insufficient** to guarantee recovery if that laptop fails or is fully compromised. For critical data, store copies in an independent location with managed retention and access controls.

### 5. RPO, RTO, and the Gap Between "Having a File" and "Recovering"

Two metrics belong in operational requirements:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured as time between the recovery point and the failure. Backing up only once every 24 hours means an outage right before the next backup can lose nearly 24 hours of new data (absent WAL/replication for point-in-time recovery).
- **RTO (Recovery Time Objective):** target duration to return the service to usable condition after an incident. Having a backup file does not prove provisioning, downloading, restoring, migrating, testing, and switching traffic will finish within RTO.

Hypothetical example:

| Requirement | Design considerations |
|---|---|
| Max RPO **24 hours** | Consistent backup schedule matching 24h cadence, monitoring job success and lag |
| RPO **15 minutes** | Daily snapshots alone are insufficient; may need WAL archiving/PITR or equivalent |
| RTO **2 hours** | Measure actual time to provision infra, fetch backup, restore, migrate, test, and cut over traffic |
| Retain **30 days** of history | Retention policy and capacity, protection against accidental deletion, testing restores across points |
| Survive full host loss | Copies in a separate storage/failure domain from the source volume |
| Defend against malicious edits/deletes | Separated credentials, object lock/immutable retention where suitable, encryption, monitoring |

**Note:** These numbers only illustrate decision-making, not default guarantees of Docker Compose or PostgreSQL. Real systems require evaluating workload, data value, growth rate, security requirements, and cost.

### 6. Choosing Backup Mechanisms by Data Type

| Data type | Suitable backup approach | Avoid common pitfalls |
|---|---|---|
| PostgreSQL | **pg_dump/pg_restore** for logical backups; physical backups plus WAL for PITR needs | Do not casually **tar/cp** **PGDATA** while PostgreSQL writes |
| MySQL/MariaDB | Consistent dump or supported backup tools per engine and storage engine | Copying live data files without a consistent lock/snapshot |
| Redis | RDB/AOF per config and recovery needs; store artifacts/snapshots independently | Having AOF in the same volume does not mean off-host backups exist |
| Uploaded files on named volume/bind mount | File backups using snapshots/quiescing or coordinated state locking | Copying while apps write can yield inconsistent backups |
| Object storage | Versioning, replication, backups/exports per risk and retention | Replication does not automatically protect against logical errors/propagated deletes |
| Compose config, image refs, migrations, secrets | Version control with protection for source/config; vaults/secret stores with recovery for secrets | Backing up data without ability to rebuild exact images, roles, secrets, or schema versions may still prevent recovery |

In an app combining a **database + uploaded files**, backing up each component at different times can leave the database referencing files missing from the file backup, or vice versa. For cross-service consistency, design coordinated snapshot/transaction boundaries or write-pause steps.

### 7. Lab: The Named Volume Persists, Yet a Backup Is Needed to Restore

We set up two services:

- **db:** PostgreSQL 16 Alpine, data on named volume **pg_data**, using a local secret file for initialization password, with a healthcheck.
- **inspector:** PostgreSQL client image connecting to `db` via service name, proving data is readable across the Compose network and comparing source versus restore.

We will create table **ledger**, write value **100**, take a dump, update the source to **200**, then restore the dump into **an independent Compose project** to verify the recovery point remains **100**. This provides far stronger proof than merely running **down/up** and seeing the table still there.

#### 7.1. Prerequisites and Safety Boundaries

Requires Docker Engine running, Docker Compose v2, network access to pull images initially, a terminal, and an editor. Commands in this lesson target local lab or test environments holding no real data; **never run volume deletions, overwriting restores, or database upgrades on live production systems without an approved runbook**.

Directory layout:

~~~text
volume-backup-lab/
├── compose.yaml
├── .gitignore
├── secrets/
│   └── pg_password.txt
└── backups/
    └── (initially empty)
~~~

Create the directories/files in your editor. All **docker compose** commands below run **from inside `volume-backup-lab`**. The **backups/** directory stores the initial dump for learning verification/restore; for critical data, the next step must copy it to independent storage rather than leaving it solely inside the project folder on the same machine.

Contents of **secrets/pg_password.txt** strictly for the lab:

~~~text
lab-only-change-this-password
~~~

Never commit real passwords. The example value is insecure for production; all systems with real data require strong credentials, access controls, and proper secret management.

Contents of **.gitignore**:

~~~gitignore
secrets/
backups/
~~~

**.gitignore is not a security boundary** if files were committed previously, copied elsewhere, or given overly broad read permissions. Restrict read permissions on both secrets and backups, and protect them in their respective storage.

#### 7.2. Create `compose.yaml`

~~~yaml
name: volume-backup-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  inspector:
    image: postgres:16-alpine
    command: ["sh", "-c", "sleep 3600"]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

secrets:
  db_password:
    file: ./secrets/pg_password.txt

volumes:
  pg_data:
~~~

**Key points to remember:**

- **pg_data** is a named volume. PostgreSQL 16 stores data under **/var/lib/postgresql/data** in this example.
- **POSTGRES_PASSWORD_FILE** tells the official PostgreSQL image to read the initialization password from the secret file. **This secret is not a centralized password manager**; the source file must still be protected.
- **pg_isready** checks PostgreSQL connection readiness; it **does not prove backups exist** and is not a full permission/query test.
- **inspector** shares the default network so it reaches the database via service name **db**. Neither service publishes PostgreSQL ports to the host.
- **POSTGRES_USER**, **POSTGRES_DB**, and the initial password are used by the official entrypoint to initialize the cluster/role only when the data directory is **uninitialized**. Changing variables/secret files afterward **does not automatically modify roles or databases inside an existing volume**.
- Volumes are project-scoped. With the file's project name, the actual volume is typically **volume-backup-lab_pg_data**; use **docker volume ls** or **docker volume inspect** rather than guessing when **-p** or external volumes are involved.

#### 7.3. Start and Inspect the Volume

~~~bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
docker volume ls
docker compose logs --tail=40 db
~~~

Wait for **db** to be healthy. Healthcheck only verifies readiness, not backups.

Inspect the volume:

~~~bash
docker volume inspect volume-backup-lab_pg_data
~~~

Output reveals the Docker Engine driver and mount location. **Never manipulate `Mountpoint` directly to copy or delete files of a running PostgreSQL instance**: host paths and storage backends differ across Docker Desktop, rootless Docker, or storage systems.

#### 7.4. Create Original Data

Run from a terminal inside the project directory. Commands below are written for shells supporting single-quote string quoting; on PowerShell/Windows you may need to adjust quoting passed to Docker, though the goal remains running **psql** commands inside the container.

Create table and initial row:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h 127.0.0.1 -U app -d labdb -v ON_ERROR_STOP=1 -c "CREATE TABLE IF NOT EXISTS ledger (id integer PRIMARY KEY, amount integer NOT NULL); INSERT INTO ledger (id, amount) VALUES (1, 100) ON CONFLICT (id) DO UPDATE SET amount = EXCLUDED.amount;"'
~~~

Query from **inspector** via service name **db**:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Expected:

~~~text
100
~~~

The value **100** resides in PostgreSQL's data files on **pg_data**. Both networking and healthcheck probes work, yet **no dump or backup exists yet** merely because these steps succeeded.

#### 7.5. Observe Persistence Without Calling It a Backup

In this lab project, verify volume persistence across container stop/recreation:

~~~bash
docker compose down
docker compose up -d
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

The result should still be **100**. **Accurate explanation:** Docker Compose preserved named volume **pg_data** during **down** and remounted it for PostgreSQL on **up**. This tests **persistence across the container lifecycle**, **not recovery from a backup**.

If the named volume is deleted by another action, the same **up** sequence creates an empty volume and PostgreSQL initializes an empty database; **100** will not magically reappear from the image or Compose file.

**Do not run `docker compose down -v` in this step.** The **-v / --volumes** flag deletes declared named volumes and attached anonymous volumes, wiping lab data. On systems holding real data, doing so without verified copies is a severe risk.

### 8. Create a Consistent Logical Backup with `pg_dump`

For PostgreSQL, **pg_dump** exports a single database's logical contents from a consistent snapshot; it is designed to run safely while PostgreSQL is active. In this lab, we create a **custom-format dump** for use with **pg_restore**.

Before running, confirm the database is healthy and the table holds data. Then create a temporary dump file **inside the container**:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_dump -h 127.0.0.1 -U app -d labdb -F c -f /tmp/labdb.dump'
~~~

Key options:

| Option | Role |
|---|---|
| **-h 127.0.0.1** | Connects to PostgreSQL inside the `db` container |
| **-U app -d labdb** | Selects the role and database to dump |
| **-F c** | Uses **custom format** for restoring via `pg_restore` |
| **-f /tmp/labdb.dump** | Writes artifact to a temp file inside the container, **not yet an independent backup** |

With **custom format**, ownership and GRANT/REVOKE statements can be controlled via **--no-owner** and **--no-acl** during **pg_restore** below. Do not rely on those flags at **pg_dump** archive creation time as a substitute for target environment permission policies.

`/tmp/labdb.dump` still sits inside the **`db` container**, unprotected from container removal or host failure. Inspect the archive's table of contents:

~~~bash
docker compose exec -T db pg_restore --list /tmp/labdb.dump
~~~

Then copy the file to the host using **Compose cp**:

~~~bash
docker compose cp db:/tmp/labdb.dump ./backups/labdb.dump
~~~

**Why use `docker compose cp` instead of redirecting binary output through the terminal?** A custom-format dump is binary data. Streaming binary output across shells with differing text-encoding rules—especially older PowerShell environments—can corrupt bytes. Writing to a file inside the container and copying via Docker avoids shell text-redirection issues. Still verify the destination file exists, is non-empty, finished copying, and restores cleanly.

**Limitation note:** **./backups/labdb.dump** is now decoupled from PostgreSQL's named volume, yet if the project folder and Docker data-root sit on the same machine/disk, it **still shares the same failure domain** against host loss. This is **a local copy for verification**; operational backup requirements demand copying it to an independent, properly secured location.

### 9. Record Evidence for the Created Artifact

A manageable backup needs verification metadata, not merely a file named **backup-final-new.dump**.

At minimum, record:

| Metadata | Example entry | Why needed |
|---|---|---|
| Creation timestamp (UTC) | **2026-11-30T04:00:00Z** (example only) | Identifies recovery point / RPO |
| Source service/database | **db / labdb** | Confirms the right target was backed up |
| Engine and tool version | PostgreSQL 16.x; matching `pg_dump` | Assesses restore compatibility |
| Format | PostgreSQL custom-format dump | Selects matching restore tool |
| File size | Actual byte count | Detects empty or abnormal files |
| SHA-256 | Actual digest computed after copy | Detects file alteration/corruption |
| Independent backup location | e.g. off-host bucket/backup repository | Confirms retrievability if source host fails |
| Permissions and decryption keys | Policy owner, key storage location | Ensures readable and decryptable during incidents |
| Retention | e.g. 30 days per policy | Prevents prematurely deleting needed recovery points |
| Restore test outcome | Timestamp, target, verified data, errors | Proves artifact is actually restorable |

Compute the checksum for the copied host file:

~~~bash
# Linux:
sha256sum ./backups/labdb.dump

# macOS:
shasum -a 256 ./backups/labdb.dump
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\backups\labdb.dump
~~~

Run only the command matching your OS. **A checksum only proves the received file matches the digest recorded at one point in time**; it does not prove the dump contains complete data or will restore cleanly. After copying the artifact to an independent store, re-verify the checksum and accessibility at the destination.

Never include database passwords in manifests. Backups can hold sensitive data even in custom binary format; encryption at rest/in transit, access control, auditing, and retention remain separate requirements.

### 10. Modify Data After Backup to Create a Restore Challenge

To demonstrate the difference between **current** data and **backup-point** data, update the source record after copying the file:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h 127.0.0.1 -U app -d labdb -v ON_ERROR_STOP=1 -c "UPDATE ledger SET amount = 200 WHERE id = 1;"'
~~~

Verify source:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Expected: **200**.

At this point:

- **Source named volume** holds current value **200**.
- **Backup artifact `labdb.dump`** was created **before the UPDATE**, so it holds **100**.
- Running **down/up** on the source project continues showing **200**, because Docker reuses the live volume.
- To recover **100**, you must execute a **restore procedure** from the saved artifact—restarting containers will never revert it.

That is the difference between **persistence of current state** and **ability to return to a known recovery point**.

### 11. Restore into an Independent Compose Project

**Never restore on top of a live source database** just to run a test! We launch a second project from the same Compose file using **-p**. A different project name causes Compose to create **a separate network and named volume**, isolating the test database from the source database.

Diagram:

~~~mermaid
flowchart LR
    Source["Project volume-backup-lab<br/>db + source volume<br/>amount=200"] --> Dump["pg_dump → labdb.dump<br/>snapshot amount=100"]
    Dump --> Host["File ./backups/labdb.dump"]
    Host --> Restore["Project restore-check-01<br/>new volume, empty DB"]
    Restore --> Verify["pg_restore + SELECT<br/>amount=100"]
~~~

**Mandatory rule:** The test project name must be **fresh and never previously run**, or you must confirm its target volume is completely empty. If **restore-check-01** already exists from a prior attempt, **do not restore into a populated database**; pick a unique new project name such as **restore-check-02** and use it consistently across all commands.

Start the verification project:

~~~bash
docker compose -p restore-check-01 up -d
docker compose -p restore-check-01 ps
docker volume ls
~~~

Now there should be two separate named volumes:

~~~text
volume-backup-lab_pg_data
restore-check-01_pg_data
~~~

Actual names may vary if you changed project names or volume settings. Use **docker volume ls** to cross-check. **Do not declare fixed `volumes.pg_data.name` or `external: true`** in this lab, as doing so would make both projects point to one volume and defeat isolation.

Wait for **restore-check-01**'s database to become healthy. Copy the artifact from the host into the **verification project's** `db` container:

~~~bash
docker compose -p restore-check-01 cp ./backups/labdb.dump db:/tmp/labdb.dump
~~~

Inspect dump contents if needed:

~~~bash
docker compose -p restore-check-01 exec -T db pg_restore --list /tmp/labdb.dump
~~~

Restore into the **empty `labdb`** database of the verification project:

~~~bash
docker compose -p restore-check-01 exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_restore -h 127.0.0.1 -U app -d labdb --no-owner --no-acl --exit-on-error /tmp/labdb.dump'
~~~

**--no-owner** and **--no-acl** suit this lab where only schema/data are needed under the existing **app** role. **--exit-on-error** fails immediately on SQL errors rather than silently continuing. In environments with multiple roles, grants, and extensions, a fuller recovery plan is needed; omitting ownership/ACLs cannot be assumed equivalent to production recovery.

Verify via a query **from the verification project's inspector**, not the source project's inspector:

~~~bash
docker compose -p restore-check-01 exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Expected:

~~~text
100
~~~

Meanwhile, on the source project:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d labdb -Atc "SELECT amount FROM ledger WHERE id = 1"'
~~~

Expected:

~~~text
200
~~~

**Lab success criteria:** the new target database has schema **ledger** and returns **100** matching the dumped snapshot, while the independent source database still holds **200**. This proves the dump and restore workflow in **this lab** recovers an earlier point in time. It **does not** automatically prove full production readiness or protect against host loss unless the backup file is stored off-host.

### 12. After the Restore Test: What to Clean Up and What to Keep?

To stop the verification project without rushing to delete data:

~~~bash
docker compose -p restore-check-01 down
docker compose down
~~~

Both commands **retain named volumes** of their respective projects by default. Host files **./backups/labdb.dump** and **./secrets/pg_password.txt** are also untouched because they live on the host filesystem outside Compose-managed volumes.

If you later want to clean up **only the restore-test project** after confirming the target project name and volume hold only test data, establish a dedicated approved cleanup workflow. **Never put `down -v` at the end of a backup script by default**, as targeting the wrong project can wipe live source data or needed recovery instances.

**Never delete backup files simply because one restore succeeded.** Backups follow their own retention and lifecycle; keep an appropriate number of generations, move them to independent storage, and expire them safely after retention ends.

### 13. When Is `pg_dump` Not Enough?

**pg_dump** is a logical backup tool for **a single PostgreSQL database**. It works well for dumping recoverable tables/schemas within that database. Yet not every scenario is solved by one dump file.

| Requirement / risk | Additional considerations |
|---|---|
| Multiple databases in the same cluster | Back up all relevant databases, not only **labdb** |
| Global roles, grants, tablespaces, or cluster-level metadata | Use global backup tools such as **pg_dumpall --globals-only** and plan role/permission restoration |
| Point-in-time recovery between scheduled dumps | Evaluate PostgreSQL **PITR** with physical base backups and WAL archiving, based on RPO |
| Large database where dump/restore is too slow | Evaluate physical backups, parallelism, retention, bandwidth, and RTO |
| App also stores uploads on another volume | Coordinate file/upload backups and DB backups for logical consistency |
| Source code / schema migrations evolve | Track app versions, images, migrations, and pre-change backups |
| Encrypted backups | Decryption keys must be recoverable during outages |
| PostgreSQL major version upgrades | Verify `pg_dump`/`pg_restore` compatibility, extensions, and upgrade sequence |
| Backup access control | Restrict who can read backups, as dumps carry sensitive data matching the live DB |

**Crucially:** Raw-copying **PGDATA** using **cp/tar** while PostgreSQL is running is not a consistent PostgreSQL backup. Databases maintain active data files and WAL segments; use proper physical backup/snapshot procedures or engine-supported logical dumps. The goal is **recovering a consistent state**, not merely copying a list of filenames.

### 14. Choosing Backup Locations: Leaving the Source Failure Domain

A dump stored inside the same named volume as the database does not survive volume deletion. A dump in a different folder on the same disk does not survive failure of that disk. When choosing storage, ask **"what can fail together?"**.

~~~mermaid
flowchart TD
    Primary["Database volume on Docker host A"] --> Local["Dump in host A directory"]
    Local --> Remote["Independent backup store: host B / object storage"]
    Remote --> Retain["Retention + checksum + permissions + encryption"]
    Retain --> Test["Periodic restore in isolated environment"]
    Test --> Evidence["Evidence: data, timing, version, outcome"]
~~~

Helpful principles:

- **Multiple copies:** maintain live data plus enough backup points per chosen RPO/retention.
- **Separate failure domains:** separate backups from source host, disk, and where appropriate from the same deletion credentials.
- **Immutability/protection:** evaluate object lock/immutable retention, least privilege, MFA, and auditing.
- **Encryption and keys:** encrypt in transit and at rest; keys must be backed up and recoverable independently from the failed system.
- **Clear retention:** avoid overwriting a single daily backup file; keep multiple generations with clear expiration rules.
- **Monitoring:** alert on backup failures, missed schedules, abnormal sizes, or integrity check errors.
- **Restore drills:** go beyond **pg_restore --list**; build a fresh DB, run queries, and test the application when appropriate.
- **Privilege separation:** the runtime application account must not have permission to delete historical backups.

The **3-2-1** rule serves as a useful mental model for copies, media diversity, and off-site storage. Yet **no copy count guarantees safety** if one compromised credential can delete all copies or missing keys make them unreadable.

### 15. Reviewing How Compose Commands Affect Data

| Command / operation | Container | Named volume | Independent backup |
|---|---|---|---|
| **docker compose stop** | Stopped, remains | Usually kept | Not created / not deleted |
| **docker compose restart db** | Restarts existing container | Usually kept | Not created |
| **docker compose up -d --force-recreate db** | Creates new container per config | Kept per mount if same volume | Not created |
| **docker compose down** | Removes project containers and networks | Named volumes kept by default | Not created |
| **docker compose down -v** | Removes containers/networks and in-scope volumes | **Can delete project-managed volumes** | Unprotected without off-site copy |
| **docker volume rm VOLUME** | Refuses while mounted per Docker rules | Deletes target volume if eligible | Not created |
| **docker image rm IMAGE** | Removes image/tag if allowed | Not a volume deletion command | Not created |
| **docker system prune --volumes** | Broad multi-resource cleanup | May delete eligible volumes per Docker/version | No automatic backup |
| **pg_dump → copy to independent store** | Needs no DB recreation | Source volume untouched | Produces restore-testable artifact |

Volumes declared **external** have lifecycles unmanaged by Compose, so **down -v** treats them differently from project-created volumes. Still, that is **no reason to rely on external volumes instead of backups**: admins or storage systems can still delete or corrupt them.

**Never use `docker compose down -v` as a "clean reset" command in a stack holding data you want to keep**, unless it is an isolated test environment, target volumes have been verified, and data is explicitly disposable.

### 16. Limits of "Backup Ran Successfully" Checks

| Check | What it proves | What it does NOT prove |
|---|---|---|
| **Volume persists after down/up** | Persistence across that lifecycle transition | An independent recovery point exists |
| **pg_dump exited 0** | Dump tool completed under run conditions | File reached independent storage or app restores cleanly |
| **labdb.dump size > 0** | Bytes were written | Schema/data are consistent and complete |
| **SHA-256 checksum matches** | Artifact bytes match expected digest | Logical contents are valid |
| **pg_restore --list works** | Tool can read the custom dump's TOC | Target DB restores completely and app functions |
| **pg_restore into fresh DB exited 0** | Commanded restore steps succeeded | RPO/RTO or full multi-service system is satisfied |
| **SELECT amount = 100 on restored DB** | Representative table/row restored accurately | Every table, permission, off-DB file, and sensitive record is intact |
| **App passes smoke test after restore** | One app flow works after recovery | Edge cases, performance, security, and failover are verified |

Therefore, a backup report should document **artifact path, checksum, independent storage confirmation, restore test outcome, and business validation checks**, rather than merely **"docker compose up worked"**.

### 17. Troubleshooting: Data Is There Yet No Recovery Point Exists

| Symptom | Accurate diagnosis | Action |
|---|---|---|
| DB retains data across recreate; team claims "we have backups" | Only persistence is verified | Require evidence of off-host artifacts and restore tests |
| **pg_restore** cannot read dump | Wrong format, corrupted/truncated copy, or version mismatch | Verify file size, checksum, format, tool, and backup origin |
| Restore fails with **relation already exists** | Target DB non-empty or repeated restore | **Never** overwrite source; pick a fresh empty test project/volume |
| Restore succeeds yet roles/permissions are missing | Lab dump used **--no-owner/--no-acl** or omitted global objects | Design role, grant, and owner backup/restore per environment |
| Source has **200**, restored DB has **100** | Snapshot was taken before the UPDATE—not a bug | Verify backup timestamp against RPO requirements |
| Both source and restored DB show concurrent edits | Both projects may mount an external/fixed-name volume or wrong project targeted | Stop immediately; inspect **docker volume inspect**, project name, and mounts |
| Password changed in secret file yet DB rejects new password | PostgreSQL already initialized on old volume; init env does not alter roles | Rotate credentials via PostgreSQL SQL/tools, not re-init |
| Backup on host A lost alongside live data | Backup shared the same failure domain | Move copies to independent storage/identity and test access |
| Dump file valid yet uploaded images missing | Only DB backed up, omitting other volumes/object stores | Build complete inventory and ensure cross-service consistency |
| Restore takes more hours than RTO | Large dataset, slow I/O, lack of automation or rehearsals | Measure real timings, revise backup/restore strategy, upgrade infra |
| Cannot read backup due to lost decryption key | Keys stored with failed source or no key-recovery process | Establish key backup/escrow and proper access controls |
| Backup job reports green yet artifact never reached remote store | Monitoring checked only dump step, not upload/retention | Monitor end-to-end, alert on every stage, run restore drills |

Investigation procedure when data disappears:

1. **Halt destructive commands:** do not try **down -v**, **volume prune**, **docker system prune --volumes**, or overwriting restores on source.
2. **Identify the source:** project name, service, volume, image version, PostgreSQL version, failure timestamp.
3. **Determine scope:** is the volume present or gone, is the DB logically corrupted or host lost, are uploads affected?
4. **Inventory recovery points:** which artifacts exist, where, when taken, checksums, and access permissions.
5. **Select recovery point:** based on RPO, incident time, and legal/business requirements.
6. **Restore in isolation:** never overwrite source data before evaluation and rollback planning.
7. **Verify thoroughly:** schemas, row counts, business metrics, app connections, and permissions.
8. **Document findings:** actual duration, data loss, process fixes to prevent recurrence.

### 18. Recommended Workflow for Multi-Container Stacks

For applications more complex than the lab, create a **backup inventory**:

| Component | Source in stack | Expected recovery method |
|---|---|---|
| Database | Postgres named volume + schema | Logical/physical backup, roles/permissions, migrations, restore test |
| Uploaded files | Named volume or object storage | Snapshots/versioned backups, checksums, cross-checked against DB metadata |
| Redis if state must survive | RDB/AOF or configured persistence | Copy appropriate artifacts and verify data/readability |
| Compose configuration | Compose sources, overlays, variables | Protected version control, configuration docs, inventory |
| Container images | Controlled registry/digest/version | Re-pull exact artifact paired with data/schema |
| Secrets and keys | Secret store/backups per security policy | Re-provision/recover under least privilege; never log |
| Migration state | Schema migration tables, release manifests | Verify image and schema compatibility with recovery point |

Every component needs an **owner**, backup schedule, retention, storage location, failure detection, and restore test. For reproducible integration testing environments, Compose files and images build identical infrastructure, yet **seed data, datasets, and DB snapshots** still require management matching test goals.

In real environments, restore drills should run in isolated sandboxes free of unintended live production data and with restricted outbound connectivity so tests do not send real emails/webhooks. If sensitive data is restored into a test environment, enforce access controls, encryption, masking where appropriate, and policy-driven deletion.

### 19. Self-Practice Exercises and Verification Questions

**Exercise A — Spotting a False Conclusion.** A teammate says: "I just ran **docker compose down**, then **up**; the customer table is still there, so we have backups." Point out what is true and what is false. Suggested answer: true that **the named volume persisted data across the lifecycle**; false to conclude **a backup exists**, since there is no independent copy and no tested restore.

**Exercise B — Mapping the Failure Domain.** The database and **backups/labdb.dump** both live on the same laptop. List at least three incidents that render both unusable simultaneously, then propose an alternate copy location and deletion protection.

**Exercise C — Creating and Verifying a Backup.** Using the lab, write the sequence from **pg_dump -F c** through **docker compose cp**, recording the checksum and running **pg_restore** into project **restore-check-01**. Identify which step creates the artifact, which copies it to the host, and which actually proves recoverability.

**Exercise D — Current Data vs. Recovery Point.** After the backup, the source holds **amount=200** while the newly restored DB holds **amount=100**. Is this a bug or expected behavior? Explain `pg_dump` snapshot timing, RPO, and why an older backup cannot contain transactions executed after backup time.

**Exercise E — Comparing Two Commands.** How do **docker compose down** and **docker compose down -v** differ for Compose-managed named volumes? If you want to stop the lab while preserving source data for another test, which should you choose?

**Exercise F — Incomplete Restore Testing.** A pipeline created a dump file, verified its checksum, and ran **pg_restore --list** cleanly, yet never restored into a fresh DB. Why can you not yet claim the backup is restorable? Which additional checks would you add?

**Exercise G — Multiple Components.** An application uses PostgreSQL, uploaded files, and secrets. Backing up only the database can cause what issues upon restore? Build a list of required artifacts and consistency conditions between the database and uploaded files.

**Exercise H — Meeting RTO/RPO.** A system requires a 15-minute RPO and a 2-hour RTO. Does a **pg_dump** every 24 hours meet this? Propose a design direction (such as PITR/WAL and restore rehearsals) and state what must be measured before claiming compliance.

### 20. Checklist for Evaluating a Backup Strategy

- [ ] I do not treat data surviving **down/up** as proof that a backup exists.
- [ ] I distinguish **named volumes**, **bind mounts**, images, writable layers, and backup artifacts.
- [ ] I know **down -v** can delete project named volumes and never use it as a "quick fix" on stateful stacks.
- [ ] I have inventoried all data needing backup: databases, uploaded files, metadata, and configs/keys required to restore.
- [ ] I choose workload-consistent backup tools rather than raw-copying PostgreSQL data files while the engine writes.
- [ ] I created **labdb.dump** outside the PostgreSQL volume using `pg_dump` and `Compose cp`.
- [ ] I verified file size/checksum and recorded artifact metadata.
- [ ] I understand a backup file on the same host does not protect against total host loss; an independent storage location is required.
- [ ] I restore-tested into an **isolated Compose project and volume**, without overwriting the source database.
- [ ] I queried row **100** on the restored target and **200** on the updated source.
- [ ] I distinguish **RPO** and **RTO**, as well as the gap between having a backup file and meeting recovery targets.
- [ ] I have retention policies, secret/backup protections, failure monitoring, and periodic restore drills.
- [ ] I know incident response never begins with volume-deletion commands or broad cleanup pruning.

**Expected outcome:** You recognize that **volumes provide data persistence across container lifecycles, not recovery points**. A reliable backup strategy requires consistent artifacts, copies decoupled from likely failure origins, integrity evidence, and **actual restore tests**. The PostgreSQL lab demonstrates precisely why source data still existing never proves a backup exists, and why only successfully restoring into an independent target provides concrete evidence of recoverability within the tested scope.
