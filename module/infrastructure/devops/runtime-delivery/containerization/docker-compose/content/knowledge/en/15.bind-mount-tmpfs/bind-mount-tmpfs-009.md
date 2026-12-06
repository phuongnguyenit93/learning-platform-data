# Identifying Risks of Auto-Creating Wrong Host Directories or Unintended Data Writes

## 1. A path typo can alter the host machine's filesystem

Suppose an application needs to read configuration file `./config/app.conf` from the host machine. You declare Docker Compose as follows:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - ./config/app.confg:/etc/app/app.conf
```

Here `app.confg` is a typo for `app.conf`. With **short-syntax bind mounts**, Docker Compose keeps legacy compatibility: if the source path on the host does not exist yet, the tool may **automatically create a directory** at that exact path. As a result, a **directory named `app.confg`** appears on the host even though the operator meant to mount a file. When Docker tries to mount that directory onto a file path inside the container, it can fail with *not a directory / are you trying to mount a directory onto a file?*.

Even when the container does start in other scenarios, bind mounts by default allow **two-way read-write access**. Processes inside the container can create, edit, or delete files anywhere inside the shared host directory. One mistyped command, overly broad process privileges, or wrong path can cause unintended data writes **on the real host machine**.

The lesson **"Identifying Risks of Auto-Creating Wrong Host Directories or Unintended Data Writes"** belongs to the **Bind mounts and tmpfs** chapter of the **DEVOPS_DOCKER_COMPOSE** module. It focuses on identifying and preventing two categories of incidents:

1. **Wrong mount source:** path typos, missing files, relative paths pointing to the wrong folder, auto-creating host directories, mounting a file as a directory, or obscuring existing image files.
2. **Wrong write scope:** read-write mounts when read-only suffices, sharing too many host directories, container processes writing unintended files, or confusing temporary storage with persistent data.

After this lesson, you will know when to choose bind mounts vs. tmpfs, declare `bind.create_host_path: false` when appropriate, use `read_only: true`, verify actual source paths, and restrict host writes. This applies to reproducible dev stacks, integration testing, and single-host deployments with services, networks, volumes, healthchecks, and secrets.

> **Safety scope:** Execute all file write/delete examples strictly inside a **fresh, disposable lab directory**. Never test against `/etc`, `/var/lib`, real user directories, the Docker socket, or production data.

## 2. Distinguishing bind mounts, named volumes, and tmpfs

All three mount types attach a filesystem at a container path, yet their sources and lifecycles differ.

| Criterion | Bind mount | Named volume | Tmpfs mount |
| --- | --- | --- | --- |
| Source | Specific file/directory on the **Docker host** | Storage area managed by Docker Engine/volume driver | Temporary filesystem, typically memory-backed on the host |
| Example syntax | `./host-config:/app/config` | `app_data:/var/lib/app` | `type: tmpfs`, `target: /run/app` |
| Can container writes appear on the chosen host path? | **Yes**, if mounted RW and filesystem permissions allow | Writes to Docker volume, not a normal project directory | Creates no persistent data at a host source path |
| Survives container recreation? | Yes if host files remain | Yes if volume is not deleted | **No**; new mount starts with fresh temporary contents |
| Risk of host path typo auto-creating a directory? | **Yes** in short syntax and configs allowing creation | No via project bind path mechanics | No host source path to auto-create |
| Obscures files at the same path in the image? | Yes | Yes; empty volumes may populate depending on config | Yes |
| When to use? | Sharing dev source, host config files, intentional exchange folders | Persistent databases/state/uploads | Caches, scratch space, intermediate data not needing retention |
| Data protection | Verify paths, `read_only`, host permissions, mount scope | Backups, permissions, migrations, volume lifecycle | Size limits, accept data loss, protect sensitive contents |

**Never choose a mount solely for the shortest syntax.** Ask:

- Must this data **persist** after the container stops or is recreated?
- Should the container only **read**, or must it **write**?
- Does the source file/directory actually exist on the **Docker host running the Engine**?
- If I mistype the source, do I want Compose to **fail explicitly** or auto-create a directory?
- If the app runs with elevated privileges, which host files could be affected?

In this lesson, **named volumes** serve as the reference point for persistent data; hands-on practice centers on bind mounts and tmpfs.

## 3. Why can bind mounts auto-create host directories?

### 3.1. Short syntax `HOST_PATH:CONTAINER_PATH[:MODE]`

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - ./config/app.conf:/app/config/app.conf:ro
```

With short syntax, Compose maintains legacy compatibility: if `./config/app.conf` does not exist on the Docker host yet, Compose/Docker may **create that source path as a directory**. Consequences:

- An unexpected `config/app.conf/` directory appears on the host.
- Docker may fail to mount that directory onto the **file** `/app/config/app.conf` inside the image.
- If the container target does not already exist as a file, the container may receive a directory where the app expects to read a config file.
- Fixing the YAML typo back to `app.conf` **does not delete** the mistaken directory already created on the host.

The `:ro` flag only makes the mount **read-only from the container side**; it **does not stop source directory auto-creation before mounting**. Those are two completely separate behaviors.

### 3.2. Long syntax and `bind.create_host_path: false`

When a **missing host file must trigger an error**, use long syntax:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /app/config/app.conf
        read_only: true
        bind:
          create_host_path: false
```

Fields to understand:

| Field | Meaning |
| --- | --- |
| `type: bind` | Uses a host file/directory as source |
| `source: ./config/app.conf` | Host path that must exist and match type |
| `target: /app/config/app.conf` | Mount path inside the container |
| `read_only: true` | Blocks normal container writes through the mount |
| `bind.create_host_path: false` | **Do not auto-create** the host source if missing |

If the source is missing, container creation fails instead of silently generating a wrong directory. This **fail-fast** pattern fits mandatory config files, keys/certificates, or mounts where host structure must be protected.

**Do not confuse the two options:** `create_host_path: false` prevents **creating the host source**, while `read_only: true` prevents **writing to the source through the mount**. Configurations need both when an app only reads pre-existing files.

### 3.3. When should a host directory be created intentionally?

Some workflows need a host directory to exchange outputs, such as exporting test reports to `./artifacts`. Create the directory **beforehand via a controlled operation**, verify its location, and then use long-syntax bind mount:

```yaml
services:
  reporter:
    image: example/reporter:1.0   # illustrative image
    volumes:
      - type: bind
        source: ./artifacts
        target: /out
        bind:
          create_host_path: false
```

This still allows the container to write to `./artifacts` by default. The difference is that the operator **explicitly created and verified** the source instead of relying on directory auto-creation that masks typos.

## 4. Relative paths: working on a laptop yet failing in CI

### 4.1. Mount sources are paths on the machine running Docker Engine

When running Compose locally:

```yaml
volumes:
  - ./config:/app/config
```

`./config` is resolved as a relative host path per Compose project/file rules, **not** `./config` inside the image. Mount syntax does not automatically turn a Git source directory into an isolated Docker-managed filesystem.

On Docker Desktop, the Engine typically runs inside a Linux VM and Docker Desktop forwards supported host paths. On a **remote Docker daemon**, bind mount sources must make sense on the **daemon's host**, not arbitrarily on the laptop running the CLI. Relative host paths may also be rejected under Compose rules for non-local deployments.

### 4.2. Multi-file Compose layers and `--project-directory`

When combining multiple files:

```bash
docker compose -f compose.yaml -f compose.override.yaml config
```

Relative path rules normally resolve from the location of the **first Compose file** (the base file) in the command, unless project directory is explicitly set. Do not assume source paths inside an override file resolve relative to **that override file's** directory.

Thus, changing working directory, reordering `-f`, setting `--project-directory`, or running in a different CI workspace layout can change what paths mean. Inspect the **effective configuration**:

```bash
docker compose -p mount-demo -f compose.yaml config
```

`config` output lets you check mount sources and targets after file merging and variable interpolation. It **does not prove** source files exist or have right permissions; verify the host filesystem before `up`.

### 4.3. Be careful with interpolated variables in paths

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: "${CONFIG_DIR:?Must_provide_CONFIG_DIR}"
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
```

The `:?` operator makes Compose error if `CONFIG_DIR` is unset or empty. However, it **does not validate** that the value lies inside a safe directory. For instance, an absolute path outside the workspace could still be supplied. In CI, constrain input paths to allowed directories and validate canonical paths per system policy.

Never print secret values via `docker compose config`; interpolated variables appear in output. Secret filenames/paths can also leak internal host layout even without printing file contents.

## 5. Unintended data write risks: bind mounts are read-write by default

This example lets the container write into the host working directory:

```yaml
services:
  worker:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./workspace
        target: /work
        bind:
          create_host_path: false
```

With an RW mount, if a container process runs:

```sh
printf 'generated\n' > /work/report.txt
```

the file is written to **`./workspace/report.txt` on the host**. If that file already existed and permissions allow, `>` **overwrites** old contents. If a script runs `rm` or a formatter/cleaner on this path, host data within the mount scope can also be modified or deleted.

Risk grows when:

- Mounting the entire repo with `.:/app` and processes have write access to source code, lockfiles, caches, and generated files.
- Mounting a host directory broader than needed, such as one also holding production configs or sensitive artifacts.
- Running containers with strong write privileges; UID/GID or Docker Desktop mapping leaves host files with unexpected ownership.
- A CI job runs on a shared workspace; one container overwrites outputs of another job.
- The app accepts user-supplied files/paths without path validation or path-traversal protection.
- Confusing a host directory with an internal volume and running data-deletion commands.

### 5.1. Mount-level `read_only: true` vs. service-level `read_only: true`

These two configurations are not the same.

**Making only the bind mount read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
```

The container cannot normally write directly through `/app/config`, **yet the container's root filesystem remains writable at other paths** unless restricted.

**Making the container's root filesystem read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    read_only: true
    volumes:
      - type: tmpfs
        target: /run/app
        tmpfs:
          size: 16777216
```

The root filesystem is read-only, yet the app can still write to `/run/app` because it is a **separate tmpfs mount** with its own write rules. This pattern works well for scratch files when the app needs no persistent state.

**Protection limits:** `read_only` is not an absolute sandbox against a compromised container or daemon. Host admins, privileged daemons, or special mount/namespace configs change the risk model. Still enforce users, capabilities, networks, secrets, images, and host source permissions.

### 5.2. When are writable bind mounts appropriate?

RW bind mounts can make sense for:

- CI build output folders explicitly created, uniquely named, and disposable.
- Host upload/export directories managed with clear boundaries.
- Dev workspaces needing hot reload or code generation.

When using them, keep `source` **as narrow as possible**, use explicit paths, distinguish disposable data from data needing backups, verify process user permissions, and inspect host files created after each run.

## 6. Tmpfs: temporary write space without creating host source paths

Tmpfs is a temporary filesystem attached to a container **without a bind-mount-style host source path**. Data normally lives in memory and follows the container/mount lifecycle. When the container stops or is recreated, tmpfs data **is not preserved** like a named volume or bind mount.

Long-syntax example:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: tmpfs
        target: /run/app
        tmpfs:
          size: 16777216   # 16 MiB
```

- `type: tmpfs`: temporary mount, not a bind mount or Docker volume.
- `target: /run/app`: container path writable if permissions allow.
- `tmpfs.size`: mount capacity cap in bytes in this example.
- **No `source: ./...`** because tmpfs does not pull data from a host folder.

Tmpfs fits regenerable caches, temp files, scratch data, and reducing accidental persistent writes. However:

1. **Data is lost when the container stops/is recreated.** Never put databases, final reports, or user data to keep into tmpfs.
2. **Capacity is bounded.** Exceeding limits fails writes; tmpfs usage also pressures host/container memory.
3. **Tmpfs is not by default an unconditionally secure secrets vault.** Temp data may be affected by swap, crash dumps, memory inspection, or host policies. Never replace secret managers or credential workflows.
4. **Support depends on platform.** Tmpfs follows Linux container semantics; Windows containers or certain backends/runtimes may not support it identically. Test against your actual Docker Engine and Compose.
5. **Tmpfs also obscures existing target contents in the image.** Mounting onto `/app/config` over required image files blocks access to those files at the mount path.

### 6.1. "Leaving no files behind" vs. "never exposing data"

Tmpfs avoids **persisting files in named volumes or long-lived host bind paths**. It **does not** mean nobody can read the data while the container runs. A process with matching privileges or an admin with sufficient access can still inspect it. Thus use tmpfs for secrets only if your threat model and secret delivery allow; prefer `secrets` or an appropriate secret manager.

### 6.2. Tmpfs and healthchecks

Healthchecks should not expect tmpfs to retain data from prior runs. Instead, apps relying on temporary state must recreate files after restarts. If readiness depends on a startup temp file, the healthcheck should reflect readiness **for the current container instance**, without treating that file as persistent.

## 7. Experimental lab: safe mounts, intentional host writes, and path typos

This lab uses Alpine and a dummy config file. You will observe **four behaviors**:

1. Bind an **existing host file** into the container read-only, requiring the source to exist.
2. Tmpfs accepts temporary files; after **recreating** the container, temporary data disappears.
3. A **read-write** directory bind lets the container create real files on the host.
4. A short-syntax bind mount with a **mistyped file path** can create a wrong host directory and prevent the container from starting.

A fifth test contrasts **directory bind** vs. **single-file bind** to show the scope of obscured image files.

### 7.1. Prepare a dedicated lab directory

Requires a running Docker Engine, Compose V2, and ability to pull `alpine:3.20` during build. Create a **new, lab-only** directory, e.g., `compose-mount-safety-lab/`. Do not reuse folders holding real configs or production data.

Inside it, create `host-input` and `host-output`. In **bash/zsh**:

```bash
mkdir -p host-input host-output
printf 'origin=host\n' > host-input/app.conf
```

In **PowerShell**:

```powershell
New-Item -ItemType Directory -Force -Path .\host-input, .\host-output | Out-Null
Set-Content -LiteralPath .\host-input\app.conf -Value 'origin=host' -Encoding Ascii
```

Run file-creation commands only inside the **verified lab directory**, since `printf >` and `Set-Content` can **overwrite** any existing `app.conf`. Inside the lab directory:

```text
compose-mount-safety-lab/
├── Dockerfile
├── compose.yaml
├── host-input/
│   └── app.conf          # origin=host
└── host-output/          # empty directory
```

### 7.2. Dockerfile with sample files to distinguish image vs. bind mount

Create `Dockerfile`:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /app/config /app/output /run/app \
    && printf 'origin=image\n' > /app/config/app.conf \
    && printf 'image-only=yes\n' > /app/config/image-only.txt

CMD ["sh", "-c", "while :; do sleep 3600; done"]
```

Once built, `/app/config/app.conf` contains `origin=image` and `image-only.txt` contains `image-only=yes`. These two files let you see whether a mount obscures **one file** or **an entire directory**.

### 7.3. `compose.yaml` with profile-gated services

```yaml
services:
  safe:
    build:
      context: .
    image: bind-risk-lab:dev
    read_only: true
    volumes:
      - type: bind
        source: ./host-input/app.conf
        target: /app/config/app.conf
        read_only: true
        bind:
          create_host_path: false
      - type: tmpfs
        target: /run/app
        tmpfs:
          size: 16777216
    healthcheck:
      test: ["CMD-SHELL", "test -f /app/config/app.conf && test -d /run/app"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  writer-rw:
    profiles: ["rw-demo"]
    image: bind-risk-lab:dev
    volumes:
      - type: bind
        source: ./host-output
        target: /app/output
        bind:
          create_host_path: false

  dir-bind:
    profiles: ["dir-demo"]
    image: bind-risk-lab:dev
    volumes:
      - type: bind
        source: ./host-input
        target: /app/config
        read_only: true
        bind:
          create_host_path: false

  typo-short:
    profiles: ["typo-demo"]
    image: bind-risk-lab:dev
    volumes:
      - ./host-input/typo.conf:/app/config/app.conf:ro
```

Explanation:

- `safe` has a **read-only** root filesystem, **read-only** host config file, **mandatory** source existence, and a **tmpfs** temp area at `/run/app`.
- `writer-rw` activates only under profile `rw-demo`. It shares `./host-output` with **default read-write** access to demonstrate container-written files appearing on the host.
- `dir-bind` uses profile `dir-demo` to mount **all of `./host-input`** onto `/app/config`, contrasting single-file vs. directory binds.
- `typo-short` uses profile `typo-demo`. `./host-input/typo.conf` **intentionally does not exist** at the start of the lab; short syntax allows auto-creating a wrong directory. Run this step only after confirming nothing important exists at that path.
- No `ports` are declared because the lab inspects filesystems only. `safe`'s healthcheck only checks mount presence—it **does not** certify persistent runtime data or business readiness.

### 7.4. Step A — build and run the safe configuration

Inside the lab directory:

```bash
docker compose -p mount-safety-lab -f compose.yaml config --quiet
docker compose -p mount-safety-lab -f compose.yaml build safe
docker compose -p mount-safety-lab -f compose.yaml up -d --no-build --wait safe
docker compose -p mount-safety-lab -f compose.yaml ps
```

If an older Compose version lacks `--wait`, use `up -d --no-build safe` and inspect `ps` and `logs`. The image was built from the Dockerfile above; the three profiled services reuse that local tag when activated.

Read the host file and the remaining image file:

```bash
docker compose -p mount-safety-lab exec -T safe cat /app/config/app.conf
docker compose -p mount-safety-lab exec -T safe cat /app/config/image-only.txt
```

Expected output:

```text
origin=host
image-only=yes
```

**Why is `image-only.txt` still visible?** In `safe`, you bound **only a single file** `/app/config/app.conf`; `/app/config/image-only.txt` sits outside that exact target file, so it is still read from the image filesystem.

Try writing to the read-only config file:

```bash
# EXPECTED TO FAIL: container must not be allowed to modify the host file
docker compose -p mount-safety-lab exec -T safe \
  sh -c 'printf "changed-by-container\n" >> /app/config/app.conf'
```

Expected error: **Read-only file system** or equivalent. This is the desired protective result, not a lab bug. Confirm the host file still reads `origin=host` by opening `host-input/app.conf` on the host.

### 7.5. Step B — tmpfs is writable yet non-persistent

Inside `safe`:

```bash
docker compose -p mount-safety-lab exec -T safe \
  sh -c 'printf "temporary-state\n" > /run/app/session.txt'

docker compose -p mount-safety-lab exec -T safe \
  cat /run/app/session.txt
```

Expected output: `temporary-state`. Even though `safe` sets `read_only: true` on the root filesystem, **tmpfs is a separate writable mount** within its declared size limit.

Recreate the container to prove tmpfs data does not persist:

```bash
docker compose -p mount-safety-lab -f compose.yaml \
  up -d --no-build --no-deps --force-recreate --wait safe

docker compose -p mount-safety-lab exec -T safe \
  sh -c 'if test -e /run/app/session.txt; then echo STILL_PRESENT; else echo TEMP_GONE; fi'
```

Expected output: **`TEMP_GONE`**. After recreate, the new container starts with a fresh tmpfs. Never store deliverable test outputs, databases, or user uploads in tmpfs.

In some environments, a plain container `restart` can clear tmpfs via stop/start lifecycle, yet **`--force-recreate` is a definitive test** of container replacement; therefore the lab uses recreate instead of relying on restart implementation details.

### 7.6. Step C — RW bind lets the container write files onto the host

`writer-rw` is inactive until its profile is enabled. Before running, verify `host-output` **is indeed the disposable lab folder** and holds nothing worth keeping.

```bash
docker compose -p mount-safety-lab --profile rw-demo \
  -f compose.yaml up -d --no-build writer-rw

docker compose -p mount-safety-lab --profile rw-demo \
  exec -T writer-rw sh -c \
  'printf "created-by-container\n" > /app/output/result.txt'
```

On the host, inspect **`host-output/result.txt`**. In bash/zsh:

```bash
cat host-output/result.txt
```

In PowerShell:

```powershell
Get-Content -LiteralPath .\host-output\result.txt
```

Expected output:

```text
created-by-container
```

This file was **created on the host through the RW bind mount**, not inside a named volume or tmpfs. Had you accidentally mounted a different host folder onto `/app/output`, the file would appear there if permissions allowed. That is why checking actual `source` matters more than the service name.

When sharing output with the host, restrict the mount strictly to `./host-output` and isolate workspaces per CI job. When only **reading** configuration, never use an RW mount like this example.

### 7.7. Step D — directory mount obscures image files

Enable profile `dir-demo`:

```bash
docker compose -p mount-safety-lab --profile dir-demo \
  -f compose.yaml up -d --no-build dir-bind

docker compose -p mount-safety-lab --profile dir-demo \
  exec -T dir-bind cat /app/config/app.conf

docker compose -p mount-safety-lab --profile dir-demo \
  exec -T dir-bind sh -c \
  'if test -e /app/config/image-only.txt; then echo IMAGE_FILE_VISIBLE; else echo IMAGE_FILE_HIDDEN; fi'
```

Expected output:

```text
origin=host
IMAGE_FILE_HIDDEN
```

Because `dir-bind` mounts **the whole `/app/config` directory**, `image-only.txt` from the image is obscured. No automatic copying of image files into a bind directory occurs. Compared to `safe` mounting a single file, this matters significantly when images bundle multiple default configs.

### 7.8. Step E — demonstrating the typo auto-created directory error

**Perform only in the lab folder:** first ensure `./host-input/typo.conf` **does not exist yet**. If that path already exists from an earlier run, **do not delete it blindly** and do not use it to infer missing-source behavior.

Start the short-syntax bind service:

```bash
# EXPECTED TO LIKELY FAIL DUE TO MOUNTING DIRECTORY ONTO FILE
docker compose -p mount-safety-lab --profile typo-demo \
  -f compose.yaml up -d --no-build typo-short
```

When Compose/Docker auto-creates the short-syntax source path, `host-input/typo.conf` can become **a directory on the host**. Because target `/app/config/app.conf` is a file built into the image, Docker usually refuses to mount a directory onto a file, failing with `not a directory` or `are you trying to mount a directory onto a file?`. Exact error text depends on Engine/backend; what you must check is **how the host filesystem changed**, even when `up` failed.

In bash/zsh:

```bash
test -d host-input/typo.conf && echo "HOST_DIRECTORY_CREATED"
test -f host-input/typo.conf && echo "HOST_FILE_EXISTS"
```

In PowerShell:

```powershell
Test-Path -LiteralPath .\host-input\typo.conf -PathType Container
Test-Path -LiteralPath .\host-input\typo.conf -PathType Leaf
```

If it came out as a **directory** when you intended a file, that is the exact risk to recognize. **A failed `up` command does not guarantee prior host filesystem changes are rolled back.**

Proper remediation:

1. Stop using `typo-short` in real configurations.
2. Verify the real host file `./host-input/app.conf` exists and is a **file**.
3. Use `type: bind`, `bind.create_host_path: false`, and `read_only: true` like `safe`.
4. Only after verifying the exact path inside the **lab folder**, consider removing the mistaken `typo.conf` directory if it is genuinely empty and unused. Never put unverified computed path deletions in scripts.

Merely renaming `typo.conf` to `app.conf` without checking the host is insufficient: the stray typo directory can remain on the host, cluttering the workspace or misleading other scripts.

### 7.9. Lab results summary

| Service / step | Mount source | Permissions | Key observation |
| --- | --- | --- | --- |
| `safe`, file bind | `./host-input/app.conf` | Read-only, no auto-create | Reads `origin=host`; container cannot edit host file |
| `safe`, tmpfs | No host source | Temp writable | Writes `session.txt`; lost on recreate |
| `writer-rw` | `./host-output` | Read-write | Container creates `result.txt`; host sees the file |
| `dir-bind` | `./host-input` | Read-only | Obscures all of `/app/config`; image's `image-only.txt` hidden |
| `typo-short` | Nonexistent `./host-input/typo.conf` | Has `:ro` yet allows source auto-creation | Can create wrong host directory; mounting onto file target usually errors |

**Conclusion:** Protection attributes address **different risks**. `read_only` limits writes through the mount, `create_host_path: false` prevents auto-generating source paths, and `tmpfs` handles non-persistent temporary data. No single attribute replaces verifying actual paths.

## 8. Proving actual mounts with `inspect`

### 8.1. Inspect effective configuration before creating containers

```bash
docker compose -p mount-safety-lab -f compose.yaml config
docker compose -p mount-safety-lab -f compose.yaml config --quiet
```

Locate `services.safe.volumes` to check `source`, `target`, `read_only`, `bind.create_host_path`, and `type: tmpfs`. When using multiple `-f` files or interpolated variables, always pass the exact same flags as `up`.

`docker compose config` verifies the **post-interpolation configuration**, yet does not check whether host files exist, their ownership, read permissions, or file/directory type.

### 8.2. Inspect a running container

In bash/zsh:

```bash
cid="$(docker compose -p mount-safety-lab -f compose.yaml ps -q safe)"
docker inspect --format '{{json .Mounts}}' "$cid"
```

In PowerShell:

```powershell
$cid = docker compose -p mount-safety-lab -f compose.yaml ps -q safe
docker inspect --format '{{json .Mounts}}' $cid
```

In the output, verify:

- `Type`: `bind` or `tmpfs`.
- `Source`: actual path on the daemon host for bind mounts.
- `Destination`: target inside the container.
- `RW`: whether the container can write through the mount.
- Additional mount fields depending on version/runtime reflecting extra mount config.

Never infer from `docker compose ps` alone that a file is mounted RO; `ps` mainly shows containers and ports, not all filesystem details. `inspect .Mounts` and controlled read/write probes are far more reliable.

### 8.3. A read-only container rootfs does not make every mount read-only

In `safe`, `read_only: true` applies to the container rootfs, yet tmpfs is writable. In `writer-rw`, rootfs is not marked read-only and the bind mount into `host-output` is also writable. When debugging a "Read-only file system" error, distinguish:

- Is rootfs set to read-only?
- Does that specific mount have `read_only: true`?
- Does the host filesystem have matching permissions/ownership?
- Is the app writing to the expected target, or a different path via environment variables?

## 9. Commonly overlooked operational pitfalls

### 9.1. A path ending in `.conf` is not guaranteed to be a file

`app.conf` is just a string; it can be a **directory** if mistakenly created by a mount or script. Before running Compose, verify the **filesystem object type**, not merely "does the path exist."

In bash/zsh:

```bash
test -f host-input/app.conf && echo FILE_OK
test -d host-input/app.conf && echo WRONG_DIRECTORY
```

In PowerShell:

```powershell
Test-Path -LiteralPath .\host-input\app.conf -PathType Leaf
Test-Path -LiteralPath .\host-input\app.conf -PathType Container
```

### 9.2. Mounting at the wrong directory level obscures image files

Bind-mounting `./config:/app/config` obscures **all** of `/app/config`. Bind-mounting `./config/app.conf:/app/config/app.conf` obscures only the target file. If the Dockerfile created default files or binaries inside `/app/config`, mounting the whole directory can stop the app from starting.

Fix by comparing the **unmounted** image file tree against the **mounted** container tree, then narrowing the mount scope. For sample data needing retention, empty named volumes have separate population rules; empty bind mounts **never** copy data from the image.

### 9.3. Root-running containers create "hard-to-delete" host files

On Linux, process UID/GID and user namespace behavior can leave files in a bind source owned by an ID that normal host users struggle to edit or remove. On Docker Desktop, permission mapping can differ due to the VM and sharing layer.

Do not fix this by running `chmod 777` on host folders by default. Pick matching UID/GIDs, enforce minimal ownership/permissions, check drivers/backends, and design clear write targets.

### 9.4. RW mounts are not a default secret-delivery method

Mounting entire credential directories like `~/.ssh` or cloud token folders into a container can expose far more data than needed, and even permit modifying host files if RW. Likewise, never mount `/var/run/docker.sock` merely to "make Docker commands convenient": socket access is effectively equivalent to full control over the Docker daemon and introduces major privilege risks.

For apps needing secrets, prefer runtime `secrets` or a secret manager, restrict file permissions, and keep secret contents out of logs. **Read-only bind mounts do not automatically encrypt host files.**

### 9.5. Files written to a different path than you think

An app uses variable `OUTPUT_DIR`, while Compose mounts `./artifacts:/out`. If `OUTPUT_DIR=/tmp/report`, outputs may land in the container's writable layer or another tmpfs—**not** at host path `./artifacts`. Conversely, if `OUTPUT_DIR=/out`, the app writes into the host bind source.

Match the **application's actual runtime path** against `.Mounts.Destination`. Reading `volumes` without checking `command`, `environment`, and logs easily causes false confidence about whether data was saved or remained temporary.

### 9.6. Symlinks, canonical paths, and permitted scopes

A path looking like `./safe-data` can contain a symlink pointing elsewhere on the host. For CI scripts accepting input paths, validate canonical paths against environment policy, handle symlinks intentionally, and never trust that strings starting with `./` stay within the workspace.

For sensitive mount paths, enforce an allowlist policy for source directories, run accounts/containers with least privilege, and verify resolved results on the daemon host. `bind.create_host_path: false` **does not** stop other risks like picking an **existing** unauthorized path.

## 10. Choices across dev, CI, and single-host deployments

| Environment | Data example | Suitable mount | Key controls |
| --- | --- | --- | --- |
| Dev | Source code for hot reload | Intentional bind of a repo folder | Scope paths, separate dependencies/outputs, controlled writes |
| Dev | Read-only config file | **File** bind with `read_only` and `create_host_path: false` | File must exist, right type, no exposed secrets |
| Dev | Cache disposable on recreate | Tmpfs or app-designed cache | Size limit, no backup needed |
| CI | Test reports to collect | Bind a **per-job** artifact folder | Pre-create path, intentional RW, permissions and cleanup |
| CI | Temporary test data | Per-project named volume or tmpfs if suitable | Distinguish data needed for debugging |
| Single host | Database or user uploads | Named volume / durable storage | Backups, restores, migrations, access control |
| Single host | Non-persistent temp state | Tmpfs if platform supports | Memory limit, lifecycle, accept data loss |
| Single host | Host-supplied certs and configs | RO file bind or secret facility | Exact path, permissions, rotation, audit |

### 10.1. Dev: binding source does not mean allowing arbitrary writes

`.:/app` lets the app see source edits instantly, yet also lets package managers or compilers write into the project. You can:

- Mount specific subdirectories rather than the entire repo.
- Use RO mounts for code that only needs reading and a separate mount for intentional outputs.
- Keep dependencies/caches in named volumes or the image where workflow permits.
- Check Git status after container runs; do not mix container-generated files with host tool outputs.

### 10.2. CI: create artifact paths intentionally

In CI jobs, do not let services auto-create source folders inside an ambiguous workspace. Instead:

1. Pick a unique project name, e.g., `-p ci-4821`, plus isolated workspace/artifact directories.
2. Pre-create the artifact directory and confirm it resides in an allowed area.
3. Mount that exact folder into the container RW; set `create_host_path: false` to fail fast if unprepared.
4. Run tests, save exit codes, and collect artifacts before cleanup.
5. Clean up only that project and **avoid** broad scripts deleting retained outputs.

Project names isolate Compose containers/networks/volumes, yet **do not isolate host bind sources**. Two jobs with different `-p` flags will still write to the same host directory if `source` matches.

### 10.3. Single-host deployment: choose durability intentionally

Tmpfs and writable binds are not drop-in substitutes for named volumes storing databases. On power loss or host restarts:

- Tmpfs is not for retaining critical data.
- Bind mounts can keep host data yet depend on host backup/permission policies and filesystem structure.
- Named volumes normally survive `docker compose down` without `--volumes`, yet **existing on the host is not a backup**.

For database/cache services, analyze actual storage paths, perform consistent backups, test restores, and plan migrations. Healthchecks test readiness, not whether data is backed up.

## 11. Diagnosing common errors

| Symptom | Possible cause | Verification / fix |
| --- | --- | --- |
| `up` errors *not a directory* mounting a file | Host source missing and auto-created as directory; or source/target type mismatch | Check host file/dir type, fix `source`, use `create_host_path: false` |
| Directory named `app.conf` appears on host | Short-syntax bind with nonexistent source file | Verify path in lab; do not delete without knowing ownership; fix mount |
| Added `:ro` yet wrong directory still appears | `:ro` blocks container writes, not host source creation | Use long syntax `bind.create_host_path: false` |
| Container accidentally alters repo files | Overly broad RW bind; script writes to shared target | Check `.Mounts`, command/env; switch to RO or narrow source |
| Read-only container rootfs still writes files | RW tmpfs/volume/bind exists at that path | Separate rootfs from individual mount permissions |
| Default image files vanish inside container | Host directory bind obscures image contents | Check target path; mount specific child file instead of folder |
| File written, then vanishes after recreate | File lived in tmpfs or container writable layer | Use intentional named volume/bind if persistence is needed |
| Container-written file shows up on host | Runtime path falls under an RW bind mount | Verify host source and permissions; expected bind behavior |
| `Permission denied` despite host file existing | UID/GID, mode, host permissions, SELinux, or sharing layer | Inspect ownership, mount RW/RO, policy; avoid careless `chmod 777` |
| Tmpfs out of space | Hit `tmpfs.size` or memory limits | Inspect usage, trim scratch data, tune limits carefully |
| CI job B overwrites job A's report | Both jobs share the same host bind source | Isolate artifact directories per job/commit |
| `config` passes yet `up` still cannot find file | `config` validates model only; host path missing or wrong type | Verify host files before `up`; enable fail-fast |
| Host path differs from expectations | Base directory, `-f`, `--project-directory`, Docker context, or symlinks | Inspect `config`, canonical paths, and mount sources |
| Data exists in container yet host lacks report | App writes outside bind target or into tmpfs | Check output path variables, `.Mounts.Destination`, and logs |

### Non-destructive verification sequence

```bash
# Inspect Compose model, source/target, and mount types
docker compose -p mount-safety-lab -f compose.yaml config

# Check container status and service logs
docker compose -p mount-safety-lab -f compose.yaml ps -a
docker compose -p mount-safety-lab -f compose.yaml logs --tail=50 safe

# Check active Docker context
docker context show

# Identify container ID to inspect
docker compose -p mount-safety-lab -f compose.yaml ps -q safe
```

Before running any deletion command, accurately classify **what is a host bind source**, **what is tmpfs**, and **what is a named volume**. `docker compose config` can print sensitive paths or interpolated environment values; never post full outputs to public logs.

## 12. Cleaning up the lab without deleting host data by mistake

After gathering all observations, stop the lab project's containers across the profiles used:

```bash
docker compose -p mount-safety-lab \
  --profile rw-demo --profile dir-demo --profile typo-demo \
  -f compose.yaml down
```

Project `down` **does not delete host bind source contents** like `host-input/app.conf` or `host-output/result.txt`. Unmounted container tmpfs does not keep `session.txt`. Locally built images may remain in the image store; you do not need to remove images to complete this lesson.

Next, inspect **visually and on the host filesystem**:

- `host-input/app.conf` should be the config file you created, containing `origin=host`.
- `host-output/result.txt` is the file intentionally created in the RW demo step.
- `host-input/typo.conf` may be the **mistakenly created directory** from the typo demo step; touch it only after confirming it sits inside the **lab folder**, holds no needed data, and is unused by any service.

There are no automated `rm -rf`, `Remove-Item -Recurse`, or `down --volumes` commands in this cleanup guide because the whole goal is **recognizing and avoiding accidental deletion**. If you choose to remove lab files, do so only after confirming absolute paths and verifying each item individually. If an empty typo directory has been verified, `rmdir` on **that specific lab path** refuses to delete non-empty directories under normal conditions.

**Do not confuse Compose cleanup with host cleanup:** removing containers/networks never rolls back changes written by containers through bind mounts.

## 13. Risk-assessment exercises

### Exercise 1. Single-character typo in a file path

The real host file is `./config/api.yaml`. Compose uses:

```yaml
volumes:
  - ./config/api.yam:/etc/api/api.yaml:ro
```

**Question:** With `./config/api.yam` nonexistent, what can appear on the host? Does `:ro` prevent this?

**Suggested answer:** A directory named `api.yam` can be auto-created by short-syntax bind behavior. `:ro` only blocks container writes to the mount afterward; it does not prevent auto-creating the source directory. Fix the path, verify the file exists, and use long syntax `create_host_path: false` and `read_only: true`.

### Exercise 2. Readable yet vulnerable to accidental writes

A container only needs to read a certificate, yet Compose mounts the entire config folder RW. List at least three risks and ways to reduce them.

**Suggested answer:** The container could overwrite the certificate, alter other config files, and gain read access to unneeded data. Narrow the source to the **specific file** needed, set `read_only: true` and `create_host_path: false`, restrict user/permissions, and manage rotation deliberately.

### Exercise 3. Output files genuinely live on the host

Service `reporter` mounts `./artifacts:/out` RW. A command inside the container writes `/out/report.json`. Where is the file after removing containers with `down`?

**Suggested answer:** The file remains at `./artifacts/report.json` on the host if the write succeeded and no other process removed it. `down` does not roll back data written through bind mounts.

### Exercise 4. Can tmpfs replace a named volume?

A database stores files in `/var/lib/app` and must retain data across container recreates. Should you mount `type: tmpfs` there just because it is fast?

**Suggested answer:** No, if data must persist. Tmpfs is lost across the mount/container lifecycle. Choose persistent storage with backup/restore; tmpfs suits only disposable, regenerable temp data.

### Exercise 5. Read-only root filesystem yet file write still succeeds

A service has:

```yaml
read_only: true
volumes:
  - type: tmpfs
    target: /run/app
```

The app writes `/run/app/cache.txt`. Is Docker ignoring `read_only: true`?

**Suggested answer:** No. A read-only root filesystem is one scope; tmpfs is a separate mount that can be writable. Inspect each mount individually instead of assuming the whole container is immutable.

### Exercise 6. Two CI jobs with different project names still collide on data

Job A uses `-p ci-a` and Job B uses `-p ci-b`, yet both mount `./artifacts:/out` from the same workspace. Why can they overwrite each other?

**Suggested answer:** Project names scope Compose resources, **not host bind paths**. Both share a single physical directory on the host. Create isolated artifact directories per job and manage permissions.

### Exercise 7. Missing config file on a new server

Compose uses long syntax with `create_host_path: false` and `read_only: true` for `/srv/app/config.yml`. A new server lacks this file, so `up` fails. Should you remove `create_host_path: false` so the service starts?

**Suggested answer:** No. The failure is valuable: a mandatory config file has not been provisioned. Provision the real file on the host with valid content, owner, and permissions, then retry; never auto-create a directory in place of a file and hide the mistake.

### Exercise 8. Tmpfs for sensitive data

A team plans to store short-lived tokens in tmpfs, claiming: "Because it's in RAM, it can never be read or written to swap." Is that accurate?

**Suggested answer:** No. Tmpfs is not an unconditionally secure secret store; the threat model still involves process permissions, host admin privileges, swap, memory dumps, and backend behavior. Use proper secrets delivery, restrict permissions, rotate credentials, and avoid logging secrets.

## 14. Checklist before letting containers touch the host filesystem

- [ ] I know whether the mount is **bind**, **named volume**, or **tmpfs**, and understand its data lifecycle.
- [ ] I verified the **actual host source path**, accounting for base path, `-f`, project directory, and Docker context.
- [ ] I verified a file source is a **file** and a directory source is a **directory**, not relying solely on filename extensions.
- [ ] When a host source must exist, I use `type: bind` and `bind.create_host_path: false`.
- [ ] When a container only reads configs, I set `read_only: true` on that exact bind mount.
- [ ] I do not mistake `:ro` for a guard against Docker auto-creating a mistaken source directory.
- [ ] I avoid mounting the entire host filesystem or repo when only one file or subdirectory is needed.
- [ ] I understand RW bind mounts let containers **modify/delete real host data**.
- [ ] I use isolated, disposable output paths for each integration test job.
- [ ] I know `read_only: true` on rootfs does not block writes to tmpfs or separate mounts.
- [ ] I use tmpfs only for data **that can be lost** and cap its size appropriately.
- [ ] I do not treat tmpfs or RO bind mounts as a complete secrets security solution.
- [ ] I inspect `docker compose config` and `docker inspect .Mounts` before concluding root causes.
- [ ] I do not run containers with overly broad privileges or write to sensitive host folders.
- [ ] I never delete host directories or volumes before verifying paths, data sources, and backups.

**Remember:** A bind mount is a **direct link to a host path**, not a harmless copy. Short syntax can **auto-create a wrong directory source** when a file is missing; RW mounts can **overwrite or delete real host data**. For mandatory read-only files, prefer long syntax with **`create_host_path: false` + `read_only: true`**, verifying file types and paths before `up`. For disposable temporary data, use **tmpfs** properly and accept that container recreate clears its contents. Discipline at this filesystem boundary is the foundation for reproducible, safe, and maintainable Docker Compose stacks.
