# Understanding Relative Paths, Absolute Paths, and Base Directories for Path Resolution

> **Chapter:** Bind mounts and tmpfs  
> **Module:** DEVOPS_DOCKER_COMPOSE — Declaring and operating multi-container Docker Compose stacks including services, networks, volumes, environment variables, and healthchecks; organizing reproducible development and integration testing environments.

In Docker Compose, `./src:/app` looks straightforward: share source code with the container. But **which directory is `./src` resolved from** when you run commands from somewhere else? If you use `-f compose.yaml -f overrides/dev.yaml`, is `./src` inside `dev.yaml` resolved from `overrides/`? Is `data:/var/lib/data` the same kind of bind mount as `./data:/var/lib/data`? And for `tmpfs`, where is the "source path"?

These questions determine whether the container actually reads the intended configuration, artifacts, source code, or persistent data. A misresolved path can lead to **mounting the wrong directory**, unintentionally creating an empty folder, obscuring files in the image, `permission denied` errors, or worse, granting read/write access to a host directory containing secrets.

This lesson focuses on **path resolution** for bind mounts and tmpfs in Docker Compose, clearly separating **CLI, Compose file, host/daemon, and container contexts**. It includes multi-file `-f` examples, verification with `docker compose config` and `docker inspect`, and an Alpine hands-on lab without sensitive data.

## 1. Objectives and prerequisites

After this lesson, you will be able to:

1. Identify which path is a **host source**, which is a **container target**, and which is a **logical volume name**.
2. Explain how Compose resolves **relative** bind mount sources when using one file or multiple `-f` files.
3. Understand the impact of the working directory (PWD), `--project-directory`, the first Compose file, and absolute paths.
4. Write mounts using short/long syntax and actively prevent auto-creating host directories on path typos.
5. Distinguish a tmpfs target from a bind source; understand that tmpfs has no host source path and does not retain data across the container lifecycle.
6. Verify actual source/target on Docker Engine and evaluate constraints on Docker Desktop, WSL, Windows containers, or remote daemons.
7. Apply path-selection principles across API, database, worker, CI, and local development stacks without mounting the wrong data.

**Prerequisites:** Docker Compose V2 and Docker Engine/Docker Desktop. Configuration inspection commands can run before creating containers; `up`/`exec` exercises require a running daemon:

```bash
docker compose version
docker version
```

Examples use the Linux container `alpine:3.20`; the first run may need to pull the image. Create a **separate** lab directory and do not point paths at production data.

## 2. Four different path reference frames

To understand a mount configuration, do not lump all paths together under a vague concept of "the current directory."

```text
Terminal / CI shell
  PWD: /work/repo
        |
        +-- Invoke: docker compose -f deploy/compose.yaml up
        |
        v
Compose file (first / base file)
  /work/repo/deploy/compose.yaml
  Default base directory for relative bind sources:
  /work/repo/deploy
        |
        +-- source: ./assets
        |       -> /work/repo/deploy/assets
        |
        v
Docker Engine / host file sharing
  Resolved bind mount source, must be accessible by the daemon
        |
        v
Container
  target: /opt/app/assets
  -> ABSOLUTE path inside the container

tmpfs:
  target: /run/temporary
  -> No host source path to resolve
```

| Concept | Example | What does it control? |
|---|---|---|
| **PWD** | `/work/repo` | Where the shell is located; affects finding `-f` files and CLI paths like `--env-file` |
| **Compose base directory** | `/work/repo/deploy` | Base for resolving relative paths inside the Compose configuration when using files |
| **Bind source** | `./assets` or `/srv/app/assets` | Source file/directory on the host/daemon side that Docker will mount |
| **Mount target** | `/opt/app/assets` | Location **inside the container**, not relative to PWD or `WORKDIR` |
| **Named volume source** | `db_data` | Logical Docker volume resource name, **not a relative host path** |
| **Tmpfs target** | `/run/temporary` | Temporary mount destination in the container; **has no bind source** |

A single service can use multiple mount types at once: a bind mount for live-reload source code, a named volume for PostgreSQL, and tmpfs for temporary files. Path resolution rules differ by type, so identify the mount type **before** computing paths.

## 3. How Compose distinguishes bind sources from named volumes

### 3.1. Short syntax: the `./` prefix matters

Suppose `compose.yaml` resides in `/work/project`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./data:/data
      - ../shared:/shared:ro
      - /srv/assets:/assets:ro
      - app_data:/state

volumes:
  app_data: {}
```

| Short syntax entry | Mount type | How source is interpreted |
|---|---|---|
| `./data:/data` | **Bind** | `/work/project/data` |
| `../shared:/shared:ro` | **Bind** | `/work/shared` |
| `/srv/assets:/assets:ro` | **Bind** | Absolute path on the Linux/daemon host |
| `app_data:/state` | **Named volume** | Logical Compose project volume `app_data` |
| `/cache` (target only) | **Anonymous volume** | Docker creates a volume with no logical source name in Compose |

In short syntax, **relative** host paths should start with `.` or `..`, such as `./data` or `../shared`, to distinguish them clearly from named volumes. Writing `data:/data` normally means mounting a **volume named `data`**, not the `./data` directory in the repository.

**Write your intent explicitly** instead of relying on Docker to "guess":

```yaml
# Bind: source on the host
volumes:
  - ./data:/data
```

Versus:

```yaml
# Named volume: source managed by Docker
volumes:
  - data:/data
```

The second snippet is only valid as a complete Compose example when the named volume `data` is declared under top-level `volumes` or configured per the schema.

### 3.2. `:ro` does not alter source resolution

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./config:/etc/api:ro
```

`:ro` makes the mount read-only inside the container, but it **does not** cause `./config` to be resolved from `/etc/api` or from the image's `WORKDIR`. The source remains a host path relative to the Compose base directory, and the target remains an absolute path inside the container.

`:ro` also does not stop other users/processes on the host from editing the source files. It only restricts writing **through that mount** from the container according to filesystem rules.

### 3.3. Long syntax removes ambiguity

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/api
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: api_data
        target: /var/lib/api

volumes:
  api_data: {}
```

- `type: bind` clarifies that the source is a **host file/directory**.
- `source: ./config` is still resolved against the Compose base directory; long syntax **does not** make a relative source relative to the target.
- `target: /etc/api` is the location inside the container.
- `create_host_path: false` catches nonexistent host sources instead of silently creating a directory on a typo.
- `type: volume` and `source: api_data` reference a Docker volume, not a host path.

Long syntax is especially valuable in internal docs and CI because reviewers do not have to infer the mount type from colons.

## 4. Single Compose file: where are relative paths resolved from?

### 4.1. The Compose file's parent directory as the default base

Example:

```text
/home/dev/catalog/
  source/
  deploy/
    compose.yaml
    config/
      app.yaml
```

Contents of `deploy/compose.yaml`:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./config:/etc/api:ro
      - ../source:/opt/app/source
```

If you run from `/home/dev/catalog`:

```bash
docker compose -f deploy/compose.yaml config
```

the two bind sources resolve to:

```text
./config  -> /home/dev/catalog/deploy/config
../source -> /home/dev/catalog/source
```

**Not**:

```text
./config -> /home/dev/catalog/config
```

because PWD in the example is `/home/dev/catalog`, whereas the Compose file's base path is `/home/dev/catalog/deploy`.

### 4.2. Changing where you run the command does not necessarily change bind sources

If you switch your terminal to `deploy/`:

```bash
cd deploy
docker compose -f compose.yaml config
```

the sources still resolve to `deploy/config` and `catalog/source`. With a fixed Compose file location, changing PWD and adjusting `-f` accordingly **does not automatically shift bind mounts to the new directory**.

PWD **still matters** because:

- Relative paths passed to `-f` must locate the intended Compose file.
- Relative paths after CLI `--env-file` are resolved from the working directory at invocation time.
- Default Compose file discovery, `.env` discovery, and project directory lookup can depend on where the command is invoked and which flags are used.

Do not conflate these rules: **CLI paths** and **paths inside the Compose model** do not always share the same root.

### 4.3. When `-f` is omitted

If you run `docker compose up` in a directory containing `compose.yaml`, Compose finds the configuration file via default discovery. If run elsewhere, it may search parent directories or look up a path specified via `COMPOSE_FILE` depending on context.

To avoid running the wrong stack and mounting unintended host paths, operational scripts should explicitly specify Compose files with `-f` or fix the expected working directory. Before `up`, re-verify with `docker compose config`.

## 5. Multiple `-f` files: the first file sets the resolution base

A project often separates common configuration and overrides:

```text
project/
  compose.yaml
  host-data/
  overrides/
    dev.yaml
```

`project/compose.yaml`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

`project/overrides/dev.yaml`:

```yaml
services:
  app:
    volumes:
      - ./host-data:/mnt/host
```

Running from `project/`:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml config
```

`./host-data` in `overrides/dev.yaml` is resolved relative to **the parent directory of the first Compose file** (`project/compose.yaml`), because merged files share a single base path. The result is:

```text
project/host-data
```

**Not:**

```text
project/overrides/host-data
```

### 5.1. Why does Compose choose a single base path?

Override files are designed to compose/modify a Compose model. When the same service has configuration across multiple files, Docker Compose merges them into one unified model. To prevent the same expression `./data` from having two different meanings depending on which file declared it, Compose uses **the base path of the first file in the `-f` list** under standard file-merging rules.

This is a common source of bugs when an engineer puts `./config` in `overrides/dev.yaml` and creates `overrides/config`, while Compose actually mounts `project/config`.

### 5.2. Changing `-f` order can change the meaning

```bash
# Intended:
docker compose -f compose.yaml -f overrides/dev.yaml config
```

Do not casually flip it to `-f overrides/dev.yaml -f compose.yaml`. The first file serves both as the **path resolution base** and participates in the merge order; reordering can yield a final model different from the intended design.

For environment-organized override files, keep a stable base file and consistent `-f` ordering across local machines and CI.

### 5.3. `--project-directory`: changing the base directory when needed

Docker Compose supports the `--project-directory` CLI flag to specify a project directory instead of the default (typically the directory of the first Compose file). This option can also affect how relative paths inside the configuration are resolved.

Syntax example, assuming actual paths exist:

```bash
docker compose \
  --project-directory /absolute/path/to/project \
  -f /absolute/path/to/project/compose.yaml \
  config
```

When setting `--project-directory`, treat it as **an intentional change of base path**, not merely a way to rename the project. Always run `config` to confirm that all bind sources, build contexts, config files, and volume paths resolve to the expected directories.

Special Compose inputs like `-f -` (reading the Compose file from standard input) use PWD as the base. Do not rely on a shell pipeline or running from an arbitrary directory while assuming paths still resolve as if read from disk.

## 6. Absolute paths: explicit, yet less portable

### 6.1. Absolute paths on Linux

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: /srv/myapp/artifacts
        target: /artifacts
        bind:
          create_host_path: false
```

`source: /srv/myapp/artifacts` **does not need to be joined with the Compose file's directory**. However, it only works if that path exists and Docker daemon can use it. If laptops, CI runners, and production hosts do not share the same directory layout, the configuration becomes hard to reuse.

An absolute host path should be used when the deployment environment standardizes mount directories, such as a dedicated build machine with a separate artifact partition. Do not default to personal absolute paths like `/home/alice/project` in shared documentation.

### 6.2. Windows and Docker Desktop

On Windows, absolute paths can look like `C:\work\project\data`; `:` and `\` characters make short syntax hard to read or subject to varying interpretation across shells, YAML, and runtimes. When Compose handles Windows host paths, prefer long syntax and explicit quoting:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: 'C:\work\project\data'
        target: /data
```

This is a **Windows-host-specific example**, not a valid path to copy verbatim onto a native Linux Engine. Docker Desktop running Linux containers maps paths from Windows/macOS into a Linux VM; the path seen by the Docker daemon may differ from the host representation. Verify with `docker compose config` and actual mounts.

In Windows PowerShell, use path formats supported by your Compose/Docker Desktop version. When working in WSL, stay consistent between Linux paths inside the distro (`/home/...`) and Windows paths (`C:\...`); avoid mixing them arbitrarily, as doing so can cause wrong mounts or degrade performance.

### 6.3. Remote Docker context: the CLI machine is not necessarily the source machine

Bind mounts are executed by the **Docker daemon**. With a remote Docker Engine, the mount's host path must make sense **on the daemon side** (or be backed by the environment's file distribution setup), rather than existing only on the laptop running the CLI.

For example, you run Docker CLI on your laptop while selecting a Docker context pointing to server `build-01`. `/home/me/workspace` on your laptop **does not automatically appear** on the server. A bind source valid only on your laptop's filesystem will fail or mount a different path on the server.

The Compose Specification restricts **relative host paths** to deployments on a **local container runtime**; non-local deployments may reject relative host paths. When using a remote daemon, prefer storage/volume backends or a controlled mechanism to deliver artifacts to the actual host.

## 7. Target paths are always interpreted inside the container

Example:

```yaml
services:
  api:
    image: alpine:3.20
    working_dir: /app
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/myapp
```

`working_dir: /app` **does not** cause `target: /etc/myapp` to be resolved from `/app`. The target is an absolute path inside the container. Similarly:

- `WORKDIR /app` in a Dockerfile does not determine the base of host bind sources.
- `pwd` inside a shell opened with `docker compose exec` is the process working directory, not the mount source location.
- Source and target can have completely different names; directory names do not need to match.

**Wrong mental model:** "I'm inside `/app` in the container, so `./data:/data` takes its source from `/app/data`." The `./data` source is resolved by Compose on the host side, **not** through the container filesystem.

### 7.1. Mounts can obscure files already present in the image

If an image has `/app/config.yaml` and you bind-mount an empty host directory onto `/app`, the image file is **obscured** at the mount point. The image file is not deleted; you are seeing a mounted-over filesystem.

Another real-world mistake is mounting `./source:/app` when the image has dependencies in `/app/node_modules`: the bind mount can obscure those dependencies, causing the app to report missing packages. Choose a precise target or place dependencies/caches in a separate location or mount.

### 7.2. Is the source a file or a directory?

When mounting a **file** like `./config/app.yaml` onto `/etc/app/app.yaml`, the source must actually exist and be a file. When mounting a **directory** `./config` onto `/etc/app`, the source must be a directory. Do not create an empty host directory and mount it onto a path where the container **expects a file**.

With a mistyped bind source, Compose short syntax may create a new directory for legacy compatibility; when the target expects a file, the result can be `not a directory` or an unexpected mount. Long syntax with `create_host_path: false` catches this early.

## 8. Tmpfs: container target only, no host source

Tmpfs is completely different from a bind mount.

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
    tmpfs:
      - /run/work
```

`/run/work` here is the **mount path inside the container**. There is no source file or directory on the host such as `./run/work` or `/srv/run/work` for Compose to resolve. Thus, asking "where does `tmpfs` resolve its relative source from?" does not apply.

### 8.1. Using long syntax for tmpfs

Compose volume mount long syntax can also describe tmpfs:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: tmpfs
        target: /run/work
        tmpfs:
          size: 16777216
```

This example sets a size limit of about 16 MiB. Depending on version/platform, parameter support and actual limit enforcement should be verified against the running Docker daemon.

**Clear distinction:**

| Field | Bind mount | Tmpfs |
|---|---|---|
| `source` | Yes, a host/daemon path | **No** |
| `target` | Yes, a container path | Yes, a container path |
| Must `./` resolve relative to Compose base? | **Yes**, if source is relative | **No**, because there is no source |
| Data after container stop/recreate | Depends on host data, usually remains | **Gone** |
| Common use cases | Source code, config, artifacts, host files | Temporary files, scratch, non-persistent data |

### 8.2. Tmpfs is not a named volume and does not guarantee secrecy

Tmpfs normally resides in the memory/kernel of the Linux container runtime, not in image layers or named volumes. It lives only for the duration of the mount; when the container stops or is deleted, tmpfs data does not remain to be reattached like a named volume.

However, tmpfs **does not automatically make an application an unconditionally secure environment**: data can be paged to swap depending on host settings, programs can log/print contents, authorized processes can read files, and containers may have other permissions/mounts. For secrets, prefer Compose secrets or approved secret stores; tmpfs is an option for temporary data, not a replacement for credential management.

On Windows containers and specialized Docker environments, tmpfs may not be supported the same way as on Linux. Check the daemon/container OS before using it.

## 9. `.env` files, `--env-file`, and path interpolation

Compose can interpolate variables into `source` values:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: "${HOST_DATA_DIR:-./host-data}"
        target: /data
        bind:
          create_host_path: false
```

There are **two distinct steps** here:

1. Compose interpolates `${HOST_DATA_DIR:-./host-data}` from the shell/`.env`/`--env-file`, or uses the `./host-data` fallback.
2. If the result is a **relative** source, Compose resolves it against **the base directory of the Compose configuration**, not by default relative to where the `.env` file lives.

Suppose `env/dev.env` contains:

```dotenv
HOST_DATA_DIR=./data-dev
```

Run:

```bash
docker compose --env-file ./env/dev.env config
```

`./data-dev` is a **value passed into the configuration**, not an instruction meaning "take the `data-dev` directory next to `env/dev.env`." If it remains relative after interpolation, the resolution base still follows the Compose model.

**Distinguish:** The path **to the `--env-file`** is resolved relative to PWD when calling the CLI; meanwhile, **a relative bind source value inside that file**, once interpolated into Compose, follows Compose's base path. These are two different paths.

To avoid confusion in CI:

- Use explicit paths, or absolute paths if the runner/daemon has a fixed layout.
- Keep `-f` order and `--project-directory` consistent.
- Do not use `~` as a home shortcut in Compose assuming the shell will always expand it; provide an actual verified path instead.
- Do not put sensitive data into variables printed by `docker compose config` or logs; mounting a host path containing secrets can expose an entire directory tree.

## 10. Source existence, symlinks, and access permissions

### 10.1. Avoid auto-creating host directories

Short syntax such as:

```yaml
volumes:
  - ./data:/data
```

can create the `./data` host directory if it does not exist, for legacy compatibility. This is convenient for demos, yet dangerous if you **mistype the source**. A service might start with an empty directory and the app might think data was lost.

For paths that must exist beforehand, prefer:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false
```

When `./config` is missing, Compose/daemon reports an error instead of silently creating an empty directory. Create and verify the intended source **before** running `up`.

### 10.2. Path traversal and symlinks

`../` is valid syntax to reference a parent directory, but a path like `../../../../` can widen the mount scope beyond the repository. Additionally, a bind source may traverse a **symbolic link** on the host. If the symlink or directory target changes, Docker may mount a location other than what a reviewer initially expected.

Review **normalized paths and where they point**. In multi-user environments, do not mount high-level directories like `/`, all of `/home`, or directories containing SSH keys/secrets unless genuinely required. Control Docker daemon privileges because users allowed to create broad bind mounts can access very sensitive host data.

### 10.3. UID/GID, read-only, and host file sharing

A bind mount with the right path can still fail with `permission denied` if the container process runs under a UID/GID lacking read/write permissions on the source. On native Linux, UID/GID and permission bits matter directly; on Docker Desktop there is an additional file-sharing layer and macOS/Windows permission policies.

Do not use `chmod -R 777` or run entire containers as root by default. Identify:

1. The actual user of the process inside the container.
2. Owner/permissions of the source file or directory.
3. Whether the mount has `read_only`.
4. The Docker context and daemon file access permissions.

## 11. Reproducible lab: verifying paths across two Compose files

This lab is designed specifically to test **Compose's base directory**, while comparing bind sources, named volumes, and tmpfs. It uses harmless text values with no database or secrets required.

### 11.1. Create the directory structure

Create a separate directory `compose-path-lab`:

```text
compose-path-lab/
  compose.yaml
  config/
    message.txt
  host-data/
  override-data/
  overrides/
    dev.yaml
```

In Bash:

```bash
mkdir -p compose-path-lab/config \
         compose-path-lab/host-data \
         compose-path-lab/override-data \
         compose-path-lab/overrides
cd compose-path-lab
printf 'Hello from root config\n' > config/message.txt
```

In PowerShell, create the equivalent directories with `New-Item -ItemType Directory -Force`, change into `compose-path-lab`, and create `config/message.txt` containing `Hello from root config`. Do not create a file under `overrides/config` because the lab intentionally verifies the first Compose file's base root.

### 11.2. Create the base file `compose.yaml`

```yaml
name: compose-path-lab

services:
  inspector:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./host-data
        target: /mnt/host
        bind:
          create_host_path: false
      - type: bind
        source: ./config/message.txt
        target: /mnt/message.txt
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: lab_data
        target: /mnt/volume
      - type: tmpfs
        target: /mnt/scratch
        tmpfs:
          size: 16777216

volumes:
  lab_data: {}
```

**Explanation:**

- `./host-data` and `./config/message.txt` resolve from the directory containing `compose.yaml`.
- `/mnt/host` and `/mnt/message.txt` are **container targets**, unrelated to host PWD.
- `lab_data` is a named volume, not a `compose-path-lab/lab_data` directory.
- `/mnt/scratch` is a tmpfs target, **with no host source path**.
- `create_host_path: false` causes the lab to fail fast if you forgot to create a source.

The lab assumes Linux containers supporting tmpfs. If your platform does not support it, omit just the `type: tmpfs` block to continue verifying bind sources and base paths.

### 11.3. Create the override `overrides/dev.yaml`

```yaml
services:
  inspector:
    environment:
      LAB_MODE: "from-override"
    volumes:
      - type: bind
        source: ./override-data
        target: /mnt/override
        bind:
          create_host_path: false
```

**Core point:** `source: ./override-data` in `overrides/dev.yaml` points to **`compose-path-lab/override-data`**, **not** `compose-path-lab/overrides/override-data`, because the base file `compose.yaml` is listed first in `-f`.

### 11.4. Inspect configuration before creating containers

From `compose-path-lab`:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml config --quiet
docker compose -f compose.yaml -f overrides/dev.yaml config
```

Observe the bind `source` values in the `config` output; in standard Docker Compose V2, these paths are resolved into absolute paths relative to the base path. You should see corresponding sources:

```text
<ABS>/compose-path-lab/host-data
<ABS>/compose-path-lab/config/message.txt
<ABS>/compose-path-lab/override-data
```

This is a **path example**, not the exact raw `config` output. In the normalized config, `volume` has `source: lab_data` and `tmpfs` only has `target: /mnt/scratch`.

To inspect the model **without automatic path resolution**, Compose versions that support it offer:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml config --no-path-resolution
```

If your version does not support that option, run `docker compose config --help` to check available flags; do not assume this flag exists in every Compose version.

### 11.5. Start and inspect inside the container

```bash
docker compose -f compose.yaml -f overrides/dev.yaml up -d inspector
docker compose -f compose.yaml -f overrides/dev.yaml ps
docker compose -f compose.yaml -f overrides/dev.yaml exec -T inspector sh -c '
  echo "File from bind:"
  cat /mnt/message.txt
  echo "Mount destinations:"
  for path in /mnt/host /mnt/override /mnt/volume /mnt/scratch; do
    test -d "$path" && echo "$path: present"
  done
'
```

Expected:

- `cat /mnt/message.txt` prints `Hello from root config` because the source file is `config/message.txt` in the base directory.
- `/mnt/host`, `/mnt/override`, `/mnt/volume`, and `/mnt/scratch` are all present.
- `docker compose ... exec -T inspector printenv LAB_MODE` returns `from-override`, proving the override file was merged into the model.

### 11.6. Test writing to the bind mount vs. tmpfs

```bash
docker compose -f compose.yaml -f overrides/dev.yaml exec -T inspector sh -c '
  echo "from container" > /mnt/override/from-container.txt
  echo "temporary" > /mnt/scratch/temporary.txt
  echo "named" > /mnt/volume/persistent.txt
'
```

Then inspect `override-data/from-container.txt` from the host. That file exists in the **project root** directory rather than inside `overrides/`. You will not find tmpfs contents in a corresponding host source directory, because tmpfs has no bind source.

Test recreate:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml up -d --force-recreate inspector
docker compose -f compose.yaml -f overrides/dev.yaml exec -T inspector sh -c '
  test -f /mnt/override/from-container.txt && echo "bind: persisted"
  test -f /mnt/volume/persistent.txt && echo "volume: persisted"
  test ! -e /mnt/scratch/temporary.txt && echo "tmpfs: cleared"
'
```

All three expected messages appear. **Recreate** clears tmpfs again; the bind mount and named volume retain data stored outside the container's writable layer.

### 11.7. Inspect actual mounts with Docker inspect

```bash
docker compose -f compose.yaml -f overrides/dev.yaml ps -q inspector
```

Take the returned ID to replace `CONTAINER_ID` below:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

In `.Mounts`, focus on:

| Attribute | Meaning |
|---|---|
| `Type` | `bind`, `volume`, or `tmpfs` |
| `Source` | Source path mounted by the daemon (for bind); volumes have Docker-managed sources |
| `Destination` | Target path inside the container |
| `Name` | Docker volume name (if `Type=volume`) |
| `RW` | Whether the mount is writable |

Do not use a Docker volume's internal mountpoint to edit data directly on the host while a container is running; inspect this information primarily for diagnostics.

### 11.8. Run from another directory while keeping the same base

Move into `compose-path-lab/overrides` and inspect:

```bash
cd overrides
docker compose -f ../compose.yaml -f dev.yaml config
```

Because the **first** file is still `../compose.yaml` at the root of `compose-path-lab`, `./override-data` in `dev.yaml` still resolves to `compose-path-lab/override-data`, even though PWD is now `compose-path-lab/overrides`.

After testing, return to the root directory to clean up:

```bash
cd ..
docker compose -f compose.yaml -f overrides/dev.yaml down
```

`down` by default removes project containers/networks, but **does not automatically delete the named volume** `lab_data` or `override-data/from-container.txt` on the host. Only delete lab data when you are sure it is not needed; do not default to adding `-v` during cleanup on systems with important data.

## 12. Common path resolution errors

| Symptom | Possible cause | How to check/fix |
|---|---|---|
| Empty host directories appear unexpectedly | Short syntax auto-created source on a mistyped path | Check `docker compose config`; use `create_host_path: false` |
| `./data` resolved from a different directory than expected | Confused PWD with Compose base or first `-f` file | Check `-f` order and `source` paths in `config` |
| Override file in `overrides/` cannot find `./config` | Override sources resolve from the **first file's** base | Create the directory at the right base or update `source` relative to base |
| Container cannot see config file despite it existing on host | Wrong bind source, source is a directory instead of file, or mount obscures image | Inspect `.Mounts` and source file/directory type |
| `not a directory` or `is a directory` | Mounting a file onto a directory or vice versa; path auto-created | Check actual `source`; use long syntax without auto-create |
| `data:/data` creates a new volume instead of sharing `./data` | `data` is interpreted as a **named volume** | Change to `./data:/data` or `type: bind` |
| `permission denied` | UID/GID, host sharing policy, read-only | Check source permissions, process user, and `RW` |
| Absolute bind source works locally but fails in CI | Runner/daemon uses a different filesystem layout | Standardize workspace/paths or use appropriate volumes/artifacts |
| Remote Docker context cannot see local files | Path must make sense to the remote daemon | Do not assume bind mounts from a laptop; use proper data distribution |
| Windows paths with `:` parse weirdly | Short syntax collides with drive letters or shell/YAML quoting | Use long syntax; verify Desktop path mapping |
| Tmpfs is empty after restart/recreate | Expected behavior of tmpfs | Do not use tmpfs for data requiring persistence |
| Container has files that host does not see | Files live in writable layer, named volume, or tmpfs, not bind | Check `docker inspect .Mounts` and actual write path |
| `docker compose config` shows right source yet app still cannot read | Permission error, wrong target path, or app uses a different target | Verify the exact path the app reads, mounts, and logs |

### 12.1. Reusable troubleshooting sequence

```text
File not appearing in the expected place?
  |
  +-- Is a mount covering the file path in the container?
  |       |
  |       +-- No --> file belongs to image/writable layer
  |       |
  |       +-- Yes --> Type?
  |                    |
  |                    +-- bind: check resolved Source path
  |                    +-- volume: check Name, do not confuse with host dir
  |                    +-- tmpfs: no host source, temporary data
  |
  +-- Is Bind Source accurate?
  |       |
  |       +-- Compare against first -f file / --project-directory
  |       +-- Verify path exists, file vs directory, symlinks
  |
  +-- Mount is right but app still fails?
          |
          +-- Verify Target, user/UID/GID, read_only, file contents
```

## 13. Choosing paths by scenario

| Scenario | Typically suitable configuration | Avoid |
|---|---|---|
| Local dev, edit source and see immediately in container | Relative bind source like `./src:/app/src` | Writing `src:/app/src` and accidentally creating a named volume |
| CI with fixed workspace | Clear Compose base, stable `-f` order, resolved & verified bind sources | Assuming scripts run with the same PWD as a laptop |
| Read-only configuration for a service | Long bind mount with `read_only: true` and `create_host_path: false` | Mounting entire repo/secrets or letting Docker auto-create empty sources |
| Database needing persistent data across recreates | Named volume at the DB engine's **exact data directory** | Storing DB in writable layer or tmpfs |
| Cache/build artifacts to retrieve on host | Explicit output directory bind mount | Hardcoding one person's home path in a shared repo |
| Temporary files not needing persistence | Tmpfs (supported Linux containers) or suitable temp storage | Treating `/run/tmp` as a host source when using tmpfs |
| Sharing data across multiple services | Named volume or intentionally managed bind mount | Letting multiple writers edit one DB file without locking |
| Deploying via remote Docker context | Storage backend/volume suited to remote daemon; daemon-side absolute path if needed | Expecting laptop sources to exist automatically on the server |
| Windows/macOS Docker Desktop | Verify file sharing and host path mapping; use long syntax for complex paths | Copying Linux absolute paths and treating them as equivalent |

For a multi-container development stack, you can choose bind mounts for API source, a named volume for PostgreSQL, tmpfs for worker scratch space, and the default network for inter-service communication. **Healthchecks** and `depends_on` handle relative service readiness, while mount paths determine **where files are actually read from and written to**.

## 14. Pre-run checklist for a mount configuration

- [ ] I have identified the **first Compose file**, the `-f` order, and any `--project-directory` value.
- [ ] I know relative bind sources resolve from the **Compose base path**, not from the override file's directory.
- [ ] I distinguish CLI invocation PWD from the Compose file directory and the `--env-file` directory.
- [ ] I write `./data` or `../shared` when intending a relative bind source, avoiding confusion with named volume `data`.
- [ ] I use long syntax `type: bind` when clarity is needed or with complex Windows paths.
- [ ] I know bind **source** resides on the host/daemon while **target** is always inside the container.
- [ ] I do not calculate targets relative to Dockerfile `WORKDIR` or a process's current directory.
- [ ] Tmpfs has only a container target and needs/has no host source.
- [ ] I checked that the source **exists**, has the right file/directory type, and does not traverse suspicious symlinks.
- [ ] I considered `bind.create_host_path: false` to prevent auto-creating directories on typos.
- [ ] I checked read-only, UID/GID, and host file-sharing policies before granting write access.
- [ ] I ran `docker compose config --quiet`, inspected resolved source paths, and checked `docker inspect .Mounts` when running.
- [ ] I do not mount host directories containing secrets too broadly and do not elevate container privileges to mask mount errors.
- [ ] I verified where the Docker context/daemon runs; I do not assume a remote daemon can access laptop paths.
- [ ] For critical data, I prefer appropriate named volumes/storage with separate backup/restore plans.

**Self-check questions**

1. If `compose.yaml` is in `/work/repo/deploy`, you stand in `/work/repo` and run `docker compose -f deploy/compose.yaml config`, where does `./config` in a bind source point?
2. What is the difference between `./data:/data`, `data:/data`, and `/cache` in short syntax?
3. Why does a `./override-data` source written in `overrides/dev.yaml` still resolve from `compose.yaml`'s directory when `compose.yaml` appears first in `-f`?
4. What does `--project-directory` change that you need to re-verify across bind mounts?
5. Does `WORKDIR /app` in a Dockerfile cause `target: /etc/app` to resolve from `/app`?
6. A mistyped file source turns into an empty directory after `up`. Which option can catch this error early?
7. Why does `tmpfs: ["/run/work"]` have no concept of a "host source `./run/work`"?
8. Why might an absolute path `/srv/data` work on a local Linux Engine yet fail with a remote Docker context?
9. When a source comes from `${HOST_DATA_DIR}` in an `--env-file`, is the resolution root **after interpolation** necessarily the directory containing that env file?
10. Why is a named volume better suited than tmpfs for retaining a database after a service recreate?

## Official references

- [Docker Compose — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Compose — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose — Merge configuration files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Compose CLI — docker compose and --project-directory](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Compose Specification — Service volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose Specification — Service tmpfs](https://docs.docker.com/reference/compose-file/services/#tmpfs)
- [Docker Engine — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker CLI — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

**Remember:** For **bind mounts**, relative sources resolve from the **Compose configuration's base directory** (usually the directory of the first `-f` file), not simply from PWD or an override file's directory. Absolute sources specify a path on the host/daemon side; **targets are always paths inside the container**. For **tmpfs**, there is only a target, with no host source to resolve at all. Always inspect the resolved model with `docker compose config` and actual mounts with `docker inspect` before trusting that a container reads from or writes to the right place.
