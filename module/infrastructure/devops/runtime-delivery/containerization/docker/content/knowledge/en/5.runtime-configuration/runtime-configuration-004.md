# Choosing Working Directory and Read-Only Root Filesystem

A container can start properly yet still fail with `No such file or directory`, write data to the wrong location, or error with `Read-only file system`. Two settings commonly tied to these errors are **working directory** and **read-only root filesystem**. They answer two different questions: at which path does the process start working, and which locations is the process permitted to write to?

This lesson belongs to the **Runtime Configuration** chapter in the Docker module. Learners will use Dockerfile, Docker Engine, and Docker Compose to configure the working path, lock down the container's root filesystem, provision targeted writable areas, and diagnose common deployment errors. Practical examples use **Linux containers**; for Windows containers, verify per-option platform support.

## 1. Three Concepts to Distinguish Before Configuring

| Concept | Meaning | Typical configuration | Controls file writeability? |
| --- | --- | --- | --- |
| **Working directory (CWD)** | Current directory of the process; relative paths are resolved from here | Dockerfile `WORKDIR`, `docker run -w`, Compose `working_dir` | **No.** Choosing a CWD does not lock write permissions |
| **Root filesystem** | Filesystem seen by the container starting at `/`, built from image layers and runtime layers/mounts | `docker run --read-only`, Compose `read_only: true` | **Yes.** Allows reads only on the container's root filesystem |
| **Mount (volume, bind, tmpfs)** | A filesystem/storage area attached at a path inside the container | `--mount`, `--tmpfs`, Compose `volumes`/`tmpfs` | **Yes, per mount options.** Can be configured writable or read-only independently |

For example, a service might run with:

- Working directory: `/app`.
- Root filesystem: read-only.
- Volume `/data`: writable for outputs that must persist.
- Tmpfs `/tmp`: writable for temporary files discarded when the container stops.

This model is commonly useful for services whose code and dependencies are packaged in the image, while generated data must still be written to clearly defined paths.

```mermaid
flowchart TB
    A["Image: /app and libraries"] --> R["Container root filesystem / (read-only)"]
    R --> B["/app (working directory, read-only)"]
    R --> C["/etc (config in image, read-only)"]
    V["Named volume: persistent data"] --> D["/data (writable mount)"]
    T["Tmpfs: temporary data"] --> E["/tmp (writable mount)"]
    P["Application process"] --> B
    P --> D
    P --> E
```

**Scope of `--read-only`:** this option makes the container's root filesystem read-only, but **does not automatically turn every mount read-only**. A volume or bind mount attached in read-write mode remains writable. Conversely, changing the working directory does not create a new writable area.

## 2. What Is the Working Directory?

Every process has a **current working directory (CWD)**. When an application opens a relative path such as `./config.yml` or `logs/output.txt`, the operating system resolves the path relative to the CWD. Absolute paths like `/data/result.json` resolve from the root filesystem, independent of CWD.

Suppose a container has the structure:

```text
/
├── app/
│   ├── server.sh
│   └── config.yml
├── data/
└── tmp/
```

If CWD is `/app`, `cat config.yml` reads `/app/config.yml`. If CWD is `/`, the same command looks for `/config.yml` and may fail. In both cases, `cat /app/config.yml` always points to the same file.

The `pwd` command prints the current working directory:

```bash
docker run --rm -w /etc alpine:3.21 sh -c 'pwd; ls -ld .'
```

The `pwd` line prints `/etc`. This example sets CWD via the container run command; it does not require changing the image or Dockerfile.

### 2.1. `WORKDIR` in Dockerfile

Dockerfile provides the `WORKDIR` instruction to set the working directory for subsequent instructions, including `RUN`, `CMD`, `ENTRYPOINT`, `COPY`, and `ADD` when destination paths apply. The `WORKDIR` value is also recorded in image metadata as the default CWD when creating containers.

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY config.yml ./config.yml
RUN pwd && ls -l ./config.yml
CMD ["sh", "-c", "pwd; cat ./config.yml"]
```

During build, `COPY` places the file at `/app/config.yml`, `RUN` executes with CWD `/app`, and when running a container, the `CMD` command also defaults to CWD `/app`.

**Important notes:**

- If the path in `WORKDIR` does not yet exist, the Dockerfile builder creates it in the image.
- `WORKDIR` can take a relative path; it is then resolved relative to the previous `WORKDIR`. For example, `WORKDIR /srv` followed by `WORKDIR api` produces a final CWD of `/srv/api`.
- Prefer **absolute paths**, such as `WORKDIR /app`, to avoid depending on the base image.
- `RUN cd /app` only changes the directory during that shell command execution; it does not replace `WORKDIR` for subsequent Dockerfile instructions or the resulting container.
- `WORKDIR` is not `chroot` and does not restrict the process to accessing only the chosen directory. The application can still access other absolute paths if filesystem and permissions allow.

Commonly confused example:

```dockerfile
FROM alpine:3.21
WORKDIR /srv
WORKDIR api
CMD ["pwd"]
```

At runtime, `pwd` prints `/srv/api`. To be clear from the start, write `WORKDIR /srv/api` directly.

### 2.2. Overriding at runtime with `-w` or `--workdir`

No image rebuild is required just to change CWD at container creation time:

```bash
docker run --rm -w /tmp alpine:3.21 pwd
docker run --rm --workdir /etc alpine:3.21 pwd
```

The `-w` option of `docker run` **overrides the image's default working directory for the created container**. If you specify a directory that does not exist, Docker may create it when creating the container; however, when using a read-only root filesystem, it is best to **prepare the path in the image** or attach a valid mount rather than relying on runtime directory creation.

Easy-to-remember precedence:

| Situation | CWD used by the main process |
| --- | --- |
| Dockerfile has `WORKDIR /app`, no override | `/app` |
| Dockerfile has `WORKDIR /app`, run with `-w /opt/run` | `/opt/run` |
| Compose declares `working_dir: /workspace` | `/workspace`, overriding the image value |
| `docker exec -w /data ...` | `/data` **only for the process launched by that `exec` command** |

When running `docker exec`, picking a separate CWD for an inspection command **does not modify** the CWD of the main process already running inside the container.

### 2.3. CWD inside the container differs from the host directory

If you are in `C:\projects\api` on Windows or `/home/user/api` on Linux and run `docker run -w /app ...`, the process inside the container still starts in `/app`. The `-w` option **does not automatically mount your host working directory** into the container.

To access source code on the host, configure a mount explicitly:

```bash
# Linux example; replace /absolute/path/to/project with an actual path.
docker run --rm \
  --mount type=bind,src=/absolute/path/to/project,dst=/workspace,readonly \
  --workdir /workspace \
  alpine:3.21 sh -c 'pwd; ls -la'
```

Here the mount brings host directory contents into `/workspace`, while `--workdir` only selects `/workspace` as CWD. Setting `readonly` on the mount prevents the container from writing back to the source directory; it is **distinct** from a read-only root filesystem.

## 3. How Is the Container Root Filesystem Formed?

A Docker image typically consists of layers that are not modified directly at runtime. By default, Docker Engine adds a **writable container layer** on top of the image layers, allowing the application to create, modify, or delete files inside the container's filesystem.

```mermaid
flowchart TB
    I["Image layers (read-only)"] --> U["Union filesystem inside container"]
    W["Writable container layer (default)"] --> U
    U --> P["Process sees directory tree /"]
    M["Mounts: volume / bind / tmpfs"] --> P
```

For instance, if a process writes `/app/runtime.log` without a mount at `/app`, the data is typically stored in the container's writable layer. When the container is **removed and recreated**, that data does not automatically carry over to the new container. `docker stop` followed by `docker start` on **the same container object** is a different lifecycle action: the writable layer remains as long as the container has not been deleted.

This yields two consequences:

1. An image is not modified simply because a container writes files into its writable layer.
2. The writable layer is unsuitable for data that must survive container recreation. Move durable data to volumes or an appropriate storage system.

### 3.1. Enabling a read-only root filesystem

The Docker CLI provides the option:

```bash
docker run --rm --read-only alpine:3.21 \
  sh -c 'cat /etc/os-release >/dev/null; echo "read ok"'
```

This command reads an existing file from the image and prints `read ok`. If you try creating a file in a directory on the root filesystem:

```bash
docker run --rm --read-only alpine:3.21 \
  sh -c 'echo hello > /etc/new-config.txt'
```

The command is expected to **fail** with an error like `Read-only file system` and a non-zero exit code. Failing is the point of the example, not a broken Docker installation.

The `--read-only` option restricts writes to the container's **root filesystem**; it does not block network ports, alter CWD, or automatically disallow all system calls or separate mounts. Thus it serves as one measure to **reduce runtime filesystem tampering** and should be combined with other controls.

### 3.2. Why can an application fail even when only serving HTTP?

Many applications or libraries write data that developers overlook:

| Common path | Purpose | With a read-only root filesystem |
| --- | --- | --- |
| `/tmp` | Temporary files, temp sockets, extraction | Needs a separate writable mount if the app creates files |
| `/run` or `/var/run` | PID files, sockets, runtime info | May need `tmpfs` or reconfiguration to another path |
| `/var/cache/...` | Caches, temporary compiled data | Needs a dedicated writable area or caching disabled |
| `/var/log/...` | Application log files | Can switch to stdout/stderr or use a volume |
| `/app/uploads` | User-uploaded files | Needs volume/object storage, write permissions, and data design |
| `/home/...` | Process home directory, library caches | Needs prepared permissions and writable area, or reconfigured paths |

Do not fix errors by immediately turning off `--read-only`. First identify **the exact write path and purpose**: temporary file, persistent data, cache, or configuration file. Choose a mount type matching the data lifecycle.

## 4. Permitting Writes at Controlled Locations: tmpfs, volume, bind mount

| Mechanism | Data characteristics | Examples | Notes |
| --- | --- | --- | --- |
| **Tmpfs** | Ephemeral, gone after container stops; memory-backed on Linux and may involve swap | `/tmp`, `/run` | Enforce size limits; avoid storing data that must persist |
| **Named volume** | Exists independently of a single container run until deleted | `/data` | Manage backups, permissions, lifecycle, and capacity |
| **Bind mount** | Uses a specific directory/file from the host | `/config`, log dir | Depends on host layout; can accidentally permit modifying host files if RW |

### 4.1. Tmpfs for temporary data

On Linux Docker Engine, use `--tmpfs`:

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'echo temporary > /tmp/example.txt; cat /tmp/example.txt'
```

The root filesystem stays read-only; only `/tmp` is a writable `tmpfs`. The `noexec` option restricts executing binaries directly from the mount, and `nosuid` restricts setuid/setgid effects there; use them only when the application **does not need** the blocked behaviors. `size=16m` caps the example tmpfs size.

Tmpfs is **ephemeral storage**: it must not be used as a durable store. When the container exits and tmpfs is unmounted, temporary files are gone. With Docker Desktop, tmpfs inside a Linux container belongs to Docker's Linux environment, not a standalone folder on the Windows/macOS filesystem.

### 4.2. Named volume for data that must persist

A volume lets data in `/data` persist across **deleting a container and creating a new one** as long as the same volume is reattached.

```bash
docker volume create runtime-data-lab

docker run --rm \
  --read-only \
  --mount type=volume,src=runtime-data-lab,dst=/data \
  alpine:3.21 sh -c 'echo persistent > /data/result.txt'

docker run --rm \
  --mount type=volume,src=runtime-data-lab,dst=/data \
  alpine:3.21 cat /data/result.txt
```

The final command prints `persistent`. Even though the first container was deleted by `--rm`, the volume still exists. **`--read-only` does not convert a writable volume into read-only.**

A volume can also be mounted in read-only mode:

```bash
docker run --rm \
  --mount type=volume,src=runtime-data-lab,dst=/data,readonly \
  alpine:3.21 cat /data/result.txt
```

If multiple containers access the same volume with write permissions, design proper access controls, locking, and data synchronization; a read-only root filesystem does not prevent concurrent write conflicts on a volume.

### 4.3. Read-only bind mount to provide configuration

When an application needs to read a configuration file located on the host:

```bash
# Replace /absolute/path/to/config with an actual directory on the Linux host.
docker run --rm \
  --read-only \
  --mount type=bind,src=/absolute/path/to/config,dst=/config,readonly \
  alpine:3.21 ls -la /config
```

Here **both the root filesystem and the `/config` bind mount are read-only** per the example configuration. Note, however, that a bind mount is **writable by default** if `readonly`/`ro` is omitted; check every mount when source data is important.

If configuration data needs confidentiality, a read-only bind mount only addresses **write permission**; it does not encrypt data, hide contents from a process with read access, or replace secret management.

## 5. Integrated Lab: Fixed CWD, Read-Only Root, Writable Data

This lab moves from default configuration to a setup with dedicated writable areas. Create a working directory on your development machine containing the `Dockerfile` and `run.sh` below. Run commands from that directory with a Docker Engine capable of running the Alpine Linux image.

### Step 1. Create an image with CWD `/app`

File `Dockerfile`:

```dockerfile
FROM alpine:3.21

WORKDIR /app
RUN mkdir -p /data
COPY run.sh ./run.sh
CMD ["sh", "./run.sh"]
```

File `run.sh`:

```sh
#!/bin/sh
set -eu

printf 'CWD=%s\n' "$PWD"
printf 'created-at=%s\n' "$(date +%s)" > /data/result.txt
printf 'cache\n' > /tmp/cache.txt
cat /data/result.txt
```

Build the image:

```bash
docker build -t runtime-config-lab:1.0 .
```

The Dockerfile pre-creates `/app` and `/data`. Inside the image, the script uses two **absolute** paths to write data: `/data/result.txt` (durable output) and `/tmp/cache.txt` (temporary data).

### Step 2. Run with defaults

```bash
docker run --rm runtime-config-lab:1.0
```

Expected output includes `CWD=/app` and a `created-at=...` line. The command succeeds because the default root filesystem provides a writable container layer.

**However**, after the container exits, `--rm` deletes it along with its writable layer. If you run it again, `/data/result.txt` is created in a **new container**; there is no continuity of data between runs.

### Step 3. Enable `--read-only` and observe failure

```bash
docker run --rm --read-only runtime-config-lab:1.0
```

The application prints `CWD=/app`, then fails when attempting to write `/data/result.txt` to the read-only root filesystem. Because the script uses `set -e`, it stops before writing `/tmp/cache.txt`. This behavior is **expected** to demonstrate the scope of `--read-only`.

If you only change the working directory:

```bash
docker run --rm --read-only -w /tmp runtime-config-lab:1.0
```

This command will **fail before any data write**, because `CMD ["sh", "./run.sh"]` uses a relative path, and the script exists only at `/app/run.sh`, not in `/tmp`. This is an independent failure caused by changing CWD. With a fixed image like in this lab, **do not** override CWD arbitrarily. If you want to test changing CWD and still execute the script, pass the absolute path to the script:

```bash
docker run --rm --read-only -w /tmp \
  runtime-config-lab:1.0 sh /app/run.sh
```

This command finds the script, yet writing to `/data` still fails because the root filesystem is read-only. CWD and write permissions are two separate concerns.

### Step 4. Add volume and tmpfs to succeed

```bash
docker volume create runtime-config-lab-data

docker run --rm \
  --read-only \
  --workdir /app \
  --mount type=volume,src=runtime-config-lab-data,dst=/data \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  runtime-config-lab:1.0
```

Expected output: the application prints `CWD=/app` and a timestamp with no write errors. Because:

- `/app` holds code/scripts baked into the image and only needs to be read.
- `/data` is a **writable** volume mount used to persist outputs.
- `/tmp` is a **writable** tmpfs dedicated to temporary data.
- The rest of the root filesystem remains read-only.

Inspect the output persisted in the volume after the first container has been removed:

```bash
docker run --rm \
  --mount type=volume,src=runtime-config-lab-data,dst=/data,readonly \
  alpine:3.21 cat /data/result.txt
```

### Step 5. Inspect the actual configuration of a running container

The lab script exits very quickly, so start another container with a `sleep` process so you have time to `inspect`:

```bash
docker run -d --name runtime-config-debug \
  --read-only \
  --workdir /app \
  --mount type=volume,src=runtime-config-lab-data,dst=/data \
  --tmpfs /tmp:rw,size=16m \
  runtime-config-lab:1.0 sleep 600

docker inspect --format \
  'workdir={{.Config.WorkingDir}} readOnlyRoot={{.HostConfig.ReadonlyRootfs}}' \
  runtime-config-debug

docker inspect --format '{{json .Mounts}}' runtime-config-debug
docker exec -w /data runtime-config-debug pwd
```

Expected results:

- `workdir=/app`.
- `readOnlyRoot=true`.
- `docker exec -w /data ... pwd` prints `/data`, but **only for the `exec` process**.
- The `Mounts` field describes mounts reported by `docker inspect`; tmpfs settings can also be viewed under `HostConfig` or full inspect output.

After checking, clean up **only the objects created in this lab**:

```bash
docker rm -f runtime-config-debug
docker volume rm runtime-config-lab-data
```

`docker volume rm` deletes data inside the lab volume. Run it only when you no longer need the results and no container is using the volume. The `runtime-config-lab:1.0` image can be kept for further practice; if cleaning it up, check for related containers before running `docker image rm runtime-config-lab:1.0`.

## 6. Equivalent Configuration in Docker Compose

When configuring multiple services, Compose expresses the same design in YAML:

```yaml
services:
  app:
    build: .
    image: runtime-config-lab:1.0
    working_dir: /app
    read_only: true
    tmpfs:
      - /tmp:size=16m,mode=1777
    volumes:
      - type: volume
        source: app-data
        target: /data

volumes:
  app-data:
```

Save as `compose.yaml` alongside `Dockerfile` and `run.sh`, then run:

```bash
docker compose run --rm --build app
docker compose ps --all
```

`working_dir: /app` sets the service process CWD, `read_only: true` sets the root filesystem read-only, `tmpfs` provides temporary write space at `/tmp`, and volume `app-data` provides persistent write space at `/data`. Because the script finishes quickly, `docker compose run --rm` suits this one-shot lab.

| Docker CLI | Docker Compose | Purpose |
| --- | --- | --- |
| `docker run -w /app` | `working_dir: /app` | Choose runtime CWD |
| `docker run --read-only` | `read_only: true` | Read-only root filesystem |
| `--tmpfs /tmp:...` | `tmpfs:` | Mount temporary directory |
| `--mount type=volume,...` | `volumes:` | Mount data storage |
| `--mount type=bind,...,readonly` | `volumes` long syntax `read_only: true` on mount | Make **a single mount** read-only, not the entire root |

In Compose, the configuration matching a read-only bind mount can be written as:

```yaml
services:
  app:
    image: alpine:3.21
    working_dir: /config
    read_only: true
    volumes:
      - type: bind
        source: /absolute/path/to/config
        target: /config
        read_only: true
    command: ["sh", "-c", "pwd; ls -la"]
```

The bind mount example requires the `source` path to exist and fit the host operating system. On Windows/macOS via Docker Desktop, host path mapping rules may differ. Do not copy the illustrative Linux path verbatim if the host does not have it.

**Compose cleanup note:** `docker compose down -v` can delete Compose-managed **named volumes** and their data. Use it only when intentionally tearing down a lab; in environments with real data, maintain dedicated backup and volume management procedures.

## 7. Precedence and Relationship Among Settings

| Configuration layer | Sets CWD | Sets root filesystem writeability | Notes |
| --- | --- | --- | --- |
| **Image** | `WORKDIR /app` | No Dockerfile equivalent to enforce read-only root at runtime | `WORKDIR` supplies the default and affects the build |
| **Docker CLI at container creation** | `docker run -w /run` | `docker run --read-only` | Overrides image CWD and sets container root filesystem mode |
| **Compose service** | `working_dir: /run` | `read_only: true` | Container creation configuration for the service |
| **Additional exec process** | `docker exec -w /data` | Does not alter container's read-only root mode | Separate CWD for the exec command; mounts and permissions follow the container |

Three points to remember:

1. `WORKDIR` is not synonymous with `VOLUME`. It selects a directory, rather than attaching storage.
2. `-w` and `working_dir` are not permission controls. They affect only CWD; writeability depends on filesystem, mounts, and user.
3. `--read-only` does not erase or encrypt data on volumes. Volumes/bind mounts are distinct resources with their own permissions and lifecycles.

### Why is Dockerfile not enough to enforce `--read-only`?

Dockerfile describes how to build an image and metadata like `WORKDIR`. Read-only root filesystem mode is a **container startup policy applied by the runtime/orchestrator**. An image might be run once with `--read-only` and next time without that flag. To enforce consistency across environments, declare the policy in Compose, your orchestration system, deployment pipelines, or platform admission policies.

In Kubernetes, the corresponding setting is typically declared via `securityContext.readOnlyRootFilesystem: true` on Linux containers, paired with a volume or `emptyDir` for writable paths:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "pwd; echo ok >/tmp/probe.txt; sleep 3600"]
      workingDir: /tmp
      securityContext:
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
```

The manifest illustrates that CWD (`workingDir`), read-only root filesystem, and temporary write space are **three distinct fields**. `emptyDir` with `medium: Memory` provides temporary memory-backed storage whose lifecycle is tied to the Pod; it is not a persistent data volume. This example is purely to show configuration relationships and does not require knowing Kubernetes to operate Docker Engine.

## 8. User Permissions and Read-Only Root Filesystem

Choosing a read-only root filesystem reduces a process's ability to modify system files. Yet if the application runs as `root` with a writable host bind mount, it can still modify host data allowed by that mount. Conversely, a **non-root** process can get `Permission denied` writing to a volume even when the mount itself is read-write.

Distinguish three error types:

| Message | Common explanation | What to check |
| --- | --- | --- |
| `Read-only file system` | Filesystem or mount is attached read-only | `--read-only`, `read_only`, mount options |
| `Permission denied` | UID/GID permissions, mode, ACL, or security policy forbid access | Container user, path owner, permissions/ACLs, and LSM |
| `No such file or directory` | Relative path resolved wrongly, file masked by mount, or file/loader missing | CWD, command, `WORKDIR`, image contents, and mounts |

For production environments, typically run the process as an unprivileged user, grant write permissions **only** to required volumes, and restrict mounts. For example, if an image uses `USER 10001:10001`, the data directory must have matching permissions for that UID/GID. Do not fix issues by applying `777` everywhere or running privileged containers just to bypass filesystem errors.

Other security controls such as dropping Linux capabilities, seccomp, AppArmor/SELinux, preventing privilege escalation, secret management, and resource limits are **complementary control layers**; a read-only root filesystem does not replace them.

## 9. Diagnosing Issues During Deployment

### Step 1. Identify the container and effective working directory

```bash
docker ps -a
docker inspect --format '{{.Config.WorkingDir}}' CONTAINER
docker image inspect --format '{{.Config.WorkingDir}}' IMAGE
```

Replace `CONTAINER` and `IMAGE` with real names/IDs. If the values differ, the container may have been created with an override from the Docker CLI or Compose. The image default is not always what the container is running with.

### Step 2. Verify whether the root filesystem is actually read-only

```bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' CONTAINER
```

`true` indicates Docker's `HostConfig` for the container enables a read-only root filesystem. If you expected `true` but see `false`, check `docker run` arguments, the effective Compose file, and the deployment step (an existing container may not have been recreated after changing configuration).

### Step 3. Inspect mounts and data areas

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER
docker volume ls
docker volume inspect VOLUME
```

The `Mounts` field helps verify `Destination`, `Type`, `Source`, and `RW` for reported mounts. Tmpfs settings can be inspected in the container's `HostConfig` and inside a running container when needed. A mount at `/app` can also **mask existing `/app` contents inside the image**, causing missing-file errors even though Dockerfile `COPY` succeeded.

### Step 4. Identify the failing path

```bash
docker logs CONTAINER

# If the container is running:
docker exec CONTAINER pwd
docker exec CONTAINER sh -c 'id; ls -ld /app /tmp /data'
```

Not every image includes `sh`, `id`, or `ls`; minimal/distroless images may contain no shell. In such cases, rely on platform observability, logs, image metadata, or an authorized debug workflow.

If the application writes to a relative path such as `./logs/app.log`, check **CWD** first. If writing `/tmp/file` fails with `Read-only file system`, verify whether `/tmp` has a tmpfs or writable mount. If a volume is mounted yet fails with `Permission denied`, check the user and volume permissions instead of removing `--read-only`.

### Common Scenario Reference Table

| Symptom | Likely cause | Remedy |
| --- | --- | --- |
| Container reports `./run.sh` not found after changing `-w` | `CMD` uses a relative path dependent on CWD | Set `WORKDIR` properly or invoke the script using an absolute path |
| App reports `Read-only file system: /tmp/...` | Root is read-only and app needs temporary files | Mount tmpfs at `/tmp` with appropriate permissions/options |
| Writing `/data/result.txt` fails despite intentional `--read-only` | No writable mount at `/data` | Attach a volume or appropriate storage; verify mounts |
| Writing to volume fails with `Permission denied` | Mount UID/GID or ACL mismatch | Inspect/adjust permissions to match application user |
| New files vanish when container is recreated | Written to writable layer or tmpfs | Move persistent data to a volume or durable storage |
| `COPY` added files, yet they are missing at runtime | Bind/volume mount masks the directory containing those files | Check mount target, move mount path, or reorganize image layout |
| Compose sets `read_only: true` yet inspect shows `false` | Running container was created from old config or another project | Verify context/project, `docker compose config`, recreate container safely |
| App needs to write log files under `/var/log` | App writes directly to read-only root | Configure logging to stdout/stderr or mount an appropriate storage area |
| Startup fails in `/run` needing socket/PID file | No writable runtime area available | Consider tmpfs on `/run` and verify permissions |

### Note on mount order and image contents

If an image contains `/app/config.yml`, and you bind-mount an **empty** host directory to `/app`, the container sees the mount contents instead of the image directory at that path. The result is that `config.yml` disappears from the container's view. This is standard mount shadowing, not the Dockerfile deleting files.

To prevent this, separate paths cleanly:

- `/app`: packaged code/runtime, largely read-only.
- `/config`: configuration injected via mounts/secrets.
- `/data`: data requiring persistence.
- `/tmp` or `/run`: bounded temporary runtime state.

This way, changing CWD, swapping mounts, or recreating containers carries less risk of hiding critical files.

## 10. Designing Configuration Around the Application Lifecycle

No single default path layout fits every application. When designing a Dockerfile and runtime configuration, determine:

1. **Where does the app read from?** Package binaries, libraries, and assets in the image or provide them via read-only mounts; fix `WORKDIR` with an absolute path.
2. **Where does the app actually need to write?** List temporary files, caches, outputs, logs, and sockets; minimize writable paths.
3. **How long must data live?** Tmpfs for transient data; volumes or external storage services for durable data.
4. **Who has write permission?** Choose an unprivileged user and align ownership/permissions on mounts.
5. **Can a read-only root filesystem be enabled?** Test with `--read-only` and add writable mounts only for validated needs.
6. **Is deployment declared consistently?** Put `working_dir`, `read_only`, `tmpfs`, and `volumes` into Compose or orchestration manifests rather than relying on manual commands.

For instance, a stateless HTTP API typically uses:

| Path | Need | Typical design |
| --- | --- | --- |
| `/app` | Read binaries/code and assets | Baked into image, read-only root filesystem |
| `/config` | Read runtime configuration | Read-only config/secret mount |
| `/tmp` | Temporary files during request handling | Size-bounded tmpfs |
| `/data` | If local durable data exists | Volume with backups and controlled permissions |
| stdout/stderr | Application logs | Write directly to console for runtime log collection |

When an application relies heavily on local state, review its architecture or choose suitable storage; adding many writable paths simply to get past `--read-only` can mask underlying data-lifecycle design issues.

## 11. Self-Check Questions and Exercises

**Q1.** An image declares `WORKDIR /app`. You run `docker run -w /srv image pwd`. What path is printed? Does this command modify the Dockerfile?

**Q2.** Does setting `-w /tmp` make `/tmp` writable when `--read-only` is enabled? Why?

**Q3.** A container runs with `--read-only` yet still succeeds writing `/data/out.json`. What condition makes this possible?

**Q4.** You use `--rm` and save output to `/app/result.json` with no mount attached. Does the output remain after the container is removed? If you need to keep it, what should you do?

**Q5.** An application writes `./cache/app.tmp` and fails with file not found after `working_dir` changes in Compose. What do you inspect first?

**Q6.** After mounting a host directory at `/app`, `/app/start.sh` copied by `COPY` in the Dockerfile is no longer visible. What is a likely cause?

**Q7.** Propose a configuration for a service that only reads `/app`, uses `/tmp` for temporary files, and writes persistent data to `/data`. Explain the roles of `WORKDIR`, `--read-only`, tmpfs, and volume.

**Q8.** Why is a read-only root filesystem insufficient to protect critical data if the container still has a read-write bind mount to a host directory?

### Suggested Answers

1. `/srv`. The `-w` option overrides the CWD of **the created container** without modifying the Dockerfile or source image.
2. No. `-w` only sets CWD; writing to `/tmp` with a read-only root requires tmpfs or an appropriate writable mount.
3. `/data` has a volume, bind mount, or another writable mount attached; `--read-only` does not disable writable mounts.
4. No, because the container's writable layer is deleted with the container. Attach a volume or write to external storage as appropriate.
5. Check effective CWD, relative paths, script location, and whether any mount shadows the directory or lacks permissions.
6. The mount at `/app` shadows the existing image contents at that same path.
7. Set `WORKDIR /app`; run with `--read-only`; mount tmpfs at `/tmp` and a volume at `/data`, with matching user/permissions.
8. A writable bind mount provides a write path outside the root filesystem; modification rights on that mount still depend on mount options, user identity, and host policies.

## References

- [Dockerfile reference — `WORKDIR`](https://docs.docker.com/reference/dockerfile/#workdir): behavior of `WORKDIR` and relative paths.
- [Docker CLI — `docker run`](https://docs.docker.com/reference/cli/docker/container/run/): `--workdir` and `--read-only` options.
- [Docker — Tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tmpfs mechanics, limits, and supported options.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): persistent data and volume lifecycle.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): mounting host paths, read-only mode, and limitations.
- [Docker Compose file reference — Services](https://docs.docker.com/reference/compose-file/services/): `working_dir`, `read_only`, `tmpfs`, and `volumes` fields.

When choosing runtime settings, **separate decisions about working location from decisions about write permissions**. `WORKDIR`/`-w`/`working_dir` determines where relative paths resolve; `--read-only`/`read_only` locks the root filesystem; mounts grant writable or read-only access at explicit paths. Designing these three layers cleanly makes containers reproducible, reduces unintended file modifications, and speeds up deployment troubleshooting.
