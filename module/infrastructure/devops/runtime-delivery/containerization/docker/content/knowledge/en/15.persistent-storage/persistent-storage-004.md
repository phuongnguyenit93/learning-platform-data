# Attaching Volumes Using `--mount` and the `-v` Syntax

A Docker container is created from an image and has its **own writable filesystem layer**. When a container is removed and recreated, files residing only in this writable layer do not automatically carry over to the new container. For data that must outlive the container lifecycle—such as business records, databases, user-uploaded files, or application state—Docker provides **volumes**.

There are two common ways to attach a volume when creating a container: the explicit **`--mount`** syntax and the short **`-v`/`--volume`** syntax. Both can mount the same named volume into a directory inside the container, yet they differ significantly in how they are declared, configuration readability, and behavior when used for **bind mounts**.

This lesson belongs to the **Persistent Storage** chapter of the Docker module covering Docker Engine, containers, images, networks, Dockerfiles, BuildKit, Compose, and operations. Its goal is to understand where data lives, how to use `--mount`/`-v` safely, differences between named/anonymous volumes and bind mounts, initial data copy behavior, permissions, data lifecycle, backups, and troubleshooting without accidentally deleting needed data.

## 1. Data Model: The Container Filesystem Is Not a Volume

When Docker creates a container, the filesystem seen by the process is typically a union of **read-only image layers** and a dedicated **writable layer**. If the application writes `/app/state.db` and that path does not belong to any mount, the data lives inside that container's writable layer.

When you create a new container from the same image, it gets a fresh writable layer. Therefore, **restarting the same container** differs from **removing and recreating a container**:

| Operation | Container writable layer | Named volume attached to container |
|---|---|---|
| `docker stop` then `docker start` | Preserved because the container still exists | Data is preserved |
| `docker restart` | Still the old container's writable layer | Data is preserved |
| `docker rm` then `docker run` image again | Old writable layer is deleted with the container | Can reattach the **same old named volume** to access the data |
| Recreating a service with Docker Compose | Container writable layer is replaced | Named volume is preserved unless deletion is requested and name/definition still matches |
| `docker image rm` | Not an operation that deletes named volumes | Named volumes are not automatically removed with the image |

**A volume does not make a container immutable**: the application can still write to other areas, such as `/tmp` or unmounted directories. To make data persist, identify the **exact path where the application actually writes** and attach a volume there.

### 1.1. Data Storage Diagram

~~~mermaid
flowchart TB
    I["Image layers<br/>read-only, shareable"] --> C1["Container A<br/>unified filesystem"]
    I --> C2["Container B<br/>unified filesystem"]
    W1["Writable layer A"] --> C1
    W2["Writable layer B"] --> C2
    V["Named volume: app-data<br/>managed by Docker Engine"] <-->|"/data"| C1
    V <-->|"/data"| C2
    H["Host directory<br/>bind mount"] <-->|"/config"| C1
~~~

Two containers can attach the same volume and see the same data, yet **shared access does not mean safe concurrent writing**. A database or application that does not support concurrent writes can corrupt data if two processes write to the same file. Locking, coordination, or a dedicated storage service are the responsibility of the application and operational architecture.

## 2. Distinguishing Named Volumes, Anonymous Volumes, Bind Mounts, and tmpfs

Docker supports several mount types. For persistent storage, the two primary groups are **Docker-managed volumes** and **bind mounts**.

| Mount type | Example | Who manages the data? | Lifecycle / purpose |
|---|---|---|---|
| **Named volume** | `app-data:/data` | Docker Engine, stable name `app-data` | Best for application data that must survive container replacement |
| **Anonymous volume** | `-v /data` | Docker Engine, auto-generated name | Can retain data, but hard to reattach unless name is recorded; some auto-cleanup mechanisms remove them |
| **Bind mount** | `/host/config:/app/config` | Specific directory/file on the Docker Engine host | Best for source code, configs, or data mapped to a host path |
| **tmpfs mount** (Linux) | `--mount type=tmpfs,target=/tmp/cache` | Host memory/runtime | Temporary data, not persistent after container stops; not a volume |

**Named volumes** are usually preferred for keeping container-generated data on a single Docker Engine because they do not force users to depend on Engine-internal paths.

**Bind mounts** fit when there is a clear reason to point to a specific host path: for example, binding source code during development, mounting operations-managed config files, or accessing an existing data area. They depend on the host's directory layout and filesystem sharing mechanism.

**Anonymous volumes** are still Docker-managed volumes, but lack a user-chosen name. When long-term data retention and backup/restore plans are needed, named volumes are usually easier to operate.

### 2.1. Docker Desktop Differs From Direct Linux Engine

On Linux with Docker Engine installed directly, named volumes default to the `local` driver and are generally stored inside **Docker Engine's data directory**. On Docker Desktop for Windows/macOS, the Docker Engine for Linux containers typically runs inside a **VM or WSL 2 environment**; the volume's mountpoint path may reside inside that environment rather than a folder easily opened in File Explorer/Finder.

Therefore:

- Use `docker volume inspect` to view volume details and the Docker-reported mountpoint.
- Do not manually edit or delete volume directories under Docker Engine's data-root.
- For bind mounts on Docker Desktop, Docker Desktop provides a path-sharing/mapping mechanism from host to Linux Engine; verify sharing permissions, I/O performance, and path handling for the backend in use.
- Named volumes using the local driver **do not automatically sync between different Docker Engines**. Moving data between machines requires intentional backup/restore or a distributed storage driver/infrastructure.

## 3. `--mount` Syntax: Explicit Field Names

General structure to attach a **named volume**:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 \
  sh -c 'echo hello > /data/message.txt'
~~~

`--mount` consists of comma-separated key-value fields:

| Field | Meaning | Example |
|---|---|---|
| `type=volume` | Selects mount type as Docker volume | `type=volume` |
| `source=app-data` or `src=app-data` | Volume name to mount; can be omitted to create an anonymous volume | `source=app-data` |
| `target=/data` or `dst=/data` | Path **inside the container** | `target=/data` |
| `readonly` or `ro` | Mounts in read-only mode | `readonly` |
| `volume-nocopy` | Prevents auto-copying image directory contents into an **empty volume** on mount | `volume-nocopy` |
| `volume-opt=...` | Options for the volume driver when advanced configuration is needed | Driver-specific, understand storage risks |

If the named volume `app-data` does not exist yet, Docker normally **auto-creates the volume** with the default driver when creating the container. Running `docker volume create` beforehand is not required in every case, though pre-creating clarifies ownership, driver, and parameters in operational infrastructure.

Explicit creation:

~~~bash
docker volume create app-data
docker run --rm \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.21 \
  sh -c 'cat /data/message.txt'
~~~

The `cat` command in this second example succeeds only if the volume already contains `message.txt`. This is expected after running the write example earlier.

### 3.1. Attaching a Read-Only Volume With `--mount`

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

The `readonly` option applies only **to this mount in this container**. It does not make the container's entire root filesystem read-only and does not prevent another container with a writable mount from writing to the same volume.

### 3.2. Advantages of `--mount`

- Explicit field names avoid confusing **host source/volume name** with **target inside the container**.
- Easier to extend with flags such as `readonly` and `volume-nocopy`.
- Clearly distinguishes `type=volume`, `type=bind`, and `type=tmpfs`.
- When using **bind mounts**, `--mount type=bind` enforces stricter source validation than the default `-v` syntax.

The main drawback is longer commands. For operational commands, documentation, and multi-option workflows, clarity is usually worth it.

## 4. `-v` Syntax: Concise, but Easy to Confuse Sources

Syntax:

~~~text
-v [SOURCE:]TARGET[:OPTIONS]
~~~

For a named volume:

~~~bash
docker run --rm -v app-data:/data alpine:3.21 \
  sh -c 'echo hello-from-v > /data/second.txt'
~~~

Docker interprets `app-data` as the **volume name** and `/data` as the path **inside the container**. This is equivalent in mount type to:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sh -c 'echo hello-from-mount > /data/third.txt'
~~~

You can write via `-v` in one container and read via `--mount` in another because **both reference the same named volume**.

### 4.1. Three Common Forms

| `-v` | Meaning | Equivalent `--mount` |
|---|---|---|
| `-v app-data:/data` | Named volume `app-data`, default write access | `--mount type=volume,source=app-data,target=/data` |
| `-v app-data:/data:ro` | Named volume mounted read-only | `--mount type=volume,source=app-data,target=/data,readonly` |
| `-v /data` | **Anonymous volume** at `/data` | `--mount type=volume,target=/data` |
| `-v /abs/host/dir:/work` | **Bind mount** from a host path | `--mount type=bind,source=/abs/host/dir,target=/work` |

In `-v`, whether a source is a **volume name** or a **host path** is inferred from the format of the source string. Avoid volume names that resemble paths, and use `--mount type=...` when explicit intent matters.

`--volume` is simply the long flag name for `-v`, not a different storage type.

### 4.2. Read-Only and Options

~~~bash
docker run --rm -v app-data:/data:ro alpine:3.21 \
  sh -c 'cat /data/message.txt'
~~~

This is a read-only mount. In the short syntax, options go in the third colon-separated section. On Windows, host paths like `C:\projects\app` also contain colons, so quoting and Docker Desktop path resolution must be checked per shell/OS. When working solely with named volumes, using volume names reduces differences across Windows/macOS/Linux.

### 4.3. Key Question: Do `--mount` and `-v` Store Data Differently?

With the **same named volume, same target, and same permissions**, both syntaxes create equivalent mounts. They do not create two different volume formats, automatically pick different backup strategies, or change data lifecycle boundaries.

The difference you need to care about is **parameter expression and certain validation/initialization behaviors when mounting host paths**, not a completely different persistence mechanism.

## 5. Bind Mounts: The Difference Between the Two Syntaxes That Causes Incidents

Even though this lesson focuses on **volumes**, understanding bind mounts prevents accidentally letting Docker create the wrong host directory.

Suppose a Linux host has `/srv/app/config`. Bind-mounting via explicit syntax:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app/config,target=/app/config,readonly \
  alpine:3.21 ls -la /app/config
~~~

Short form:

~~~bash
docker run --rm \
  -v /srv/app/config:/app/config:ro \
  alpine:3.21 ls -la /app/config
~~~

Both examples assume the **host directory already exists** and Engine has permission to access it. Do not run verbatim if your machine lacks `/srv/app/config`; pick an actual directory that is prepared and authorized for sharing.

### 5.1. What If the Bind Mount Source Does Not Exist?

An important difference:

- With **`--mount type=bind`**, Docker typically **errors out if the source path does not exist**, rather than creating it automatically (unless you explicitly use source-creation options/capabilities supported in that environment).
- With **`-v /host/path:/container/path`**, Docker may **automatically create a directory on the host when the source path does not exist**. This easily tricks an application into thinking a config file is mounted when the source is actually an **empty directory**.

Design error example: you intend to mount a file `/srv/app/config.yaml` but mistype `/srv/app/confg.yaml`. In some `-v` cases, Docker creates the missing path as a **directory**, then fails with a "not a directory" style error when trying to mount it onto the target file. Even when the command fails, the wrong directory may now exist on the host.

**Recommendation:** use `--mount type=bind` and verify the source before creating the container, especially when the source must be an existing config file or data directory. Never assume a successful `-v` command guarantees the host data is the intended source.

### 5.2. Bind Mounts Depend on Host Paths

On a developer machine, the host path may exist; on a CI runner, a teammate's machine, or a production node, that path **might not exist** or may have different permissions. Under Docker Desktop, paths pass through Desktop/WSL file sharing. When connected to a **remote Docker Engine**, the bind source must exist and be visible to Engine on the **remote machine**; it does not pull files from the laptop running Docker CLI.

Named volumes reduce dependence on specific host paths, though they remain **local to that Engine** when using the `local` driver. Neither automatically creates backups or cross-machine transfer mechanisms.

### 5.3. Do Not Confuse Read-Only Options With Absolute Security

Mounting a bind mount `:ro` stops the container process from modifying contents through that mount. However:

- Data can still be read if the process has read permissions.
- Root/capabilities and host security settings can pose broader risks than mount options.
- **Other** mounts or host processes can still modify data at the source.
- Never mount an entire sensitive host directory when the container only needs a single file inside it.

With SELinux on Linux, relabel options like `:z`/`:Z` in `-v` syntax can apply to **bind mounts** in supported environments; do not use them casually because they alter security labels on the host filesystem. For **named volumes**, apply ownership/ACL/mode and driver policies properly instead of blindly copying bind-mount options.

## 6. Mounting Over Directories With Existing Data: Initial Copy and Obscuring

This is a critical detail when attaching a volume to a directory prepared by a Dockerfile.

### 6.1. New Empty Named Volumes: Usually Triggers Initial Copy

Suppose an image already contains:

~~~text
/app/defaults/config.json
/app/defaults/schema.sql
~~~

If you attach a **new, empty volume** at `/app/defaults`, Docker normally **copies existing contents from that image directory into the volume** before the container uses the mount, unless disabled with `volume-nocopy`.

This mechanism is useful for "seed data" or defaults, yet can surprise you: the volume is no longer empty right after container creation.

### 6.2. Non-Empty Volumes: Mount Content Obscures Image Content

If `app-data` already holds `config.json` from a previous run, mounting it at `/app/defaults` shows the **volume's** contents to the process, hiding the image's files at the same path. Building a new image with a new default `config.json` **does not automatically overwrite the old volume**.

This is the common cause behind "I updated the Dockerfile, yet the config inside the container is still the old version." The actual source of the file may be the reused volume.

### 6.3. When to Use `volume-nocopy`

When you want to ensure a new volume **does not receive existing data from the image**, use:

~~~bash
docker run --rm \
  --mount type=volume,source=empty-data,target=/app/defaults,volume-nocopy \
  IMAGE_NAME
~~~

Replace `IMAGE_NAME` with an actual image. If the image directory contains files, they are still **obscured** when mounted, but not copied into the empty volume. Avoid `volume-nocopy` when the application depends on copying initialization data from the image.

With `-v`, you may see the `nocopy` option where supported by Docker; `--mount ... volume-nocopy` is typically clearer for this case.

### 6.4. What About Bind Mounts?

Bind mounts **do not automatically copy image data into the host directory**. They use whatever exists at the host source to obscure the corresponding directory tree inside the container. If the host directory is empty, the process may see an empty target directory even when the image has files there.

Thus, initial copy is a behavior specific to **empty Docker volumes** under the right conditions; do not assume it applies to bind mounts or other mount types.

## 7. Lab A — Write With `--mount`, Read With `-v`, Keep Data After Removing Container

This lab relies entirely on `alpine:3.21` and a named volume created by the learner. No external app or library is needed; just Docker Engine with Linux containers. Commands use Bash/WSL/macOS syntax, though single-line Docker commands also work in PowerShell.

**Safety check:** verify that the names `ps-mount-lab-data` and `ps-mount-lab-writer` are not used by another project. If they already exist, pick different names before running; never delete someone else's volume because of a name collision.

### 7.1. Create and Inspect the Volume

~~~bash
docker volume create ps-mount-lab-data
docker volume ls
docker volume inspect ps-mount-lab-data
~~~

You will see fields such as `Name`, `Driver`, `Mountpoint`, `Labels`, or `Options`. `Mountpoint` shows the Engine-managed path and **is not an invitation** to edit it directly.

### 7.2. Create a Container and Write a File With `--mount`

~~~bash
docker run --name ps-mount-lab-writer \
  --mount type=volume,source=ps-mount-lab-data,target=/data \
  alpine:3.21 \
  sh -c 'printf "hello-persistent-storage\n" > /data/message.txt'
~~~

This container creates a file inside the **volume**. Once writing finishes, the process exits; the container stays in `Exited` state because `--rm` is not used.

Check the output and mount information:

~~~bash
docker logs ps-mount-lab-writer
docker inspect ps-mount-lab-writer --format '{{json .Mounts}}'
docker ps -a --filter name=ps-mount-lab-writer
~~~

`docker logs` may be empty because the script wrote to a file rather than stdout. That does not mean there is no data in the volume.

### 7.3. Remove the Old Container and Read Using `-v`

~~~bash
docker rm ps-mount-lab-writer

docker run --rm \
  -v ps-mount-lab-data:/data:ro \
  alpine:3.21 \
  cat /data/message.txt
~~~

Expected output:

~~~text
hello-persistent-storage
~~~

The message persists even though the container that originally wrote it was removed. This directly proves that **a named volume has a lifecycle independent** of a container's writable layer.

### 7.4. Attempt to Write on a Read-Only Mount

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/data,readonly \
  alpine:3.21 \
  sh -c 'echo should-fail > /data/blocked.txt'
~~~

**This command is expected to fail**, typically reporting `Read-only file system`. It does not mean the volume lost data; the read-only mount blocks file creation from this container.

Verify again:

~~~bash
docker run --rm -v ps-mount-lab-data:/data:ro alpine:3.21 \
  sh -c 'cat /data/message.txt; test ! -e /data/blocked.txt'
~~~

### 7.5. Verify Both Syntaxes Share the Same Volume

Create another file using `-v`:

~~~bash
docker run --rm -v ps-mount-lab-data:/data alpine:3.21 \
  sh -c 'printf "written-using-short-form\n" > /data/second.txt'
~~~

Read using `--mount`:

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/data \
  alpine:3.21 \
  sh -c 'cat /data/message.txt /data/second.txt'
~~~

Both lines should appear. This confirms `--mount` and `-v` **do not create separate storage areas** when referencing the same named volume.

### 7.6. Clean Up the Lab When Done

Only when you no longer need the practice data:

~~~bash
docker volume rm ps-mount-lab-data
~~~

Removing a volume is an **intentional data-deletion** action. On real systems, only remove after confirming data is no longer needed or is backed up and approved. Do not run broad cleanup commands like `docker volume prune` or `docker system prune --volumes` to remove a single volume.

## 8. Lab B — Demonstrating Seed Data and `volume-nocopy`

This lab contrasts **copying image contents to an empty volume** versus **not copying**.

### 8.1. Create an Image With Files in the Target Directory

Create directory `ps-mount-seed-demo` with `Dockerfile`:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /defaults \
    && printf 'from-image\n' > /defaults/config.txt
CMD ["sh", "-c", "ls -la /defaults && cat /defaults/config.txt"]
~~~

Build:

~~~bash
docker build -t ps-mount-seed:lab .
~~~

The image contains `/defaults/config.txt`. No source bind mount or volume creation is needed during build.

### 8.2. Mount a New Volume Without `volume-nocopy`

~~~bash
docker volume create ps-mount-seeded
docker run --rm \
  --mount type=volume,source=ps-mount-seeded,target=/defaults \
  ps-mount-seed:lab
~~~

Expected output includes:

~~~text
from-image
~~~

For a **new, empty** volume, Docker copied the default file from the image filesystem into the volume. Check directly with another container:

~~~bash
docker run --rm -v ps-mount-seeded:/data:ro \
  alpine:3.21 cat /data/config.txt
~~~

Now, even after removing the container, the volume still contains `config.txt`.

### 8.3. Mount a New Volume With `volume-nocopy`

~~~bash
docker volume create ps-mount-nocopy
docker run --rm \
  --mount type=volume,source=ps-mount-nocopy,target=/defaults,volume-nocopy \
  ps-mount-seed:lab \
  sh -c 'ls -la /defaults; test ! -e /defaults/config.txt'
~~~

**Note:** The example image's Dockerfile defines a default **CMD** and no ENTRYPOINT. The `sh -c ...` arguments after the image name override CMD, so the check above runs the script instead of the default `cat` command.

The mounted directory should not contain `config.txt`. The data present in the image at that path was **obscured by the mount**, yet because of `volume-nocopy` it was not copied to the new volume.

Compare:

~~~bash
docker run --rm -v ps-mount-seeded:/data:ro alpine:3.21 ls -la /data
docker run --rm -v ps-mount-nocopy:/data:ro alpine:3.21 ls -la /data
~~~

Both volumes were created the same way, differing only in their initial copy-up policy.

### 8.4. Clean Up Only the Lab Objects

~~~bash
docker volume rm ps-mount-seeded ps-mount-nocopy
docker image rm ps-mount-seed:lab
~~~

Do not reuse these names for real data. If a volume is still referenced by a container, Docker may refuse removal; check `docker ps -a` and `docker inspect ... .Mounts` to find remaining **lab** containers before removing, avoiding touching other containers.

## 9. Anonymous Volumes: Why It Is Easy to Lose Track of Data

You can create an anonymous volume with:

~~~bash
docker run --name ps-mount-anon-demo \
  -v /data \
  alpine:3.21 \
  sh -c 'echo temporary-but-stored > /data/message.txt'
~~~

Docker generates a random volume name. Check:

~~~bash
docker inspect ps-mount-anon-demo --format '{{json .Mounts}}'
docker volume ls
~~~

Even though the volume lacks a user-assigned name, it still exists as a Docker-managed volume. However, if you do not record the name, explicitly reattaching it to another container becomes difficult.

Key behaviors to remember:

- **`docker rm CONTAINER`** by default does not actively delete named volumes and should not be treated as an anonymous-volume backup workflow.
- **`docker rm -v CONTAINER`** or **`docker run --rm`** can remove **anonymous volumes used by the container** per their lifecycle rules; **named volumes are not deleted simply by using these commands**.
- **`docker compose down`** does not delete the project's named volumes by default. Anonymous volumes may still exist, yet lack a stable name for Compose to automatically reattach on the next `up`.
- **`docker compose down --volumes`** has broader scope and can delete both Compose-declared named volumes and anonymous volumes of project containers; do not use it if data must be kept.

Clean up the lab container/anonymous volume:

~~~bash
docker rm -v ps-mount-anon-demo
~~~

If data persistence is required, choose a **named volume with a stable name** and a backup policy rather than relying on remembering a random Engine-generated ID.

## 10. Compose: Using Named Volumes With Stable Project-Level Names

Docker Compose lets you declare service volumes in **short syntax** (similar to `-v`) or explicit **long syntax** (like `--mount`).

Example `compose.yaml` for a practice project:

~~~yaml
services:
  writer:
    image: alpine:3.21
    command:
      - sh
      - -c
      - 'printf "write-from-compose\n" >> /data/events.log; cat /data/events.log'
    volumes:
      - type: volume
        source: app_state
        target: /data

  reader:
    image: alpine:3.21
    command:
      - cat
      - /data/events.log
    volumes:
      - app_state:/data:ro

volumes:
  app_state:
~~~

In this example:

- Service `writer` uses **long syntax**: `type: volume`, `source: app_state`, `target: /data`.
- Service `reader` uses **short syntax**: `app_state:/data:ro`, mounting the same volume read-only.
- Top-level `volumes: app_state:` defines a **Compose-managed named volume**. Its actual name in Docker Engine usually has the Compose project name prefix to avoid collisions, unless `name` or `external` overrides it.
- Because both services share the volume, `reader` can read the file `writer` wrote, provided **`writer` runs first**.

### 10.1. Practice Avoiding a Race Condition

Run sequentially from inside the directory containing `compose.yaml`:

~~~bash
docker compose config --quiet
docker compose run --rm writer
docker compose run --rm reader
docker compose down
~~~

The output of `reader` should contain `write-from-compose`. Running `docker compose run --rm` sequentially prevents `reader` from starting before `writer` creates the file.

After `docker compose down`, the named volume **normally remains**. You can run again:

~~~bash
docker compose run --rm reader
~~~

As long as the project name stays the same and the volume was not deleted, the file still exists. Check the exact volume name with:

~~~bash
docker volume ls
~~~

**Do not rely blindly on directory names when renaming a Compose project.** Moving the project directory or passing a different `-p` causes Compose to use a different named volume because the project scope changes. In deployments requiring a stable volume name across releases, you can declare `name` or `external` with an appropriate governance process.

### 10.2. External Volumes in Compose

When a volume is created and managed independently of Compose's lifecycle:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "ls -la /data"]
    volumes:
      - app_existing:/data

volumes:
  app_existing:
    external: true
    name: organization-app-data
~~~

The volume `organization-app-data` must be pre-created by operations before running Compose. `external: true` tells Compose **not to own the creation/deletion lifecycle** of this volume like an internal project volume; the name is taken verbatim without adding a project prefix.

In real environments, manage permissions, backups, data migration, and how multiple deployments share the named volume. `external: true` does not turn a local Docker volume into storage usable from any machine.

### 10.3. Cleaning Up Compose Intentionally

- `docker compose down`: typically removes containers and networks created by the project, **keeping named volumes**.
- `docker compose down --volumes`: **deletes volume data** within the command's scope per Docker Compose policy; only run after verifying and confirming the data is no longer needed.
- To clean up only a lab volume, inspect `docker volume ls`/`inspect`, ensure no container still uses it, then delete the exact lab volume name or run `down --volumes` **on the exact lab project**.

Do not use `docker volume prune` or `docker system prune --volumes` on a shared Docker Engine just to clean up an exercise.

## 11. Permissions, Concurrent Data Access, and Security

### 11.1. The `readonly` Option Does Not Replace UNIX Permissions

Example:

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/data,readonly \
  alpine:3.21 ls -la /data
~~~

Successful reading depends on mode/owner/ACL and the user inside the container. A `readonly` mount only restricts **writes through that mount**; it does not grant a user lacking read permissions the ability to read a file.

Conversely, a writable mount **does not guarantee** an app running with a non-root UID can write. Verify owner and permissions match the runtime user, such as `USER 10001:10001` in the Dockerfile. Never set `chmod 777` on every volume just to bypass permission errors.

On Docker Desktop, UID/GID and host file-sharing behavior can differ from direct Linux; **bind mount** permissions are also affected by the backend and host OS.

### 11.2. Volumes Can Contain Sensitive Data

Data in a volume can include passwords, tokens, user information, or database files. Volumes **are not a secret management system by default**, and local Docker volumes do not automatically provide encryption, backups, auditing, or application-level authorization.

Identify:

1. Which data is permitted to be stored; at which layer should sensitive data be protected?
2. Who has access to the Docker API/daemon? Control of Docker Engine typically carries very broad security impact.
3. Who can read/write the volume via created containers?
4. Is storage/host-level or application-level encryption required?
5. When removing a volume, must data be retained under legal or audit policies?

**Mounting the Docker socket or running privileged containers to "fix volume permissions"** usually grants excessive privilege. Design proper UID/GID, mount options, and storage permissions instead.

### 11.3. Multiple Containers Sharing One Volume

Multiple containers can attach the same named volume, but consider application behavior:

- If only reading an immutable set of files, multiple readers are easier to manage.
- With one writer and multiple readers, synchronization is needed so readers do not read partially written files.
- With multiple writers, proper file locking/transactions/synchronization are required.
- For file-based databases or tools not supporting multi-writer access on shared storage, sharing a volume does not turn them into a distributed database system.

Docker volumes handle **providing the storage path**, not automatically guaranteeing application data consistency.

## 12. Backup and Restore: Persistent Does Not Mean Safe

**Persistence** means data is not lost simply because a container is replaced. **Backup** means having a recoverable copy when data is deleted, a disk fails, malware strikes, or someone makes a mistake. They are two different concepts.

### 12.1. Lab Named Volume Backup Example

Assuming the named volume `ps-mount-lab-data` already has data; from a directory **authorized for creating backup files** on Linux/WSL/macOS:

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/source,readonly \
  --mount type=bind,source="$PWD",target=/backup \
  alpine:3.21 \
  sh -c 'tar -czf /backup/ps-mount-lab-data.tgz -C /source .'
~~~

In this example, `$PWD` is the **current working directory of the Bash shell**, not syntax guaranteed to work identically in PowerShell. On Windows, use a valid bind-mount path shared with Docker Desktop or an environment-appropriate backup tool.

The tarball is written to the host directory bound at `/backup`. For real data, do not mix backup files with logs or public directories; protect read access, encrypt, and store off-node as required.

**Consistency warning:** if the application is writing to the database/files during the backup, the tar file may **not represent a consistent state**. For databases, prefer DBMS- or storage-supported backup/snapshot mechanisms with checkpoint/quiesce/transaction semantics; do not just tar live data and assume it is restorable.

### 12.2. Example Restoring Into a New Volume

Create a separate target volume; **never overwrite a running production volume**:

~~~bash
docker volume create ps-mount-restored

docker run --rm \
  --mount type=volume,source=ps-mount-restored,target=/restore \
  --mount type=bind,source="$PWD",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar -xzf /backup/ps-mount-lab-data.tgz -C /restore'
~~~

Inspect data after restore:

~~~bash
docker run --rm -v ps-mount-restored:/data:ro \
  alpine:3.21 ls -la /data
~~~

If the backup came from the Lab A steps in Section 7, you can verify with `cat /data/message.txt`. In production, test recoverability through a dedicated workflow, ensuring backups are complete and the application/schema versions match.

After the lab, once you are sure the target volume is no longer needed:

~~~bash
docker volume rm ps-mount-restored
~~~

This removes **the lab target volume**. The backup tar file saved on the host is not automatically deleted when the container exits; remove it only when you confirm you no longer need that data.

## 13. Troubleshooting Volume Mounts

| Symptom | Common possibilities | Check |
|---|---|---|
| Recreated container "lost data" | Used writable layer/anonymous volume, or attached **wrong volume name** | `docker inspect ... .Mounts`, `docker volume ls`, Compose project name |
| `docker run -v ...` runs, but target is empty | Bind source had a typo and Docker created an empty directory; mount obscured image content | Check source/type via `docker inspect`, verify host path |
| `--mount type=bind` reports source does not exist | Wrong host path, missing permissions, or Engine is on another machine | Check source from **Docker Engine's side**, not only CLI side |
| Default file in image is no longer visible | Mount obscured image directory with volume/bind source | Check `.Mounts`, compare with an unmounted container |
| New volume unexpectedly has files from image | Docker auto-copied image directory contents into empty volume | Check seed workflow; use `volume-nocopy` if unwanted |
| `readonly`, yet app tries to write | Mount configured read-only | Check `RW` in inspect, remove readonly if writing is truly needed |
| `permission denied` despite RW mount | UID/GID/mode, ACL, user namespace, or host policy | `id` in container, `ls -ln` on mount, SELinux/AppArmor if relevant |
| `docker compose down` then using wrong volume | Project name or volume source changed; anonymous volume not reattached | `docker compose config`, top-level volume name/external, `docker volume ls` |
| `docker volume rm` reports volume in use | A container still holds a reference, including stopped containers | `docker ps -a`, inspect Mounts; do not force-delete other containers |
| Cannot find Mountpoint folder on Windows in Docker Desktop | Volume stored in Engine VM/WSL rather than a corresponding Windows path | Use Docker volume API/helper container/backup, do not edit VM files directly |
| Bind mount on Windows shows wrong contents | Path translation, file sharing permissions, shell differences, CRLF/case sensitivity | Check absolute path, Docker context/backend, and file sharing |
| Database errors when two services share a volume | Concurrent writes unsupported by DB/file format | Review locking/transactions, use an appropriate DB architecture |
| tar backup cannot restore a consistent DB | Copied files during DB writes, or missing files/WAL | Use DBMS backup tools/consistent snapshots, test restore |
| Disk full despite slim image | Volumes, logs, or build cache grew—not image layers | `docker system df -v`, evaluate volumes/logs/cache and actual filesystem |

### 13.1. Step-by-Step Diagnostic Workflow

Before modifying or deleting data:

~~~bash
docker context show
docker ps -a
docker volume ls
docker volume inspect VOLUME_NAME
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'
docker system df -v
~~~

Replace `VOLUME_NAME`/`CONTAINER_NAME` with real objects and only inspect objects that exist.

Reading each field in `.Mounts`:

| Field | Meaning |
|---|---|
| `Type` | `volume`, `bind`, or another mount type |
| `Name` | Volume name if Docker-managed volume |
| `Source` | Source path on Engine/host, not necessarily directly accessible from the CLI machine |
| `Destination` | Mount path **inside the container** |
| `RW` | Whether Docker reports the mount as writable |
| `Driver` | Applicable volume driver (if present) |

Next verify: which **path** the application writes to, what source that mount uses, whether the running user has permissions, and whether the current Docker Engine is the same Engine that originally created the volume. Avoid using `chmod -R 777`, `docker system prune --volumes`, or deleting Docker's internal directories directly, as those mask design flaws and can cause data loss.

## 14. Comprehensive Exercise and Self-Assessment Questions

**Scenario:** A team operates an application uploading files to `/srv/uploads`. Docker Compose replaces the container on every image update, and users report old files disappearing. One member wants to bind-mount `/var/company/uploads` using `-v`, though the host path does not exist yet. Another proposes a named volume, while another service needs to read contents without modifying them. Choose a solution and demonstrate the behavior via CLI.

### 14.1. Practice Criteria

| Step | Evidence | What to explain |
|---|---|---|
| 1 | Identify the `/srv/uploads` path where the app writes | Why storing only in the writable layer does not survive recreate |
| 2 | Create a named volume and mount with `--mount` | How `source` differs from `target` and who manages the volume |
| 3 | Write a file, delete the container, mount same volume via `-v` to read | Why the file still exists after deleting the container |
| 4 | Mount the volume with `readonly`/`:ro` | Whether mount read-only differs from permissions of the whole filesystem |
| 5 | Predict outcome of bind-mounting a non-existent path | Why `-v` can create a host directory while `--mount type=bind` typically errors |
| 6 | Run Lab B and compare the two volumes | What `volume-nocopy` affects when the image directory has files |
| 7 | Translate config to Compose named volume | Do long syntax and short syntax point to the same data? |
| 8 | Inspect `docker inspect ... .Mounts` | What `Type`, `Source`, `Destination`, `RW`, and `Name` indicate |
| 9 | Create backup and restore into a new volume | Why data persistence is not synonymous with having a backup |
| 10 | Design permissions and data lifecycle | What to watch out for with UID/GID, multiple writers, encryption, volume removal, and rollback |

### 14.2. Quick Self-Check

- **Do `--mount type=volume,source=demo,target=/data` and `-v demo:/data` write to two different areas?** No. When referencing the same named volume `demo` on the same Engine, they mount the same data subject to corresponding permissions.
- **If you remove the container while keeping the named volume, does the file remain?** Yes, provided data was actually written to the volume and the volume is not deleted.
- **If you only use `docker restart`, is the old writable layer removed?** No; it is still the old container. Data loss usually occurs when replacing/removing the container or storing data in an unpreserved temporary location.
- **Is `-v /data` a named volume or an anonymous volume?** Anonymous volume, because no named source was specified.
- **Why should you be cautious with `-v /host/missing:/data`?** Docker may automatically create the missing host source directory, hiding typos in the path.
- **Does a new, empty named volume receive existing files in the image directory?** Normally yes via default copy behavior; `volume-nocopy` skips that copy step.
- **Does a read-only mount guarantee nobody can modify the volume data?** No. It restricts writes through that specific mount; other containers/mounts or host actors may still have write permission.
- **Do volumes automatically sync between two independent Docker Engines?** Not with the default `local` driver; appropriate storage/backup/migration is needed.
- **Is `docker compose down --volumes` harmless?** No. It can delete volumes containing project data.
- **Does using a named volume replace backups?** No; you need verifiable, restorable copies, especially for live databases.

Once you understand **mount type, source, target, read/write permissions, and data lifecycle**, you can use `--mount` or `-v` to attach volumes appropriately, prevent data loss during container recreation, and control deployments with Docker Compose. Combining volumes with backups, access protection, capacity monitoring, and recovery strategies enables Docker systems to run reliably without depending on short-lived container writable layers.
