# Distinguishing Bind Mounts from Docker-Managed Volumes

In Docker Compose, data inside a container can reside in the container's writable layer, in an actual directory on the host machine, in a **Docker Engine-managed volume**, or in temporary storage such as `tmpfs`. All of these options can appear under `services.<service>.volumes`, yet they differ in **who manages the data location, access permissions, lifecycle, and reproducibility**.

For example, if you want to edit source code on your machine and see the application update immediately inside the container, a bind mount is usually appropriate. If you want a database to preserve data across multiple `docker compose down` and `up` cycles, a named volume is typically the simpler choice. If you only need temporary in-memory data for a running container, you can consider `tmpfs`. Choosing the wrong one can lead to "vanishing" data, accidentally writing into host directories, or unintentionally deleting critical data when cleaning up the stack.

This lesson belongs to the **Bind mounts and tmpfs** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is on **distinguishing bind mounts from Docker-managed volumes**, alongside `tmpfs` to clearly illustrate the three data lifecycles. This knowledge applies when building multi-container applications with services, networks, volumes, environment variables, healthchecks, secrets, and persistent data in development or integration testing environments.

## 1. Core difference: who decides where the data lives?

Imagine a service that has a `/app/data` directory inside the container:

```text
Container: /app/data
       │
       ├── Bind mount ──► /home/dev/project/data  (specific host path)
       │
       ├── Named volume ─► Docker Engine manages storage for volume "app_data"
       │
       └── Tmpfs ───────► Temporary storage tied to the container lifecycle
```

A **bind mount** attaches an existing file or directory on the host to a path inside the container. The operator chooses the **source path** and is responsible for creating, setting permissions on, backing up, and cleaning up the host directory.

A **Docker volume** is a named or uniquely identified object within Docker Engine. With the default local volume driver, the Engine decides where to store it inside the daemon's data area; with other volume drivers/plugins, the backend may be a different storage system. Users manage it via `docker volume ...` commands and Compose `volumes:` declarations, rather than manually modifying Docker's internal storage directories.

A **tmpfs mount** is a temporary mount typically backed by memory in Linux environments. Its contents are not designed to persist across container stop/removal; it is neither a named volume nor a host directory. Tmpfs can be affected by memory/swap and host configuration, so it is **not guaranteed to be an unconditionally secure secrets store by default**.

| Criterion | Bind mount | Named volume (Docker-managed) | Tmpfs |
| --- | --- | --- | --- |
| Data source | Host file/directory you specify | Volume object managed by Docker Engine | Temporary mount in the container environment |
| Source examples | `./src`, `./host-data`, `/srv/project/data` | `db_data`, `cache_data` | No persistent source path on the host |
| Location management | Decided by the operator | Decided by Docker/volume driver | OS/runtime manages the temporary mount |
| After **container removal** | Host files remain unless deleted separately | Named volume usually remains | Contents are lost |
| After standard `docker compose down` | Keeps host files | Keeps named volume | Does not preserve tmpfs data |
| After `docker compose down --volumes` | Does not delete bind mount directories | **Can delete declared managed named volumes** | Contents already lost with the container |
| Sharing with other containers | Yes, when mounting the appropriate same host path | Yes, when mounting the same volume | Not used as a persistent data-sharing mechanism |
| Inspection from host | Directly at the host path | Via Docker API, container, or driver-managed location | Not long-lived data meant for browsing from the host |
| Best suited for | Source code, dev configs, host-managed input data | Databases, uploads, persistent application data | Scratch space, temporary files that do not need to persist |
| Notable risks | Path/permission dependencies and risk of modifying host files | Accidental volume cleanup, wrong volume name, lack of backups | Data loss on container stop, memory pressure |

**Note:** Both bind mounts and volumes can be mounted in read-only mode. Neither is a standalone backup or access-control mechanism by default. Just because data survives `down` does not mean it is replicated to other machines, protected against disk failure, or safe from accidental deletion.

## 2. Recognizing via Compose syntax: is `source` a path or a volume name?

### 2.1. Short syntax

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./source-code:/workspace            # bind mount
      - app_data:/var/lib/app                # named volume

volumes:
  app_data:
```

- `./source-code` is a **relative path**, so it is interpreted as a bind mount under Compose rules. It is resolved into a host path based on the base directory of the Compose configuration.
- `app_data` is a **volume name**, not an `app_data` directory next to the Compose file. Compose creates or looks up the managed volume corresponding to the project.
- `/workspace` and `/var/lib/app` are **target paths inside the container**. Two mounts at different targets do not overwrite each other.

Writing `- /var/lib/app` without a source creates an **anonymous volume**: Docker creates a volume without a stable user-chosen name. Do not confuse this syntax with a named volume, and avoid using it for data that needs to be explicitly reattached by name.

### 2.2. Long syntax — clearer and easier to review

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./source-code
        target: /workspace
        read_only: true
        bind:
          create_host_path: false

      - type: volume
        source: app_data
        target: /var/lib/app

      - type: tmpfs
        target: /run/temporary
        tmpfs:
          size: 16777216

volumes:
  app_data:
```

In the long syntax, `type` explicitly states the mount type:

- `type: bind` requires `source` to be a host file/directory path. `create_host_path: false` helps detect missing sources instead of silently creating the wrong directory; use it for critical mounts when supported by your Compose version. `read_only: true` prevents the container from writing through that mount under normal mount permissions.
- `type: volume` references `source: app_data` as a Docker volume. `target` is the directory the application will read/write. In this configuration, write permissions still depend on UID/GID, the process user, and the underlying filesystem.
- `type: tmpfs` does not use a named volume or host directory as `source`. `size: 16777216` is an example limiting the temporary mount size to 16 MiB; verify runtime and platform support.

The long syntax is especially helpful during YAML reviews: reviewers do not have to guess how `./cache:/data` differs from `cache:/data` from just a couple of characters.

### 2.3. Relative paths are not simply the current terminal directory

Normally, Compose resolves relative bind mount sources from the base directory of the Compose project/first Compose file. When using multiple `-f` files or `--project-directory`, verify the actual resolved path:

```bash
docker compose -p mount-lab -f compose.yaml config --quiet
docker compose -p mount-lab -f compose.yaml config
```

The `config` output usually normalizes a bind mount's `source` into an absolute path, while a named volume remains a Compose-level volume reference. When the Docker daemon runs on a remote host or inside the Docker Desktop VM, the filesystem may differ from what the terminal sees. Do not take a `/var/lib/docker/volumes/...` path from a Linux machine and assume it works on Docker Desktop/Windows.

On Linux, permissions/ownership and SELinux/AppArmor can affect mounts. On Windows/WSL2, drive letter `:` characters, backslashes `\`, and Docker Desktop's folder-sharing mechanism are also factors to check. Use the long syntax to make source and target explicit, then verify against the actual Docker context.

## 3. Lifecycle and naming of named, anonymous, and external volumes

### Compose-managed named volume

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "lab-only"
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

If the project name is `billing-dev`, the managed volume is typically named `billing-dev_db_data`. On `docker compose down`, containers and networks managed by the project are removed, but **the named volume remains**. A subsequent `up` with the same project and declaration can reattach that volume, preserving database data.

This is why named volumes fit stateful data, though they are not a complete backup solution. Databases must store data at the exact path defined by the image, have backup/restore policies, and may require schema migrations when changing image versions. The sample password above is for lab use only; in real projects, never put secrets directly in YAML.

### Anonymous volume

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - /cache
```

Docker creates a volume with a system-generated ID/name. A container recreate can reuse an anonymous volume from the old container via Compose mechanics; however, after `down` and `up`, an anonymous volume **has no stable name to intentionally reattach**, making it easy to create a new volume and orphan the old data. When you need control and recovery by name, declare a **named volume**.

### External volume — resources outside the project lifecycle

```yaml
services:
  job:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared_reports:/reports

volumes:
  shared_reports:
    external: true
    name: org-shared-reports
```

The `org-shared-reports` volume must be created/managed outside this Compose file; if it does not exist, `up` will fail with an error rather than creating it automatically. Compose **does not delete external volumes** on `down`, even with `--volumes`. This feature suits cases where multiple projects are **intentionally** allowed to share data, provided access permissions, locking, backups, and cleanup ownership are defined.

Do not confuse setting `name: org-shared-reports` on a **managed** volume with `external: true`. A fixed `name` attribute removes the project prefix from the volume, but **does not change the ownership/deletion behavior** of a managed resource. Two projects accidentally pointing to the same name can collide or share data unintentionally. For isolated resources, prefer project-prefixed generated names; for shared resources, declare and manage them as controlled external volumes.

## 4. Lab: test the location and lifecycle of all three mount types yourself

The lab uses an Alpine container with three mounts: a bind mount to observe files directly on the host, a named volume to preserve data across `down/up`, and a tmpfs mount to demonstrate that temporary data vanishes when the container is replaced.

**Prerequisites:** Docker Engine/Desktop running, a compatible Docker Compose V2 plugin, and the ability to pull `alpine:3.20` if not cached. Choose a Docker context intended for practice, not a production daemon. The lab does not publish ports or require secrets.

### Step 1 — Prepare the bind mount source directory

Create a new practice directory containing `compose.yaml` and a `host-data` directory:

```text
mount-compare-lab/
├── compose.yaml
└── host-data/
```

In Bash, Zsh, or WSL2:

```bash
mkdir -p host-data
```

In Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\host-data' | Out-Null
```

Key point: `host-data` is a host directory **created by the learner**, not a Docker volume. Choose a fresh directory so you do not accidentally overwrite existing data.

### Step 2 — Create a Compose file with three mounts

Save as `compose.yaml`:

```yaml
services:
  inspector:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./host-data
        target: /mnt/bind
        bind:
          create_host_path: false

      - type: volume
        source: app_data
        target: /mnt/volume

      - type: tmpfs
        target: /mnt/volatile
        tmpfs:
          size: 16777216

volumes:
  app_data:
```

Do not set `container_name`: Compose automatically names it based on the project, making it easy to run multiple labs without collisions. No `ports` are needed because the service is only accessed via `docker compose exec`. The named volume `app_data` lives under the top-level `volumes:` key, distinct from the per-mount entries under `services.inspector.volumes`.

### Step 3 — Inspect the effective configuration before creating resources

```bash
docker context show
docker compose version
docker compose -p mount-compare-lab -f compose.yaml config --quiet
docker compose -p mount-compare-lab -f compose.yaml config
```

Read the mount section of the `inspector` service in the `config` output:

- `/mnt/bind` has `type: bind` and a source that is an absolute path pointing to `host-data`.
- `/mnt/volume` has `type: volume` sourced from the named volume `app_data`.
- `/mnt/volatile` has `type: tmpfs` and the configured size limit.

The `config` command does not create containers or guarantee that mounts will succeed. If your Compose CLI/Engine version does not support a field, check the parser error returned; do not draw conclusions about data behavior before verifying that your runtime supports `tmpfs`.

### Step 4 — Create the container and write data to each mount

```bash
docker compose -p mount-compare-lab -f compose.yaml up -d
docker compose -p mount-compare-lab -f compose.yaml ps

docker compose -p mount-compare-lab -f compose.yaml exec -T inspector \
  sh -c 'printf "bind-stays\n" > /mnt/bind/bind.txt; printf "volume-stays\n" > /mnt/volume/volume.txt; printf "tmpfs-only\n" > /mnt/volatile/tmpfs.txt'
```

Read them back from inside the container:

```bash
docker compose -p mount-compare-lab -f compose.yaml exec -T inspector \
  sh -c 'cat /mnt/bind/bind.txt; cat /mnt/volume/volume.txt; cat /mnt/volatile/tmpfs.txt'
```

Expected:

```text
bind-stays
volume-stays
tmpfs-only
```

From the host, open `host-data/bind.txt` with an editor or file-reading command. It contains `bind-stays` because the bind mount is using **the host directory itself**. Conversely, you will not see an `app_data` directory appear automatically next to `compose.yaml`: the named volume is managed by Docker Engine by volume name.

### Step 5 — Identify the volume and mounts Docker created

```bash
docker volume ls --filter label=com.docker.compose.project=mount-compare-lab
docker volume inspect mount-compare-lab_app_data
docker compose -p mount-compare-lab -f compose.yaml ps -q inspector
```

With default Compose naming, the actual volume is usually `mount-compare-lab_app_data`. `docker volume inspect` shows the driver, mountpoint, and labels of the volume. On Docker Desktop, the mountpoint may be a path **inside Docker's VM**, not a directory directly browsable in File Explorer or Finder.

To view the container's mounts, take the ID from `ps -q` and substitute it into the command below:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

`CONTAINER_ID` is a placeholder to replace, not a literal string. In the `.Mounts` output, look for entries with `Type` equal to `bind`, `volume`, and `tmpfs`; `Source`/`Destination` show the respective source and target. This helps distinguish **desired configuration** (`docker compose config`) from **actual mounts attached to the container by the daemon** (`docker inspect`).

### Step 6 — Tear down and bring up the project, then check which data remains

```bash
docker compose -p mount-compare-lab -f compose.yaml down

# Bring up the same project with the same Compose file
docker compose -p mount-compare-lab -f compose.yaml up -d

docker compose -p mount-compare-lab -f compose.yaml exec -T inspector \
  sh -c 'cat /mnt/bind/bind.txt; cat /mnt/volume/volume.txt; if test -e /mnt/volatile/tmpfs.txt; then echo "unexpected tmpfs data"; else echo "tmpfs is empty"; fi'
```

Expected:

```text
bind-stays
volume-stays
tmpfs is empty
```

**Why?**

1. The bind mount still points to `./host-data` on the host; `down` does not delete that directory.
2. `app_data` is a managed named volume. Standard `down` does not delete it; keeping the same project name causes the next `up` to reattach the exact same volume.
3. Tmpfs belongs to the container/temporary mount lifecycle. After the old container is stopped/removed and a new one created, `/mnt/volatile/tmpfs.txt` is gone.

This is the core test demonstrating that **where data lives**, not just the YAML field name, determines its lifecycle. If your results differ, first check that you used the right Docker context, project name, mount sources, and look for write errors in earlier steps.

### Step 7 — Clean up containers/networks without deleting persistent data

```bash
docker compose -p mount-compare-lab -f compose.yaml down
docker volume inspect mount-compare-lab_app_data
```

Inspecting after `down` should still show the named volume. `host-data/bind.txt` remains on the host. The lab does not require deleting them immediately. If you want to clean up thoroughly after **confirming data loss is acceptable**, review the lifecycle and backup sections below before running destructive commands.

## 5. Cleanup commands have different impacts

| Operation | Project bind mount | Managed named volume | Tmpfs |
| --- | --- | --- | --- |
| `docker compose stop` | Host files remain | Volume remains | Do not rely on tmpfs data after container stops |
| `docker compose start` | Attached per existing container | Attached per existing container | Previous tmpfs data is not guaranteed to remain |
| `docker compose restart` | Host files remain | Volume remains | Do not use tmpfs to store data needed across restarts |
| `docker compose down` | Does not delete host files/directories | Keeps named volume | Container removed, temporary data lost |
| `docker compose down --volumes` | Does not delete bind source on host | **Deletes declared managed named volumes** if removable; also affects anonymous volumes | No long-lived data |
| `docker volume rm <name>` | No direct effect on bind source | Deletes the specified volume if no longer used by any container | Not applicable |
| `docker volume prune` | Does not delete bind source | Risks deleting unused volumes depending on flags and Docker version | Not applicable |

**Do not use `down --volumes` as a way to "reset containers" when data must be kept.** This option can wipe databases, uploaded files, or important caches stored in managed volumes. Similarly, `docker system prune` and `docker volume prune` are broad cleanup operations, unsuitable as a default routine for a lab.

For `external: true`, Compose has no authority to delete that resource's lifecycle via `down --volumes`. However, if an operator manually runs `docker volume rm`, the external volume can still be deleted once no container holds it. `external` defines **who is responsible for management**, not an anti-deletion lock in Docker Engine.

For bind mounts, `down --volumes` does not delete the source directory. However, **a container or script with write permissions** can modify/delete host files **while running**. Data loss risk for bind mounts comes from writes or deletions on the host/through the mount, not just from `down`.

## 6. Differences in initial contents when mounting over an existing path

Suppose an image already contains `/app/default.conf` and `/app/data` with some sample data. When mounting onto those paths:

- **Bind mount:** the contents of the host file/directory are shown at the target. Original image data at that target is obscured inside the mounted container; there is no mechanism that copies initial data from the image to the host when bind mounting.
- **New, empty named volume:** when first mounted into a container directory that already has data, Docker can **copy the initial contents of that directory into the volume** by default. This is commonly called copy-up/population; do not mistake it for a backup process.
- **Named volume that already has data:** the volume's contents are shown at the target; underlying image data beneath the mount is not directly visible.
- **Tmpfs:** when attached to a target, it presents an empty temporary area, obscuring existing target contents in the container just like other mounts.

In Compose, you can tell Docker **not to copy** image contents into a new volume using the `nocopy` option:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: volume
        source: app_data
        target: /app/data
        volume:
          nocopy: true

volumes:
  app_data:
```

Do not enable `nocopy: true` blindly just because you want a "clean empty" volume for an arbitrary application. Many images rely on first-run data initialization; changing it can prevent the application from finding required files. Understand the actual image and target path before using it.

## 7. Permissions and safety: bind mounts touch the host directly

### Write permissions and ownership

For both bind mounts and named volumes, the container process runs under a specific UID/GID. If that UID/GID lacks permissions on the data source, the application can fail with `Permission denied` even when Compose YAML is completely valid. Mechanically running containers as `root` to bypass permissions can create root-owned host files or expand security risks.

For bind mounts holding source code or configuration files, prefer `read_only: true` when the application only needs to read:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /etc/app/app.conf
        read_only: true
        bind:
          create_host_path: false
```

This is a **configuration pattern** requiring `./config/app.conf` to actually exist before `up`. Otherwise, `create_host_path: false` causes an early failure instead of creating the wrong path type. `read_only` only restricts write access through the mount inside the container; it does not stop a process with direct host privileges from modifying that file.

### Accidentally mounting sensitive paths

Do not bind mount your entire home directory, credential directories, the Docker socket `/var/run/docker.sock`, or the root filesystem into a container without special security justification and controls. When a container has write access on a bind mount, it can modify or delete host files within the granted permissions. Mounting the Docker socket grants daemon-level control and is a very high privilege level, not a harmless convenience.

If SELinux is active on a Linux host, bind mounts may require appropriate labels, often expressed using `z`/`Z` mount options. Those options can relabel host data and affect other containers; do not add them indiscriminately to system directory mounts. Check host policy and impact before applying.

### Tmpfs does not replace a secret store

Tmpfs is suitable for temporary files that should avoid persistent writes to host directories or the container writable layer. However, tmpfs data can be affected by swap/host memory mechanisms and remains readable by processes with access to the mount. When supplying passwords, tokens, or application keys, use an appropriate **Compose secrets / secret store** mechanism, enforce least privilege, and restrict content logging. Choosing tmpfs does not automatically turn a file into a securely managed secret.

## 8. Performance and portability across local, CI, and Docker Desktop

**Bind mounts** excel for the development loop: edit a file on the host and see the container use the updated content, ideal for code, templates, and test datasets. On Docker Desktop, mounting files from the host filesystem into the VM/container can have different latency or file-change watcher behavior compared to native Linux. When experiencing low I/O performance, measure on your specific configuration rather than assuming all bind mounts are slow or all named volumes are faster.

**Named volumes** decouple storage location from the source directory structure, typically suiting databases and application data that must survive recreate. However, default local volumes still live on that specific Docker daemon. Moving a Compose project to another daemon **does not automatically transfer data**. A CI runner using a fresh daemon on each run will create an empty named volume, even with an identical Compose name.

**Tmpfs** avoids long-term persistence of scratch data but consumes memory/host resources; it is unsuitable for databases, user uploads that must be kept, or build artifacts that must survive container shutdown. Support and options like `size` can depend on the platform, especially with Windows containers or non-Linux Docker environments.

| Scenario | Typical suitable choice | What to verify |
| --- | --- | --- |
| Local code hot reload | Bind mount source directory | File permissions, file watcher, performance on Docker Desktop |
| Read-only config from host | Read-only file bind mount | File exists, right path, no exposed secrets |
| PostgreSQL/MySQL data to keep | Named volume | Image path, backups, write permissions, schema migrations |
| Test data isolated per CI job | Per-project/job named volume or job-specific bind dir | Unique project name, post-test cleanup, no accidental sharing |
| Regenerable project cache | Named volume or policy-controlled bind mount | Allowed to share/delete, invalidation strategy |
| Small scratch data that need not persist | Tmpfs | Size, resource limits, platform support |
| Sharing data across multiple projects | Owner-managed external volume | Concurrent access, locking, backups, permissions |
| Moving data to another host/runner | Appropriate backup/restore or storage driver | Data does not auto-migrate just by sharing a Compose name |

In CI, a reliable test suite should create its own required input data and volumes from controlled configuration, avoiding reliance on a pre-existing volume or host directory available only on the author's machine. Separate project names isolate named volumes, but do not automatically isolate bind mounts if multiple jobs point to the same host path.

## 9. Verifiable backup and restore of named volumes

A Docker-managed volume does not mean the data is backed up. A backup must be stored **outside the source volume** and tested for restorability. When backing up databases, use proper snapshot/backup tools or pause writers to obtain a consistent state; copying files while a database process is writing can produce an unusable backup.

An **illustrative example for Bash/WSL2** to back up the lab volume after `down` and confirming data exists:

```bash
mkdir -p backups

docker run --rm \
  --mount type=volume,source=mount-compare-lab_app_data,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.20 \
  tar -czf /backup/app_data.tgz -C /data .
```

This uses a temporary Alpine container to read the `mount-compare-lab_app_data` volume **read-only** and write an archive to the host's `backups` directory. Before running, verify the exact volume name and host path, especially on Docker Desktop, Windows shells, and remote Docker contexts. Do not assume Bash's `$(pwd)` syntax works in PowerShell.

Verify that the archive was created and is readable:

```bash
tar -tzf backups/app_data.tgz
```

Listing the archive is a preliminary check and is not enough to prove a restore truly succeeds. For critical data, **test restoring into a separate test volume/project**, verify contents and permissions, and only then rely on the backup before destructive changes. Do not restore directly over a volume actively used by a running database.

Bind mounts are typically backed up using host filesystem backup tools at the source path, while external volumes must follow their owner's procedures. Tmpfs is not data to back up because it is designed to exist only temporarily.

## 10. Troubleshooting mount and data issues

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| `bind source path does not exist` | Host path not created yet or wrong base directory; `create_host_path: false` is blocking implicit creation | Check `docker compose config`, host path, context, and create the source properly before `up`. |
| Container runs but mounted directory is empty | Bound to a different host directory, mount obscured image data, or fresh volume | `docker inspect ... .Mounts`, inspect source/target and data lifecycle. |
| File edited on host appears in container | Bind mount points to the right host path | Expected behavior; ensure only what the container needs is mounted. |
| Data survives `down` but disappears after `down -v` | Data lived in a managed named volume that was deleted | Do not pass `-v` when data must be kept; restore from backup if available. |
| Data "vanished" after changing `-p` | New named volume has a different project prefix | Inventory existing projects/volumes first; do not delete the "old" volume without verifying. |
| Host directory gets root-owned files after app writes | Container UID/GID differs from host user | Check process user and directory permissions; avoid running as root unnecessarily. |
| `Permission denied` when writing to volume | POSIX permissions/UID/GID, SELinux policy, read-only mount, or driver | Inspect mount, check user, mode, labels, and permissions inside the container. |
| Files inside image disappear after mounting | Mount obscures image contents at the target | Evaluate the target; for new volumes check copy-up/`nocopy`. |
| Tmpfs becomes empty after recreate | Normal tmpfs lifecycle | Move data that must persist to a volume or bind mount. |
| Container works locally but CI cannot find files | Bind mount depends on host path/workdir or different runner | Verify base path, check files provided in CI, consider data volumes/fixtures. |
| See `/var/lib/docker/volumes/...` but cannot open from host | Data area managed by daemon/VM | Use `docker volume inspect`, a temporary container, or proper backup tools; do not edit daemon internals directly. |
| Two projects accidentally share data | Fixed volume `name`, shared external volume, or same bind source | Check actual resource names and source paths; separate per project/job if isolation is needed. |

The investigation sequence should be: **correct context/project → effective Compose config → Docker inspect mounts → actual permissions and contents → cleanup command lifecycle**. When troubleshooting, do not immediately switch to `privileged`, run `chmod 777`, or perform broad prunes; those steps obscure the root cause or increase security risk.

## 11. Checklist and self-check questions

- [ ] Distinguish a bind mount (specific host path), a named volume (Docker-managed object), and tmpfs (temporary data area).
- [ ] Recognize `./data:/data` as a bind mount and `data:/data` as a named volume when `data` is properly declared.
- [ ] Know how to use `type: bind`, `type: volume`, and `type: tmpfs` syntax to avoid source/target ambiguity.
- [ ] Know that managed named volumes are usually prefixed by project; `external: true` clarifies resource management outside the project lifecycle.
- [ ] Understand that bind/named volume data can survive `down/up`, whereas tmpfs does not.
- [ ] Know that `down --volumes` can delete managed named volumes and anonymous volumes; do not use it unless data loss is acceptable.
- [ ] Know how to use `docker compose config`, `docker volume inspect`, and `docker inspect .Mounts` to verify actual paths/resources.
- [ ] Distinguish copy-up on a new named volume from bind mounts obscuring image contents.
- [ ] Understand the risks of container write permissions onto the host, UID/GID, read-only mounts, and secrets protection.
- [ ] Can choose the right mount for local code hot reload, database data, CI test fixtures, and scratch data.
- [ ] Know that local named volumes do not automatically replicate or back up to another Docker daemon.

**Question 1:** Two Compose services both use `app_data:/var/lib/app` in **two differently named projects** without setting a fixed `volumes.app_data.name`. Do they share data? **Usually no**: Compose scopes managed volume names by project; inspect the actual volumes to confirm.

**Question 2:** After `docker compose down` and `up`, files in `./host-data` remain, files in `app_data` remain, but files in `tmpfs` are gone. Is that a bug? **No.** That is the expected lifecycle of the three mount types.

**Question 3:** You want to mount a config file editable by developers on the host, while the container only needs to read it. What should you choose? **A file bind mount with `read_only: true`**, verifying the source exists and restricting access permissions.

**Question 4:** If a database uses a named volume, does it still need backups? **Yes.** A named volume keeps data across container creation/removal, but does not protect against application bugs, accidental volume deletion, host failure, or storage corruption.

**Question 5:** Will running the same Compose file on a laptop and a CI runner automatically share the same named volume? **No.** Volumes belong to their respective Docker daemon/storage backend; sharing or moving data requires designing an appropriate storage/backup/restore workflow.

**Conclusion:** Choosing a mount in Compose is not just choosing short versus long syntax—it is choosing **ownership boundaries and data lifecycles**. Bind mounts grant access to a specific host path; Docker-managed volumes separate data from source code layout and preserve state across recreates; tmpfs is for temporary data that does not need saving. Always inspect the effective config and actual mounts, then clearly establish what is kept, what may be deleted, and who owns backups before operating a multi-container stack.
