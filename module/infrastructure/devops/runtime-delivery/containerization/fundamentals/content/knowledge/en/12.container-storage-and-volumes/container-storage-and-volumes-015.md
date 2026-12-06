# Hands-on Practice: Replacing an Application Container While Preserving Data on a Volume

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, containers are runtime units that can be newly created, stopped, or replaced during releases. Business data that must survive those changes must be stored in a location with a lifecycle independent of the container. Named volumes are a common choice: the image provides the program, the container provides the process and runtime configuration, and the volume holds the data.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lesson walks through replacing an application container with a new image while continuing to use the old volume, verifying data after replacement, backing up and restoring volumes, and avoiding operations that can delete data unintentionally.

After this lesson, learners can:

- Distinguish the lifecycles of images, containers, and volumes.
- Create a named volume and attach it to the application's exact data path.
- Stop, remove, and recreate containers while retaining data on a named volume.
- Update container images or configurations without accidentally creating a new volume.
- Perform the corresponding workflow using Docker CLI and Docker Compose.
- Back up, restore, and verify data inside a volume.
- Plan schema migrations, rollbacks, and data maintenance when releasing new versions.
- Recognize commands that can delete volumes and the data inside them.

## 1. Separating image, container, and volume

Images, containers, and volumes have distinct lifecycles:

- **Image** contains the base filesystem, layers, and metadata needed to create containers. Images are typically replaced when releasing a new application version.
- **Container** is an instance created from an image, with runtime configuration and its own writable layer. Containers can be stopped, removed, and recreated.
- **Volume** stores data outside the container's writable layer. Named volumes can continue to be attached to new containers after old containers are removed.

~~~mermaid
flowchart TD
    I1["Image version 1"] --> C1["Container version 1"]
    I2["Image version 2"] --> C2["Container version 2"]
    V["Named volume: application data"]
    C1 <--> V
    C2 <--> V
    C1 -. "stop and remove" .-> X["Old container removed"]
~~~

When container version 1 is replaced with container version 2, the two containers can successively attach the same named volume. Data stays in the volume while the old container's writable layer is discarded.

This only holds true for data actually written into the volume. If the application writes data to an unmounted directory, that data sits in the writable layer and will be lost when the container is removed.

## 2. Choosing data storage paths in the application

Before replacing a container, identify where the application writes data. Example:

| Data Type | Example Path | Storage Approach |
|---|---|---|
| Database files | `/var/lib/myapp` | Named volume or dedicated storage |
| User-uploaded files | `/srv/myapp/uploads` | Named volume or object storage |
| Temporary files | `/tmp/myapp` | tmpfs or regenerable temporary area |
| Cache | `/var/cache/myapp` | Regenerable cache; volume if needed |
| Logs | stdout/stderr or `/var/log/myapp` | Logging driver or volume/log service |
| Environment configuration | `/etc/myapp` | Config mount or deployment config |

Do not treat every writable directory as data that must be preserved. Caches and temporary files can be regenerated; databases and user files require dedicated storage, backup, and recovery workflows.

Suppose the application writes business data to `/var/lib/myapp`. This will be the named volume's mount point. When the new container is created, Docker reattaches the volume to that exact path so the application reads old data and continues writing new data.

## 3. How does a named volume differ from the writable layer?

If no mount is declared, data written by the application to the container filesystem resides in the writable layer:

~~~bash
docker run -d --name app-no-volume myapp:1.0
~~~

If the application writes to `/var/lib/myapp` without that path mounted, data sits in the writable layer. Removing the container deletes that layer.

With a named volume:

~~~bash
docker volume create myapp-data

docker run -d \
  --name app \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Docker manages the volume named `myapp-data`. When the container is removed, the volume continues to exist until a separate volume removal operation is run. Another container can reattach the same volume.

Use the `--mount` syntax when you want to state mount type, source, and destination explicitly. The `-v myapp-data:/var/lib/myapp` syntax is also valid for named volumes, though you must clearly distinguish volume names from bind mount paths.

## 4. Creating a named volume and inspecting before use

Create the volume:

~~~bash
docker volume create myapp-data
~~~

List volumes:

~~~bash
docker volume ls
~~~

View detailed info:

~~~bash
docker volume inspect myapp-data
~~~

Inspect output shows the driver, volume name, Docker-managed mountpoint, and labels. On Docker Desktop, the actual mountpoint may reside inside the Desktop-managed Linux environment, not necessarily as a path manipulable directly from the host.

Before attaching a volume, verify:

- The volume name that will be reused across deployments.
- The destination path the application actually uses.
- The user and group running the application.
- Whether the volume is new or already contains data.
- Access permissions and backup policies.

If the volume name changes, the new container may receive a different empty volume. Therefore, the volume name is a critical part of deployment configuration.

## 5. Practicing container replacement with the Docker CLI

The following example simulates two application versions using the same named volume. The Alpine image serves as an illustrative process to focus on container and volume lifecycles.

### Step 1: Create the volume

~~~bash
docker volume create app-data
~~~

### Step 2: Create the first-version container and write data

~~~bash
docker run -d \
  --name app-v1 \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.20 \
  sh -c 'printf "record created by version 1\n" > /data/record.txt; exec sleep 3600'
~~~

The command launches a background container, mounts `app-data` at `/data`, writes a line to a file, and keeps the process running. In a real application, this write operation is performed by the application itself.

Read the data:

~~~bash
docker exec app-v1 cat /data/record.txt
~~~

### Step 3: Stop and remove the old container

~~~bash
docker stop app-v1
docker rm app-v1
~~~

The `docker rm` command here omits the `-v` option. The named volume `app-data` remains intact. The writable layer of `app-v1` is discarded, while `record.txt` resides in the volume.

### Step 4: Create a new-version container with the same volume

~~~bash
docker run --rm \
  --name app-v2 \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.21 \
  cat /data/record.txt
~~~

The new-version container reads the file created by the previous version. The image changed from Alpine `3.20` to `3.21`, while the named volume remained `app-data`.

### Step 5: Inspect the volume after replacing the container

~~~bash
docker volume inspect app-data
docker volume ls
~~~

You can launch an extra temporary inspection container to read contents:

~~~bash
docker run --rm \
  --mount type=volume,src=app-data,dst=/data,readonly \
  alpine:3.21 \
  cat /data/record.txt
~~~

Mounting read-only verifies data without allowing the inspection container to modify volume contents.

## 6. Why must you not confuse named volumes with anonymous volumes?

A named volume has a deployer-specified name:

~~~bash
docker run -d \
  --name app \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

An anonymous volume is created without an explicit name:

~~~bash
docker run -d \
  --name app \
  -v /var/lib/myapp \
  myapp:1.0
~~~

Docker assigns an identifier name to an anonymous volume. Without recording that name, finding and reattaching the exact volume on a subsequent deployment becomes harder.

With a named volume, you can reliably reference it by the name `myapp-data`. This is the suitable choice for data that must persist across container replacements.

Some commands behave differently for named vs. anonymous volumes:

- `docker rm container` deletes the container without deleting named volumes.
- `docker rm -v container` requests removal of anonymous volumes attached to the container; named volumes are not deleted this way.
- `docker run --rm` automatically cleans up the container and attached anonymous volumes when the container exits; do not use anonymous volumes for data needing long-term retention without an explicit management process.

For important data, use named volumes and manage their lifecycle as independent resources.

## 7. Replacing a container with a new image while keeping the volume

During a release, you might change:

- Image tag or digest.
- Environment variables.
- Command and entrypoint.
- Resource limits.
- Network, port mappings, and health checks.
- Secret/config mounts.

The named volume is preserved if the new configuration attaches the exact old volume.

Example:

~~~bash
docker stop myapp
docker rm myapp

docker run -d \
  --name myapp \
  --restart unless-stopped \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  -p 8080:8080 \
  myapp:2.0
~~~

In real workflows, save the old configuration and verify the new image before shifting traffic. Do not replace a container while the application is actively writing data unless stopping guarantees a consistent data state.

If downtime must be minimized, you can create the new container on a separate port or network, verify readiness, and then shift traffic. However, two versions should not write to the same volume simultaneously unless the application or database supports concurrent access and data compatibility.

## 8. Replacing containers with Docker Compose

Compose lets you describe services and named volumes in a single configuration file.

Example `compose.yaml`:

~~~yaml
services:
  app:
    image: myapp:1.0
    container_name: myapp
    ports:
      - "8080:8080"
    volumes:
      - app-data:/var/lib/myapp
    restart: unless-stopped

volumes:
  app-data:
~~~

Compose creates the named volume based on the project name and volume key. If the project is named `demo`, the actual name is typically `demo_app-data`. Using the same project name and volume configuration ensures subsequent deployments reference the same volume.

Start:

~~~bash
docker compose up -d
~~~

Inspect:

~~~bash
docker compose ps
docker volume ls
docker inspect myapp
~~~

### Updating the image

Change the image tag in Compose:

~~~yaml
services:
  app:
    image: myapp:2.0
    container_name: myapp
    ports:
      - "8080:8080"
    volumes:
      - app-data:/var/lib/myapp
    restart: unless-stopped

volumes:
  app-data:
~~~

Once `myapp:2.0` is available locally or in an accessible registry, run:

~~~bash
docker compose up -d
~~~

Compose detects configuration/image changes and recreates the container as needed. The volume is preserved as long as the service still mounts the same volume within the same project.

If the image was rebuilt locally without changing the tag, Compose may need to rebuild/pull or force container recreation depending on deployment goals:

~~~bash
docker compose build app
docker compose up -d --force-recreate app
~~~

`--force-recreate` forces container recreation; it does not mean deleting named volumes. Verify volume configuration before running the command.

### Stopping the stack while keeping data

~~~bash
docker compose down
~~~

This command deletes Compose-managed containers and networks while preserving named volumes by default. You can run `docker compose up -d` afterward to recreate containers and attach volumes.

Do not run the following command if you want to keep data:

~~~bash
docker compose down -v
~~~

The `-v` option instructs Compose to delete named volumes declared in the configuration along with anonymous volumes attached to containers. Volumes declared `external` have separate lifecycle rules. Before running cleanup commands, verify precisely which volumes will be deleted.

## 9. Keeping volume names stable across Compose deployments

Compose normally prepends the project name to volume names. Thus, two different directories or two different project names can create two distinct volumes even if both declare the key `app-data`.

You can view actual volume names:

~~~bash
docker compose config
docker volume ls
~~~

If a fixed volume name is needed across deployments, declare the name explicitly:

~~~yaml
volumes:
  app-data:
    name: myapp-production-data
~~~

Or declare a volume managed outside Compose:

~~~yaml
volumes:
  app-data:
    external: true
    name: myapp-production-data
~~~

In the external case, the volume must be created beforehand:

~~~bash
docker volume create myapp-production-data
~~~

Compose will use the existing volume and will not manage its creation/deletion like regular internal volumes. This is useful when data has a lifecycle independent of the stack, though permissions and backups must be managed separately.

## 10. New volumes, old volumes, and copy-up behavior

When mounting an empty named volume onto a directory that already has data in the image, Docker by default can copy the initial contents of the image directory into the volume. This is the copy-up mechanism.

Example Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /var/lib/myapp \
    && printf "initial seed\n" > /var/lib/myapp/seed.txt
~~~

If a new volume is attached to `/var/lib/myapp`, `seed.txt` can be copied into the volume. However, once a volume already contains data, contents in the image do not automatically overwrite volume data.

This matters when changing images:

- The new image may include new default files or directory structures.
- The old volume continues providing contents at the mount point.
- Image contents at that exact mount point are obscured by the volume.
- Updating seed files in the image does not automatically update files already present in the volume.

If initialization data or schemas need updating, use intentional migrations rather than expecting copy-up to run again on an existing volume.

## 11. Backing up volumes before replacing containers

Before upgrading an application or database, have a recoverable backup. For continuously writing applications, ensure data consistency.

Options:

- Stop the application before backing up.
- Use maintenance mode or consistent snapshots from the storage driver.
- Use database-specific backup tools, such as dumps or physical backups per database documentation.
- Back up the volume once the application has flushed data and stopped writing.

Not every filesystem archive creates a consistent backup of an active database. For databases, prefer database-supported backup mechanisms.

### Backing up a volume with a helper container

The example below assumes the application has stopped writing and the named volume is `myapp-data`:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=myapp-data,dst=/data,readonly \
  --mount type=bind,src="$PWD",dst=/backup \
  alpine:3.21 \
  tar -czpf /backup/myapp-data-backup.tar.gz -C /data .
~~~

The helper container mounts the volume read-only and writes the archive to the host's current directory. The `-p` option of `tar` preserves permissions; running the helper as root helps preserve owner/group in the archive on Linux.

Compute checksum:

~~~bash
sha256sum myapp-data-backup.tar.gz > myapp-data-backup.tar.gz.sha256
sha256sum -c myapp-data-backup.tar.gz.sha256
~~~

Store backups in a different location from the running machine/container if recovery from host failure is required. An archive sitting on the same disk does not protect against disk failure or host loss.

### Restoring a volume

Only restore into a clearly identified target volume. Example creating a new volume:

~~~bash
docker volume create myapp-data-restore
~~~

Extract the backup into the new volume:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=myapp-data-restore,dst=/data \
  --mount type=bind,src="$PWD",dst=/backup,readonly \
  alpine:3.21 \
  tar -xzpf /backup/myapp-data-backup.tar.gz -C /data
~~~

Inspect files and ownership inside the restored volume before attaching it to the application:

~~~bash
docker run --rm \
  --mount type=volume,src=myapp-data-restore,dst=/data,readonly \
  alpine:3.21 \
  ls -lan /data
~~~

Do not extract backups into a production volume actively used by the application. Restoring can overwrite or mix old and new data. Use a separate target volume, verify completely, and only then switch the application to that volume.

## 12. Volume access permissions after replacing containers

A new container may run under a different UID/GID than the old version. In that case, the volume retains its current owner/mode and the new application may hit permission denied errors.

Example:

~~~dockerfile
USER 10001:10001
~~~

If the volume root directory belongs to UID `1000` with mode `0750`, user `10001` may be unable to write. Before deploying, you must:

- Identify the UID/GID of the new application.
- Check owner/group and mode inside the volume.
- Check supplementary groups, ACLs, and user namespace mapping.
- Prepare a permission migration if UID/GID changed.
- Test reading/writing under the application's actual user.

Do not run `chown -R` automatically on production volumes on every startup. That operation can be slow, cause heavy I/O, alter permissions on unrelated data, or fail on certain storage types.

## 13. Data migrations and compatibility across versions

Keeping the volume intact does not mean a new image can always read old data. The application may change schemas, file formats, or directory structures.

Before replacing a container, determine:

- Does the new version automatically run migrations at startup?
- Can migrations be re-run safely?
- Do all writers need to stop before migrating?
- Is the new schema compatible with the old version?
- Can binaries be rolled back without rolling back data?
- Is there a backup tested for restore capability?

### Backward-compatible migrations

A safer strategy is to expand the schema first, release an application compatible with both old and new structures, migrate data, and only drop the old structure in a later release. This reduces risk if you need to revert to the previous application version.

### Rollback is not just reverting to the old image

If the new image applied a backward-incompatible schema change, running the old image against the same volume may fail or corrupt data. Rollback must include data decisions:

- Restore a pre-migration backup.
- Run a down migration if supported and tested by the application.
- Keep the old image compatible with the new schema.
- Use an expand/contract strategy to avoid breaking compatibility immediately.

Do not delete the volume during rollback. The volume holds data that must be protected throughout the workflow.

## 14. Stopping the application gracefully before replacing containers

When a container is stopped abruptly, the application may not have flushed buffers or finished transactions. Configure appropriate shutdown timeouts and signal handling.

Docker sends the stop signal to the container's main process. The application should handle `SIGTERM` to:

- Stop accepting new requests or jobs.
- Finish or safely cancel in-flight work.
- Commit/roll back transactions.
- Flush data and close files.
- Close database and message broker connections.

You can configure the timeout:

~~~bash
docker stop --time 30 myapp
~~~

After the wait period, Docker may send `SIGKILL` if the process has not exited. Appropriate duration depends on the application and workload. If the entrypoint uses a shell wrapper, ensure signals are forwarded to the application process, typically via `exec`.

Do not use `docker kill` as a default step when deploying applications with active data writes.

## 15. Commands requiring caution because they can delete data

| Command | Impact | What to Check |
|---|---|---|
| `docker rm app` | Removes container; named volumes are kept | Whether container wrote data outside volumes |
| `docker rm -v app` | Requests removal of anonymous volumes attached to container | Whether volumes are anonymous and hold data to keep |
| `docker volume rm myapp-data` | Deletes specified named volume | Whether backed up and exact volume confirmed |
| `docker compose down` | Deletes project containers and networks; keeps named volumes by default | Project config and active volumes |
| `docker compose down -v` | Deletes Compose-managed volumes in command scope | Whether you are certain you want to delete data |
| `docker volume prune` | Deletes unused volumes within prune scope | Whether dormant volumes are awaiting reuse |

In particular, never use `docker compose down -v` or `docker volume prune` as a default cleanup step in release pipelines. A volume not currently attached to a container may still hold data needed for the next deployment or recovery.

## 16. Hands-on practice: upgrading application version with Compose

Suppose an application writes data to `/var/lib/myapp`. Create `compose.yaml`:

~~~yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "echo version-1 >> /var/lib/myapp/releases.txt; exec sleep 3600"]
    volumes:
      - app-data:/var/lib/myapp

volumes:
  app-data:
~~~

Start:

~~~bash
docker compose up -d
docker compose exec app cat /var/lib/myapp/releases.txt
~~~

Note the actual volume name:

~~~bash
docker volume ls
~~~

Update image and command to version 2:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "echo version-2 >> /var/lib/myapp/releases.txt; exec sleep 3600"]
    volumes:
      - app-data:/var/lib/myapp

volumes:
  app-data:
~~~

Recreate the container:

~~~bash
docker compose up -d --force-recreate
docker compose exec app cat /var/lib/myapp/releases.txt
~~~

The file must contain both `version-1` and `version-2` lines, because the new container reused the old named volume. Inspect mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q app)"
~~~

At the end of the lab, you can tear down the stack:

~~~bash
docker compose down
~~~

The named volume remains. You can start it again with `docker compose up -d` and verify the data once more. Do not add `-v` if the goal is to preserve data.

## 17. Verification after replacing a container

Do not just verify the new container is in the `running` state. Verify the data and the application's ability to use it.

Verification checklist:

1. The new container uses the intended image tag/digest.
2. Mount source is the exact old named volume.
3. Destination matches the application's data path.
4. Owner, group, and permissions match the new UID/GID.
5. The application can read existing data.
6. A test write operation or test transaction succeeds.
7. New data persists after the container is recreated again.
8. Logs show no migration, permission, or corruption errors.
9. The latest backup is readable and restore procedures have been verified.

Useful commands:

~~~bash
docker compose ps
docker compose logs --tail=100 app
docker volume inspect myapp-data
docker inspect --format '{{json .Mounts}}' myapp
~~~

If using a Compose-generated volume name, retrieve the actual name from `docker volume ls` or the resolved config via `docker compose config`.

## 18. Common misconceptions

**"Removing a container deletes named volumes."** Removing a container does not automatically delete named volumes. Volumes have their own lifecycle and persist until removed via a volume management operation.

**"Restarting a container is replacing a container."** Restart stops and starts the same container, keeping its writable layer. Recreating builds a new container, usually from a new image/configuration.

**"Using the same mount destination automatically reuses data."** You must mount the exact source volume. Two different volumes attached to the same destination still hold different data.

**"A new volume is always empty."** Docker can copy up image directory contents into a new empty volume. Volumes that already have data are not automatically overwritten by a new image.

**"Compose down always deletes volumes."** `docker compose down` keeps named volumes by default. Only the `-v` option requests deleting Compose-managed volumes within the command's scope.

**"Data inside a volume needs no backup."** Volumes can still be deleted, corrupted, miswritten, or altered by migrations. Backups and restore testing are required.

**"Rollback only means switching the image back to the old tag."** The old image may be incompatible with schemas altered by the new version. Rollbacks must account for data state as well.

**"If the volume is attached properly, the app can definitely write."** UID/GID, owner, mode, ACLs, and security policies can still block access.

## 19. Check your understanding

Explain or walk through the following scenarios:

1. Container version 1 writes files to `/var/lib/app`, mounted with named volume `app-data`. After removing the container and creating version 2 with the same volume, why are the files still there?
2. What happens if the new container accidentally mounts a different volume to the same destination?
3. Distinguish `docker stop`/`docker start` from `docker rm` followed by `docker run` when changing images.
4. Why does `docker compose down` preserve data while `docker compose down -v` can delete data?
5. An old volume has owner `1000:1000`, while the new image runs as UID `10001`. What needs to be done before shifting traffic?
6. Why should database files not be backed up by tarring the volume while the database is still writing without a consistent snapshot mechanism?
7. The new image runs a backward-incompatible migration. Why might simply reverting to the old image fail to restore the application?
8. How do you verify the new container still holds old data after Compose recreates a service?
9. When is an init service needed to normalize volume permissions, and why should `chown -R` not run on every startup?
10. Why should named volumes be named and managed stably across deployments?

## 20. Key takeaways

- Images, containers, and volumes have separate lifecycles. Replacing a container does not lose a named volume unless the volume is deleted.
- Attaching the same named volume to the exact destination lets the new container continue using the old container's data.
- Data residing in the writable layer is not preserved when a container is removed; only data written to volumes or independent storage has a separate lifecycle.
- Use `docker rm` without `-v` to remove a container while keeping named volumes; manage volumes with dedicated commands.
- In Compose, `docker compose down` preserves named volumes by default; `docker compose down -v` can delete Compose-managed volumes.
- Backups must be application-consistent, include appropriate checksums or metadata, and be restore-tested.
- Check UID/GID, ownership, and permissions when a new version changes the application user.
- Schema migrations and rollbacks must account for both images and data; reverting the image does not automatically undo changes inside the volume.
- Verify source volume, destination, read/write data, and logs after every recreation.
