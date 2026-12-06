# Data Lifecycle When Stopping, Removing, or Replacing Containers

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, you need to understand where data resides before stopping, removing, or recreating a container. A container can hold data in its own writable layer, in a named volume, an anonymous volume, a bind mount, or tmpfs. Each storage type has a different lifecycle, so the same operation—such as `docker stop`, `docker rm`, or `docker compose down`—can affect data very differently.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, learners need to know how to package and operate applications alongside persistent data. Containers may be replaced frequently during deployments, but business data must have an independent lifecycle and be backed up and restored according to policy. To avoid data loss, clearly identify whether data belongs to the writable layer or a mount, which operation is being performed, and which volume will be attached to the new container.

## 1. Where is container data stored?

A container typically has a unified filesystem composed of the image and its own writable layer. Additionally, the runtime can attach volumes, bind mounts, or tmpfs to paths inside the container.

### 1.1. Image layers and the writable layer

Docker images are built from read-only layers. When creating a container, Docker adds a writable layer for that container. Changes made by processes inside the container—such as writing log files, updating caches, or modifying configuration—are typically saved in the writable layer.

You can visualize it as:

~~~text
Container
+-----------------------------------------+
| Container writable layer                |
| - new files                             |
| - modified files                        |
| - runtime changes                       |
+-----------------------------------------+
| Image layer 3 (read-only)               |
+-----------------------------------------+
| Image layer 2 (read-only)               |
+-----------------------------------------+
| Image layer 1 (read-only)               |
+-----------------------------------------+
~~~

The writable layer exists for the lifecycle of the container. When you simply stop and restart that same container, the layer remains. When you remove the container, its writable layer is deleted and changes residing only in this layer are no longer retained.

Therefore, the writable layer is suitable for temporary data, runtime files, or data that can be regenerated. Do not use it as the sole location for storing databases, uploaded files, or business data that must survive container replacement.

### 1.2. Volumes and bind mounts reside outside the writable layer

When a volume or bind mount is attached to a directory, data at that path is stored in the mount source. It has a lifecycle independent of the container's writable layer.

Example:

~~~bash
docker run -d \
  --name database \
  -v pgdata:/var/lib/postgresql/data \
  postgres:17
~~~

PostgreSQL writes data into the volume named `pgdata`. If the database container is removed and a new container is created with the same volume, the data can still be used.

A bind mount is similar in lifecycle, except the data source is a path on the host:

~~~bash
docker run -d \
  --name api \
  -v /srv/catalog/uploads:/app/uploads \
  example/catalog-api:1.0
~~~

Files in `/srv/catalog/uploads` belong to the host filesystem. Removing the container does not delete that directory.

### 1.3. tmpfs is temporary data in memory

A tmpfs mount stores data in the memory of the host or the Linux environment running Docker. Data is not retained after the container stops or the host reboots.

Example:

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/run/app-cache \
  alpine:3.20 \
  sh -c 'echo temporary > /run/app-cache/state.txt'
~~~

tmpfs is suitable for temporary files, sensitive data that should avoid being written to persistent storage, or short-lived caches. It is not suitable for data that needs to be recovered after the container is stopped.

## 2. What happens when stopping a container?

The `docker stop` command requests the container's main process to terminate gracefully. Docker typically sends SIGTERM, waits for a grace period, and then sends SIGKILL if the process has not stopped.

~~~bash
docker stop database
~~~

After stopping:

- The container transitions to the exited state.
- The writable layer is preserved because the container object still exists.
- Named volumes still exist.
- Anonymous volumes remain attached to the stopped container.
- Bind mounts remain directories or files on the host.
- tmpfs is no longer persistent storage; tmpfs data is lost when the container stops.

You can start the same container again:

~~~bash
docker start database
~~~

Upon restarting, the container reuses its writable layer and the mounts configured when it was created. If the volume still exists and has not been replaced, the application continues to see the old data.

### 2.1. Stop vs. remove

The two commands serve different purposes:

~~~bash
docker stop database
docker rm database
~~~

`stop` halts the process while preserving the container object. `rm` deletes the container object, including its writable layer and container metadata. If data resided only in the writable layer, that data is lost after removal.

Do not use the exited state to conclude that data is lost. An exited container can still retain its writable layer and volume mounts until it is removed.

### 2.2. Restarting a container

The command:

~~~bash
docker restart database
~~~

stops and then starts the same container again. It does not create a new container. The writable layer and volume mounts continue to be preserved according to the container's configuration.

Restarting can be useful when you need to restart a process, but it does not replace backups. If the application has already written bad data or the filesystem is corrupted, restarting does not automatically restore data to a previous state.

## 3. What happens when removing a container?

The command to remove a container deletes the container object and its writable layer:

~~~bash
docker rm database
~~~

If the container is running, you must stop it first or use the force option:

~~~bash
docker rm -f database
~~~

When a container is removed:

| Storage Location | Typical Result on Container Removal |
|---|---|
| Writable layer | Deleted along with the container |
| Image layers | Retained if the image has not been removed |
| Named volume | Retained |
| Anonymous volume | Retained if removal is not requested alongside; can be deleted with the appropriate option |
| Bind mount | Data on the host is retained |
| tmpfs | Temporary data is not retained |

With `docker rm`, the `-v` option requests removal of anonymous volumes attached to the container. Named volumes are not removed by `docker rm -v`.

Example:

~~~bash
docker rm -v old-worker
~~~

This command removes the container and associated anonymous volumes according to Docker's rules. If the container used a named volume, that volume remains intact.

The key point is that a container removal command is not synonymous with deleting every data source that container ever used. Always verify the mount type before acting.

## 4. Lifecycle of each storage type

### 4.1. Named volume

A named volume has a name declared by the user or deployment configuration. Docker manages the storage location and volume lifecycle.

Create a volume:

~~~bash
docker volume create pgdata
~~~

Attach the volume to a container:

~~~bash
docker run -d \
  --name postgres-one \
  --mount type=volume,source=pgdata,target=/var/lib/postgresql/data \
  postgres:17
~~~

Stop and remove the container:

~~~bash
docker stop postgres-one
docker rm postgres-one
~~~

The `pgdata` volume still exists. Create another container and reattach it:

~~~bash
docker run -d \
  --name postgres-two \
  --mount type=volume,source=pgdata,target=/var/lib/postgresql/data \
  postgres:17
~~~

The new container sees the data stored in the volume. This is the standard approach for databases and application data that must survive deployments.

A named volume is only lost when explicitly deleted or removed by a volume management operation with matching scope. Example:

~~~bash
docker volume rm pgdata
~~~

A volume currently in use by a container cannot be removed. Check which containers reference a volume before deleting it.

### 4.2. Anonymous volume

An anonymous volume is created by Docker without a user-chosen name. It can be created via a volume syntax that omits the source name:

~~~bash
docker run -d \
  --name worker \
  -v /var/lib/worker \
  example/worker:1.0
~~~

Docker creates a volume with a random identifier and attaches it to `/var/lib/worker`.

An anonymous volume can survive container removal if the option to delete associated volumes is not used. However, because it lacks a stable name in the configuration, finding and reattaching the exact volume when creating a replacement container is harder. Commands that recreate containers typically create a new anonymous volume unless configured to reuse the old one.

For data that needs to persist across multiple replacements, named volumes are easier to manage and less error-prone.

### 4.3. Bind mount

A bind mount attaches a specific path on the host to the container:

~~~bash
docker run -d \
  --name web \
  --mount type=bind,source=/srv/web-content,target=/usr/share/nginx/html,readonly \
  nginx:alpine
~~~

Data is retained according to the lifecycle of the path on the host. Removing or replacing the container does not delete the contents of the source directory.

Bind mounts are suitable for:

- Source code in development environments.
- Configuration files managed on the host.
- Upload directories or data that host tools need to access.
- Files that need to be shared with a process outside Docker.

You must control read/write permissions, file ownership, absolute paths, and access rights of the container process. A bind mount can also allow a container to modify host data if not mounted read-only.

### 4.4. tmpfs

tmpfs only stores temporary data in memory. When the container stops, tmpfs data is lost; when the container is recreated, the new mount starts empty.

Example:

~~~bash
docker run -d \
  --name api \
  --tmpfs /run/secrets-cache:rw,noexec,nosuid,size=64m \
  example/api:1.0
~~~

tmpfs options and limits must match the platform. tmpfs avoids writing temporary data to persistent storage, but its contents still occupy memory and can affect the workload's memory limits.

## 5. When replacing a container, is data kept or lost?

Replacing a container usually means removing the old container and creating a new container from a new image or configuration. The new container gets a new writable layer, but it can reattach persistent storage sources from the old container.

Example deploying a database with a named volume:

~~~bash
docker run -d \
  --name db-v1 \
  -v catalog-data:/var/lib/postgresql/data \
  postgres:17
~~~

After stopping and removing the old container:

~~~bash
docker stop db-v1
docker rm db-v1
~~~

Create the replacement container:

~~~bash
docker run -d \
  --name db-v2 \
  -v catalog-data:/var/lib/postgresql/data \
  postgres:17
~~~

Data in the `catalog-data` volume is preserved. The writable layer of `db-v1` is not transferred to `db-v2`.

If data was previously written to a path without a mount, data residing in the writable layer will not appear in `db-v2`.

### 5.1. Operation comparison table

| Operation | Container Object | Writable Layer | Named Volume | Bind Mount | tmpfs |
|---|---|---|---|---|---|
| `docker stop` | Preserved | Preserved | Preserved | Unchanged on host | Lost when container stops |
| `docker start` same container | Reused | Reused | Reattached | Reattached | New tmpfs area created |
| `docker restart` | Reused | Reused | Preserved | Unchanged | Temporary data lost on stop |
| `docker rm` | Deleted | Deleted | Preserved | Unchanged | Lost |
| Remove with `docker rm -v` | Deleted | Deleted | Preserved | Unchanged | Lost |
| Create new container | Newly created | New layer | Present only if volume is reattached | Present only if mount is reattached | New, empty area |
| `docker volume rm` | Does not delete container | No effect on layer | Deletes specified volume if no longer in use | No effect | No effect |

The table describes typical behavior. Compose commands, automatic container removal options, and mount configurations may add other behaviors; always read the actual command carefully before running it.

## 6. Using Docker Compose and volume lifecycle

Compose lets you declare volumes alongside services so they can be reused across container recreations.

Example:

~~~yaml
services:
  database:
    image: postgres:17
    volumes:
      - postgres-data:/var/lib/postgresql/data

  api:
    image: example/catalog-api:1.0
    depends_on:
      - database

volumes:
  postgres-data:
~~~

Compose creates or uses a named volume associated with the project. The database writes data to that volume.

### 6.1. docker compose stop and start

~~~bash
docker compose stop
docker compose start
~~~

Containers are stopped and restarted. Container objects, writable layers, and mount configurations are preserved. Named volumes remain attached.

### 6.2. docker compose down

~~~bash
docker compose down
~~~

This command stops and removes containers and networks managed by Compose. Named volumes declared in the Compose file are preserved by default. Bind mounts retain their data on the host.

Anonymous volumes are not deleted by default in some down operations, but because they lack a stable name, a subsequent `up` does not automatically guarantee reattaching the exact old anonymous volume. For data that needs to be reused, explicitly declare a named volume.

Restart the stack:

~~~bash
docker compose up -d
~~~

Compose creates new containers if the old ones were removed. Named volumes are reattached according to the declaration, so data continues to persist.

### 6.3. docker compose down -v

The `-v` option significantly alters the data lifecycle:

~~~bash
docker compose down -v
~~~

This command deletes named volumes declared in the `volumes` section of the Compose project as well as anonymous volumes attached to containers. External volumes are not deleted by this operation.

If a volume contains a database or user files, data can be lost. Only use `down -v` when you intentionally want to wipe the environment's data, such as resetting a lab or a disposable test environment.

Before running, verify the Compose file, project name, volumes, and current environment. A syntactically valid command run against the wrong project can delete data unexpectedly.

### 6.4. docker compose up --force-recreate

You can ask Compose to recreate containers:

~~~bash
docker compose up -d --force-recreate
~~~

Container objects and writable layers are replaced. Named volumes declared in Compose continue to be attached, so data in those volumes is preserved. Bind mounts continue pointing to the declared host paths.

If the application stores important data in the writable layer, that data will not automatically transfer to the new container. This is why data that must be kept needs to be placed in a volume or bind mount.

## 7. Volume mounts and existing data in the image

When attaching a mount to a directory in a container, the mount obscures the contents originally present at that path in the image.

For example, the image has a pre-existing file:

~~~text
/app/config/default.yml
~~~

If an empty bind mount is attached to `/app/config`, the directory contents in the image are obscured while the container runs. The container only sees the contents of the mounted host directory.

With an empty named volume, Docker typically copies existing contents at the mount point in the image into the volume the first time, unless copying is disabled via the `volume-nocopy` option. This can cause a new volume to not be as empty as a user might expect.

Example disabling copy:

~~~bash
docker run -d \
  --mount type=volume,source=app-config,target=/app/config,volume-nocopy \
  example/app:1.0
~~~

You need to understand volume initialization behavior when changing images. If a new image contains different default files, an existing volume still keeps its own data and can obscure the new files in the image. Upgrading default configurations requires an explicit migration or synchronization process.

## 8. --rm and self-removing container lifecycle

The `--rm` option tells Docker to automatically remove the container after its main process exits:

~~~bash
docker run --rm alpine:3.20 sh -c 'echo done'
~~~

This is a convenient option for one-off commands, temporary tools, or jobs that do not require keeping the container for post-run inspection.

When the container removes itself, its writable layer is also lost. Anonymous volumes attached to the container are removed along with the container per `--rm` behavior; named volumes are preserved. Bind mounts are not deleted because the data resides on the host.

Do not use `--rm` for a container that needs to be kept for state investigation or requires long-term lifecycle management. For jobs that need to write output, mount a volume or bind mount for the output directory before running.

Example:

~~~bash
docker run --rm \
  --mount type=volume,source=job-output,target=/output \
  example/report-job:1.0
~~~

After the job finishes, the container is removed, but the `job-output` volume can still be attached to another container to retrieve the results.

## 9. Database data requires dedicated procedures

Named volumes allow database data to survive across container lifecycles, but they do not automatically guarantee consistent backups or compatibility across database versions.

Some principles:

- Use a dedicated volume for the database's data directory.
- Stop the database gracefully before making a filesystem copy if the backup tool requires the database to stop writing.
- Prefer logical backup tools or backup/snapshot mechanisms supported by the database.
- Check version compatibility before attaching a volume to a new database image.
- Do not let two database instances write to the same data directory simultaneously if the database management system does not support that model.
- Verify file ownership and the user running the database inside the container.
- Conduct periodic restore tests, rather than only verifying that backup files exist.

Do not treat reattaching a volume to a new container as a backup. If data is accidentally deleted, encrypted by ransomware, corrupted at the filesystem level, or miswritten by the application, the active volume may contain that exact broken state.

### 9.1. Backing up a volume

For regular file data, you can use a temporary container to archive a volume. Example:

~~~bash
docker run --rm \
  --mount type=volume,source=uploads,target=/data,readonly \
  --mount type=bind,source=/srv/backups,target=/backup \
  alpine:3.20 \
  tar -czf /backup/uploads-backup.tar.gz -C /data .
~~~

The command above reads the contents of the `uploads` volume and writes an archive to the backup directory on the host. Ensure the backup directory exists, is writable, and data is not being modified in a way that makes the snapshot inconsistent while archiving.

For a running database, do not simply tar the data directory directly and consider it a valid backup. Use the database's backup tool or a snapshot method with consistency guarantees appropriate for the database engine.

### 9.2. Restoring a volume

You can create a new volume and extract data into it:

~~~bash
docker volume create uploads-restore

docker run --rm \
  --mount type=volume,source=uploads-restore,target=/data \
  --mount type=bind,source=/srv/backups,target=/backup,readonly \
  alpine:3.20 \
  tar -xzf /backup/uploads-backup.tar.gz -C /data
~~~

After restoring, check file ownership, permissions, directory structure, and contents before attaching the volume to the application. Do not overwrite a volume currently used by production without a cutover plan and rollback capability.

## 10. Safe container replacement procedure

When updating an image or configuration, you can replace a container while preserving data using these steps:

1. Identify all data paths that need to be preserved.
2. Verify whether they are mounted to a named volume or bind mount.
3. Confirm the volume has the correct name and belongs to the right project.
4. Back up the data using a mechanism appropriate for the application.
5. Stop the old container gracefully.
6. Create the new container from the new image and configuration, reattaching the exact volume.
7. Check access permissions and data status.
8. Check health checks, logs, and read/write functionality.
9. Remove old resources only after confirming the new deployment works and the rollback policy permits it.

For databases, schema migrations may be needed before or after switching containers. Migrations must be compatible with the rollback strategy and application version. Do not allow both old and new containers to write to the same volume simultaneously if the application or database does not support concurrent execution.

### 10.1. Inspecting mounts before removal

Use inspect:

~~~bash
docker inspect --format '{{json .Mounts}}' database
~~~

You can view volumes:

~~~bash
docker volume ls
docker volume inspect pgdata
~~~

Check which containers are using the volume and confirm the mount source. Do not rely on container names to infer where data is stored; a container can have multiple mounts and some mounts may have auto-generated names.

### 10.2. Comparing before and after replacement

After creating the new container, verify:

~~~bash
docker inspect --format '{{json .Mounts}}' database-new
docker logs --tail 100 database-new
~~~

For the application, run a query to read sample data or check stored files. Check volume capacity, owner, and permissions if the application cannot read/write.

## 11. Common data loss scenarios

| Scenario | Cause | Prevention |
|---|---|---|
| Container removed and recreated; uploaded files disappear | Files resided only in the writable layer | Use a named volume or bind mount |
| Database starts with an empty data directory | New container did not reattach the old volume | Declare a stable named volume |
| Running `docker compose down -v` wipes the database | Command deletes project volumes | Check and back up before using `-v` |
| Job finishes; output disappears | Used `--rm` without mounting an output directory | Mount a volume or bind mount for output |
| New container cannot see default files from the image | Mount obscures contents at target | Check mount target and volume initialization |
| Anonymous volume is not reused | New container creates a different anonymous volume | Use a named volume |
| tmpfs loses data after stop | tmpfs only stores temporary data in memory | Move data that needs to persist to a volume |
| Volume exists but application cannot read it | Mismatched UID/GID or permissions | Check container user and filesystem permissions |
| Restore corrupts existing data | Extracted into wrong volume or lacked verification | Restore into a new volume and verify before switching |
| Backup file exists but database cannot be restored | Inconsistent filesystem backup or missing metadata | Use a database-supported backup method and test restores |

## 12. Common misconceptions

**Stopping a container loses all data.** Stopping a container does not delete the writable layer or volumes. tmpfs data is lost when the container stops, while other sources have their own lifecycles.

**Removing a container always deletes its volumes.** Named volumes still exist after removing the container. Anonymous volumes may be retained or deleted depending on options and how removal is performed.

**Creating a new container automatically reuses the old anonymous volume.** Anonymous volumes do not have a stable name in configuration. Use named volumes if explicit reuse is needed.

**docker compose down always deletes data.** By default, project named volumes are preserved. The `-v` option requests removal of Compose-managed volumes within the command's scope.

**A volume is a backup.** A volume is merely storage more persistent than the writable layer. It can still be deleted, corrupted, or hold bad data. Independent backups and restore testing are required.

**Mounting a volume does not affect files in the image.** Mounting obscures the contents at the target path; an empty named volume can be initialized by copying contents from the image.

**docker restart creates a new container.** Restart stops and starts the exact same container object. The writable layer is preserved.

**A new image automatically updates data in a volume.** Existing volumes retain their own data. Changing default files in the image does not automatically overwrite data already saved in the volume.

**You can attach one database volume to multiple containers to increase availability.** Do not allow multiple instances to write to the same data directory simultaneously if the database does not support it. Use an appropriate replication architecture or storage solution.

## 13. Hands-on lab: observing data lifecycle

This lab uses Alpine and a named volume to distinguish the writable layer from mounted data.

### 13.1. Create a container and write two types of data

~~~bash
docker volume create lifecycle-data

docker run -d \
  --name lifecycle-one \
  --mount type=volume,source=lifecycle-data,target=/data \
  alpine:3.20 \
  sh -c 'echo persistent > /data/persistent.txt; echo ephemeral > /tmp/ephemeral.txt; sleep 3600'
~~~

`persistent.txt` resides in the volume. `ephemeral.txt` resides in the writable layer.

Verify:

~~~bash
docker exec lifecycle-one cat /data/persistent.txt
docker exec lifecycle-one cat /tmp/ephemeral.txt
~~~

### 13.2. Stop and start the same container

~~~bash
docker stop lifecycle-one
docker start lifecycle-one

docker exec lifecycle-one cat /data/persistent.txt
docker exec lifecycle-one cat /tmp/ephemeral.txt
~~~

Both files are still present because the container object and writable layer are preserved across stop/start.

### 13.3. Remove the container and create a new container

~~~bash
docker rm -f lifecycle-one

docker run --name lifecycle-two \
  --mount type=volume,source=lifecycle-data,target=/data \
  alpine:3.20 \
  cat /data/persistent.txt
~~~

The file in the volume is still present. `/tmp/ephemeral.txt` is gone in the new container because the old container's writable layer was deleted.

### 13.4. Remove the volume after testing

~~~bash
docker rm lifecycle-two
docker volume rm lifecycle-data
~~~

Only remove the volume after confirming the data is no longer needed. In real environments, ensure proper backups and approvals are in place before removing a volume containing business data.

## 14. Checklist before stopping, removing, or replacing a container

- [ ] Identified whether data resides in the writable layer, named volume, anonymous volume, bind mount, or tmpfs.
- [ ] Identified whether the operation is stop, restart, rm, compose down, or recreate.
- [ ] Checked which mounts the container has via docker inspect.
- [ ] Data that needs to be kept is stored in a source with a lifecycle independent of the container.
- [ ] Named volumes have stable names and are declared in deployment configuration.
- [ ] Did not confuse host path, host port, and container path.
- [ ] Checked the impact of `docker rm -v`, `docker compose down -v`, and `--rm`.
- [ ] Backed up data in a manner appropriate for the application.
- [ ] Verified restore capability, ownership, and access permissions.
- [ ] New container attaches the exact right volume and mount target.
- [ ] Verified application read/write functionality after replacement.
- [ ] Prevented multiple instances from writing to the same data directory when unsupported.
- [ ] Retention policy and cleanup procedure exist for unused volumes.

## 15. Conclusion

Data lifecycle depends on where data is stored. The writable layer belongs to the container and is lost when the container is removed; named volumes and bind mounts exist independently of the container; anonymous volumes require careful management because they lack stable names; tmpfs only holds temporary data in memory and is lost when the container stops.

Stopping or restarting the same container generally preserves the writable layer and mounts. Removing and creating a new container creates a new writable layer, but data in volumes or bind mounts can continue to be used if the exact source is reattached. Commands like `docker rm -v`, `docker compose down -v`, and `docker run --rm` can delete resources within their respective scopes. Before replacing a container, inspect mounts, back up data, verify permissions, and test restore capability. When data has an independent lifecycle, containers can be updated and replaced frequently without losing business state.
