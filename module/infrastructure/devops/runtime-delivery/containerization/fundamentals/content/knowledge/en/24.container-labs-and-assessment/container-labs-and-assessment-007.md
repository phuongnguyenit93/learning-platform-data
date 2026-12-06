# Lab Storing Data with a Named Volume and Restoring to a Replacement Container

## Context and Objectives

Containers have short lifecycles. When updating an image, changing configuration, scaling a service, or recovering from a container failure, operators commonly remove the old container and create a new one. A container's writable layer is tied to that container's lifecycle; data written directly into the layer can be lost when the container is removed.

Data that must survive container replacement must be placed in storage with an independent lifecycle, such as a Docker named volume. Named volumes are managed by Docker and can be attached to different containers over time. When the old container is removed, the volume persists unless explicitly deleted; the replacement container can reattach that volume to continue using the data.

In this lab, learners will use PostgreSQL to create a database inside a named volume, write data, stop and remove the initial container, then create a replacement container attaching the same volume and verify the data remains intact. An extension creates a logical backup and restores it to a new named volume to distinguish preserving a volume across a container lifecycle from recovering after volume loss or corruption.

This lesson belongs to the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles.

After completing this lesson, learners will be able to:

- Explain why data in a container's writable layer is unsuitable for long-term persistence.
- Create, inspect, attach, and manage Docker named volumes.
- Run a PostgreSQL container storing data inside a volume.
- Populate data and verify the actual mount point.
- Replace a container while preserving data by reattaching the same volume.
- Distinguish container identity from volume identity.
- Identify operations that can delete volumes and cause data loss.
- Create a logical backup and restore it to a new volume.
- Verify access permissions, consistency, and data readability after restoration.
- Design a safe lab cleanup procedure.

## Data Model and Lifecycle

### The Writable Layer Belongs to the Container

When creating a container, the runtime allocates a writable layer for filesystem changes occurring inside the container. If an application writes database files, uploads, or persistent data to a path residing only in the writable layer, that data is bound to that specific container.

When the container is removed, the writable layer is discarded along with the container's lifecycle. Creating a new container from the same image does not restore the old layer.

### Named Volumes Have an Independent Lifecycle

Named volumes are managed separately by Docker:

    Docker Engine
       |
       +-- Container db-v1
       |      |
       |      +-- mount: app-data -> /var/lib/postgresql/data
       |
       +-- Named volume: app-data
              |
              +-- database files
              +-- tables and indexes
              +-- transaction metadata

When `db-v1` is removed, the `app-data` volume remains intact. Container `db-v2` can mount that volume at the same data directory path to read and write the existing database.

### A Replacement Container Is Not a Clone of the Old Container

The new container gets a new container ID, a new writable layer, and fresh runtime state. It continues using the old data only if attached to the right volume, at the right mount destination, and using a compatible application version for the data format.

Different components have different lifecycles:

| Component | Lifecycle | Role |
|---|---|---|
| Image | Exists in local image store/registry | Filesystem and metadata template for creating containers |
| Container | Exists from create to remove | Processes, config, and writable layer of an instance |
| Named volume | Independent of containers | Data that must persist across container replacements |
| Bind mount | Attaches a host path into the container | Data resides at a host-managed path |
| Backup | Follows separate retention policy | Recovery when a volume is deleted, corrupted, or migrated |

A named volume preserves data when replacing a container; it does not automatically create backups and does not protect data against disk failure, host loss, or accidental volume deletion.

## Preparing the Lab Environment

### Requirements

A working Docker Engine or Docker Desktop installation and permissions to run containers are required. The lab uses the PostgreSQL 16 image and dedicated lab resource names:

- Volume: `app-data-lab`.
- Initial container: `db-v1`.
- Replacement container: `db-v2`.
- Backup restore container: `db-restore`.
- Database: `appdb`.

Do not use volume or container names colliding with real data. If these names already exist, stop and choose different lab names before running commands.

### Checking Docker

    docker version
    docker info
    docker volume ls

Verify that the Docker daemon is running and your account has permissions to operate on it. On Docker Desktop, containers run inside a Linux backend environment; Docker-managed volumes reside inside that environment and are not necessarily directly visible directories on the Windows host.

### Creating the Named Volume

    docker volume create app-data-lab

Verify:

    docker volume ls
    docker volume inspect app-data-lab

`docker volume inspect` shows the driver, mountpoint, and labels. The mountpoint may reside inside a Linux VM or Docker-managed storage area; do not assume you can edit files directly at the mountpoint from a desktop host.

## Part A: Creating a Database and Writing Data to a Named Volume

### Step 1: Run PostgreSQL with the Volume

Start the first container:

    docker run -d \
      --name db-v1 \
      -e POSTGRES_PASSWORD=lab-password \
      -e POSTGRES_DB=appdb \
      --mount source=app-data-lab,target=/var/lib/postgresql/data \
      postgres:16

Explanation:

- `--name` sets the container name to `db-v1`.
- `POSTGRES_PASSWORD` sets a lab password for the `postgres` user.
- `POSTGRES_DB` instructs the image to initialize the `appdb` database when the data directory is empty.
- `--mount` attaches the named volume `app-data-lab` to PostgreSQL's data directory path.
- `postgres:16` is the image used for the lab; in real environments, pin versions and digests according to your release process.

`POSTGRES_PASSWORD` in the example is solely for the lab. Never use this password in production and avoid putting real secrets into shell history or documentation.

### Step 2: Wait for the Database to Be Ready

Check startup logs:

    docker logs --tail 100 db-v1

Check readiness using the tool included in the image:

    docker exec db-v1 pg_isready -U postgres -d appdb

Proceed only when PostgreSQL is accepting connections. A container being in the `Running` state does not guarantee the database has finished initializing.

### Step 3: Verify the Volume Is Mounted Properly

    docker inspect --format '{{json .Mounts}}' db-v1

In the output, locate the mount with:

- `Type` equal to `volume`.
- `Name` equal to `app-data-lab`.
- `Destination` equal to `/var/lib/postgresql/data`.
- `RW` equal to `true`.

You can also inspect the volume itself:

    docker volume inspect app-data-lab

Verify the volume name and mount destination. If mounted at the wrong path, PostgreSQL may write data into the writable layer or an unexpected location.

### Step 4: Create a Table and Insert Test Records

Create a table:

    docker exec db-v1 psql -U postgres -d appdb -c "CREATE TABLE lab_records (id integer PRIMARY KEY, message text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());"

Insert data:

    docker exec db-v1 psql -U postgres -d appdb -c "INSERT INTO lab_records (id, message) VALUES (1, 'data survives container replacement'), (2, 'named volume keeps database files');"

Query back:

    docker exec db-v1 psql -U postgres -d appdb -c "SELECT id, message, created_at FROM lab_records ORDER BY id;"

Record the row count and contents. This serves as baseline evidence to compare after replacing the container.

### Step 5: Verify Data Resides in the Volume

Check mounts:

    docker inspect --format '{{range .Mounts}}{{println .Name .Source .Destination}}{{end}}' db-v1

`docker volume inspect` confirms the volume is managed separately. You should neither need nor attempt to modify database files directly while PostgreSQL is running.

Volume size can be checked with appropriate host or administrative tools, though internal paths depend on Docker Engine, rootless mode, and Docker Desktop. Use metadata/runtime tools before accessing internal filesystems.

## Part B: Replacing the Container While Preserving Data

### Step 6: Stop the Old Container

    docker stop db-v1

Verify:

    docker inspect --format '{{.State.Status}}' db-v1

Stopping the database before replacing the container allows PostgreSQL to close files and flush data through its normal shutdown sequence. Avoid deleting a container while the database is actively writing if a controlled stop is possible.

### Step 7: Remove the Old Container, Keep the Named Volume

    docker rm db-v1

This command removes container `db-v1`. The named volume `app-data-lab` is not deleted because it is a named, independently managed volume.

Do not add volume-removal flags. With a named volume, you do not want to delete data to reuse it; simply keep the volume and attach it to the new container.

Verify the volume still exists:

    docker volume inspect app-data-lab

If the volume is missing, stop the lab and investigate before creating a new container. Do not create a new volume with the same name expecting lost data to recover.

### Step 8: Create the Replacement Container

    docker run -d \
      --name db-v2 \
      -e POSTGRES_PASSWORD=lab-password \
      -e POSTGRES_DB=appdb \
      --mount source=app-data-lab,target=/var/lib/postgresql/data \
      postgres:16

Container `db-v2` has a new container ID and a new writable layer, yet reattaches the `app-data-lab` volume at the exact PostgreSQL data directory path.

When the PostgreSQL image starts and detects a valid existing cluster in the data directory, it uses the existing data. Initialization variables such as `POSTGRES_DB` apply only when creating a database in an empty data directory; they do not overwrite an existing database.

Do not change the PostgreSQL major version in this lab. Major version upgrades have specific compatibility requirements and migration procedures; simply swapping the container to an incompatible image version may prevent the database from starting.

### Step 9: Verify the Database in the New Container

Wait for readiness:

    docker exec db-v2 pg_isready -U postgres -d appdb

Query data:

    docker exec db-v2 psql -U postgres -d appdb -c "SELECT id, message, created_at FROM lab_records ORDER BY id;"

The output must contain the two records created in `db-v1`. Confirm the mount as well:

    docker inspect --format '{{json .Mounts}}' db-v2

The volume name remains `app-data-lab` and the destination remains `/var/lib/postgresql/data`.

### Step 10: Compare Container Identity and Volume Identity

    docker inspect --format 'container={{.Id}} image={{.Image}}' db-v2
    docker volume inspect app-data-lab

The new container has a different ID from the old one. The volume retains its name and data. This is the core takeaway of the lab: containers can be replaced while independently lifecycled storage continues in use.

## Part C: Backup and Restore to a New Named Volume

### Why Reusing a Volume Is Not Disaster Recovery

If you merely remove `db-v1` and attach `app-data-lab` to `db-v2`, data still resides on the same volume and typically on the same host/storage backend. This protects against container replacement, but does not protect against:
- Accidental volume deletion.
- Filesystem or disk corruption.
- Loss of the host or Docker data root.
- Operational mistakes that corrupt the database.
- Ransomware or unauthorized access.
- Needing to migrate data to another host or environment.

To recover when the source volume is no longer usable, you need a separate backup and must test restoring it to new storage.

### Step 11: Create a Logical Backup

Create a PostgreSQL custom-format dump:

    docker exec db-v2 pg_dump -U postgres -d appdb -Fc -f /tmp/appdb.dump

Copy the backup file to the host:

    docker cp db-v2:/tmp/appdb.dump ./appdb.dump

Verify that the backup file exists and has a reasonable size using host tools. Protect the file because backups can contain sensitive data.

Logical backups via `pg_dump` read consistent data using PostgreSQL's snapshot mechanism. For large databases, evaluate duration, size, system load, and appropriate backup strategies. Do not treat a single lab command as a complete production backup policy.

### Step 12: Create a Separate Recovery Volume

    docker volume create app-data-restored

Verify:

    docker volume inspect app-data-restored

This volume must be fresh and empty. Do not attach the source volume to the restore container when the goal is to verify recovery from an independent backup.

### Step 13: Create a Target Database on the New Volume

    docker run -d \
      --name db-restore \
      -e POSTGRES_PASSWORD=lab-password \
      -e POSTGRES_DB=appdb \
      --mount source=app-data-restored,target=/var/lib/postgresql/data \
      postgres:16

Wait for the database to be ready:

    docker exec db-restore pg_isready -U postgres -d appdb

### Step 14: Copy the Backup and Restore

Copy the dump file into the recovery container:

    docker cp ./appdb.dump db-restore:/tmp/appdb.dump

Restore schema and data:

    docker exec db-restore pg_restore \
      -U postgres \
      -d appdb \
      --clean \
      --if-exists \
      /tmp/appdb.dump

In this lab, the `appdb` database was initialized by the image and does not yet contain the `lab_records` table. Depending on the dump contents, `pg_restore` may emit notices about non-existent objects or permissions; read the output to distinguish harmless notices from actual errors.

If restoring into a database that already holds data you need to keep, do not carelessly run `--clean` because it drops objects before recreating them. Determine the restore strategy, target database, and rollback options beforehand.

### Step 15: Verify Restored Data

    docker exec db-restore psql -U postgres -d appdb -c "SELECT id, message, created_at FROM lab_records ORDER BY id;"

Compare row counts and contents against the source database. Also verify schemas, indexes, sequences, and any other required objects in real-world scenarios.

Verify the target volume:

    docker inspect --format '{{json .Mounts}}' db-restore
    docker volume inspect app-data-restored

The output must show container `db-restore` using volume `app-data-restored`. Thus, data has been restored from a backup file onto independent storage without relying on `app-data-lab`.

## Part D: Using Named Volumes in Docker Compose

### Declaring Top-Level Volumes

Example `compose.yaml`:

    services:
      db:
        image: postgres:16
        environment:
          POSTGRES_PASSWORD: lab-password
          POSTGRES_DB: appdb
        volumes:
          - db-data:/var/lib/postgresql/data
        healthcheck:
          test: ["CMD-SHELL", "pg_isready -U postgres -d appdb"]
          interval: 5s
          timeout: 3s
          retries: 10

    volumes:
      db-data:

Compose creates a project-scoped named volume and attaches it to the `db` service. The actual volume name usually carries a project prefix, such as `project_db-data`, unless `name` or `external` is declared.

### Replacing Containers via Compose

Start:

    docker compose up -d

Check:

    docker compose ps
    docker compose logs --tail 100 db

When you need to recreate the service:

    docker compose up -d --force-recreate db

The container is replaced, yet the named volume remains reattached according to the Compose declaration.

### Distinguishing `down` from `down -v`

    docker compose down

This command stops and removes containers and networks managed by the project, while keeping named volumes declared in Compose by default.

    docker compose down -v

The `-v` flag requests deleting named volumes declared in Compose as well as anonymous volumes attached to containers. This operation can cause lab data loss. Run it only when intentionally wiping data and after confirming the volumes belong to a test environment.

If a volume is declared as `external`, deletion follows different rules; Compose does not manage deleting external volumes the same way it manages project-created volumes. Always check your configuration and actual volume names before cleanup.

## Checking Access Permissions and Data Integrity

### Filesystem Ownership

Containers run as specific users. The application must have read/write access to the mount destination. If a volume was pre-created with incompatible ownership or permissions, the database may report `Permission denied` or fail to start.

Check:
- User in the image or runtime configuration.
- Process UID/GID.
- Ownership and mode bits of the mount directory.
- User namespace mapping if using rootless mode or `userns-remap`.
- SELinux/AppArmor or host policies if enforced.

Never fix permission issues casually with `chmod -R 777`. Grant permissions using the proper UID/GID and least-privilege policies.

### Do Not Attach the Same Data Directory for Concurrent Writes by Two Databases

Although a named volume can be mounted into multiple containers, multiple PostgreSQL instances cannot safely open and write to the same data directory simultaneously.

In the lab, `db-v1` is stopped before creating `db-v2`. If two database instances write concurrently to one data directory, severe corruption can occur.

You may mount read-only for appropriate file-reading or backup workflows, though an active database data directory still requires a consistent backup method.

### Image Versions and Data Formats

Volumes store data formats managed by the database software. Swapping the image to a newer version does not guarantee format compatibility.

For PostgreSQL:
- Patch releases within the same major version generally have compatible upgrade paths per PostgreSQL policy.
- New major versions may require `pg_upgrade` or dump/restore.
- Extensions and collations can introduce additional requirements.
- Backups must be tested for restorability.

Do not use container replacement to implicitly perform a major database upgrade.

## Verification and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| New container initializes an empty database | Wrong volume attached or wrong mount destination | `docker inspect .Mounts` and `docker volume inspect` |
| Volume disappears after removing container | Volume was deleted separately or via Compose `down -v` | `docker volume ls`, inspect cleanup commands and backups |
| PostgreSQL reports `Permission denied` | Incompatible UID/GID or filesystem permissions | Logs, container user, ownership, and host policies |
| Database fails to start with old data directory | Major version mismatch, data format, or unclean shutdown | PostgreSQL logs, version, and backup/restore plan |
| Replacement container sees old data but app fails | Schema/config/application version incompatibility | Migration status, app logs, and database logs |
| Restore reports object already exists | Target database not empty or dump restored multiple times | Check schema, target database, and `--clean` option |
| Restore finishes but data is missing | Incomplete backup, wrong database, or ignored errors | Exit code, `pg_restore` output, and verification queries |
| Volume size grows unexpectedly | Database growth, logs, or uncleaned data | `docker system df`, volume metrics, and database size |
| Volume vanishes after `docker compose down` | Volume was external/anonymous or `down -v` was run | Compose config and actual volume list |

### Minimum Verification Procedure

After replacing a container, confirm:

1. The new container uses the expected image/version.
2. The exact named volume is mounted at the exact destination.
3. The database is ready.
4. Existing records can be read.
5. A new test record can be written and read if required by the lab.
6. Logs show no permission, corruption, or migration errors.
7. An independent backup can be restored to a new volume if validating disaster recovery.

Do not rely solely on the volume name in the `run` command. Use `inspect` to verify the container's actual mount.

## Safe Lab Cleanup

### Keeping Volumes to Continue Practicing

To keep data for further practice, stop and remove only the lab containers:

    docker stop db-v2 db-restore
    docker rm db-v2 db-restore

Both named volumes `app-data-lab` and `app-data-restored` remain intact. You can create new containers and reattach them when needed.

### Intentionally Deleting Lab Data

Only when data is no longer needed and after confirming the exact lab volume names:

    docker volume rm app-data-lab app-data-restored

This deletes data inside both volumes. Do not run it on volumes with unknown owners or volumes holding data you want to keep.

You can delete the host backup file using your environment's file management tools. Keep the backup if you plan to repeat the restore exercise.

Do not use `docker system prune --volumes` as a default cleanup because its scope can exceed lab resources.

## Assessment Exercise

Perform the following in a dedicated lab environment and record evidence for each requirement:

1. Create a named volume with a name of your choice.
2. Run a database container attaching the volume and insert at least three distinct records.
3. Verify the mount using `docker inspect` and `docker volume inspect`.
4. Stop and remove the initial container while preserving the volume.
5. Create a replacement container using the same image major version and reattach the volume.
6. Prove the old records are still readable.
7. Create a logical backup from the replacement container.
8. Create a new volume and restore the backup into a third container.
9. Compare record counts and contents between source and restored databases.
10. Write an explanation of why a named volume does not replace backups and why two database instances must not write to the same data directory simultaneously.

Evidence should include executed commands, sanitized outputs with secrets removed, volume names, mount destinations, record counts, and restore results. Never include real passwords or personal data in reports.

## Key Takeaways

Named volumes have a lifecycle independent of containers. When an old container is removed, the volume preserves data unless explicitly deleted; a replacement container can reattach that same volume at the proper data path. Use `docker volume create/inspect` and `docker inspect .Mounts` to verify actual storage configuration.

The PostgreSQL lab demonstrates that container IDs and writable layers change while database files inside the named volume remain. Stop the old database before attaching the same data directory to a replacement instance, keep database versions compatible, and verify readiness and data after startup.

Preserving a volume only protects data across container lifecycles on existing storage. It does not protect against host loss, disk failure, or accidental volume deletion. Create independent backups, practice restoring to new volumes, and verify data to validate true recoverability. In Compose, `down` preserves project-managed named volumes by default, whereas `down -v` deletes them; clean up only after confirming exact scope and that data is no longer needed.
