# Identifying Obscured Image Contents When Mounting Over a Path

## 1. Scenario: the Dockerfile has the files, yet the container reports them missing

An engineer builds an image successfully. In the Dockerfile, source code is `COPY`ed into `/app` and packages are pre-installed into `/app/node_modules`. However, when running with Docker Compose, the app reports:

```text
Error: Cannot find module 'express'
sh: /app/bin/server: not found
FileNotFoundError: /app/config/default.yaml
```

Someone else using Nginx knows for certain the image includes `/usr/share/nginx/html/index.html`, yet the container started by Compose sees that directory as **empty**. They suspect a broken image build, corrupted cache, or Docker deleting files.

The cause can be much simpler: **Compose attached a mount onto a path that already contained files in the image**. As a result, the mount's filesystem is what becomes visible at that path, while the underlying image contents **are obscured** from the running container.

In the **Bind mounts and tmpfs** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson explains and demonstrates how to identify that behavior. This is an essential skill when building multi-container dev/integration-testing stacks coordinating services, networks, persistent volumes, environment variables, healthchecks, and secrets.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **files baked into an image** from **files visible at a mount point** inside a container.
2. Explain why bind mounts and tmpfs obscure image contents; recognize the **copy-up** exception when using an empty named volume.
3. Read short/long `services.*.volumes` syntax and identify `source`, `target`, `read_only`, and `volume.nocopy`.
4. Diagnose "file exists in image but vanishes under Compose" by inspecting an **unmounted container** and **Mounts metadata**.
5. Choose lower-risk fixes: narrow the mount point, fix host sources, preserve dependency directories in the image, or manage data with appropriate volumes.
6. Avoid accidental data loss when changing mounts and distinguish the lifecycles of bind mounts, named volumes, and tmpfs.

> **Core principle:** mounting onto a path **does not automatically merge** files from the mount source with image files. The container normally sees **the contents of the mounted source** at the target path. Obscured image files still exist inside the image; to see them again, start a new container **without that mount attached**.

## 2. Understanding obscuring rather than mistaking it for deletion

### 2.1. Three layers to keep distinct

When Docker Engine creates a container, you have:

- **Image filesystem**: layers packaged from the Dockerfile and base image, such as `COPY app.js /app/app.js`.
- **Container writable layer**: the container's ephemeral write layer, not ideal for storing data needed after the container is removed.
- **Mount at the target path**: another filesystem or source attached onto a path **inside the container**, such as `/app` or `/usr/share/nginx/html`.

When a mount covers `/app`, the `/app` path seen by processes at runtime is the **mount source**, not a union between the source and pre-existing image files. Having `/app/app.js` disappear from view does not mean the image layers were modified or deleted.

### 2.2. Visual diagram

```mermaid
flowchart TD
    I["Nginx image<br/>/usr/share/nginx/html/index.html"]
    E["Unmounted container<br/>sees index.html from image"]
    M["Container with bind mount<br/>./site -> /usr/share/nginx/html"]
    H["Empty host ./site<br/>no index.html"]
    V["Path inside container<br/>/usr/share/nginx/html is empty"]
    I --> E
    I --> M
    H --> M
    M -->|"Bind mount obscures image content"| V
```

Imagine mounting a drive onto an existing mount point on Linux. Once mounted, the drive's contents appear at that path; the previous contents underneath **cannot be seen through that path**. In containers, the safe way to re-inspect image contents is starting **another container without that mount**. "Live-unmounting" inside a running container is not a normal Compose workflow.

### 2.3. Warning signs

| Sign | Likely mount involvement | How to verify |
|---|---|---|
| Dockerfile `COPY` succeeded yet `ls` in container finds no files | Bind mount/tmpfs/named volume obscures directory | Compare against a fresh container using the same image **without mounts**. |
| File exists in image, yet runtime shows host file | Bind mount overrides observed content | Check `Mounts.Type=bind` and `Source`. |
| `node_modules` installed in image yet app reports missing packages | Mounting `.:/app` obscures `/app/node_modules` | Check mount tree and whether source contains `node_modules`. |
| Config/script files in image vanish after adding tmpfs | Tmpfs covers the directory holding those files | Check `Mounts.Type=tmpfs` and target path. |
| New named volume still appears to have image files | Docker can **copy image files on first mount** into an empty volume | See **copy-up** section; distinguish from bind/tmpfs. |
| Updated image and restarted yet mount still shows old data | Volume/bind source retains older data | Check mount source lifecycle; do not assume rebuild failed. |

## 3. Comparing bind mounts, named volumes, and tmpfs on paths with existing files

Suppose an image contains:

```text
/usr/share/nginx/html/
├── index.html
└── 50x.html
```

We attach a source onto **that exact** `/usr/share/nginx/html` path. The outcome depends on mount type and source state:

| Mount onto directory with image files | What does container see initially? | Are underlying image files deleted? | How long does mounted data persist? |
|---|---|---|---|
| **Bind mount** from empty host directory | Usually **empty**; image files obscured | No | Follows host data; can outlive the container. |
| **Bind mount** from populated host directory | Sees host files; does not auto-merge image files | No | Follows host file lifecycle. |
| **Empty named volume**, default copy | Docker typically **copies image files at mount point into volume** before using volume | No | Named volume persists when container is removed, unless deleted separately. |
| **Populated named volume** | Sees existing volume data; different image files are obscured | No | Follows named volume lifecycle. |
| **Empty named volume + `nocopy: true`** | Sees empty volume, **no image files** | No | Follows named volume lifecycle. |
| **Tmpfs** | Initially an **empty** temporary filesystem; image files obscured | No | Temporary; data lost on container stop/unmount per platform limits. |

**Important exception:** when an **empty volume** is mounted onto a container directory that already has data, Docker typically copies that data into the volume by default. Consequently, users may **miss the obscuring effect** on the first run. This **does not apply in the same way to bind mounts or tmpfs**. With `volume.nocopy: true`, that copy step is disabled.

### Why does copy-up exist?

Copy-up exists to help initialize a fresh volume with baseline contents packaged inside the image. For instance, an image holds sample files in `/var/lib/app`, and a new volume is mounted at that exact path for the first time. Docker can copy the image data into the empty volume so the application sees default files.

However, once a volume already contains data, Docker **does not auto-sync** new files from the image into the volume on every container start. Adding a new `index.html` to the image does not ensure the corresponding file in an existing volume updates alongside it.

## 4. How bind mounts obscure image contents

### 4.1. Common short syntax

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./site:/usr/share/nginx/html
```

In this mapping:

- `./site`: **source path on the Docker host**, resolved by Compose relative to config context.
- `/usr/share/nginx/html`: **target path inside the container**.
- Whatever currently resides in `./site` is what Nginx sees at the target mount.

If `./site` is empty, the Nginx image's default HTML files are **obscured**. Nginx may return 403/404 depending on requests and config because it cannot find matching files; this does not mean the Nginx image is broken.

If `./site` contains your project's `index.html`, Nginx serves the file **from the host**, replacing the `index.html` baked into the image.

### 4.2. Long syntax clarifies source and target

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

This syntax clarifies:

- `type: bind`: source is a host filesystem path.
- `source`: source directory that must exist.
- `target`: mount point inside the container where image contents are obscured.
- `read_only: true`: the container cannot write to the bind mount via this path.
- `bind.create_host_path: false`: **do not auto-create the source directory if missing**; instead fail with an error so the operator fixes the path.

`read_only` **does not reveal the hidden image files** underneath. It only changes write permissions on the mount.

### 4.3. Nonexistent host path pitfall

With short syntax `./site:/usr/share/nginx/html`, Compose preserves legacy compatibility and may **create the host source directory** if `./site` does not exist. A typo like `./siet` instead of `./site` can cause Docker to create an empty `siet` directory, mount it into the container, and hide all files at the target.

Symptom: "the image definitely has index.html, yet Compose only sees an empty directory." This is why you should:

1. Verify which path `source` resolved to.
2. Proactively create data directories when genuinely needed.
3. Use long syntax with `create_host_path: false` to **catch wrong paths early**.
4. Avoid mounting overly broad paths when only one file or subdirectory is needed.

When merging multiple Compose files with `-f`, verify path resolution against the base file and Compose rules. On a remote Engine, bind mounts use the **Docker daemon host's** filesystem, not your laptop's by default; Docker Desktop uses its own host-file sharing mechanism. Do not assume a relative path on the caller's machine exists on a remote daemon.

### 4.4. Directory mounts vs. single-file mounts

If you only need to replace one config file, avoid mounting the whole directory containing other executable or config files:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx/site.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

This is an **illustrative example**: `./nginx/site.conf` must be a pre-created **valid Nginx config file** matching the app's ports/paths. When binding a **file** onto a file target, the image file at that target is obscured, without hiding the rest of `/etc/nginx/conf.d`.

If the source is a directory while the target expects a file (or vice versa), Docker may report `not a directory` or `are you trying to mount a directory onto a file`. Do not "quick-fix" it by creating an empty directory for a source meant to be a file.

## 5. Named volumes: image data visible on first run, yet not a merge

### 5.1. Empty volume and default copy-up

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: site_content
        target: /usr/share/nginx/html

volumes:
  site_content: {}
```

If `site_content` is a **new, empty** volume, Docker Engine typically copies pre-existing image files from `/usr/share/nginx/html` into the volume. Thus `index.html` appears, making you think volume mounts "do not obscure contents."

In reality, the app **is reading the copy inside the volume**. Once the app modifies a file in the volume, that change belongs to the volume. Building/pulling a new image does **not auto-sync** files inside the existing volume with the new image.

### 5.2. `nocopy` syntax

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: blank_content
        target: /usr/share/nginx/html
        volume:
          nocopy: true

volumes:
  blank_content: {}
```

With `nocopy: true`, Docker does not copy image data into the empty volume. The container sees an empty volume directory at the mount target. This makes sense when you want the app to **generate entirely fresh data**, though it can fail if the app requires a default file bundled in the image.

`nocopy` **does not erase existing data in an already-populated volume**. It controls copying from the image into the volume during mount setup.

### 5.3. An already-populated volume must always be treated as an independent source

Suppose volume `myapp_site_content` already holds:

```text
index.html  -> "Version A from persistent volume"
```

You update the image with `index.html` Version B. The new container still mounts the same volume, so Version A remains visible at the mount point. That is **not proof that the image failed to update**; the mount is simply obscuring the image directory.

To verify, run a new container **without mounting** that path and read the image file, then compare with the live container. For persistent data, do not delete the volume just to see new files; plan a proper data update or migration instead.

### 5.4. Volume lifecycle and naming

Named volumes belong to Docker Engine and typically default to `<project>_<volume-key>`. For example, project `mount-shadow-lab` with key `seeded_content` creates `mount-shadow-lab_seeded_content`.

- Standard `docker compose down` **preserves named volumes**.
- `docker compose down -v` can **delete named volumes** declared in the model, causing data loss.
- `docker compose up` in the same project reattaches the old volume, even after changing images.
- Changing the project name or volume key can make Compose look up a **different** physical volume and re-initialize data if that volume is empty.

Do not confuse "obscured data" with "lost data," and do not use `down -v` as a fix for mount bugs.

## 6. Tmpfs: temporary directory that can completely obscure image data

Tmpfs is a temporary in-memory filesystem managed by the Linux kernel. It suits short-lived caches, intermediate files, or data that should not outlive the container lifecycle.

### 6.1. Tmpfs service example

```yaml
services:
  worker:
    image: alpine:3.21
    volumes:
      - type: tmpfs
        target: /tmp/work
        tmpfs:
          size: 16777216
    command: ["sleep", "3600"]
```

This mounts tmpfs at `/tmp/work` with a declared **16 MiB** size limit. Tmpfs has no host `source` or Docker volume name. On Linux, tmpfs mounts at the container target path; if the image had files there, they **are obscured** while the mount is active.

You can also declare it simply:

```yaml
services:
  worker:
    image: alpine:3.21
    tmpfs:
      - /tmp/work
    command: ["sleep", "3600"]
```

Not all tmpfs options have identical support across every platform/version. The lab below uses Linux containers on a Docker Engine supporting tmpfs.

### 6.2. Does not auto-copy image contents

Unlike a new, empty named volume, tmpfs **has no default copy-up behavior**. If an image contains `/opt/app/default.json` and you mount tmpfs over **`/opt/app`**, the application will no longer see that file through that path.

Therefore, place tmpfs on directories dedicated to **temporary** data, such as `/tmp/app-cache` or `/run/app`, rather than covering whole program/config directories.

### 6.3. Lifecycle, memory, and security limits

- Data written to tmpfs is non-persistent: once the container stops and the mount is unmounted, that data does not remain for subsequent runs.
- Tmpfs is properly supported on Linux containers/Engines with this capability; it does not apply identically to Windows containers.
- Tmpfs counts toward container memory usage; declaring a large `size` does not grant extra RAM beyond container limits. Writing too much can trigger out-of-memory failures.
- On systems with swap, the kernel **may** page tmpfs pages out to swap. Thus you cannot claim tmpfs never touches disk under any circumstances.
- Tmpfs does not replace **Docker Compose secrets**, file permissions, or secret managers.
- Writing to tmpfs still depends on UID/GID, mode, and platform; non-root services can encounter `Permission denied` even when the mount exists.

This lesson focuses on **obscured image contents**; the key takeaway is that tmpfs is not "an in-RAM copy of image files."

## 7. Self-contained lab: one Nginx image, five views of the same directory

We use the **same Nginx image** to compare:

1. No mount: sees the image's default index file.
2. Bind mount of an empty host directory: image file is obscured.
3. Empty named volume with default behavior: seeded by copying image files.
4. Empty named volume with `nocopy: true`: image file is obscured.
5. Tmpfs mount: image file is obscured and new data exists only temporarily.

The lab services **publish no host ports**, because the goal is inspecting filesystem contents rather than running a long-lived web server. We use `docker compose run --rm` for one-off commands without needing an interactive terminal.

### 7.1. Prepare the host directory and Compose file

Layout:

```text
mount-shadow-lab/
├── compose.yaml
└── host-site/              # Initially empty
```

Create an empty `host-site` directory **before running**. In Bash:

```bash
mkdir -p host-site
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path host-site
```

If you ran earlier exercises, check whether `host-site` already contains `index.html` and whether the project has leftover named volumes. This lab assumes **`host-site` is empty and both named volumes have never held data**, or that you use a distinct controlled project name. Do not delete unrelated volumes just to clean results.

`compose.yaml`:

```yaml
name: mount-shadow-lab

services:
  image_baseline:
    image: nginx:stable-alpine

  bind_shadow:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./host-site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false

  volume_seed:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: seeded_content
        target: /usr/share/nginx/html

  volume_nocopy:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: blank_content
        target: /usr/share/nginx/html
        volume:
          nocopy: true

  tmpfs_shadow:
    image: nginx:stable-alpine
    volumes:
      - type: tmpfs
        target: /usr/share/nginx/html
        tmpfs:
          size: 16777216

volumes:
  seeded_content: {}
  blank_content: {}
```

**Version note:** long-syntax options `bind.create_host_path`, `volume.nocopy`, and `tmpfs.size` belong to the Compose Specification; verify your Docker Compose version and `docker compose config --quiet` before running. On systems without tmpfs support, run the remaining services and note the environment limitation.

### 7.2. Non-destructive preflight

From inside `mount-shadow-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker volume ls --filter label=com.docker.compose.project=mount-shadow-lab
```

Verify the **right Docker Engine** and **right project**. Expected volume names on first initialization:

```text
mount-shadow-lab_seeded_content
mount-shadow-lab_blank_content
```

If those two volumes already contain data from an earlier run, **copy-up and empty** results may differ. You may use a separate lab project name, such as `docker compose -p mount-shadow-lab2 ...`, provided `-p` is used consistently across all following commands. Do not run `down -v` on an unfamiliar project.

### 7.3. Observe the unmounted baseline image

Run a one-off command in a container with only the image, **without mounting over the HTML directory**:

```bash
docker compose run --rm image_baseline sh -c 'test -f /usr/share/nginx/html/index.html && echo IMAGE_HAS_INDEX'
```

Expected output:

```text
IMAGE_HAS_INDEX
```

This is your **baseline** for comparison. The Nginx image includes an index file at `/usr/share/nginx/html/index.html`. If this step fails, inspect the image tag and contents before drawing conclusions about mounts.

### 7.4. Bind mount: empty host directory obscures image index

```bash
docker compose run --rm bind_shadow sh -c 'if test -f /usr/share/nginx/html/index.html; then echo FOUND; else echo HIDDEN_BY_BIND; fi'
```

If `host-site` is empty, expected output:

```text
HIDDEN_BY_BIND
```

**Missing index in the mounted directory does not prove the image lacks index.** Step `7.3` proved the image contains it; this step shows the bind mount obscures the file at the runtime path.

Now create `host-site/index.html` on the host. Bash example:

```bash
printf '%s\n' 'HOST_FILE_WINS' > host-site/index.html
```

Or PowerShell:

```powershell
Set-Content -Path host-site/index.html -Value HOST_FILE_WINS -Encoding UTF8
```

Run again:

```bash
docker compose run --rm bind_shadow sh -c 'head -n 1 /usr/share/nginx/html/index.html'
```

Expected output:

```text
HOST_FILE_WINS
```

This is the **host file** at the mount source, not the image's index file. Starting a baseline container again still shows the image file, because bind mounts never delete image files:

```bash
docker compose run --rm image_baseline sh -c 'test -f /usr/share/nginx/html/index.html && echo IMAGE_STILL_INTACT'
```

### 7.5. Default named volume: copy-up into an empty volume

With a **new/empty** `seeded_content`:

```bash
docker compose run --rm volume_seed sh -c 'test -f /usr/share/nginx/html/index.html && echo COPIED_TO_VOLUME'
```

Expected output:

```text
COPIED_TO_VOLUME
```

This is **a seeded copy inside the volume**, not a bind mount "merging" image contents.

To prove the volume has its own lifecycle, write a marker line into the volume:

```bash
docker compose run --rm volume_seed sh -c 'printf "%s\n" "VOLUME_PERSISTED" > /usr/share/nginx/html/index.html'
docker compose run --rm volume_seed sh -c 'head -n 1 /usr/share/nginx/html/index.html'
```

Output of the second read:

```text
VOLUME_PERSISTED
```

Both one-off containers were automatically removed by `--rm`, yet the named volume retained the file. Running `image_baseline` without mounts still reads the image's default contents; nothing was written into the image.

### 7.6. Named volume with nocopy: image file obscured from the start

With a **new/empty** `blank_content`:

```bash
docker compose run --rm volume_nocopy sh -c 'if test -f /usr/share/nginx/html/index.html; then echo FOUND; else echo HIDDEN_BY_NOCOPY; fi'
```

Expected output:

```text
HIDDEN_BY_NOCOPY
```

`volume.nocopy: true` prevented Docker from copying the index file from the image into the volume. It is still a named volume, can hold data written by the application afterward, and persists across containers.

If the command prints `FOUND`, `blank_content` may **already have prior data**, or the lab is running against a different project/Engine than intended; do not jump to concluding Docker ignored `nocopy`.

### 7.7. Tmpfs: empty on mount, data lost after stop

```bash
docker compose run --rm tmpfs_shadow sh -c 'if test -f /usr/share/nginx/html/index.html; then echo FOUND; else echo HIDDEN_BY_TMPFS; fi'
```

Expected output:

```text
HIDDEN_BY_TMPFS
```

Try creating and reading a file **within the same run**:

```bash
docker compose run --rm tmpfs_shadow sh -c 'printf "%s\n" "TEMP_ONLY" > /usr/share/nginx/html/session.txt; cat /usr/share/nginx/html/session.txt'
```

Expected:

```text
TEMP_ONLY
```

Start **a new container** and check:

```bash
docker compose run --rm tmpfs_shadow sh -c 'if test -e /usr/share/nginx/html/session.txt; then echo FOUND; else echo GONE_AFTER_CONTAINER; fi'
```

Expected:

```text
GONE_AFTER_CONTAINER
```

This contrasts with the named volume in `7.5`: tmpfs files belong to the mount/container lifecycle, not persistent data for future runs.

### 7.8. Inspect Mounts metadata instead of guessing

To inspect metadata of a **running** container, start the bind service in detached mode (no host ports opened in the lab):

```bash
docker compose up -d bind_shadow
docker compose ps
```

In Bash/Zsh, inspect mount type, source, and destination:

```bash
docker inspect "$(docker compose ps -q bind_shadow)" \
  --format '{{range .Mounts}}{{println .Type .Source .Destination .RW}}{{end}}'
```

Sample output looks like:

```text
bind /absolute/path/to/host-site /usr/share/nginx/html false
```

Actual source paths vary by host/Docker Desktop. For a named volume, `Type` is `volume` and `Source` is an Engine-managed path. For tmpfs, `Type` is `tmpfs` with no host source directory like a bind mount.

Other Docker CLI tools also accept `docker inspect --format` with the corresponding ID. For exited one-off `--rm` containers, container metadata no longer exists to inspect; that is why we start a running container here.

At the end of the step, stop with:

```bash
docker compose down
```

This does not delete named volumes by default. If you want to delete **specifically** the lab's two named volumes after verifying the project/Engine and confirming demo data is no longer needed, you can intentionally run `docker compose down -v`. Do not run `down -v` on databases or critical data.

## 8. Diagnosing real-world failures caused by mounts obscuring image contents

### 8.1. Node.js: mounting the whole project obscures image-installed node_modules

Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
```

Dev Compose:

```yaml
services:
  api:
    build: .
    working_dir: /app
    volumes:
      - .:/app
```

Suppose `npm ci` in the image created `/app/node_modules`. When bind-mounting the entire host directory `.` onto `/app`, everything under `/app` from the image **is obscured**. If the host directory lacks `node_modules`, Node.js reports missing packages.

This **is not necessarily an `npm ci` failure**. The build may succeed and the image still contain dependencies; the problem lies in the **runtime mount**.

Options:

- Mount only the editable directory, e.g., `./src:/app/src`, preserving `/app/node_modules` from the image.
- If the entire source must be mounted, design a separate volume for `/app/node_modules`, accounting for copy-up, ownership, and data lifecycle.
- In environments running a fully packaged image (CI/deploy), consider **not bind-mounting all of `/app`**, so the container runs the exact tested image contents.
- Ensure `.dockerignore` excludes build/dependency folders that should not enter the build context; this manages builds and does not replace checking runtime mounts.

Narrow mount example:

```yaml
services:
  api:
    build: .
    working_dir: /app
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false
```

This pattern assumes the app reads source from `/app/src` and has an appropriate change-detection mechanism. Some apps need to write to source/build output, requiring a dedicated writable directory. Do not apply this blindly to every framework.

### 8.2. Nginx: image web directory replaced by empty host source

The image has `/usr/share/nginx/html/index.html`, yet Compose runs:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./public:/usr/share/nginx/html:ro
```

If `./public` is empty, Nginx may return 403/404 instead of the default page. To verify, inspect:

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 web
```

Then read the container's mount metadata (as in `7.8`) and start an unmounted container at that path. Do not delete/re-pull the image before checking bind sources.

### 8.3. Config files and entrypoint scripts obscured

Suppose an image contains:

```text
/app/bin/server
/app/config/default.yaml
/app/scripts/healthcheck.sh
```

Bind-mounting `./workspace:/app` can make all three files invisible. Consequences:

- `command` or `entrypoint` invoking `/app/bin/server` fails with `not found`.
- The app cannot find its default config.
- `healthcheck` running `/app/scripts/healthcheck.sh` fails, marking the service `unhealthy`.
- `depends_on: condition: service_healthy` stalls dependent services.

Identify the **actual paths of binaries, configs, and healthcheck scripts in the image** and compare them against the mount `target`. Do not bump healthcheck `retries` or drop `depends_on` to hide a filesystem issue.

### 8.4. Mounting onto `/run` or `/run/secrets` can obscure runtime secrets/configs

A service might read `/run/secrets/db_password` delivered by Compose secrets at startup. If an operator adds a broad tmpfs or bind mount onto `/run` or `/run/secrets`, it can obscure paths and files that the runtime needs to mount/supply, depending on mount order and mechanism. Consequences include startup failure, unreadable secrets, or inability to create files.

Safe rule: place application tmpfs inside a **dedicated subdirectory**, such as `/run/myapp/cache`, and do not cover runtime paths used for secrets/configs without fully understanding the mount layout. Do not use tmpfs as a secrets management substitute for `secrets` and proper access controls.

### 8.5. Database: changing mounts does not migrate data

For example, a database using a named volume:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

If later changed to an empty bind mount at the same target:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - ./empty-db-dir:/var/lib/postgresql/data
```

the database container sees **a fresh/empty data directory** and re-initializes, while the old `db_data` volume still exists. **Changing mounts does not migrate database files.** Deleting the old named volume right afterward can destroy your ability to recover data.

For PostgreSQL/MySQL, never use `cp -a` on a data directory while the DB is actively writing as a consistent backup. Use DB-supported backup/restore or migration procedures, stopping writes if required. Never let two independent databases write to the same data directory.

## 9. Layered troubleshooting

### 9.1. Step-by-step workflow

```mermaid
flowchart TD
    A["File exists in Dockerfile/image<br/>but missing at runtime"]
    B["Verify exact image/tag/digest<br/>and Docker Engine/context"]
    C["docker compose config:<br/>check services.*.volumes and tmpfs"]
    D["docker inspect container:<br/>Mounts Type, Source, Destination"]
    E{"Does a mount cover the file<br/>or a parent directory?"}
    F["Compare using a new container<br/>same image without mounts"]
    G["Inspect mount source:<br/>host path/volume/tmpfs"]
    H["Fix mount, source, target,<br/>or initialize data properly"]
    I["Recreate container<br/>and re-verify app/healthcheck"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F --> G --> H --> I
    E -->|"No"| F --> H --> I
```

**Key distinction:** `docker compose config --quiet` confirms valid YAML, yet **does not detect obscured critical files**. This is a runtime filesystem-content issue requiring comparison of mount layout and the base image.

### 9.2. Useful read-only commands

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 app
```

If the service is running, inspect mounts:

```bash
docker compose ps -q app
```

Then:

```bash
docker inspect <container-id> --format '{{json .Mounts}}'
```

`<container-id>` above is a placeholder; substitute the real ID. In the metadata, examine:

- `Type`: `bind`, `volume`, or `tmpfs`.
- `Source`: mount source; host path for bind, Engine-managed location for volume.
- `Destination`: mount point in the container.
- `RW`: writable flag; `false` still **does not make image contents reappear**.

To compare image files, create a new container using the **exact image reference** without mounting over that target path. Do not rely on `docker image ls` alone to deduce image contents: read files inside a baseline container or inspect build layers in a safe environment.

### 9.3. Fixes by symptom

| Symptom | High-probability cause | Appropriate action |
|---|---|---|
| Entire `/app` directory from image vanished | Bind mount `.:/app` covers everything | Mount narrower paths or place dependencies outside obscured area. |
| Host source code not appearing properly | Wrong bind `source` or different context/host | Check resolved path and target Docker Engine. |
| Empty host directory created unexpectedly | Short syntax auto-created missing bind source | Switch to long syntax `create_host_path: false` and fix path. |
| New named volume already has image files | Default copy-up | Normal behavior; check volume source and seeded data. |
| `nocopy` named volume is empty | Image files not copied | Remove `nocopy` if seeding is desired, or populate in a separate step; check existing volumes. |
| Image upgraded yet web still sees old files | Named volume holds older version's contents | Plan volume update/migration; do not assume rebuilds overwrite volumes. |
| Files in tmpfs lost after restart | Tmpfs is non-persistent | Store only temporary data there; use named volume/bind for persistence. |
| `Permission denied` even though file is present | Incompatible UID/GID, mode, or `read_only` | Check permissions and mount mode; do not delete volumes or blindly run `chmod 777`. |
| Config file missing after mounting a large directory | Mount obscured image file | Narrow target or mount a specific config file. |
| Container `unhealthy` after adding a volume | Healthcheck binary/config obscured | Check healthcheck paths rather than just increasing retry timeouts. |
| Empty DB after changing data path | Mounted a new source/volume | Check old volume and back up before re-initializing or cleaning up. |

## 10. Safe mount design recommendations by need

| Need | Suitable choice | Why |
|---|---|---|
| Run application with exact built/tested contents | **Do not mount over** program code directories | Avoids diverging files from the release image. |
| Hot reload source during development | Bind-mount **the smallest needed source directory** | Keeps dependencies/artifacts installed in the image intact. |
| Override one config file from host | Bind **specific file** to matching file target, `read_only` | Avoids obscuring entire config/script directories. |
| Database or upload data to preserve | Named volume with stable mount path | Independent of container writable layer. |
| Seed default data from image once | Fresh named volume allowing copy-up | Starts with image defaults, then managed independently. |
| Empty volume for app to initialize itself | Named volume with `nocopy: true` | Skips copying sample image data. |
| Caches/temp files not needing persistence | Tmpfs at a directory **dedicated to temp data** | Does not obscure program code; clears after container lifecycle. |
| Sensitive secrets | Compose `secrets`/secret manager, restricted permissions | Avoids baking secrets into Dockerfiles or substituting tmpfs for secret management. |

### A dev layout that avoids obscuring dependencies

Suppose a Node.js app image already has `/app/node_modules` from `npm ci`. If application code resides in `/app/src`, you can configure:

```yaml
services:
  api:
    build: .
    working_dir: /app
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        bind:
          create_host_path: false
      - type: volume
        source: runtime_data
        target: /var/lib/api
      - type: tmpfs
        target: /tmp/api-cache
        tmpfs:
          size: 16777216

volumes:
  runtime_data: {}
```

Three paths serve distinct roles:

- `/app/src`: source needing hot reload is replaced from host.
- `/app/node_modules`: **not mounted over**, so packages from the image remain used.
- `/var/lib/api`: persistent data in a named volume.
- `/tmp/api-cache`: temporary data in tmpfs.

This configuration is a **design pattern**, requiring a real Dockerfile/Node.js app and matching directory permissions. `working_dir`, `user`, and `command` must still align. The snippet does not implement hot reload by itself; the app or dev tool must support file watching.

## 11. Data safety and limits of conclusions

### 11.1. Obscured data does not mean deleted data

A file obscured by a mount may still reside in the image. A file obscured by **another volume** may still reside in the old volume. Conversely, if you **delete a physical volume** or overwrite data inside a bind source, data can truly be lost.

Separate two questions:

1. Does the file still exist in the **old image/volume/source**?
2. Which **filesystem is the container currently looking at** at the path the application uses?

Only after answering both should you decide whether to fix mappings, copy files, or restore from backup.

### 11.2. Recreating containers is safer than detaching mounts at runtime

When removing an unwanted mount:

1. Edit `compose.yaml` to remove or narrow the wrong mapping.
2. Run `docker compose config --quiet` to validate the configuration.
3. Apply with `docker compose up -d`; if you need to force recreation to ensure the new mount layout takes effect, consider `--force-recreate` after evaluating data impact.
4. Inspect mounts and actual files in the new container.

For data living only in the old container's **writable layer**, recreating can lose that data. Before recreating important workloads, confirm needed data is already in a named volume/bind mount or backed up.

### 11.3. Never use `down -v` to "recover" image files

The command:

```bash
docker compose down -v
```

can delete the project's named volumes along with all data inside them. Even though creating a fresh volume may copy-up image files again, accumulated application data from the old volume may be **unrecoverable** without backups.

That is the wrong remedy for a bind mount obscuring source files. Check `source`, `target`, and app configuration first.

### 11.4. Securing bind mount sources

Bind mounts by default can allow container processes to write to the host filesystem. When mounting source code or config directories, consider `read_only: true` if the app does not need to modify them. Do not mount sensitive host directories like `/etc`, `/home`, or credential folders into untrusted containers.

Docker Engine security, user namespaces, file permissions, and secret managers are separate layers. A read-only mount limits writes, yet **does not stop the container from reading every accessible file** inside that mount.

## 12. Self-check exercises

### Question 1 — Nginx image file obscured?

An image contains `/usr/share/nginx/html/index.html`. Compose specifies:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./empty-site:/usr/share/nginx/html
```

`./empty-site` is empty. Will the container see the image's index file via this path? Are the image files deleted?

**Answer:** The container normally **will not see** the index file at the mounted path because the empty bind source obscures the directory. Image files **are not deleted**; create a container without that mount to observe the original contents.

### Question 2 — Why isn't a new named volume empty?

An image has `/opt/app/default.json`. A service mounts a **new, empty named volume** onto `/opt/app` without `nocopy`. Why can the container still see `default.json`?

**Answer:** Docker normally performs **copy-up** of pre-existing data at the image's mount point into the empty volume. Afterward, the file is read from the volume—not via a merge of two filesystems. A pre-populated volume will obscure image files.

### Question 3 — Effect of nocopy?

Declaration:

```yaml
volumes:
  - type: volume
    source: cache_data
    target: /opt/app
    volume:
      nocopy: true
```

With a fresh/empty `cache_data` volume, does the app receive the image's default files at `/opt/app`?

**Answer:** No. `nocopy: true` prevents copying image files, so the app sees an empty volume at the target. The volume remains persistent if the app writes data into it.

### Question 4 — Does tmpfs lose files?

You run a container with tmpfs at `/tmp/work`, create `/tmp/work/output.json`, and stop the container. Will the next run see the old file?

**Answer:** You should not expect to see it. Tmpfs is a temporary filesystem whose data does not persist after the mount is unmounted/container stops.

### Question 5 — Fixing missing Node.js modules

A Dockerfile runs `npm ci` in `/app`. Compose uses `.:/app`; the host lacks `node_modules`. The app reports `Cannot find module`. Suggest a fix **without deleting the image**.

**Answer:** Narrow the bind mount to the editable source folder (e.g., `./src:/app/src`), keeping `/app/node_modules` from the image. Or design a separate mount for dependencies with an appropriate build/init workflow.

### Question 6 — Does `read_only` reveal image files?

If you change `./site:/usr/share/nginx/html` to `./site:/usr/share/nginx/html:ro`, do the image's HTML files reappear?

**Answer:** No. `:ro` only changes write permissions on the mount; it does not alter how mounts obscure image contents.

### Question 7 — Which command pattern helps verify?

You know the image contains a file, yet runtime cannot find it. Which should you prioritize: `docker compose down -v` or checking `docker inspect <container-id> --format '{{json .Mounts}}'` and running a baseline container?

**Answer:** Inspect mount metadata and compare against a baseline container. `down -v` can destroy data without addressing the root cause.

### Question 8 — Config file obscured inside a broad directory

An image contains `/app/config/default.yaml` and `/app/bin/server`. Compose mounts `./config:/app` solely to replace config. Why might `/app/bin/server` vanish?

**Answer:** The bind mount targets **all of `/app`**, obscuring every file inside `/app` from the image. Mount `./config` onto `/app/config` or mount only the specific file after verifying the app structure.

---

## 13. References

- [Docker Docs — Bind mounts and obscured files](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Volumes: mounting over existing data and copy-up](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Tmpfs mounts and temporary data](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Docs — Compose container specification: volumes long syntax](https://docs.docker.com/reference/compose-file/container-spec/#volumes)
- [Docker Docs — Compose top-level volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Docker storage overview](https://docs.docker.com/engine/storage/)

**Remember:** **mounting does not delete image files, yet it obscures image files at the runtime path**. Bind mounts expose host contents; tmpfs exposes a temporary filesystem; named volumes expose volume contents with a **copy-up exception for empty volumes** unless `nocopy` is enabled. When files appear "missing," inspect a baseline image container, mount `Type/Source/Destination`, and data sources before changing Compose. Narrowing mounts, choosing exact paths, and protecting named volumes keep Docker Compose stacks reproducible without risking critical data.
