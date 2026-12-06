# `tmpfs` for Temporary Data and Limits on Protecting Sensitive Data

When an application inside a container needs to create temporary files, the simplest approach is writing to `/tmp` or a similar directory. However, if that path belongs to the **container's writable layer**, data can be written down to Docker Engine's storage, persist for the container's lifetime, and become an artifact that must be managed during investigation, backups, or cleanup.

A **`tmpfs` mount** lets the application use a directory backed by a **temporary filesystem managed by the Linux kernel**, instead of the container's writable layer or a persistent named volume. It is a useful option for intermediate files, short-lived working data, and certain sensitive contents **that must not persist after the container stops**.

However, you must understand its limits: tmpfs **does not guarantee data stays solely in RAM chips, never touches disk, or cannot be read by host administrators**. The kernel can push tmpfs pages to swap if system policy permits; data can still appear in process memory, logs, core dumps, or be copied to other storage. Tmpfs is a **temporary storage mechanism**, not a complete replacement for Docker secrets, secret managers, encryption, and access controls.

This lesson belongs to the **Bind Mounts and tmpfs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Learners will connect Docker Engine filesystem mechanics with container architecture, memory/cgroup resources, Docker Compose, and security measures when packaging and deploying apps with Dockerfiles and BuildKit.

## 1. Model: Where Is Temporary Data Stored?

A container can see multiple filesystem types under a single directory tree.

~~~mermaid
flowchart TB
    APP["Application in container"] --> W["/app/output<br/>writable layer"]
    APP --> T["/run/work<br/>tmpfs mount"]
    APP --> V["/data<br/>named volume"]
    APP --> B["/host-config<br/>bind mount"]
    W --> WD["Docker storage driver<br/>stores writable layer"]
    T --> K["Linux kernel tmpfs<br/>memory + may swap"]
    V --> VD["Volume driver/backend"]
    B --> HD["Path on Docker daemon host"]
~~~

Four paths inside the container may look identical when running `ls`, yet their storage mechanisms and lifecycles are completely different.

| Mechanism | Storage backing | Retained after container stop/remove? | Shareable? | Common purpose |
| --- | --- | --- | --- | --- |
| Writable layer | Container's dedicated writable layer | On stop only, usually remains; on remove, writable layer is discarded | Not a shared store across containers | General temporary files |
| Named volume | Storage area managed by Docker | Usually yes, independent of container | Can be mounted into multiple containers when backend allows | Databases, uploads, application data |
| Bind mount | File/directory on Docker daemon host | Follows host file lifecycle | Can share the same host path | Development, configuration, host integration |
| **`tmpfs` mount** | Temporary filesystem managed by the Linux kernel | **No**; contents vanish when mount is detached / container stops | Isolated per-container mount; not a Docker shared volume | Scratch data, temp files needing bounded lifetime |

**Key point:** choose tmpfs when **losing data after the container stops is acceptable**. If losing data breaks business logic, you need a volume, database, or suitable persistent storage.

### 1.1. `tmpfs` Differs from Application Heap Memory

Tmpfs is a **path-based filesystem**: the app opens, writes, reads, and deletes files using standard filesystem APIs. It is not the same as storing values in variables, heap, or in-process data structures.

- The application can write `/run/work/item.tmp` using file I/O calls.
- Other processes inside the same container with suitable permissions can also access that file.
- Page cache and tmpfs data pages are managed by the Linux kernel; usage can count against memory/cgroup limits.
- Files may be paged out to swap by the kernel depending on configuration; do not infer "tmpfs" means "never touches disk."

### 1.2. Linux Containers and Platform Limits

Docker tmpfs mounts apply primarily to **Linux containers**. With Docker Desktop on macOS/Windows, the Linux Docker Engine normally runs inside a VM: tmpfs lives inside that VM/daemon Linux environment, not as a direct RAM filesystem directory on the desktop machine itself.

If you are using **Windows containers**, do not assume Linux tmpfs syntax and behavior apply as shown in these examples. Before adopting, verify the container runtime type, Docker Engine, and Compose/BuildKit versions.

## 2. Lifecycle of `tmpfs`: When Does Data Disappear?

To understand tmpfs, trace a container from creation through stopping.

~~~mermaid
flowchart LR
    A["docker run<br/>create container + mount tmpfs"] --> B["App writes temporary files"]
    B --> C["Container running<br/>files accessible"]
    C --> D["docker stop / container stops"]
    D --> E["tmpfs mount detached<br/>temp data lost"]
    E --> F["docker start / restart<br/>new empty mount"]
~~~

### 2.1. Stop and Restart Do Not Preserve `tmpfs` Contents

Unlike a named volume, data inside a tmpfs mount is **not preserved across container stops**. When the container starts again, Docker recreates the temporary mount rather than restoring files written during the prior run.

Therefore:

- `docker stop` renders tmpfs data inaccessible once the mount is torn down.
- `docker start` does not bring back old tmpfs files.
- `docker restart` is not a way to preserve temporary data either.
- Restart policies `always` or `unless-stopped` do not turn tmpfs into persistent storage.
- `docker rm` removes the container; tmpfs is not a named volume needing manual removal afterward.

This is **a feature** for genuinely temporary data, yet a **critical incident** if tmpfs is used for uncommitted transactions, databases, uploads not yet flushed to durable storage, or caches mandatory for app startup.

### 2.2. Can `tmpfs` Persist When an Application Process Crashes?

Do not assume a simplistic rule like "if the app crashes, all data is wiped immediately." What matters is the **actual mount/container lifecycle**. If a sub-process dies while the container keeps running or another process holds access, tmpfs files can still sit there. Once the container stops and the mount is detached, data is not preserved for the next run.

For apps that must delete data after each request or session, **explicitly deleting files on time** remains necessary; do not rely solely on container termination.

### 2.3. Ephemeral Data Does Not Mean Automatically Wiped Securely from All Memory

Once a file is deleted or the mount is detached, no normal path remains to read its contents through that filesystem. However, mount removal alone does not prove every byte was securely zeroed from swap, dumps, kernel memory, or copies created by the program or host.

**When assessing secrets:** limiting file lifetime is one control; defending against memory extraction and leftover copies requires additional host, kernel, application, and pipeline controls.

## 3. Docker CLI Syntax: `--tmpfs` and `--mount type=tmpfs`

Docker lets you create a tmpfs mount when running a container. Two common forms:

~~~bash
# Concise syntax; supports several Linux mount options
docker run --rm --tmpfs /run/work alpine:3.21 \
  sh -c 'echo hello > /run/work/data.tmp; cat /run/work/data.tmp'

# Explicit --mount syntax
docker run --rm \
  --mount type=tmpfs,target=/run/work \
  alpine:3.21 \
  sh -c 'echo hello > /run/work/data.tmp; cat /run/work/data.tmp'
~~~

Both run Alpine on Linux containers, creating a tmpfs area at `/run/work`, writing a file, and reading it back **within the same container session**. Because `--rm` removes the container when the command finishes, the file exists only while the mount stays active.

### 3.1. `--mount` Syntax with Size Limit and Mode

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/run/private,tmpfs-size=16777216,tmpfs-mode=0700 \
  alpine:3.21 \
  sh -c 'printf "temporary\n" > /run/private/note.txt; cat /run/private/note.txt'
~~~

In this example:

- `type=tmpfs`: source is Linux tmpfs, not `type=volume` or `type=bind`.
- `target=/run/private`: mount location inside the container.
- `tmpfs-size=16777216`: configured tmpfs filesystem capacity limit, here **16 MiB** in the option's byte units.
- `tmpfs-mode=0700`: expected permissions on the tmpfs root directory. This is the *directory mode*; it does not automatically give every file created inside mode `0600`.
- `--rm`: applies only to the lab container; it is not what causes tmpfs to be non-persistent.

**Size limit is not pre-reserved RAM.** Tmpfs can consume less up to that limit depending on pages written. It is also bounded by actual host/cgroup limits. If an application exceeds the limit, writes may fail with `No space left on device` even though the Docker host still has physical disk space.

### 3.2. `--tmpfs` with `noexec`, `nosuid`, `nodev`

The `--tmpfs` flag supports extra Linux mount options depending on Docker Engine and kernel:

~~~bash
docker run --rm \
  --tmpfs /run/private:rw,noexec,nosuid,nodev,size=16m,mode=0700 \
  alpine:3.21 \
  sh -c 'echo hello > /run/private/item; cat /run/private/item'
~~~

Common flags:

| Option | Meaning | Limitation |
| --- | --- | --- |
| `rw` | Allows writing at the mount | Still governed by UID/GID and permissions |
| `size=16m` | Caps tmpfs capacity | Not a limit on total container memory |
| `mode=0700` | Permissions on the mount root directory | Does not dictate modes of files created later |
| `noexec` | Blocks direct execution of files from the mount via mount flag | Does not stop an interpreter from reading and executing file contents |
| `nosuid` | Ignores privilege elevation via setuid/setgid binaries on the mount | Does not block all privilege-escalation paths |
| `nodev` | Disallows interpreting device special files on the mount | Does not replace container device policies/capabilities |

These flags reduce unwanted uses of temporary files, yet they are **not a data firewall**. If an app has permission to read a file, it can still print contents to logs, send them over the network, or copy them into another volume.

**Syntax note:** `--mount type=tmpfs` and `--tmpfs` do not always share the exact same subset of options across all Docker versions. When `noexec`, `nosuid`, or `nodev` are needed, use the syntax supported by your deployed Docker Engine and inspect the created mount afterward.

### 3.3. `tmpfs` Is Per-Container, Not a Named Docker Volume

Unlike:

~~~bash
docker volume create app-data
~~~

tmpfs is declared **at a path inside a single container**, creating no named volume managed by `docker volume ls`. You cannot pass `source=shared-tmpfs` to `docker volume inspect` to recover tmpfs data after a container stops.

Passing `--tmpfs /run/work` to two separate containers creates two independent tmpfs mounts under standard Docker behavior. **They do not automatically share files merely by sharing the same target path.**

## 4. Practice: Verifying Data Vanishes After Stop/Start

This exercise can be verified completely on a Linux Docker Engine; it requires Docker CLI access, `alpine:3.21`, and no network connectivity from the container. **Never put real secrets into test files.**

### Step 1. Check to Avoid Name Collisions

~~~bash
docker ps -a --filter name=tmpfs-lab-009
~~~

If a container named `tmpfs-lab-009` already belongs to another workload, **do not delete or overwrite it**. Pick a unique lab name and substitute it consistently across all commands.

### Step 2. Run a Container with a Size-Bounded `tmpfs`

~~~bash
docker run -d \
  --name tmpfs-lab-009 \
  --memory 128m \
  --mount type=tmpfs,target=/run/work,tmpfs-size=16777216,tmpfs-mode=0700 \
  alpine:3.21 \
  sh -c 'sleep 3600'
~~~

Details:

- Uses a minimal Alpine image providing `sh`, `cat`, `df`, and `mount`.
- `--memory 128m`: example container memory limit enforced via cgroups.
- `tmpfs-size=16777216`: caps the tmpfs filesystem at 16 MiB.
- `tmpfs-mode=0700`: mount directory is accessible only by the owning user per mode bits; the example runs as root for simple verification and is **not a complete non-root production configuration**.
- `sleep` keeps the container alive long enough to inspect.

Memory limits and tmpfs limits **are two distinct caps**; Docker/the kernel can count tmpfs memory inside the memory cgroup alongside other memory usage. Setting both does not guarantee tmpfs cannot cause memory pressure or ever use swap.

### Step 3. Write a Sample File and Check Capacity

~~~bash
docker exec tmpfs-lab-009 sh -c \
  'printf "temporary-example\n" > /run/work/session.txt'

docker exec tmpfs-lab-009 cat /run/work/session.txt

docker exec tmpfs-lab-009 df -h /run/work
docker exec tmpfs-lab-009 ls -ld /run/work
~~~

File output:

~~~text
temporary-example
~~~

`df` lets you inspect the size/limit reported by the filesystem; `ls -ld` shows mode and owner. There is no need to fill tmpfs completely to prove the limit, as intentionally overfilling it can create unnecessary memory pressure.

### Step 4. Inspect Details Reported by Docker Engine

~~~bash
docker inspect tmpfs-lab-009 \
  --format 'Mounts={{json .Mounts}}'

docker inspect tmpfs-lab-009 \
  --format 'HostConfig.Mounts={{json .HostConfig.Mounts}}'

docker stats --no-stream tmpfs-lab-009
~~~

`.Mounts` and `.HostConfig.Mounts` report mount metadata returned by Docker Engine; exact structure and verbosity vary by version. With `--mount` syntax, `.HostConfig.Mounts` typically holds the requested tmpfs definition.

Inside the Alpine container, you can inspect the mount directly:

~~~bash
docker exec tmpfs-lab-009 sh -c \
  'mount | grep " /run/work "'
~~~

If the command outputs a line with filesystem type `tmpfs`, that is direct evidence of the mount at `/run/work`. Exact `mount` formatting depends on OS and tools inside the image.

`docker stats` reports overall container resource usage, **not an isolated meter for tmpfs alone**. Reported usage includes memory pages, caches, and other activity.

### Step 5. Stop and Start the Container Again

~~~bash
docker stop tmpfs-lab-009
docker start tmpfs-lab-009

docker exec tmpfs-lab-009 sh -c \
  'test ! -e /run/work/session.txt && echo "tmpfs file disappeared after restart"'
~~~

If successful, the check prints:

~~~text
tmpfs file disappeared after restart
~~~

The file written in the prior run's mount **was not restored** when the container restarted. If you forget the mount path and test a different directory, your conclusion will be wrong; always cross-check `inspect` and `mount` output.

### Step 6. Clean Up the Lab Container

~~~bash
docker rm -f tmpfs-lab-009
~~~

No `docker volume rm` is needed because this exercise **created no named volume**. Never delete or prune unrelated containers/volumes just to clean up an example.

## 5. `tmpfs` with a Read-Only Root Filesystem

A common security hardening pattern sets the container's root filesystem to read-only to restrict filesystem modifications, while granting **a few intentional temporary write locations** via tmpfs.

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m \
  alpine:3.21 \
  sh -c 'echo ok > /tmp/result.txt; cat /tmp/result.txt'
~~~

In this example:

- `--read-only` mounts the container's root filesystem read-only per runtime configuration.
- `--tmpfs /tmp:...` permits writing into a **separate mount** at `/tmp`.
- When the container exits, `/tmp/result.txt` is no longer persistent data.
- `noexec`, `nosuid`, and `nodev` curb several dangerous behaviors where supported by the backend.

**Limitation:** a read-only root filesystem **does not turn read-write volumes or bind mounts into read-only mounts**. Each mount must be checked individually. An application may need additional writable directories such as `/run`, `/var/tmp`, or framework-created paths, and setting `noexec` can break apps that legitimately execute files inside temporary directories.

A production layout pattern might look like:

~~~text
Image layers / configs       read-only
Application temp directory   size-bounded tmpfs
Business data                volume or persistent storage service
Runtime secrets              dedicated secret delivery mechanism
Logs                         stdout/stderr to logging pipeline
~~~

This is a data-separation architecture, not a guarantee every file automatically lands in the right spot: the application must be configured and tested to use each path as expected.

## 6. Compose: Declaring `tmpfs` for a Service

Docker Compose supports tmpfs in service definitions on environments with a compatible Docker Engine. You can use short syntax:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "echo working > /run/work/item.txt; cat /run/work/item.txt; sleep 3600"
    tmpfs:
      - /run/work:size=16m,mode=0700
~~~

This is a `compose.yaml` **for Linux containers**. Here `tmpfs` is a temporary mount on the service container, not a top-level `volumes:` resource.

You can run and inspect:

~~~bash
docker compose config
docker compose up -d worker
docker compose exec worker cat /run/work/item.txt
docker compose ps
~~~

If the command has not created the file right at service startup, check logs/processes and retry. `docker compose config` shows the interpolated configuration, yet you still need `docker inspect` to verify the real mount on the created container.

Another option is declaring `type: tmpfs` under the service's `volumes` using Compose long mount syntax:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: tmpfs
        target: /run/work
        tmpfs:
          size: 16777216
~~~

**Note:** supported schemas and options in Compose vary by version. If you require `mode` or specific security flags, verify your Compose and Docker Engine versions and inspect the deployed mount; do not assume the two examples are strictly identical across every platform.

### 6.1. Scaling to Multiple Replicas Does Not Create a Shared `tmpfs`

If a Compose service has multiple replicas or instances, each container gets **its own tmpfs**. Two containers mounting `/run/work` cannot share files simply by sharing the same target path.

When data must be shared across instances, pick an appropriate volume/backend or external service such as a database, object storage, or queue. If the data is a secret that must be distributed to multiple replicas, supply it via a secret manager or orchestrator secrets rather than trying to turn tmpfs into a shared volume.

### 6.2. Config Changes Must Be Applied to Actual Containers

Changing `tmpfs` in Compose does not automatically update existing containers' mounts. Verify configuration with:

~~~bash
docker compose config
docker compose ps -q worker
~~~

Then use the container ID to run `docker inspect` and plan the right service update/recreation. **Recreating or restarting wipes tmpfs data**, so valuable unprocessed files must be flushed elsewhere before deploying.

## 7. Using `tmpfs` for Sensitive Data: What Are the Benefits?

"Sensitive" data can include session artifacts, extracted files holding personal information, temporary copies of credentials, decrypted inputs, intermediate documents, or user-data buffers.

Tmpfs offers several conditional benefits:

- **Reduces writes to the writable layer / container storage** when the app genuinely writes only into the tmpfs mount.
- **Limits lifetime to the container**: does not carry temporary files into the next restart.
- **Reduces risk of accidentally baking temporary files into images**, since tmpfs is mounted only at runtime with no copy-back into layers.
- **Reduces file traces on ordinary persistent filesystems**, provided the host does not move tmpfs data to swap, dumps, or copies.
- **Bounds capacity** to stop a temporary directory from growing uncontrollably, assuming the app handles out-of-space errors cleanly.

However, **ephemeral storage benefits are not the same as secret security controls**. Tmpfs does not authenticate readers, encrypt contents in memory, or stop data from leaving over the network or via logs.

### 7.1. Threat Model: What Does `tmpfs` Mitigate vs. Not Mitigate?

| Risk | Does tmpfs help? | Conditions / limitations |
| --- | --- | --- |
| Intermediate files left behind in writable layer after task finishes | Can reduce if app writes strictly to tmpfs | Must ensure no other copies are created |
| Files surviving container stop and restart | Yes; fresh mount does not retain old files | Does not guarantee secure erasure from swap/dumps |
| Temporary directories filling up storage driver disk space | Yes; tmpfs files bypass normal writable layer | Can shift pressure onto RAM/swap instead of disk layers |
| Another container reading tmpfs via matching `/run/work` path | Per-container tmpfs prevents automatic sharing | Does not protect against privileged host/runtime users |
| Another process **inside the same container** reading the file | Does not block automatically | Requires UID/GID/modes and process boundaries |
| Compromised host administrator / root or Docker daemon | Does not fully protect | Can inspect memory, files, namespaces, or launch privileged tools |
| Application logging secrets to stdout/stderr | No | Requires logging hygiene and secret redaction |
| Secrets placed in environment variables or command arguments | No | `docker inspect`, process inspection, and logs can expose them |
| Secrets paged to kernel swap or host hibernation/crash dumps | Does not guarantee prevention | Depends on host swap, encryption, and memory management |
| Malware running with app's privileges reading the file | No | Requires code security, least privilege, and runtime policies |
| Data loss on host/container crash | Does not help; increases volatility | Use persistent storage for business-critical data |

**Distinguish two goals:** "do not persist temporary files after container termination" is a goal tmpfs fits well; "a secret can never be read or stored anywhere" is a **much broader** goal.

## 8. Swap, Memory Cgroups, and Security Limits

### 8.1. `tmpfs` Can Be Swapped Out to Storage

Linux tmpfs uses kernel-managed memory and **can use swap** when permitted by the system. This matters for secrets: data can end up inside swap on the host or inside Docker Desktop's VM.

Therefore, saying "tmpfs is always 100% in RAM and never hits disk" is **inaccurate as a universal guarantee**. Swapping behavior depends on kernel configuration, host settings, cgroups, swap policy, and runtime version.

Controls to consider at the **host administration level**, per organizational policy:

- Manage swap settings and container swap limits where supported.
- Encrypt swap and storage per information security requirements.
- Govern hibernation, core dumps, crash dumps, debug/forensics, and memory-inspection tools.
- Check whether Docker Engine runs directly on a host or inside a VM, and who holds administrative access to that environment.

**Do not arbitrarily disable swap on an entire production host** just to test an example: doing so can destabilize the system, trigger OOMs, and affect other workloads. Resource evaluation and administrator authorization are required.

### 8.2. `tmpfs-size` Differs from `--memory`

| Limit | Meaning | Should NOT be confused with |
| --- | --- | --- |
| `tmpfs-size=...` / `size=...` | Capacity limit of a single tmpfs mount | Total RAM available to the container |
| `--memory` | Cgroup memory limit if supported by runtime | Pre-allocated tmpfs capacity |
| Swap / memory-swap policy | Controls memory and swap behavior per host/runtime | Proof no disk copy ever existed |
| Host disk / other storage | Disk capacity for Docker Engine, volumes, bind mounts | Direct capacity metric for a tmpfs filesystem |

Tmpfs data counts toward the container's memory usage. An application with a heavy heap that also writes large files to tmpfs can hit OOMs or write failures. Thus **two levels of sizing** are needed: individual mount size caps and overall memory budgets.

### 8.3. When `tmpfs` Fills Up or the Container Runs Out of RAM

There are two distinct failure modes:

1. **Tmpfs full:** file writes can fail with `No space left on device` or capacity errors. Inspect `df -h` at the tmpfs path and check `tmpfs-size`.
2. **Out of memory/cgroup limit:** the container may be OOM-killed or the app fails to allocate memory. Inspect `docker stats`, `docker inspect .State.OOMKilled`, memory limits, and runtime events.

Blindly increasing `tmpfs-size` does not fix insufficient RAM and can even allow the workload to consume more memory. Conversely, raising `--memory` will not remove a 16 MiB cap on an individual tmpfs mount.

## 9. Non-Root Permissions and File Modes on `tmpfs`

A common problem: an app is designed to run non-root, yet the tmpfs directory is created with ownership/mode that blocks that UID from writing.

Example:

~~~bash
# Example that can fail because user 10001 does not own the mode 0700 directory
docker run --rm \
  --user 10001:10001 \
  --mount type=tmpfs,target=/run/private,tmpfs-size=16777216,tmpfs-mode=0700 \
  alpine:3.21 \
  sh -c 'echo test > /run/private/item.txt'
~~~

If the tmpfs root directory is owned by root with mode `0700`, user `10001` gets `Permission denied`. This error does not mean "`tmpfs` cannot be used with non-root"; it means the owner/mode configuration **does not match**.

### 9.1. Proper Remedies

- Use **owner/UID/GID** options on the tmpfs mount where supported by the runtime/kernel.
- Perform a **controlled init/chown** before dropping privileges to the non-root user if the runtime architecture permits.
- Design user/group IDs and directory modes for the application; secret files should carry narrow modes.
- Grant access only to the required user/group; never default to `mode=0777`.
- Verify on the actual host, rootless setup, or user namespaces; visible permissions inside the container can reflect UID mapping.

If the runtime does not support the needed ownership options, adjust the mount method, init step, or writable location rather than elevating privileges for the whole container to bypass one permission error.

### 9.2. `tmpfs-mode` Does Not Control Individual File Modes

Suppose `/run/private` has mode `0700`, yet the app creates files with broader modes and a permissive `umask`. File permissions result from **creation flags, umask, ACLs, and owner**. For sensitive data, check both directory permissions and individual file permissions.

~~~bash
# Inside a test container with tmpfs /run/private:
umask 077
printf 'example\n' > /run/private/note.txt
ls -l /run/private/note.txt
~~~

This snippet is a shell example **inside a container with tmpfs mounted**, not a default host command. `umask 077` keeps newly created files from granting group/other permissions at creation time, though it does not override permissions on existing files or apps that set explicit modes.

### 9.3. Modes Reset When the Mount Is Recreated

Because a tmpfs mount is **recreated fresh** when the container restarts, do not rely on a one-off manual `chmod`/`chown` performed earlier inside the container to keep permissions right forever. Owner/mode settings must be a **reproducible** part of container creation or every startup initialization routine.

## 10. `tmpfs` Differs from Docker Secrets and BuildKit Secrets

Do not conflate these three concepts merely because all three can appear as files inside a container.

| Mechanism | Lifecycle stage | Source and delivery | Key boundary |
| --- | --- | --- | --- |
| `docker run --tmpfs` | **Runtime** of one container | Mounts temporary filesystem; app writes files itself | Does not distribute, encrypt, or rotate secrets |
| Docker Swarm service secrets | **Runtime** of a Swarm service | Secret declared/delivered to service per Swarm mechanics | Separate provisioning access control; secret files may appear in an in-memory fs depending on env |
| Docker Compose `secrets:` | **Runtime** of a Compose service | Sourced from host file or supported environment/mechanism | Do not assume every Compose secret is guaranteed to be tmpfs on the host |
| BuildKit `RUN --mount=type=secret` | **Build time** in one `RUN` step | Builder exposes secret temporarily during build | Not a runtime secret delivery mechanism |
| External secret manager | Runtime/deploy depending on integration | Identity/ACL/audit/rotation via management system | Must implement secure delivery into the application |

### 10.1. `tmpfs` Does Not Provision Secrets by Itself

When you mount:

~~~bash
docker run --rm \
  --tmpfs /run/private \
  alpine:3.21 \
  sh -c 'ls -la /run/private'
~~~

Docker creates only an **empty temporary directory**. Docker does not pull tokens from a vault, enforce rotation, or decide which apps may know a token. If a process writes a secret there, anyone capable of reading that process or file can still access it.

### 10.2. BuildKit Secret Mounts Are Not Runtime `tmpfs`

Example in a Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=api_token,required=true \
    test -s /run/secrets/api_token
~~~

Build CLI:

~~~bash
# Placeholder; run only with an organization-approved secret source
docker build \
  --secret id=api_token,src=/approved/path/token-file \
  -t secret-check:local .
~~~

A BuildKit secret mount supplies a file **only to that build step** on supporting backends, avoiding `COPY`ing secrets into layers. It does not appear automatically when running containers from the built image.

Conversely, `docker run --tmpfs` creates a runtime directory without **supplying credentials**. To deliver secrets securely to an app, design provisioning, read restrictions, rotation, revocation, and copy cleanup.

### 10.3. Compose Secrets Require Checking the Actual Source

In Docker Compose, a secret can originate from a **file on the host** and be passed into the container via Compose/backend mechanisms. You cannot claim that merely because a service reads from `/run/secrets/name`, the secret definitely **never sits on host disk**. Inspect the secret definition, source path, permissions, and deployment implementation.

**Good security practice:** use a secret manager or orchestrator secrets when managing credentials. Use tmpfs to reduce temporary disk writes when the app works with already-delivered data, treating it as **one defense-in-depth layer**, not a complete security solution.

## 11. Which Data Should Use `tmpfs`?

| Data type | Is tmpfs suitable? | Rationale |
| --- | --- | --- |
| Temporary files from unpacking/transforming data, consumed immediately | Usually yes, if memory allows | Does not need to survive container stop |
| Buffers for fully re-runnable batch jobs | Conditionally | Must tolerate mid-run loss with retry/idempotency |
| Lockfiles, Unix sockets, short-lived runtime state | Usually yes, if app requires them | Matches process/container lifecycle |
| Temporary working copy of a properly provisioned secret | Under strict conditions | Reduces writable-layer writes, yet needs permissions, swap, log, and cleanup controls |
| In-flight uploads not yet committed to durable storage | Only if re-uploadable/re-processable | Restarts lose data and can impact users |
| Database data directory | **No** for durable data | Stopping the container loses data |
| Unacknowledged queue state or uncommitted transactions | Usually no | Losing state can drop jobs or transactions |
| Artifacts shared across multiple containers/nodes | Unsuitable | Tmpfs is not a shared volume |
| Logs required for long-term auditing or forensics | Unsuitable | No retention; ship logs to centralized logging |
| Caches meant to be reused across deployments | Usually no | Tmpfs resets on stop/restart |

A system can combine **tmpfs for scratch space**, **named volumes or object storage for retained data**, and **a secret manager for credentials**. That classifies data by lifecycle and risk rather than file size alone.

## 12. Common Error Troubleshooting

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| `docker run --tmpfs` unsupported | Runtime/platform does not support Linux tmpfs or wrong syntax | Check Docker Engine / container OS; check `docker run --help` |
| App gets `Permission denied` writing file | tmpfs mode/owner mismatches UID/GID or user namespace | `id`, `ls -ld`, `mount`, tmpfs mode/ownership settings |
| `No space left on device` despite free host disk | tmpfs reached its `size` cap | Check `df -h` on mount, `tmpfs-size`, file sizes |
| Container OOMs while using tmpfs | tmpfs pages, heap, and caches combined exceed memory limits | `docker stats`, `.State.OOMKilled`, memory limits |
| Temp files vanish on `docker restart` | Expected tmpfs lifecycle | Move data requiring persistence to a volume/other storage |
| Two containers share `/tmp` path yet see no shared files | Each container gets an isolated mount | Use a shared volume/backend if sharing is the goal |
| File present in image disappears after mounting | tmpfs obscures content at mount target | Choose a separate target; avoid mounting over vital executables/configs |
| `--read-only` yet writes to `/tmp` still succeed | `/tmp` is a writable tmpfs mount | Inspect mounts; do not mistake `--read-only` for making all mounts read-only |
| Data leaked despite residing in tmpfs | Secret also present in env/logs/network/swap/process memory | Review secret delivery, permissions, host policy, logging |
| Compose service ignores updated tmpfs config | Container not recreated or Compose version lacks option | `docker compose config`, `up`, `docker inspect` |
| `df` reports unexpected size | Wrong mount target, option not applied, or viewing different fs | `mount`, `df -h PATH`, inspect `HostConfig.Mounts` |
| `chmod`/`chown` lost after restart | Fresh tmpfs recreated | Apply permissions via mount/init options on every startup |
| App cannot execute scripts in tmpfs | Mount has `noexec` | Review requirement; do not drop `noexec` casually if unneeded |
| Using tmpfs degrades performance / spikes host swap | Memory pressure and page swapping | Measure `docker stats`, host memory/swap, reduce size, adjust architecture |
| `docker volume ls` does not list tmpfs | Tmpfs is not a named volume | Inspect container mounts instead of Docker volume list |

### 12.1. Practical Inspection Command Sequence

~~~bash
# 1. Right Docker daemon and context
docker context show
docker version

# 2. Inspect container mount configuration
docker inspect CONTAINER_NAME \
  --format 'Mounts={{json .Mounts}}'

docker inspect CONTAINER_NAME \
  --format 'Config={{json .HostConfig.Mounts}}'

# 3. Check resources and exit reason
docker stats --no-stream CONTAINER_NAME

docker inspect CONTAINER_NAME \
  --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'

# 4. Read application logs (do not expose secrets in public outputs)
docker logs --tail 50 CONTAINER_NAME
~~~

For images with a shell and filesystem tools, you can also check:

~~~bash
docker exec CONTAINER_NAME sh -c \
  'id; mount | grep tmpfs; df -h /run/work; ls -ld /run/work'
~~~

`docker exec` commands only run while the container is running and the image includes `sh`, `mount`, `df`, and `ls`. For `scratch` or distroless images without a shell, rely on `docker inspect` and authorized external debugging tools.

**Security note:** reading `docker logs`, inspecting secret files, or dumping process environments can capture sensitive data. Never copy logs or dumps into public documents without access controls and redaction.

## 13. Production Selection Workflow for `tmpfs`

Before provisioning a tmpfs mount for a service, determine:

1. **Data lifecycle:** can files be lost on restart, crash, or redeploy?
2. **Sensitivity:** which writable-layer writes, swap, host dumps, or backups must be avoided, and how much does tmpfs actually cover?
3. **Capacity and growth rate:** what is the maximum MiB, and could untrusted user data fill it?
4. **Container resources:** is the memory cgroup sufficient for heap + tmpfs + runtime overhead?
5. **Access permissions:** are UID/GID, directory mode, umask, and individual file permissions right?
6. **Mount options:** do `noexec`, `nosuid`, and `nodev` fit application needs?
7. **Data sharing:** is the file for one container only or needed across multiple replicas/nodes?
8. **Failure behavior:** when tmpfs fills, OOMs, or restarts, does the app retry, roll back, or lose data?
9. **Secret delivery:** where does the app get secrets, and how are they rotated and revoked?
10. **Verification:** have you tested stop/start, non-root permissions, capacity, logging, and Compose deployment?

Example path classification:

~~~text
/app                 code and configs in image, usually read-only
/run/work            tmpfs for short-lived working data
/run/private         tmpfs configured with narrow permissions when genuinely needed
/data                named volume or persistent backend
stdout / stderr      logs sent to collection system
secrets manager      where credentials and their lifecycle are managed
~~~

These paths are illustrative conventions only. Real apps and Dockerfiles must be configured to write to the intended locations; naming a directory `/run/private` does not automatically make it secure without proper mounts, permissions, and policies.

## 14. Self-Check Questions

1. **Does Docker store `tmpfs` as a named volume?** No; it is a temporary filesystem mount created for a container.
2. **Do files in `tmpfs` survive stopping and starting the container again?** No; a fresh mount does not restore old files.
3. **Do two containers both using `--tmpfs /tmp` automatically see the same files?** No.
4. **Why is `tmpfs` not ideal storage for databases?** Data needing durability is lost when the container stops.
5. **Does `tmpfs-size=16777216` pre-allocate 16 MiB of RAM the moment the container starts?** No; it sets the mount's capacity limit.
6. **Can `tmpfs` use swap?** Yes, depending on kernel and host configuration; it does not guarantee data stays strictly in physical RAM.
7. **Does a `noexec` mount stop a program from reading files from `tmpfs`?** No; it primarily blocks executing files directly through the mount.
8. **Does `--read-only` block writes to a `tmpfs` configured as `rw`?** Not necessarily; tmpfs is a separate mount.
9. **Why can running non-root hit `Permission denied` with `tmpfs-mode=0700`?** The runtime user is not the owner of the tmpfs root directory.
10. **Does `tmpfs-mode=0700` automatically give every file inside mode `0600`?** No; file permissions depend on creation mode, umask, and owner.
11. **Does `tmpfs` automatically fetch tokens from a secret manager?** No; it only provides a temporary directory.
12. **When are BuildKit secret mounts used?** During a build-time `RUN` step, not in runtime containers.
13. **Why should Compose secrets not be assumed by default to be `tmpfs` on the host?** Secret sourcing depends on Compose/backend definitions; the source file may live on disk.
14. **Can `tmpfs` fully protect against an attacker with root or Docker daemon privileges on the host?** No; host privileges allow accessing memory, files, and processes.
15. **When an app reports `No space left on device` on `tmpfs`, what should you inspect?** Whether the mount target is right, `df`, `tmpfs-size`, and total memory.
16. **When an app OOMs even though `tmpfs` still has free space, why?** The memory cgroup/host can run out of RAM before the mount cap is reached.
17. **Where should important uploads go after processing?** A persistent volume or durable storage, not tmpfs alone.
18. **Why should temporary files be cleaned up before container termination?** Because the container may stay running a long time or other processes may hold read access; tmpfs lifecycle does not replace per-session cleanup.

## References

- [Docker Docs – tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): using `--tmpfs`, `--mount type=tmpfs`, lifecycle, limits, and swap warnings.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): comparing bind mounts with tmpfs and volumes.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): persistent storage and sharing capabilities.
- [Docker Docs – Docker run](https://docs.docker.com/reference/cli/docker/container/run/): mount options, memory limits, and read-only root filesystems.
- [Docker Docs – Compose services, tmpfs](https://docs.docker.com/reference/compose-file/services/#tmpfs): declaring tmpfs for services.
- [Docker Docs – Compose services, volumes](https://docs.docker.com/reference/compose-file/services/#volumes): long mount syntax for services.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts at build time.
- [Docker Docs – Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Docker Swarm secrets mechanism at runtime.
- [Linux kernel documentation – tmpfs](https://docs.kernel.org/filesystems/tmpfs.html): tmpfs, memory, and swap capability.

**Mental model:** **`tmpfs` is an ephemeral container-attached filesystem on Linux**, suitable for intermediate files that can be discarded on stop/restart; it is not a shared named volume and never replaces persistent storage. Choose `--tmpfs` or `--mount type=tmpfs` with appropriate size limits and permissions, and verify both mount setup and memory usage. For **sensitive data**, tmpfs can reduce writable-layer writes yet **does not eliminate swap, dumps, host privileges, log leaks, or other copies**; combine secret management, runtime hardening, and host policies to meet security objectives.
