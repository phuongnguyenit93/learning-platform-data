# Database Data and Requirements for Stopping or Snapshotting Properly During Backup

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. For databases running in containers, data usually resides in a volume attached to the data directory. Backing up that volume properly requires understanding transaction states, in-memory buffers, write-ahead logs (WAL) or transaction logs, and how the database writes data to storage.

Copying files inside a volume while the database is still running does not automatically produce a consistent backup. A database may be writing multiple related files, updating in-memory pages, and writing logs in its own order. An arbitrary snapshot may capture data files at one point in time while WAL or metadata come from another point in time. The result may fail to recover or only recover to an unintended state.

There are three common approaches: stopping the database cleanly before copying data (offline backup), using the database's own online backup tools, or coordinating the database with storage to take a consistent snapshot. The choice depends on downtime requirements, data size, engine, storage backend, and recovery objectives.

## 1. Why does database backup differ from ordinary file backup?

Databases manage data across multiple layers:

- **In-memory buffers/caches:** transactions may have modified pages that have not yet been written to data files.
- **Data files:** contain database tables, indexes, and metadata.
- **WAL/redo log/transaction log:** records changes for crash recovery and maintaining consistency.
- **Checkpoints:** flush necessary changes from memory to storage and mark a recovery point.
- **Transaction state:** determines whether transactions are committed, rolled back, or in progress.
- **Multiple files or volumes:** data directory, WAL, tablespaces, binary logs, or configuration files may reside in different locations.

For example, PostgreSQL may write changes to the WAL before the corresponding pages are written to data files. If a snapshot captures data files and WAL at out-of-sync timestamps, the database may lack the logs required to recover. MySQL/InnoDB likewise relies on redo logs, undo logs, and checkpoint state. SQLite in WAL mode can have the main database file, a `-wal` file, and a `-shm` file; copying only the main database file while writes occur can miss committed transactions.

~~~mermaid
flowchart TD
    A[Application sends transaction] --> B[Database engine]
    B --> C[Buffer/cache in RAM]
    B --> D[WAL or transaction log]
    D --> E[Data files on volume]
    C --> E
    F[Backup] --> G{Consistent method?}
    G -->|Clean stop| H[Copy file set once database has stopped]
    G -->|Online backup| I[Database API/tool creates logical or physical snapshot]
    G -->|Storage snapshot| J[Coordinate checkpoint/backup mode and snapshot]
~~~

A backup must preserve the relationship between data files and logs so the engine can open the database, complete recovery, or recover to a specific point in time.

## 2. Backup consistency levels

Not every snapshot offers the same guarantees. Distinguish:

| Consistency Level | Meaning | Example |
|---|---|---|
| Crash-consistent | Similar to state after a power outage; engine needs log recovery | Point-in-time block storage snapshot without database coordination |
| Database-consistent | Database completed flush/checkpoint operations or used appropriate backup mode/API | Native physical backup or database-integrated snapshot |
| Application-consistent | Application stopped writing or finished business tasks before database backup | Maintenance mode, draining requests, closing batch jobs before backup |

A crash-consistent snapshot may suffice for some databases with adequate recovery mechanisms, yet not every file copy should be assumed crash-consistent by default. Database-consistent backups use engine mechanisms to ensure required files and logs are recoverable. Application-consistent backups also coordinate with the application to avoid snapshotting mid-way through a multi-step business operation.

For critical databases, prefer engine-supported backup tools or snapshot procedures validated by the database and storage vendors.

## 3. Identifying data directories and volumes before backing up

Before selecting a method, pinpoint exactly where data resides. Do not assume the database writes to a single directory or that all data sits in the container's writable layer.

Compose example for PostgreSQL:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    stop_grace_period: 2m

  api:
    image: orders-api:1.0
    depends_on:
      - db

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

In this example:

- PostgreSQL writes its data directory to the named volume `pgdata`.
- Compose may generate the actual volume name with a project prefix, e.g., `project_pgdata`.
- `stop_grace_period` lets Compose wait for the container to stop for the configured duration.
- The secret merely illustrates password delivery; secret files must be managed securely.

Inspect actual container mounts:

~~~bash
docker compose ps
docker compose ps -q db
docker inspect "$(docker compose ps -q db)" --format '{{json .Mounts}}'
~~~

Check the data directory, WAL directory, tablespaces, and any secondary volumes if the database is configured to store them separately. With remote volume drivers, snapshotting or exporting can differ from Docker-managed local volumes.

## 4. Method 1: stop the database cleanly before copying the volume

Offline backup is straightforward and appropriate when downtime is acceptable. The critical sequence is to stop all writers, request the database to stop cleanly, confirm the process has exited, and only then copy the data.

### 4.1. Stop applications writing data first

If APIs, workers, schedulers, or batch jobs still send transactions, the database can receive writes while preparing the backup. Put the application into maintenance mode or stop writers first.

With Compose:

~~~bash
docker compose stop -t 120 api
docker compose stop -t 120 worker
~~~

Substitute service names per project. If multiple services or jobs write to the database, stop or drain all related writers.

### 4.2. Stop the database via graceful shutdown

~~~bash
docker compose stop -t 120 db
~~~

Docker sends the configured stop signal to the container (typically `SIGTERM` by default) and waits up to the timeout. The database must handle the signal, stop accepting new transactions, complete or roll back in-flight work, flush required data, and close files cleanly.

If the timeout expires, Docker may send `SIGKILL`. In that case, the database has no chance to finish normal shutdown. Increase the timeout if the database needs longer to stop; inspect logs and exit status to verify a clean shutdown.

Check that the container has stopped:

~~~bash
DB_CID=$(docker compose ps -aq db)
docker inspect "$DB_CID" --format '{{.State.Status}} {{.State.ExitCode}} {{.State.FinishedAt}}'
~~~

The status must be `exited`. Exit code and logs should be checked per image/entrypoint; do not rely solely on `docker compose stop` returning.

Never use `docker kill` with `SIGKILL` in place of graceful shutdown. `docker pause` is also not a clean database stop: it freezes processes without asking the engine to finish transactions or flush per backup protocols.

### 4.3. Copy the volume after the database has stopped

Create the backup directory on the host:

~~~bash
mkdir -p ./backups
~~~

Back up the volume using a helper container. Replace `project_pgdata` with the actual volume name identified during inspection:

~~~bash
docker run --rm \
  --mount type=volume,src=project_pgdata,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  debian:bookworm \
  tar --numeric-owner -czpf /backup/pgdata-offline.tar.gz -C /source .
~~~

The helper mounts the source volume read-only and writes the archive to the host backup directory. `tar --numeric-owner` preserves numeric UID/GID information inside the archive where supported by tooling and filesystems. For critical data, also evaluate ACLs, extended attributes, sparse files, and storage-specific metadata.

If the data directory, WAL, or tablespaces reside on multiple volumes, back up all components in the same consistent state. Never back up only the main volume and assume the database can recover.

### 4.4. Restart the database and application

~~~bash
docker compose start db
docker compose ps
docker compose logs --tail=100 db
~~~

Confirm the database is ready and check health before bringing writers back online:

~~~bash
docker compose start api worker
docker compose ps
~~~

If the database is not ready yet, do not start writers merely because the container is in the `running` state. Use healthchecks or engine readiness commands.

### 4.5. Pros and cons of offline backup

**Pros:**

- Simple file-level procedure, easy to explain and verify.
- Avoids copying files while the database is changing.
- Can archive the entire data directory and necessary metadata.

**Cons:**

- Requires database downtime and typically stopping writers.
- Outage duration grows with data size and backup speed.
- Unsuitable for systems needing high availability without maintenance windows.
- Still requires restore procedures and version compatibility checks.

## 5. Method 2: using the database's online backup tools

Online backups allow the database to keep serving while an engine tool creates a consistent copy. The tool understands how to handle transactions, logs, and internal snapshots. This is typically the preferred choice when the database cannot be stopped to copy volumes.

### 5.1. PostgreSQL: logical backup with pg_dump

`pg_dump` creates a logical backup of a single database. It uses a consistent transaction snapshot during the dump, so it can run while the database continues accepting other transactions.

Example exporting a database in custom format:

~~~bash
mkdir -p ./backups

docker exec orders-db \
  pg_dump -U orders -d orders -Fc \
  > ./backups/orders.dump
~~~

Do not pass `-t` to `docker exec` when redirecting binary output. `-Fc` creates a custom archive compatible with `pg_restore`.

If roles and global objects need backing up, save them separately:

~~~bash
docker exec orders-db \
  pg_dumpall -U postgres --globals-only \
  > ./backups/postgres-globals.sql
~~~

`pg_dump` backs up only one database. It does not automatically include all roles, tablespaces, and cluster-wide settings. Record the PostgreSQL version, encoding, extensions, and details needed to recreate the environment.

Test restoring into a new database:

~~~bash
docker exec orders-db createdb -U postgres orders_restore

docker exec -i orders-db \
  pg_restore -U orders -d orders_restore --no-owner --exit-on-error \
  < ./backups/orders.dump
~~~

After restoring, check schemas, table counts, sample data, extensions, and business queries. Never restore over production on a first test run.

### 5.2. PostgreSQL: physical backup

For large databases or point-in-time recovery requirements, physical backup may be more appropriate. `pg_basebackup` creates a physical copy of the cluster and can stream required WAL:

~~~bash
pg_basebackup -h orders-db -U backup_user \
  -D /backup/base -Fp -Xs -P
~~~

The command requires a replication role, authentication configuration, and a backup directory mounted into the executing container. `-Xs` streams WAL during the backup. Physical backups must be restored following PostgreSQL procedures and paired with the WAL/archives needed for the recovery target.

Do not arbitrarily copy a running data directory and call it a physical backup. Use `pg_basebackup`, backup mode, and WAL archiving per the exact PostgreSQL version documentation.

### 5.3. MySQL or MariaDB: logical dump

For InnoDB tables, `mysqldump --single-transaction` creates a transaction-consistent snapshot for transactional data without stopping the whole server:

~~~bash
docker exec orders-db sh -c \
  'exec mysqldump --defaults-extra-file=/run/secrets/mysql-client.cnf --single-transaction --quick --routines --events --triggers --databases orders' \
  > ./backups/orders.sql
~~~

The client config file holding credentials must be mounted securely inside the container. Do not put passwords directly on the command line or in shared scripts.

Notes:

- `--single-transaction` suits InnoDB and storage engines supporting transactions.
- Does not guarantee consistent snapshots for non-transactional tables like MyISAM.
- Avoid running DDL such as `ALTER TABLE`, `DROP TABLE`, `RENAME TABLE` concurrently with dumps; DDL can make results inconsistent or cause dumps to fail.
- `--routines`, `--events`, and `--triggers` include the respective objects; verify per version and application requirements.

For large datasets, consider supported physical backup tools such as MySQL Enterprise Backup, Percona XtraBackup, or MariaBackup depending on engine/version. These tools have dedicated mechanisms to coordinate with redo logs and backup locks.

### 5.4. SQLite: using the online backup API

SQLite can run with `WAL` journal mode. In that mode, recent data may sit in the `-wal` file before being checkpointed into the main database file. Simply copying the database file while the app writes can produce a copy missing committed transactions.

Use the `.backup` command of the SQLite CLI to invoke the online backup API:

~~~bash
docker exec orders-db \
  sqlite3 /var/lib/app/orders.db \
  ".backup '/backup/orders.db'"
~~~

The example assumes the database container has `/backup` mounted to a backup destination. The SQLite backup API creates a consistent copy while the database stays active. You can also use the corresponding backup API inside the application.

Do not manually delete `-wal` or `-shm` files while the database is running. Let SQLite manage checkpoints and the lifecycle of sidecar files.

## 6. Method 3: storage snapshots coordinated with the database

Storage snapshots capture point-in-time images at the block/filesystem layer or storage service. Examples include LVM snapshots, ZFS snapshots, cloud block volume snapshots, or snapshots provided by a storage platform.

Snapshots are faster than copying large datasets, yet storage snapshots do not inherently understand database transactions. For consistent backups, coordinate the database and storage under an appropriate procedure.

### General workflow

1. **Drain or block writes from the application:** stop jobs and requests that modify data if application-consistent backups are required.
2. **Put the database into an appropriate backup state:** run checkpoint/flush, backup mode, backup locks, or engine-supported APIs.
3. **Synchronize related volumes:** check whether data, WAL/redo logs, tablespaces, and metadata reside across multiple volumes.
4. **Take a consistent snapshot:** snapshot simultaneously or via a consistency group so all volumes reflect the same point in time.
5. **End backup mode:** let the database finish the workflow and create/retain required logs per engine guidance.
6. **Resume writes:** let the application resume once the snapshot is confirmed.
7. **Record logs and metadata:** save snapshot ID, database version, checkpoint/LSN/GTID, or equivalent info.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as Database
    participant Storage as Storage backend
    App->>DB: Stop writes / drain requests
    DB->>DB: Checkpoint or backup mode
    DB->>Storage: Confirm backup point
    Storage->>Storage: Snapshot data + related logs
    Storage-->>DB: Snapshot complete
    DB->>DB: End backup mode
    DB-->>App: Allow writes again
    Storage-->>App: Backup artifact and snapshot ID
~~~

### Multi-volume snapshots

If a database stores data and WAL on two separate volumes, taking individual snapshots at two different moments may not produce a consistent dataset. Use consistency groups or the storage platform's synchronized snapshot mechanism. If the backend does not support atomic multi-volume snapshots, use database-native backups instead of assuming near-simultaneous snapshots are equivalent.

### Filesystem freeze does not replace database backup mode

`fsfreeze` can temporarily pause filesystem writes to assist filesystem-level consistent snapshots. However, it does not automatically ensure the application has completed transactions or the database has performed required checkpoints. For active databases, follow database-aware backup procedures and storage guidelines. Do not use `docker pause` as a substitute for checkpoints, flushes, or backup locks.

### Snapshots are not independent backups

Snapshots may still depend on the same storage account, region, or management plane. If the source storage is deleted, fails, or is compromised, co-located snapshots can be lost with it. Copy/export snapshots or backup artifacts to an independent location with separate encryption, retention, and access permissions.

## 7. Choosing a method by engine and operational requirements

| Method | Downtime | Consistency | Suitable For |
| --- | --- | --- | --- |
| Clean stop then tar volume | Yes | Good if cleanly stopped and all related files are backed up | Labs, small systems, maintenance windows |
| PostgreSQL `pg_dump` | Usually no stop needed | Consistent logical snapshot for one database | Logical backups, version upgrades, small/medium databases |
| PostgreSQL `pg_basebackup` | No full-cluster stop needed | Physical backup with WAL per procedure | Large databases, physical recovery/PITR |
| MySQL `mysqldump --single-transaction` | Usually no stop needed | Transaction-consistent for InnoDB; restrict DDL | Logical backups |
| SQLite `.backup` | No stop needed | Online backup API | SQLite, including when using WAL |
| DB-aware storage snapshot | Very brief or zero downtime | Depends on engine procedure + consistency group | Large databases, snapshot-capable storage |

Choose the method based on RPO (maximum acceptable data loss), RTO (recovery time), capacity, backup speed, service downtime tolerance, and point-in-time recovery requirements.

## 8. Stopping a database container properly

Database containers need sufficient time to receive the stop signal and complete shutdown. Docker sends `SIGTERM` by default; after the timeout, the engine can send `SIGKILL`.

~~~bash
docker stop --time 120 orders-db
~~~

You can configure `STOPSIGNAL` in the Dockerfile or `stop_signal` in Compose if the image/database requires another signal. However, do not change the signal without knowing what the engine supports.

A container can be in the `exited` state even if the process was forcefully killed. Check exit codes and logs:

~~~bash
docker inspect orders-db \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.State.FinishedAt}}'

docker logs --tail=200 orders-db
~~~

Signs to investigate include abnormal exit codes, shutdown timeout messages, recovery on next startup, or logs indicating the process was killed. If the database did not shut down cleanly, do not treat the resulting file-level copy as a valid offline backup.

`docker compose stop` keeps containers and volumes so they can be started again. `docker compose down` removes containers and networks while preserving named volumes by default. `docker compose down -v` can delete project volumes; never use this command as a backup step.

## 9. Docker volume backup: complete offline example

Suppose Compose has an `api` service writing to a PostgreSQL `db` service, with database data stored in the named volume `project_pgdata`.

### Preparation

~~~bash
mkdir -p ./backups
docker compose ps
docker inspect "$(docker compose ps -q db)" --format '{{json .Mounts}}'
~~~

Confirm the actual volume, data directory, and any volumes holding WAL/tablespaces.

### Stop writers then stop the database

~~~bash
docker compose stop -t 120 api
docker compose stop -t 120 db
~~~

Check the database container status and logs. Only proceed once the database has stopped cleanly.

### Back up the volume

~~~bash
docker run --rm \
  --mount type=volume,src=project_pgdata,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  debian:bookworm \
  tar --numeric-owner -czpf /backup/pgdata.tar.gz -C /source .
~~~

Generate checksum:

~~~bash
sha256sum ./backups/pgdata.tar.gz \
  > ./backups/pgdata.tar.gz.sha256
~~~

### Restart services

~~~bash
docker compose start db
docker compose logs --tail=100 db
~~~

Wait for the database to be ready before starting writers:

~~~bash
docker compose start api
docker compose ps
~~~

### Restore into a new volume to verify

Do not extract onto the production volume. Create a separate test volume:

~~~bash
docker volume create pgdata-restore-test

docker run --rm \
  --mount type=volume,src=pgdata-restore-test,dst=/target \
  --mount type=bind,src="$(pwd)/backups",dst=/backup,readonly \
  debian:bookworm \
  tar --numeric-owner -xzpf /backup/pgdata.tar.gz -C /target
~~~

Start a test PostgreSQL container with the exact compatible major version and configuration, mount the `pgdata-restore-test` volume, and verify the database starts and can be queried. PostgreSQL physical data directories should not be opened with an incompatible major version.

## 10. Scheduling backups and retaining WAL/transaction logs

A single full backup can only recover to the state of that backup. If point-in-time recovery is required, you must continuously save WAL or transaction logs and retain them per policy.

With PostgreSQL, PITR typically pairs a base backup with continuous WAL archiving. With MySQL, you can pair full backups with binary logs. Log ordering and continuity must be verified to recover to the desired point in time.

A backup policy may include:

- Periodic full backups.
- Incremental/differential backups if supported by tools.
- Continuous WAL/binlog archiving.
- Retention per business and regulatory requirements.
- Copies off-host/off-region or on an independent storage system.
- Encryption in transit and at rest.
- Periodic checksum verification and test restores.

Do not delete WAL or binary logs simply because a snapshot was created. The database may need those logs for recovery, or replicas may still need to read them. Use database tools/retention policies to manage log lifecycles.

## 11. Database replication and backups

Replication and backup solve different problems. Replicas can increase availability or offload reads, yet logical errors, accidental deletes, or corrupted data can replicate to other replicas. Therefore, replication does not replace backups.

When backing up from a replica:

- Determine which log position the replica has replayed to.
- Record LSN/GTID or replication status at backup time.
- Ensure the backup tool supports running against a replica and that configuration.
- Determine whether the replica may lag or be promoted during backup.
- Coordinate snapshots with failover policies and related volumes.

For multi-node clusters, use topology-aware backup tooling or orchestrators. Do not randomly snapshot data directories across multiple nodes and assume they belong to a single consistent cluster state.

## 12. Securing and managing backup artifacts

Backups usually contain all sensitive data of the application. Protect them at a level equal to or higher than the production database.

- Encrypt backups before transferring to object storage or off-host locations.
- Restrict backup read/write permissions to required service accounts.
- Do not store database credentials in command history or archives.
- Separate backup creation permissions from backup deletion permissions if possible.
- Enable versioning or immutable retention for critical copies.
- Record checksums, timestamps, database versions, backup methods, and completion status.
- Do not leave backup files in the container's writable layer because the container lifecycle can lose them.
- Do not store backups solely on the same host or same volume as the database.

Example metadata accompanying a backup:

~~~text
database_engine=PostgreSQL
database_version=16.x
backup_type=physical
backup_started_at=2026-12-01T02:00:00Z
backup_completed_at=2026-12-01T02:14:00Z
source_image=postgres:16
source_volume=project_pgdata
wal_included=true
checksum_sha256=<sha256>
~~~

The values above are illustrative. Real metadata must match logs and outputs from the backup tool.

## 13. Verifying backups with restore tests

A "backup completed" message or the presence of an archive file does not prove data can be recovered. Restore testing is the essential validation step.

Verification workflow:

1. Verify artifact checksum and size.
2. Restore into an isolated volume or database.
3. Use a database version compatible with the backup.
4. Check recovery logs, WAL/binlogs, and missing-file errors.
5. Run queries checking tables, indexes, extensions, and key record counts.
6. Run business validations or smoke tests.
7. Measure restore duration against RTO.
8. Record the recovered data timestamp to confirm RPO.

For logical dumps, verify schemas and data after import. For physical backups, confirm the engine completes recovery and opens the database. For storage snapshots, verify all related volumes and required logs are restored together.

Never perform test restores on production volumes. Use isolated environments and encrypted/access-controlled backup data.

## 14. Common errors when backing up containerized databases

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Archive exists, yet database fails to start | Copied files while database was writing or missing WAL/logs | Use native backup or offline backup after clean shutdown |
| Restore reports missing WAL/binlogs | Saved data snapshot without required logs | Add log archiving per PITR procedure |
| Volume backup misses tablespaces | Database uses extra mounts/paths outside main data directory | Check mounts and tablespace config before backup |
| Database killed when stopping container | Stop timeout too short or signal unhandled | Increase grace period; check logs and shutdown behavior |
| MySQL dump inconsistent | Non-transactional tables or concurrent DDL | Use appropriate locking/backup tool; control DDL |
| SQLite restore misses recent transactions | Copied only main database file in WAL mode | Use `.backup` or stop cleanly and handle all related files |
| Multi-volume snapshot out of sync | Separate snapshots taken at different times | Use consistency groups and DB-aware backup mode |
| Restore runs, yet data is missing | Backup covers only one database or lacks global objects | Back up roles, schemas, logs, and required metadata |
| Cannot retrieve backup | Artifact stored only on failed host | Copy to independent storage; verify permissions and retention |
| Long-running backup fills disk | No capacity limits or output monitoring | Estimate size, use streaming/compression, and monitor |

## 15. Common misconceptions

**"Just tarring the volume is a safe database backup."** `tar` only copies files. If the database is changing, the archive may be inconsistent. Stop cleanly or use database-aware backups.

**"`docker pause` is equivalent to stopping the database."** Pause only freezes processes. It does not ask the database to finish transactions, flush, or checkpoint.

**"Storage snapshots are always consistent."** Snapshots may only be crash-consistent. Coordinate database and storage to keep data, WAL, and related volumes synchronized.

**"Replicas replace backups."** Logical bugs and accidental deletes propagate to replicas. Independent backups and restore tests are required.

**"`docker compose down -v` is how you clean up after backup."** This command can delete project named volumes. Only use it when intentionally deleting data, never as a normal post-backup step.

**"Backup file exists means it can be recovered."** Only restore tests confirm the archive, logs, version, and recovery workflow actually work.

**"Stopping a container in any way is the same."** Graceful stop gives the database a chance to flush and close files. `SIGKILL` or too short a timeout can force recovery on next start and render a file-level copy an unclean offline backup.

## 16. Pre-backup and post-backup checklist

| Phase | Question to Confirm |
|---|---|
| Pre-backup | Have engine, version, and data directory been identified? |
| Pre-backup | Have data, WAL/redo logs, tablespaces, and secondary volumes been listed? |
| Pre-backup | Was offline, native online backup, or DB-aware snapshot selected? |
| Pre-backup | Were RPO/RTO and downtime windows agreed upon? |
| Offline | Were writers stopped/drained before the database? |
| Offline | Did the database perform a clean graceful shutdown with exit/logs verified? |
| Online | Does the backup tool support the current engine/version and table types? |
| Snapshot | Did the database enter backup mode/checkpoint properly? |
| Snapshot | Were related volumes snapshotted synchronously? |
| Post-backup | Were artifacts, logs, and checksums saved? |
| Post-backup | Was the copy transferred to independent storage and encrypted? |
| Post-backup | Did the restore test succeed and meet RTO/RPO? |
| Operations | Are WAL/binlog retention and backup schedules monitored? |

## Conclusion

Backing up containerized databases must preserve consistency across transactions, data files, and WAL/transaction logs. If downtime is acceptable, stop writers, gracefully stop the database with an adequate timeout, confirm processes exited cleanly, and only then copy all related volumes. If the database must stay online, use online backup tools such as `pg_dump`, `pg_basebackup`, engine-appropriate `mysqldump`, or the SQLite online backup API. With storage snapshots, coordinate database checkpoints/backup modes and snapshot all related volumes synchronously.

Volumes are simply where data resides; they do not automatically produce consistent backups. Protect backup artifacts on independent storage, retain WAL/binlogs per recovery requirements, and conduct regular restore tests. Choosing the right method for your engine, downtime tolerance, RPO, and RTO enables operations teams to reliably recover databases after incidents or container upgrades.
