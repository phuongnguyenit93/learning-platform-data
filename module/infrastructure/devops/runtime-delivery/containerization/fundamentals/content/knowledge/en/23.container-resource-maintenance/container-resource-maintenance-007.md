# Verifying Backups and Data Ownership Before Deleting Volumes

Deleting a Docker volume can permanently destroy long-lived application data. Before proceeding, determine what data the volume holds, which services currently use or previously used it, who is responsible for the data, whether backups are consistent and restorable, and any storage and retention requirements. A volume no longer used by containers is not necessarily junk data; stopped containers may still reference the volume, and an unreferenced volume may still contain data required for auditing, rollback, or recovery.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. This lesson covers how to inventory volumes, determine data ownership, create and verify backups, test restoration, and only then delete volumes within a confirmed scope.

## 1. Why Inspect Before Deleting Volumes?

Containers can be recreated from images, but volume data typically persists independently of container lifecycles. Database files, uploaded documents, queue states, application states, certificates, or user data may reside inside volumes.

Operations that can cause data loss:

- Deleting a named volume with `docker volume rm`.
- Deleting a container along with anonymous volumes via `docker rm -v`.
- Using `docker compose down -v` to delete Compose-managed volumes in a project.
- Using `docker volume prune` to delete unreferenced volumes.
- Manually deleting a bind-mounted host directory.
- Deleting volumes on a storage backend or volume plugin.

You cannot rely on volume name, volume age, or the fact that a container is not currently running to conclude data can be deleted. First establish purpose, ownership, and recoverability.

## 2. Distinguishing Container Lifecycle and Volume Lifecycle

Containers and volumes have different lifecycles:

- A container is an instance created from an image, with a writable layer and runtime configuration.
- A named volume has its own lifecycle managed by Docker or an external volume driver.
- An anonymous volume is created without a user-chosen name; it can still persist after the container is deleted.
- A bind mount directly maps a host path; data lives on the host filesystem rather than a Docker-managed volume.
- `tmpfs` is temporary in-memory storage not intended to persist data across host lifecycles.

Deleting a container does not automatically delete named volumes. Conversely, certain commands include volume-deletion flags that can destroy data even when the operator intends only to clean up a project.

## 3. Mount Types and Deletion Scope

| Mount Type | Where Data Resides | How Managed/Deleted |
|---|---|---|
| Named volume | Docker volume store or storage driver | Inventoried and deleted via Docker volume commands or driver |
| Anonymous volume | Docker volume store, Docker-generated name | Can be deleted via `docker rm -v` or prune depending on state |
| Bind mount | Specific path on the host | `docker volume rm` does not delete it; files managed on host |
| `tmpfs` | Host memory | Vanishes when mount/container ends; never use as durable backup |
| Volume plugin | External storage such as NFS or dedicated systems | Follows driver/backend lifecycle and snapshot policies |

Before acting, identify the exact mount type. Do not run volume deletion commands for bind mounts, and do not delete host directories simply because they share a volume's name.

## 4. Inventorying Volumes Before Deciding

List volumes:

~~~bash
docker volume ls
~~~

View details of a volume:

~~~bash
docker volume inspect app-data
~~~

Information to check:

- `Name`: volume name.
- `Driver`: `local` or another volume driver.
- `Mountpoint`: mount path provided by Docker/driver if available.
- `Scope`: `local` or `global` depending on driver.
- `Labels`: metadata applied by Compose, pipelines, or operators.
- `Options`: driver configuration options.

Print selected fields:

~~~bash
docker volume inspect --format 'name={{.Name}} driver={{.Driver}} scope={{.Scope}} mountpoint={{.Mountpoint}} labels={{json .Labels}}' app-data
~~~

`Mountpoint` may be meaningless or omitted for remote volume plugins. Never directly access or modify internal directories inside Docker's data root as a substitute for volume management interfaces.

## 5. Finding Containers Currently or Previously Using a Volume

Containers in a stopped state can still hold references to volumes. Therefore, inspect both running and stopped containers.

~~~bash
docker ps -a --filter volume=app-data
~~~

View container list:

~~~bash
docker ps -a
~~~

Inspect mounts on a container:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Or read the full configuration:

~~~bash
docker inspect api
~~~

Record container name/ID, service, project, mount source, mount destination, read/write mode, and last active time. Do not delete containers before knowing which volumes are attached and which data resides in the container's writable layer.

## 6. Identifying Volumes Managed by Docker Compose

Compose usually attaches labels to identify projects and resources. Check the container:

~~~bash
docker inspect --format '{{json .Config.Labels}}' api
~~~

Check the volume's labels:

~~~bash
docker volume inspect --format '{{json .Labels}}' app-data
~~~

Common labels may hold project name, volume key, or Compose version. Volume names may be generated by combining project name and logical volume name.

Do not infer which project owns a volume solely from a name prefix. Verify labels, Compose configuration, and container mounts to be certain.

List Compose projects:

~~~bash
docker compose ls
~~~

If the project's config file is available, render the configuration before acting:

~~~bash
docker compose config
~~~

Never run `down -v` merely to see whether a project is still active. That command can delete data.

## 7. Determining Data Ownership

Data ownership has at least two meanings to distinguish:

1. **Business data ownership:** the team/service or person responsible for content, retention, access rights, and deletion decisions.
2. **Filesystem ownership:** UID/GID, Windows SID/ACL, or the OS identity used to control file access.

These two types of ownership do not replace one another. A directory owned by UID 10001 does not prove which team has authority to delete the data. Conversely, the team owning the application may lack permission to read files if filesystem permissions disallow it.

Before deleting, determine:

- Application or service that produced the data.
- Team responsible for the data.
- Data owner or person authorized to approve retention/deletion.
- Data type and sensitivity level.
- Environment: development, test, staging, or production.
- Backup owner and where backups are stored.
- Legal, audit, retention, or legal hold requirements if any.

If business ownership cannot be determined, treat the volume as ineligible for deletion and escalate for verification.

## 8. Checking Filesystem Ownership and Permissions

For local volumes on a Linux host, inspect metadata using a controlled helper container:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  alpine:3.20 \
  sh -c 'ls -lan /data; stat -c "%u:%g %a %n" /data'
~~~

Numeric UID/GID values matter more than displayed usernames because user names on the host and inside containers can differ. If inspecting subdirectories, use `find`/`stat` appropriately for the dataset size and perform no writes.

With remote volume drivers, helper containers may not fully reflect ACLs or metadata on the storage server. Use the backend's administration tools.

On a Windows host, inspect ACLs with:

~~~powershell
Get-Acl C:\data\app | Format-List
icacls C:\data\app
~~~

Do not change owners or ACLs during the inventory step. Simply gather details and record identities needed so restoration can recover access permissions.

## 9. Identifying Which Data Needs Backup

Not every volume holds the same value. Classify first:

| Data Group | Examples | Common Protection Method |
|---|---|---|
| Database | PostgreSQL, MySQL, SQL Server data | Database-native backup or supported physical backup |
| User files | Uploads, documents, media | File backup, snapshot, or object storage replication |
| Application state | Indexes, queues, durable caches | Based on rebuildability and data loss tolerance |
| Configuration | Configs, certificates, keys | Encrypted backup with strict access control |
| Temporary/cache | Regenerable caches | Confirm regenerability and absence of unique state |
| Audit/logs | Audit trails, event archives | Comply with retention and immutability if required |

A single volume may hold multiple data types. Do not delete an entire volume simply because part of it is cache.

## 10. Reviewing Backup and Retention Policies

Before creating backups, confirm:

- RPO: maximum tolerable data loss.
- RTO: target recovery time.
- Backup frequency and timestamp of last successful backup.
- Retention period and required backup copies to keep.
- Encryption in transit and at rest.
- Backup read/restore permissions.
- Whether backups reside in a different failure domain from the source volume.
- Whether off-host/off-site or immutable copies are required.
- Who is responsible for testing and restoring.

Backups stored on the same filesystem or host as the source volume do not protect against host/storage failure or accidental deletion. Choose an independent backup destination per organizational policy.

Do not assume a valid backup exists merely because an archive file has a similar name to the volume. Verify metadata, checksums, timestamps, source, and restore capability.

## 11. Backup Consistency

Simple file-level backups can create archives while the application is still writing data. For actively changing data, the backup may capture an inconsistent state.

Ways to create backups:

- **Cold backup:** stop the application in a controlled manner, then back up data while no writes occur.
- **Quiesced backup:** instruct the application to flush or pause writes before taking a snapshot/copy.
- **Application-native backup:** use the database or application's backup tool to produce a consistent copy.
- **Storage snapshot:** snapshot at the storage layer using vendor-supported consistency mechanisms.
- **Hot filesystem copy:** use only when the application/filesystem guarantees that copy method is safe.

Docker does not automatically make copying files from an actively written volume consistent. Mounting a volume read-only inside a helper container only prevents the helper from writing to the volume; it does not stop other writers.

## 12. Backing Up Databases with Native Tools

For databases, prefer backup methods supported by the database engine. Example PostgreSQL logical backup:

~~~bash
mkdir -p backups
docker exec postgres \
  pg_dump -U app -d appdb -Fc \
  > backups/appdb.dump
~~~

Adjust user/database and authentication in this example to match your environment. Do not allocate a TTY for binary archive output because a TTY can corrupt the data stream. Protect the backup file as it may contain the entire application dataset.

For PostgreSQL, distinguish logical dumps from physical backups. Physical backups/WAL have specific requirements regarding versions, checkpoints, consistency, and restore procedures.

For MySQL/MariaDB, choose `mysqldump` or a physical backup tool suited to the engine, storage engine, and consistency needs. For SQL Server, use supported backup commands/tools. Never copy a live database data directory directly as if it were a valid native backup.

After backing up, verify the exit code, file size, tool logs, and restore capability into a test database.

## 13. Backing Up File Volumes with a Helper Container

For file data without a dedicated native mechanism, a helper container can read a named volume and write an archive to a backup directory on the host.

Example on a Linux host, with a prepared backup directory having sufficient disk space:

~~~bash
mkdir -p backups

docker run --rm --user 0:0 \
  --mount type=volume,source=app-data,target=/source,readonly \
  --mount type=bind,source="$PWD/backups",target=/backup \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --acls --xattrs --sparse -czpf /backup/app-data-2026-12-01.tar.gz -C /source .'
~~~

This example uses GNU `tar` in Debian to preserve numeric ownership, ACLs, extended attributes, and sparse files where supported by filesystem/tools. In real environments, pin the helper image by digest from a trusted registry.

The command runs the helper as UID 0 inside the container to read permission-restricted files. If Docker uses rootless mode or user namespace remapping, UID 0 inside the container is not necessarily host root and read permissions may differ. Do not enable `--privileged` just to back up; handle permissions according to the runtime and storage model.

For very large volumes, consider snapshots or dedicated backup tools to avoid huge archives, prolonged read times, or application I/O impact.

## 14. Backing Up Bind Mounts

A bind mount is a host path, not a named volume. First identify the exact source path from container inspect:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Then use host or storage-platform backup tools. Example archiving a directory on Linux:

~~~bash
tar --numeric-owner --acls --xattrs --sparse \
  -czpf backups/app-config-2026-12-01.tar.gz \
  -C /srv/app config
~~~

The command must run on the host containing the real source path. With a remote Docker context, paths on the CLI client machine may not correspond to source paths on the daemon host.

Never delete a bind-mounted directory using `docker volume rm`. Docker does not manage the lifecycle of that host directory.

## 15. Saving Ownership Metadata Alongside Backups

A backup containing only file contents may be insufficient to restore an application. Retain associated metadata:

- Numeric UID/GID of files and directories.
- Mode bits.
- ACLs.
- Extended attributes.
- SELinux labels if required and supported by the backup tool.
- Symbolic links and hard links.
- Sparse file metadata if applicable.
- Volume name, driver, and options.
- Source application/version and backup timestamp.

For Windows volumes, preserve ACLs/SIDs and metadata using Windows/storage backup tools. Do not arbitrarily convert ACLs into POSIX mode bits.

Create a backup manifest recording:

| Field | Example Content |
|---|---|
| Backup ID | unique identifier |
| Source volume | `app-data` |
| Volume driver | `local` or driver name |
| Application | service and version |
| Source image | `repository@digest` |
| Backup method | `native dump`, `tar`, `snapshot` |
| Consistency | `cold`, `quiesced`, `native`, `crash-consistent` |
| Created at | timestamp and timezone |
| Data owner | responsible team/service |
| Filesystem owner | UID/GID or ACL/SID |
| Checksum | SHA-256 or policy-mandated checksum |
| Encryption | algorithm/key reference per policy |
| Retention | expiration date or retention policy |

Do not record secrets, private keys, or sensitive content in the manifest.

## 16. Verifying Checksums and Integrity

After creating an archive, generate a checksum:

~~~bash
sha256sum backups/app-data-2026-12-01.tar.gz \
  > backups/app-data-2026-12-01.tar.gz.sha256
~~~

Verify it:

~~~bash
sha256sum -c backups/app-data-2026-12-01.tar.gz.sha256
~~~

Checksums detect tampering or corruption during storage/transfer. They do not prove the backup can be restored successfully or that application data is consistent.

Inspect archive structure:

~~~bash
tar -tzf backups/app-data-2026-12-01.tar.gz
~~~

Compare sizes, file counts, backup logs, and the manifest against expectations. If backups are encrypted, confirm decryption keys are accessible via recovery procedures and are not stored next to archives in a way that defeats encryption.

## 17. Testing Restoration Before Deleting the Source

A backup is considered usable only after recovery has been tested. Create a dedicated test volume:

~~~bash
docker volume create app-data-restore-test
~~~

Restore the archive into the new volume:

~~~bash
docker run --rm --user 0:0 \
  --mount type=volume,source=app-data-restore-test,target=/restore \
  --mount type=bind,source="$PWD/backups",target=/backup,readonly \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --same-owner --acls --xattrs -xzpf /backup/app-data-2026-12-01.tar.gz -C /restore'
~~~

Preserving numeric ownership depends on the filesystem, user namespaces, helper permissions, and `tar` support. If restoring as non-root or through user namespaces, owners may be mapped differently; verify results and adjust for the target runtime.

Never test-restore over a production volume. Use a new volume or an isolated environment running the same application/database version.

## 18. Verifying Data After Restoration

After extraction:

- Compare file checksums or manifest if available.
- Check file counts and total size.
- Check UID/GID, modes, ACLs, and xattrs.
- Check symbolic links and directory structure.
- Start the test application inside an isolated network.
- Run database integrity checks or verification queries.
- Test read/write capability under the application's actual user.
- Confirm critical business data is present.

A successful `tar` exit code does not prove the application can use the data. Run workload-appropriate tests. For databases, restore using the matching database engine version and verify queries/consistency.

## 19. Verifying Backups in an Independent Location

Before deleting the source volume, confirm the backup:

- Has been uploaded to an approved storage destination.
- Does not reside solely on the same Docker host or filesystem.
- Has proper encryption and access permissions.
- Has a post-upload checksum.
- Has retention/immutability if required.
- Has an assigned team/person responsible for restoration.
- Has accessible decryption keys or credentials.
- Has a recent restore test or restore evidence meeting policy.

If the volume belongs to production or holds irreplaceable data, a policy-compliant verified backup is mandatory. If missing, halt deletion.

## 20. Checking Containers Using the Volume

Docker normally refuses to delete a volume still referenced by a container. Even so, do not rely on that error as your sole control.

Check:

~~~bash
docker ps -a --filter volume=app-data
~~~

If results appear, determine whether the container/service still needs the volume. An exited container may be retained for investigation or restarting.

Inspect all mounts of a container:

~~~bash
docker inspect --format '{{.Name}} {{json .Mounts}}' api
~~~

With Compose, check services and projects referencing the volume before running `down`. With volume plugins, check consumers on other hosts or clusters per driver capabilities; references may extend beyond the current Docker daemon.

## 21. Distinguishing Unused from Disposable

"Unused" means Docker sees no current container referencing the volume within the daemon's management scope. "Disposable" means the data owner has confirmed it can be deleted.

These two concepts are not identical:

- A volume from a deleted container may hold data needed for recovery.
- A volume from a temporary app may still need to be kept under retention rules.
- An orphaned volume after migration may be the rollback copy.
- A volume unmounted in the current daemon may be managed by another storage backend or host.
- A volume carrying old labels may still contain audit data.

Never use `docker volume prune` to identify junk data. Pruning is a deletion action, not an ownership classification tool.

## 22. Deleting a Named Volume in a Controlled Manner

Only after verifying data owner, backups, restoration, retention, and consumers should you delete the exact volume:

~~~bash
docker volume rm app-data
~~~

If the volume is still in use, Docker may reject the request. Do not bypass this by deleting internal directories inside `Docker Root Dir`.

After deletion, check:

~~~bash
docker volume inspect app-data
~~~

`inspect` will report not found once the volume is deleted. Simultaneously record timestamp, operator, volume name/driver, backup ID, and deletion reason per operational procedures.

Do not use wildcards or bulk deletion commands when the target is a single volume.

## 23. Understanding the Impact of `docker rm` and `docker rm -v`

Deleting a container:

~~~bash
docker rm api
~~~

This deletes the stopped container; named volumes mounted into the container are not automatically deleted.

Deleting a container along with attached anonymous volumes:

~~~bash
docker rm -v api
~~~

The `-v` flag removes anonymous volumes attached to the container. Named volumes are not deleted this way.

Before deleting a container, check:

- Whether the container is stopped.
- Whether the writable layer holds data not yet placed into a volume.
- Whether anonymous volumes hold data that must be kept.
- Which named volumes are mounted.
- Whether logs/inspect must be saved for auditing or troubleshooting.

If an anonymous volume must be kept, copy/move its data to a named volume or back it up before deleting the container.

## 24. Understanding the Impact of `docker compose down -v`

The command:

~~~bash
docker compose down -v
~~~

can delete named volumes declared in the Compose project and anonymous volumes attached to project containers. External volumes are not deleted by `Compose down -v`, though you must still verify actual external volumes and backend policies.

`down` does not merely stop services. Adding `-v` modifies persistent data and can erase databases or user files.

Before running:

1. Confirm project name and the right Compose file.
2. Render configuration with the right overrides/profiles.
3. Review declared volumes and actual volumes.
4. Check external volumes and named volumes.
5. Verify backups/restore capability and retention.
6. Use `-v` only when the explicit goal is to delete project-owned volumes.

If you only need to stop and delete containers/networks while keeping volumes, run `docker compose down` without `-v`.

## 25. Risks of `docker volume prune`

The prune command deletes volumes not referenced by containers within the daemon's scope:

~~~bash
docker volume prune
~~~

On Docker versions supporting the `--all` option:

~~~bash
docker volume prune -a
~~~

can delete all volumes not used by containers, including named volumes. Verify Docker version and command semantics before operating.

Prune knows nothing about data owners, retention, backup status, or volume rollback purposes. An orphaned production volume can be deleted even when still needed.

Do not run prune in a workflow intended to delete a specific volume. Inventory and delete the exact volume after gathering evidence.

## 26. Bind Mounts Are Not Managed by `docker volume rm`

For bind mounts, the source is a host path. `docker volume ls` does not list it as a named volume, and `docker volume rm` does not delete source data.

Check the source:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Then verify the path on the actual Docker daemon host:

~~~bash
stat -c '%u:%g %a %n' /srv/app/data
findmnt -T /srv/app/data
~~~

If a bind mount must be deleted, host file operations must follow a separate data deletion procedure. Do not run `rm -rf` simply because the container was deleted. Verify the canonical path, filesystem, symlinks, mountpoints, and owner before executing.

## 27. Volume Drivers and External Storage

With NFS, CIFS, cloud disks, or volume plugins:

- `docker volume inspect` may provide only partial metadata.
- Volumes may be mounted from a storage server shared across multiple hosts.
- Snapshots/backups are often managed by the storage backend.
- Deleting the volume object may differ from deleting data on the backend.
- Drivers may have distinct semantics for detach, delete, retain, or snapshot.

Before deleting, review driver documentation and policies. Confirm the volume is not used by other hosts/containers. Do not assume the local Docker daemon knows every consumer across a storage cluster.

For critical storage, take snapshots/backups via vendor-supported APIs or tools, then test restoration on a new volume.

## 28. Verifying Backups Match Application/Database Versions

Restorability depends on version compatibility:

- Database major version.
- Schema migration level.
- Application version.
- Extensions/plugins.
- Encoding, collation, and locale.
- Encryption key version.
- Backup tool format.

Record these versions in the backup manifest. If restoration requires an old image, save the image digest or document how to retrieve it.

Do not keep only the backup file while losing decryption keys, credentials, or the software version required to recover. Backups must be accompanied by recovery instructions.

## 29. Encrypting and Protecting Backups

Backups can contain sensitive data equivalent to production data. Protect them with:

- Encryption in transit and at rest.
- Least-privilege read/write permissions for backup operators.
- Key management independent of archives.
- Access and restoration auditing.
- Immutable/WORM retention where deletion/tampering protection is required.
- Environment and tenant isolation.
- Never placing secrets in filenames, command logs, or manifests.

Do not set a simple archive password and treat it as sufficient encryption. Use an organization-managed encryption solution with key rotation and key recovery procedures.

## 30. Planning Rollback Before Deletion

Volumes can serve as rollback points during application or database upgrades. Before deleting, determine:

- Whether the new release has been operating stably.
- Whether rolling back to the old image/schema might be necessary.
- Whether the backup is compatible with the old version.
- Whether migrations can be downgraded or require restore.
- Retention period for old data copies.
- Who decides when the rollback window closes.

Do not delete old volumes immediately after deployment merely because the new service reports healthy. Adhere to defined observation windows and retention periods.

## 31. End-to-End Workflow Before Deleting a Volume

~~~text
Identify volume under review
          |
          v
Check driver, labels, mounts
          |
          v
Find all container/service consumers
          |
          v
Identify data owner and retention
          |
          v
Classify data and consistency needs
          |
          v
Create appropriate backup/snapshot
          |
          v
Verify checksum and metadata
          |
          v
Test-restore into a separate volume
          |
          v
Data owner confirms deletion is allowed
          |
          v
Delete exact volume or retain
          |
          v
Record outcome and backup reference
~~~

If any critical step fails, keep the volume and escalate the issue to the owner.

## 32. Example: Backing Up, Verifying, and Deleting a Named Volume

Suppose volume `app-data` stores uploaded files. First inspect:

~~~bash
docker volume inspect app-data
docker ps -a --filter volume=app-data
~~~

After confirming the application has stopped writing and backup policy permits, create an archive:

~~~bash
mkdir -p backups
docker run --rm --user 0:0 \
  --mount type=volume,source=app-data,target=/source,readonly \
  --mount type=bind,source="$PWD/backups",target=/backup \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --acls --xattrs --sparse -czpf /backup/app-data.tar.gz -C /source .'
~~~

Generate and verify checksums:

~~~bash
sha256sum backups/app-data.tar.gz > backups/app-data.tar.gz.sha256
sha256sum -c backups/app-data.tar.gz.sha256
tar -tzf backups/app-data.tar.gz
~~~

Create a dedicated restore volume and test extraction:

~~~bash
docker volume create app-data-restore-test
docker run --rm --user 0:0 \
  --mount type=volume,source=app-data-restore-test,target=/restore \
  --mount type=bind,source="$PWD/backups",target=/backup,readonly \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --same-owner --acls --xattrs -xzpf /backup/app-data.tar.gz -C /restore'
~~~

Run a test application against the restored volume, verifying files and permissions. Once the data owner confirms retention and backup, re-check consumers:

~~~bash
docker ps -a --filter volume=app-data
~~~

If no consumers remain and deletion criteria are met:

~~~bash
docker volume rm app-data
~~~

This example does not replace native backups for live databases. For databases, back up using database tools and run appropriate restore tests.

## 33. Situations Requiring Deletion to Halt

Stop and retain the volume when:

- Data owner or data-producing service cannot be identified.
- The volume still has consumers or stopped containers that must be kept.
- Backups are incomplete or checksums mismatch.
- Restoration has not been tested when critical data must be preserved.
- Backups reside in the same failure domain as the source.
- Encryption keys or restoration credentials are missing.
- Backups are inconsistent with the database/application.
- Unexpired retention, audit, or legal hold exists.
- Storage driver deletion semantics are unconfirmed.
- The volume may serve as a rollback point for a migration/deployment.
- The actual path of a bind mount cannot be confirmed.

Never use a deletion command to test whether Docker permits it. Technical ability to delete does not prove deletion is valid from a data standpoint.

## 34. Recording After Deletion

After a volume is legitimately deleted, record:

- Volume name and driver.
- Associated labels/project/service.
- Data owner and approver.
- Deletion reason and timestamp.
- Backup ID, storage location, and checksum.
- Restore test results.
- Verified retention policy.
- Executed command or ticket.
- Post-operation volume status.

Do not store sensitive contents in audit records. Keep only enough metadata for traceability and recovery.

## 35. Checklist Before Deleting a Volume

### Identification and Ownership

- Identified the exact mount type.
- Inspected volume details, driver, labels, and options.
- Found both running and stopped referencing containers.
- Identified the project/service using the volume.
- Identified the business data owner.
- Recorded UID/GID or Windows ACLs needed for restoration.
- Checked retention, audit, and legal holds.

### Backup and Restoration

- Selected a backup method suited to the data type.
- Quiesced the application/database or used native backups when needed.
- Stored backups in an independent failure domain.
- Archives/snapshots have checksums or integrity evidence.
- Ownership/ACL/xattrs metadata preserved per requirements.
- Encryption keys and restoration credentials remain available.
- Test-restored into a separate volume/environment.
- Verified application/database can read restored data.
- Recorded backup ID, versions, and retention.

### Deletion and Post-Check

- Data owner confirmed data is eligible for deletion per policy.
- No remaining consumers need the volume.
- Targeted exact object for deletion; avoided broad pruning.
- Understood impact of `docker rm -v` or `compose down -v` if used.
- Handled bind mounts via separate host-path procedures.
- Confirmed volume driver/backend deletion semantics.
- Recorded audit entry and backup reference.

## Conclusion

Before deleting a Docker volume, identify the exact mount type, volume driver, consumers, business data owner, and filesystem ownership; then select an appropriate backup method, ensure consistency, save access permission metadata, verify checksums, and test-restore into a separate volume. Named volumes, anonymous volumes, bind mounts, and volume plugins have distinct lifecycles; `docker rm -v`, `compose down -v`, and `volume prune` have different deletion scopes. Delete only the exact volume after data is confirmed disposable, backups are restorable, and retention requirements are satisfied. An unused volume is not necessarily disposable.
