# Differences in Handling Non-Existent Paths Between `--mount` and `-v`

Suppose a Docker application reads its configuration from `/srv/api/config` on the host machine. An operator accidentally types `/srv/api/confg`, and uses `-v` to attach it to the container. The container may still be created because Docker **automatically creates an empty host directory** at the mistyped path. The application then reports missing configuration, initializes a new database, or writes data to an unintended location.

If you switch to the standard **`--mount type=bind`** syntax instead, Docker **fails with an error when the bind source path does not exist**. This difference is worth paying close attention to: one form can mask a typo by creating a directory, while the other helps catch errors early.

This lesson belongs to the **Bind Mounts and tmpfs** chapter of the Docker module, connecting with Docker Engine architecture, containers, volumes, Dockerfiles, BuildKit, Compose, and operations. The focus is on clearly distinguishing the **host bind source** from the **container mount target**, understanding why `--mount` and `-v` behave differently for missing paths, practicing on a Linux Engine, avoiding losing track of data during deployments, and recognizing the exceptions for named volumes and tmpfs.

## 1. Core Rule: Identify the Mount Type First

With the Docker CLI and default behavior when running Linux containers:

| Command / syntax | When the source does not exist yet | Typical outcome |
|---|---|---|
| `--mount type=bind,source=/host/missing,target=/app/data` | **Host bind** path is missing | **Fails with error**; does not auto-create the source directory |
| `-v /host/missing:/app/data` | **Host bind** path is missing | **Auto-creates a source directory** on the host, then attempts to attach it to the container |
| `-v /host/missing:/app/data:ro` | **Host bind** path is missing | Can still **create the source directory**; `ro` only applies to the mount |
| `--mount type=volume,source=my-data,target=/data` | **Docker volume name** does not exist yet | Docker normally **auto-creates the named volume** |
| `-v my-data:/data` | **Docker volume name** does not exist yet | Docker normally **auto-creates the named volume** |
| `-v /data` | Target only, no named source | Docker creates an **anonymous volume** |
| `--mount type=tmpfs,target=/scratch` | No host source required | Docker creates a **temporary tmpfs** at target; bind-source rules do not apply |

Therefore:

- **True:** `--mount type=bind` rejects a non-existent host path by default.
- **True:** `-v` with a host bind path as source can auto-create a **directory**, not an empty file.
- **False:** "Every `--mount` fails when the source does not exist." `type=volume` has its own volume-creation behavior.
- **False:** "Every `-v` creates a host directory." `-v my-data:/data` creates a Docker volume, and `-v /data` creates an anonymous volume.
- **False:** "Adding `:ro` guarantees the host is never modified." `:ro` does not guarantee Docker avoids creating the host source before mounting.

These conclusions examine **default behavior without special options that explicitly request creating the bind source**. Option support can vary across Docker Engine, Docker CLI, and Docker Compose; verify against your actual version before relying on extended behavior.

## 2. Source and Target: Two Paths, Two Roles

A bind mount has two ends:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/config,target=/etc/api,readonly \
  alpine:3.21 ls -la /etc/api
~~~

- **`source=/srv/api/config`** is the path on the **filesystem seen by Docker Engine**. On a direct Linux Docker Engine, it is typically the host filesystem. On Docker Desktop, it may pass through host-to-Linux-VM/WSL mapping mechanisms. With a remote context, it belongs to the **remote Engine host**, not automatically to the laptop running the Docker CLI.
- **`target=/etc/api`** is where the mount appears **inside the container**. Docker can prepare the mount point according to file/directory type, while the requirement on the host source remains independent.

~~~mermaid
flowchart TD
    CLI["docker run from Docker CLI"] --> ENG["Docker Engine<br/>host or VM/remote"]
    SRC["Host source<br/>/srv/api/config"] --> ENG
    ENG --> CHECK{"Does the bind mount<br/>source exist?"}
    CHECK -->|"Yes"| BIND["Attach to container<br/>target=/etc/api"]
    CHECK -->|"No, --mount type=bind"| ERR["Fail fast:<br/>bind source path does not exist"]
    CHECK -->|"No, -v bind"| MKDIR["Create directory at host source"]
    MKDIR --> BIND
~~~

**Missing source** differs from **missing target**. If the target does not exist in the image yet, Docker can create the mount point when the configuration is valid. If the source is a file while the target is an existing directory, or vice versa, you may get an error like `not a directory`. Do not infer from target creation that `--mount` will create the host source.

### 2.1. Mounts Can Obscure Data in the Image

For example, the Dockerfile already placed `/etc/api/default.yml` into the image. When you attach an empty host directory at `/etc/api`, the container process sees **the mount's contents**, hiding `default.yml` from the image at that location.

That is why a path typo can turn into an error where "the application cannot read the file even though the Dockerfile ran COPY." Before rebuilding the image, inspect **what is actually mounted into the container**.

### 2.2. A Dockerfile Does Not Create Host Bind Sources

An instruction like `RUN mkdir -p /etc/api` in a Dockerfile creates a **path in the image**, not `/srv/api/config` on the host machine. A bind mount is a configuration applied **at container creation time**, not an operation that copies a host directory into the image.

Also do not confuse this with `RUN --mount=type=bind` in BuildKit: mount syntax during the **build** process has its own input rules and is not the subject of this lesson. Here we examine `docker run --mount` and `docker run -v`.

## 3. `--mount type=bind` Syntax and Missing-Source Errors

Explicit form:

~~~text
docker run [DOCKER_OPTIONS] \
  --mount type=bind,source=HOST_PATH,target=CONTAINER_PATH[,readonly] \
  IMAGE [COMMAND] [ARG...]
~~~

| Component | Purpose | Example |
|---|---|---|
| `type=bind` | Specifies the source is a host file/directory | `type=bind` |
| `source` or `src` | Host source path | `source=/srv/api/config` |
| `target` or `dst` | Mount point inside the container | `target=/etc/api` |
| `readonly` or `ro` | Mount read-only inside the container | `readonly` |
| `bind-propagation` | Controls how nested mounts propagate; for advanced cases | Use only when the requirement is understood |

If `/srv/api/config` does not exist:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/config,target=/etc/api \
  alpine:3.21 ls -la /etc/api
~~~

Docker typically returns an error similar to:

~~~text
invalid mount config for type "bind": bind source path does not exist: /srv/api/config
~~~

The exact wording is only an example; specific phrasing may vary by daemon/version. Most importantly, **no container is created with the broken mount configuration** and Docker does not silently create the source path under default behavior.

### 3.1. Fail-Fast Benefits

For directories that **must already exist**, such as application configuration, certificates, provisioned data files, or database directories, failing early is an operational safeguard:

1. Catches mistyped paths before the application starts.
2. Avoids creating empty directories in unintended places.
3. Prevents the application from creating a "new" dataset at the wrong path.
4. Lets the deployment system surface clear errors for investigation.

**However, fail-fast only checks whether the path is absent.** If the wrong path already exists—for example, it was created yesterday by `-v`—`--mount` can still attach to that path successfully. You still need to verify the **right source, right file type, and right content**.

### 3.2. Read-Only Does Not Change the Existence Requirement

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/not-here,target=/etc/api,readonly \
  alpine:3.21 ls -la /etc/api
~~~

If the source is missing, this command is still expected to **fail**, not auto-create the source. `readonly` only restricts writes through the mount once the mount is validly created.

## 4. `-v` Syntax: Why Does a Missing Host Path Become a Directory?

Shorthand form:

~~~text
docker run -v SOURCE:TARGET[:OPTIONS] IMAGE
~~~

When `SOURCE` is an **absolute path on a Linux host**:

~~~bash
docker run --rm -v /srv/api/confg:/etc/api alpine:3.21 ls -la /etc/api
~~~

If `/srv/api/confg` does not exist yet, Docker can **create it as a directory** and mount it at `/etc/api`. As a result, the command may not report a missing source, yet the target directory is empty and the application finds no configuration.

### 4.1. Adding `:ro` Can Still Create the Source

~~~bash
docker run --rm \
  -v /srv/api/confg:/etc/api:ro \
  alpine:3.21 ls -la /etc/api
~~~

Even though the mount is marked read-only, the step of **creating the host source directory** can still happen before Docker attaches the mount. `:ro` prevents writing through the mount from inside the container; it is not a "do not create host paths" mode.

### 4.2. If the Source Was Meant to Be a File but Was Mistyped

Suppose the real file is `/srv/api/config.yml`, but you run:

~~~bash
docker run --rm \
  -v /srv/api/confg.yml:/etc/api/config.yml:ro \
  alpine:3.21 cat /etc/api/config.yml
~~~

Docker can create `/srv/api/confg.yml` as a **directory**, even though the name ends in `.yml`. The subsequent outcome depends on the target's state:

- It may fail trying to mount a directory onto an existing file in the image.
- It may create a directory mount point and then `cat` reports `Is a directory`.
- It may cause the application to report an unreadable configuration.

If the command fails, **the mistakenly created source directory may remain on the host**. A `.yml` extension does not turn a directory into a file. Always verify the source is a regular file when the application expects a file.

### 4.3. Why Relative Paths Should Not Be Used Ambiguously

With `docker run -v`, use **absolute host paths** when you want a bind mount. The string:

~~~bash
docker run --rm -v data:/app/data alpine:3.21 ls /app/data
~~~

is normally interpreted as a **named volume `data`**, not a relative `./data` directory on the host. Depending on environment and syntax, relative paths may be rejected or handled differently from expectations. Do not copy Compose's `./data` resolution rules to the Docker CLI without testing.

## 5. Lab A — Demonstrating Both Behaviors on the Same Missing Source

This lab uses only a temporary directory created by the learner and the Alpine image. Do not use production data, do not change daemon configuration, and do not mount the Docker socket.

**Requirements:** Docker Engine running Linux containers, a Bash/macOS/WSL shell with `mktemp`, and the `alpine:3.21` image available or pullable. If using Windows PowerShell directly, see section 7.

### 5.1. Prepare an Existing Source and an Intentionally Missing Source

~~~bash
LAB_ROOT="$(mktemp -d)"
EXISTING="$LAB_ROOT/existing"
MISSING="$LAB_ROOT/missing-by-typo"

mkdir -p "$EXISTING"
printf 'setting=expected\n' > "$EXISTING/app.conf"

printf 'Lab path: %s\n' "$LAB_ROOT"
test -f "$EXISTING/app.conf"
test ! -e "$MISSING"
~~~

These variables exist only in the current shell session. Note the displayed path so you do not operate on the wrong location during cleanup.

### 5.2. When the Source Exists, Both Syntaxes Read It

~~~bash
docker run --rm \
  --mount "type=bind,source=$EXISTING,target=/config,readonly" \
  alpine:3.21 cat /config/app.conf

docker run --rm \
  -v "$EXISTING:/config:ro" \
  alpine:3.21 cat /config/app.conf
~~~

Expected output from each command:

~~~text
setting=expected
~~~

### 5.3. When the Source Is Missing, `--mount` Fails

~~~bash
test ! -e "$MISSING"

docker run --rm \
  --mount "type=bind,source=$MISSING,target=/config" \
  alpine:3.21 ls -la /config

printf 'Exit code from previous docker run: %s\n' "$?"
test ! -e "$MISSING" && echo "host-source-still-missing"
~~~

**The `docker run` command is expected to return a non-zero exit code** and report that the bind source does not exist. In shells with `set -e` enabled, a failing command can terminate the script; run this in an interactive session or handle the exit code appropriately in tests.

The final output should include:

~~~text
host-source-still-missing
~~~

This shows `--mount type=bind` did not create the source.

### 5.4. When the Source Is Missing, `-v` Creates the Directory and a File Inside

~~~bash
test ! -e "$MISSING"

docker run --rm \
  -v "$MISSING:/config" \
  alpine:3.21 \
  sh -c 'echo written-via-v > /config/result.txt'

test -d "$MISSING" && echo "new-host-directory-created"
cat "$MISSING/result.txt"
~~~

Expected output:

~~~text
new-host-directory-created
written-via-v
~~~

Explanation: `-v` created the host source directory, and then the container wrote `result.txt` into the mount. Even though the container was removed with `--rm`, that file still exists **on the host source filesystem**.

### 5.5. Now `--mount` Succeeds Using That Wrong Source

~~~bash
docker run --rm \
  --mount "type=bind,source=$MISSING,target=/config,readonly" \
  alpine:3.21 cat /config/result.txt
~~~

The output is `written-via-v`, because the source **already exists from the earlier `-v` step**. This is the limitation of checking only `-e`/existence: a wrong path may already have become a valid filesystem path.

### 5.6. Controlled Lab Data Cleanup

Review **the exact temporary directory** before deleting:

~~~bash
printf 'Review lab directory before deletion: %s\n' "$LAB_ROOT"
ls -la "$LAB_ROOT"
ls -la "$MISSING"
~~~

After confirming there is no non-lab data, delete the practice files/directories using the appropriate file management tool. Do not run `rm -rf` with unchecked environment variables and do not clean up with `docker system prune`: this lab data resides on the **host source**, not in Docker-managed image/volume objects.

## 6. Lab B — Source Intended as a Config File, Yet Docker Creates a Directory

This lab intentionally uses a mistyped filename to prove `-v` does not create an empty file.

### 6.1. Create a Real File and a Mistyped Source

~~~bash
FILE_LAB="$(mktemp -d)"
mkdir -p "$FILE_LAB/config"

printf 'mode=demo\n' > "$FILE_LAB/config/app.conf"

RIGHT_FILE="$FILE_LAB/config/app.conf"
WRONG_FILE="$FILE_LAB/config/ap.conf"

test -f "$RIGHT_FILE"
test ! -e "$WRONG_FILE"
~~~

### 6.2. Try with `--mount type=bind`

~~~bash
docker run --rm \
  --mount "type=bind,source=$WRONG_FILE,target=/etc/lab.conf,readonly" \
  alpine:3.21 cat /etc/lab.conf
~~~

The command is **expected to fail due to a missing bind source**. It should not create `ap.conf` as either a file or a directory.

### 6.3. Try with `-v`

~~~bash
docker run --rm \
  -v "$WRONG_FILE:/etc/lab.conf:ro" \
  alpine:3.21 cat /etc/lab.conf

test -d "$WRONG_FILE" && echo "mistyped-file-became-directory"
~~~

The `docker run` step may return a type mismatch error or run `cat` and report the target is a directory. The key observation is that **the host source `ap.conf` was created as a directory** under default behavior.

If you encounter a message similar to:

~~~text
Are you trying to mount a directory onto a file (or vice-versa)?
~~~

check the **actual type of the source** rather than merely changing the container target path or adding `:ro`.

### 6.4. Mount the Right File

~~~bash
docker run --rm \
  --mount "type=bind,source=$RIGHT_FILE,target=/etc/lab.conf,readonly" \
  alpine:3.21 cat /etc/lab.conf
~~~

Expected output:

~~~text
mode=demo
~~~

In practice, the source file may be a certificate or application config containing secrets. In that case, **do not print sensitive file contents** to logs to test a mount. Use a non-sensitive marker, test read permissions, and run proper application validation.

## 7. PowerShell and Docker Desktop on Windows

In PowerShell, use dedicated syntax to create host directories and pass Windows paths. This example uses **Docker Desktop Linux containers** and does not apply directly to Windows containers or remote Engines.

### 7.1. Create a New Lab Directory

~~~powershell
$lab = Join-Path $PWD.Path "docker-bind-path-lab"
New-Item -ItemType Directory -Path $lab -Force | Out-Null

$existing = Join-Path $lab "existing"
$missing = Join-Path $lab "missing-by-typo"
New-Item -ItemType Directory -Path $existing -Force | Out-Null
Set-Content -LiteralPath (Join-Path $existing "app.conf") -Value "mode=demo" -Encoding ascii

Test-Path -LiteralPath $existing -PathType Container
Test-Path -LiteralPath $missing
~~~

If `$missing` already exists from a previous run, **choose a new name** rather than deleting a directory that might contain data.

### 7.2. Test `--mount` with a Missing Source

~~~powershell
docker run --rm --mount "type=bind,source=$missing,target=/config" alpine:3.21 ls -la /config
Test-Path -LiteralPath $missing
~~~

The Docker command is expected to fail; `Test-Path` remains `False` when Docker Engine and paths are supported as in the example.

### 7.3. Test `-v` with a Missing Source

~~~powershell
docker run --rm -v "$($missing):/config" alpine:3.21 sh -c 'echo created-on-host > /config/result.txt'
Test-Path -LiteralPath $missing -PathType Container
Get-Content -LiteralPath (Join-Path $missing "result.txt")
~~~

Using `$($missing)` helps PowerShell separate the variable from the colon in `-v` syntax.

**Platform constraints:**

- Docker Desktop has a translation mechanism from Windows host paths to paths seen by the Linux Engine. Unshared directories or unsuitable permissions can cause distinct errors.
- In WSL 2 integration mode, mounting Linux `/home/...` paths versus `C:\...` directories differs in performance and permission handling.
- A Docker context pointing to a remote Engine **does not automatically transfer local Windows files to the remote filesystem**. In that case, these lab commands may not apply.
- Do not copy Bash `test -d` checks and environment variable syntax verbatim into PowerShell.

Before cleaning up, inspect the value of `$lab` and check the directory. Do not run `Remove-Item -Recurse -Force` on an unverified path.

## 8. Docker Context: Who Creates the Directory on Which Machine?

`docker run` operates against the **Docker Engine in the active context**:

~~~bash
docker context show
docker context ls
docker info --format '{{.Name}}'
~~~

With a hypothetical remote context named `remote-host`:

~~~bash
docker --context remote-host run --rm \
  --mount type=bind,source=/srv/api/config,target=/config \
  alpine:3.21 ls /config
~~~

`remote-host` must be replaced with an actual context. The source `/srv/api/config` is checked on the **remote Docker Engine host**, not the laptop running the CLI.

If you run:

~~~bash
docker --context remote-host run --rm \
  -v /srv/api/confg:/config \
  alpine:3.21 ls /config
~~~

and the wrong path does not yet exist on the remote host, Docker can create the directory **on the remote host**. The operator looks on their laptop, does not see a new path, and reaches a wrong diagnosis.

### 8.1. A Bind Mount Is Not a File Upload Mechanism

Unlike sending a build context in `docker build`, a bind mount does not automatically copy source files from the Docker CLI machine to the Docker daemon machine. The source must exist on a filesystem reachable by the Engine.

To run an image across multiple nodes using the same data, you need architecturally shared storage, a compatible volume driver, backup/migration, or a dedicated data service. Bind-mounting an arbitrary host path does not create shared storage across nodes.

## 9. Named Volumes: An Important Exception to `--mount`

Example:

~~~bash
docker run --rm \
  --mount type=volume,source=bind-path-lesson-data,target=/data \
  alpine:3.21 \
  sh -c 'echo persisted > /data/file.txt'

docker run --rm \
  -v bind-path-lesson-data:/data \
  alpine:3.21 cat /data/file.txt
~~~

This is a **named volume**, not a bind source. When `bind-path-lesson-data` does not exist yet, Docker usually **auto-creates the volume**, regardless of whether you use `--mount type=volume` or `-v name:target`.

Therefore, a mistyped volume name can create a **new empty volume** with **both syntaxes**. Do not apply the fail-fast rule of bind sources and assume `--mount type=volume` will catch a volume-name typo.

### 9.1. How to Ensure a Volume Must Already Exist

Check beforehand:

~~~bash
docker volume ls
docker volume inspect bind-path-lesson-data
~~~

In Docker Compose, if a volume is managed separately from the project and must already exist, you can declare an **external volume** so Compose fails when it cannot find it:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["ls", "-la", "/data"]
    volumes:
      - app_data:/data

volumes:
  app_data:
    external: true
    name: organization-existing-data
~~~

The name `organization-existing-data` is only an example and must be pre-provisioned by an administrator. It does not automatically share data across independent Engines if the local volume driver is used.

### 9.2. Anonymous Volumes Are Another Type

~~~bash
docker run --rm -v /data alpine:3.21 ls -la /data
~~~

Here `/data` is the **target** and Docker creates an anonymous volume. It is not a bind mount of the host directory `/data`. Anonymous volumes can be hard to reattach if you do not record their names, and they follow separate cleanup rules.

### 9.3. Clean Up Named Volumes Explicitly

Once you confirm only the lab uses the volume above:

~~~bash
docker volume rm bind-path-lesson-data
~~~

Do not run the removal command before checking whether the volume holds data you need to keep. Persistent volumes **do not equal backups**; you need backup/restore procedures for real data.

## 10. Tmpfs: No Concept of a Host Bind Source

For a tmpfs mount on Linux:

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/scratch,tmpfs-size=16m \
  alpine:3.21 \
  sh -c 'echo temporary > /scratch/example.txt; cat /scratch/example.txt'
~~~

Or:

~~~bash
docker run --rm --tmpfs /scratch:rw,size=16m alpine:3.21 \
  sh -c 'echo temporary > /scratch/example.txt'
~~~

Tmpfs has these characteristics:

- **There is no host path source** that must exist beforehand. Hence the difference between `--mount type=bind` and `-v host-path:target` **does not apply**.
- Tmpfs data is **temporary**; do not use it to store databases that must survive container stops and replacements.
- Tmpfs consumes memory resources and can be affected by swap/kernel policies; do not claim its contents are guaranteed never to be written to disk in every environment.
- `tmpfs-size` caps the mount size; it does not necessarily pre-allocate all of those bytes up front.
- `-v` is **not the syntax for declaring tmpfs**; use `--mount type=tmpfs` or `--tmpfs` in supported environments.

This section is included so learners do not extrapolate host-source existence rules to every mount type.

## 11. Docker Compose: Short Syntax and Long Syntax with `create_host_path`

Compose supports short syntax:

~~~yaml
services:
  reader:
    image: alpine:3.21
    command: ["ls", "-la", "/config"]
    volumes:
      - ./config:/config:ro
~~~

With local Docker Compose, `./config` is a relative path in the Compose configuration resolved per Compose's path-resolution rules. Short syntax is kept for backward compatibility, so Compose **can create the host source directory if it does not exist yet**, similar to the surprising behavior of `-v`.

### 11.1. Configuring Compose to Refuse Auto-Creating the Source

Use long syntax:

~~~yaml
services:
  reader:
    image: alpine:3.21
    command: ["sh", "-c", "cat /config/app.conf"]
    volumes:
      - type: bind
        source: ./config
        target: /config
        read_only: true
        bind:
          create_host_path: false
~~~

Key points:

- `type: bind`: the source is a host directory.
- `source: ./config`: a host path per Compose rules, not a volume name.
- `read_only: true`: restricts writes through the mount.
- **`bind.create_host_path: false`**: instructs Compose **not to auto-create a missing host source**, matching fail-fast expectations when a configuration file or directory must already exist.

The `bind.create_host_path` field is a **Compose** option, not a Docker CLI `--mount` field to copy verbatim. Verify Compose version support and the normalized configuration output before deploying.

### 11.2. Small Compose Lab

In a **new** lab directory, create `compose.yaml` as above without creating `./config`. Run:

~~~bash
docker compose config
docker compose run --rm reader
~~~

The run command is expected to fail because the source does not exist yet. Then create the **exact source**:

~~~bash
mkdir -p config
printf 'setting=ready\n' > config/app.conf

docker compose run --rm reader
~~~

Expected output:

~~~text
setting=ready
~~~

Do not use an active Compose project for this experiment. If the Compose context points to another backend or relative paths are unsupported, check the path policy for that specific environment.

### 11.3. In the Same Compose File, Volumes and tmpfs Follow Different Rules

Distinguishing example:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "ls -la /data /scratch /config"]
    volumes:
      - type: volume
        source: app_data
        target: /data
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 16777216
      - type: bind
        source: ./config
        target: /config
        read_only: true
        bind:
          create_host_path: false

volumes:
  app_data:
~~~

- `app_data` is a **named volume**, managed by Compose and capable of being auto-created.
- `/scratch` is **tmpfs**, needing no host source.
- `./config` is a **bind source**, required to exist beforehand due to `create_host_path: false`.

Do not apply `bind.create_host_path` to volumes or tmpfs: it is specifically for bind mounts.

## 12. Safe Deployment Workflow When the Source Must Already Exist

Using fail-fast `--mount` is good, but **preflight-checking the exact source type** is even better. On a Linux host, inside a managed deployment script:

~~~bash
SOURCE_DIR="/srv/api/config"

if [ ! -d "$SOURCE_DIR" ]; then
  printf 'ERROR: required config directory missing: %s\n' "$SOURCE_DIR" >&2
  exit 1
fi

if [ ! -f "$SOURCE_DIR/app.conf" ]; then
  echo "ERROR: required app.conf missing" >&2
  exit 1
fi
~~~

This is a **script snippet**, not a command to paste directly into an interactive terminal where `exit 1` could close your shell. Check `-d` for directories and `-f` for files. For critical data, also check schemas, marker files, access permissions, filesystem mounts, expected ownership, and deployment configuration.

In PowerShell you can use:

~~~powershell
$sourceDir = "C:\deploy\api\config"
if (-not (Test-Path -LiteralPath $sourceDir -PathType Container)) {
    throw "Required directory not found: $sourceDir"
}
if (-not (Test-Path -LiteralPath (Join-Path $sourceDir "app.conf") -PathType Leaf)) {
    throw "Required file app.conf not found"
}
~~~

**If you selected the wrong Docker context**, checking local sources is not enough; preflight checks must run on the Engine host side or use the node's provisioning mechanism.

### 12.1. Permissions on Auto-Created Paths Can Cause Follow-On Errors

On a rootful Linux Docker Engine, the daemon may create a bind source directory owned by a different user than the developer. Later, a container running as a non-root user may hit `Permission denied` when writing.

Do not fix every error with `chmod -R 777` or `--privileged`. Instead:

1. Provision the source at the right location through administrative workflows.
2. Set UID/GID, modes, or ACLs appropriate for the user inside the container.
3. Scope the mount strictly to the required directory/file.
4. Check SELinux/AppArmor or user namespaces if enabled on the system.
5. Keep read/write permissions at the minimum required level.

### 12.2. Do Not Hastily Delete a Directory Created by a Typo

If `-v` previously created a wrong directory and the application wrote data into it:

- Identify which container used the path via `docker inspect`.
- Pause writes or coordinate with the application for a consistent data point.
- Back up the wrong directory before moving anything.
- Evaluate migration/merging according to the application or database format.
- Only delete the directory after confirming what data must be kept and having a rollback plan.

Fixing the path **does not automatically merge data** already written to the wrong path. That can be a data integrity incident, not merely a Docker CLI error.

## 13. Troubleshooting When a Mount Unexpectedly Becomes an Empty Directory

| Symptom | Cause to check | Remediation |
|---|---|---|
| `--mount type=bind` reports `bind source path does not exist` | Missing source, wrong Docker context, source on remote Engine | Verify path on the right daemon host; provision the right directory/file |
| `-v` mounts successfully, but target is empty | Mistyped path was newly created by Docker, or mounting an actually empty directory | Inspect `.Mounts`, then verify source and expected data |
| `app.yml` file turns into a directory | `-v` created a missing host source as a directory | Check path type; back up before cleanup, create the proper file |
| Adding `:ro` still created a new directory | Read-only applies to the mount, not source preparation | Use preflight checks and `--mount type=bind` |
| `-v data:/data` does not use a host directory | `data` is interpreted by Docker as a named volume | `docker volume ls`/`inspect` and `.Mounts.Type` |
| `--mount type=volume` auto-creates a mistyped volume | Volume name did not exist and was auto-created | Verify volume name; use external volume in Compose if it must already exist |
| `--mount` still runs with a mistyped path | The mistyped directory already existed earlier | Check marker files, type, owner, and expected content |
| `not a directory` when mounting a file | Source/target mismatch between file and directory | Verify `-f`/`-d` and the image target layout |
| Config baked into image suddenly disappears | Empty directory mount obscures file at target | Compare running with/without mount; inspect `Source` |
| Docker Desktop reports path is not shared | File sharing, path translation, WSL backend | Pick a supported path; check context and permissions |
| Remote Engine creates folder not visible on laptop | `-v` acted on the remote daemon's host | Check source on the remote host |
| Compose long syntax still creates path | Missing `bind.create_host_path: false` or different tool version | Run `docker compose config`; verify feature support |
| `Permission denied` after source creation | Owner/mode/UID/GID/host policy mismatch | Adjust permissions in a controlled way; do not open global permissions |
| Using tmpfs, yet data vanishes after stopping | Tmpfs is ephemeral | Use a volume or persistent storage if data must be kept |
| Old data missing when creating a new container | Changed source, volume, Engine, or Compose project | Compare `Mounts` of old/new containers and actual paths |

### 13.1. Read-Only Observation Commands

~~~bash
docker context show
docker info --format '{{.Name}}'
docker ps -a
docker volume ls
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'
~~~

Replace `CONTAINER_NAME` with an actual container. The `.Mounts` output of a container shows:

| Field | Meaning |
|---|---|
| `Type` | `bind`, `volume`, `tmpfs`, or another mount type |
| `Source` | Actual source used by Docker Engine, if any |
| `Destination` | Target inside the container |
| `RW` | Whether Docker reports the mount as writable or read-only |
| `Name` | Volume name if it is a Docker-managed volume |
| `Driver` | Volume driver, if applicable |

`docker inspect` **does not prove** that files in the source have the right expected content. Cross-check against the provisioned path, permissions, and required marker files.

### 13.2. Investigation Sequence to Avoid Data Loss

1. Identify the active Docker context/Engine.
2. Identify the mount type: bind, volume, or tmpfs.
3. Read the actual source from `docker inspect` and verify the path on the Engine host.
4. Confirm the source **exists, is the right file/directory type, and holds the right content**.
5. Determine whether the target obscures files from the image.
6. Check permissions, readonly, UID/GID, SELinux, and file sharing as needed.
7. If a mistakenly created directory already contains data, **back up/migrate** before modifying or deleting it.
8. Fix the deployment configuration, recreate the container, and monitor logs, healthchecks, and actual storage paths.

Do not run `docker system prune -a --volumes` to fix a bind source issue: that command can affect images/volumes of many other projects and does not replace checking the host path.

## 14. Comprehensive Exercise and Self-Assessment

**Scenario:** A Java API has a configuration file at `/srv/java-api/config/application.yml` on the host. The deploy script uses `-v /srv/java-api/confg:/app/config:ro`, accidentally omitting the letter `i`. The container starts, yet the application cannot find the configuration. Meanwhile, another Compose service uses `./uploads` to store user files and must never create an empty directory on a mistyped deployment path.

Carry out the steps in an independent lab directory and answer:

| Step | Evidence | Question to explain |
|---|---|---|
| 1 | Analyze `source` and `target` in the deploy command | Which path belongs to the Engine host, and which belongs to the container? |
| 2 | Predict the consequence of using `-v` with missing `confg` | Why can Docker create an empty directory? |
| 3 | Replace with `--mount type=bind` on the missing path | Why does the command fail early? |
| 4 | Run Lab A and inspect outputs across container runs | Why did the same missing source yield two different outcomes? |
| 5 | Run Lab B with a source expected to be a file | Does `-v` create a file or a directory when the source is missing? |
| 6 | Use `docker inspect ... .Mounts` | Are `Source` and `Type` enough to know the mount has the right content? |
| 7 | Distinguish `type=volume` and `type=tmpfs` | Why shouldn't bind-source rules be applied mechanically? |
| 8 | Write Compose `bind.create_host_path: false` | How do you catch an unprovisioned directory? |
| 9 | Check permissions and config files | Why can an existing source still cause an application error? |
| 10 | Design a backup workflow when the app wrote to a wrong path | Why must an unfamiliar directory not be deleted immediately? |

**Self-check questions:**

- **What does `--mount type=bind` do by default with a missing host source?** Fails with an error without auto-creating the source.
- **What can `-v /abs/missing:/data` do with a missing host source?** Create a **directory** at the source and attach it to the container.
- **Does `:ro` prevent creating a missing host directory?** No, because it restricts writing through the mount rather than changing source preparation.
- **What happens if a source expected to be a `.yml` file is missing?** With `-v`, it may be created as a directory and cause a file/directory mismatch error.
- **Is `-v data:/data` a bind mount of `./data`?** No; `data` is normally a Docker volume name.
- **Does `--mount type=volume` with a non-existent name fail like bind?** No; named volumes can be auto-created.
- **Does tmpfs check whether a host source exists?** No, because tmpfs has no host bind source.
- **If a wrong path was already created earlier by `-v`, will switching to `--mount` catch it?** Not necessarily; you must verify the exact source and its contents.
- **With a remote Engine, which machine does a bind path belong to?** The Docker Engine host, not automatically the machine calling the CLI.
- **How does Compose refuse to auto-create a bind host source?** Long syntax `type: bind` with `bind.create_host_path: false` when supported by the environment.

**Conclusion:** For **bind mounts**, `--mount type=bind` catches a **non-existent host source** by default, whereas `-v` can silently **create a new directory**; for **named volumes and tmpfs**, different rules apply. Understanding type/source/target properly, combined with preflight file checks, Compose long syntax, and inspecting `docker inspect`, helps prevent obscuring image configs, writing data to the wrong location, and causing hard-to-recover Docker operational incidents.
