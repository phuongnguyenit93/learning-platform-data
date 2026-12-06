# Lab Reducing Runtime Privileges and Verifying Read-Only or Writable Paths

Containers should run with the minimum privileges required by the application. If a process runs as `root`, retains broad Linux capabilities, or can write arbitrarily to the root filesystem, a bug in the application can produce a much larger blast radius than necessary. Docker provides runtime options to reduce privileges, limit resources, and control which paths are writable.

This lab creates a Linux container running with an unprivileged UID/GID, enables a read-only root filesystem, drops Linux capabilities, enables `no-new-privileges`, and configures process, CPU, and memory limits. Learners will verify that the root filesystem cannot be written to while `tmpfs` and a named volume accept writes as configured, then remove and recreate the container to observe data lifecycles. An extension uses a read-only bind mount to test per-mount access controls.

This content belongs to the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles.

## 1. Objectives and Expected Outcomes

After completing this lab, learners will be able to:

- Run a container with an unprivileged UID/GID.
- Distinguish the user inside a container from users on the host.
- Enable a read-only root filesystem via runtime options.
- Designate writable locations using `tmpfs` and named volumes.
- Attach a bind mount in read-only mode.
- Drop unnecessary capabilities and enable `no-new-privileges`.
- Limit process counts, CPU, and memory.
- Use `docker inspect` to verify the actual applied security configuration.
- Use write success/failure checks to verify filesystem policies.
- Distinguish temporary data in `tmpfs` from persistent data in volumes.

Expected outcomes:

| Inspection Target | Configuration | Expected Result |
|---|---|---|
| Main process | UID/GID `10001:10001` | Does not run as `root` |
| Root filesystem | Read-only | Cannot write to `/etc` or `/usr` |
| `/tmp` | `tmpfs` read-write | Writable; data disappears when container is removed |
| `/data` | Named volume read-write | Writable; data persists if volume is preserved and reattached |
| `/config` | Read-only bind mount (extension) | Readable, not writable |
| Linux capabilities | Drop `ALL` | Process receives none of the dropped capabilities |
| Privilege escalation | `no-new-privileges` | Cannot escalate via setuid/file capabilities |
| Process/CPU/memory | Limited | Runtime enforces configured limits |

## 2. Background on Reducing Runtime Privileges

Containers are not absolute security boundaries. Linux containers share the host kernel, so the privileges granted to processes and the runtime configuration directly determine the potential impact if an application is exploited.

A hardened configuration typically combines:

- Running as an unprivileged user.
- A read-only root filesystem.
- Granting writable mounts only at paths the application needs.
- Dropping capabilities, then adding back only those genuinely required.
- Enabling `no-new-privileges`.
- Applying seccomp and AppArmor/SELinux according to host policies.
- Limiting CPU, memory, processes, and related resources.
- Avoiding privileged mode, host PID namespace, or mounting the Docker socket unless explicitly required by the workload.

No single flag replaces proper application privilege design. You must test the actual workload to determine which files it needs to write, which capabilities it requires, and which UID/GID it can run under.

### 2.1. User Inside the Container

Docker can set the default process user via `--user` or the `USER` instruction in an image. For example:

~~~dockerfile
USER 10001:10001
~~~

When the runtime creates the container, the main process executes with UID 10001 and GID 10001 inside the container's user namespace. This UID/GID does not necessarily correspond directly to the same numeric ID on the host if Docker uses user namespace remapping or rootless mode.

Running non-root restricts file access and privileged operations. However, an unprivileged UID can still cause harm within the files, networks, and services it is permitted to access.

### 2.2. Read-Only Root Filesystem

The `--read-only` option mounts the container's root filesystem in read-only mode. Processes cannot modify files residing in image layers or create new files in normal rootfs directories.

A read-only root filesystem does not automatically make all mounts read-only. Volumes or `tmpfs` mounts declared as read-write remain writable. This is an intentional way to constrain writable locations rather than allowing writes across the entire root filesystem.

### 2.3. `tmpfs` and Named Volumes

`tmpfs` is an ephemeral filesystem typically backed by host/kernel memory. Data in `tmpfs` is not retained like volume data after container removal. It suits temporary files, sockets, or short-lived runtime data.

Named volumes have lifecycles independent of containers. When a container is removed while the volume remains, volume data can be reattached to a new container. Volumes require separate management of access permissions, backups, retention, and cleanup.

### 2.4. Read-Only Bind Mounts

A bind mount attaches a host path into the container. It can be mounted read-only so the application can only read configuration or data. Even when the container's root filesystem is read-write, an individual mount flagged `readonly` prevents processes from writing through that mount.

### 2.5. Linux Capabilities

Linux capabilities partition specific root privileges into smaller units. For example, `CAP_NET_BIND_SERVICE` allows binding privileged ports; `CAP_CHOWN` allows changing file ownership; `CAP_SYS_ADMIN` covers a wide range of administrative operations.

Default containers generally receive a limited set of capabilities depending on runtime configuration. For workloads needing no special privileges, drop all capabilities with `--cap-drop ALL`. If an application requires a specific capability, add only that capability after identifying the reason and assessing risk.

### 2.6. `no-new-privileges`

`--security-opt no-new-privileges:true` prevents processes from gaining additional privileges via mechanisms such as setuid executables or file capabilities when executing new programs. It complements running non-root and dropping capabilities.

This option does not replace unprivileged users, filesystem policies, or seccomp. Nor does it strip privileges already held by an elevated process.

## 3. Preparing the Environment

The lab assumes:

- Docker Engine running Linux containers.
- Docker CLI with daemon access permissions.
- Ability to pull the BusyBox image from a registry.
- Ability to create containers, named volumes, and `tmpfs` mounts.
- Bash or an equivalent POSIX shell.

Commands below use Bash/Linux syntax. In PowerShell or Docker Desktop, adjust path syntax and note where the Docker daemon stores bind mounts. Never run cleanup commands on workloads outside the lab.

### 3.1. Checking the Docker Daemon

~~~bash
docker version
docker info --format 'name={{.Name}} os={{.OSType}} arch={{.Architecture}}'
docker context show
~~~

Record the Docker Engine version, OS, architecture, and Docker context. If the CLI connects to a remote daemon, volumes and bind mounts are processed on the daemon's host, not necessarily the machine running your terminal.

### 3.2. Pulling the Test Image

BusyBox includes a shell and basic utilities for running the checks:

~~~bash
docker pull busybox:1.36
~~~

The tag is used solely to fetch the image and inspect its digest. Container creations in the lab must use the digest-based image reference to avoid tag changes between steps.

### 3.3. Retrieving the Full Digest

~~~bash
docker image inspect --format '{{json .RepoDigests}}' busybox:1.36
~~~

Select the full repository digest returned by Docker/registry, for example:

~~~text
busybox@sha256:FULL_DIGEST
~~~

`FULL_DIGEST` is a placeholder; substitute the actual value. Never fabricate a digest or use a bare tag string. If `RepoDigests` is empty, query the registry with an appropriate OCI tool or obtain the digest from a release pipeline.

Assign the reference:

~~~bash
IMAGE_REF='busybox@sha256:FULL_DIGEST'
docker pull "$IMAGE_REF"
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} repo_digests={{json .RepoDigests}}' "$IMAGE_REF"
~~~

Record the image ID and platform. If the digest is a multi-platform OCI image index, use the same daemon and platform throughout the lab to compare image IDs.

### 3.4. Checking Which User the Image Runs As by Default

~~~bash
docker run --rm "$IMAGE_REF" id
~~~

The BusyBox image typically defaults to `root` if no `USER` is configured. Check actual output rather than assuming. This result serves as a baseline against the hardened container.

## 4. Preparing a Named Volume with Proper Write Permissions

The runtime container will run as UID/GID `10001:10001`. The named volume needs ownership or permissions allowing that user to write data.

### 4.1. Choosing a Dedicated Lab Volume Name

Check if the volume exists:

~~~bash
docker volume inspect runtime-lab-data
~~~

If the volume already exists, do not alter its ownership or delete its data. Pick another dedicated name for this run, such as `runtime-lab-data-01`, and use that exact name consistently in subsequent commands.

If it does not exist:

~~~bash
docker volume create runtime-lab-data
docker volume inspect runtime-lab-data
~~~

### 4.2. Initializing Volume Ownership

A newly created volume may default to `root` ownership. Use a temporary helper container to prepare the directory:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,source=runtime-lab-data,target=/data \
  "$IMAGE_REF" \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
~~~

This is an intentional setup step running a helper as `root` to initialize ownership. The application container in the next section still runs with an unprivileged UID/GID. If the host uses rootless Docker or user namespace remapping, `chown` may be affected by UID/GID mapping; adjust ownership according to your environment and verify with an actual write test.

Do not run this command on a volume containing existing data without understanding its ownership and data policies.

## 5. Creating a Container with Least Privilege

Create a container with a read-only root filesystem, an unprivileged user, and explicitly declared writable paths:

~~~bash
docker run -d \
  --name runtime-hardening-lab \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777,uid=10001,gid=10001 \
  --mount type=volume,source=runtime-lab-data,target=/data \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Parameters:

| Parameter | Effect |
|---|---|
| `--user 10001:10001` | Runs process with unprivileged UID/GID |
| `--read-only` | Mounts root filesystem in read-only mode |
| `--cap-drop ALL` | Drops Linux capabilities from container processes |
| `--security-opt no-new-privileges:true` | Prevents privilege escalation via setuid executables or file capabilities |
| `--pids-limit 64` | Limits process/task count per daemon support |
| `--memory 128m` | Sets container memory limit |
| `--cpus 0.5` | Limits CPU allocation per Docker/cgroup configuration |
| `--tmpfs ... /tmp` | Creates an in-memory temporary writable path with specified mount options |
| `--mount type=volume ... /data` | Mounts the named volume read-write at `/data` |

The BusyBox shell runs a loop to keep the container active. This is a test workload; real applications require their own commands, ports, environments, and dependencies.

### 5.1. Why Drop `ALL`?

The lab drops `ALL` to make the minimal-privilege baseline easy to observe. A typical web application listening on an unprivileged port and performing no special kernel operations often requires zero capabilities. If an application needs to bind a port below 1024, manage networking, or change ownership, evaluate the exact capability and add only what is needed.

Never add `CAP_SYS_ADMIN` as a generic fix. That capability has a very broad scope and can weaken isolation boundaries.

### 5.2. Why Does `/tmp` Include `noexec`, `nosuid`, and `nodev`?

- `noexec` restricts executing binaries directly from the temporary filesystem.
- `nosuid` disables setuid/setgid behavior on the mount.
- `nodev` ignores device nodes on the mount.
- `size` bounds `tmpfs` capacity.
- `uid`/`gid` and `mode` define initial ownership and permissions for the directory.

These options add extra controls over temporary data. If an application needs to execute temporary files or use another mount type, assess the requirement and relax controls only within the needed scope.

## 6. Inspecting Actual Runtime Configuration

Read container details:

~~~bash
docker inspect --format 'id={{.Id}} image={{.Image}} user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} cap_drop={{json .HostConfig.CapDrop}} security_opt={{json .HostConfig.SecurityOpt}} pids_limit={{.HostConfig.PidsLimit}} memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}' runtime-hardening-lab
~~~

Verify the output confirms:

- `Config.User` is `10001:10001`.
- `ReadonlyRootfs` is `true`.
- `CapDrop` contains `ALL`.
- `SecurityOpt` contains `no-new-privileges:true`.
- `PidsLimit`, `Memory`, and `NanoCpus` match the configured values.

Field names or formatting can vary by Docker Engine version. If a field is absent in your version, inspect full `HostConfig`, while protecting the output since `inspect` can contain sensitive data.

### 6.1. Checking Mounts

~~~bash
docker inspect --format '{{json .Mounts}}' runtime-hardening-lab
~~~

Verify:

- `/data` is a volume mount with `RW` equal to `true`.
- `/tmp` is a `tmpfs` mount; depending on Docker version, mount info may appear under `HostConfig.Tmpfs` instead of the `Mounts` list.
- No unexpected mounts shadow paths being tested.

Inspect `tmpfs` configuration:

~~~bash
docker inspect --format '{{json .HostConfig.Tmpfs}}' runtime-hardening-lab
~~~

### 6.2. Checking the Process User

~~~bash
docker exec runtime-hardening-lab id
docker exec runtime-hardening-lab sh -c 'id -u && id -g'
~~~

Expected output is UID `10001` and GID `10001`. This is the identity inside the container. When using user namespace remapping or rootless mode, the corresponding host UID/GID may differ.

## 7. Verifying the Read-Only Root Filesystem

The application process runs as UID 10001. To separate the read-only check from ordinary Unix permission errors, an operator with Docker daemon privileges can run `docker exec` as `root` inside the lab container and attempt writing to the rootfs. This check is strictly for the lab operator; it is not a privilege granted to the application.

~~~bash
if docker exec --user 0:0 runtime-hardening-lab sh -c 'printf "must fail\n" > /etc/runtime-lab-denied'; then
  echo "FAIL: root filesystem accepted a write"
  exit 1
else
  echo "PASS: root filesystem is read-only"
fi
~~~

Expected result: the write fails because the root filesystem is mounted read-only. The Docker daemon retains administrative control over containers; running `docker exec --user 0:0` in the lab does not mean the application process runs as `root`.

### 7.1. Testing Another Path

Try writing into an image-layer directory:

~~~bash
if docker exec --user 0:0 runtime-hardening-lab sh -c 'printf "must fail\n" > /usr/runtime-lab-denied'; then
  echo "FAIL: /usr accepted a write"
  exit 1
else
  echo "PASS: /usr is read-only"
fi
~~~

Choose a non-existent filename inside a path belonging to the root filesystem. If the parent directory itself does not exist, an error could reflect a missing directory rather than read-only enforcement; use a directory guaranteed to exist in the image such as `/etc` or `/usr` and read the error message.

### 7.2. Distinguishing Read-Only Errors from Permission Denied

If writing as UID 10001 to `/etc`, the command fails due to Unix directory permissions even on a read-write rootfs. Testing as `root` inside the container confirms read-only mount enforcement. Then use the application UID to verify normal access permissions.

A message such as `Read-only file system` is direct evidence of the mount policy. `Permission denied` can stem from mode/ownership, ACLs, SELinux/AppArmor, or other policies; never jump to conclusions from exit codes alone.

## 8. Verifying the Writable Temporary Path

Write a file in `/tmp` as the application user:

~~~bash
docker exec runtime-hardening-lab sh -c 'printf "temporary runtime data\n" > /tmp/runtime-proof.txt && cat /tmp/runtime-proof.txt'
~~~

Expected result: writing and reading succeed. `/tmp` is mounted as read-write `tmpfs` with ownership/mode allowing UID 10001 to write.

### 8.1. Confirming the File Is Not in the Root Writable Layer

The `tmpfs` mount overlays `/tmp` on the root filesystem. Files in `tmpfs` belong to the temporary mount, not to the container's root writable layer. `docker diff` typically does not list contents inside mounts as rootfs changes.

Check the mount and file:

~~~bash
docker exec runtime-hardening-lab sh -c 'ls -ld /tmp && ls -l /tmp/runtime-proof.txt'
docker inspect --format '{{json .HostConfig.Tmpfs}}' runtime-hardening-lab
~~~

### 8.2. `tmpfs` Is Not for Persistent Storage

`tmpfs` is bound to the container/mount lifecycle. When the container is removed, `tmpfs` contents are not preserved like named volumes. Use `tmpfs` for regenerable temporary data, not for databases, uploads, or files requiring persistence across recreates.

## 9. Verifying the Writable Named Volume

Write data to `/data`:

~~~bash
docker exec runtime-hardening-lab sh -c 'printf "persistent volume data\n" > /data/volume-proof.txt && cat /data/volume-proof.txt'
~~~

Expected result: success because the named volume is mounted read-write and ownership was prepared for UID/GID 10001.

Verify ownership:

~~~bash
docker exec runtime-hardening-lab sh -c 'id && ls -ld /data && ls -l /data/volume-proof.txt'
~~~

If writing fails, check:

- Whether the volume name matches the created volume.
- Whether the mount target is `/data`.
- Whether the mount is `RW` rather than `readonly`.
- Whether directory ownership and mode allow UID 10001 to write.
- Whether rootless/user namespace mapping affects UIDs.
- Whether SELinux labels or host policies block the mount.

Never fix permission issues by running the whole application as `root`. Adjust volume ownership or ACLs per actual requirements and re-verify.

## 10. Proving the Root Filesystem Is Unwritable While Mounts Remain Writable

At this stage, the same container must yield three outcomes:

| Path | Filesystem Type | Test | Outcome |
|---|---|---|---|
| `/etc` | Read-only root filesystem | Write as `root` inside container | Fails |
| `/tmp` | Read-write `tmpfs` | Write as UID 10001 | Succeeds |
| `/data` | Read-write named volume | Write as UID 10001 | Succeeds |

The key takeaway is that `--read-only` locks only the root filesystem. Separately declared mounts can retain write access if required by the application. Therefore, inventory all mounts and grant writable mounts only where needed.

### 10.1. Verifying Files Were Not Created in the Wrong Place

~~~bash
docker exec runtime-hardening-lab sh -c 'test -f /tmp/runtime-proof.txt && test -f /data/volume-proof.txt'
~~~

Record the contents and timestamp. Do not put real sensitive data into lab files.

## 11. Extension: Read-Only Bind Mount

Bind mounts are suitable when an application needs to read configuration files managed by the host or deployment system. Create a config directory on the Docker host:

~~~bash
mkdir -p ./runtime-lab-config
printf "mode=lab\n" > ./runtime-lab-config/app.conf
~~~

Attach that directory to a container in read-only mode:

~~~bash
docker run -d \
  --name runtime-bind-ro-lab \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=bind,source="$(pwd)/runtime-lab-config",target=/config,readonly \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Read the file:

~~~bash
docker exec runtime-bind-ro-lab cat /config/app.conf
~~~

Try writing as `root` inside the container:

~~~bash
if docker exec --user 0:0 runtime-bind-ro-lab sh -c 'printf "blocked\n" > /config/should-not-exist'; then
  echo "FAIL: bind mount accepted a write"
  exit 1
else
  echo "PASS: bind mount is read-only"
fi
~~~

Inspect `Mounts`:

~~~bash
docker inspect --format '{{json .Mounts}}' runtime-bind-ro-lab
~~~

The `RW` field for the bind mount must be `false`. A read-only bind mount lets the container read configuration without modifying host contents. With a remote daemon, the source path must exist on the Docker host or be shared by Docker Desktop as configured.

## 12. Verifying Capabilities and `no-new-privileges`

### 12.1. Inspecting Capabilities

You can view a process's capability status from `/proc` if the image includes suitable tools or using a compatible debug image. In the lab, `inspect` confirms Docker's configuration:

~~~bash
docker inspect --format '{{json .HostConfig.CapDrop}}' runtime-hardening-lab
docker inspect --format '{{json .HostConfig.CapAdd}}' runtime-hardening-lab
~~~

Expected result: `CapDrop` includes `ALL` and `CapAdd` is empty/null if no capabilities were added. To verify kernel process status directly, inspect `CapEff` in `/proc/<pid>/status` from the host or an appropriately privileged debug container.

### 12.2. Checking `no-new-privileges`

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' runtime-hardening-lab
~~~

Output must contain `no-new-privileges:true`. Depending on Docker version, you can also check `NoNewPrivs` in `/proc/<pid>/status`. Do not test arbitrary setuid executables on the host; if deeper verification is needed, use a controlled lab image free of sensitive data.

### 12.3. When an Application Requires a Capability

If an application needs to bind port 80 directly, a preferred option may be letting a reverse proxy publish port 80 and forward traffic to an unprivileged container port. If `CAP_NET_BIND_SERVICE` is still required, add only that capability:

~~~bash
--cap-drop ALL --cap-add NET_BIND_SERVICE
~~~

Evaluate the justification and scope, then retest. Never add a broad set of capabilities merely to work around an undiagnosed error.

## 13. Checking Resource Limits

The lab configured PID, memory, and CPU limits:

~~~bash
docker inspect --format 'pids={{.HostConfig.PidsLimit}} memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}' runtime-hardening-lab
~~~

Values must match your configured parameters. On Linux, Docker enforces these limits via cgroups according to host capabilities and cgroup version.

### 13.1. Observing Resource Usage

~~~bash
docker stats --no-stream runtime-hardening-lab
docker top runtime-hardening-lab
~~~

`docker stats` shows instantaneous usage; `docker top` lists processes. Neither proves every limit works under stress, but they help verify the container is running and capture a baseline.

### 13.2. PID Limits

`PidsLimit` caps the number of tasks/processes a container can spawn. For applications that spawn many workers or child processes, setting the limit too low can prevent startup or worker creation. Size it from load and actual measurements.

### 13.3. Memory and CPU

Memory limits can trigger OOM kills if exceeded. CPU quotas can cause throttling when CPU demand increases. Hardening requires balancing blast-radius reduction against availability; monitor restarts, OOM events, latency, and throttling.

If the host does not support or enable a required cgroup controller, Docker may reject the option or fail to enforce it as expected. Verify the daemon and host rather than assuming all Linux hosts behave identically.

## 14. Testing Restart vs. Recreate

Capture evidence before removing the container:

~~~bash
docker inspect --format 'id={{.Id}} image={{.Image}} user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}}' runtime-hardening-lab
docker exec runtime-hardening-lab sh -c 'cat /data/volume-proof.txt && cat /tmp/runtime-proof.txt'
~~~

Stop and start the same container:

~~~bash
docker stop runtime-hardening-lab
docker start runtime-hardening-lab
~~~

Check:

~~~bash
docker exec runtime-hardening-lab sh -c 'cat /data/volume-proof.txt && cat /tmp/runtime-proof.txt'
~~~

On `stop`/`start` alone, the container and its mounts are preserved, so `tmpfs` and volume data may remain. This is not a recreate test.

### 14.1. Removing and Recreating the Container

Record the ID, then remove the container:

~~~bash
docker inspect --format '{{.Id}}' runtime-hardening-lab
docker rm -f runtime-hardening-lab
~~~

Recreate from the same digest and reattach the volume:

~~~bash
docker run -d \
  --name runtime-hardening-lab \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777,uid=10001,gid=10001 \
  --mount type=volume,source=runtime-lab-data,target=/data \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Check data:

~~~bash
docker exec runtime-hardening-lab sh -c 'cat /data/volume-proof.txt'
docker exec runtime-hardening-lab sh -c 'if test -f /tmp/runtime-proof.txt; then echo "UNEXPECTED"; exit 1; else echo "PASS: tmpfs reset"; fi'
~~~

Expected results:

- `/data/volume-proof.txt` remains because the named volume was preserved and reattached.
- `/tmp/runtime-proof.txt` is gone because a fresh `tmpfs` was created.
- The new Container ID differs from the old ID.
- The Image ID stays the same on the same platform.
- Runtime security configuration remains active because the recreate command re-declared all hardening options.

### 14.2. Recreating a Container Does Not Automatically Preserve Runtime Settings

When recreating, `--user`, `--read-only`, `--cap-drop`, `--security-opt`, resource limits, and mounts must be re-declared in Compose, deployment manifests, or creation commands. An image digest pins only image content; it does not carry over all runtime settings of the previous container.

In production, keep runtime configuration in source-controlled deployment manifests and verify after rollout.

## 15. Extension: Understanding User Namespaces

`--user` sets the UID/GID inside the container. User namespace remapping or rootless Docker additionally maps container UIDs/GIDs to different host UIDs/GIDs for stronger isolation.

Distinguish:

- Non-root container user: process runs with a non-zero UID inside the current namespace.
- User namespace remapping: container UIDs/GIDs are mapped to an unprivileged UID/GID range on the host.
- Rootless Docker: both the daemon and containers operate under an unprivileged host user, subject to rootless environment constraints.

You cannot infer the host UID solely from `id` inside the container. Inspect daemon configuration and mappings in managed environments. Do not enable or alter `userns-remap` on a production host just to complete a lab; that is a daemon-wide change affecting file ownership and volumes.

## 16. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| App fails to start with `--read-only` | App needs to write to `/var`, `/run`, or another directory | Identify exact paths and grant needed `tmpfs`/volume |
| Writing to `/data` returns `Permission denied` | Volume ownership/mode prevents writes by app UID | Prepare proper ownership/ACLs and verify user namespace |
| Writing to `/tmp` fails | `tmpfs` lacks permissions or UID/GID mismatch | Check mount options, `mode`, `uid`, and `gid` |
| Process still runs as `root` | `--user` not applied or image/entrypoint switches user | Check `Config.User` and `id` in running process |
| Container cannot bind low ports | `CAP_NET_BIND_SERVICE` was dropped | Use a proxy/unprivileged port or add only that capability after review |
| Process cannot spawn children | `PidsLimit` too low | Measure demand and adjust limit |
| Container gets OOM-killed | Memory limit lower than demand | Measure memory, set appropriate limit and request |
| CPU throttling increases | Low CPU quota or increased workload | Measure CPU and adjust quota/capacity |
| `tmpfs` file persists after `docker stop/start` | Old container still exists | Distinguish restart from remove/recreate |
| Volume file disappears | Volume deleted or not reattached properly | Check volume identity and lifecycle |
| Bind mount is still writable | Mount not set to `readonly` or checked wrong path | Check `HostConfig`/`Mounts` and test exact target |
| `--read-only` does not lock `/data` | Volume is a separate read-write mount | Expected behavior; set volume `readonly` if app only needs reads |

## 17. Lab Grading Criteria

| Criterion | Required Evidence | Pass Condition |
|---|---|---|
| Image pinning | Image reference with digest | Same digest used across creations |
| Unprivileged user | `docker inspect` and `id` output | Main process runs as chosen UID/GID |
| Read-only rootfs | Write test as `root` fails | Evidence of `Read-only file system` or `readonly` mount |
| Writable `tmpfs` | Create/read file in `/tmp` | Write succeeds as application UID |
| Writable volume | Create/read file in `/data` | Write succeeds per granted ownership |
| Read-only bind mount | `inspect Mounts` and failed write | `RW=false` and cannot write through mount |
| Capabilities | `inspect CapDrop/CapAdd` | `ALL` dropped; additions justified if any |
| `no-new-privileges` | `inspect SecurityOpt` | `no-new-privileges:true` configured |
| Resource limits | `inspect HostConfig` | PIDs, memory, and CPU match expected values |
| Recreate | Container ID before/after and file check | `tmpfs` resets; volume persists when reattached |
| Report | Results table and explanation | Distinguishes permission errors from read-only errors |

## 18. Result Report Template

~~~text
LAB: Runtime privilege reduction
IMAGE_REF:
PLATFORM:
IMAGE_ID:

CONTAINER_ID:
CONFIG_USER:
READONLY_ROOTFS:
CAP_DROP:
SECURITY_OPT:
PIDS_LIMIT:
MEMORY_LIMIT:
CPU_LIMIT:

WRITE_ROOTFS_AS_ROOT:
WRITE_TMPFS_AS_APP_USER:
WRITE_VOLUME_AS_APP_USER:
WRITE_READONLY_BIND_AS_ROOT:

CONTAINER_ID_AFTER_RECREATE:
IMAGE_ID_AFTER_RECREATE:
TMPFS_FILE_AFTER_RECREATE:
VOLUME_FILE_AFTER_RECREATE:

CONCLUSION:
~~~

Record actual output rather than guessed values. If a command is unsupported by the host/runtime, record the version and exact error message instead of marking it passed.

## 19. Cleanup

After saving evidence, remove only the containers created for the lab:

~~~bash
docker rm -f runtime-hardening-lab
docker rm -f runtime-bind-ro-lab
~~~

Remove the named volume only if it was freshly created for the lab and data is no longer needed:

~~~bash
docker volume rm runtime-lab-data
~~~

If you used a different volume name, substitute the exact name you created. Delete the lab bind mount directory on the Docker host when no longer needed:

~~~bash
rm -rf ./runtime-lab-config
~~~

Never run `docker volume prune`, `docker system prune`, or broad deletion commands on shared hosts. The image can be kept for other practice labs.

## 20. Conclusion

Reducing runtime privileges combines an unprivileged user, a read-only root filesystem, intentional writable mounts, minimal capabilities, `no-new-privileges`, and resource limits. `--read-only` locks the root filesystem without automatically locking separate volume or `tmpfs` mounts; therefore, you must inventory mounts and verify write permissions path by path.

In this lab, the process runs as UID/GID `10001:10001`, the rootfs rejects writes, `/tmp` accepts writes on `tmpfs`, and `/data` accepts writes on the named volume. When removing and recreating the container from the same digest, `tmpfs` starts fresh while volume data persists if preserved and reattached. These checks help pinpoint where an application genuinely requires write access, eliminate unnecessary privileges, and maintain reproducible runtime configurations across deployments.
