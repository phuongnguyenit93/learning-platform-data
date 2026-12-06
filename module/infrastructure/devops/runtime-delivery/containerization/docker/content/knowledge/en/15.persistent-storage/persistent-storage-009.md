# Deleting a Container Differs From Deleting a Volume and Its Data

You run a database in Docker, insert data, then delete the container to upgrade the image. When creating a new container, the data may **still be there** or **vanish**—depending on whether the data was written to the **container writable layer**, a **Docker volume**, a **bind mount**, or **tmpfs**. You cannot determine whether data persists merely from whether the container still exists.

Docker separates the **process/container lifecycle** from the **lifecycle of certain storage regions**. This underpins updating applications, swapping images, deploying with Docker Compose, and backing up systems without accidentally wiping data. At the same time, this separation introduces the opposite risk: an old volume can continue holding sensitive data long after the container was removed.

This lesson belongs to the **Persistent Storage** chapter of the Docker module, connecting Docker Engine, images and layers, networking, volumes, Dockerfiles, BuildKit, Compose, supply chain security, and operations. The focus is on understanding accurately **which commands delete containers**, **which commands delete volumes**, **which commands delete data**, and how to verify before cleaning up resources.

After this lesson, you will be able to:

- Distinguish image layers, container writable layers, named volumes, anonymous volumes, bind mounts, and tmpfs.
- Predict the impact of `docker stop`, `docker rm`, `docker rm -v`, `docker run --rm`, `docker volume rm`, and `docker compose down -v`.
- Verify yourself that **deleting a container does not mean deleting its named volume**.
- Understand edge cases involving **anonymous volumes** and flag-driven cleanup behavior.
- Use `docker inspect` and `docker volume inspect` to locate where data is stored.
- Design Compose stacks with stable named volumes, avoiding data loss when project names or mount paths change.
- Establish backup/restore and authorized data deletion procedures without mistaking a volume for a backup.

## 1. Which Data Layers Exist in Docker?

A Docker image consists of filesystem layers normally mounted **read-only** when running a container. A container receives its own additional **writable layer** for recording changes to its filesystem. Additionally, when data must outlive the container, **volumes** or **bind mounts** can be used; for temporary in-RAM data, **tmpfs** can be used on Linux.

~~~mermaid
flowchart TB
    I["Image layers: read-only"] --> C["Container A"]
    I --> D["Container B"]
    C --> W1["Writable layer A"]
    D --> W2["Writable layer B"]
    C --> V["Named volume: app-data"]
    D --> V
    C --> H["Bind mount: host directory"]
    C --> T["tmpfs: temporary data in RAM"]
    R["docker rm container A"] -.->|"Removes"| C
    R -.->|"Cleans up writable layer A"| W1
    R -.->|"Does not delete by default"| V
    R -.->|"Does not delete host directory"| H
~~~

This diagram illustrates **lifecycle relationships** only; it does not recommend two apps writing concurrently to the same volume unless the app supports concurrency. In practice, Docker can manage filesystems using various snapshotters/storage drivers; the "container writable layer" model still explains why data is lost when a container is removed.

| Storage location | Who manages it? | After a normal `docker rm` | Suitable for persistent data? |
| --- | --- | --- | --- |
| Image layer | Docker Engine, registry, image reference | Unchanged by container removal commands | Not for writing business data at runtime |
| Container writable layer | Lifecycle of **a single container** | **Removed** with the container | **No** if it must survive recreation |
| Named volume | Docker Engine/volume driver, stable name | **Remains** unless removed by a separate command/policy | Usually **yes** |
| Anonymous volume | Docker-created, no user-assigned name | Depends on command: `rm -v`/`run --rm` may clean up; `rm` usually leaves it | Should not be relied on for long-term reattachment |
| Bind mount | Path on the **daemon host** | Host source content **remains** | Yes, if properly managed/backed up |
| tmpfs mount | Runtime and RAM/swap per system config | Data is lost when mount/container ends | **No** |

**Two statements to remember:** "Files missing in the new container" does not necessarily mean the volume was deleted; you may have mounted the wrong volume or wrong path. "Container removed" also does not prove private data was erased; it may persist in a volume, bind mount, image, backup, or registry.

### 1.1. Same Path, Different Data Origin

Consider `/var/lib/app`. Without a mount, the program creates `/var/lib/app/database.db` inside the writable layer. If a named volume is attached at `/var/lib/app`, writes are routed to the volume by the mount mechanism.

~~~text
No mount:
  /var/lib/app/database.db -> container writable layer

Named volume mount:
  volume app-data -> /var/lib/app/database.db

Bind mount:
  /srv/myapp/data -> /var/lib/app/database.db

tmpfs mount:
  tmpfs -> /var/lib/app/cache.tmp
~~~

Mounting onto a path can also **obscure existing contents** in the image at that path. If data exists yet you attach the wrong mount or a different volume, the app may see an empty directory and appear to have lost data.

## 2. Distinguishing Stopping, Restarting, and Removing Containers

Container lifecycle commands have different effects:

~~~bash
docker stop app
docker start app
docker restart app
docker rm app
~~~

`docker stop` asks the main process to stop while **preserving the container object**, configuration, writable layer, and declared mounts. `docker start` restarts **that exact container**, continuing to use the old writable layer. `docker restart` is similar from a data perspective: it does not create a new container.

`docker rm app` deletes the **stopped container object** and its private writable layer; if still running, it normally refuses unless forced. Default container removal **does not mean deleting named volumes** or deleting bind mount source directories.

| Operation | Container still in `docker ps -a`? | Old writable layer | Attached named volume |
| --- | --- | --- | --- |
| `docker stop` | Yes, Exited status | Remains | Remains |
| `docker start` | Yes, transitions to Running | Reused | Remains |
| `docker restart` | Yes, same container | Reused | Remains |
| `docker rm` | No | **Lost** | **Remains** |
| Removing image tag via `docker image rm` | Container may remain or command refused if image is in use | Not a container data-deletion command | Not deleted by default |
| `docker volume rm VOLUME` | Not a container removal command | Does not target writable layer | **Deletes specified volume** if no longer used and driver permits |

**Note:** `docker rm -f` forcibly stops and removes the container, increasing the risk that application data has not been flushed safely. For databases, follow graceful shutdown, backup checks, and write-status verification before deleting/recreating.

### 2.1. Image `VOLUME` Does Not Replace Persistent Data Management

A Dockerfile can declare:

```dockerfile
VOLUME ["/var/lib/app"]
```

The `VOLUME` instruction describes a default mount path; when creating a container, Docker may create an **anonymous volume** if no other matching mount is supplied. It **does not assign a stable user-managed name**, does not schedule backups, and does not prove new containers will automatically reattach the old volume.

When deploying critical data, **explicitly name volumes** or manage bind mounts intentionally rather than relying solely on `VOLUME` in an image.

## 3. Named Volumes: Data Living Independently of Containers

A named volume has a name managed by the user or deployment tool, such as `storage-demo-data`. A Docker volume driver manages where data is stored; you reference this volume when creating different containers.

~~~bash
docker volume create storage-demo-data
docker volume ls
docker volume inspect storage-demo-data
~~~

`docker volume inspect` returns metadata such as `Name`, `Driver`, `Mountpoint`, and driver-dependent labels/options. With the `local` driver on Linux, `Mountpoint` typically sits under Docker Engine's data directory. On Docker Desktop, that may be a path inside the Linux/VM backend—**not a path you should edit directly from Finder or PowerShell**.

**Never administer named volumes by manually editing Docker Engine's internal data directories.** Use the Docker CLI, appropriate backup tools, or supported volume driver interfaces.

### 3.1. Explicit Mounting With `--mount`

Example:

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'echo hello > /data/message.txt'
~~~

`type=volume` instructs Docker to use a volume, `source` is the volume name, and `target` is the path inside the container. If the named volume does not exist yet, Docker can create it with that name; pre-creating with `docker volume create` clarifies intent and provides a point to check configuration.

This container uses `--rm` to remove itself on exit, yet **the named volume keeps the data**. That is the fundamental contrast with a container's writable layer.

## 4. Complete Experiment: Removing a Container While Keeping the Volume

This practice uses Alpine and resource names prefixed with `storage-demo` to avoid colliding with real applications. Run only in a Docker environment you control. Shell commands inside the container use Alpine `sh` syntax; host Docker commands are written on single lines suitable for Docker CLI in Bash/zsh/PowerShell.

### 4.1. Create the First Container and Write Two Types of Data

~~~bash
docker pull alpine:3.21
docker volume create storage-demo-data
docker run --name storage-demo-first --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'printf "from-first-container\n" > /data/persist.txt; printf "temporary\n" > /tmp/only-first.txt; cat /data/persist.txt; cat /tmp/only-first.txt'
~~~

The container finishes running and enters `Exited` state. In this example:

- `/data/persist.txt` is written into the **named volume**.
- `/tmp/only-first.txt` is written into `storage-demo-first`'s **writable layer**.
- Both files exist after the process stops, **as long as the container has not been deleted**, because stopping a container differs from deleting it.

Confirm the stopped container and its mount:

~~~bash
docker ps -a --filter name=storage-demo-first
docker inspect --format '{{json .Mounts}}' storage-demo-first
docker volume inspect storage-demo-data
~~~

### 4.2. Restarting the Exact Old Container

Because this container's default command writes the file and exits, `docker start` reruns the command and may overwrite the test file; that is **not** Docker losing data. To inspect the writable layer without rerunning the write command, `docker cp` can copy files out to the host for viewing, though it is unnecessary for the core experiment.

The core lesson: `docker stop/start` does not wipe the writable layer; only removing the container discards its private writable layer. When an application reinitializes files at startup, distinguish **application behavior** from Docker's **storage behavior**.

### 4.3. Remove the Container Without Removing the Named Volume

~~~bash
docker rm storage-demo-first
docker ps -a --filter name=storage-demo-first
docker volume ls --filter name=storage-demo-data
~~~

After `docker rm`, container `storage-demo-first` no longer appears in `docker ps -a`. Yet `storage-demo-data` still appears in the volume list. Volume contents are not wiped simply because the old container is gone.

### 4.4. Create a New Container and Read the Exact Volume Again

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'echo "volume:"; cat /data/persist.txt; echo "writable layer from old container:"; if test -e /tmp/only-first.txt; then echo unexpected; else echo not-present; fi'
~~~

Expected output:

~~~text
volume:
from-first-container
writable layer from old container:
not-present
~~~

This command simultaneously proves:

1. **The populated volume** was reattached to the new container by **exact name**.
2. `/tmp/only-first.txt`, which lived only in the deleted container's writable layer, did not carry over to the new container.
3. Keeping the original container is unnecessary to continue reading/writing the named volume.

Try appending from the new container:

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sh -c 'printf "from-second-container\n" >> /data/persist.txt; cat /data/persist.txt'
~~~

Because the volume persists, subsequent runs see both lines unless another command alters the file. Do not confuse **persistence across container recreation** with a backup system: volumes can still be deleted, damaged, overwritten wrongly, or modified by malware.

### 4.5. Verify Using `docker inspect` Instead of Guessing

To inspect mounts on an *existing* container:

~~~bash
docker run -d --name storage-demo-reader --mount type=volume,source=storage-demo-data,target=/data alpine:3.21 sleep 600
docker inspect --format '{{json .Mounts}}' storage-demo-reader
docker inspect --format '{{range .Mounts}}{{printf "type=%s name=%s source=%s dest=%s rw=%t\n" .Type .Name .Source .Destination .RW}}{{end}}' storage-demo-reader
~~~

Condensed sample output:

~~~text
type=volume name=storage-demo-data source=/var/lib/docker/volumes/... dest=/data rw=true
~~~

`Source` is illustrative only; actual paths depend on the Engine/driver. `RW=true` means the mount is configured read/write; **it does not guarantee** the app user can write files, as UID/GID, ACLs, and security controls still apply.

After observing, remove the reader container while **keeping the volume**:

~~~bash
docker stop storage-demo-reader
docker rm storage-demo-reader
~~~

## 5. Anonymous Volumes: A Case Easy to Overlook

An anonymous volume is a Docker volume with a Docker-generated name/ID, lacking a **stable user-assigned business name**. You can create one via mount syntax with only a target:

~~~bash
docker run --name storage-demo-anon -v /scratch alpine:3.21 sh -c 'printf "anonymous\n" > /scratch/record.txt'
docker inspect --format '{{json .Mounts}}' storage-demo-anon
~~~

`-v /scratch` provides only a target path and no source name, so Docker creates an anonymous volume mounted at `/scratch`. In `Mounts`, the entry usually shows `Type=volume` and a Docker-generated `Name`.

**Common misconception:** an anonymous volume is still a Docker-managed volume, yet a new container will not automatically **reattach that exact old volume** just by also mounting `/scratch`. If a new container creates an anonymous volume, Docker may allocate a different one, making it look like "data vanished" even though the old volume remains.

### 5.1. `docker rm` and `docker rm -v` Differ

For a stopped container:

~~~bash
docker rm storage-demo-anon
~~~

Normal `docker rm` **does not automatically clean up associated anonymous volumes**, leaving the old volume unreferenced by any container. Without recording its ID/name, identifying or reusing it becomes hard.

Conversely, if you created **another container dedicated to the experiment** and know its anonymous volume holds no data to keep:

~~~bash
docker run --name storage-demo-anon-clean -v /scratch alpine:3.21 sh -c 'echo disposable > /scratch/note.txt'
docker rm -v storage-demo-anon-clean
~~~

`docker rm -v` (equivalent to `docker rm --volumes`) asks Docker to delete **anonymous volumes** attached to the container per volume management rules. It **does not automatically delete named volumes** you explicitly named. If a volume is still used by another container, Docker may refuse deletion.

**Do not treat `docker rm -v` as harmless** if you do not know whether the container holds anonymous volumes: data inside anonymous volumes can still be critical.

### 5.2. `docker run --rm` and Anonymous Volumes

`docker run --rm` auto-deletes the container upon process exit. For anonymous volumes created/managed by that container, Docker may also automatically clean up those volumes on container removal; **explicitly attached named volumes remain**. When using `--volumes-from` or shared-volume setups, specific rules apply—verify documentation and actual mount states.

Compare:

~~~bash
# Named volume: can be written and read across multiple run --rm invocations.
docker run --rm -v storage-demo-data:/data alpine:3.21 cat /data/persist.txt

# Anonymous volume: meant for temporary use, do not treat as durable storage.
docker run --rm -v /scratch alpine:3.21 sh -c 'echo disposable > /scratch/file.txt'
~~~

Never rely on anonymous volumes to store long-term databases without designing explicit referencing, backups, and management. If an image Dockerfile includes `VOLUME`, inspect the generated mounts on `docker run`.

## 6. Bind Mounts and tmpfs: Two Data Types With Different Lifecycles

Beyond Docker-managed volumes, containers can use **bind mounts** attaching a path from the Docker daemon host to a path inside the container.

### 6.1. Bind Mount: Deleting the Container Does Not Delete Host Files

Example strictly for **Bash/zsh/WSL on a machine with a suitable Docker setup**:

~~~bash
mkdir -p storage-demo-host
docker run --rm --mount type=bind,source="$PWD/storage-demo-host",target=/data alpine:3.21 sh -c 'echo "host-owned-data" > /data/host-note.txt'
cat storage-demo-host/host-note.txt
~~~

The container was auto-removed by `--rm`, yet `host-note.txt` remains inside the host's `storage-demo-host` directory. Under Docker Desktop, this path passes through the backend's file-sharing mechanism; if Docker context targets a **remote** daemon, `source` normally must be a path on the **daemon machine**, not on your CLI laptop.

**Avoid unintentionally creating or deleting bind mount paths.** `--mount type=bind` requires the matching host source to exist, catching path typos earlier than `-v` which can auto-create directories. A bind mount can let a container write straight to host data; with root or broad write rights, host exposure risks must be evaluated.

Data-loss scenarios with bind mounts usually occur **outside** `docker rm`: apps deleting/modifying host files, host directory cleanups, disk failures, filesystem errors, or unsafe concurrent writes. Docker does not automatically back up bind-mounted directories.

### 6.2. tmpfs: Data Used Strictly During Runtime

A Linux tmpfs mount is typically used for non-persistent temporary files, reducing disk writes and keeping data in kernel-managed temporary storage. tmpfs data is never saved into the image and **does not survive the mount/container lifecycle**.

~~~bash
docker run --rm --tmpfs /volatile:rw,size=16m alpine:3.21 sh -c 'echo "ephemeral" > /volatile/session.txt; cat /volatile/session.txt'
~~~

Once the container exits, `/volatile/session.txt` is not stored in any persistent volume. Although tmpfs uses memory-backed filesystems, data may still be affected by swap or memory management depending on host configuration; do not assume tmpfs guarantees absolute secret security.

Comparison:

| Mount type | Source | Survives container deletion? | When to use |
| --- | --- | --- | --- |
| Named volume | Docker volume driver | **Yes**, unless deleted separately | Databases, uploads, application state |
| Bind mount | Daemon host file/directory | **Yes**, if host file is not deleted | Development, configs, controlled host integration |
| tmpfs | Runtime memory | **No** | Temporary data, scratch space |
| No mount | Container writable layer | **No** after `docker rm` | Generated files not needing retention |

Note the difference when a container **only stops**: the writable layer stays as long as the container is not deleted; tmpfs should not be relied upon to hold data once the process/container stops and the mount ends.

## 7. Docker Compose: `down` Differs From `down -v`

Compose defines multi-service applications alongside their networks and volumes. This is also where one of the most common data-loss incidents occurs: an operator runs `docker compose down -v` to "clean up containers" without realizing `-v` targets volumes too.

### 7.1. Compose Example With a Named Volume

Create a dedicated lab directory and `compose.yaml`:

~~~yaml
services:
  writer:
    image: alpine:3.21
    command:
      - sh
      - -c
      - echo compose-run >> /state/events.txt; cat /state/events.txt
    volumes:
      - records:/state

volumes:
  records:
~~~

Run inside the directory containing `compose.yaml`:

~~~bash
docker compose -p storage-lesson config
docker compose -p storage-lesson run --rm writer
docker compose -p storage-lesson run --rm writer
docker volume ls --filter name=storage-lesson_records
~~~

The first run writes one `compose-run` line; the second reads both lines. Each `docker compose run --rm` creates a task container and deletes it afterward, yet the **Compose-declared named volume remains**.

By default, the actual volume name is tied to the **Compose project name**, such as `storage-lesson_records`, not simply `records`. Service-level `volumes:` sets where to mount it, while top-level `volumes:` declares the named volume Compose manages.

Inspect:

~~~bash
docker volume inspect storage-lesson_records
docker compose -p storage-lesson down
docker volume ls --filter name=storage-lesson_records
~~~

Normal `docker compose down` cleans up the project's containers and networks while **preserving named volumes** declared this way. You can start Compose again with the same project and configuration file to reattach the data.

### 7.2. `down -v` Can Delete Real Data

**Warning:** run the following command ONLY when certain you are in a lab project whose test volume data may be destroyed:

~~~bash
docker compose -p storage-lesson down -v
~~~

The `-v`/`--volumes` option instructs Compose to delete named volumes declared in the Compose config and anonymous volumes attached to removed containers per Compose rules. This can **wipe business data** inside volumes, not just containers.

A volume declared with `external: true` is not treated by Compose as owned by the project for deletion by `down -v`. Still, `external` **does not** make data immune to `docker volume rm`, admin actions, or storage backend policies.

### 7.3. Using External Volumes When Independent Lifecycle Management Is Needed

Example for cases where the volume is created/managed outside the Compose project lifecycle:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "cat /state/events.txt"]
    volumes:
      - existing_records:/state:ro

volumes:
  existing_records:
    external: true
    name: storage-lesson_records
~~~

This is an **alternative pattern**, not a snippet to append to the first configuration. The `storage-lesson_records` volume must already exist before Compose runs; otherwise, Compose errors rather than auto-creating it. With `:ro`, the service receives a read-only mount at `/state`, ideal for read-only workloads.

If multiple projects share an external volume, governance needs increase for permissions, consistency, concurrency, and backups. **Never** let two database servers write simultaneously to the same data directory just because they share a volume name.

### 7.4. Changing the Project Name Makes Data Look Lost

Compose prefixes resource names by project name by default (derived from directory name, `name:` in file, or `-p`). Running previously with `-p storage-lesson` and next with `-p storage-new` causes Compose to create/attach **a new volume**, making the app see an empty directory.

Before concluding data is lost:

~~~bash
docker compose -p storage-lesson config
docker volume ls
docker volume inspect storage-lesson_records
~~~

Check the actual volume name, project labels, and mount sources. Never run `docker compose down -v` on an old project to "clean up junk volumes" before verifying they do not hold real data.

## 8. Impact Table of Cleanup Commands

These commands have different deletion scopes. Whenever the volume name or data path is unclear, **inspect first**.

| Command | Removes containers? | Deletes data where? | Safety note |
| --- | --- | --- | --- |
| `docker stop C` | No | Does not auto-delete writable layer or named volume | Only stops the process |
| `docker restart C` | No | Does not auto-delete | Reuses same container |
| `docker rm C` | Yes | C's writable layer; named volume stays | Anonymous volumes usually left behind |
| `docker rm -v C` | Yes | Writable layer; requests cleaning attached anonymous volumes | Does not auto-delete named volumes |
| `docker run --rm ...` | Auto-cleans container on exit | Writable layer; anonymous volumes per rules | Named volumes remain |
| `docker volume rm V` | No | **Deletes V** if unused | Irreversible without backup |
| `docker volume prune` | No | **Cleans unused volumes** per version/options | Read `--help`; never run blindly on shared hosts |
| `docker system prune --volumes` | Cleans multiple resources | Can include unused volumes | Not for cleaning a single container |
| `docker compose down` | Cleans project containers | Named volumes usually remain | Depends on resource type and Compose config |
| `docker compose down -v` | Cleans project containers | Deletes Compose-declared named volumes and related anonymous volumes | **High risk of data loss** |
| Deleting host bind-mount directory | Not via Docker command | **Deletes the host data itself** | Can impact multiple containers |

For `docker volume prune`, which volumes count as "unused" and options like `-a` can vary by Docker version. Before running on an Engine with real data, run `docker volume prune --help`, inspect volume labels and referencing containers, and take backups. Never assume a volume unattached **right now** holds no value.

**Safety point:** prune commands and `down -v` are often used to reclaim disk space, yet disk space is not authorization to delete. A stopped service's database volume may show up as unused while still holding the system's sole copy of critical data.

## 9. Locating Data via Inspect and Metadata

When unsure where an application writes, gather evidence from the **container**, **volume**, and **container-creation workflow**.

### 9.1. Inspect All Container Mounts

~~~bash
docker inspect --format '{{json .Mounts}}' storage-demo-reader
~~~

This works only while `storage-demo-reader` still exists. If you already removed it in Section 4.5, substitute a real running container or rerun the reader example. Do not spin up a brand-new container just to guess an old container's state.

A concise filter template:

~~~bash
docker inspect --format '{{range .Mounts}}{{printf "%s %s -> %s (%s)\n" .Type .Source .Destination .Name}}{{end}}' CONTAINER_NAME
~~~

Replace `CONTAINER_NAME` with the real container name. Depending on mount type, `Name` may be empty; for bind mounts focus on `Source` (host path), while for named volumes check both `Name` and `Destination`.

### 9.2. Check Whether Docker Stores Files in the Writable Layer

For an existing Linux container where the app has files outside mounts, inspect filesystem changes relative to the image:

~~~bash
docker diff CONTAINER_NAME
~~~

Example output markers:

~~~text
A /tmp/only-first.txt
C /var/log
D /tmp/old-cache.dat
~~~

`A` is added, `C` is changed, and `D` is deleted in the container's diffable filesystem layer. This signals changes in the **container writable layer**, **not** a complete inventory of volumes, bind mounts, or external effects. Never use `docker diff` as a database backup tool.

### 9.3. Inspect Volume: `Name` Is Not an Arbitrary File Placement

~~~bash
docker volume inspect storage-demo-data
docker volume ls
~~~

Details to record:

- `Name`: which volume is actually attached.
- `Driver`: `local` or another storage driver/backend.
- `Mountpoint`: location described by Docker/driver, possibly inside a VM or backend.
- `Labels`: project/owner/status if defined.
- `Options` and `Scope`: driver parameters/scope per plugin support.

For important data, use descriptions/labels to distinguish dev, test, prod, and owners. Never delete a volume solely because its name looks like "tmp" or no container is running.

### 9.4. Remote Daemons and Docker Desktop

When using `docker context` to connect to a remote daemon, volumes and bind sources reside on the **daemon host**. The CLI operator's `$HOME` is not necessarily tied to the actual storage location. Docker Desktop also uses a Linux backend, so internal paths like `/var/lib/docker/volumes/...` are not meant to be edited directly in a file manager.

Check:

~~~bash
docker context ls
docker info --format '{{.Name}} {{.DockerRootDir}}'
docker volume inspect storage-demo-data
~~~

**Do not edit `DockerRootDir` directly** or raw-copy an active database from Docker Engine's internal area without proper backup procedures. Permissions, storage drivers, file locking, and consistency issues make that hazardous.

## 10. Volume Backup and Restore: Persistent Does Not Mean Backed Up

Named volumes survive container deletion, yet can still be lost or corrupted through `docker volume rm`, `compose down -v`, operator typos, disk faults, host crashes, ransomware, permission changes, or application corruption.

**Persistence** means data does not depend directly on a single container's lifecycle. **Backup** means having an isolated, verifiable/restorable copy protected against identified failure modes. The two concepts do not substitute for each other.

### 10.1. Principles Before Backing Up

1. **Identify the exact volume** via `docker inspect` and `docker volume inspect`; never guess by name.
2. **Ensure data consistency**: stop writers or use application-level snapshot/backup tools. Continuously written databases can yield inconsistent tarballs.
3. **Choose an independent copy destination** separate from the original volume, with access controls and sufficient capacity.
4. **Encrypt and restrict access** if data includes customer info, credentials, or internal records.
5. **Test restoration** into a separate volume/environment before trusting the backup.
6. Record timestamp, image/app version, schema version, and corresponding recovery procedure.

### 10.2. Example Backing Up a Test-File-Only Volume

Run **after no container is writing** to `storage-demo-data`. These commands target **Bash/zsh/WSL with access to a suitable Docker Engine**; the bind source uses `$PWD` on the daemon host, so they do not apply verbatim to remote daemons or every Docker Desktop setup:

~~~bash
mkdir -p backup
docker run --rm --mount type=volume,source=storage-demo-data,target=/source,readonly --mount type=bind,source="$PWD/backup",target=/backup alpine:3.21 tar -czf /backup/storage-demo-data.tar.gz -C /source .
ls -lh backup/storage-demo-data.tar.gz
~~~

The backup container runs temporarily and exits; the original volume is attached **read-only** at `/source`, while the archive writes to the host's `backup` directory. The original named volume is not removed by `--rm`. This demonstrates filesystem backup **for static test data**, not an appropriate pattern for transactional production databases.

If not using Bash/zsh, create directories and specify host bind paths using conventions valid for your shell/OS; do not blindly pass `$PWD` in PowerShell without confirming Docker Desktop path support.

### 10.3. Restoring Into a New Named Volume

Do not overwrite an actively used volume. Create a new volume:

~~~bash
docker volume create storage-demo-restored
docker run --rm --mount type=volume,source=storage-demo-restored,target=/target --mount type=bind,source="$PWD/backup",target=/backup,readonly alpine:3.21 tar -xzf /backup/storage-demo-data.tar.gz -C /target
docker run --rm --mount type=volume,source=storage-demo-restored,target=/data alpine:3.21 cat /data/persist.txt
~~~

Expect to see the lines written in Section 4. This tests **content recovery**, not merely that a `tar.gz` file exists.

**Safety note:** only extract archives you created and trust; untrusted archives can contain malicious paths, symlinks, or permissions. When restoring from external sources, inspect contents/ownership and use approved tools/methods. Ownership preservation during extraction can vary by user namespace, tar implementation, and container privileges.

### 10.4. Databases Need Application-Consistent Backups

For PostgreSQL, MySQL/MariaDB, Redis, or transactional systems, do not merely run `tar` on a live data directory and treat it as a valid backup.

| Data type | Typically suitable backup approach | What to verify |
| --- | --- | --- |
| Static files/uploads | Snapshot/quiesce or verified copy | Files are not modified mid-backup |
| PostgreSQL | `pg_dump`/`pg_dumpall` or physical backup per PostgreSQL docs | Schemas, roles, extensions, WAL, restore/version |
| MySQL/MariaDB | Consistent logical/physical backup tools | Transactions, binlogs, engine, version |
| Redis | RDB/AOF per Redis config and backup process | Durability mode, snapshots, restore tests |
| Search engine/cluster | System's native snapshot API | Shards/replicas and snapshot repository |

Data backups and **deployment configuration backups** are two distinct tasks. A volume backup does not automatically capture Compose files, image digests, environment variables, secret references, database versions, or networks required to restore the service.

### 10.5. Recoverability Also Depends on the Storage Backend

Named volumes with the `local` driver normally live on one host/Engine. Preserving a volume across container replacements **does not mean** data automatically replicates to another host. Moving workloads to a new node may require copying backups, snapshots, shared storage/volume plugins, or application replication.

Do not confuse **volume persistence** with **high availability**: having a volume still exposes you to downtime and data loss if the host fails. Define service **RPO** (acceptable data loss) and **RTO** (acceptable recovery time) targets and test achieving them.

## 11. Access Permissions and Volume Data Security

Volumes preserve data across container recreations, yet do not magically confer filesystem permissions. On Linux, the kernel enforces UID, GID, mode/ACLs, and related mechanisms whenever a process accesses files.

### 11.1. Changing `USER` in the Image Can Make an Old Volume Unwritable

Suppose an earlier app version ran as UID `1000` and wrote files owned by `1000:1000` in the volume. The new version's Dockerfile sets:

~~~dockerfile
USER 10001:10001
~~~

When creating a new container reattaching **that exact old volume**, the app may report `EACCES` even though all data is intact. This is a **permission error**, not volume loss.

Remediation workflow:

1. Back up data first.
2. Verify process identity via `id` or equivalent (if present in the image).
3. Inspect the exact volume and check owner/group/mode from an authorized, controlled container.
4. Plan an ownership migration or supplementary group adjustment; modify permissions strictly on the required path.
5. Launch the new version and test read/write before shifting traffic.

Never run `chmod -R 777` or start a database as root just to silence permission errors. Doing so exposes sensitive data broadly or creates root-owned files, causing the problem to recur.

### 11.2. Mount Options and Read/Write Access

A mount can be declared read-only:

~~~bash
docker run --rm --mount type=volume,source=storage-demo-data,target=/data,readonly alpine:3.21 cat /data/persist.txt
~~~

With `readonly`/`:ro`, processes cannot write files through that mount normally. However, **a read-only mount does not mean data is encrypted or safe to expose publicly**; the app can still read files it has permissions for.

A named volume can attach to multiple containers, yet never allow multiple writers on the same database files unless the database or storage driver explicitly supports it. A successful Docker mount **does not guarantee consistency** when multiple processes edit data simultaneously.

### 11.3. Bind Mounts and SELinux/AppArmor

On SELinux-enabled Linux hosts, bind mounts may be denied by **security labels** even when UID/GID/mode look valid. Docker provides bind-mount relabel options like `:z` or `:Z` in supported contexts. Use only when you understand host policy: relabeling a system directory or shared path improperly can break other applications.

AppArmor, user namespaces, rootless mode, mount policies, and Docker Desktop filesystem mappings also affect outcomes. Never conclude solely from `RW=true` in `docker inspect` that the app can definitely write.

### 11.4. Volumes Can Retain Secrets After Images and Containers Vanish

If an application writes tokens, private keys, database credentials, or customer data into a volume, deleting the container does not erase those files. Likewise, volume backups can retain copies of sensitive data longer than intended.

Best practices:

- Keep secret managers/runtime secrets separate from application data directories where possible.
- Apply access controls and encryption to hosts, volume backends, snapshots, and backups matching risk.
- Document each volume's **owner, purpose, retention period, and deletion workflow**.
- Restrict CI/personnel privileges controlling Docker Engine and storage backends.
- When purging data for compliance/security, inspect **all copies and snapshots**, not just one container or volume name.

Do not treat `docker volume rm` as technical proof of **secure erase** on SSDs, cloud infrastructure, snapshots, or distributed storage. Secure erasure depends on encryption, garbage collection, storage policies, and backend providers.

## 12. Notes When Upgrading Containers or Images

A common goal is replacing a container while keeping its database or uploads:

~~~mermaid
flowchart TD
    A["App v1 + named volume V"] --> B["Verify backups and rollback capability"]
    B --> C["Gracefully stop App v1, flush writes"]
    C --> D["Remove/recreate container v1"]
    D --> E["App v2 reattaches exact volume V"]
    E --> F{"Schema + permissions + path compatible?"}
    F -->|Yes| G["Test read/write, health, open traffic"]
    F -->|No| H["Halt rollout and handle migration/rollback"]
~~~

Reattaching a volume only solves **storage location**. It does not guarantee data formats, database schemas, or application versions are compatible. For example, a major database upgrade may require an explicit data-directory upgrade step; simply swapping image tags and mounting the existing volume may fail.

### 12.1. New Volumes Can Be Pre-Populated From the Image

One detail to know: when mounting a **new empty volume** onto an image directory containing files, Docker can copy existing contents from that directory into the volume (unless prevented by an option like `volume-nocopy`). While useful for some images, it easily causes confusion:

- A new volume does not necessarily start empty if the image holds data at that target.
- A populated volume **does not auto-update its content from a new image** on recreate.
- Mounting at the wrong path can obscure image files, hiding seed data from the app.
- An application directory assumed read-only can silently become a separate writable volume without the operator noticing.

With database images, verify the **official data directory path of the exact image version** used rather than guessing from another version. Use `docker inspect` to check mount targets and inspect database startup logs before accepting live data.

### 12.2. A Safe Upgrade Workflow

1. Record the image digest, Compose file, actual volume names, mount targets, and UID/GID.
2. Verify backups/restores and check schema/storage format versions.
3. Stop accepting write requests, wait for active requests to finish, and stop processes cleanly with proper signals and grace periods.
4. Recreate the container with the new image while keeping the **exact volume** and mount configuration.
5. Inspect logs, health, sample queries, and write permissions; open traffic only when verified.
6. Monitor for errors and maintain a **data-compatible rollback plan**—rolling back an image does not revert schema changes.

In Docker Compose, build backups and migrations into the deployment workflow; never run `down -v` to "reset data" in production.

## 13. Diagnostic Table When Data "Disappears"

| Symptom | Hypothesis to check | Appropriate command / step |
| --- | --- | --- |
| Deleted container and lost files in `/tmp` | Files lived in writable layer without a mount | Check Dockerfile, mount paths, and storage logic |
| Created new container yet `/data` is empty | Used a different volume name or different target | `docker inspect .Mounts`, `docker volume ls` |
| Ran Compose in a new directory and data vanished | Project name changed, creating another named volume | `docker compose -p ... config`, `docker volume inspect` |
| `docker compose down -v` wiped the database | Project-owned named volumes were deleted | Stop new writes, check backups/snapshots; never promise recovery |
| Docker volume exists, yet app reports `Permission denied` | UID/GID/mode/ACL or policy mismatch | `id`, owner/mode, inspect source/mount |
| New volume has unexpected files right on first run | Docker copied existing files from image into empty volume | Check image target and `volume-nocopy` |
| Recreating container misses new seed/config in image | Old volume obscures image files and keeps old contents | Inspect volume and run valid config/file migrations |
| `docker volume rm` says volume in use | A container still references it (even stopped) | `docker ps -a --filter volume=...` |
| Named volume from laptop does not appear in CI | Environments use different Engines/builders/storage | `docker context ls`, `docker info`, inspect on right host |
| Docker Desktop lacks `/var/lib/docker/volumes` on host | Volume resides inside Linux/VM backend | Use Docker CLI/backups instead of editing internal paths |
| Database errors after image upgrade despite intact volume | Incompatible data format/schema/library | Database logs, versions, upgrade documentation |
| Shared volume across two services caused corruption | Two writers raced on unsharable data | Identify writers, stop writes, restore consistently |
| File existed, then vanished after image rebuild | File was written into wrong layer (image vs. container) | Distinguish build context, image layers, and runtime mounts |
| Docker reports `no space left on device` | Volumes, writable layers, images, or build cache full | `docker system df`, quotas, host storage, and backend |

### 13.1. Sample Investigation Command Sequence

Assuming service `my-app` still exists:

~~~bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.Config.Image}}' my-app
docker inspect --format '{{json .Mounts}}' my-app
docker logs --tail 100 my-app
docker volume ls
docker system df
~~~

For the volume identified in `Mounts`:

~~~bash
docker volume inspect VOLUME_NAME
docker ps -a --filter volume=VOLUME_NAME
~~~

Replace `my-app` and `VOLUME_NAME` with actual objects; if the container has already been deleted, container inspect/logs commands will not work. During a data-loss incident, **do not rush to run prune, recreate repeatedly, or initialize a fresh database**, as that makes identifying and recovering old data much harder.

### 13.2. When Data Is Truly Deleted

If a volume has been removed, Docker has no universal "undo `docker volume rm`" command covering every case. Recoverability depends on backups, storage-backend snapshots, filesystem recovery (if available), and subsequent activity. Halt writes on the affected environment, preserve logs, and engage storage administrators per recovery runbooks; **never claim data can definitely be recovered** solely because volume metadata appears somewhere.

## 14. Hands-On Labs and Completion Criteria

### Lab A — Proving the Difference Between Containers and Named Volumes

1. Create `storage-demo-data`; create `storage-demo-first` and write both `/data/persist.txt` and `/tmp/only-first.txt` per Section 4.
2. Confirm `storage-demo-first` is exited and inspect `Mounts`.
3. Run `docker rm storage-demo-first`, then verify the volume name still appears.
4. Create a new container mounting **the same volume name**, read `persist.txt` back, and confirm `only-first.txt` is absent.
5. Explain why `docker stop` and `docker rm` impact the writable layer differently.

### Lab B — Comparing Anonymous Volumes and Bind Mounts

1. Create a container with `-v /scratch`; read `Mounts` to identify the anonymous volume name.
2. Compare `docker rm` and `docker rm -v` on **two separate test containers**; explain why verification is required before cleaning up.
3. Create a bind mount from a controlled host directory, write a file, then delete the container; verify the file remains on the host.
4. Run `--tmpfs /volatile`, write a temporary file, and explain why tmpfs is unsuitable for long-term data.

### Lab C — Docker Compose and Volume Names

1. Create `compose.yaml` with the named volume `records` from Section 7.
2. Run the `writer` service twice via `docker compose -p storage-lesson run --rm writer`; observe the file growing in lines.
3. Run `docker compose -p storage-lesson down` and confirm volume `storage-lesson_records` still exists.
4. Predict what happens if `-p storage-new` or `docker compose down -v` is used.
5. Explain when `external: true` should be chosen and why it does not replace backups.

### Lab D — Backup, Restore, and Operations

1. With all writers stopped, create an archive of the test volume `storage-demo-data`.
2. Restore into a new `storage-demo-restored` volume; confirm `persist.txt` matches.
3. For PostgreSQL in production, explain why tarring an actively transactional data directory is not a consistent backup.
4. List three factors to check before upgrading a container using a persistent volume: **backups**, **mount paths/names**, and **compatible schemas and UID/GIDs**.
5. Distinguish removing a volume from **securely erasing all copies of sensitive data**.

### 14.1. Controlled Lab Resource Cleanup

First check if any containers still mount the created volumes:

~~~bash
docker ps -a --filter volume=storage-demo-data
docker ps -a --filter volume=storage-demo-restored
docker volume ls --filter name=storage-demo
~~~

Only when certain this is **unneeded test data** and you have verified your backup/restore:

~~~bash
docker volume rm storage-demo-data storage-demo-restored
~~~

If a volume is still used by another container, Docker may refuse deletion; never force-delete or clear another project's containers to bypass that error. For `storage-lesson_records`, only run `docker compose -p storage-lesson down -v` after confirming the project/volume belongs strictly to this lab and holds no data to preserve.

The anonymous volume from `storage-demo-anon` may still exist if you ran the regular `docker rm` branch in the experiment. Use the `Name` recorded from `docker inspect` and the volume list to identify **the exact test volume**, rather than pruning the whole Engine by guesswork. Host directories `storage-demo-host` and `backup` must also be cleaned up **separately** if you do not want to keep the lab files; `docker volume rm` does not delete those host directories.

**Completion criteria:** you can explain each place Docker stores data, accurately predict which commands erase the writable layer versus delete volumes, prove named volumes survive container deletion, distinguish Compose `down` from `down -v`, verify `Mounts` with evidence, and perform a test backup/restore. This provides the foundation for operating databases, uploads, and persistent application state in Docker Engine/Compose without conflating container lifecycles with data lifecycles.

### References

- [Docker: Manage data in Docker](https://docs.docker.com/engine/storage/)
- [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker: tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker CLI: docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/)
- [Docker CLI: docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Compose: down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose: volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker: Back up, restore, or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes)
