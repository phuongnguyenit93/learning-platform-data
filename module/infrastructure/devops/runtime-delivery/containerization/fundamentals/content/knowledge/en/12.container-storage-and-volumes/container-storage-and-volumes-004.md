# Anonymous Volumes and How to Avoid Losing Track of Data You Need to Keep

## Context and objectives

Containers often need to store data that changes during runtime, such as database files, uploads, caches, or processing state. If data resides only in the container's writable layer, removing the container can cause that data to be lost along with the container. Docker volumes separate data from the container lifecycle and allow multiple containers to access a storage area according to configuration.

An **anonymous volume** is a volume automatically created by the container engine with a random identifier name when a user requests a volume mount without providing a name. Common examples include declaring `VOLUME` in a Dockerfile or running a container with a volume mount specifying a target without a source. This volume still has a lifecycle independent of the container, but the hard-to-remember name makes it easy for operators to lose track of it.

An anonymous volume does not by default mean temporary data. In many cases, the volume still exists after the container is removed. However, certain options such as `docker run --rm`, `docker rm -v`, or `docker compose down -v` can delete anonymous volumes. Conversely, when a container is recreated, an old anonymous volume may not be reattached as the operator expects if its identifier and mount configuration were not recorded.

This lesson belongs to the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners can:

- Explain how anonymous volumes are created and how they differ from named volumes.
- Recognize anonymous volumes generated from `VOLUME` in a Dockerfile or a `run` command.
- Distinguish volumes from the writable layer, bind mounts, and tmpfs.
- Identify which volume is attached to a container via inspect.
- Locate anonymous volumes again using volume list, inspect, and container filters.
- Understand the impact of `docker rm`, `docker rm -v`, `docker run --rm`, and Compose `down`.
- Avoid data loss when recreating or replacing containers.
- Back up, restore, and migrate data from an anonymous volume to a named volume.
- Establish naming conventions, tracking, and safe volume cleanup practices.

## What is an anonymous volume?

### Volumes separate data from the container

A container has its own writable layer on top of the immutable layers of the image. When a container writes to the filesystem, changes typically go into the writable layer. If you remove the container, the writable layer is deleted as well.

A volume provides a storage area managed by the container engine and mounted to a path inside the container. Data in the volume exists independently of the writable layer and can be retained when the container is removed.

There are two common types of volumes:

- **Named volume:** has a user-assigned name, such as `app-data`. You can reference this name again in subsequent container creations.
- **Anonymous volume:** the engine automatically assigns an identifier name, typically a long random string. You can access it via the ID/name shown in the volume list or mount details.

Illustration:

    Image layers
        |
        v
    Container filesystem
        |
        +-- writable layer
        |
        +-- /var/lib/app  <---- mount point
                  |
                  v
             Docker volume
             (anonymous ID)

When a volume is mounted at `/var/lib/app`, read/write operations at this path go into the volume. Data is separated from the container's writable layer.

### When is an anonymous volume created?

An anonymous volume can be created in the following ways.

**Dockerfile declaring VOLUME:**

    FROM alpine:3.20
    VOLUME ["/var/lib/app"]

When creating a container from the image, Docker creates a volume to mount at `/var/lib/app` if the user does not provide another mount for that path. The volume name is generated automatically by the engine.

**Specifying a volume target without a source:**

    docker run -d --name app alpine:3.20 sleep 3600
    docker run -d --name app-data alpine:3.20 sleep 3600

The two commands above do not create volumes merely because containers run; a mount must be requested. Example with the `-v` syntax:

    docker run -d --name app \
      -v /var/lib/app \
      my-app:1.0

The short volume syntax specifying only the destination path inside the container tells Docker to create an anonymous volume for that target.

With the `--mount` syntax:

    docker run -d --name app \
      --mount type=volume,target=/var/lib/app \
      my-app:1.0

Since no named source is provided, the engine creates an anonymous volume and attaches it to the target.

### Why are anonymous volumes easy to lose track of?

Volume names generated automatically by the engine usually carry no application or environment meaning. When there are many containers, volumes can appear with long, hard-to-distinguish names. Operators may not know which volume contains data to keep, which belongs to a test container, and which is no longer in use.

Common scenarios:

- Removing a container while the volume remains, and not knowing which volume needs to be reattached.
- Creating a new container from the same image and receiving a brand-new anonymous volume.
- Running Compose `down` then `up` and no longer attaching the exact old anonymous volume.
- Running a prune command that deletes volumes with no container references.
- Having multiple volumes with the same mount path without recording the container, image, and creation time.

Therefore, anonymous volumes are suitable when you want the engine to automatically manage a storage area tied to a container, but they are not convenient for data that needs to be identified, backed up, and reused long-term. For important data, named volumes are generally easier to operate.

## How do anonymous volumes differ from named volumes?

| Criterion | Anonymous Volume | Named Volume |
|---|---|---|
| Name | Engine-generated | User-assigned |
| Identifiability | Hard to read, requires looking up ID and mount | Easy to identify by application/environment |
| Re-referencing | Must save name/ID or find via old container | Reused by stable name |
| Behavior on recreate | May create a new volume if old one is not reattached | Can be redeclared with the same name |
| Sharing across containers | Possible, if you know and attach the exact volume | Convenient via name |
| Suitable for | Auxiliary data or image-required volumes when a stable name is unnecessary | Data needing retention, backup, migration, and long-term operations |
| Main risk | Hard to trace and easy to leave behind or misattach | Can be deleted if an operator actively removes the volume |

Both are engine-managed volumes. The main difference is how they are identified and how their lifecycle is managed, not that anonymous volumes are inherently less durable than named volumes.

### Converting an anonymous volume to a named volume

Docker has no direct rename operation for volumes in the standard workflow. To move to a stable name, create a new named volume, copy the data, verify the result, and then update the container to mount the named volume.

Example creating a volume:

    docker volume create app-data

Copy from the old anonymous volume to the new named volume using a temporary container:

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/source,readonly \
      --mount type=volume,source=app-data,target=/destination \
      alpine:3.20 \
      sh -c 'cd /source && tar cf - . | tar xf - -C /destination'

Replace `ANON_VOLUME_ID` with the actual volume name found from `docker volume ls` or `docker inspect`. Stop the application or bring data to a consistent state before copying, especially for a database actively receiving writes.

After copying, check the files, ownership, size, and the application's ability to read the data. Switch the container to the named volume only after verifying the copy. Keep the source volume until the migration is accepted.

## Lifecycle of an anonymous volume

### When creating a container

When Docker creates a container and needs to mount an anonymous volume, the engine creates the volume and attaches it to the target path. If the image has existing data in the mount point directory and the new volume is empty, Docker typically copies the initial data from the image into the volume. This behavior allows the image to provide data structures or initialization contents.

Example:

    FROM alpine:3.20
    RUN mkdir -p /var/lib/app \
      && echo "initial" > /var/lib/app/state.txt
    VOLUME ["/var/lib/app"]

When creating a container from the image, an empty new volume is mounted at `/var/lib/app`. Under Docker volume's default copy-up behavior, initial contents in the image directory can be copied into the volume.

You can disable copy-up behavior using the `volume-nocopy` option in the `--mount` syntax when appropriate:

    docker run -d \
      --mount type=volume,target=/var/lib/app,volume-nocopy \
      my-app:1.0

Understand the image contents and mount purpose before using `volume-nocopy`; if the application expects pre-existing initialization files in the directory, disabling copy-up can prevent those files from appearing in the new volume.

### When stopping and starting the same container

Stopping a container does not delete the container or the volume. When starting that same container again:

    docker stop app
    docker start app

The container continues to use the mounts configured at creation. The anonymous volume remains attached to that container and data persists.

### When removing a container

The command:

    docker rm app

deletes the container, but usually does not delete anonymous volumes attached to the container. The volume may become unreferenced by any container, yet still exist in the local volume store.

The command:

    docker rm -v app

requests deletion of anonymous volumes attached to the container. Named volumes are not deleted by this option. Distinguish between the two volume types before executing.

### When using docker run --rm

The command:

    docker run --rm \
      --mount type=volume,target=/var/lib/app \
      my-app:1.0

tells Docker to automatically remove the container when the process exits and simultaneously remove anonymous volumes attached to the container. This is convenient for containers used in testing or temporary tasks, but dangerous if the anonymous volume holds data you need to keep.

Named volumes are not deleted simply because the container runs with `--rm`. Nevertheless, do not rely on this difference as a substitute for explicitly specifying the mount type in configuration.

### Behavior table to remember

| Operation | Container | Anonymous Volume |
|---|---|---|
| `docker stop` | Keeps container in stopped state | Preserved and still attached to container |
| `docker start` | Restarts the same container | Reuses old volume |
| `docker rm` without `-v` | Removes container | Typically preserves the volume |
| `docker rm -v` | Removes container | Removes anonymous volumes attached to container |
| `docker run --rm` finishes | Auto-removes container | Auto-removes anonymous volumes attached to container |
| `docker volume rm ID` | Does not remove container | Removes volume if no longer in use |
| `docker volume prune` | Does not remove container | May delete unused volumes depending on prune scope |

Detailed behavior should be checked against the engine and version in use. Before running remove or prune commands, inventory volumes and identify data that must be kept.

## Finding and identifying anonymous volumes

### Listing volumes

Use:

    docker volume ls

The list may contain random volume names, named volumes, and drivers. You can filter volumes no longer in use:

    docker volume ls --filter dangling=true

Dangling volumes are typically volumes not referenced by any container. Dangling does not mean the data is useless; a volume may hold data needing recovery from a removed container.

### Inspecting volume details

Use:

    docker volume inspect VOLUME_NAME

Information typically includes:

- `Name`: volume name or engine-assigned ID.
- `Driver`: volume driver.
- `Mountpoint`: storage location managed by the engine on the host.
- `CreatedAt`: creation timestamp if provided by the driver.
- `Labels`: metadata labels if attached.
- `Options`: driver options.

Do not operate directly on `Mountpoint` inside the engine's internal management directory while a container is using the volume. Use volume commands or a temporary container mounting the volume to back up or restore.

### Identifying the volume attached to a container

Use:

    docker inspect app

You can filter specifically for mounts:

    docker inspect --format '{{json .Mounts}}' app

Each mount may contain `Type`, `Name`, `Source`, `Destination`, `Driver`, `Mode`, and `RW`. For volumes, `Name` identifies the actual volume; `Destination` shows the path inside the container.

If there are multiple volumes, do not rely on display order. Match `Destination` against the data path the application is using.

### Finding containers referencing a volume

You can filter containers by volume:

    docker ps -a --filter volume=VOLUME_NAME

This command helps find containers currently or previously configured to use a volume according to Docker CLI filtering capabilities. Check both running and stopped containers to see where the mount is still declared.

A tracing workflow:

1. List volumes with `docker volume ls`.
2. Retrieve the volume name from `docker inspect` on the old container.
3. Inspect the volume to view metadata and creation time.
4. Find containers referencing the volume.
5. Cross-check mount destination, image, container name, and application.
6. Record which volumes contain data to keep before cleaning up.

## Avoiding losing track of data when recreating containers

### Why might a new container receive a new volume?

Suppose a Dockerfile has:

    VOLUME ["/var/lib/app"]

Create the container the first time:

    docker run -d --name app-v1 my-app:1.0

Docker creates an anonymous volume and attaches it to `/var/lib/app`. The container writes data to this volume.

If you remove the container without removing the volume:

    docker rm app-v1

the old volume can still remain in the volume store. However, when creating a new container:

    docker run -d --name app-v2 my-app:1.0

Docker may create a brand-new anonymous volume for the mount point. Container `app-v2` does not automatically know to reuse the old anonymous volume. The old data may still exist, but the new application writes into a new volume and the operator thinks the data was lost.

You must explicitly find and reattach the old volume if you want to continue using it:

    docker run -d --name app-v2 \
      --mount type=volume,source=ANON_VOLUME_ID,target=/var/lib/app \
      my-app:1.0

However, if the data has long-term value, switching to a named volume avoids relying on random IDs.

### Reattaching volumes in Compose

Docker Compose lets you declare named volumes explicitly:

    services:
      app:
        image: my-app:1.0
        volumes:
          - app-data:/var/lib/app

    volumes:
      app-data:

Compose creates or reuses a volume named according to the project and declaration. You can use an external volume if the volume is managed outside the project:

    volumes:
      app-data:
        external: true
        name: shared-app-data

Ensure the external volume already exists and the name is chosen appropriately for the environment.

If Compose uses target-only mount syntax or the Dockerfile has `VOLUME` without a stable volume name, anonymous volumes can be created. Recreating containers and running down/up can make it hard for operators to determine which volume will be reattached. For data needing retention, declare named volumes in Compose.

### The --renew-anon-volumes option

Docker Compose supports:

    docker compose up -d --renew-anon-volumes

This option tells Compose to create new anonymous volumes instead of retrieving anonymous volumes from previous containers upon recreation. This behavior must be understood before running, as the application will see an empty volume or one reinitialized from the image rather than the old volume's data.

If the goal is to preserve data, do not enable this option indiscriminately. Use named volumes for stable identification, and only use renew when you genuinely want to initialize a fresh storage area.

### Caution with docker compose down -v

The command:

    docker compose down

typically removes containers and networks managed by Compose while preserving volumes by default.

The command:

    docker compose down -v

deletes named volumes declared in the Compose configuration as well as anonymous volumes attached to project containers according to Compose's behavior. This operation can delete data. Do not use `-v` without a backup and confirmation of which volumes need to be kept.

For external named volumes, Compose does not manage their lifecycle the same way as internal project volumes; check the external configuration and Compose version documentation before cleaning up.

## Backing up and restoring anonymous volumes

### Identifying the exact volume before backup

Retrieve the container's mount list:

    docker inspect --format '{{json .Mounts}}' app

Locate the volume attached to the data path, e.g., `/var/lib/app`. Note the exact `Name`. Do not pick a volume merely because its name looks new or old.

If the application is a database, use the database's consistent backup procedure, such as a logical dump or snapshot per product guidelines. Copying files directly while the database is writing can produce an inconsistent backup.

### Backing up with a temporary container

You can mount the volume read-only into a backup container and mount a host directory to receive the archive:

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/data,readonly \
      --mount type=bind,source=/absolute/path/backup,target=/backup \
      alpine:3.20 \
      tar -czf /backup/app-data.tar.gz -C /data .

Replace `ANON_VOLUME_ID` with the actual volume name and replace the bind mount source with an absolute path on the host. Ensure the backup directory exists and the user running Docker has write permission.

The backup container uses `--rm` to remove itself when finished. The source mount is an existing volume mounted read-only; do not use a new anonymous volume as the backup source.

### Restoring into a new volume

Create the target named volume:

    docker volume create app-data

Extract the archive into the volume:

    docker run --rm \
      --mount type=bind,source=/absolute/path/backup,target=/backup,readonly \
      --mount type=volume,source=app-data,target=/data \
      alpine:3.20 \
      tar -xzf /backup/app-data.tar.gz -C /data

Then inspect files and ownership:

    docker run --rm \
      --mount type=volume,source=app-data,target=/data,readonly \
      alpine:3.20 \
      ls -la /data

If the application runs non-root, check UID/GID, mode, ACLs, and traverse permissions. Backup/restore with `tar` may need to preserve owner, group, mode, and timestamps appropriately; choose `tar` options based on data requirements and environment permissions.

Do not delete the source volume immediately after extraction. First, run application tests against the target volume, confirm data completeness, and create an independent backup.

## Cleaning up volumes without accidentally deleting data

### Distinguishing active volumes and dangling volumes

Volumes currently referenced by a container generally cannot be removed directly. Volumes with no container references may appear as dangling. However, an old anonymous volume may still be the sole copy of data after its container has been removed.

Before cleaning up:

    docker volume ls
    docker volume ls --filter dangling=true

Inspect each volume under investigation:

    docker volume inspect VOLUME_NAME

Find referencing containers:

    docker ps -a --filter volume=VOLUME_NAME

If a volume contains data that needs to be kept, reattach or back it up before removing.

### docker volume prune

The command:

    docker volume prune

deletes local volumes not used by any container within Docker's default scope; by default, this usually targets anonymous volumes. The `--all` option can extend pruning to unused named volumes as well.

This is a cleanup command capable of deleting data. Do not run prune unconditionally as a periodic step on a host with important data. Inventory dangling volumes and verify owners and retention first.

### Removing a specific volume

Once you confirm a volume is no longer needed:

    docker volume rm VOLUME_NAME

If the volume is still in use, the engine refuses to delete it. Do not use force or delete data directly inside `Mountpoint` to bypass this check.

### Volume management conventions

For data that needs to be kept:

- Prefer named volumes over anonymous volumes.
- Name volumes after the application, environment, and purpose, e.g., `billing-prod-db`.
- Record the container/service and mount path.
- Use labels when creating named volumes if administrative workflows require owner or environment metadata.
- Back up on a schedule and test restore capability.
- Define a retention period for keeping volumes after container removal.
- Use prune selectively and confirm the list before deleting.
- Do not let important volumes be identified solely by random IDs.

## Podman and anonymous volumes

Podman also supports engine-managed volumes and similar mount syntax. Example:

    podman run -d --name app \
      -v /var/lib/app \
      alpine:3.20 sleep 3600

Listing and inspecting:

    podman volume ls
    podman inspect app
    podman volume inspect VOLUME_NAME

Volume storage results can differ depending on rootless/rootful users and backends. A volume created in rootless Podman for one user will not necessarily appear in rootful Podman storage.

Podman supports named volumes:

    podman volume create app-data
    podman run -d --name app \
      --mount type=volume,source=app-data,target=/var/lib/app \
      my-app:1.0

Check the behavior of `--rm`, volume cleanup, and `prune` commands for the Podman version in use. Do not assume every lifecycle detail is identical to Docker just because the syntax is similar.

## Hands-on lab: finding an anonymous volume and migrating to a named volume

The goal is to create an anonymous volume, write data, remove the container while keeping the volume, identify the remaining volume, and migrate the data to a named volume.

### Step 1: Create a container with an anonymous volume

    docker run -d --name anon-lab \
      --mount type=volume,target=/data \
      alpine:3.20 sleep 3600

The command creates an anonymous volume for the `/data` target because no source volume name was provided.

### Step 2: Write data and identify the volume ID

    docker exec anon-lab sh -c 'echo important-data > /data/record.txt'
    docker inspect --format '{{json .Mounts}}' anon-lab

Record the `Name` value of the mount whose `Destination` is `/data`. You can use:

    docker volume ls

to cross-check the volume name.

### Step 3: Remove the container while keeping the volume

    docker rm anon-lab

Do not add the `-v` option. The volume is no longer referenced by a container, but typically still exists in the local volume store.

Verify:

    docker volume ls --filter dangling=true
    docker volume inspect ANON_VOLUME_ID

### Step 4: Create a new container and reattach the old volume

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/data,readonly \
      alpine:3.20 \
      cat /data/record.txt

Replace the placeholder with the actual volume name. The output should display `important-data`. The `--rm` option here only cleans up the inspection container; mounting an existing volume does not turn it into a new anonymous volume, and it is mounted read-only.

### Step 5: Migrate data to a named volume

Create the volume:

    docker volume create app-data-lab

Copy the data:

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/source,readonly \
      --mount type=volume,source=app-data-lab,target=/destination \
      alpine:3.20 \
      sh -c 'cd /source && tar cf - . | tar xf - -C /destination'

Verify:

    docker run --rm \
      --mount type=volume,source=app-data-lab,target=/data,readonly \
      alpine:3.20 \
      cat /data/record.txt

### Step 6: Clean up the lab

After verifying the data in `app-data-lab`, you can remove the source anonymous volume:

    docker volume rm ANON_VOLUME_ID

Only run this if you replaced the placeholder with the exact ID and no longer need the source. Remove the lab named volume when finished and sure the data does not need to be kept:

    docker volume rm app-data-lab

If you want to keep the results for further practice, do not run the two volume removal commands above.

## Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Anonymous volumes are always deleted when the container is removed | `docker rm` without `-v` typically preserves anonymous volumes |
| Anonymous volumes are temporary data like tmpfs | Anonymous volumes are engine-managed storage and can persist after the container |
| Creating a new container from the same image automatically uses the old volume | The engine may create a new anonymous volume; you must reattach the old volume or use a named volume |
| `docker run --rm` only deletes the container | `--rm` also deletes anonymous volumes attached to the container when it exits |
| `docker rm -v` deletes every volume | This option deletes anonymous volumes attached to the container; named volumes are not deleted by it |
| `docker compose down` always deletes volumes | `down` preserves volumes by default; `down -v` can delete project volumes |
| `docker volume ls --filter dangling=true` only shows junk | Dangling volumes can contain data needing recovery |
| `docker volume prune` is harmless | Prune deletes unused volumes; data no longer referenced by containers can be lost |
| An image's `VOLUME` is a named volume | `VOLUME` declares a mount point; when creating a container, the engine may create an anonymous volume if no other mount is provided |
| You can identify a volume by its `Mountpoint` on the host and edit it directly | `Mountpoint` is managed by the engine; use volume commands or a temporary container to operate on it |

## Key takeaways

An anonymous volume is a volume automatically named by the engine when mounting a target without an explicit volume name. It separates data from the writable layer and can persist after a container is removed with standard `docker rm`. Because random names are hard to recognize, operators must record the volume ID, container, mount destination, and data purpose.

Commands have different lifecycle behaviors: stop/start preserves volumes with the container; `docker rm` typically preserves anonymous volumes; `docker rm -v` and `docker run --rm` can delete anonymous volumes; `docker compose down` preserves volumes by default, whereas `down -v` can delete project volumes. Prune can delete volumes no longer referenced by any container, so dangling does not mean useless data.

For important data, prefer named volumes explicitly declared in `docker run` or Compose. If you currently have an anonymous volume you need to keep, inspect to find its exact ID, back it up or copy it to a named volume, verify the data and permissions, and only then clean up the source volume. Never run remove or prune commands before knowing precisely which volumes contain data that must be preserved.
