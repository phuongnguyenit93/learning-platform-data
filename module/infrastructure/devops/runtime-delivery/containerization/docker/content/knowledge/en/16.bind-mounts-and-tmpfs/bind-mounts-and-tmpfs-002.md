# Source Paths Are Resolved on the Daemon Host

A developer runs `docker run -v /home/me/project:/app ...` from a laptop, sees an empty `/app` directory when the container runs on a remote server, and concludes that Docker "didn't send the source code." In reality, **a bind mount does not upload a directory from the Docker CLI machine to the machine running the container**. The bind mount source path (`source`/`src`) is interpreted on the **machine running the Docker daemon (Docker Engine)** or on a filesystem accessible to the daemon via the platform's mechanisms. If the Docker CLI talks to a daemon on another machine, a path that exists on the laptop does not necessarily exist on that server.

This is the central principle of this lesson in the **Bind Mounts and tmpfs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Properly grasping the boundary between the CLI, Docker Engine, container, and host filesystem helps you configure bind mounts accurately for applications, Docker Compose, and CI/CD environments—while avoiding mounting the wrong data, reducing security risks, troubleshooting deployment failures, and distinguishing persistent storage from tmpfs. The examples apply primarily to Linux containers; Docker Desktop has file-sharing mechanisms that must be considered separately.

## 1. Three Places That May Be Three Different Machines or Filesystems

In the command:

```bash
docker run --rm \
  --mount type=bind,src=/srv/app/config,dst=/etc/app/config,readonly \
  alpine:3.21 ls /etc/app/config
```

three entities must be distinguished:

1. **Docker CLI:** the `docker` program the user types in the terminal. It parses command arguments and sends a request to Docker Engine.
2. **Docker daemon/Engine:** the service that receives the request, creates the container, and performs the mount. It operates within a specific filesystem environment.
3. **Container:** the process and its isolated filesystem environment; it sees the **target** path `/etc/app/config` after mounting.

```mermaid
flowchart LR
    C["Machine A: Docker CLI"] -->|"Create container request: src=/srv/app/config"| D["Machine B: Docker daemon"]
    D -->|"Reads source on Machine B's filesystem"| S["/srv/app/config on Machine B"]
    S -->|"Bind mount"| T["Container: /etc/app/config"]
    L["/srv/app/config on Machine A"] -. "Not automatically synced via CLI" .-> S
```

If the CLI and daemon are on the same Linux machine, the source `/srv/app/config` belongs to that machine, making the distinction harder to notice. If the daemon is on another machine, the source is **not automatically pulled from the machine where the command is typed**.

### Distinguishing `source` from `target`

| Location | Meaning | Which side determines it? |
| --- | --- | --- |
| `src=/srv/app/config` | **Source data** path of the bind mount | Accessed by the daemon on the Engine's host or via a supported file-sharing layer |
| `dst=/etc/app/config` | **Target** path inside the container | Engine attaches the source into the container's mount namespace |
| Dockerfile `WORKDIR /app` | Working directory for build/runtime steps | Not a host bind mount source |
| `docker build .` | `.` is the **build context** path | Docker CLI/builder uses mechanisms to send or supply build data; distinct from bind mounts |
| `docker cp ./a CONTAINER:/a` | Copies files through the Docker API | A copy operation; does not create a continuous mount |

**Key rule:** the same string `/srv/app/config` on two machines does not mean the same data. To verify, you must know where the daemon actually resides and which filesystem the source path belongs to.

## 2. A Bind Mount Is Not a File Upload via the Docker CLI

A bind mount command passes a **source and target declaration** to the Engine. It does not bundle the entire source like a build context, nor does it turn files on a laptop into new data on a remote host.

Example:

```bash
# Machine A has the directory /home/alice/project
docker --context remote-dev run --rm \
  --mount type=bind,src=/home/alice/project,dst=/workspace \
  alpine:3.21 ls /workspace
```

The command only works as intended if the **Engine selected by the `remote-dev` context** can access `/home/alice/project` in its own filesystem environment. A directory that exists only on Machine A does not satisfy that requirement.

If Machine B lacks the source, `--mount type=bind` typically fails with an error like:

```text
invalid mount config for type "bind":
bind source path does not exist
```

If Machine B happens to have a directory at the same path with different contents, the mount **can succeed while feeding Machine B's wrong data** into the container. This is more dangerous than a "file not found" error, because the application may silently read or overwrite the wrong information.

### Distinguishing from `docker build`

When running:

```bash
docker build -t demo:dev .
```

the `.` indicates the **build context**: the builder can receive source data supplied by the CLI via BuildKit mechanisms. However, once the image is built, running:

```bash
docker run --mount type=bind,src=/home/alice/project,dst=/workspace demo:dev
```

does **not** reuse the build-context transfer mechanism. The image is already packaged, and a bind mount is a filesystem configuration applied at container creation, with the source accessed by the daemon.

Special note: `RUN --mount=type=bind` instructions in a Dockerfile (BuildKit) refer to a **build context, stage, or named context source** under build syntax; this is **not** the same mechanism as a host-path bind mount in `docker run`. Always identify whether an instruction runs at **build time** or **runtime**.

## 3. Checking Which Daemon the Docker CLI Is Talking To

A single machine can have multiple **Docker contexts**, each pointing to a different Engine. In addition, the shell environment can specify the Docker endpoint via `DOCKER_HOST`, CLI flags, or integrated configuration.

Inspection commands:

```bash
docker context ls
docker context show
docker version
docker info
```

To inspect a configured context:

```bash
docker context inspect remote-dev
```

The name `remote-dev` is only an example; on a real machine, substitute an existing context. The output of `context inspect` may contain endpoint details and paths to authentication material; do not share it verbatim in public logs without reviewing for sensitive data.

One way to target an Engine for a **single command** is:

```bash
docker --context remote-dev ps
```

Key points to remember:

- `docker context show` reports the active context selection, but **CLI flags or environment overrides can affect the actual endpoint**.
- `docker version` / `docker info` provide details about the **server** currently connected, not just the client.
- A Docker context pointing to a remote host over SSH/TCP causes container/mount operations to occur on that host.
- If a CI runner, Docker Desktop, WSL, or development environment has multiple Engines, do not infer the daemon host from the terminal's hostname.
- Verify the real endpoint before running write-capable commands such as host filesystem mounts.

### Scenario Example with `DOCKER_HOST`

```bash
# Illustrative example; addresses and credentials are hypothetical.
export DOCKER_HOST=ssh://operator@docker-host.example

docker info
```

When the Docker CLI actually connects to the Engine on `docker-host.example`, **bind source paths belong to the Engine's host filesystem**, not the machine running the shell that holds `DOCKER_HOST`.

Using SSH to a Docker Engine requires appropriate access permissions. Do not leave an unauthenticated TCP daemon exposed to the network; the Docker API is a high-privilege surface on the host. Do not put credentials into examples stored in source code.

## 4. Two Bind Mount Syntaxes: `--mount` and `-v`

There are two common ways to declare the same type of bind mount:

```bash
docker run --rm \
  --mount type=bind,src=/srv/demo-data,dst=/data,readonly \
  alpine:3.21 ls /data
```

```bash
docker run --rm \
  -v /srv/demo-data:/data:ro \
  alpine:3.21 ls /data
```

If `/srv/demo-data` is a valid path on the daemon host, both forms can attach the same data to `/data` in read-only mode. However, how they handle a **non-existent source path** is a very important difference.

| Criterion | `--mount type=bind` | `-v`/`--volume` with host path |
| --- | --- | --- |
| Syntax | `type=bind,src=...,dst=...` | `HOST_PATH:CONTAINER_PATH[:OPTIONS]` |
| Read-only | `readonly` or `ro` per supported syntax | `:ro` |
| Missing source | Usually **fails with an error** | May **create a source directory** on the daemon host |
| Source semantics | Binds to a host path | Binds if the left field is a host path; if it is a volume name, it is a named volume |
| Avoiding volume-name confusion | Explicitly declares `type=bind` | Must distinguish `my-data:/data` from `/srv/data:/data` |

**Prefer `--mount type=bind` in administrative examples** because it makes the mount type explicit and catches missing source paths early. Do not pick `-v` hoping Docker will automatically create a needed configuration file: Docker may create an **empty directory** instead of a file, leading to hard-to-diagnose failures.

### Source Paths Normally Need to Be Absolute Paths

In the command:

```bash
docker run --rm \
  --mount type=bind,src=/srv/demo-data,dst=/data \
  alpine:3.21 ls /data
```

`/srv/demo-data` is an absolute path on the Linux daemon host. Some client environments support relative paths for certain workflows, but **do not rely on two machines resolving relative paths identically**. Especially when connecting to a remote Engine, use absolute paths verified on the real host.

**Note on shell expansion:** in a Bash terminal:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/demo-data,dst=/data" \
  alpine:3.21 ls /data
```

`$(pwd)` is substituted by the **shell on the machine running the CLI** before Docker receives the command. The result becomes a source path string sent to the daemon. It does not make the daemon read the CLI machine's directory if the daemon is on another host.

## 5. Practice A: Bind Mount When the CLI and Engine Are on the Same Linux Machine

This exercise demonstrates the most easily observable behavior. Use a **test Linux machine with a local Engine** or Docker Desktop with file sharing configured. If the CLI points to a remote Engine, **do not apply local-path assumptions** in this exercise.

### 5.1. Prepare the Source

In a Bash/sh terminal, create a directory used solely for the exercise:

```bash
mkdir -p ./bind-lab-data
printf 'hello from host directory\n' > ./bind-lab-data/message.txt
```

Check the actual path:

```bash
pwd
ls -la ./bind-lab-data
```

The `$(pwd)` syntax and `mkdir`/`printf` commands in the examples are for Linux/macOS-style shells; PowerShell uses different syntax.

### 5.2. Mount Read-Only and Inspect the File

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/bind-lab-data,dst=/data,readonly" \
  alpine:3.21 \
  cat /data/message.txt
```

Expected output:

```text
hello from host directory
```

The Alpine container reads the file located in the host source accessed by the Engine. The `cat` command is present in Alpine; with `scratch` or distroless images, a similar command may not exist even when the mount succeeds.

### 5.3. Verify Both Sides See the Same Changes

Use a **read-write** mount strictly inside the lab directory:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/bind-lab-data,dst=/data" \
  alpine:3.21 \
  sh -c 'printf "written by container\n" > /data/result.txt'
```

Verify from the host sharing the same filesystem:

```bash
cat ./bind-lab-data/result.txt
```

Expected output:

```text
written by container
```

The container has exited and been removed via `--rm`, yet the file in the host directory remains. The reason is that the data resides **outside the container's own writable layer**, not because Docker automatically backed up the file upon container removal.

If you encounter `Permission denied`, check owner/permissions/UID/GID on the host; do not automatically use root privileges or `chmod -R 777` to fix it.

### 5.4. Inspect the Actual Source Mounted by the Engine

Create a long-running container to inspect:

```bash
docker run -d \
  --name bind-path-lab \
  --mount "type=bind,src=$(pwd)/bind-lab-data,dst=/data,readonly" \
  alpine:3.21 sleep 3600
```

Inspect:

```bash
docker container inspect --format \
  '{{json .Mounts}}' bind-path-lab
```

Fields to note:

- `Type` should be `bind`.
- `Source` is the host path used by the daemon.
- `Destination` is `/data`.
- `RW` is `false` for a readonly mount.

Clean up the lab container specifically:

```bash
docker stop bind-path-lab
docker rm bind-path-lab
```

The `bind-lab-data` directory and host files remain. Only delete them once you have confirmed this is test data, without wiping the entire parent directory.

## 6. Practice B: Docker CLI on Machine A, Engine on Machine B

Suppose:

```text
Machine A (laptop):
  /home/alice/work/config/settings.json

Machine B (Docker Engine):
  /srv/service-config/settings.json

Container created by Machine B:
  /etc/service/settings.json
```

You want the container to read the **file on Machine B**. The file must be placed at the daemon's source before running, or a reliable shared filesystem solution must be used.

### 6.1. Verify and Prepare the File on the Daemon Host

A shell example if the user has SSH access to **the exact host holding the Engine's filesystem**:

```bash
ssh operator@docker-host.example \
  'ls -la /srv/service-config'
```

If the directory does not exist, preparing the source must be done **on Machine B** by someone with appropriate permissions—for example via provisioning/configuration management or a secured deployment step. Do not arbitrarily run `mkdir -p` in production `/srv` or grant broad write permissions just to make an example work.

Once the file exists on Machine B and is readable, verify non-sensitive presence:

```bash
ssh operator@docker-host.example \
  'test -f /srv/service-config/settings.json && echo "source is ready"'
```

If the SSH server and the daemon are not on the same host/VM/filesystem (for instance, the Engine sits behind a VM or a remote Docker service), determine exactly where the daemon actually mounts from. **SSHing into a similarly named machine is not proof that you checked the right filesystem**.

### 6.2. Instruct the Remote Daemon to Mount Machine B's Source

Assuming a context named `remote-dev` is configured and points to the right Engine:

```bash
docker --context remote-dev run --rm \
  --mount type=bind,src=/srv/service-config,dst=/etc/service,readonly \
  alpine:3.21 \
  ls -la /etc/service
```

The Docker CLI on Machine A sends the request; the Engine on Machine B opens `/srv/service-config`, and the container sees it at `/etc/service`.

If you run a similar command but change `src` to `/home/alice/work/config` which only exists on the laptop, the Engine on Machine B will usually return a "path does not exist" error. If another directory with the same name happens to exist on Machine B, Docker can mount the wrong source without knowing you wanted the data from your laptop.

### 6.3. What to Do When You Want to Use a Laptop File with a Remote Daemon

There are three alternatives to expecting bind mounts to transfer data automatically:

1. **Transfer the file onto the daemon host** using an approved mechanism such as CI/CD, configuration management, or controlled SCP/SSH; then mount **that host's** path.
2. **Use a shared storage source** accessible to the daemon/container via a volume driver, network filesystem, or suitable configuration service; manage permissions and consistency.
3. **Package static, non-sensitive files into the image** via Dockerfile `COPY` and the build context. This suits immutable source/binaries/assets, not live-editing sync or secret delivery.

Do not mount the host's Docker socket into a container just so the container can solve path issues itself, as doing so can grant extensive privileges over the Docker Engine and host.

## 7. Docker Desktop: Why Laptop Paths Sometimes Mount Successfully

Docker Desktop on macOS or Windows typically runs the Linux Docker Engine inside **a virtual machine or Desktop-managed Linux environment**. Strictly speaking, macOS/Windows paths do not natively exist inside a Linux VM. Docker Desktop implements **a file-sharing mechanism between the host and the VM** so that many bind mount commands targeting user-machine directories work conveniently.

```mermaid
flowchart LR
    H["macOS / Windows Host"] --> F["Docker Desktop file sharing mechanism"]
    F --> VM["Linux VM running Docker Engine"]
    VM --> C["Container: /workspace"]
```

Key points:

- This capability is an **integration layer of Docker Desktop**, not a universal rule that remote Docker daemons can always read any laptop file.
- Only paths supported/shared by Desktop per configuration can be mounted; unshared paths can trigger permission or file-sharing errors.
- Bind mount I/O performance across the VM/file-sharing layer can differ from native Linux, especially with many small files.
- Source paths may be translated/mapped by the CLI/Desktop; do not deduce internal VM locations solely from the path visible on the host.
- If the Docker CLI switches to the **context of another remote Linux server**, Docker Desktop's file-sharing mechanism does not automatically apply to that server.

### Windows and PowerShell

On Windows, host paths typically look like:

```text
C:\Users\alice\project
```

Inside a Linux container, the target path is still a Linux path, such as `/app`. With Docker Desktop running Linux containers, an illustrative PowerShell syntax example:

```powershell
docker run --rm `
  --mount "type=bind,source=$($PWD.Path),target=/workspace,readonly" `
  alpine:3.21 ls /workspace
```

This command works when Docker Desktop and file-sharing permissions are properly configured, the terminal is in the directory to mount, and pulling the Linux Alpine image is allowed. **Do not use this Windows path as the source for a Linux daemon on a remote server**.

With WSL 2, distinguish directories inside the WSL filesystem, Windows directories mounted into WSL, and the Docker Engine integrated by Docker Desktop. How Docker Desktop translates paths and performs can vary depending on where the source code resides. When troubleshooting errors, check both the Docker context and WSL/Desktop policies instead of assuming `-v` is at fault.

## 8. Compose: Resolving Relative Paths Is Not Enough for a Remote Daemon to Have Files

Example project layout:

```text
project/
├── compose.yaml
├── app/
│   └── Dockerfile
└── config/
    └── service.yaml
```

Compose file:

```yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/app-config
        read_only: true
```

In a typical local Compose workflow, `./config` is resolved **relative to the directory of the Compose file chosen as the base** (when using multiple `-f` files, relative paths are normally computed from the root/first Compose file unless `--project-directory` or related configuration changes the base). It is **not simply derived from the Dockerfile's `WORKDIR`**.

Inspect the configuration processed by Compose:

```bash
docker compose config
```

This command may display `source` converted to an absolute path. However, **Compose resolving a path string does not mean the remote Engine has the data at that path**. For non-local runtimes, support for relative bind paths may be restricted or rejected depending on the Compose implementation; do not assume it will sync the project directory to a remote host.

### When Using Compose with a Remote Daemon

Follow this sequence:

1. Identify which **Docker context/Engine** Compose is using.
2. Identify the resolved `source` path using `docker compose config`.
3. Check **that path on the daemon host's filesystem**, or verify the supported file-sharing mechanism.
4. Ensure the files exist, have the right owner/permissions, and do not contain unexpected sensitive data.
5. Start the service and verify the actual mount with `docker inspect`.

If you need to deploy Compose across multiple hosts, an absolute path like `/srv/app/config` is only reliable if **every target host** has been provisioned with the exact directory and permissions. Use a suitable volume driver or configuration service when shared data or centralized management is required.

### `build.context` Differs from Bind `source`

Within the same Compose service:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: app/Dockerfile
    volumes:
      - ./config:/etc/api-config:ro
```

`build.context` supplies the **source for the builder when creating the image**. `volumes` sets the **source for the container at runtime**. Both fields may look like they start with `./`, but their processing mechanisms and timing are **different**. Do not treat a successful `docker compose build` as proof that the runtime bind mount will work.

## 9. Non-Existent Source: Clear Failure vs. "False Success"

Suppose `/srv/not-here` **does not exist on the Linux daemon host**.

Long syntax:

```bash
docker run --rm \
  --mount type=bind,src=/srv/not-here,dst=/data \
  alpine:3.21 ls /data
```

Usually returns an error like `bind source path does not exist`. This is easy to diagnose because the Engine does not create an unexpected new directory.

Short syntax:

```bash
docker run --rm \
  -v /srv/not-here:/data \
  alpine:3.21 ls /data
```

In common `-v` behavior, the daemon **can automatically create `/srv/not-here` as a directory on the host** and then mount it. The container sees an empty `/data`, even if the application expects configuration data. That can be an operational pitfall: a path typo does not fail early.

**Do not execute the `/srv/not-here` example on a production machine.** It is an example to explain semantics; it can modify the host filesystem. In practice, use an approved lab directory and verify paths beforehand.

### When You Need to Mount a File Instead of a Directory

If the Dockerfile/app expects `/etc/app/config.yaml` to be a **file**, while the host source does not exist, `-v` auto-creating a directory can cause the Engine to fail with an error like "not a directory" or prevent the app from reading config.

Before running:

```bash
# On the exact daemon host, check the source type:
test -f /srv/app/config.yaml
test -d /srv/app/config
```

Use `--mount` to catch missing sources early, and configure CI/provisioning to create the right **file or directory** according to the deployment contract. On Docker Desktop, also account for host–VM file sharing.

## 10. Mounts Can Obscure Image Data Rather Than Deleting the Image

Suppose a Dockerfile creates a file:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app \
    && printf "from image\n" > /app/default.txt
```

If you run a container with a **bind mount of an empty host directory** at `/app`, the container's filesystem view at `/app` becomes the contents from the host. The image's `/app/default.txt` file is **obscured** by the mount, not deleted from the image.

```text
Image contains:
  /app/default.txt

Daemon host has:
  /srv/empty/  (empty)

Bind mount:
  /srv/empty -> /app

Container sees:
  /app/  (contents from /srv/empty)
```

This is a common cause when mounting source code over a directory containing dependencies installed in the image: pre-installed files get obscured and the application reports them missing. Choose the exact mount target or design the container to use a separate volume for dependencies when needed.

Unlike a **new empty named volume** attached to an image directory containing data—where Docker usually copies existing data from the image into the volume initially unless a no-copy option is used—a bind mount does **not** automatically copy image data into a host directory in that way.

## 11. `tmpfs` Differs from Bind Mounts: No Source Path on the Host

The chapter is titled **Bind Mounts and tmpfs**, yet the two mechanisms are fundamentally different.

**Bind mount:** uses an **existing path on the daemon host filesystem** as the data source. The data normally follows that filesystem's lifecycle, even after the container is removed.

**Tmpfs mount:** asks the Linux runtime to create a memory-backed temporary filesystem region for the container. **There is no host `source=/home/...`** to specify; instead, you specify where to mount inside the container.

```bash
docker run --rm \
  --mount type=tmpfs,dst=/work,tmpfs-size=67108864 \
  alpine:3.21 \
  sh -c 'printf "temporary\n" > /work/note.txt && cat /work/note.txt'
```

`67108864` bytes equals 64 MiB. This example applies to Linux container environments supporting tmpfs. When the container exits and is removed, no named volume or host directory is automatically created by Docker to retain `/work/note.txt`.

Alternative syntax on Linux:

```bash
docker run --rm \
  --tmpfs /work:rw,noexec,nosuid,size=64m \
  alpine:3.21 \
  sh -c 'echo temp > /work/x && cat /work/x'
```

Mount option support may vary by platform, runtime, and Docker version; verify in practice before applying to production.

| Criterion | Bind mount | Tmpfs |
| --- | --- | --- |
| Has host source path? | **Yes**, e.g., `/srv/data` | **No** |
| Target in container? | Yes, e.g., `/data` | Yes, e.g., `/tmp` |
| Where is the data? | Host filesystem or storage accessed by host | Linux kernel memory/tmpfs layer; may be subject to swap depending on system |
| Survives container recreate? | Possible, if same host/path and data not deleted | No |
| Accessible as host files? | Yes, via host source and corresponding permissions | No regular host path to manage like a bind mount |
| Purpose | Source code, config, host integration, externally managed data | Temporary files, scratch space, reducing disk writes for transient data |
| Primary risks | Mounting wrong path, exposing host files, host coupling | Data loss on stop/remove, memory consumption, platform support limits |

### Tmpfs Is Not a Guarantee of Absolute Secret Erasure

Tmpfs avoids some forms of direct writes to the host filesystem, but you should not claim data is **never** written to disk or guaranteed to be securely wiped on power loss: swap, hibernation, core dumps, process memory, and other host mechanisms can affect it. For secrets, use supported secret management mechanisms, restrict access permissions, and use encryption where needed.

**Tmpfs resources:** stored data and page cache can count against the container's memory usage/cgroup on Linux. Set an appropriate `size`, monitor memory pressure, and avoid using tmpfs to store production databases.

## 12. Distinguishing Bind Mounts from Volumes When the Daemon Is Remote

You can avoid host-path dependency by using a **named volume**:

```bash
docker --context remote-dev volume create app-data
```

```bash
docker --context remote-dev run --rm \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.21 ls /data
```

If the `remote-dev` Docker context points to a remote Engine, the named volume `app-data` belongs to the Engine/volume driver **on the remote side**, not created on the laptop. It has a separate lifecycle from the container, yet the **`local` volume driver does not automatically distribute data across multiple Docker hosts**.

| Scenario | What to consider |
| --- | --- |
| Mounting a source directory during development on a local Engine | Bind mount using a verified host path |
| Using Docker Desktop with a host directory | Bind mount via Desktop file sharing/integration |
| Deploying a config file to a remote Engine | Provision the file on the daemon host or use suitable config/secret distribution |
| Application data surviving recreation on the same Engine | Named volume plus backup/restore |
| Data shared across multiple hosts | External storage or appropriate volume driver with consistency mechanisms |
| Temporary files not needing persistence | Tmpfs if supported by the Linux runtime |
| Putting source into an immutable image | Dockerfile `COPY` from the build context |

Do not assume **bind mount = safe persistent storage**. It keeps data from being deleted along with the container, yet still depends on the host machine, permissions, and backups. If a service moves to another host without migrating the directory or volume, the new container may see empty data.

## 13. Access Permissions and Security Risks of Source Paths

Bind mounts are normally **read-write** by default. A container with write access to a source path can modify or delete files on the host within the permissions allowed by the kernel/runtime. This is especially dangerous if you accidentally mount a directory containing credentials, host configurations, or data belonging to multiple applications.

### Prefer Read-Only for Configuration

```bash
docker run --rm \
  --mount type=bind,src=/srv/app/config,dst=/etc/app/config,readonly \
  alpine:3.21 ls /etc/app/config
```

A `readonly` mount reduces the risk of a container process modifying the source directly through that mount; however, it is **not a complete security sandbox** if the container has extra privileges, other mounts, or other paths to reach the host.

### Avoid Overly Broad Sources

Do not mount all of `/`, an operator's home directory, private keys, the Docker socket path, or a directory holding multiple secrets into an untrusted container just for debugging convenience. A container granted access to the Docker socket can control Docker Engine and severely impact the host, regardless of whether the container was initially meant only to "view files."

### UID/GID Permissions, User Namespaces, and SELinux

- With a Linux Engine, source filesystem access is governed by **UID/GID**, ACLs, filesystem modes, and potentially SELinux/AppArmor policies.
- A container running as root does not automatically have access to every host path: rootless Docker, user namespace remapping, and security policies can restrict it.
- On SELinux-enabled hosts, bind mounts may require label configuration on the mounted directory. Options like `:z`/`:Z` in `-v` syntax can relabel data in supported environments, **but can alter host security labels**; do not apply them indiscriminately to system directories.
- With Docker Desktop or remote volumes, permissions and ownership may go through additional platform mapping layers.

When encountering `Permission denied`, do not default to `chmod -R 777` or `--privileged`. Identify the exact host, source, process user, mount type, and filesystem policies.

## 14. Troubleshooting Mount Path Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Source exists on laptop, but Docker says it does not exist | Engine on remote host cannot see laptop path | `docker context show`, `docker info`; check path on daemon host |
| Docker runs without error, but `/data` has different content | Matching path exists on remote host with different data | `docker inspect .Mounts`; check source on the right host |
| `-v` makes container see an empty directory | Source did not exist and daemon created an empty directory | Inspect `Source`; check host path and file type |
| Trying to mount a file gives `not a directory` | Host source was created as a directory or target type mismatches | `test -f`/`test -d` on daemon host; use `--mount` |
| Windows/Mac Desktop reports file-sharing error | Host path is not shared or not permitted | Check Desktop settings, path, and permissions |
| Running via WSL behaves differently from PowerShell | Different path/Engine integration and filesystems | Confirm CLI/Engine/WSL/Windows path |
| Compose uses `./config`, but remote host cannot find it | Compose resolves relative path on client/config; daemon lacks source | `docker compose config`; check the actual Engine |
| File built into image disappears after mount | Bind mount obscures image content at target | Test a container without mount; inspect target |
| Container modifies file and host changes | Bind mount is RW by default | Switch to `readonly`; check permissions and mount scope |
| Container cannot write to bind mount | UID/GID, ACLs, SELinux, readonly mount, or rootless setup | Inspect `RW`, user, and host permissions |
| Recreating container loses data | Source is tmpfs or writable layer, not bind/volume | Inspect `.Mounts`; check container lifecycle |
| `docker exec sh` fails when checking mount | Image lacks a shell or container has stopped | Use `docker inspect` or an approved debug image |
| Remote host cannot see another host's named volume | Local volumes belong to individual daemons/hosts | Check Docker context and volume driver |
| Mounting directory hurts performance on Desktop | File sharing across VM and many small files | Measure I/O; consider volume/cache/appropriate sync mechanism |
| Tmpfs uses too much RAM / OOM | Tmpfs sized too large or unbounded writes | Cap `size`; monitor memory/cgroups |

### Ordered Investigation Checklist

When a mount path does not work, follow this order:

1. **Confirm Docker Engine:** `docker context show`, `docker version`, actual endpoint/Engine.
2. **Confirm source:** what is the actual source string after shell expansion or Compose resolution?
3. **Confirm on daemon host:** does the source path exist, is it a file or directory, and what are its access permissions?
4. **Confirm mount type:** `bind`, `volume`, or `tmpfs`? Is the target path right?
5. **Read actual mounts:** `docker container inspect --format '{{json .Mounts}}' CONTAINER_NAME`.
6. **Check obscured content:** are image files at the target being hidden by the mount?
7. **Check permissions:** `RW`, UID/GID, rootless/userns, SELinux/Desktop file sharing.
8. **Check lifecycle:** does the file live in a host bind, volume, container writable layer, or tmpfs?
9. **Retry in a safe lab:** use an isolated host path, create the source explicitly, mount readonly first, and only then allow writes.

Do not delete or bulk-change permissions on the host filesystem before identifying the exact `Source` on the daemon.

## 15. Controlled Deployment Workflow

For a service that needs to read configuration from a bind mount when deployed on a remote Linux Engine:

1. **Define the storage contract:** source path name, file/directory type, ownership, read/write permissions, and container path.
2. **Provision the source on the right Engine host:** via config management/CI with appropriate privileges, without relying on a developer's laptop.
3. **Verify content and permissions:** file exists, matches expected version/format, and contains no secrets outside approved channels.
4. **Use explicit mounts:** `--mount type=bind,src=/srv/app/config,dst=/etc/app/config,readonly`.
5. **Cross-check Docker context/Compose config:** avoid targeting the wrong daemon or source path.
6. **Create the container and inspect `.Mounts`:** confirm `Type`, `Source`, `Destination`, and `RW`.
7. **Run smoke tests:** app reads the right config, cannot write if readonly, and logs do not leak credentials.
8. **Track updates:** if source/config changes, determine whether the app reloads automatically or requires recreating the container.
9. **Organize backup/migration:** if data must persist, back it up, test restores, and plan for host moves.
10. **Clean up safely:** removing a container must not be assumed to delete the host source; host directories have their own lifecycle.

If the service runs across multiple hosts, a path like `/srv/app/config` is only reliable when provisioning is verified on **every host**. In orchestrator models, consider cluster-scoped config distribution, secrets, and storage mechanisms rather than directly binding laptop paths.

## 16. Self-Check Questions

1. In a bind mount, is `src` interpreted on the machine running the Docker CLI or the machine running the Docker daemon?
2. If the CLI on a laptop connects to a remote daemon over SSH, are files on the laptop automatically transferred when using `-v`?
3. Why can a mount "succeed" yet feed the wrong data from another host?
4. Which object's filesystem does the `dst` path belong to?
5. How do `docker build .` sending a build context and `docker run --mount type=bind` differ?
6. Is shell `$(pwd)` executed on the client or on the server?
7. What do `docker context show`, `docker context inspect`, and `docker info` help diagnose?
8. What is the key difference between `--mount type=bind` and `-v` when the source path does not exist?
9. Why can mounting a configuration file fail if `-v` automatically creates an empty directory?
10. In Compose, what is `./config` resolved relative to, and why might a remote Engine still fail to find it?
11. How does Docker Desktop make macOS/Windows directories appear inside Linux containers?
12. Does Docker Desktop file sharing automatically apply to another remote Linux daemon?
13. Why can files in an image "disappear" when bind-mounting onto the same target?
14. How do bind mounts and named volumes differ when moving a workload to another host?
15. Does `tmpfs` require `src=/some/host/path`, and do files in tmpfs persist after recreate?
16. Why should tmpfs not be treated as a secret storage mechanism guaranteed never to touch disk?
17. Why can a read-write bind mount to a sensitive host directory pose severe risks?
18. Which permissions need checking if a non-root container cannot write to a host path?
19. Why is `docker container inspect .Mounts` more useful than just looking at the `docker run` command that was entered?
20. Before deploying a Compose project across three hosts, what preparation is needed so bind mounts to `/srv/app/config` behave consistently?

**Takeaway:** With a **bind mount**, the `src`/`source` is accessed from the **filesystem of the host running the Docker daemon**, not automatically from the machine running the Docker CLI. Docker Desktop provides a special file-sharing layer, but a remote daemon does not automatically have laptop files. **`--mount type=bind`** makes mounts explicit and detects missing sources; **`-v`** can create host directories unexpectedly; **Compose resolving relative paths does not replace provisioning data on the daemon**. **Tmpfs has no host source path** and is only for temporary data. Before any mount operation, verify the Engine, source path, mount type, access permissions, and data lifecycle.
