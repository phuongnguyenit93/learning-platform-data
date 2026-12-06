# Copying Diagnostic Files with `docker cp`

When troubleshooting Docker issues, engineers frequently need to **copy a diagnostic output file, configuration file, or application log from a container to the machine running the Docker CLI** to inspect, compare, and share with owners. Sometimes you also need to copy a small test file into a container to verify how an application reads configuration. The `docker cp` command fulfills this need without requiring `scp` or `ssh` inside the image, and it works with both **running and stopped containers**.

This lesson belongs to the **Inspection and Logs** chapter of the Docker module, where learners combine Docker Engine, containers, filesystems, volumes, networking, and operational procedures to find root causes using concrete evidence. The focus is on using `docker cp` in the right direction, understanding file/directory semantics, checking permissions, and choosing the right evidence-collection method.

> **Scope:** The labs use the Linux container `busybox:1.36`. Most Docker CLI commands work on Linux, macOS, or Windows with Docker Desktop; host-side directory commands below such as `mkdir -p`, `tar`, and `sha256sum` use Bash/Linux/WSL syntax. Use the corresponding path syntax when running PowerShell or CMD.

## 1. What Can `docker cp` Do?

`docker cp` (*copy*) copies **files or directories** in either direction:

1. **Container → Docker CLI machine:** retrieve logs, reports, config files, or test artifacts.
2. **Docker CLI machine → container:** place sample config files, diagnostic helper scripts, or test data into an existing container's filesystem.

```mermaid
flowchart LR
    L["Docker CLI machine<br/>./results/check.txt"] <-->|"docker cp"| D["Docker Engine API"]
    D <-->|"accesses container filesystem"| C["Container<br/>/work/check.txt"]
    D -. "Docker context may connect remotely" .-> R["Engine on another host or Docker Desktop VM"]
```

**Note:** *Local* file paths resolve on the machine where the **Docker CLI is invoked**. When a context points to a Docker daemon on a remote host, `docker cp` still copies between the **CLI machine** and the container on the target Engine via the Docker API. Never assume `./results` refers to a folder on the remote server.

Quick comparison with related mechanisms:

| Command / Mechanism | Role | When to Use |
| --- | --- | --- |
| `docker cp` | Copy files/directories between local CLI and an existing container | Gathering evidence, testing config files, fetching small reports |
| `docker exec` | Run commands **inside a running container** | Reading files via `cat`, computing checksums, checking processes |
| `docker logs` | Read stdout/stderr captured by the logging driver | Viewing console logs emitted by the application |
| `docker inspect` | Read container metadata and configuration | Verifying mount paths, state, image, logging driver |
| `COPY` in Dockerfile | Add files into an **image during build** | Packaging application code and immutable image assets |
| Bind mount / Docker volume | Attach persistent or shared storage to containers | Files edited frequently, data that must survive recreate |

`docker cp` operates on a **specific container's filesystem**; it does not modify the source image or Dockerfile. If the container is removed and recreated from the old image, changes written only into the old container's writable layer do not carry over to the new container.

## 2. Syntax and Path Resolution

### 2.1. Bidirectional Copy

```bash
# From container to the CLI machine
docker cp CONTAINER:/path/in/container ./path-on-host

# From the CLI machine into container
docker cp ./file-on-host CONTAINER:/path/in/container
```

You can specify either a container name or container ID; `docker container cp` is the full subcommand form of `docker cp`.

```text
docker cp [OPTIONS] CONTAINER:SRC_PATH DEST_PATH
docker cp [OPTIONS] SRC_PATH CONTAINER:DEST_PATH
```

Rules:

- **`CONTAINER:PATH`** denotes a path inside the container; the colon `:` separates container name and path.
- Container paths resolve from the root filesystem `/`. You can write `demo:/tmp/result.txt` or `demo:tmp/result.txt`; in practice, always include the leading `/` for clarity.
- Local paths can be absolute or relative to the current directory of the terminal running the Docker CLI.
- If a local filename contains `:`, specify it explicitly with `./` or an absolute path so it is not parsed as `CONTAINER:PATH`.
- For Windows paths like `C:\...`, match the terminal and Docker context you are using; do not mix Linux and Windows path conventions arbitrarily.
- **The container can be running or stopped.** The key requirement is that the container object still exists; once `docker rm` deletes it, you can no longer copy files from it.

### 2.2. Common Usage Patterns

| Goal | Sample Command | Result |
| --- | --- | --- |
| Retrieve one report | `docker cp app:/work/report.txt ./report.txt` | Local file `report.txt` |
| Copy file into existing directory | `docker cp app:/work/report.txt ./reports/` | `./reports/report.txt` |
| Push config into container | `docker cp ./test.json app:/work/test.json` | File at `/work/test.json` in container |
| Copy entire directory | `docker cp app:/work/reports ./backup/` | If `./backup/` exists, creates `./backup/reports` |
| Copy **contents** of directory | `docker cp app:/work/reports/. ./backup/` | Places items inside `reports` directly into `./backup` |

Before running commands whose destination ends with `/`, ensure the destination directory already exists. `docker cp` **does not automatically create missing parent directories**.

## 3. Full Lab: Copying Out to Host and Back Again

The lab below creates an isolated BusyBox container and synthetic test files. Never touch production data.

### Step 1 — Create a Running Container and a Report File

```bash
docker run -d --name docker-cp-lab busybox:1.36 sleep 3600
docker exec docker-cp-lab mkdir -p /work/reports
docker exec docker-cp-lab sh -c 'echo result=ok > /work/reports/check.txt'
docker exec docker-cp-lab cat /work/reports/check.txt
```

Expected final output:

```text
result=ok
```

`docker exec` is used here solely to **create verifiable source data**. `docker cp` does not require the container to have `cat`, `tar`, or any copy utilities installed.

### Step 2 — Copy the Check File to the Host

```bash
docker cp docker-cp-lab:/work/reports/check.txt ./check-from-container.txt
```

This copies **container → local**. After running, `check-from-container.txt` is created in the terminal's current directory (assuming write permission). Verify its contents:

```bash
cat ./check-from-container.txt
```

In PowerShell, use `Get-Content .\check-from-container.txt` instead of Bash `cat`.

### Step 3 — Copy a Local File Back into the Container

```bash
docker cp ./check-from-container.txt docker-cp-lab:/work/reports/roundtrip.txt
docker exec docker-cp-lab cat /work/reports/roundtrip.txt
```

This copies **local → container**. Because `/work/reports` already exists from Step 1, Docker creates `roundtrip.txt`. Expected content remains `result=ok`.

To guarantee no bytes changed during copy, compare SHA-256 hashes:

```bash
sha256sum ./check-from-container.txt
docker exec docker-cp-lab sha256sum /work/reports/roundtrip.txt
```

Both hashes must match if contents are identical. On Windows, check the host file with `Get-FileHash -Algorithm SHA256 .\check-from-container.txt`. Verifying hashes is especially useful for binary files, large reports, or forensic artifacts.

### Step 4 — Test Copying from a Stopped Container

```bash
docker stop docker-cp-lab
docker ps -a --filter name=docker-cp-lab
docker cp docker-cp-lab:/work/reports/check.txt ./check-from-stopped.txt
```

The container is `exited` yet not removed; `docker cp` can still extract files from its filesystem. This is invaluable after an app crash: `docker exec` cannot run inside a stopped container, whereas `docker cp` can still retrieve log files, configs, or crash dumps as long as those files exist and are accessible.

Once you have collected the evidence, clean up the demo container:

```bash
docker rm docker-cp-lab
```

Keep or remove the host files `check-from-container.txt` and `check-from-stopped.txt` as needed for the exercise; Docker does not delete files already copied out.

## 4. File and Directory Copy Rules: Most Common Pitfalls

Whether the destination path exists, whether the source is a file or directory, and whether a trailing `/.` is appended to a directory source determine where Docker places files. Always verify the target tree beforehand instead of guessing.

### 4.1. Source Is a File

Suppose the source `docker-cp-lab:/work/reports/check.txt` is a file:

| Local Destination | Behavior |
| --- | --- |
| `./result.txt` does not exist, parent directory exists | Creates new file `result.txt` |
| `./result.txt` is an existing file | **Overwrites** the destination file |
| `./backup/` is an existing directory | Places file at `./backup/check.txt` |
| `./missing/` does not exist, ends with `/` | **Error**, because trailing `/` requires an existing directory |
| `./missing/sub/result.txt` and `./missing` do not exist | **Error**, because Docker does not create missing parent directories |

**Never copy test files into paths holding important data without checking first:** `docker cp` silently overwrites files with matching names at the destination. Create a dedicated directory for collected evidence.

### 4.2. Source Is a Directory

Suppose the container has:

```text
/work/reports/
└── check.txt
```

When the destination is an **existing directory**, two commands behave differently:

```bash
# Copies the reports directory itself into the existing backup directory
docker cp docker-cp-lab:/work/reports ./backup/

# Copies items INSIDE reports into backup
docker cp docker-cp-lab:/work/reports/. ./backup/
```

Results:

```text
# Command 1:
./backup/reports/check.txt

# Command 2:
./backup/check.txt
```

These commands illustrate path rules and **cannot run after `docker-cp-lab` was removed in Section 3**. To test them, recreate the container and file as in Step 1 and create a local `backup` directory first.

When the source is a directory and the destination **does not exist** (while its parent does), Docker creates the destination directory and copies the source's **contents** into it. If the destination is already a file, copying a directory into a file fails with an error.

> **Rule to remember:** `/.` at the **end of a directory source path** means "copy only the contents inside." A trailing `/` alone is not equivalent to `/.`.

## 5. Ownership, Permissions, and Symbolic Links

### 5.1. File UID, GID, and Mode

By default, `docker cp` copies directories recursively and tries to preserve permissions, while **ownership is assigned according to the destination side**:

- **Local → container:** new files typically receive `root` UID/GID on the container side.
- **Container → local:** new files typically receive the UID/GID of the local user running `docker cp`.
- The `-a`/`--archive` flag attempts to **preserve source UID/GID** instead of defaulting to the destination; exact results still depend on permissions, user namespaces, rootless Docker, and filesystem behavior.

Examples:

```bash
docker cp -a docker-cp-lab:/work/reports/check.txt ./check-preserve-owner.txt
docker cp -a ./check-from-container.txt docker-cp-lab:/work/reports/preserved.txt
```

**Caution:** these commands require the demo container to still exist. Keeping source UID/GID ownership can prevent a non-root app user from reading/writing copied files, so preserving owner is not always operationally desirable. Inspect ownership with `ls -ln` or `stat` on Linux; on Docker Desktop with Windows/macOS hosts, displayed ownership can be affected by file-sharing layers.

### 5.2. Symbolic Links and `-L`

By default, when `SRC_PATH` is a symbolic link, Docker copies the **link itself**, not the target file's contents. To **follow symlinks in the source path**, use:

```bash
docker cp -L docker-cp-lab:/work/current-report.txt ./actual-report.txt
```

This example assumes `/work/current-report.txt` is a symlink pointing to an actual file. Before using `-L`, inspect where the symlink points to avoid inadvertently reading unintended data. When copying directories containing symlinks, distinguish **link files** from **target files** during verification.

## 6. Copying via Tar Streams Through `stdin`/`stdout`

Besides standard paths, `docker cp` supports `-` to work with **tar archive streams**:

- `docker cp CONTAINER:SOURCE -`: writes a tar archive to **stdout**.
- `docker cp - CONTAINER:DEST_DIR`: reads a tar archive from **stdin** and extracts it into the target container directory.

On Bash/Linux/WSL, you can list archive contents without writing to disk:

```bash
docker cp docker-cp-lab:/work/reports - | tar -tf -
```

To pack multiple local files from `./samples` into existing `/work/reports`:

```bash
tar -cf - -C ./samples . | docker cp - docker-cp-lab:/work/reports
```

These commands require the container and directories to exist beforehand, along with `tar` on the local host. **The container destination path must be a directory** when Docker reads tar from stdin.

Example extracting a single file to filter its content:

```bash
docker cp docker-cp-lab:/work/reports/check.txt - | tar -xOf -
```

`docker cp ... -` **does not output plain raw file text**. It outputs a tar archive, so do not pipe it directly into `grep` or save it as `.txt` without extracting. On older Windows PowerShell versions, binary redirection can corrupt byte streams; use a terminal supporting binary-safe pipes or proper tar tooling.

**Extraction security:** Archives copied from untrusted containers may contain unexpected filenames, permissions, or symlinks. Inspect entries with `tar -tf -`, extract only into isolated directories, and check paths to prevent overwriting or writing files outside the intended folder.

## 7. When Is `docker cp` Appropriate vs. Other Mechanisms?

### 7.1. Collecting Logs or Diagnostic Files After a Failure

Suppose an application writes logs to `/var/log/myapp/diagnostic.log` inside the container filesystem. If the container has stopped:

```bash
docker ps -a
docker cp failed-app:/var/log/myapp/diagnostic.log ./diagnostic.log
```

This works only if `failed-app` still exists and the file is present at that path. When apps log to **stdout/stderr**, `docker logs failed-app` is usually more appropriate. Never assume all Docker logs live inside `/var/log` in the container: logging drivers handle and store console streams at the Docker Engine layer.

### 7.2. Reading Files When the Image Has No Shell

A minimal or distroless image may omit `sh`, `cat`, and `tar`, causing `docker exec CONTAINER sh` to fail. If you know the exact path, `docker cp` can extract the file so you can read it using **host tools**, as long as the container and file remain accessible.

This is very handy for inspecting non-sensitive configs or application-generated reports. Never add shells or debug tools to production images just to copy out a file once.

### 7.3. Copying Files Does Not Replace Volumes or Bind Mounts

`docker cp` is a **one-time** operation: afterward, editing the host file does not update the copy inside the container, and vice versa. For ongoing or durable data:

| Need | Better Mechanism |
| --- | --- |
| Bake code and static assets into the image | Dockerfile `COPY` + image build |
| Share host folder with container during development | Bind mount |
| Persist application data across container deletion/recreation | Named volume or appropriate persistent storage |
| Provide secret files in supported orchestrators/runtimes | Secret/config management with tight permissions |
| Back up a volume | Consistent volume backup procedure with tested restore |
| Extract one specific file from a failed container | `docker cp` |

If a container mounts `/data`, inspect `Mounts` via `docker inspect` to see whether the data resides in a volume or bind mount. `docker cp` **is not a reliable volume backup tool**: Docker has limitations copying from certain user-created mounts, special paths, or pseudo-filesystems such as `/proc`, `/sys`, `/dev`, and `tmpfs`. For consistent backups, use procedures built specifically for your volumes and databases.

### 7.4. Docker Compose

When managing multi-service apps with Compose, the equivalent subcommand accepts a **service name**:

```bash
docker compose cp api:/app/reports/check.txt ./check.txt
docker compose cp ./test-config.json api:/app/config/test-config.json
```

This assumes service `api` and those paths exist appropriately. When a service has multiple replicas, `--index` selects which instance to copy from/to. Regular `docker cp` expects a **specific container name or ID**, so distinguish Compose service names from actual container names.

## 8. Troubleshooting Common Errors and Limitations

| Symptom | Likely Causes to Check | Resolution |
| --- | --- | --- |
| `No such container` | Wrong name/ID; container removed; wrong Docker context | `docker ps -a`, `docker context show` |
| `Could not find the file ... in container` | Wrong path inside container or file not yet created | Verify path, image contents, config, and where app actually writes |
| `No such file or directory` on host | Local source missing, or destination parent folder missing | Check current terminal directory and create destination parent |
| `destination directory must exist` | Destination ends in `/` yet is not an existing directory | Create target directory before copying |
| Files landed in `backup/reports` instead of `backup` | Copied directory source without trailing `/.` | Use trailing `/.` when appropriate; check tree before/after |
| File was overwritten | File with same name already existed at destination | Pick a distinct name, use a clean folder, back up target first |
| `permission denied` | Local/Engine/destination permissions, read-only FS, user namespace | Check `docker info`, permissions, UID/GID, mounts, filesystem type |
| File inside container is owned by `root` | Local → container defaults ownership to destination (`root`) | Check app user, adjust ownership via proper workflow or `-a` intentionally |
| Symlink copied instead of target file | Default does not dereference source symlinks | Inspect with `readlink`; consider `-L` |
| Host file shows garbled tar bytes | Used `docker cp ... -` and treated stdout as plain text | Pipe through `tar` to list or extract archive |
| Remote Docker context copy missing expected file | Confused local path with path on Engine server | Verify file resides on the CLI machine and context is right |
| Cannot copy `/proc` or special mounts | Pseudo-filesystems, tmpfs, and certain mounts are restricted | Use another method, e.g., `docker exec` with reader/tar if available |

To isolate errors quickly, follow this order: **right Docker context → right container → right source path → right destination type (file vs. dir) → sufficient permissions → verify copied contents**. This avoids rebuilding images or editing Dockerfiles when the issue is simply a path mismatch.

## 9. Protecting Evidence and Sensitive Data

Files extracted from a container may contain **tokens, passwords, customer data, internal details, service addresses, and system paths**. Before storing or sharing them:

1. Record which file it is, which container/Engine it came from, and when it was collected.
2. Copy **only the exact file needed for investigation**; avoid copying entire filesystems or secret directories.
3. Save files to a host folder with tight access controls; never commit sensitive reports into repositories or shared public folders.
4. To verify integrity, record the SHA-256 checksum, file size, and collection context; never modify the original evidence copy.
5. For binaries or archives, use appropriate viewers; avoid treating tar streams as text or extracting untrusted archives into directories holding sensitive files.

`docker cp` requires Docker Engine access, which on many setups equates to high privileges on the host. Never open Docker socket access broadly just to copy files, and never test config overrides directly in production containers outside deployment workflows.

## 10. Self-Check Questions and Exercises

### Hands-On Lab

On a permitted Docker Engine:

1. Create container `docker-cp-lab` and `/work/reports/check.txt` as in Section 3. Verify content with `docker exec`.
2. Copy the file to the host, recording its content and SHA-256 hash. Copy it back into the container under a new filename and compare checksums.
3. Create a local directory `backup`. Predict the resulting paths for `docker cp docker-cp-lab:/work/reports ./backup/` vs. `docker cp docker-cp-lab:/work/reports/. ./backup/`. Test and verify the difference.
4. Stop the container, copy the file again while `exited`, and explain why this still works.
5. Run `docker cp docker-cp-lab:/work/reports/check.txt - | tar -tf -` on Bash/Linux/WSL to verify `-` produces a tar archive rather than raw text.
6. Remove `docker-cp-lab`; keep needed evidence files on the host and clean up unnecessary temporary files/folders.

### Conceptual Questions

1. At which stage of the container lifecycle do `docker cp`, `docker exec`, and Dockerfile `COPY` differ?
2. Why can `docker cp` still extract files from an `exited` container while `docker exec` cannot run commands in a stopped container?
3. Explain the difference between `/reports` and `/reports/.` when copying a directory into an existing destination directory.
4. If a file copied into a container is owned by `root` while the application runs as UID 10001, what should you check before fixing it?
5. When copying a symlink, why might the default result differ from the target file? How does `-L` change it?
6. Why can't `docker cp CONTAINER:/file -` be treated directly as plain text lines?
7. Why shouldn't `docker cp` be your sole strategy for backing up database volumes or supplying production service configurations?
8. When using a remote Docker context, is `./backup/check.txt` written on the CLI machine or the Engine server?

## References

- [Docker CLI — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): syntax, container state, file/directory copying, ownership, symlinks, tar streams, and edge cases.
- [Docker CLI — docker compose cp](https://docs.docker.com/reference/cli/docker/compose/cp/): copying by Compose service name and replica index.
- [Docker CLI — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): executing commands in a running container.
- [Docker CLI — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): viewing application stdout/stderr logs.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container metadata, mounts, and state.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): persistent data and volume backup approaches.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): sharing data between host and container.
