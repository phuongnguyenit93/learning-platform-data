# Obscuring Existing Image Content When Attaching External Mounts

Suppose a Dockerfile packages `/app/config/default.conf` and `/app/public/index.html` into an image. When running a container without any mounts, the application reads these files normally. Yet after attaching an empty host directory to `/app/config`, the application reports **`default.conf` not found**. Did Docker delete the file from the image?

**No.** A bind mount, tmpfs, or a pre-populated volume can **obscure existing content in the image filesystem at the mounted path**. Processes inside the container see the **mount source's contents**, rather than seeing the underlying image files. The original data still belongs to the image; there is no mechanism to "merge" two directories like combining two file lists. To see the image content again, you normally need to **create another container without the mount obscuring that path**.

This lesson belongs to the **Bind Mounts and tmpfs** chapter of the Docker module. It clarifies filesystem visibility when deploying applications with Docker Engine, Dockerfiles, and Compose, how to avoid missing config/assets errors, how to inspect mounts, and how to handle environment changes without destroying data.

> **Scope:** Examples run with the `busybox:1.36` Linux container, Docker Engine or Docker Desktop, and a Bash shell on the host. Operate strictly in an **isolated lab directory** and with containers/volumes prefixed `shadow-lab-`. If using PowerShell/Windows or a remote Docker context, adjust path syntax and host location accordingly.

## 1. Symptom: Files Exist in the Image Yet "Disappear" at Runtime

Picture an existing image:

```text
Image filesystem
/
└── app/
    ├── config/
    │   ├── default.conf
    │   └── feature.flags
    └── public/
        └── index.html
```

The host has a directory:

```text
./shadow-lab-host/config/
└── override.conf
```

When running:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config" \
  shadow-lab:1 sh -c 'ls -la /app/config'
```

The container sees `override.conf` from the host, yet **does not see** `default.conf` and `feature.flags` from the image. They were not deleted from the image layer: **the mount obscured the `/app/config` directory** from the container process's view.

```mermaid
flowchart LR
    IMG["Image<br/>/app/config/default.conf<br/>/app/config/feature.flags"] --> ROOT["Container filesystem"]
    HOST["Host directory<br/>override.conf"] -->|"Bind mount onto /app/config"| MOUNT["/app/config sees<br/>override.conf"]
    ROOT -.->|"Underlying image content is obscured"| MOUNT
    MOUNT --> APP["App reads /app/config"]
```

This example illustrates the **mount principle**; the command will only run after creating the image and host directories as guided in section 3.

## 2. Mechanism: Mounts Cover Paths, Neither `COPY` Nor Deletion

A container normally has a root filesystem composed of read-only image layers and its own writable layer. Docker applies the mounts you declare at **target paths** inside the container's filesystem. When a mount exists, path operations beneath it are routed to the **mount source** filesystem.

| Layer or source | Example path | When mounted over |
| --- | --- | --- |
| Image layer | `/app/config/default.conf` | The file remains in the image, yet is obscured behind the mount path |
| Container writable layer | Files written at paths not covered by mounts | Only data outside mount points is written to the writable layer normally |
| Bind mount | Host directory `./shadow-lab-host/config` | Host contents replace the view at `/app/config` |
| tmpfs | Temporary memory attached at `/var/cache/myapp` | Image content at target is obscured by the new tmpfs, usually initially empty |
| Non-empty volume | Data already inside volume | Volume content obscures image content at target |
| Empty volume | No data yet | **Unlike bind/tmpfs:** Docker by default may copy existing image data into the empty volume on initialization |

This is why the following three operations are **not synonymous**:

1. `COPY file /app/config/` at **build time**: puts the file into the image filesystem.
2. `docker run --mount type=bind,...,target=/app/config` at **container creation**: attaches an external source over the directory.
3. `docker cp` when copying files between a container and the CLI machine: creates a **copy** of data rather than establishing a continuous mount.

A mount **does not merge** contents in a "if the host lacks a file, take it from the image" fashion. If the source has one file and the image has two different files, the container sees the source's one file, not all three automatically.

### 2.1. Why Can't You Simply Remove a Mount Inside the Container to Reveal the Files?

Mounts are part of the configuration applied when Docker creates the container and normally persist for the container's lifetime. With normal containers, **there is no simple supported Docker CLI operation to detach a single mount and reveal the old files inside the same container**. The practical path is to update your `docker run`/Compose configuration and **recreate the container** without that mount or using a different mount target.

Do not attempt `umount` inside a production container or grant `--privileged` just to "unhide" files. Low-level mount namespace manipulation carries risks and is no substitute for proper Docker configuration management.

### 2.2. Mount Paths Are Authoritative

When bind-mounting a directory onto `/app/config`, **the entire target directory** is covered. When bind-mounting only a single file onto `/app/config/default.conf`, normally **only that target file** is covered; sibling files in the same directory still show image contents.

When mounting tmpfs onto `/var/cache/myapp`, old content under that directory is obscured whether the files in the image were created in `RUN` or `COPY`. There is no "image file always wins" precedence.

## 3. Preparing an Independent Verification Lab

### 3.1. Create a Dockerfile with Easily Recognizable Seed Files

In **a new, empty directory** dedicated solely to this lab, create `Dockerfile`:

```dockerfile
FROM busybox:1.36

RUN mkdir -p /app/config /app/public /var/cache/myapp \
    && printf 'mode=image\n' > /app/config/default.conf \
    && printf 'feature=image\n' > /app/config/feature.flags \
    && printf 'page=image\n' > /app/public/index.html \
    && printf 'bootstrap=image\n' > /var/cache/myapp/bootstrap.txt

CMD ["sh"]
```

Build the image:

```bash
docker build -t shadow-lab:1 .
```

Verify **before applying any mounts**:

```bash
docker run --rm shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags; cat /app/public/index.html'
```

Expected output:

```text
mode=image
feature=image
page=image
```

If you do not see these three lines yet, check your Dockerfile, build command, and image tag before proceeding. All following experiments assume `shadow-lab:1` actually contains these files.

### 3.2. Prepare Two Separate Host Directories

In the **same directory containing the Dockerfile**, run:

```bash
mkdir -p ./shadow-lab-host/config
mkdir -p ./shadow-lab-host/empty
printf 'mode=host\n' > ./shadow-lab-host/config/override.conf

# Inspect host files before mounting.
ls -la ./shadow-lab-host/config
ls -la ./shadow-lab-host/empty
```

The `config` directory contains one file `override.conf`; the `empty` directory is empty. We intentionally place them **outside the image's `/app`** to test the difference between packaged data and external data.

**Note on host location:** `$(pwd)` expands to an absolute path in Bash. A bind mount actually reads from the **Docker daemon host's** filesystem, which is not necessarily the CLI machine if the Docker context points to a remote Engine. Docker Desktop uses file sharing between the host and its Linux VM; sharing permission must be enabled for the relevant directory.

## 4. Experiment 1 — Bind-Mounting a Populated Directory Obscures the Entire Image Directory

Run the container **without a mount** to confirm the original files:

```bash
docker run --rm shadow-lab:1 sh -c \
  'ls -1 /app/config; cat /app/config/default.conf'
```

Expected output:

```text
default.conf
feature.flags
mode=image
```

Then run the container with a bind mount from the host:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config,readonly" \
  shadow-lab:1 sh -c \
  'ls -1 /app/config; cat /app/config/override.conf; test ! -e /app/config/default.conf && echo image-default-hidden'
```

Expected output:

```text
override.conf
mode=host
image-default-hidden
```

Notice:

- `/app/config/default.conf` does not appear, **not because it was deleted from the image**.
- `/app/config/feature.flags` is also obscured, even though its name differs from `override.conf`; Docker does not combine file lists.
- `readonly` makes the mount read-only from the container's perspective; it **does not make image files reappear**.
- There was no `COPY` from host to image; the container is reading directly from the mount source.

Run again **without a mount**:

```bash
docker run --rm shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags'
```

The output is once again `mode=image` and `feature=image`. This proves the image **was not altered** by creating a container with a bind mount.

### 4.1. Practical Consequence: Configuration in the Image Stops Taking Effect

Suppose the application reads `/app/config/default.conf` on startup. The operations team mounts `/srv/config` onto `/app/config`, yet that directory only has `production.conf`. The app may still fail because `default.conf` is obscured. You cannot rely on `COPY default.conf /app/config/` in a Dockerfile to "inject" that file into an already-mounted host directory.

Proper options depending on design: supply all required files on the host, mount **a single file** rather than the whole directory, use a separate config path, or let the application read separate configuration sources.

## 5. Experiment 2 — Bind-Mounting an Empty Directory vs. a Single File

### 5.1. Mounting an Empty Directory Does Not Mean "Keep Default Content"

In the image, `/app/public/index.html` is already present. Try mounting the empty host directory:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/empty,target=/app/public,readonly" \
  shadow-lab:1 sh -c \
  'ls -la /app/public; test ! -e /app/public/index.html && echo html-hidden'
```

The key output is `html-hidden`. Docker **does not** copy `index.html` from the image out to the empty host directory. A web server using this path may return HTTP 404 or report "file not found," even though the image built all assets.

You can **fix this by changing the mount location**—for example, bind-mounting additional assets into another dedicated directory, or omitting the bind mount in environments that do not need to override packaged content.

### 5.2. Mount Only a Single File When Overriding Just One Config

If the goal is to replace **only** `/app/config/default.conf`, avoid mounting the entire `/app/config` directory. Use a bind mount whose source is an **existing host file**:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config/override.conf,target=/app/config/default.conf,readonly" \
  shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags'
```

Output:

```text
mode=host
feature=image
```

In this case, only `default.conf` is covered by the bind mount; the **sibling file** `feature.flags` from the image remains present.

Mounting a file requires the **source to actually be a file** on the host. If you use `-v /host/path/missing.conf:/app/config/default.conf` when the source does not exist, Docker can auto-create a **directory** at the source and then fail with a file/directory mismatch. With `--mount type=bind`, Docker normally fails when the source does not exist, catching missing configuration early.

### 5.3. Caution with Files Inside a Directory Having a Parent Mount

If you already bind-mounted all of `/app/config` from the host and also try to mount a file onto `/app/config/default.conf`, you are establishing **nested mounts**. Applicability, permissions, portability, and mount ordering must be checked against the specific runtime. A clearer design is to **pick one consistent override approach**, avoiding hard-to-diagnose layered mounts.

## 6. Experiment 3 — `tmpfs` Also Obscures Image Content

`tmpfs` is a temporary filesystem provided by the Linux kernel. It suits caches or intermediate files **that do not need to be retained after the container stops**. When mounting tmpfs onto a path that already holds files in the image, those old files are likewise obscured, just like a bind mount; tmpfs **does not automatically receive a copy of image content**.

The demo image holds `/var/cache/myapp/bootstrap.txt` with content `bootstrap=image`. Verify:

```bash
docker run --rm shadow-lab:1 cat /var/cache/myapp/bootstrap.txt
```

Next, mount tmpfs onto that exact directory:

```bash
docker run --rm \
  --mount type=tmpfs,target=/var/cache/myapp,tmpfs-size=16777216 \
  shadow-lab:1 sh -c \
  'test ! -e /var/cache/myapp/bootstrap.txt && echo bootstrap-hidden; printf "temporary\n" > /var/cache/myapp/session.txt; cat /var/cache/myapp/session.txt'
```

Output:

```text
bootstrap-hidden
temporary
```

After the container exits, that tmpfs is not persistent data. Running the image again without a mount brings `bootstrap.txt` back; running with a fresh tmpfs means the old `session.txt` no longer exists.

**Key differences to remember:**

| Aspect | Bind mount | tmpfs |
| --- | --- | --- |
| Source | File/directory on Docker daemon host | Temporary filesystem in host memory |
| Obscures image files at same target? | Yes | Yes |
| Auto-copies image files into an empty mount? | No | No |
| After container removal | Host files remain unless deleted separately | Tmpfs data is lost |
| Survives stop/start of same container | Host files normally remain | **No**; tmpfs is recreated empty |
| Used for | Source, configs, host data | Temporary cache, scratch data, short-lived files |
| Permissions and risks | Can modify/delete host files | Consumes memory/cgroup; may swap depending on host |

Do not use tmpfs for **mandatory default config files** without a verified re-initialization step. If you need a temporary directory without image contents, choose a separate path such as `/run/myapp-cache` instead of mounting over a directory holding packaged seed/config files.

### 6.1. `tmpfs` Is Not an Absolute Guarantee That Data Never Touches Disk

Docker uses Linux tmpfs; depending on system configuration, memory pages can be **swapped** out to storage. Tmpfs data counts toward the workload's memory consumption and is subject to appropriate size/memory limits. For sensitive credentials, manage permissions, lifecycles, swap policy, and secret mechanisms rather than relying solely on the label "in-memory."

## 7. Comparison with Volumes: The Copy-Up Exception When a Volume Is Empty

A common point of confusion is that **volumes** can also obscure image data, yet Docker has a special behavior: when attaching an **empty volume** to a directory that already contains files in the image, Docker by default can **copy the initial contents** from the image directory **into the volume**. Many docs call this *volume population* or *copy-up*.

**Bind mounts and tmpfs do not have this default copy-up mechanism.**

### 7.1. New Volume Defaults to Copying Image Files into the Volume

```bash
docker volume create shadow-lab-vol-copy

docker run --rm \
  --mount type=volume,source=shadow-lab-vol-copy,target=/app/config \
  shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags'
```

Expected output:

```text
mode=image
feature=image
```

This **does not mean the mount merged two directories**. Docker **copied the files from the image into the empty volume before the application read them**. You can verify the volume after the original container has been removed:

```bash
docker run --rm \
  --mount type=volume,source=shadow-lab-vol-copy,target=/data \
  busybox:1.36 cat /data/default.conf
```

If you change the volume's contents on a subsequent run, files inside the volume **do not automatically synchronize** with newer versions of files in the image. Copy-up is not a bidirectional configuration updater.

### 7.2. Using `volume-nocopy` to Prevent Initializing Data

Create **a second empty volume**:

```bash
docker volume create shadow-lab-vol-nocopy

docker run --rm \
  --mount type=volume,source=shadow-lab-vol-nocopy,target=/app/config,volume-nocopy \
  shadow-lab:1 sh -c \
  'test ! -e /app/config/default.conf && echo no-initial-copy'
```

The output is `no-initial-copy`. Here the empty volume obscures the image files because Docker was told **not to copy** data into the volume. This looks similar to "files missing" when binding an empty directory, though the volume's lifecycle semantics differ from a bind mount.

### 7.3. A Volume That Already Has Content Obscures Image Files

Create a third volume, **populating data into the volume before attaching it to `/app/config`**:

```bash
docker volume create shadow-lab-vol-populated
docker run --rm \
  --mount type=volume,source=shadow-lab-vol-populated,target=/data \
  busybox:1.36 sh -c 'printf "from-volume\n" > /data/volume.conf'

docker run --rm \
  --mount type=volume,source=shadow-lab-vol-populated,target=/app/config \
  shadow-lab:1 sh -c \
  'cat /app/config/volume.conf; test ! -e /app/config/default.conf && echo image-hidden-by-volume'
```

Output:

```text
from-volume
image-hidden-by-volume
```

Because the volume already had content, Docker did not pull files from the image into it. This is a common reason for **"upgraded the image version, yet the config file in the volume is still the old one"**: the mount path is using persistent data rather than the new image's content.

**Clean up the three lab volumes once you are sure you no longer need the data:**

```bash
docker volume rm shadow-lab-vol-copy shadow-lab-vol-nocopy shadow-lab-vol-populated
```

Do not run `docker volume prune` to clean up this example, as it can affect unrelated volumes on a shared Docker host.

## 8. Why Upgrading an Image Does Not Change Content Obscured by a Mount

Consider two releases:

```text
Image v1: /app/config/default.conf = mode=v1
Image v2: /app/config/default.conf = mode=v2

Runtime:
  Bind mount source ./config       -> /app/config
  OR existing named volume data    -> /app/config

Application sees:
  Data from the bind mount / volume
  DOES NOT automatically switch to mode=v2
```

Changing `FROM`, `COPY`, or file contents in the Dockerfile and rebuilding only updates the **image**. If the runtime still attaches data from the host or volume at the same path, the new files in the image **remain obscured**. `docker restart` or `docker compose restart` will not resolve it: they do not change the mount source.

Safer deployment patterns:

1. **Manage host configs with their own lifecycle:** supply the matching config file version at the bind mount source and review before deploying.
2. **Separate paths:** keep immutable default templates in the image at `/opt/app/defaults`, mount overrides at `/etc/app/overrides`, and have the app merge configs in a clearly designed priority order.
3. **Mount only a specific file** when you do not want to cover the entire directory.
4. **Controlled migration/copying:** if data must live in a volume, use versioned initialization/migration workflows with backups; never delete a production volume just to "pull new files from the image."
5. **Temporary data:** mount tmpfs on a cache directory that truly needs no seed files, or recreate seed files via startup logic before the app uses them.

Do not recommend `docker volume rm` or `docker compose down -v` as a default fix. They can wipe real persistent application data.

## 9. Diagnosing: Is the File Obscured or Was It Never in the Image?

Before editing the Dockerfile or deleting storage, answer **two questions**:

1. Does the file actually exist in the image/build output before the container applies mounts?
2. Is any mount covering that exact file path or one of its parent directories?

### 9.1. Compare the Same Image With and Without Mounts

Read data **without mounts**:

```bash
docker run --rm shadow-lab:1 sh -c \
  'ls -la /app/config; cat /app/config/default.conf'
```

Read data **with mounts**:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config" \
  shadow-lab:1 sh -c \
  'ls -la /app/config; test ! -e /app/config/default.conf && echo hidden'
```

If the file exists in the first run and disappears in the second, **the mount is the first cause to investigate**. If the file is missing in both, inspect the Dockerfile, `.dockerignore`, build context, multi-stage copies, and whether you built/tagged the right image.

### 9.2. Inspect the Container to See the Actual Mounts

Create a container running long enough to inspect:

```bash
docker run -d --name shadow-lab-mounted \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config,readonly" \
  shadow-lab:1 sleep 3600

docker inspect --format '{{json .Mounts}}' shadow-lab-mounted
docker exec shadow-lab-mounted ls -la /app/config
docker rm -f shadow-lab-mounted
```

Reading fields in `.Mounts`:

| Field | How to interpret |
| --- | --- |
| `Type` | `bind`, `volume`, or `tmpfs` |
| `Source` | Host path or Docker-managed source location depending on type |
| `Destination` | Container path covered by the mount |
| `RW` | Whether the mount allows the container to write |
| `Name` | For volumes, identifies which volume is the source |

For example, when `Destination=/app/config`, any path underneath such as `/app/config/default.conf` is affected. A single `docker inspect` can list **multiple mounts**; also check mounts covering parent directories.

Do not treat `docker diff` as a tool to recover obscured content: it mainly shows changes in the writable layer and **does not fully represent data inside bind mounts, volumes, or tmpfs**.

### 9.3. Retrieve the Original File from the Image Using an Unmounted Container

If you need to inspect the default file in the image without touching host or volume data:

```bash
# Create an UNSTARTED container with NO mounts attached.
docker create --name shadow-lab-image-reader shadow-lab:1

# Copy the file from that container's filesystem to the lab directory on the host.
docker cp shadow-lab-image-reader:/app/config/default.conf \
  ./shadow-lab-original-default.conf

cat ./shadow-lab-original-default.conf
docker rm shadow-lab-image-reader
```

`docker cp` can read files from a non-running container. Note that this only retrieves **content present in the image / newly created container**, not changes that only existed in the writable layer of another container that was already removed.

**Do not try to fix obscured mount data by `docker cp`ing directly onto the mount target thinking you updated the image**; you may be modifying the mount source or hitting permission errors. To change the image, edit the Dockerfile/source and rebuild; to change external configuration, edit the proper host/volume source via approved workflows.

## 10. Docker Compose: Mounts Obscuring Files Appear When Starting the Service

In Compose, `volumes` and `tmpfs` follow the same principles. An illustrative config using the lab image already built:

```yaml
services:
  app:
    image: shadow-lab:1
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./shadow-lab-host/config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /var/cache/myapp:size=16m
```

When running `docker compose up -d`, `/app/config` displays the host directory's contents, while `/var/cache/myapp` displays a fresh tmpfs. **Both `/app/config/default.conf` and `/var/cache/myapp/bootstrap.txt` from the image are obscured.**

Practice in the same lab directory containing `compose.yaml` and the source directories created in section 3:

```bash
docker compose config
docker compose up -d

docker compose exec app sh -c \
  'ls -la /app/config; ls -la /var/cache/myapp'

docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q app)"

# Stop and remove lab containers/networks without -v.
docker compose down
```

**Why use `create_host_path: false`?** In Compose, short-syntax bind mounts can auto-create missing source directories for backward compatibility. If the source was supposed to hold critical configuration yet gets auto-created empty, the service can start with original files obscured and report missing files. Long syntax with `create_host_path: false` catches missing-source errors earlier.

When changing `volumes` or `tmpfs` configuration, you must **recreate the service container** to apply the new mount configuration. `docker compose restart` does not update container-creation configuration; use an appropriate `docker compose up -d` command after reviewing changes.

### 10.1. Compose Design Reducing File-Obscuring Risk

Instead of covering all of `/app/config`, you can bind only the specific config file:

```yaml
services:
  app:
    image: shadow-lab:1
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./shadow-lab-host/config/override.conf
        target: /app/config/default.conf
        read_only: true
        bind:
          create_host_path: false
```

Now `/app/config/default.conf` comes from the host, while `/app/config/feature.flags` from the image remains visible. This is usually easier to control if you only need to override one file.

## 11. Typical Errors and Remedies

| Symptom | Why it happens | What to check / do |
| --- | --- | --- |
| Dockerfile ran `COPY` on a file, yet container reports `No such file or directory` | A mount obscures the file path | Compare runs with/without mounts; inspect `docker inspect .Mounts` |
| Web server returns 404 after binding `./public:/usr/share/nginx/html` | Empty host directory obscures `index.html` in image | Check host source; drop the mount or supply the right assets |
| `node_modules` exists in image, yet Compose reports missing packages | Binding whole host source onto `/app` obscures `/app/node_modules` | Separate dependency path, use a dev stage/volume, or install deps in the right environment; do not hastily delete image |
| Config files differ between local and production | One environment mounts a different directory than the other | Compare `volumes`, bind sources, file ownership, and config merging |
| Host mount has one file, yet other image files also disappear | Bound a **directory** instead of a single file | Switch to file-level bind if only overriding one file |
| `-v` turns a non-existent source file into a directory | `-v` can auto-create a source directory | Create the host file beforehand; use `--mount type=bind` or Compose `create_host_path: false` |
| Tmpfs mount causes app to miss initial seed/cache files | Fresh tmpfs obscures directory holding seed files in image | Choose a different tmpfs path or initialize tmpfs data at startup |
| Named volume still holds old contents after image upgrade | Persistent volume does not auto-update from newer image | Manage migrations/versioned data; do not suddenly delete the volume |
| Empty volume shows image files on first attach | Docker performs default volume copy-up | Distinguish volumes from bind/tmpfs; use `volume-nocopy` if an empty volume is desired |
| App gets `permission denied` after mounting | Host source permissions, UID/GID, SELinux, read-only | Check ownership/permissions and `RW`; do not disable security arbitrarily |
| `docker restart` does not bring image files back | Container retains the same mount configuration | Recreate without the mount or adjust target |
| Sensitive file still present in image despite being obscured at runtime | Mounts do not remove files from image layers | For accidentally packaged secrets, build a clean image, rotate secrets, and check registries/caches |

### 11.1. Quick Diagnostic Checklist

1. Read logs/stack traces for the **exact missing file path**.
2. Verify whether the file exists in the image using a new container **without mounts**.
3. Inspect `Mounts` on the failing container: does a mount cover that file or a parent directory?
4. Check the **host source / volume / tmpfs**: right path, right type (file vs. directory), has data?
5. Check read/write permissions, non-root UID/GID, SELinux/AppArmor, and `readonly` state.
6. For volumes, determine whether it was **new and empty** or already held old data, and whether `volume-nocopy` was set.
7. Fix configuration to match intent: separate paths, bind a single file, initialize volume/migration, or remove mount.
8. Recreate the container via standard workflow, re-test functionality, and prepare a rollback plan. Do not delete data without verified backups.

## 12. Data Safety, Security, and Operations

**Obscuring data does not equal deleting data or protecting secrets.** If a Dockerfile ever ran `COPY` on a private key or password into an image layer, bind-mounting another file over that path **does not remove the secret from the distributed image**. Anyone with permission to pull and inspect layers can still find the secret. Remove secrets from source/build, build a clean new image, and rotate/revoke exposed credentials.

**Bind mounts can write to the host by default.** A container process with appropriate permissions can modify or delete host files in the mount source, not just read them. For configs and read-only sources, prefer `readonly` and least-privilege permissions. Avoid binding `/`, `/etc`, credential directories, or the Docker socket into untrusted containers.

**Tmpfs is not automatically safe just because it is temporary.** Memory/size limits, swap, and access permissions still require control. Never store recoverable data, audit logs, or durable uploads in tmpfs. For secrets, use a secret management system designed for the deployment environment rather than relying solely on tmpfs.

**Environment repeatability:** If runtime depends on host files, mount sources and configuration contents must be managed alongside deployment manifests/Compose. The same image on two hosts does not guarantee identical behavior if different sources are bound.

**Read-only does not mean the image is modified:** A `readonly` bind mount prevents writes to the mount from the container, yet image files beneath the target remain obscured. If an application needs to write caches, mount tmpfs onto a **dedicated directory without mandatory seed data** and set resource limits.

## 13. Comprehensive Exercises and Self-Check Questions

### 13.1. Practical Exercises

1. Build `shadow-lab:1` and record the contents of files under `/app/config`, `/app/public`, and `/var/cache/myapp`.
2. Bind-mount the host directory containing only `override.conf` onto `/app/config`. Explain why `default.conf` and `feature.flags` are invisible.
3. Bind-mount the **empty directory** onto `/app/public`. Confirm `index.html` is obscured yet still present in a container created from the same image without mounts.
4. Bind-mount only the file `override.conf` onto `/app/config/default.conf`. Compare the result with step 2 and explain why `feature.flags` still appears.
5. Attach tmpfs onto `/var/cache/myapp`, write a file inside tmpfs, recreate the container, and check whether the data persists.
6. Create the three volumes from section 7: default new volume, new volume with `volume-nocopy`, and pre-populated volume. Write a table explaining why the results differ.
7. Use `docker inspect --format '{{json .Mounts}}'` to identify the actual mount source for a running container.
8. Create a Compose service binding the whole directory, then modify it to bind only one file. Confirm the remaining image file appears properly after recreating.

### 13.2. Reasoning Questions

1. Why do file contents in an image not automatically merge with host files when bind-mounting a directory to the same path?
2. Does a mount delete files from image layers? How can you prove this?
3. Why can `-v ./empty:/app/public` cause a web server to lose its index file even though the Dockerfile copied it?
4. How does binding a **file** differ from binding a **directory** when you only want to replace `default.conf` while keeping `feature.flags`?
5. Why does tmpfs also obscure image content, and why are files written there not persistent data?
6. When can an empty named volume receive files from the image? What behavior does `volume-nocopy` change?
7. Why does using an old named volume with image v2 not mean new files in image v2 are automatically copied into the volume?
8. When the Docker daemon runs on another machine, on which machine does the bind mount's source path reside?
9. If a directory is already mounted and the service is running, why is the standard fix recreating the container rather than editing the image?
10. A private key in an image has another file bind-mounted over it to "hide it." Is it still a security risk? Why?

### 13.3. Scoped Lab Resource Cleanup

After stopping the lab Compose project and containers, remove **only the objects created by the lab**:

```bash
docker rm -f shadow-lab-mounted shadow-lab-image-reader
docker volume rm shadow-lab-vol-copy shadow-lab-vol-nocopy shadow-lab-vol-populated
docker image rm shadow-lab:1
```

If you already removed them in earlier steps or skipped some labs, Docker may return "No such container/volume" or "No such image"; that does not mean you should delete other resources. The host directory `./shadow-lab-host` and file `./shadow-lab-original-default.conf` should only be deleted manually once you are sure they are no longer needed. **Do not run `docker volume prune` or `docker system prune` on a shared host to clean up exercises.**

## References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind-mounting over existing data, `--mount`/`-v`, host sources, and `readonly`.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): mounting over existing data, tmpfs lifecycle, memory/swap, and limits.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): pre-populated volumes obscuring image files, empty volume copy-up, and `volume-nocopy`.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): root filesystem and Docker-supported mount types.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `Mounts` field and container configuration.
- [Docker CLI — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): retrieving files from running or stopped containers.
- [Docker Compose — Container specification](https://docs.docker.com/reference/compose-file/container-spec/): long syntax `volumes`, `bind.create_host_path`, and `tmpfs`.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): files added to images via `COPY` and `RUN`.
