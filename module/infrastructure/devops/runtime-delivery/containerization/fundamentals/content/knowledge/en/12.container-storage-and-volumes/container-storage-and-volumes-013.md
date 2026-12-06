# Backing Up, Restoring, and Verifying Data Consistency

Containers can be recreated from images, yet application data must survive restarts, recreations, or upgrades. Therefore, critical data must be stored on named volumes, bind mounts, or persistent storage systems with dedicated backup procedures. A backup is only useful if it can be restored and the restored data is consistent with the application's state at a defined point in time. Procedures must identify data scope, how writes are prevented during backup, backup methods suited to each data type, and post-restore verification.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on the container data protection lifecycle: locating where data is stored, creating backups, restoring into a clean environment, verifying integrity and consistency, setting RPO/RTO targets, and running recovery drills.

## 1. Identifying data that needs protection

Before designing backups, you must know where data resides. Containers have multiple storage layers with different lifecycles:

| Storage Location | Characteristics | How to Protect |
|---|---|---|
| Image layers | Contents packaged during image build, generally immutable when container runs | Store images in a trusted registry; manage tags/digests and Dockerfiles |
| Container writable layer | Data generated while container runs, tied to container lifecycle | Do not use for important data; move data needing retention to volumes or bind mounts |
| Named volume | Docker manages volume lifecycle independently of the container | Back up volume contents or use storage backend snapshots/backups |
| Bind mount | Data resides at a specific path on the host | Back up the source path with host filesystem tools or snapshots |
| tmpfs | Stored in memory, lost when container stops or is removed | Do not treat as persistent storage; export data needing retention before container exits |
| External storage | E.g., object storage, NFS, or managed database services | Use backup and restore mechanisms appropriate for that system |

The `docker commit` command creates an image from a container's filesystem, yet does not copy data inside volumes in the manner of a volume backup. Therefore, committing a container does not replace data backups.

Inspect container mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' app
~~~

List volumes:

~~~bash
docker volume ls
~~~

Inspect a single volume:

~~~bash
docker volume inspect app-data
~~~

Do not assume all application data resides in a single volume. For example, an application might store uploaded files in a bind mount, transactional data in a database volume, and logs in stdout/stderr. Inventory all components needing recovery to avoid having a database backup while attachments are missing.

## 2. What do backup, restore, and consistency mean?

- **Backup:** creating a copy that can be retained independently of the running system.
- **Restore:** bringing data from a backup back to a target volume, filesystem, or system so the application can use it.
- **Integrity:** backup data has not been corrupted or altered unexpectedly; verifiable via checksums, format checks, and verification tools.
- **Consistency:** restored data satisfies application and database rules, reflecting a valid state.
- **Recoverability:** ability to complete the restore workflow under real conditions and meet time/data objectives.

An archive file with a valid checksum can still contain inconsistent data if the copy was taken while the application was updating multiple related files. Conversely, a valid database dump is still insufficient to restore the application if corresponding uploaded files or configurations are missing.

Backups must ensure both aspects: uncorrupted copies and application components aligned to the same recovery point.

## 3. Distinguishing crash-consistent and application-consistent

Backup consistency depends on how the copy is created:

| Backup Type | Meaning | Example |
|---|---|---|
| Crash-consistent | Resembles filesystem state after a power loss; flushed data may remain, in-flight writes may be incomplete | Snapshotting a volume while the application continues writing without coordination |
| Filesystem-consistent | Filesystem is frozen or snapshotted via a mechanism ensuring consistent filesystem structure | Snapshot after quiescing the filesystem with an appropriate tool |
| Application-consistent | Application is asked to flush, checkpoint, or pause writes so the snapshot reflects a valid state | Native database backup, checkpoint, or application pause/quiesce procedure |

For databases, directly copying an active data directory with `tar` or ordinary file copy can produce a copy that cannot start or cannot be recovered. Databases typically maintain in-memory buffers, open transactions, WAL/redo logs, and metadata that must be coordinated.

Prefer the database's native backup tool. When using storage-layer snapshots, follow database and storage backend procedures to flush/checkpoint or freeze data properly before taking the snapshot.

For applications storing multiple related files—such as a metadata file pointing to uploaded files—prevent changes during the backup window or use a consistent snapshot covering the entire data area. Otherwise, metadata may reference files not yet backed up or files already deleted after metadata was backed up.

## 4. Defining RPO and RTO

Two objectives must be defined before choosing a backup schedule:

- **RPO (Recovery Point Objective):** maximum acceptable amount of data loss, typically expressed as a time interval. A 15-minute RPO means the organization wants to recover to a point no older than roughly 15 minutes before the incident.
- **RTO (Recovery Time Objective):** target maximum time to bring the service back into operation after an incident.

Example:

| Data Type | Target RPO | Target RTO | Suggested Protection |
|---|---:|---:|---|
| Infrequently changing config files | 24 hours | 2 hours | Back up on change and periodic copies |
| User-uploaded files | 1 hour | 4 hours | Periodic snapshots/backups, store copies off-host |
| Transactional database | 5 minutes | 1 hour | Full backup combined with WAL/archive logs or matching native mechanism |
| Regenerable cache | None or per business need | 2 hours | Rebuild from primary data source |

These are illustrative examples only. Real RPO/RTO must be based on business requirements, data volume, rate of change, storage cost, and recovery capability.

The backup schedule must meet RPO. The restore procedure, network bandwidth, backup read speed, database startup time, and application verification determine RTO. Simply increasing backup frequency does not automatically make restores faster.

## 5. Building a backup strategy

A sound strategy often combines multiple layers:

1. **Full backup:** creates a complete copy of the selected data scope.
2. **Incremental backup:** saves changes since the most recent backup according to tool mechanics.
3. **Differential backup:** saves changes since the most recent full backup.
4. **Transaction log/WAL archiving:** saves transaction logs for point-in-time recovery if supported by the database.
5. **Snapshots:** creates point-in-time captures at the filesystem or storage layer.
6. **Logical exports:** exports data at the table, schema, or database level using native tools.

Each backup type has trade-offs. Incremental backups save storage space, yet restores may require assembling a chain of backups. Full backups are simpler to restore, yet consume more time and capacity. Point-in-time recovery requires a full/base backup plus a continuous, ordered chain of logs.

Apply the 3-2-1 rule as a reference guideline:

- Keep at least three copies of data.
- Store on at least two different types of media or storage systems.
- Keep at least one copy off-host/off-site from the primary location.

For critical data, consider adding immutable copies or tamper/deletion protection during the retention period. If backups always reside on the same Docker host as the original volume, a host failure or ransomware attack can destroy both live data and backups.

## 6. Preparing backups for named volumes

Named volumes have a lifecycle independent of containers. You can create a volume:

~~~bash
docker volume create app-data
~~~

Run the application with the volume:

~~~bash
docker run -d --name app \
  --mount type=volume,source=app-data,target=/app/data \
  my-app:1.0
~~~

When you need to back up file data inside a volume, you can use a helper container mounting the volume read-only and mounting a host backup directory where archives are written.

Create the backup directory on the host:

~~~bash
mkdir -p ./backups
BACKUP_DIR="$(cd ./backups && pwd)"
~~~

Create the archive:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/source,readonly \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  alpine:3.20 \
  sh -c 'tar -czf /backup/app-data.tar.gz -C /source .'
~~~

In this example:

- The `app-data` volume is mounted at `/source` in read-only mode.
- The `backups` directory on the host is mounted at `/backup`.
- `tar` reads volume contents and writes the archive to the host.
- The helper container is deleted upon completion thanks to `--rm`; the original volume remains.

This is a general file-data backup approach. If the volume contains an active database, do not treat a plain `tar` archive as an application-consistent backup. Use native database backups or stop/quiesce the database properly before copying the filesystem.

## 7. Backing up bind mounts

With bind mounts, original data resides at the source path on the host. You can use host backup tools, filesystem snapshots, or helper containers similar to named volumes.

Example source path:

~~~bash
mkdir -p ./app-data ./backups
BACKUP_SOURCE="$(cd ./app-data && pwd)"
BACKUP_DIR="$(cd ./backups && pwd)"
~~~

Create the archive:

~~~bash
docker run --rm \
  --mount "type=bind,source=$BACKUP_SOURCE,target=/source,readonly" \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  alpine:3.20 \
  sh -c 'tar -czf /backup/app-files.tar.gz -C /source .'
~~~

The source path is interpreted on the machine running the Docker daemon. With Docker Desktop or a remote context, confirm the directory is shared or exists on the right host. Do not assume local directories on the machine running the CLI automatically exist on a remote daemon.

If the application is still writing to the source, the archive may contain files captured at different timestamps. For data requiring consistency, pause writers, use coordinated snapshots, or use the application's native backup.

## 8. Verifying archives and checksums

After creating a backup, confirm the archive is readable and has not been altered unexpectedly.

Inspect file listing:

~~~bash
tar -tzf ./backups/app-data.tar.gz
~~~

Generate checksum:

~~~bash
sha256sum ./backups/app-data.tar.gz > ./backups/app-data.tar.gz.sha256
~~~

Verify checksum:

~~~bash
sha256sum -c ./backups/app-data.tar.gz.sha256
~~~

Checksums detect corruption or changes compared to the recorded value. They do not prove backup contents are valid from a business perspective or that a database can start. Additional format checks and test restores are required.

Store checksums in an independent location or protect them alongside backup metadata. If an attacker can alter both the archive and the checksum file, a checksum sitting next to the archive is insufficient to prove provenance; consider signatures or immutable storage systems.

## 9. Restoring a volume into a new volume

Do not immediately overwrite a production volume without verifying the backup. Create a new volume for test restoration:

~~~bash
docker volume create app-data-restore
~~~

Extract the archive into the new volume:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data-restore,target=/target \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  alpine:3.20 \
  sh -c 'tar -xzf /backup/app-data.tar.gz -C /target'
~~~

Verify restored data:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data-restore,target=/data,readonly \
  alpine:3.20 \
  find /data -maxdepth 2 -type f -print
~~~

Restoring into a new volume keeps existing data intact and makes comparing results straightforward. Once fully verified, you can configure a test container or recovery environment to use the new volume.

If restoring into a volume that already contains data, old files missing from the archive may be left behind. To avoid a mixed state, prefer an empty volume or clear target contents under an explicitly approved workflow before extracting.

## 10. Restoring bind mounts

To restore a bind mount, create a dedicated target directory on the host:

~~~bash
mkdir -p ./restore-data
RESTORE_DIR="$(cd ./restore-data && pwd)"
~~~

Extract:

~~~bash
docker run --rm \
  --mount "type=bind,source=$RESTORE_DIR,target=/target" \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  alpine:3.20 \
  sh -c 'tar -xzf /backup/app-files.tar.gz -C /target'
~~~

Verify ownership, permissions, and contents before configuring the application to use this directory. UID/GIDs in the archive may differ from the application user in the recovery environment; adjust according to host and container permission policies rather than opening `777` permissions indiscriminately.

## 11. Backing up databases with native tools

Databases have transactions, buffers, journals, or write-ahead logs. Copying files inside the data directory while the database is running is not a safe default backup method. Use native tools to produce a consistent backup per database mechanics.

Example of PostgreSQL running in a container named `postgres-db`. Create a custom-format logical backup:

~~~bash
mkdir -p ./backups
docker exec -i postgres-db \
  pg_dump -U appuser -d appdb -Fc \
  > ./backups/appdb.dump
~~~

Do not pass `-t` when redirecting binary data over stdout; a TTY can alter the stream. Database credentials should be supplied via an appropriate mechanism inside the container or secret manager, not hardcoded directly into commands saved in shell history.

Inspect archive structure:

~~~bash
pg_restore --list ./backups/appdb.dump
~~~

Test restoring into a new database:

~~~bash
docker exec postgres-db \
  createdb -U appuser appdb_restore

docker exec -i postgres-db \
  pg_restore -U appuser -d appdb_restore --no-owner \
  < ./backups/appdb.dump
~~~

The example assumes the `appuser` role has permissions to create databases and restore required schemas/objects. In real environments, roles, extensions, tablespaces, or ownership may need to be prepared before restoring.

For large databases or when point-in-time recovery is needed, consider physical/base backups and continuous WAL archiving per official database documentation. Logical dumps fit many migration, inspection, and schema/database-level recovery scenarios, though they can be slower and take longer to restore than physical backups.

## 12. Creating consistent backups for multi-component applications

An application may store state across multiple locations:

- A database storing metadata, transaction state, and record relationships.
- Volumes or bind mounts storing uploaded files, documents, or images.
- Object storage storing large files.
- Message brokers storing unprocessed messages.
- Configuration containing identifying keys or parameters affecting data decryption.

If each component is backed up at different timestamps, the restored state may not align. For example, the database recorded a new upload yet the uploaded file is missing from the backup; or the file was backed up while the corresponding database transaction had not committed.

A procedure may include:

1. Putting the application into maintenance or stopping new write operations.
2. Waiting for in-flight requests and transactions to finish per policy.
3. Pausing data-writing workers or bringing queues to a recoverable state.
4. Creating a database backup or checkpoint using native tools.
5. Snapshotting/backing up related files and volumes within the same consistent window.
6. Recording timestamps, database positions/LSNs, or metadata needed to correlate copies.
7. Restarting writers after confirming backup completion.
8. Verifying recoverability of the entire backup set.

If the platform supports consistent snapshots across multiple volumes, still verify whether snapshots guarantee filesystem-level or application-level consistency. A simultaneous storage-layer snapshot may still only be crash-consistent if the application has not flushed data.

## 13. Stopping containers vs. backing up while the application is running?

There is no single choice for every type of data:

| Method | Suitable When | Points to Watch |
|---|---|---|
| Stop application then copy volume | Simple file data, downtime is acceptable | Wait for processes to exit cleanly and confirm no writers remain |
| Native backup while application runs | Database has tools supporting online backups | Follow database snapshot/transaction/log mechanics |
| Storage snapshots | Backend supports fast snapshots | Coordinate flush/quiesce to achieve required consistency |
| Briefly pause writers | Application has multiple related files | Identify start/end boundaries and control workers |
| Zero-disruption backups | System has dedicated replication/backup mechanisms | Verify consistency and recoverability of the solution |

If choosing to stop the container, you can use:

~~~bash
docker stop --time 60 app
~~~

Wait for the container to stop completely before copying data. For databases, graceful shutdown typically allows the database to flush/checkpoint via its own mechanism. After backing up, start again:

~~~bash
docker start app
~~~

If the application consists of multiple containers, coordinate stop and start ordering so no worker keeps writing to the volume during backup.

## 14. Verifying integrity after backup and restore

Verification should happen across multiple layers:

**File/archive layer**

- Archive opens and lists contents.
- Checksum matches recorded value.
- File count, total size, and critical files match expectations.
- Ownership, permissions, and symlinks are preserved as required.

**Database layer**

- Restore tool reads the backup.
- Database starts and completes recovery.
- Required schemas, indexes, constraints, and extensions exist.
- Business verification queries return valid results.
- Check foreign keys, record counts, or business control totals.

**Application layer**

- Application connects to the restored database and storage.
- Test users can read corresponding records and files.
- Critical create/read/update functions work.
- Logs show no unexpected data or migration errors.
- Health checks and monitoring return to normal.

Example checking a file after restore:

~~~bash
sha256sum ./restore-data/important-file.bin
~~~

Compare against the checksum recorded at backup time or in a data manifest. You cannot compare against a newly generated checksum of the freshly restored file itself and conclude the data is right; an independent reference value is required.

## 15. Testing restores in an isolated environment

A backup not verified by a restore remains an assumption. Periodically restore into an isolated environment:

1. Select a scheduled backup or a recovery point.
2. Verify backup checksums and metadata.
3. Create new volumes/databases without touching production data.
4. Restore all required components.
5. Run filesystem, database, and application checks.
6. Measure elapsed time from start until the service is ready.
7. Document errors, manual steps, and required capacity.
8. Update the runbook and fix steps that miss RPO/RTO.

Never test-restore on top of production volumes. Use separate Compose projects, networks, databases, and secrets for the recovery environment so test applications do not accidentally write to the live system.

A drill only succeeds when the operations team can execute it from documentation and meet time targets, without relying on the memory of whoever created the backup.

## 16. Storage, encryption, and retention

Backups typically contain sensitive data equivalent to the source system. Protect them both in transit and at rest:

- Encrypt backups before sending them to object storage or off-host locations.
- Use TLS for transport to backup repositories.
- Restrict read, write, and delete permissions by role.
- Separate backup credentials from application credentials.
- Do not put secrets in file names, logs, or public metadata.
- Maintain off-host/off-site copies and consider immutable retention.
- Monitor capacity, retention periods, and job failures.
- Delete expired backups per approved policy; avoid accidentally deleting the last recoverable copy.

Set explicit retention rules—such as keeping daily backups for a period, weekly backups longer, and monthly backups per compliance requirements. Exact numbers depend on business needs, capacity, and data regulations.

## 17. Managing backups in Docker Compose

A volume declared in Compose can be backed up using a helper container or host tools. Example:

~~~yaml
services:
  app:
    image: my-app:1.0
    volumes:
      - app-data:/app/data
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  app-data:
  db-data:
~~~

Actual volume names may be prefixed by Compose according to the project. Inspect with:

~~~bash
docker compose ps
docker volume ls
docker volume inspect <actual-volume-name>
~~~

Do not infer volume names solely from keys in the Compose file when project names, external volumes, or custom `name` settings exist. Verify the actual volume before backing up.

For databases, use native tools such as `pg_dump`/`pg_basebackup` as required instead of merely tarring an active data directory. For `app-data` holding files, back up the volume consistently. If two volumes must align with the same database state, coordinate backup timing or use a shared snapshot/maintenance mechanism.

## 18. Restoring services in sequence

A general recovery runbook can follow this order:

1. Identify the incident, backup point to use, and scope of affected data.
2. Provision target infrastructure: networks, volumes, secrets, and configuration.
3. Restore the database and transaction logs to the target point if applicable.
4. Restore file/object storage corresponding to the same data point.
5. Verify schemas, data, checksums, and relationships between metadata and files.
6. Deploy the application with the recovery environment's endpoints and credentials.
7. Run smoke tests, health checks, and business validations.
8. Switch traffic once the responsible owner confirms data validity.
9. Monitor errors and performance after cutover.
10. Record timestamps, backups used, and verification results.

If point-in-time recovery is needed, ensure a continuous WAL/log sequence up to the exact point. Do not pair a database at time T with file storage at time T+1 if the business logic requires them to be synchronized.

## 19. Common errors in backup and restore

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Archive exists, yet restore misses files | Backed up wrong source or files were changing during copy | Check mounts, manifest, and create a consistent backup |
| Database fails to start after copying volume | Copied data directory while database was running | Use native backup or snapshot per database instructions |
| Checksum mismatch | File corrupted or modified after backup | Retrieve another copy; check transport and storage |
| Application reports permission denied after restore | Mismatched UID/GID or ownership | Adjust owner/mode to match runtime user |
| Database has records, yet attachments are missing | Database and file storage backed up at different timestamps | Coordinate writers, snapshots, and point-in-time metadata |
| Restore exceeds RTO | Large data volume, too many manual steps, or insufficient resources | Measure restores, optimize strategy, and run periodic drills |
| Backups resided only on the failed host | No off-host copy | Replicate to an independent storage system |
| Volume not found during recovery | Confused Compose volume or project name | Inspect actual volumes and cross-check metadata |
| Archive extracts, yet database is invalid | File-level backup was not application-consistent | Restore using native tools and verify the database |
| Insufficient target capacity | Did not account for extraction size and growth | Check capacity before restore; provision headroom |

## 20. Practicing backing up and restoring a named volume

### Step 1: Create a volume and test data

~~~bash
docker volume create lab-data

docker run --rm \
  --mount type=volume,source=lab-data,target=/data \
  alpine:3.20 \
  sh -c 'mkdir -p /data/reports && printf "report-v1\n" > /data/reports/report.txt'
~~~

### Step 2: Create the backup

~~~bash
mkdir -p ./backups
BACKUP_DIR="$(cd ./backups && pwd)"

docker run --rm \
  --mount type=volume,source=lab-data,target=/source,readonly \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  alpine:3.20 \
  sh -c 'tar -czf /backup/lab-data.tar.gz -C /source .'
~~~

### Step 3: Verify the backup

~~~bash
tar -tzf ./backups/lab-data.tar.gz
sha256sum ./backups/lab-data.tar.gz > ./backups/lab-data.tar.gz.sha256
sha256sum -c ./backups/lab-data.tar.gz.sha256
~~~

### Step 4: Restore into a new volume

~~~bash
docker volume create lab-data-restore

docker run --rm \
  --mount type=volume,source=lab-data-restore,target=/target \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  alpine:3.20 \
  sh -c 'tar -xzf /backup/lab-data.tar.gz -C /target'
~~~

### Step 5: Cross-check data

~~~bash
docker run --rm \
  --mount type=volume,source=lab-data-restore,target=/data,readonly \
  alpine:3.20 \
  cat /data/reports/report.txt
~~~

Expected output is `report-v1`. In this lab, data is not updated concurrently, so file copying is suitable. For databases or applications actively writing multiple files, add quiesce mechanisms or native backups.

### Step 6: Clean up lab resources

~~~bash
docker volume rm lab-data lab-data-restore
~~~

Only remove volumes after completing verification and ensuring no containers are using them. Do not run prune commands in environments with real data without confirming the exact scope to delete.

## 21. Backup and restore operations checklist

Before considering a backup process complete, confirm:

- Inventoried writable layers, volumes, bind mounts, databases, and external storage.
- Critical data does not rely on the writable layer or tmpfs.
- RPO and RTO are defined and measured through drills.
- Appropriate backup method chosen: file-level, native database, snapshot, or combined.
- Writers are stopped/quiesced or backup tools guarantee consistency.
- Related components are backed up at the same recovery point.
- Archives and checksums are verified.
- Backups are encrypted, access-restricted, and stored off-host.
- Retention, job monitoring, and alerts on backup failures are in place.
- Restores are tested on isolated volumes/databases/environments.
- Ownership, permissions, schemas, constraints, and business data are verified.
- Runbook defines recovery sequence, responsible owners, and cutover criteria.
- Immutable copies or tamper/deletion protection exist if risk requirements demand it.

## Conclusion

Container data backups must cover wherever data actually resides and produce recoverable copies. Named volumes and bind mounts can be archived or snapshotted, while running databases require native backups or proper quiescing mechanisms to guarantee consistency. After backing up, check checksums and structure; after restoring, verify files, databases, data relationships, and application functionality in an isolated environment. Defining RPO/RTO, storing copies off-host, encrypting, and running periodic restore drills turn backups into genuine recovery capability.
