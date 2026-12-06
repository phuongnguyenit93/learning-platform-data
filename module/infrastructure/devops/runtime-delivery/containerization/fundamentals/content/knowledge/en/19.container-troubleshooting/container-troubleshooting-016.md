# Debugging Images Without a Shell Using Host Tools or Helper Containers

## Context and Objectives

Some container images are designed to be ultra-minimal. An image may contain only the application executable, runtime libraries, and required assets. `Distroless` images or images built `FROM scratch` typically lack shells like `sh`/`bash`, have no package manager, and omit familiar utilities such as `ps`, `curl`, `ping`, `ip`, or `ss`.

This design shrinks image size, reduces packages needing patches, and lowers attack surface. In exchange, when the application misbehaves, operators cannot casually run:

    docker exec -it api sh

or:

    kubectl exec -it api -- /bin/sh

When no shell exists, that command fails even though the container is running fine. That does not mean the container cannot be debugged. The runtime, Linux host, `procfs`, external observability tools, and helper containers can supply the needed insights without adding a shell to production images.

This lesson belongs to the **Common Container Troubleshooting** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module teaches how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners will be able to:

- Explain why `distroless`, `scratch`, and minimal images may lack a shell.
- Distinguish invoking an existing executable directly from opening a shell inside a container.
- Use `docker inspect`, `logs`, `events`, `stats`, and `top` to collect runtime evidence.
- Inspect processes, filesystems, network namespaces, and cgroups from the host.
- Use `nsenter` and `procfs` to observe containers without tools inside the image.
- Run toolbox containers for network checks or use Docker Debug where supported.
- Use Kubernetes ephemeral containers and node debugging to investigate Pods or nodes.
- Understand limitations around PID namespaces, mount namespaces, access permissions, and filesystem visibility.
- Select the least invasive method for each diagnostic question.
- Document and clean up debug sessions following least privilege.

## Why Do Images Lack a Shell?

### Minimal Images Are an Intentional Design Choice

Traditional images often bundle a fairly complete Linux userspace: shell, core utilities, package manager, libraries, and admin tools. Most applications need only a tiny subset to run.

Common minimal image styles:

- **Distroless:** packages only the app, runtime, and needed libraries; usually omits shells and package managers.
- **Scratch:** empty base image; only explicitly copied files exist in the built image.
- **Minimal runtime image:** strips compilers, package managers, shells, and build tooling from the final stage.
- **Static applications:** statically linked binaries needing minimal filesystem support.

Multi-stage build example:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

    FROM scratch
    COPY --from=build /out/api /api
    ENTRYPOINT ["/api"]

The final stage holds only `/api`. Consequently, `/bin/sh`, `ls`, and `curl` do not exist.

### Benefits and Trade-Offs

| Benefit | Trade-Off |
|---|---|
| Smaller images and fewer packages | No interactive shell or built-in diagnostic tools |
| Fewer packages exposed to CVEs | Harder to inspect directly from inside the container |
| Fewer utilities available for post-compromise abuse | Requires external debugging workflows |
| Clear separation between build and runtime | Requires understanding runtimes, namespaces, and host metadata |

Avoid adding shells and tool suites into every production image solely for convenience. Instead, use external tooling or controlled helper images when needed.

### Shell `exec` Failure Does Not Prove the App Failed

An error like:

    OCI runtime exec failed: exec: "sh": executable file not found in $PATH

merely tells you the runtime found no `sh` binary in the container. It does not mean the main app crashed or stopped working.

Check container status first:

    docker ps -a
    docker inspect api
    docker logs --tail 100 api

In Kubernetes:

    kubectl get pod api -o wide
    kubectl describe pod api
    kubectl logs api -c app --tail=100

If the container is running and serving traffic, the failure is strictly in trying to launch a shell.

## Choosing a Debug Method by Question

No single tool fits every scenario. Before starting a debug session, clarify what question you are answering.

| Question | Appropriate Method |
|---|---|
| Is the container running or exited? | Runtime `inspect`, `ps`, Pod status |
| What error did the app log before stopping? | Runtime logs or centralized log backend |
| Which shells or binaries exist in the image? | Image metadata, image inspection, Docker Debug, or filesystem inspection |
| Which PIDs are running? | Runtime process listing, host `ps`, and `procfs` |
| Is a port listening? | Host `ss` inside the container's network namespace |
| How does DNS resolve from the container? | Toolbox sharing network namespace or network |
| What values are in config files in rootfs? | Host reading via `/proc/PID/root` or compatible debug tool |
| How much CPU/memory is the process using? | Runtime `stats`, cgroups, and metrics backend |
| Which syscall is failing? | Audit/eBPF/`strace` in an authorized environment |
| Is a Pod failing at the node or network layer? | Ephemeral container, node debug, and cluster telemetry |

Start with runtime metadata and logs before escalating to host-level or helper-container tools. This minimizes interference with running workloads.

## First Step: Use the Runtime Instead of a Shell

### Inspecting Docker Status and Config

Run:

    docker ps -a
    docker inspect api

Extract key fields:

    docker inspect --format \
      'id={{.Id}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} pid={{.State.Pid}} image={{.Config.Image}}' \
      api

Useful fields:

- `State.Status` and `State.Running`: whether the container is active or stopped.
- `State.ExitCode` and `State.Error`: outcome of the latest run.
- `State.Pid`: host PID of the container process while running.
- `Config.Image` and `Image`: image reference and image ID.
- `Config.Entrypoint`, `Config.Cmd`, and `Config.User`: startup command and user.
- `HostConfig`: runtime settings such as network, mounts, capabilities, and logging.
- `NetworkSettings`: IPs and network attachments.
- `Mounts`: volumes and bind mounts.

If the container has stopped, `State.Pid` is `0`. You cannot enter namespaces via that PID; rely on `inspect`, `logs`, `events`, and evidence gathered prior to stop.

### Reading Logs and Events

    docker logs --timestamps --tail 200 api
    docker events --since 30m --filter container=api

Logs reveal app-level errors. Events reconstruct `start`, `die`, `oom`, `kill`, or `destroy` timelines while still buffered.

Lacking final log lines does not prove a clean exit. `SIGKILL` or sudden crashes can prevent apps from flushing buffers.

### Checking Processes and Resources

    docker top api
    docker stats --no-stream api

`docker top` lists processes seen inside the container by the runtime. `docker stats` provides point-in-time resource usage. These are great starting signals, though not substitutes for historical time-series metrics.

### Invoking Existing Executables Directly

Lacking a shell does not mean lacking other binaries. If the app binary supports diagnostic flags or subcommands, call it directly:

    docker exec api /app/api --version

Or invoke an internal check command if implemented:

    docker exec api /app/api healthcheck

Exact subcommands depend on the app. `docker exec` does not provide a shell; it launches the specified binary inside the container's filesystem and `PATH`. If the binary is missing or incompatible with the architecture, it still fails.

In Kubernetes as well:

    kubectl exec api -- /app/api --version

If the image lacks auxiliary binaries, you cannot run `ls`, `cat`, or `ps` merely by asking the runtime to execute them.

## Inspecting Images and Filesystems Without a Shell

### Verifying Image and Command

Docker:

    docker image inspect registry.example.com/team/api:1.0

Check `Config.Entrypoint`, `Config.Cmd`, `User`, `WorkingDir`, and `RootFS`. `image inspect` shows static metadata, not live process state.

For multi-layer images, image inspection tools can list files across layers without running a container. For example, inspect or export an image filesystem inside a controlled lab environment.

### Creating a Temporary Container to View the Filesystem

With Docker, create a container without starting the app:

    docker create --name api-fs registry.example.com/team/api:1.0

Export the filesystem:

    docker export api-fs -o api-rootfs.tar

List or extract the archive on the host to inspect rootfs files. Note:

- `docker export` exports the container filesystem, excluding volume-mount contents as a volume backup.
- Volume contents must be inspected separately.
- An unstarted container from `docker create` lacks runtime-generated files.
- Exporting an image does not reveal running process state.
- Archives may contain sensitive data; store and delete per policy.

Remove the temporary container:

    docker rm api-fs

Never treat `export` as a substitute for volume backups or formal forensic imaging.

## Using Tools from the Linux Host

The Linux host can observe containers because containers are simply processes isolated via kernel namespaces, cgroups, and security mechanisms. No shell is required inside the image if the host has tools and sufficient privileges.

### Finding the Container's Host PID

With Docker:

    docker inspect --format '{{.State.Pid}}' api

Suppose this returns `24831`. That is the PID in the host PID namespace, not necessarily PID `1` inside the container.

Inspect the process:

    ps -fp 24831
    cat /proc/24831/status

In `/proc/PID/status`, watch:

- `Name`: process name.
- `State`: process state.
- `Uid` and `Gid`: UID/GID per `procfs`.
- `VmRSS`, `VmSize`: process memory usage.
- `Threads`: thread count.
- `NSpid`: PID chain across nested PID namespaces, if exposed by kernel.

`NSpid` maps host PIDs to container PIDs. Never assume host PID equals container PID.

### Reading the Filesystem via `/proc/PID/root`

Linux exposes the link:

    /proc/<host-pid>/root

With proper permissions, this lets a host process traverse the target process's root filesystem from the host mount namespace.

Example:

    sudo ls -la /proc/24831/root/
    sudo cat /proc/24831/root/etc/os-release
    sudo ls -la /proc/24831/root/app

Even if the image lacks `/bin/sh`, the host can run its own `ls` or `cat` against files inside the container's rootfs through `procfs`.

Access depends on UID, user namespaces, `ptrace` checks, LSMs, and host policy. If receiving `Permission denied`, never automatically enable `privileged` or disable kernel protections; check policy and use authorized workflows.

Never edit production files through `/proc/PID/root` during investigation without an explicit change procedure. Stick to read-only inspection.

### Reading Mount, Cgroup, and Namespace Metadata

Useful files:

    cat /proc/24831/mountinfo
    cat /proc/24831/cgroup
    readlink /proc/24831/ns/net
    readlink /proc/24831/ns/pid
    readlink /proc/24831/ns/mnt
    readlink /proc/24831/ns/user

Meaning:

- `mountinfo`: active mounts in the process's mount namespace.
- `cgroup`: cgroups the process belongs to.
- `ns/net`: network namespace identifier.
- `ns/pid`: PID namespace identifier.
- `ns/mnt`: mount namespace identifier.
- `ns/user`: user namespace identifier.

Inode-style namespace identifiers like `net:[402653xxxx]` verify whether two processes share a namespace.

### Inspecting the Network Namespace with `nsenter`

To inspect sockets and routes inside the container's network namespace, run `nsenter` from the host:

    sudo nsenter -t 24831 -n -- ip addr
    sudo nsenter -t 24831 -n -- ip route
    sudo nsenter -t 24831 -n -- ss -lntp

`-n` enters only the network namespace. Because the mount namespace is unchanged, `ip` and `ss` come from the host—the target image needs none of them.

Test service reachability from inside that network namespace:

    sudo nsenter -t 24831 -n -- curl -v http://127.0.0.1:8080/health

This executes the host's `curl` inside the target's network namespace, where `localhost` is container loopback. To check DNS, note the container's resolver config may differ from the host's; inspect `/proc/24831/root/etc/resolv.conf` or use a tool aligned with both mount and network namespaces.

Avoid passing `nsenter -m` merely to run host tools. Switching mount namespaces resolves executable paths against the container's mount view, where host binaries may not exist. Enter only the namespaces you need.

### PID Namespaces and Process Visibility Limits

You can run:

    sudo nsenter -t 24831 -p -- ps -ef

However, for `ps` to read that PID namespace's process list accurately, `procfs` must match that namespace. Entering only the PID namespace while still viewing host `/proc` yields misleading output.

Often, checking host PID, `NSpid`, and `/proc/PID/status` is sufficient. If you need an in-container process listing, use runtime tools or properly pair PID and mount namespaces rather than blindly passing every `nsenter` flag.

### Preconditions and Limits of Host Debugging

Host debugging typically requires higher privileges than normal CLI usage. Limiting factors include:

- Rootless Docker/Podman and user namespace mappings.
- Linux capabilities of the debug account.
- Yama `ptrace` scope and `procfs` `hidepid`.
- SELinux or AppArmor.
- Read permissions on `/proc/PID/root`.
- Stopped containers or recycled PIDs.
- Operator sitting on a different machine than the container host.
- Runtimes running containers inside a VM or desktop environment.

On Docker Desktop, containers run inside a Linux VM, so container PIDs and filesystems are not directly exposed on Windows. Use Docker CLI/Debug or platform tooling rather than expecting `/proc` on Windows.

## Using Toolbox Helper Containers

### A Toolbox Is Not a Production Image

A helper container can bundle `sh`, `curl`, `dig`, `iproute2`, `ss`, `tcpdump`, and other utilities, letting you inspect workloads from a full toolset.

Two distinct patterns exist:

- **Standalone diagnostic container:** runs on the same Docker network to test DNS and service reachability.
- **Namespace-sharing container:** joins one or more namespaces of the target container to inspect its processes or network.

They are not equivalent. A standalone container on the same network tests service connectivity yet cannot see the target's processes or filesystem.

### Running a Toolbox on the Same Docker Network

Example:

    docker run --rm -it \
      --network app-net \
      nicolaka/netshoot \
      sh

Inside the toolbox:

    dig db
    getent hosts db
    ip route
    nc -vz db 5432
    curl -v http://api:8080/health

Attach the toolbox to the same network as the target service. If the target joins multiple networks, pick the relevant one.

Toolbox images must come from trusted registries, scanned and approved for the environment. Never run unvetted debug images in production merely because they pack many tools.

### Sharing the Target Container's Network Namespace

To run tools directly inside a Docker container's network namespace:

    docker run --rm -it \
      --network container:api \
      nicolaka/netshoot \
      sh

The toolbox joins `api`'s network namespace:

- `localhost` inside the toolbox is shared loopback with `api`.
- Interfaces and routes belong to `api`'s network namespace.
- No separate bridge network endpoint is created.
- The toolbox does not automatically share `api`'s filesystem or mount namespace.

This excels at verifying ports, routes, DNS, and connections from the exact network namespace, though it does not expose the app's environment variables or filesystem view.

### Sharing the PID Namespace

To inspect processes, run the toolbox in the target's PID namespace:

    docker run --rm -it \
      --pid=container:api \
      nicolaka/netshoot \
      sh

Where runtime and configuration permit, the toolbox sees processes in that PID namespace via `procfs`. Reading detailed process info still depends on UID, `ptrace` rules, and host policies.

You can combine network and PID namespaces when genuinely needed:

    docker run --rm -it \
      --pid=container:api \
      --network=container:api \
      nicolaka/netshoot \
      sh

Do not share all namespaces by default. The toolbox still will not automatically see the target's root filesystem; to inspect config files, use Docker Debug or host `procfs` appropriately.

### Docker Debug

Some Docker versions/environments provide the `docker debug` command:

    docker debug api

Docker Debug supplies an interactive toolbox tailored to debug containers or images lacking a shell, providing access to target filesystems and environments without adding shells into the source image.

Availability and exact behavior depend on Docker CLI, Docker Desktop/Engine, and licensing/permissions. If unavailable, fall back to host tools, toolbox containers, or Kubernetes debug workflows.

Docker Debug does not bypass access governance. Debug sessions can access sensitive data; restrict users, duration, and permitted actions.

## Kubernetes: Ephemeral Debug Containers

### Why Ephemeral Containers?

A Pod may run a `distroless` image without a shell, causing `kubectl exec` to fail. Kubernetes provides ephemeral containers to attach a temporary helper container to a running Pod for troubleshooting.

Example:

    kubectl debug -it pod/api-7c9d \
      --image=busybox:1.36 \
      --target=api \
      -- sh

Or with networking utilities:

    kubectl debug -it pod/api-7c9d \
      --image=nicolaka/netshoot \
      --target=api \
      -- sh

Ephemeral containers run inside the Pod and therefore share the Pod's network namespace, enabling checks against `localhost` and Pod networking. Depending on runtime support for target process namespaces, `--target` lets the debug container inspect the target container's PID namespace.

### What Ephemeral Containers Can See

An ephemeral container typically can:

- Share the Pod IP and network namespace.
- Connect over `localhost` to listeners in sibling Pod containers.
- Run DNS, routing, and TCP tools from Pod networking.
- Observe target processes if the runtime supports target process namespace sharing and permissions allow.
- Read endpoints or files explicitly mounted/permitted to the debug container.

It does not automatically share the target container's full root filesystem. Reading target rootfs files may require `/proc/<pid>/root` (when PID namespace sharing and permissions allow) or node-level debugging. Never assume target mounts appear inside the ephemeral container.

### Inspecting Ephemeral Containers

View the Pod:

    kubectl get pod api-7c9d -o yaml

Ephemeral containers appear under:

    spec.ephemeralContainers

Their runtime state appears in `status`. Afterward, ephemeral containers cannot be deleted individually like normal containers; the Pod is typically replaced through the workload lifecycle when debug traces must be removed.

Ephemeral containers are intentional investigative tools. Adding one mutates the Pod object and may be governed by admission policies or RBAC. Log the reason, debug image, operator, and timestamp.

### When the Runtime Does Not Support Target Process Namespaces

If `--target` does not expose the target container's processes, an ephemeral container can still test Pod networking and internal endpoints. For deeper process or filesystem inspection, use node debugging or cluster observability tools.

Never conclude an app is dead merely because `ps` in an ephemeral container shows nothing. Check runtime support, PID namespace sharing, and permissions first.

## Kubernetes: Node Debugging for Host Observation

### Starting a Node Debug Session

To inspect node runtime, filesystem, CNI, or system logs:

    kubectl debug node/NODE_NAME -it \
      --image=ubuntu:24.04

A node debug Pod typically runs with host namespace access and mounts the host filesystem at `/host` per `kubectl debug node` behavior. Exact details vary with Kubernetes version, cluster policy, and debug image.

During the session, inspect the host filesystem:

    ls /host
    chroot /host

From host root, inspect the container runtime, `kubelet`, journal, and node logs. Avoid modifying host state when you only need read-only diagnostics.

### Permissions and Risks

Node debugging grants broad privileges because it reaches host namespaces and filesystems. It is never the first step for routine application bugs.

Use only when:
- Evidence points to node, runtime, or CNI issues.
- Pod-level debugging is insufficient.
- Proper RBAC and approvals are in place.
- Duration is bounded and actions are logged.

Never leave node debug Pods running longer than necessary. Delete debug Pods upon completion where permitted, confirming none linger with sensitive credentials or temp files.

## Debugging with CRI and `containerd` on the Node

In Kubernetes, the container runtime is typically `containerd` or CRI-O. When investigating directly on a node, CRI tools reveal container details even without a shell in the image.

### `crictl`

Common commands:

    crictl ps -a
    crictl pods
    crictl inspect CONTAINER_ID
    crictl logs CONTAINER_ID
    crictl stats

`crictl inspect` exposes runtime metadata such as state, labels, image, and process details depending on runtime/version. `crictl logs` reads container logs via CRI. `crictl exec` can run an existing binary inside the container, yet cannot spawn a shell if none exists.

Example:

    crictl exec CONTAINER_ID /app/api --version

Using `crictl` on a node requires configuring the CRI endpoint and socket permissions. Never run `crictl` from an arbitrary host expecting it to locate a remote node.

### `containerd` and `ctr`

Inspect `containerd` using:

    ctr containers list
    ctr tasks list
    ctr tasks info CONTAINER_ID

`ctr` is a low-level tool rather than a user-friendly Kubernetes interface. `containerd` places Kubernetes resources in the `k8s.io` namespace; specify it explicitly:

    ctr -n k8s.io containers list
    ctr -n k8s.io tasks list

`nerdctl` can offer a Docker-like CLI over `containerd`, depending on environment setup.

Never use `ctr` to alter production tasks when you only need read-only diagnostics. Favor inspect/read-only commands and standard CRI tools.

## Reading Processes and Filesystems from a Kubernetes Node

### Finding Container ID and PID

Start from the Pod:

    kubectl get pod api-7c9d -o wide
    kubectl describe pod api-7c9d

On the target node, run `crictl ps` to locate the container ID, then:

    crictl inspect CONTAINER_ID

Find the host PID in runtime metadata. Field names and JSON layout vary by CRI implementation, so read the live output instead of blindly pasting a JSONPath from another environment.

Once you have the host PID, apply the same `procfs` techniques as with Docker:

    ps -fp PID
    cat /proc/PID/status
    cat /proc/PID/cgroup
    cat /proc/PID/mountinfo
    ls -la /proc/PID/root/

Confirm the PID still belongs to the right container; container restarts assign new PIDs.

### Inspecting the Network Namespace

    sudo nsenter -t PID -n -- ip addr
    sudo nsenter -t PID -n -- ip route
    sudo nsenter -t PID -n -- ss -lntp

These execute node tools inside the process's network namespace, identifying listeners, routes, and interfaces used by the Pod.

Because containers in a Pod share one network namespace, picking a PID from any running container in the Pod exposes the same Pod network namespace.

## Additional Observation Techniques

### Tracing Syscalls with `strace`

To see which syscalls a process invokes and which fail, attach `strace` to the PID:

    sudo strace -p PID

Or filter specific syscalls during a controlled session. Note that `ptrace` may be blocked by Yama, seccomp, capabilities, user namespaces, or LSMs, and attaching `strace` slows execution and alters timing.

Use only with clear justification, authorization, and acceptable performance impact. Never add `SYS_PTRACE` or `privileged` to production workloads casually.

### Packet Capture with `tcpdump`

When suspecting dropped DNS or TCP packets, `tcpdump` on the host or inside the network namespace captures inbound/outbound traffic.

Host example:

    sudo nsenter -t PID -n -- tcpdump -ni any port 53

Requires packet-capture permissions, typically `CAP_NET_RAW` and network privileges. Captures may include sensitive payloads; restrict interfaces, filters, duration, and file storage.

Where permissions or policies disallow packet capture, rely on flow logs, CNI observability, or network plugin metrics.

### eBPF and Node Observability Tools

In supporting environments, eBPF tools trace syscalls, TCP connects, DNS, process lifecycles, and latency without modifying app images. These require elevated host access and kernel compatibility.

Examples include `bpftrace`, BCC, or eBPF-based observability agents. Never run untrusted eBPF scripts in production; use organization-managed toolsets and monitor resource overhead.

### Centralized Metrics and Logs

To pinpoint when an incident began, CLI snapshots and debug sessions are rarely enough. Query metrics/log backends for:
- CPU and memory over time.
- Restart counts and OOM events.
- Request rates, error rates, and latency.
- Logs immediately preceding crashes.
- Node pressure, disk usage, and network errors.
- Distributed traces for failing requests.

Host/debug containers answer point-in-time details; observability backends supply history and fleet-wide context.

## Workflow for Debugging Shell-Less Images

Progress from least invasive to deeper access.

### Step 1: Record Workload Identity

Record:
- Image reference and digest.
- Container ID or Pod UID.
- Node/host.
- Start, restart, and exit timestamps.
- Entrypoint, command, and user.
- Relevant networks, mounts, and resource limits.

This prevents accidentally inspecting a stale container after workload recreation.

### Step 2: Collect Runtime State and Logs

Docker:

    docker inspect api
    docker logs --timestamps --tail 200 api
    docker events --since 30m --filter container=api

Kubernetes:

    kubectl describe pod api-7c9d
    kubectl logs api-7c9d -c app --tail=200
    kubectl logs api-7c9d -c app --previous

If the container stopped, focus on preserved metadata and logs. Do not attempt PID lookups when `State.Pid` is `0`.

### Step 3: Check for Directly Invokable Binaries

Inspect `Entrypoint`/`Cmd` and test a known subcommand if supported by the app. Stop retrying shell invocations once you confirm the image has no shell.

### Step 4: Choose the Narrowest Debug Scope

- Need DNS/TCP from container network: toolbox on same network.
- Need exact network namespace: toolbox on target container network or `nsenter -n`.
- Need host-side process view: inspect PID, `ps`, and `procfs`.
- Need filesystem view: `/proc/PID/root` or Docker Debug.
- Need Pod process/network view: Kubernetes ephemeral container.
- Need node/runtime/CNI view: node debug or `crictl`/`ctr` on that node.

### Step 5: Apply Least Privilege

Request only permissions required for the specific question. Start read-only, avoid mounting the Docker socket into toolboxes needlessly, never default to `--privileged`, and avoid broad capabilities for single utilities.

### Step 6: Collect Timestamped Evidence

Record timestamps, PIDs, container IDs, namespace IDs, networks, commands, and outputs. Align timezones across hosts, collectors, and backends to assemble accurate timelines.

### Step 7: Clean Up Debug Sessions

Terminate toolboxes, ephemeral debug workflows, or node debug sessions per procedure. Clean up temporary files, captures, and credentials, verifying no stray debug containers/Pods remain.

### Step 8: Improve Build or Operations

If ongoing diagnostics are needed, invest in:
- Application health endpoints and metrics.
- Structured logs to `stdout`/`stderr`.
- Separately stored debug symbols or symbol packages.
- Build artifacts with provenance and SBOMs.
- Runbooks leveraging host/debug toolboxes.
- Scanned, versioned dedicated debug images.

You never need to turn production images into full operating systems to achieve strong operability.

## Common Pitfalls When Debugging Minimal Images

| Symptom | Possible Cause | Fix |
|---|---|---|
| `docker exec ... sh` says executable not found | Image has no shell | Use existing binaries, Docker Debug, host tools, or toolbox |
| `kubectl exec ... /bin/sh` fails | `Distroless` image has no shell | Use ephemeral debug container or node debug |
| `docker top` misses expected process | Container stopped, PID namespace, or process replaced | Check state, container ID, and host PID |
| `nsenter -n` runs yet config files missing | Entered network namespace only, not filesystem | Read `/proc/PID/root` or appropriate mount method |
| Network-shared toolbox misses target processes | Joined network namespace only | Join PID namespace or inspect host `procfs` |
| Ephemeral container misses target processes | Runtime lacks target namespace support or restricted | Check runtime, `--target`, RBAC, or use node debug |
| `/proc/PID/root` says `Permission denied` | UID, user namespace, `ptrace` check, or LSM | Check policies and granted privileges |
| Host cannot find container PID | Container runs inside VM or stopped | Use platform runtime CLI/Debug or the actual node |
| `crictl` fails to connect to runtime | Wrong CRI endpoint or missing socket permission | Check managed node/runtime endpoint |
| `strace` cannot attach | `ptrace` blocked or missing privilege | Check security policy; never enable `privileged` casually |
| `tcpdump` captures nothing | Missing capture privilege or wrong namespace/interface | Verify capabilities, interface, and policy |
| Debug session slows the app | Heavy tracing/capture or shared resources | Narrow scope, duration, and sampling |

## Hands-On Lab: Debugging a Container Without a Shell

Goal: use runtime metadata and a toolbox container to investigate a minimal container without modifying the app image.

### Step 1: Launch a Lab Workload

Use an organization-provided minimal app image or a `distroless` image in a lab environment. Record its image digest and command.

Never modify production images directly for lab exercises.

### Step 2: Confirm No Shell Exists

Try intentionally once:

    docker exec api sh

Note the `executable not found` error, then stop repeating that command.

### Step 3: Read Runtime Metadata

    docker inspect api
    docker logs --tail 100 api
    docker top api
    docker stats --no-stream api

Record state, host PID, image, command, user, and resource metrics.

### Step 4: Use a Toolbox on the Same Network

    docker run --rm -it \
      --network container:api \
      nicolaka/netshoot \
      sh

Inspect:

    ip addr
    ip route
    ss -lntp
    cat /etc/resolv.conf
    nc -vz 127.0.0.1 8080

Identify listeners and network namespace. To test connectivity to another service, use the hostname and port the app actually uses.

### Step 5: Observe from the Host

Retrieve PID:

    docker inspect --format '{{.State.Pid}}' api

Substitute the real PID:

    ps -fp PID
    cat /proc/PID/status
    cat /proc/PID/cgroup
    cat /proc/PID/mountinfo
    ls -la /proc/PID/root/

Record `NSpid` and namespace IDs. Do not modify files in rootfs.

### Step 6: Use Docker Debug If Supported

    docker debug api

Inspect filesystem and environment as supported by Docker Debug, comparing results against `inspect` and `procfs`. If unavailable, continue using toolbox and host tools without altering the original image to add a shell.

### Step 7: Clean Up the Lab

Stop and remove the toolbox when finished. Keep necessary notes and evidence, ensuring no credentials or sensitive data remain in the lab directory.

## Key Takeaways

`Distroless`, `scratch`, and minimal images intentionally omit shells and admin utilities. Errors from `docker exec ... sh` or `kubectl exec ... /bin/sh` simply show the binary is absent. Start with runtime `inspect`, `logs`, `events`, `stats`, and process listings; invoke supported app binaries directly when available.

On Linux hosts, inspect containers via host PID, `/proc/PID/status`, `/proc/PID/root`, `mountinfo`, `cgroup`, and namespace links. `nsenter` runs host utilities inside a container's network namespace without needing tools inside the image. Understand PID mapping, `procfs`, user namespaces, LSMs, and access rules instead of entering every namespace or turning on `privileged` by habit.

Toolbox containers can join networks or share PID/network namespaces when required. Docker Debug provides an interactive environment where supported. In Kubernetes, ephemeral debug containers inspect Pod networking and processes (when target namespaces are supported), while node debugging handles deeper node/runtime checks. Choose the least invasive approach, record evidence, and clean up debug sessions afterward.
