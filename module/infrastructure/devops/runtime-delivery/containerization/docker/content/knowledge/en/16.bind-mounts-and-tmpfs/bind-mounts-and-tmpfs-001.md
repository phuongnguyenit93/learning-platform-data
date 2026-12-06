# Bind Mounts Link a Host Path to a Path Inside a Container

## Objectives and Context

In the **Bind Mounts and tmpfs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, learners need to understand why an application in a container can read or write a file located outside the image and the container's writable layer. One of the most common ways to do this is a **bind mount**: attaching a specific path on the machine running Docker to a path in the filesystem seen by the container process.

This knowledge connects directly to Docker Engine, Dockerfiles, images/containers, Compose, data management, security, and deployment troubleshooting. Bind mounts are very useful in development (synchronizing source code), when reading configuration files, or when integrating host directories. However, they can also expose host data, obscure files inside an image, and cause deployments to fail when moved to another machine.

After this lesson, you will be able to:

1. Accurately explain the relationship between the **source on the Docker host** and the **target inside the container**.
2. Use `docker run --mount type=bind,...` or `docker run -v host:container[:options]` with the correct syntax and understand the difference when the source does not exist.
3. Verify **bidirectional** file changes between the host and the container, and understand the data lifecycle after stopping or removing a container.
4. Explain the phenomenon where a bind mount **obscures image content** at the mount target and distinguish it from deleting files.
5. Distinguish among bind mounts, Docker-managed volumes, the writable layer, and `tmpfs`, and choose the right storage type for a workload.
6. Design least-privilege mounts with `readonly`/`:ro`, manage UID/GIDs, and avoid mounting sensitive directories or the Docker socket by mistake.
7. Define bind mounts in Compose, and understand relative path constraints, Docker Desktop, and remote Docker daemons.
8. Troubleshoot source path errors, access permissions, file/directory source mismatches, SELinux, and actual mount state using `docker inspect`.

> **Rule:** A bind mount does not "copy a host directory into the image." It makes a path on the **Docker daemon host** appear at a location inside the **container**. When the mount allows writing, changes at that location can directly modify host data.

## 1. What Is a Bind Mount?

Suppose a Linux machine running Docker has a directory `/home/dev/site` containing:

```text
/home/dev/site/
├── index.html
└── assets/
    └── logo.svg
```

You run:

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/site,target=/usr/share/site,readonly \
  alpine:3.22 ls -la /usr/share/site
```

Inside the container, `/usr/share/site` is the **mount target**. The files that the process sees there come from the **host source** `/home/dev/site`. Because the mount has the `readonly` option, the process cannot write through this mount under the applied mount permissions.

```mermaid
flowchart LR
    H["Docker daemon host<br/>/home/dev/site<br/>index.html, assets/"] -->|"Bind mount"| T["Container filesystem<br/>/usr/share/site"]
    T --> P["Process in container<br/>reads index.html"]
    P -. "Writes when mount is rw<br/>and permissions allow" .-> H
    I["Image layers / writable layer"] -. "Content at target is obscured<br/>while mounted" .-> T
```

If you omit `readonly` and file permissions allow, the container can create, modify, or delete files in `/usr/share/site`; the host will see the results in `/home/dev/site`. Modifying a file on the host also makes the container see the new content when it reads the file again. This is **the same data accessed via two paths**, not a one-way sync mechanism.

### 1.1. Four Components to Identify

| Component | Example | Question |
| --- | --- | --- |
| **Source** | `/home/dev/site` | Which path on the host holds the data? |
| **Target / destination** | `/usr/share/site` | Where does the container see the data? |
| **Mode** | `rw` or `readonly` | Is the container allowed to write through the mount? |
| **Docker daemon** | Linux Docker Engine / VM / remote host | On which machine does the source actually reside? |

Confusing the **CLI client** with the **Docker daemon** is a subtle cause of errors: if you control a remote Docker daemon, the bind source path is interpreted on the **daemon host**, not automatically on the machine where you type the CLI command.

### 1.2. A Bind Mount Is Neither an Image Layer Nor a Docker Volume

In Docker, image layers are used to build the root filesystem; a container usually has its own writable layer; whereas a bind mount replaces the container's view at a path with host data.

| Mechanism | Data source | When the container is removed | Level of host dependency |
| --- | --- | --- | --- |
| **Image layer** | Image artifacts from build/registry | The image can still exist | Depends on image reference/digest, not on a fixed host data path |
| **Container writable layer** | Container's own writable layer | Usually removed along with the container | Managed by Docker Engine |
| **Bind mount** | File/directory path on the host | Source data on the host remains | **High**; depends on host paths, permissions, and filesystem |
| **Named volume** | Storage managed by a Docker volume driver | Usually exists independently until removed | Less tied to application paths on the host, though the backend still has constraints |
| **`tmpfs`** | Temporary filesystem on Linux | Does not persist after the mount is torn down | Ephemeral data; consumes memory/swap resources depending on the platform |

There is no single "best" choice for all data. Bind mounts are convenient for editing files directly on the host; named volumes are usually suitable for application data whose lifecycle should be managed by Docker; `tmpfs` fits temporary files that do not need to be saved; image layers fit immutable artifacts.

## 2. `--mount` and `-v` / `--volume` Syntax

The Docker CLI supports two ways to configure a bind mount when creating a container.

### 2.1. `--mount type=bind`: Explicit Attribute Declaration

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/site,target=/usr/share/site \
  alpine:3.22 ls /usr/share/site
```

General syntax:

```text
--mount type=bind,source=<absolute-host-path>,target=<absolute-container-path>[,readonly]
```

Here `source` can be shortened to `src`, and `target` to `dst` or `destination`. `readonly` is equivalent to `ro`. If `readonly` is not specified, a bind mount **allows writing at the mount level by default**, although filesystem permissions may still block operations.

With Linux Docker Engine, the source should be an absolute path that already exists on the daemon host. `--mount type=bind` **usually fails with an error if the source does not exist**, rather than silently creating a new directory. This is advantageous for strict deployments.

### 2.2. `-v` / `--volume`: Shorthand Form

```bash
docker run --rm \
  -v /home/dev/site:/usr/share/site:ro \
  alpine:3.22 ls /usr/share/site
```

Syntax:

```text
-v <absolute-host-path>:<absolute-container-path>[:options]
```

`-v /home/dev/site:/usr/share/site:ro` is a bind mount because the source part is an **absolute host path**. In contrast, `-v site-data:/usr/share/site` is a **named volume** called `site-data`, not a bind mount to a host directory named `site-data`.

**Important difference when the source is missing:**

- With `--mount type=bind,source=/path/missing,target=/data`, Docker normally returns an error because the bind source does not exist.
- With `-v /path/missing:/data`, Docker may **automatically create the host directory `/path/missing`**. A typo in the path can silently create an empty directory, causing the application to see empty data at the mount target.
- Newer features, depending on the version, may offer ways to explicitly request source creation even with `--mount`; you should not assume `--mount` automatically creates directories unless configured to do so.

Therefore, in scripts that control data, prefer `--mount` plus a step that **checks that the path exists and has the right type** before running.

### 2.3. Mounting a Single File or an Entire Directory?

A bind mount can take **a single file** or **a directory** as its source. The types of the source and target must be compatible. Example with a configuration file:

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/app-config.yaml,target=/etc/myapp/config.yaml,readonly \
  alpine:3.22 cat /etc/myapp/config.yaml
```

The example only works when the host file exists, the target path is valid in the container, and the appropriate parent directories are present. When mounting a host file while specifying a directory as the target or vice versa, you will commonly see an error like `not a directory`. With `-v`, a file source mistyped as a **non-existent** path may be created as a **directory**, leading to a target type mismatch error.

Do not try to work around this by renaming files inside the container before checking the source on the host. Check:

```bash
test -f /home/dev/app-config.yaml
test -d /home/dev/site
```

These `test` commands are meant for a shell on the exact Linux host holding the source; if the Docker daemon is remote, you must check on the daemon host.

### 2.4. Syntax Comparison Table

| Intent | `--mount` | `-v` |
| --- | --- | --- |
| Writable directory bind | `type=bind,source=/host/src,target=/app/src` | `/host/src:/app/src` |
| Read-only bind | `type=bind,source=/host/cfg,target=/app/cfg,readonly` | `/host/cfg:/app/cfg:ro` |
| File bind | `type=bind,source=/host/a.txt,target=/app/a.txt` | `/host/a.txt:/app/a.txt` |
| Named volume (not a bind) | `type=volume,source=appdata,target=/data` | `appdata:/data` |
| Source does not exist | Usually fails with an error | May create a host directory |
| Propagation/recursion options | Has bind-specific fields as supported by the Engine | Some suffix options, not strictly equivalent |

Avoid passing a path containing commas or colons directly into complex option strings without checking how the CLI parses them; on Windows/Docker Desktop, use path syntax appropriate for your shell and file-sharing mechanism.

## 3. Runtime Behavior: Bidirectional Read/Write and Data Lifecycle

A bind mount **does not automatically make a copy** of the source files. When an application opens `/workspace/data/message.txt` inside the container, the operation goes to the data at the mounted source path.

### 3.1. Host Changes Appear in the Container

If the host writes a file:

```bash
printf 'host-version-1\n' > /home/dev/site/message.txt
```

and the container has `/home/dev/site` bind-mounted at `/workspace/data`, a process reading `/workspace/data/message.txt` will see the corresponding content. When the host updates the file and the container re-opens and reads it, it can pick up the new content without rebuilding the image.

This is very convenient during development, but an application may cache the file, keep an old file descriptor open, or only read configuration on startup. **The filesystem reflecting new data does not guarantee that the process will reload configuration automatically.**

### 3.2. Container Changes Appear on the Host

With a read-write mount and suitable permissions:

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/site,target=/workspace/data \
  alpine:3.22 \
  sh -c 'printf "from-container\n" > /workspace/data/message.txt'
```

The host will see `/home/dev/site/message.txt` containing the new content. When the container deletes a file inside the mount, the file on the host can also be deleted; **that is not merely deleting a temporary container file**.

### 3.3. Stopping or Removing a Container Does Not Delete the Source Directory

`docker stop` stops the container, `docker rm` removes the container and its writable layer, while the **bind mount source** file or directory **remains on the host**. Docker does not delete `/home/dev/site` by default just because the container was removed.

Conversely, if the host deletes or alters the source, the container may encounter errors reading the file or receive different data; the exact effect depends on the mount type, open file descriptors, and the host filesystem. A bind mount **is not a backup mechanism** and does not copy data to another host on recreate.

### 3.4. One Source, Multiple Containers: Concurrency Considerations

Two containers can both mount `/home/dev/site` in `rw` mode. Both access **the same host data**, not two independent copies. If they write to the same file, race conditions, lost updates, or inconsistent data can occur. Docker does not automatically provide transaction locking or application synchronization for bind mounts.

For databases and transactional data, only use storage and access models supported by the database; do not arbitrarily share database files across multiple containers merely because they can bind the same source.

## 4. Bind Mounts Obscure Image Content at the Mount Point

Suppose a Dockerfile pre-creates `/app/data/default.txt` in the image:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /app/data \
    && printf 'default-from-image\n' > /app/data/default.txt
CMD ["sh"]
```

When running the image **without a mount**, the container sees `default.txt`. However, if you bind an empty host directory onto **`/app/data` itself**, the host directory becomes what the container sees at that location. `default.txt` in the image is **obscured**, not deleted from the image layer.

```mermaid
flowchart TB
    I["Image filesystem<br/>/app/data/default.txt"] --> M["Container view: /app/data"]
    H["Host directory: /srv/appdata<br/>initially empty"] -->|"Bind mount /srv/appdata:/app/data"| M
    M --> V["Inside container:<br/>default.txt is not visible"]
    I -. "Original file still exists in the image" .-> V
```

If you remove the mount by **creating a new container** from the same image without mounting a source onto `/app/data`, the original file reappears in the container's view. The mounts of an already-created container are not configuration that you can arbitrarily drop or change with a `docker exec` command; you usually have to recreate the container with the new mount configuration.

### 4.1. Bind Mounts vs. Docker Volume Initial Data Copying

When Docker attaches an **empty Docker-managed volume** to a path in an image that already contains data, Docker normally **copies that data into the new volume** via the volume population mechanism (unless `volume-nocopy` is used). **A bind mount does not automatically copy image content to the host source.**

| Mount source at `/app/data` | Source initially empty | What the container sees |
| --- | --- | --- |
| No mount | Not applicable | `default.txt` from the image |
| Bind an empty host directory | Yes | Empty host directory; image file is obscured |
| New empty named volume | Yes | Usually receives a copy of `default.txt` from the image |
| Named volume with `volume-nocopy` | Yes | Empty volume; image file is obscured |
| Bind a host directory already containing `custom.txt` | No | `custom.txt` from the host; image file is not automatically shown |

Therefore, when an application "loses" a configuration file after enabling a bind mount, the first thing to check is **whether the target obscures a directory containing the original file**. Do not delete the image or volume to fix it before identifying the data source.

### 4.2. Do Not Treat a Mount as a One-Time Sync Mechanism

A bind mount generally reflects the source data at the mount point while the container runs. It does not automatically import data from the image to the host, nor does it automatically create backups. With a **single-file bind mount**, if the host updates the file by writing a temporary file and then performing a **rename to replace the old file**, the mount may continue pointing to the old object (the mounted inode/object) rather than following the new path name; behavior depends on the filesystem/OS. If an application needs hot-reload for files replaced via atomic rename, examine the mount mechanism and how the application watches files carefully; mount the parent directory when appropriate.

## 5. Lab A — Verifying Bidirectional Bind Mounts

**Requirements:** Docker Engine running Linux containers, CLI allowed to connect to the **local** Docker daemon, permission to create directories in a test workspace, and ability to pull `alpine:3.22` if the image is not already present. The following commands are for Bash on a Linux host. On Docker Desktop, you must use appropriate file-sharing paths; do not copy Bash syntax verbatim into PowerShell.

**Safety rules:** Only create a new `bm01-host` directory inside the practice directory you own. Do not use `/`, `/etc`, someone else's `/home`, or any directory containing important data as the source. If `bm01-host` already exists and has data, **do not overwrite it**; pick a separate lab name before running.

### 5.1. Prepare the Source on the Host

```bash
# Run from the lab working directory; verify Docker context points to the right host.
docker context show
docker version

mkdir -p ./bm01-host
printf 'version=host-1\n' > ./bm01-host/state.txt
test -d ./bm01-host
test -f ./bm01-host/state.txt
cat ./bm01-host/state.txt
```

`./bm01-host` is a shell relative path. With the Docker CLI in Bash, `"$(pwd)/bm01-host"` produces an absolute path to pass to `--mount`:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 \
  sh -c 'cat /data/state.txt'
```

Expected output: `version=host-1`. Docker does not copy the file into the image; the container reads the file from the bind mount at `/data`.

### 5.2. Write from the Container and Inspect Immediately on the Host

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 \
  sh -c 'printf "version=container-2\n" > /data/state.txt; \
         printf "new-file\n" > /data/created.txt; \
         ls -la /data'

# Check on the host after the --rm container has been removed:
cat ./bm01-host/state.txt
cat ./bm01-host/created.txt
```

Expected result: `state.txt` becomes `version=container-2`, and `created.txt` contains `new-file`. Removing the container with `--rm` does not delete either file from the host directory.

### 5.3. Keep the Container Running and Edit the File from the Host

```bash
docker run -d --name bm01-live \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 sleep 600

docker exec bm01-live cat /data/state.txt
printf 'version=host-3\n' > ./bm01-host/state.txt
docker exec bm01-live cat /data/state.txt
```

Expected result: the second read inside the container prints `version=host-3`. You have just demonstrated **bidirectional** data access: writing from the container affects the host (step 5.2), and writing from the host affects the container (step 5.3).

### 5.4. Inspect the Mount Recorded by Docker Engine

```bash
docker inspect bm01-live \
  --format '{{json .Mounts}}'

docker inspect bm01-live \
  --format '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}} RW={{.RW}}{{println}}{{end}}'
```

For this lab, the expected output includes `Type=bind`, `Destination=/data`, `RW=true`, and `Source` pointing to the `bm01-host` directory on the daemon host. This is **better evidence** than inferring from an `ls` command inside the container.

### 5.5. Stop and Remove the Container; Host Data Persists

```bash
docker stop bm01-live
docker rm bm01-live

test -f ./bm01-host/state.txt
test -f ./bm01-host/created.txt
cat ./bm01-host/state.txt
```

`docker rm` only removes the demo container; it **does not** delete the `./bm01-host` source. Only remove the lab directory after verifying the exact path and confirming you no longer need the data:

```bash
# Apply ONLY to the demo directory you created; DO NOT run on any other path.
ls -la ./bm01-host
# rm -r -- ./bm01-host
```

To avoid irreversible deletion, the `rm` line is left **commented out** and is not required for the learner to run.

## 6. Lab B — Read-Only Mode and Permission Limits

### 6.1. Mount the Source `readonly`

Still using `./bm01-host` from section 5:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data,readonly" \
  alpine:3.22 \
  sh -c 'cat /data/state.txt; \
         if printf "blocked\n" > /data/forbidden.txt; then \
           echo "UNEXPECTED: write succeeded"; \
         else \
           echo "EXPECTED: write denied"; \
         fi'
```

Expected behavior: the file can be **read**, while creating `forbidden.txt` **fails** because the mount is read-only. The shell may print `Read-only file system`. The overall exit code of the command may still succeed because the `else` branch actively handles the error; the `EXPECTED` message is the evidence in this exercise.

The `-v` form equivalent in intent:

```bash
docker run --rm \
  -v "$(pwd)/bm01-host:/data:ro" \
  alpine:3.22 ls /data
```

When using `readonly`, verify the **actual mount permissions** via `.Mounts[].RW`. Do not confuse the read-only mount option with `docker run --read-only`, because `--read-only` sets the container's **root filesystem** to read-only, which does not force all attached bind mounts to be read-only.

### 6.2. Write Denial Does Not Mean Absolute Protection

If a container has a read-only bind mount to `/data` but also has another read-write bind mount to the same host area via another path, or is granted access to the Docker socket or full host privileges, the process may still have other avenues to modify the data. `readonly` is only **an access constraint through that specific mount**.

For applications that only need to read configuration, mount the configuration file with `:ro`, run as an unprivileged user, and avoid mounting an entire directory that also contains unnecessary private keys or secrets.

### 6.3. Testing a Non-Existent Source

To observe the error without touching real data, choose a **non-existent** path inside the lab directory:

```bash
if [ -e ./bm01-host/absent-source ]; then
  echo 'Skip: path already exists, choose another name'
else
  docker run --rm \
    --mount "type=bind,source=$(pwd)/bm01-host/absent-source,target=/missing" \
    alpine:3.22 true
fi
```

With `--mount type=bind` as above, Docker is expected to report an error like `bind source path does not exist`. This helps catch path typos. **Do not** switch to `-v` just to make the error go away, because `-v` can automatically create an empty host directory and hide the root cause.

## 7. Lab C — Bind Mounts Can Obscure Image Content

### 7.1. Create an Image with a Default File

Create a directory `bm01-image/` containing a `Dockerfile`:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /app/data \
    && printf 'seed-from-image\n' > /app/data/default.txt
CMD ["sleep", "600"]
```

In the parent directory:

```bash
docker build -t local/bm01-image:1.0 ./bm01-image

# Without mount: the file exists in the image.
docker run --rm local/bm01-image:1.0 \
  cat /app/data/default.txt
```

Expected output: `seed-from-image`.

### 7.2. Bind an Empty Host Directory to the Same Path

```bash
mkdir -p ./bm01-empty-host
test -d ./bm01-empty-host

docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-empty-host,target=/app/data" \
  local/bm01-image:1.0 \
  sh -c 'if [ -e /app/data/default.txt ]; then \
           echo "unexpected-file"; \
         else \
           echo "image-file-is-obscured"; \
         fi'
```

Expected output: `image-file-is-obscured`. **The file was not deleted from the image**: running again without the mount still shows `default.txt`. If the host source is not actually empty or already contains a file with the same name, the result may differ; use only a new lab directory.

### 7.3. Verify the Original File Still Exists in the Image

```bash
docker run --rm local/bm01-image:1.0 cat /app/data/default.txt
docker image inspect local/bm01-image:1.0 --format '{{.Id}}'
```

This is the essential difference between a **file obscured by a mount** and a **file deleted from an image layer**. After the lab, only remove the test image when you are sure no containers still need it:

```bash
docker image rm local/bm01-image:1.0
```

If `bm01-empty-host` contains data, inventory and clean it up using the same safety rules as in section 5.

## 8. Which Host Does the Path Belong To? Docker Context, Remote Daemons, and Docker Desktop

### 8.1. The Docker CLI Does Not Necessarily Run on the Host Holding the Data

The Docker CLI sends commands to the Docker daemon according to the Docker context/endpoint. If the daemon is on `server-b` while the CLI is on `laptop-a`:

```mermaid
flowchart LR
    A["Laptop A<br/>Docker CLI<br/>/home/alice/project"] -->|"Docker API / context"| B["Server B<br/>Docker daemon"]
    B --> C["Bind source on Server B:<br/>/srv/project"]
    C --> D["Container on Server B:<br/>/app/project"]
    A -. "Laptop directory is not automatically<br/>synced to server" .-> C
```

The path `source=/srv/project` is resolved by the Docker daemon on **server-b**. `source="$(pwd)/project"` is expanded by **laptop-a's shell** before being sent to the daemon; if server-b does not have the corresponding path, Docker will fail or accidentally mount a different directory that happens to share the same name on the server.

Before running:

```bash
docker context show
docker context ls
docker info --format '{{.Name}} / {{.OSType}}'
```

If the context points to a remote Docker daemon, verify the source path **on the daemon host itself** or switch to a deployment strategy with suitable storage/volumes. Do not use local paths without verifying the target host. And do not try to use bind mounts to "upload source code over the network": it is not a build-context transfer or file synchronization mechanism.

### 8.2. Docker Desktop: The Daemon Runs Inside a Linux VM

On macOS/Windows, Docker Desktop typically runs the Linux Docker Engine inside a VM and provides a **file sharing** mechanism to attach paths from the user's machine into Linux containers. Therefore:

- Bind mounts from host directories can still work even though the daemon actually runs inside a Linux VM.
- The source must lie within an area permitted for sharing by Docker Desktop, and path syntax depends on the terminal (PowerShell, CMD, WSL, Bash).
- Access performance for large numbers of small files can differ from a native Linux filesystem; consider named volumes for caches/dependencies or database data where appropriate.
- If you see `Mounts denied`, `permission denied`, or data not reflecting as expected, check file sharing settings, WSL integration, file permissions, and the active context.

For example, Bash/WSL `$(pwd)` does not have the same syntax in PowerShell. In PowerShell, you may need syntax such as:

```powershell
$source = (Get-Location).Path
docker run --rm --mount "type=bind,source=$source,target=/workspace,readonly" alpine:3.22 ls /workspace
```

This example depends on the shell/path and on Docker Desktop already being configured to share that path; do not treat it as a universal command for every Windows host. With Linux containers running under WSL 2, where the source code is stored (the Linux filesystem or the Windows filesystem) also affects I/O performance and file change notifications.

### 8.3. Bind Mounts Are Less Portable Across Hosts

Suppose Compose on machine A mounts `/srv/app/config`, but machine B has not created this directory yet. When moving the container to B, the image does not carry `/srv/app/config` with it. The container may fail to start or end up using an empty directory if the configuration allows Docker to auto-create the source.

Therefore, a deployment using bind mounts should clearly document:

1. Which hosts must have the source path?
2. Who creates the source path and sets ownership/permissions?
3. Where does the initial data come from?
4. What will backup/restore do if a node or disk fails?
5. What impact do SELinux/AppArmor policies or read-only mounts have?
6. Is there a rollback plan if the source contains a schema/config for a different image version?

For multi-host clusters requiring flexible scheduling, consider centralized volume drivers/storage, object storage, external databases, or appropriate config/secret distribution mechanisms instead of relying on the exact same host path on every node.

## 9. Declaring Bind Mounts in Docker Compose

Compose helps describe the data sources serving each service. It **does not turn a bind mount into a Docker-managed volume**; the source remains a path on the host executing the workload.

### 9.1. Short Syntax and Long Syntax

Example `compose.yaml` in the project directory, where `./bm01-host` already exists:

```yaml
services:
  inspect-data:
    image: alpine:3.22
    command: ["sh", "-c", "cat /workspace/data/state.txt && sleep 600"]
    volumes:
      - ./bm01-host:/workspace/data:ro
```

Here `./bm01-host` is a **relative host path**, while `/workspace/data` is an **absolute path inside the container**. The `:ro` form blocks writing through the mount. Compose normally resolves relative bind sources against the directory of the primary Compose file / project base path according to Compose rules; if using multiple `-f` flags or `--project-directory`, inspect the resolved configuration instead of assuming it uses the current working directory.

The equivalent using long syntax can be written more explicitly:

```yaml
services:
  inspect-data:
    image: alpine:3.22
    command: ["sh", "-c", "cat /workspace/data/state.txt && sleep 600"]
    volumes:
      - type: bind
        source: ./bm01-host
        target: /workspace/data
        read_only: true
        bind:
          create_host_path: false
```

`create_host_path: false` helps avoid unintentionally auto-creating the source directory in Compose implementations that support this field. Short syntax auto-creates missing paths for backward compatibility; thus long syntax is more useful if a pipeline needs to **fail early when data is missing**.

### 9.2. Inspect Configuration Before Creating Containers

```bash
docker compose config
docker compose up -d
docker compose ps

# Use only while the service is running:
docker compose exec inspect-data ls -la /workspace/data
```

`docker compose config` shows the interpolated/normalized configuration, which is useful for catching wrong host paths. After starting, use the actual container ID to inspect `.Mounts`:

```bash
cid="$(docker compose ps -q inspect-data)"
if [ -n "$cid" ]; then
  docker inspect "$cid" --format '{{json .Mounts}}'
fi
```

When finished with the lab, stop the service:

```bash
docker compose down
```

`down` does not delete files in the bind source `./bm01-host`; **do not** use `down -v` as a way to clean up a host bind directory, because `-v` is scoped to Docker volumes, not deleting bind mount sources.

### 9.3. `volumes:` on a Service Does Not Automatically Mean Named Volumes

In Compose:

```yaml
services:
  app:
    image: alpine:3.22
    volumes:
      - ./src:/app/src:ro    # bind mount
      - appdata:/app/data    # named volume

volumes:
  appdata: {}
```

`./src` points to a host directory; `appdata` is a **volume name**. They are declared under the same `services.*.volumes` key but have different storage mechanisms and lifecycles. Do not confuse `docker compose down -v` (which can remove named/anonymous volumes) with Docker cleaning up `./src`.

### 9.4. Bind Mounts When Using Compose with Remote Platforms

Relative paths are best suited for deployments on a local machine where Compose can check the project directory. Some environments deploying to non-local backends restrict relative host paths and may reject them. When running against a remote Docker context, the source must still exist on the **daemon host**; check `docker compose config`, adapter/version behavior, and the actual host.

For production, do not treat `./config` in a Git repository as proof that all deploy nodes have those exact file contents. CI/CD must include separate steps to deliver/attach configuration and verify access permissions.

## 10. Bind Mount Security: Limiting Host Data That Can Be Modified

A bind mount **opens an access window** from the container into the host filesystem. Depending on permissions and mode, processes inside can read, modify, delete, or create files in the host source. Even when the process inside the container is non-root, access still depends on UID/GID, user namespaces, Linux capabilities, and host security policies.

### 10.1. Principle of Least Privilege

- Mount **only the exact file/directory** the application needs, rather than mounting `/`, `/etc`, home directories, or an entire sensitive workspace.
- Use `readonly`/`:ro` for configs, public certificates, reference data, and source code that does not need to be modified.
- Run as an unprivileged user where appropriate; restrict Linux capabilities and avoid `--privileged`.
- Do not mount the **Docker socket** `/var/run/docker.sock` into untrusted containers; controlling a rootful Docker daemon can be equivalent to very high privileges on the host.
- Control UID/GIDs, ACLs, SELinux/AppArmor, and parent directory permissions rather than defaulting to `chmod 777`.
- Do not leave private secret files in the same bind directory broadly mounted for an application that only needs a single config file.
- Do not use bind mounts as a method to share data between workloads of different trust levels without clear isolation.

### 10.2. `:ro` Differs from Root Filesystem `--read-only`

```bash
# Read-only bind mount; the root filesystem may still be writable elsewhere.
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data,readonly" \
  alpine:3.22 cat /data/state.txt

# Read-only root filesystem, yet the bind mount can still be RW if allowed.
docker run --rm --read-only \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 sh -c 'echo from-ro-rootfs > /data/rw-check.txt'
```

The second command creates **a real file on the host** `bm01-host/rw-check.txt` when permissions allow, even though the container's root filesystem is read-only. Use only with the lesson's demo directory. If you want both the rootfs and bind data to be read-only, use `--read-only` **and** `readonly` on the respective mount; then provide specific writable areas (`tmpfs` or a volume) when the application requires them.

### 10.3. UID/GID and Host Permissions

For example, the host has `/srv/private-data` owned by `root:root` with mode `0700`. A container running as UID `10001` and bind-mounting this source to `/data` may **not be able to read it**, even with an `rw` mount. Adding `:rw` does not grant Linux filesystem permissions.

Conversely, a container running as default root on a rootful daemon may be able to modify many host files inside a bind source, depending on security settings. Do not rely on the assumption that container root is always completely isolated from the host.

Inspection commands when permitted:

```bash
# On the Linux host:
stat -c '%u:%g %a %n' ./bm01-host

# Inside a container using Alpine:
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data,readonly" \
  --user 10001:10001 alpine:3.22 \
  sh -c 'id; ls -ld /data; ls -la /data'
```

`--user` sets the process credentials; it **does not automatically chown the host source**. If using rootless Docker or `userns-remap`, the UID/GID inside the container can map to a **different** UID/GID on the host; you must check the active mapping mechanism.

### 10.4. SELinux and `:z`, `:Z` on SELinux-Enabled Hosts

On Linux with SELinux enforcing, a bind mount may be denied even if Unix modes and UID/GID appear right. Docker supports relabeling options for bind mounts using the `-v` form:

```text
-v /host/path:/container/path:z   # label for shared content per policy
-v /host/path:/container/path:Z   # private label for a single container per policy
```

**Warning:** Relabeling can **change SELinux labels of files/directories on the host** and affect other services. Do not apply `:z` or `:Z` to system paths such as `/home`, `/usr`, `/etc`, or shared sources that have not been evaluated. Support details and behavior vary by OS, Docker Engine/Compose/Swarm, and mount syntax; check platform documentation and policy before using.

On hosts without SELinux enabled, `Permission denied` errors should normally be investigated via UID/GID, ACLs, read-only mounts, or AppArmor/other security mechanisms rather than applying unnecessary relabeling.

### 10.5. Sensitive Paths, Symlinks, and Trust Boundaries

When CI receives a source path constructed from user-supplied variables or an untrusted config file, verify that the path has been normalized/resolved and lies within an allowed directory. If the source points through a symlink to another directory, the system may mount unintended data. Do not let users arbitrarily pick any host directory to mount into a writable container.

A container that only needs `/etc/myapp/config.yaml` should not be given all of `/etc` from the host. A build that needs to read project source code should not have all of `$HOME` mounted, where SSH keys and Docker credentials live. A read-write workspace bind mount in a CI system processing untrusted PRs could allow build code to modify files on the runner; use proper runners and isolation.

## 11. Advanced Options: Mount Propagation and Recursive Mounts

In typical usage, mounting a single file or directory is enough. On Linux, there are additional features related to **mounts created inside the source or container**. They are useful for specialized mount-management systems but can increase complexity and host access scope.

### 11.1. Bind Propagation

Docker supports propagation modes for bind mounts in suitable Linux environments, such as `rprivate`, `private`, `rshared`, `shared`, `rslave`, and `slave`. The core idea:

- **Private/rprivate:** mount events on one side do not automatically propagate to the other side across related propagation groups.
- **Shared/rshared:** mount events can propagate bidirectionally according to Linux shared mount tree rules.
- **Slave/rslave:** mount events can propagate from master to slave, but not in reverse.

By default, Docker bind mounts usually use `rprivate`. You do not need to change propagation for normal file reading/writing. Only consider other modes when an application genuinely operates **nested mount points**, has the required kernel privileges, and the consequences have been evaluated.

```text
--mount type=bind,source=/host/path,target=/container/path,bind-propagation=rprivate
```

The example above illustrates the option, **not an instruction to enable shared mounts**. Propagation depends on the host's mount tree state and Docker/Linux support; Docker Desktop file-sharing mechanisms typically do not behave like native bind propagation.

### 11.2. Recursive Read-Only

When a bind source contains **submounts**, a read-only parent mount does not always apply identically to all submounts across all configurations and kernels. Docker Engine has `bind-recursive` options in supported versions; enforcing recursive read-only depends on kernel support (Linux 5.12+ for the corresponding mechanism).

For sensitive data, do not look only at `RW=false` on the parent mount and conclude every submount underneath is equally protected. If an application must block writes across an entire complex tree, inspect the kernel, Docker Engine, the mount table inside the container, and test writes in a controlled manner.

**Rule for beginners:** Do not use `--privileged`, `rshared`, recursive binds, or complex mount namespaces just to fix a "file not found" error. Most use cases simply need the source to exist, the target to be right, and the mode to match.

## 12. Systematic Bind Mount Troubleshooting

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `invalid mount config for type "bind": bind source path does not exist` | Wrong source, not created yet, or located on the **CLI machine** rather than the daemon host | `docker context show`; verify source on the daemon host |
| `not a directory` / `is a directory` | Mounting a file onto a directory or vice versa; `-v` accidentally created a directory for a missing file source | Check file/directory types of source, target, and Dockerfile |
| Container cannot see a file built into the image | Bind mount obscures the directory at the target | `docker inspect ... .Mounts`; test a new container without the mount |
| Mount appears empty even though host has data | Wrong host/context, wrong source, or different paths | Inspect `.Mounts[].Source`; check the daemon host |
| Host files modified unexpectedly | `rw` mount allows container to write/delete | Audit source; switch to `readonly` if only reading is needed |
| `Read-only file system` on write | `ro` bind, `--read-only` rootfs, or nested read-only mount | Check `.Mounts[].RW`, `ReadonlyRootfs`, and mount table |
| `Permission denied` despite `RW=true` | UID/GID, ACLs, SELinux/AppArmor, user namespaces | Check credentials and permissions on both sides |
| App sees stale file after host updates config | App caches the file, or single-file mount replaced via atomic rename | Check refresh/reload and file vs. directory mount |
| Windows host reports `Mounts denied` | Docker Desktop file sharing / path permissions | Check share settings, WSL, shell, and container mode |
| Compose creates an unexpected empty directory | Short syntax or `-v` auto-created a wrong source | Use long syntax `create_host_path: false` and `test -d` preflight |
| `docker diff` does not show new files in bind | Data resides outside the container's writable layer | Check `.Mounts`; inspect the host source directly |
| Container A writes, Container B does not see it | Two containers mount different sources or app caches | Compare `.Mounts`, resolved paths, and caches |
| Same build/run behaves differently across environments | Remote daemon, Docker Desktop, UID mapping, or mount policy differs | Compare Docker context, OS, Engine, user namespace, and mounts |
| `No space left on device` in bind | Host filesystem holding source is out of space/inodes/quota | `df -h`, `df -i`, host metrics, and quotas |
| Host file ownership changed unexpectedly | Container has chown capability on bind source; userns/rootless mapping | Audit process, check UID/GID, and restrict privileges |

### 12.1. Procedure to Inspect State Before Fixing

```bash
# 1. Which Docker daemon is the CLI talking to?
docker context show
docker version
docker info --format '{{.Name}} / {{.OSType}}'

# 2. Container and actual mounts:
docker ps -a
docker inspect <container-id> --format '{{json .Mounts}}'

# 3. Is the root filesystem configured as read-only?
docker inspect <container-id> \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

# 4. Application logs:
docker logs --tail 100 <container-id>
```

`<container-id>` is a placeholder; replace it with an actual ID or name. If the container failed to start because the bind source did not exist, **no container was created** to inspect; in that case, check the `docker run` command, Compose configuration, and host path first.

In `.Mounts`, focus on `Type`, `Source`, `Destination`, `RW`, and `Propagation` if present. For a named volume, `Type=volume`; for a bind mount, `Type=bind`. Data in `.Mounts` is **more reliable runtime configuration evidence** than guessing from directory names in a Dockerfile.

### 12.2. Root-Cause Determination Flowchart

```mermaid
flowchart TD
    A["App cannot read/write the expected file"] --> B["Check Docker context,<br/>daemon host"]
    B --> C["docker inspect .Mounts"]
    C --> D{"Are Type, Source, Destination<br/>correct?"}
    D -- "No" --> E["Fix host path, Compose,<br/>target, and source type"]
    D -- "Yes" --> F{"Is file obscured or<br/>missing on host?"}
    F -- "Yes" --> G["Check image defaults,<br/>host data, and mount target"]
    F -- "No" --> H{"Do RW / mode / UID:GID<br/>allow access?"}
    H -- "No" --> I["Check ro, ACLs,<br/>SELinux/userns"]
    H -- "Yes" --> J["Check application cache,<br/>reload, and concurrent access"]
    E --> K["Retry with a lab source<br/>and record evidence"]
    G --> K
    I --> K
    J --> K
```

Do not "fix" issues by running `chmod 777` on the host, adding `--privileged`, or deleting images/volumes before identifying the root cause. Those actions are dangerous and can mask path typos.

### 12.3. Distinguishing Bind Mount Data from Upper-Layer Data

```bash
docker diff <container-id>
docker inspect <container-id> --format '{{json .Mounts}}'
docker system df -v
```

`docker diff` lists changes in the container's writable layer, **not a complete log of files changed in a bind source**. Nor does `docker system df` replace measuring disk/inode usage on the host filesystem holding the bind mount. If a host path grows rapidly due to logs or uploads, measure the host filesystem and configure separate log retention or quotas.

## 13. Choosing Bind Mount, Volume, or tmpfs in Practice

| Scenario | Recommended consideration | Rationale / limitations |
| --- | --- | --- |
| Development: edit source in host IDE, hot reload in container | **Bind mount** of source directory | Lets host/editor and container see the same files; may need to exclude `node_modules`/cache |
| Provide a static config file to a container | Narrow **read-only bind mount** of file/directory | Avoids baking environment-specific config into the image; check reload semantics |
| Persistent database running on a single Docker host | **Named volume** or suitable storage backend | Decouples data from container lifecycle; cleaner source expression than arbitrary paths |
| Uploaded files requiring long-term retention and dedicated host backups | Bind mount or volume, depending on requirements | Both need backups, permissions, and capacity planning; bind depends on host path |
| Cache directory expendable during test runs | Writable layer, volume, or `tmpfs` depending on size/cost | Do not store critical caches on tmpfs if persistence is required |
| Temporary token/secret file at runtime | Secret management or narrowly scoped read-only file mount | Do not assume bind mount encrypts data; prefer an appropriate secrets framework |
| Temporary files that do not need to be saved | **`tmpfs`** if runtime supports it and resources allow | Data disappears when the mount ends; consumes RAM/swap depending on platform |
| CI build context | Pass build context + BuildKit mounts when appropriate | Runtime bind mounts are not the standard way to import source into an image |
| Multi-host scheduling without shared storage | Avoid hardcoding bind paths when portability is needed | A path on host A does not automatically exist on host B |

### 13.1. Dockerfile `VOLUME` Cannot Choose a Host Path

A Dockerfile containing:

```dockerfile
VOLUME ["/app/data"]
```

only declares a data mount point in the image; you **cannot** write `VOLUME /srv/host:/app/data` to force others to mount a host path. The person running the container can use a bind mount:

```bash
docker run --rm \
  --mount type=bind,source=/srv/host,target=/app/data \
  some-image:tag
```

`some-image:tag` is a placeholder, and `/srv/host` must exist on the right daemon host. An image declaring `VOLUME` may cause Docker to create an anonymous volume when no mount is specified, but when you specify a bind source at that target, it is a **bind mount requested at runtime**, not a default anonymous volume.

### 13.2. `tmpfs` Is a Different Mechanism

```bash
docker run --rm \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.22 \
  sh -c 'printf "temporary\n" > /tmp/demo.txt; cat /tmp/demo.txt'
```

Here the data belongs to `tmpfs`, not a file at a specified host path like a bind mount. `tmpfs` data is not retained when the container or mount ends and may be subject to memory/swap limits. `tmpfs` is not an option for files that must survive recreation or power loss.

### 13.3. Document the Application's Mount Contract

When publishing a Docker image, document:

- Which paths **inside the container** need mounts.
- Whether the expected content is a file or a directory, and whether seed data is pre-created in the image.
- Whether the workload requires `ro` or `rw`, plus runtime UID/GID and required modes.
- If the source is absent, whether the container should **fail fast** or initialize in a controlled manner.
- Which data must be backed up, who verifies restores, and the retention policy.
- Which paths must never be mounted (Docker socket, host root, private credentials).

This serves as the interface contract between image authors and operators deploying Compose/CI/production, avoiding reliance on manual changes inside containers.

## 14. Applied Exercises and Assessment Criteria

### Exercise A — Reading Source and Target Correctly

A Linux machine has a directory `/srv/website` containing `index.html`. An operator runs:

```bash
docker run -d --name demo-web \
  --mount type=bind,source=/srv/website,target=/usr/share/nginx/html,readonly \
  nginx:alpine
```

Answer the following:

1. Which path is the **host source**, and which path is the **container target**?
2. Can the container modify `index.html` through this mount?
3. When the host updates `index.html`, will a new HTTP request necessarily see the new version? Note the effects of caching/application behavior.
4. Does stopping/removing `demo-web` delete `/srv/website`?
5. If the Nginx image contains default files at `/usr/share/nginx/html`, what effect does the bind mount have on those files?

**Reference check:** The source is `/srv/website`; the target is `/usr/share/nginx/html`; `readonly` blocks writes through the mount, and host data remains after container removal. Image content at the target is obscured. A new request usually reads content from the mount, though HTTP caches, application config, and file update semantics can make the observed result differ from expectations.

### Exercise B — Catching a Path Typo

A service is expected to read `/srv/config/app.yaml` on the host. The actual command run is:

```bash
docker run --rm \
  -v /srv/confgi:/etc/myapp \
  alpine:3.22 ls -la /etc/myapp
```

Explain why the path typo `confgi` can create an empty host directory, causing the application to see wrong data. Rewrite it using `--mount type=bind` with the real source `/srv/config`, target `/etc/myapp`, `readonly`, while checking `test -f /srv/config/app.yaml` before running.

### Exercise C — Bind Mount vs. Named Volume

Given two commands:

```bash
docker run --rm -v /srv/data:/data alpine:3.22 ls /data
docker run --rm -v appdata:/data alpine:3.22 ls /data
```

Identify the mount type in each command. In the second case, why should you not conclude that Docker is mounting `./appdata` from the current working directory? When Docker manages the volume and the image has sample files in `/data`, how does empty-volume initialization differ from a bind mount?

### Exercise D — Securing Config and Source Code

An application only needs to read `/etc/service/config.yaml`, yet an operator plans to grant:

```text
-v /:/host:rw
```

Propose a least-privilege configuration, including mounting a specific config file read-only and an unprivileged runtime user, and explain why **mounting the Docker socket** or the entire `$HOME` directory is risky. Describe a situation where SELinux can affect access even when file mode bits allow it, and why `:Z` should not be used arbitrarily on system directories.

### Exercise E — Docker Compose and Remote Daemons

Compose:

```yaml
services:
  worker:
    image: alpine:3.22
    command: ["sleep", "600"]
    volumes:
      - ./reports:/workspace/reports
```

The laptop already has `./reports`, but the Docker context points to a daemon on another server. Analyze:

1. Against which base path does Compose resolve `./reports`?
2. Is the source automatically sent from the laptop to the server?
3. What data appears in the container if the server happens to have a directory at the same path with different contents?
4. How should the design change if the service must run flexibly across multiple hosts?

### Exercise F — Diagnosing `Permission denied`

A container process runs as UID/GID `10001:10001` and has a read-write bind mount `/srv/secure` to `/data`. The host directory is owned by UID/GID `0:0`, mode `0700`; the application reports `Permission denied`.

Distinguish **mount** permissions (`RW=true`) from **filesystem** permissions (`0700`), propose checks for UID mapping/ACLs/SELinux, and explain why `--read-only` or changing the image tag will not grant host permissions.

### Self-Assessment Rubric

| Criterion | Evidence of mastery |
| --- | --- |
| Understands bind mounts | Accurately describes host source → container target without calling it copy/sync |
| Knows CLI usage | Uses `--mount type=bind` and `-v`, distinguishing missing-source behavior |
| Understands bidirectionality | Verifies changes from host and from container |
| Understands lifecycle | Knows removing the container does not automatically delete host data |
| Understands image obscuring | Knows binding onto an image directory temporarily hides original files |
| Understands storage differences | Distinguishes bind, named volume, writable layer, and tmpfs |
| Understands Compose | Inspects `docker compose config`, long syntax, and `create_host_path` |
| Understands daemon host | Distinguishes local CLI, remote daemon, and Docker Desktop |
| Applies security practices | Uses `ro`, non-root users, scoped sources, and avoids arbitrary Docker socket mounts |
| Can troubleshoot | Uses `.Mounts`, UID/GID, target, host path, and logs |

## 15. Conclusion

**A bind mount connects a specific path on the Docker daemon host to a path inside a container.** With appropriate permissions, files are read and written bidirectionally on the same data area. When the container is removed, the host source does not vanish automatically; however, a bind mount also does **not** automatically provide backups, replication, or guarantee that the source exists on another host.

Before deploying, check **where the source lives, which image content the target obscures, what `ro/rw` mode applies, which UID/GID the process uses, and which machine actually runs the Docker daemon**. The `--mount type=bind` form makes declarations explicit and usually fails if the source is missing; `-v` is shorter but risks silently creating an empty host directory on a source typo.

In development, bind mounts work very well for source code and configuration files; in production, weigh portability, backups, security isolation, and durability when choosing among bind mounts, named volumes, or external storage. For read-only data, always consider a read-only mount with the narrowest possible path scope.

## References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): concepts, `--mount`/`-v` syntax, bind source, readonly, mount obscuring, propagation, and SELinux.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): root filesystem, writable layer, and container storage types.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): Docker-managed volumes, volume population, anonymous/named volumes, and lifecycle.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary files, platform constraints, and memory resources.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): bind mount syntax, `--read-only`, `--user`, and runtime options.
- [Docker Docs — `docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): reading `.Mounts`, runtime configuration, and container state.
- [Docker Docs — Compose file `volumes` (services)](https://docs.docker.com/reference/compose-file/services/#volumes): short/long syntax, `type: bind`, `read_only`, and `create_host_path`.
- [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/): relative paths, syntax, and compatibility.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): identifying the Docker daemon when working locally or remotely.
- [Docker Docs — Docker Desktop file sharing](https://docs.docker.com/security/for-admins/hardened-desktop/settings-management/settings-reference/#file-sharing): limits and file sharing configuration for Docker Desktop.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/) and [User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): user permissions and container ↔ host UID/GID mapping.
