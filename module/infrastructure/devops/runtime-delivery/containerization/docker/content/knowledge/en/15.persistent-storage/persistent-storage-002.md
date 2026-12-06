# Distinguishing Named Volumes, Anonymous Volumes, Bind Mounts, and tmpfs

When creating containers from the same Docker image, an application may need to store a database, read source code on a developer's machine, write temporary files, or retain data after a container is deleted and recreated. Those needs **should not be solved by writing everything into the container's writable layer**: this writable layer is tied to the container's lifecycle and disappears when the container is removed.

Docker provides several mount mechanisms, among which four frequently confused types are **named volumes**, **anonymous volumes**, **bind mounts**, and **tmpfs**. All of them can appear as ordinary directories inside a container, yet they differ in **data source**, **who manages them**, **reusability**, **when data is lost**, and **security risks**.

This lesson belongs to the **Persistent Storage** chapter of the Docker module. Its goal is to help learners choose the right storage mechanism when using Docker Engine, Dockerfiles, Compose, and application deployments, while avoiding data-loss mistakes during container recreation or resource cleanup.

> **Lab environment:** The main examples use the Linux container `busybox:1.36` and Docker Engine or Docker Desktop. Host file preparation commands are written for Bash/Linux/macOS/WSL; PowerShell users need to adapt `$(pwd)`, `printf`, and shell variable syntax. The hands-on exercises only create names starting with `storage-lab-`.

## 1. Why Are Storage Mounts Needed Outside the Writable Layer?

An image contains the initial content layers. Each container typically has its **own writable layer** to record filesystem changes throughout the container's lifecycle. Data residing only in the writable layer still exists when **restarting the same container**, but is gone once that container is **removed**. A new container created from the old image does not automatically inherit files from a deleted writable layer.

A mount is attached at a path inside the container so the application uses data stored elsewhere:

```mermaid
flowchart LR
    IMG["Image layers<br/>read-only"] --> CTR["Container filesystem"]
    WR["Writable layer<br/>tied to container lifecycle"] --> CTR
    NV["Named volume<br/>Docker-managed, named"] -->|"mount /data"| CTR
    AV["Anonymous volume<br/>Docker-managed, random name"] -->|"mount /scratch"| CTR
    BM["Bind mount<br/>path on Docker host"] -->|"mount /workspace"| CTR
    TMP["tmpfs<br/>host memory"] -->|"mount /run/cache"| CTR
```

**Distinguish two concepts:** *Persistence* means data survives an event such as stop/remove/recreate. *System-level backup and durability* protect data against disk loss, host failure, accidental deletion, application bugs, or the need for point-in-time recovery. A persistent named volume **is not automatically backup, replication, or high availability**.

## 2. Comparison Table of the Four Mount Types

| Criterion | Named volume | Anonymous volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| **Data source** | Volume managed by Docker with a chosen name | Volume managed by Docker with a random name | Specific file or directory on the Docker daemon host | Temporary filesystem in host memory |
| **How specified** | `-v mydata:/data` | `-v /data` | `-v /host/path:/data` | `--tmpfs /run/cache` |
| **Has a reusable name?** | Yes, stable name | Has a random name for lookup, **not automatically reattached** | Uses host path | No volume name |
| **Across stop/start of same container** | Data remains | Data remains | Remains if host data still exists | **tmpfs data is lost after stop** |
| **Across container removal** | Usually remains; can be deleted by volume management commands | Usually remains unless an anonymous-volume removal option is used | Remains on host unless deleted separately | **Lost** |
| **Across recreate** | Easily reattached by the same name | Not automatically reattached unless random ID/name is explicitly passed | Reattached via the same host path | Each container gets a fresh tmpfs |
| **Suitable for sharing between containers** | Same volume can be mounted; must control concurrent access/writes | Possible if random name is known, though inconvenient | Possible if same host/path | Not for sharing tmpfs directly between containers |
| **Direct access from host** | Not a recommended management interface; use Docker/helper container | Same as named volume | Convenient because host holds the source | Not a persistent data path on the host |
| **Suitable scenarios** | Databases, uploads, data needing reuse | Data separated from writable layer without needing a pre-managed name | Dev source code, configs, host artifacts | Temporary cache, intermediate files, non-retained data |

**One sentence to remember each:**

- **Named volume:** "Docker keeps the data and I know the name to reuse it."
- **Anonymous volume:** "Docker keeps the data but picks the name itself; I must actively track and manage it if I want to reuse it."
- **Bind mount:** "I point directly to an actual path on the host for the container."
- **tmpfs:** "I want a temporary directory in memory; stopping the container clears it."

## 3. Reading `-v` and `--mount` Syntax Without Confusion

Two common CLI forms are `-v` (short for `--volume`) and `--mount`. `--mount` is usually easier to read when there are multiple options because it explicitly states `type`, `source`, and `target`.

### 3.1. Equivalent Examples

```bash
# Named volume (Docker-managed)
docker run --rm -v storage-lab-data:/data busybox:1.36 ls /data
docker run --rm --mount type=volume,source=storage-lab-data,target=/data \
  busybox:1.36 ls /data

# Anonymous volume (no source specified)
docker run --rm -v /scratch busybox:1.36 ls /scratch
docker run --rm --mount type=volume,target=/scratch busybox:1.36 ls /scratch

# Bind mount (example with an existing host path)
docker run --rm -v "$(pwd)/storage-lab-bind:/workspace" busybox:1.36 ls /workspace
docker run --rm --mount "type=bind,source=$(pwd)/storage-lab-bind,target=/workspace" \
  busybox:1.36 ls /workspace

# tmpfs (no source)
docker run --rm --tmpfs /run/work:size=16m busybox:1.36 ls /run/work
docker run --rm --mount type=tmpfs,target=/run/work,tmpfs-size=16777216 \
  busybox:1.36 ls /run/work
```

**The bind mount commands above assume** `./storage-lab-bind` already exists on the machine with the relevant Docker daemon. Create it first with `mkdir -p ./storage-lab-bind` in Bash. Colons in `-v` can separate **source : target : options**; however, `-v /scratch` only has a target, so it creates an **anonymous volume**, not a bind mount of the host path `/scratch`.

### 3.2. Quick Syntax Comparison

| Type | `-v` | `--mount` |
| --- | --- | --- |
| Named | `-v appdata:/var/lib/app` | `--mount type=volume,src=appdata,dst=/var/lib/app` |
| Anonymous | `-v /var/lib/app` | `--mount type=volume,dst=/var/lib/app` |
| Bind read-only | `-v /srv/config:/config:ro` | `--mount type=bind,src=/srv/config,dst=/config,readonly` |
| tmpfs | **Not a volume with `-v`** | `--mount type=tmpfs,dst=/run/temp` or `--tmpfs /run/temp` |

A common time-waster: `-v /srv/missing:/config` in the bind case often **automatically creates the missing source directory** on the Docker host (instead of creating a config file). By contrast, `--mount type=bind,source=/srv/missing,target=/config` fails by default if the source does not exist, unless a source-creation option such as `bind-create-src` is used in a supported version. For configuration files, **create/verify the exact file first** and prefer syntax that validates the source to avoid accidentally mounting an empty directory over a required file.

## 4. Named Volume: Named Data, Easy to Reuse

Named volumes are managed through Docker Engine with a stable name chosen by the user. Docker may use the default `local` driver or another driver/plugin depending on configuration. Although data resides on host/driver storage, the recommended way to interact with it is via the Docker CLI and containers granted the mount—**not directly editing Docker's internal directories**.

### 4.1. Practice: Create, Write, Remove Container, Then Read Back

```bash
# Create a volume scoped to the lab.
docker volume create storage-lab-named

# First container writes a file and removes itself on exit.
docker run --rm \
  --mount type=volume,source=storage-lab-named,target=/data \
  busybox:1.36 sh -c 'printf "named-survives\n" > /data/proof.txt'

# Second container reattaches THAT SAME volume and reads the file.
docker run --rm \
  --mount type=volume,source=storage-lab-named,target=/data \
  busybox:1.36 cat /data/proof.txt
```

Expected output:

```text
named-survives
```

This is key proof: the container that created the file was removed by `--rm`, yet **the named volume was not removed by `--rm`**. Another container can still read the file because it attached the **same volume name**.

Inspect metadata:

```bash
docker volume ls
docker volume inspect storage-lab-named
```

`docker volume inspect` typically shows `Name`, `Driver`, `Scope`, and `Mountpoint`. On Docker Desktop, the mountpoint may live inside a Linux VM; with a remote Docker context, this data is managed by the daemon/builder and is not necessarily a directory directly accessible on the machine running the CLI.

### 4.2. Use Cases

- Database or queue data that must persist across container recreations.
- User-uploaded data, application state, or artifacts that must continue to be used after deployment.
- Data intentionally accessed by another service; requires synchronization and permission management if multiple processes write concurrently.
- Backup/restore or migration workflows with clearly defined volume names.

**Named volumes do not automatically sync to other hosts.** Moving a container from Docker host A to Docker host B with the same name `storage-lab-named` does not guarantee it contains the same data. You need backup/restore, a shared volume driver/storage, or a copy mechanism matching the deployment architecture.

## 5. Anonymous Volume: A Real Volume, but Named by Docker

An anonymous volume is still a **Docker-managed volume**, not a temporary folder inside the writable layer. The difference is that **the creator does not specify a source name**. Docker generates a random name/ID; the volume can still exist after the container is removed if no corresponding volume-removal option is used.

### 5.1. Practice: Save the Random Name, Remove Container, and Reattach

Run the commands below **in the same Bash terminal**, because the `ANON_NAME` variable is stored in the current shell:

```bash
# Do not use --rm on this container: we want to observe the volume after removal.
docker run -d --name storage-lab-anon \
  -v /scratch \
  busybox:1.36 sleep 3600

docker exec storage-lab-anon sh -c \
  'printf "anonymous-survives\n" > /scratch/proof.txt'

# Find the name of the volume attached to the exact target /scratch.
ANON_NAME="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/scratch"}}{{.Name}}{{end}}{{end}}' \
  storage-lab-anon)"
printf 'Anonymous volume name: %s\n' "$ANON_NAME"

# Remove the container WITHOUT using -v.
docker rm -f storage-lab-anon

# Explicitly specify the old volume ID/name to reattach.
docker run --rm \
  --mount "type=volume,source=$ANON_NAME,target=/scratch" \
  busybox:1.36 cat /scratch/proof.txt
```

Expected output: `anonymous-survives`. The Docker-managed volume still exists after `docker rm -f` without `-v`. Because we saved the random name, we can reattach it by name like a normal volume.

Clean up only the verified lab anonymous volume:

```bash
docker volume rm "$ANON_NAME"
```

**Warning:** Do not run `docker volume rm "$ANON_NAME"` if the variable is empty or you are unsure it points to the right lab volume. Check `docker volume inspect "$ANON_NAME"` before deleting in a shared environment. If the anonymous volume is being used by another container, Docker may refuse to remove it.

### 5.2. Difference Between `--rm`, `docker rm`, and `docker rm -v`

| Action | Effect on anonymous volume |
| --- | --- |
| `docker stop CONTAINER` | Does not delete the volume |
| `docker start CONTAINER` | The old container continues using the attached volume |
| `docker rm CONTAINER` | Does not delete anonymous volumes by default |
| `docker rm -v CONTAINER` | Requests removal of anonymous volumes attached to the container when possible; does not delete named volumes just from `-v` |
| `docker run --rm -v /scratch ...` | When the container exits and is auto-removed, the anonymous volume **created by the container** is usually removed with it |
| `docker volume rm VOLUME_NAME` | Removes the specified volume when no container uses it |

Because each new `docker run -v /scratch` can create **a new volume**, anonymous volumes are inconvenient for data that must continue seamlessly across recreations. They can accumulate as unused volumes without a cleanup process.

### 5.3. Dockerfile `VOLUME` and Anonymous Volumes

A Dockerfile can declare:

```dockerfile
FROM busybox:1.36
VOLUME ["/var/lib/app"]
CMD ["sleep", "3600"]
```

`VOLUME` is metadata about a volume path in the image. When a container is created without a matching mount overriding that path, Docker typically creates an **anonymous volume** for `/var/lib/app`. **`VOLUME` does not name the volume after the application** and does not replace explicit named volume declarations at deployment time.

In Compose or `docker run`, explicitly attach a managed named volume if that data must be reused after recreate. For third-party images, inspect declared `VOLUME` paths to avoid unexpected anonymous volumes.

## 6. Bind Mount: Using Files/Directories From the Docker Host

A bind mount attaches **a specific host path** into a container. It is commonly suited for software development (editing code on the host and seeing it inside the container), reading host-managed configs, or writing output files to a chosen directory.

**Unlike volumes:** Docker does not manage the full lifecycle of the source path. The directory/file resides on the host and remains after the container is removed **as long as the host file itself is not deleted**. When moving the service to another machine, ensure the new host has the corresponding path and data.

### 6.1. Practice: Two-Way Changes Between Host ↔ Container

On Bash/Linux/macOS/WSL, prepare the source **only inside the lab directory**:

```bash
mkdir -p ./storage-lab-bind
printf 'written-by-host\n' > ./storage-lab-bind/proof.txt

# Container reads the host file and creates an additional file on the host via the bind mount.
docker run --rm \
  --mount "type=bind,source=$(pwd)/storage-lab-bind,target=/workspace" \
  busybox:1.36 sh -c \
  'cat /workspace/proof.txt; printf "written-by-container\n" > /workspace/from-container.txt'

# Check from the host after the container has been removed.
cat ./storage-lab-bind/from-container.txt
```

Expected output:

```text
written-by-host
written-by-container
```

Both files reside in the host directory `./storage-lab-bind`, so they do not disappear when the demo container is removed. This is **the same shared data**, not a one-time copy like `docker cp`.

### 6.2. Reading Host Files in Read-Only Mode

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/storage-lab-bind,target=/workspace,readonly" \
  busybox:1.36 cat /workspace/proof.txt
```

Use `readonly`/`ro` when the application does not need to modify configs or source code. Note that `readonly` applies only to the mount inside the container; other users/processes on the host can still modify the file according to their permissions.

### 6.3. Remote Daemon and Docker Desktop Considerations

**Bind mounts are resolved on the machine running the Docker daemon**, not an automatic file-upload mechanism from the CLI machine to a remote server. When a Docker context points to an Engine on another machine, the `/srv/app` path in `--mount type=bind,source=/srv/app` refers to the filesystem **of the host running the daemon**.

Docker Desktop has a filesystem sharing mechanism between the user's machine and the daemon's Linux VM, allowing common host paths to work. However, sharing permissions, I/O performance, and Windows/PowerShell path syntax differ from Bash; verify the exact path in the environment being used.

### 6.4. Permission and Security Risks

Bind mounts are writable by default. Carelessly mounting `/`, system directories, credentials, or the Docker socket from the host can allow a container process to read or modify sensitive resources according to the granted permissions. **Do not mount the entire host filesystem tree just to view one file.**

When an application needs to read a config file, prefer mounting that exact file or directory in read-only mode. On Linux using SELinux, appropriate mount labels like `:z`/`:Z` may be required when permitted and aligned with policy; do not disable host protection mechanisms indiscriminately.

## 7. tmpfs: Data Existing Only While the Container Runs

`tmpfs` is a temporary memory-based filesystem provided by the Linux kernel. Docker mounts tmpfs at a path inside the container, suitable for data **that does not need to persist after the container stops**, such as temporary caches, intermediate files, or certain temporary secrets when supplied by an appropriate mechanism.

Unlike named/anonymous volumes or bind mounts, tmpfs **does not use a persistent host directory** to survive across container lifecycle transitions; data is lost when the container stops. In Docker, tmpfs is supported for Linux containers and is not a volume shared across multiple containers.

### 7.1. Practice: Data Is Lost After Stop/Start

```bash
# Container only runs sleep, does NOT recreate the file at startup.
docker run -d --name storage-lab-tmpfs \
  --mount type=tmpfs,target=/run/work,tmpfs-size=16777216 \
  busybox:1.36 sleep 3600

docker exec storage-lab-tmpfs sh -c \
  'printf "temporary-data\n" > /run/work/proof.txt'
docker exec storage-lab-tmpfs cat /run/work/proof.txt

# Stop clears the tmpfs contents.
docker stop storage-lab-tmpfs
docker start storage-lab-tmpfs

# Now the fresh tmpfs mount no longer has the previous file.
docker exec storage-lab-tmpfs sh -c \
  'test ! -e /run/work/proof.txt && echo "tmpfs-cleared-after-stop"'

docker rm -f storage-lab-tmpfs
```

Expected output: before stop it prints `temporary-data`, after start it prints `tmpfs-cleared-after-stop`. The lab deliberately makes the main process run `sleep` and uses `docker exec` to write the file, avoiding a startup command recreating the file and making you think tmpfs data survived.

### 7.2. tmpfs Does Not Mean "Free Memory" or "Never Touches Disk"

- Memory used by tmpfs counts toward the container's memory/cgroup resource limits on Linux. If tmpfs fills up or exceeds the memory limit, the application may fail writes, get OOM-killed, or affect other workloads.
- `tmpfs-size` sets a capacity limit for the mount; it **does not allocate extra RAM** beyond the configured memory limit.
- The kernel may write part of tmpfs data out to **swap** if host configuration allows it. Therefore, never claim every byte of tmpfs is guaranteed never to appear on physical storage.
- tmpfs data disappears when the container stops, but **it is not a certified secret-erasure mechanism**. For secrets, use proper secret management/delivery solutions, swap/memory policies, and access controls.
- tmpfs is not designed to share the same mount across multiple containers like a named volume.

If the application wants temporary files that exist only while running, choose tmpfs with a reasonable size limit. For audit data, databases, or uploads that must be preserved, **do not use tmpfs as the sole storage location**.

## 8. Mounts Obscuring Existing Data and the Copy-Up Mechanism

This is one of the reasons learners think files "disappeared."

Suppose an image already contains `/app/config/default.json`. If you attach a **bind mount or a non-empty volume** onto `/app/config`, the directory contents from the image are normally **obscured** by the mount. They are not deleted from the image, but processes inside the container see the data from the mount source at that path.

```mermaid
flowchart TD
    I["Image has /app/config/default.json"] --> M{"Mount onto /app/config"}
    M -->|"Bind mount / volume with existing content"| H["Files from mount source obscure image contents"]
    M -->|"Empty volume, default copy-up"| V["Docker copies image target data into the new volume"]
    M -->|"Empty volume with volume-nocopy"| E["No copy, target appears as an empty volume"]
    M -->|"tmpfs"| T["Target uses temporary filesystem, obscuring image contents"]
```

### 8.1. New Named/Anonymous Volumes Can Be Initialized From the Image

When an **empty volume** is mounted onto a path that **already has files in the image**, Docker by default can **copy those files from the image into the volume** to initialize it. This applies to both named and anonymous volumes. When the volume is **not empty**, existing data in the volume takes precedence at the target.

If you do not want this copy-up behavior, use `volume-nocopy`:

```bash
# Syntax example: do not copy existing files from /etc in the image into the new volume.
docker volume create storage-lab-nocopy
docker run --rm \
  --mount type=volume,source=storage-lab-nocopy,target=/etc,volume-nocopy \
  busybox:1.36 true
docker volume rm storage-lab-nocopy
```

**Note:** This example only illustrates the option; mounting over `/etc` can cause missing system configuration files for complex applications. In practice, use an application data target such as `/var/lib/app` and control contents via the image or an initializer.

A bind mount **does not automatically copy** existing files from the image into the host directory. Therefore, if you bind an empty host directory onto `/app/config` while the application expects `default.json` from the image, the application may report "file not found." The proper fix is supplying the file on the host or designing an appropriate mount path, not assuming Docker deleted image data.

## 9. Data Lifecycle: Restart, Remove, Recreate, Prune

| Action | Writable layer | Named volume | Anonymous volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- | --- |
| `docker restart` same container | Remains | Remains | Remains | Host files remain | **tmpfs data lost** due to stop |
| `docker stop` then `start` | Remains | Remains | Remains | Host files remain | **Lost** |
| Default `docker rm` | **Lost** | Remains | Usually remains | Host files remain | Lost |
| Recreate from image, attach same source | New layer, does not inherit old layer | **Remains** if reattached with exact name | Does not auto-reconnect old volume unless ID is specified | **Remains** if host path is preserved | New empty tmpfs |
| Remove volume / delete host file / policy cleanup | Not applicable | **Can be lost** | **Can be lost** | **Can be lost** | No persistent data |
| Loss of Docker host/disk without backup | Risk of loss | **Risk of loss** | **Risk of loss** | **Risk of loss** | Lost |

This table reflects the **default behavior** of a typical Docker Engine, assuming the underlying storage remains healthy and no application actively deletes data. A container or process with write permission can still delete data inside named volumes and bind mounts. Therefore, "persistent" does not mean "immutable."

### 9.1. Cleanup Commands That Can Destroy Data

- `docker volume rm NAME` deletes the specified volume if it is no longer in use. Only use once you confirm the data is no longer needed.
- `docker rm -v CONTAINER` requests removal of anonymous volumes attached to the container. Named volumes are not deleted solely because of this flag.
- `docker volume prune` (and options depending on Docker version) removes unused volumes matching the command scope/filters; on a shared host you must **verify the exact objects that will be affected**.
- `docker compose down` by default removes containers and networks in the project, **without deleting named volumes** defined by the project.
- `docker compose down -v` deletes **named volumes declared in Compose** and anonymous volumes attached to project containers; external volumes are not removed by this mechanism.
- Deleting a bind-mount directory on the host or wiping/formatting the disk holding it is a **host operation**; Docker cannot recover the data on its own.

**In production:** Never run `prune` or `down -v` as a "routine cleanup" step without evaluating volume names, backups, retention, rollback, and data ownership.

## 10. Docker Compose: Representing All Four Types

Suppose the project has `compose.yaml` and the `./storage-lab-config` directory has already been created:

```yaml
services:
  demo:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      # Named volume: persists and is reused by name (Compose-managed).
      - app-data:/var/lib/app

      # Anonymous volume: Docker generates a name when the container is created.
      - /scratch

      # Bind mount: host directory, read-only inside the container.
      - ./storage-lab-config:/config:ro

    # tmpfs: temporary data, lost when the service stops.
    tmpfs:
      - /run/cache:size=16m

volumes:
  app-data:
```

Prepare and test:

```bash
mkdir -p ./storage-lab-config
printf 'mode=demo\n' > ./storage-lab-config/app.conf

docker compose config
docker compose up -d
docker compose exec demo sh -c 'echo persisted > /var/lib/app/value.txt'
docker compose exec demo sh -c 'cat /config/app.conf; cat /var/lib/app/value.txt'

# Inspect the service's actual mount sources.
docker compose ps -q demo
docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q demo)"
```

**Important behaviors:**

- `app-data` is the **logical name** in Compose; the actual volume name typically has a project-name prefix, e.g., `myproject_app-data`. Check `docker volume ls` / `docker volume inspect` to confirm.
- `- /scratch` is an **anonymous volume**; after `docker compose down` it is typically not removed immediately, yet the next `up` **does not automatically reattach the old volume** because it lacks a stable name in the configuration.
- `./storage-lab-config` is a **bind mount**; files remain on the host and are read-only as seen from inside the container.
- `/run/cache` is **tmpfs**, not a persistent data directory.

End the Compose exercise with `docker compose down` inside the exact lab directory. **Do not use `docker compose down -v` just for routine cleanup** when data is still needed. For a dedicated lab you can delete the named volume after confirming the actual name and that the data is no longer needed; anonymous volumes should also be cleaned up intentionally by their inspected names.

### 10.1. External Named Volume in Compose

When multiple Compose projects need the same pre-created volume, you can declare:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - shared-data:/data

volumes:
  shared-data:
    external: true
    name: approved-shared-data
```

This is a **sample configuration** requiring the `approved-shared-data` volume to already exist; Compose does not automatically create a non-existent external volume. This volume name does not receive a project prefix like normal Compose-managed volumes. On `docker compose down -v`, the external volume is protected from deletion by the project's down command, **though that does not mean nobody can delete it** via direct administrative operations.

## 11. Backup and Restore: Volumes Do Not Replace a Data Policy

Named volumes are generally suited for persistent data, but they do not protect against accidental deletion, hardware failure, filesystem corruption, ransomware, or application logic bugs. You must define **RPO/RTO**, backup frequency, independent storage locations, and restore tests.

Backup example for **a test volume with text files**, purely to illustrate the mechanism; do not use `tar` directly to replace consistent backup mechanisms for a live database:

```bash
mkdir -p ./storage-lab-backup

# Read the named volume in readonly mode and write an archive to the lab host directory.
docker run --rm \
  --mount type=volume,source=storage-lab-named,target=/data,readonly \
  --mount "type=bind,source=$(pwd)/storage-lab-backup,target=/backup" \
  busybox:1.36 tar -czf /backup/named-backup.tar.gz -C /data .
```

Test restoring into a **separate volume** (without overwriting original data):

```bash
docker volume create storage-lab-restore
docker run --rm \
  --mount type=volume,source=storage-lab-restore,target=/data \
  --mount "type=bind,source=$(pwd)/storage-lab-backup,target=/backup,readonly" \
  busybox:1.36 tar -xzf /backup/named-backup.tar.gz -C /data

docker run --rm \
  --mount type=volume,source=storage-lab-restore,target=/data \
  busybox:1.36 cat /data/proof.txt
```

The `/data/proof.txt` file from the named volume step should still contain its contents if you completed Section 4 and have not deleted the source volume. For PostgreSQL, MySQL, or systems with multiple writing processes, use logical backups/physical snapshots, lock/quiesce, or software-supported strategies to guarantee an **application-consistent backup**. An archive of a continuously written volume may fail to restore cleanly.

After confirming the lab restore:

```bash
docker volume rm storage-lab-restore
docker volume rm storage-lab-named
```

Keep the backup file on the host for self-verification or delete **only the exercise's `./storage-lab-backup` directory** when no longer needed; do not delete data outside the lab directory.

## 12. Security, Permissions, and Resource Limits

### 12.1. UID/GID and Filesystem Permissions

- When mounting a volume or bind mount, read/write permissions depend on **UID/GID, mode/ACL, user namespaces, SELinux/AppArmor, and permissions on the source filesystem**. You cannot assume running `USER 10001` will automatically own every volume.
- With a new named volume, initializing data from the image can affect owner/mode. When running as a non-root user, verify permissions on the target and use an appropriate init/chown mechanism **before operating**.
- Bind mounts can write files to the host with a UID/GID that does not match the user's account; this is a common cause of `permission denied` in local development.
- Set `readonly` on mounts that only need to be read; do not grant root privileges or mount the Docker socket just to work around an undiagnosed permission error.

### 12.2. Protecting the Host and Sensitive Data

- Avoid bind-mounting paths containing SSH keys, tokens, production database files, or critical configuration directories unless truly necessary.
- For secrets, prefer proper secret managers/Compose secrets; only use tmpfs when temporary storage requirements have been evaluated, and never treat it as automatically encrypted or inaccessible.
- When multiple containers mount the same named volume in write mode, **Docker does not synchronize transactions automatically**; the database or application must support the corresponding data-sharing mechanism.
- Apply backups, access control, storage encryption, and retention policies at the host/driver/storage tier when data is valuable or subject to compliance.
- With tmpfs, bound both the mount size and container memory. tmpfs data can contribute to OOM kills if the application writes beyond capacity.

### 12.3. Observing Actual Mounts

```bash
docker inspect --format '{{json .Mounts}}' storage-lab-tmpfs
docker volume ls
docker volume inspect storage-lab-named
```

These commands are **inspection examples**; they are only meaningful while the example container/volume still exists. In `.Mounts`, inspect `Type`, `Source`, `Destination`, `RW`, and `Name` (for volumes) to distinguish actual mounts instead of merely checking paths inside the container.

## 13. Troubleshooting Common Issues

| Symptom | Possible cause | Check / Resolution |
| --- | --- | --- |
| File exists while running, then lost after `docker rm` | File was only in the writable layer | Check `docker inspect .Mounts`, use volume/bind if persistence is needed |
| tmpfs data lost after restart | Expected tmpfs behavior: cleared on stop | Use named volume/bind if retention is needed |
| Anonymous volume still uses disk after container removal | `docker rm` does not delete volumes by default | Identify unused volume and remove in a controlled way |
| New container cannot see old anonymous data | New create attached a different random volume | Save the old name or switch to a named volume |
| `--mount type=bind` reports source path does not exist | Source file/directory on the Docker daemon host does not exist | Create/verify actual path on the right host, do not confuse with CLI host |
| `-v /srv/config/app.conf:/app/config.json` turns target into a directory | Source file `/srv/config/app.conf` was missing and `-v` created a directory on host | Create the real config file first, use `--mount type=bind` to fail fast |
| Mount makes existing image file "disappear" | Mount obscured image data at the target | Check mount source; for empty volumes check copy-up/volume-nocopy |
| Named volume is empty on another host | Same volume name does not mean same data across hosts | Use backup/restore or a shared/replicated storage backend |
| `permission denied` on mounted path | UID/GID/ACL/SELinux, read-only mount | Check `docker inspect .Mounts`, owner, mode, security policy |
| Cannot write to tmpfs, container OOM | Exceeded tmpfs size or memory limit | Bound size, measure memory/cgroup, avoid storing large files |
| `docker compose down -v` wiped the database | Command ran with volume-removal option | Use only when authorized and backups are verified; check exact project |
| tar backup is readable, but database cannot restore | Inconsistent snapshot taken while DB was writing | Use DB's backup tools and proper transaction/checkpoint/quiesce |
| Bind mount works on machine A, fails on machine B | Different host path/permissions or Docker context points to another daemon | Check source on daemon host, mapping, and permissions |

## 14. Selection Flowchart and Self-Assessment Questions

```mermaid
flowchart TD
    Q["What type of data do you want to store?"] --> A{"Must it survive container removal?"}
    A -->|"No"| B{"Does data belong in a temporary memory filesystem?"}
    B -->|"Yes"| T["tmpfs<br/>bound memory/size"]
    B -->|"No"| W["Writable layer or anonymous volume<br/>evaluate lifecycle/cleanup"]
    A -->|"Yes"| C{"Does the host need direct path access to view/edit files?"}
    C -->|"Yes"| H["Bind mount<br/>control path and permissions"]
    C -->|"No"| V["Named volume<br/>reattach by name, with backup/restore"]
    V --> D["Verify backups, host failure handling, and permissions"]
    H --> D
```

### Hands-On Exercises

1. Create named volume `storage-lab-named`, write a file with container A, remove A, then read it back with container B. Explain why the data remains.
2. Create an anonymous volume with `-v /scratch`, view its actual name via `docker inspect`, remove the container **without `-v`**, and reattach using the saved ID/name.
3. Use a bind mount to share `./storage-lab-bind`, verify that a file created inside the container appears on the host; try adding the `readonly` option.
4. Use tmpfs at `/run/work`, write a file via `docker exec`, stop/start **the same container**, and verify the file is gone.
5. Declare all four types in a test Compose project; explain the difference between `docker compose down` and `docker compose down -v` for named and anonymous volumes.
6. Test backing up and restoring a **test named volume** to a new volume; note why a simple tar is not equivalent to a consistent backup for an active database.

### Review Questions

1. Do named volumes and anonymous volumes differ mainly in where data is stored, or in **naming and reusability**?
2. Why is `-v /data` not a bind mount of the host path `/data`?
3. How does `docker run --rm` affect a newly created anonymous volume versus a specified named volume?
4. Why does writing a file to the writable layer and restarting the same container still show the file, whereas recreating a new container loses it?
5. When using a remote Docker context, from which machine is a bind mount's host path resolved?
6. Why can mounting an empty bind mount onto an image directory containing files cause an application to report missing configs, whereas an empty volume may be copied up by Docker?
7. Does a named volume need backups? If the host fails or the volume is accidentally deleted, does Docker automatically recover the data?
8. Why should you not use tmpfs to store user uploads or transaction logs that need recovery?
9. How does `docker compose down -v` differ from `docker compose down`? Are external volumes deleted by Compose down?
10. When a container running as `USER 10001` cannot write to a volume, what should you check before switching the container to root?

## References

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layer, volumes, bind mounts, and tmpfs.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, copy-up, volume-nocopy, lifecycle, and management.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): paths on the Docker daemon host, read-only, permissions, and differences between `-v` and `--mount`.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary data, memory limits, swap, and size/mode options.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `--volume`, `--tmpfs`, `--rm`.
- [Docker CLI — docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/): removing containers and handling anonymous volumes with `-v`.
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/volumes/): top-level named/external volumes and sharing across services.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): `volumes`, `tmpfs`, and mount configuration.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): keeping volumes by default and the impact of `-v`.
