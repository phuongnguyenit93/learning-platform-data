# Resource Limits and System Service Integration

> **Learning Context:** This lesson belongs to the **Running Rootless** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module develops container security thinking from image design/build, vulnerability scanning, SBOM, and registry protection through Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson explains how **rootless containers consume host resources**, how **cgroup v2 and systemd** enforce limits, and how to integrate rootless workloads into an auditable service lifecycle.

**Core Message:** Rootless reduces host privileges of the engine/containers in supported configurations, yet **does not automatically impose limits on CPU, RAM, process counts, disk space, or network traffic**. A workload running under an unprivileged UID can still exhaust all resources that the host account or node is permitted to consume. For production governance, verify both **actual enforcement of resource limits** and **safe startup, self-recovery, logging, and controlled service shutdown**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish resource limits at the **container**, **user account parent cgroup**, **systemd service**, **host**, and **orchestration platform quota** layers.
2. Explain how cgroup v2 represents CPU, memory, PIDs, and I/O; distinguish hard quotas, relative weights, observational stats, and delegation rights.
3. Verify whether rootless Docker/Podman supports and actually enforces `--memory`, `--cpus`, and `--pids-limit` in a given environment.
4. Organize a rootless engine or container as a **user service via systemd**, understanding the user manager, `XDG_RUNTIME_DIR`, service restarts, login sessions, and `linger`.
5. Write and read a basic **Podman Quadlet** configuration or equivalent integration plan, protecting sockets, data, registry credentials, and logs.
6. Design test suites for post-reboot startup, controlled shutdown, OOM, disk exhaustion, monitoring, and rollback without widening host privileges.

## 2. Opening Scenario: Rootless Yet Taking Down the Whole Runner

A DevSecOps team runs test containers with rootless Docker on a CI machine having 8 CPUs, 16 GiB RAM, and multiple jobs sharing the `ci-runner` host account. One job loops spawning thousands of child processes; a second generates massive temporary data; a third specifies `--memory=512m`, yet due to missing cgroup delegation, the limit is not enforced as expected.

The host can suffer memory pressure, full log disks, sluggish processing, and widespread job failures. The rootless daemon does not run under host UID 0, yet **it is still allowed to consume resources** within the account and cgroups it sits in.

Operations discovers more: the rootless daemon was started by an employee in an interactive login session, so when that person logged out, running containers lost service; monitoring dashboards merely read `docker inspect`, reporting memory limits were "configured" without checking whether the kernel enforced them.

**Three questions to solve:**

1. **Who is authorized to consume resources?** The container, host account, user manager, or orchestrator?
2. **Is the kernel actually enforcing the limit?** Or does it exist only as a CLI/manifest parameter?
3. **Who manages the service lifecycle?** On reboot, logout, crash, OOM, or update, what starts, stops, logs, and recovers it?

## 3. Rootless Is Not Complete Resource Isolation

### 3.1. What Goals Do Rootless and Non-Root Solve?

| Control | Primary Objective | What Is Not Automatically Guaranteed |
|---|---|---|
| Dockerfile `USER 10001` / Docker `--user` | App runs with unprivileged UID/GID inside container | Host daemon is rootless; memory/CPU quotas exist |
| **Rootless** Docker/Podman | Reduces host privileges of container creation/management | Kernel has zero bugs; container cannot exhaust RAM/PIDs |
| User namespace | Maps UID/GID between container namespace and parent namespace | CPU/memory resource limits |
| Linux capabilities/seccomp/LSM | Restricts kernel privileges and behavior | Resource fairness, disk quotas, recoverability |
| **cgroups** | Accounts/controls resources for process groups | Secret confidentiality or rootless identity |
| **systemd user service** | Manages startup/shutdown/restart/logs and certain service limits | Does not decide image policy, registry trust, or workload isolation |
| CI/Kubernetes quotas/limits | Allocates resources at orchestration layer | Host cgroups are properly configured if runtime lacks support |

A sound combination for standard workloads may be **rootless engine + non-root app + cgroup v2 limits + service manager + disk/network limits + credential policies**. Each layer needs separate evidence.

### 3.2. Hard Limits vs. Relative Priorities

- **Hard limit:** a ceiling, such as max memory or max PIDs; hitting the ceiling triggers denial, throttling, or OOM depending on the controller.
- **Relative weight/share:** relative priority when cgroups contend for resources; not necessarily a hard ceiling.
- **Reservation/soft protection:** target or priority mechanism during resource reclaim; does not permanently lock physical RAM/CPU.
- **Platform-level quota:** budget ceiling across multiple jobs/Pods, which may combine with or differ from kernel limits.

For example, `--cpus=1` generally sets a CPU quota roughly equal to one CPU core per period, **not pinning the process to CPU #1**. Meanwhile, CPU weight governs relative sharing under contention rather than setting an absolute cap.

## 4. The Cgroup v2 Model for Rootless Workloads

### 4.1. What Are Cgroups?

Linux control groups (**cgroups**) organize processes into a tree and apply resource controllers. With **cgroup v2**, the system uses a unified hierarchy; controllers such as `cpu`, `memory`, `pids`, or `io` are enabled down branches per kernel rules.

~~~mermaid
flowchart TD
    H["Host kernel / cgroup v2 tree"] --> U["user.slice: user account group"]
    U --> A["user-1001.slice / user@1001.service (illustrative)"]
    A --> S["systemd --user manager / app.slice"]
    S --> E["Rootless engine or user service"]
    E --> C1["Container A cgroup"]
    E --> C2["Container B cgroup"]
    C1 --> P1["PID/process A"]
    C2 --> P2["PID/process B"]
~~~

**Diagram is conceptual only.** Actual cgroup paths vary by distro, systemd, Docker/Podman, cgroup manager, and how services/scopes are created. Rootless Docker may place containers in branches differing from guesses based on `docker.service`; always inspect **ControlGroup and `/proc/<pid>/cgroup` of the exact process**.

### 4.2. Parent Cgroup Limits Constrain Child Cgroups

If a host account has a 4 GiB RAM budget and runs two containers each set to `--memory=3g`, neither is guaranteed 6 GiB total. **Parent-level constraints** also apply; the effective cap depends on the entire cgroup tree.

Similarly, containers with individual CPU quotas cannot exceed the parent cgroup's CPU limit under contention. When container A appears "properly configured" yet still hits throttling or OOM, check **parent branches**, competing workloads, and host memory/CPU pressure.

### 4.3. Delegation: Can Regular Users Manage Child Cgroups?

An unprivileged host account cannot write arbitrarily to every cgroup v2 file. On systems using systemd, **delegation** grants a unit/service control over its cgroup subtree within bounds permitted by the kernel and system manager.

A rootless engine needs this mechanism to create child cgroups and activate delegated controllers. **Having cgroup v2 does not guarantee user-service delegation**, and having delegation does not guarantee every controller (especially I/O/cpuset) is available.

Distinguish:

1. Does the kernel/system run cgroup v2?
2. Are required controllers present and enabled along the relevant subtree?
3. Has the system manager delegated the subtree/permissions to the rootless engine?
4. Does the runtime have a supporting cgroup driver?
5. Are resulting limits enforced by the kernel on the **target process**?

Never skip steps (3)–(5) merely because the CLI accepted a flag.

### 4.4. Key Cgroup v2 Files to Understand

| Common File | What It Reflects | How to Use in Verification |
|---|---|---|
| `cgroup.controllers` | Controllers available at a cgroup node | Check host/controller capability; does not prove controller is delegated |
| `cgroup.subtree_control` | Controllers activated for children per kernel rules | Explains why a container fails to receive an expected controller |
| `cgroup.procs` | PIDs belonging to a cgroup | Match real processes to the branch enforcing policy |
| `cpu.max` | CPU quota and period in microseconds, or `max` | Distinguish CPU ceiling from usage metrics |
| `cpu.weight` | Relative CPU sharing weight | Do not mistake for a hard limit |
| `cpu.stat` | Usage and throttling stats (fields depend on kernel/controller) | Check quota effectiveness and CPU pressure |
| `memory.max` | Hard memory ceiling or `max` | Verify real kernel memory configuration |
| `memory.high` | Threshold triggering memory reclaim/throttling per kernel rules | Not a hard limit |
| `memory.current` | Memory currently accounted to the cgroup | Observe current consumption |
| `memory.events` | Events such as `high`, `max`, `oom`, `oom_kill` | Detect pressure/OOM within cgroup scope |
| `pids.max` / `pids.current` | Ceiling and current count of tasks/PIDs | Monitor fork/thread storms |
| `io.max` / `io.stat` | I/O limits/stats when controller and backing device support it | Do not confuse with disk capacity quotas |

Not every file exists in every cgroup/namespace or supports every feature. A container may have `/sys/fs/cgroup` mounted read-only; **reading** may work, yet modifying limits from inside the container should not be the administrative mechanism. Some counters exclude components learners expect due to kernel/version/accounting and placement nuances.

## 5. Essential Types of Resource Limits

### 5.1. CPU: Quota Is Not Pinning

Suppose a rootless engine runs two jobs:

- Job A needs up to **1 CPU** equivalent.
- Job B needs up to **0.5 CPU** equivalent.

Flags like `--cpus=1` or `--cpus=0.5` in Docker/Podman ask the runtime to configure CPU quotas when supported. In cgroup v2, `cpu.max` may show quota and period:

~~~text
# Example of one CPU equivalent in a 100000-microsecond period:
100000 100000

# Example with no hard CPU quota at the observed branch:
max 100000
~~~

Items to measure:

1. How much CPU did the CLI flag request?
2. Is `cpu.max` inside the container's real cgroup right?
3. Does `cpu.stat` show throttled time under load?
4. Does a parent cgroup impose a tighter cap?
5. Does the app suffer latency spikes from too tight a CPU limit?

**Never infer** a CPU limit is active solely because a container runs rootless or `docker inspect` shows a `NanoCpus` value.

### 5.2. RAM: `memory.max`, OOM, and Business Impact

`--memory=512m` usually requests a hard memory limit around 512 MiB per Docker's suffix rules, depending on runtime and configuration. If processes exceed the cap and memory cannot be reclaimed, the cgroup OOM killer can terminate processes; the app errors out or the container restarts per policy.

**Distinguish:**

- `memory.current` is accounted memory at read time, not guaranteed RAM.
- `memory.max` is the ceiling, which reads `max` if no limit is set on that branch.
- `memory.high` applies reclaim pressure ahead of the hard cap; useful for throttling designs, not a replacement for a hard limit.
- Swap mechanisms have separate controllers/flags; swap behavior depends on kernel/runtime/version and host policy.
- Page cache and memory accounting affect counters; do not blindly compare a single cgroup metric against one process's RSS.

Too low a memory limit causes chronic OOMs, failed requests, and lost in-flight data. Size limits based on workload profiling, burst patterns, concurrency, and recovery behavior.

### 5.3. PIDs: Stopping Fork Storms, Not Connection Limits

`--pids-limit=128` requests capping tasks/PIDs in the cgroup per runtime support. This is a useful guardrail when an app spawns processes/threads abnormally.

Notes:

- Linux's PIDs controller counts **tasks**, including threads in kernel terms, not just main process names in a simple list.
- `pids.max` reads `max` when no limit is applied.
- Too low a cap can block Java apps, Python worker pools, web servers, agents, or runtimes from creating valid threads.
- `--ulimit nproc`/`RLIMIT_NPROC` operates per user and environment; it is **not identical** to the cgroup PIDs controller.

Test peak legitimate thread/worker counts, graceful shutdown, and fork-failure handling. **Never run fork bombs** to test limits, even on non-shared hosts.

### 5.4. I/O: Throughput, Latency, and Storage-Dependent Limits

Cgroup v2 provides I/O controls such as `io.max` or `io.weight` under supporting devices/filesystems. However:

- Not every rootless engine receives permission to control `io` in delegated cgroups.
- Bind mounts, remote filesystems, overlays, loopbacks, and image stores complicate accounting.
- I/O weight expresses relative priority, not an absolute cap.
- I/O bandwidth limits may apply to **specific block devices**, not all flows to object storage/networked storage.

Therefore, if protecting a database or persistent volume, test against the **exact target storage type**, measure real latency/IOPS, and pair with workload-level rate limiting.

### 5.5. Disk: Cgroups Do Not Replace Capacity Quotas

A rootless job can fill the user's filesystem with image layers, build caches, volumes, logs, or temporary files. **CPU/memory/PID limits do not prevent filling disk**; `io.max` throttles I/O rates rather than capping stored GiB.

Disk budgets should include:

1. Filesystem quotas/project quotas or OS/storage-supported quota mechanisms.
2. Clear caps on workspaces, image caches, and retention.
3. Log rotation/retention; keep secrets out of stdout/stderr and prevent unbounded log growth.
4. Monitoring inodes alongside byte capacity.
5. Cleanup via supported runtime APIs/commands while safeguarding critical data volumes.
6. Monitoring disk pressure on user data root, temp mounts, and host filesystems.

Never run `rm -rf` on an active rootless engine data directory just to "fix ENOSPC". Manual deletion can corrupt metadata and lose volumes.

### 5.6. Network: Connection Limits Live at Another Layer

CPU/memory cgroups do not provide a universal "limit outbound traffic to 10 Mbit/s" flag across all rootless engines. Rootless networking depends on RootlessKit, `slirp4netns`, `pasta`, or other backends by version.

To restrict network throughput, egress, or backend connections:

- Use firewall/egress policies, reverse proxies, or platform-supported traffic shaping.
- Apply rate limiting at the application/API gateway where suitable.
- Verify rootless port publishing, bind addresses, and latency/MTU effects.
- Alert on anomalous traffic; rootless does not stop exfiltration over allowed egress paths.

**Do not equate** Kubernetes NetworkPolicy with bandwidth quotas; NetworkPolicy primarily describes permitted flows, whereas traffic shaping uses separate mechanisms.

## 6. Checking Host Conditions: Rootless + Cgroup v2 + Systemd

### 6.1. Read-Only Platform Checks

On an authorized Linux lab machine:

~~~bash
# Identity of operator (host, not container).
id

# Kernel and PID 1 to see init system.
uname -r
ps -p 1 -o pid,comm,args

# Current shell's cgroup; on cgroup v2 typically shows 0::...
cat /proc/self/cgroup

# Cgroup mount and controllers; read-only.
findmnt -T /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers

# User manager status if OS uses systemd.
systemctl --user status
~~~

If commands are missing or unauthorized, record that fact and pick distro-appropriate checks. **Never enable unprivileged user namespaces or edit cgroup configs on production hosts** just to match examples.

### 6.2. Checking the Actual Docker Engine in Use

~~~bash
docker context ls
docker context show

# Query the selected server, not merely the Docker client.
docker info --format \
  'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}} SecurityOptions={{json .SecurityOptions}}'
~~~

Template fields depend on Docker CLI/Engine support in your version; if errors appear, check engine help/version. A Docker client can point to a **remote rootful daemon** even when invoked by an unprivileged user.

Per rootless Docker guidance, cgroup-related flags like `--cpus`, `--memory`, and `--pids-limit` require cgroup v2 + systemd in supported environments. If the engine reports `CgroupDriver=none`, **never assume CLI limits are enforced**; some versions ignore them or warn of non-enforcement. Verify kernel state and real telemetry.

### 6.3. Checking the Systemd User Manager

~~~bash
# Properties and state of current user manager.
systemctl --user list-units --type=service --no-pager

# Inspect rootless Docker service if it exists under user manager.
systemctl --user status docker.service --no-pager

# Cgroup parameters of the unit recognized by systemd.
systemctl --user show docker.service \
  -p ControlGroup -p Delegate -p MemoryMax -p TasksMax
~~~

`docker.service` may not exist if using Podman, rootful Docker, or another rootless manager. Never invent this unit by copying an online snippet; identify the **actual runtime and service manager**.

**Distinction:** `Delegate=yes` is a condition for managing cgroups within that unit's scope; it **does not prove** `memory`/`cpu`/`pids` controllers were delegated to children or that containers actually sit beneath that unit.

### 6.4. Checking Controllers Inside the Real Cgroup Branch

For precision, grab the cgroup path of the **exact PID** belonging to the engine/container and check controllers in parent branches. In a lab with an authorized PID:

~~~bash
# Read-only; replace PID_LAB with an authorized process PID.
cat /proc/PID_LAB/cgroup

# Inspect config via /sys/fs/cgroup in the verified environment.
# Do not guess and write to cgroup.procs or cgroup.subtree_control.
~~~

A container may use a cgroup namespace, causing `/proc/self/cgroup` and `/sys/fs/cgroup` mounts to present a **virtualized view**. Combine in-container and host-side views to locate the true branch. Never fabricate cgroup paths solely from a user's UID.

## 7. Verifying Limits: CLI Declaration Differs from Kernel Enforcement

### 7.1. Rootless Docker Example in a Lab VM

Assume a trusted `orders:lab` image containing `id` is already loaded in the rootless engine:

~~~bash
# Select the verified rootless Docker context.
# orders:lab must exist in the target engine; do not pull unknown images.
docker --context rootless run --rm --pull=never \
  --user 10001:10001 \
  --memory=512m \
  --cpus=1 \
  --pids-limit=128 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  orders:lab id
~~~

This is a **syntax and UID check**, insufficient to prove limit enforcement because `id` exits immediately. For longer-lived lab apps, add `inspect`/metrics and check kernel cgroups **while the container is running** in an observable test environment.

Never run benchmarks intentionally exhausting RAM or spawning unbounded processes on shared hosts. Verify via controller metadata and **bounded, authorized** load tests in an isolated environment.

### 7.2. Three Verification Layers

| Layer | Evidence | Limitation |
|---|---|---|
| **Configuration intent** | CLI `--memory`, `--cpus`, `--pids-limit` or Quadlet file | Only a request; runtime may not support it |
| **Runtime parameters** | `docker inspect`/`podman inspect` and daemon logs | Shows what engine received, not whether kernel enforced it in the right branch |
| **Kernel enforcement** | `memory.max`, `cpu.max`, `pids.max`, controllers on container/parent branches, events/throttling | Must measure exact PID/namespace with read rights under load |

**Key takeaway:** A dashboard displaying `Memory=536870912` from `inspect` **does not prove** the process is capped at 512 MiB. Confirm cgroup v2, delegation, and live enforcement data.

### 7.3. Reading Cgroup v2 Inside an Authorized Test Container

With a lab image having a shell and readable procfs/cgroupfs mounts:

~~~bash
for f in \
  cpu.max cpu.stat \
  memory.max memory.high memory.current memory.events \
  pids.max pids.current pids.events \
  io.max io.stat
do
  path="/sys/fs/cgroup/$f"
  if [ -r "$path" ]; then
    printf '\n%s:\n' "$f"
    cat "$path"
  fi
done
~~~

Visible paths depend on cgroup namespaces, runtime, and mounts. Missing files do not mean the kernel lacks support; the controller may lack delegation or live at another path. If `memory.max` reads `max` while a parent cgroup holds a hard cap, the workload can still hit parent-level pressure.

### 7.4. Expected Results and Deviation Types

| Observation | Possible Explanation | Action Needed |
|---|---|---|
| `CgroupDriver=none` | Rootless engine does not manage cgroups in a way supporting flags | Assess cgroup v2/systemd/delegation prerequisites; do not claim quotas active |
| `memory.max=max` | Observed branch has no hard memory limit | Verify exact PID/branch and parent; inspect engine logs |
| `cpu.max=max ...` | No CPU quota at observed branch | Check runtime request, controller, and parent hierarchy |
| `pids.max=max` | No PID limit on that branch | Check PIDs controller and engine capability |
| `memory.events` `oom_kill` increments | OOM kill occurred per cgroup accounting | Investigate limit sizing, load, processes, parent, and service restarts |
| `cpu.stat` throttling climbs | CPU quota may be slowing workload | Cross-check latency, capacity, and load |
| Per-container limits look fine yet user OOMs | Parent cgroup or whole host under pressure | Inspect `user.slice`/user service and node capacity |

Never rely on a single metric to claim "safe policy"; too tight a CPU/memory limit breaks availability, while overly loose limits fail to shield the host from runaway jobs.

## 8. Rootless Podman: Resource Control in User Namespaces

Rootless Podman spawns containers under a host user account. Support for cgroup resource flags depends on **cgroup manager, cgroup v2, delegation, and OCI runtime**.

### 8.1. Verifying Host and Cgroup Manager

~~~bash
id
podman info --format '{{.Host.Security.Rootless}}'

# Cgroup info syntax can differ across Podman versions.
podman info --format '{{.Host.CgroupVersion}} {{.Host.CgroupManager}}'
~~~

If template fields fail, view `podman info` in a format valid for your version while avoiding sensitive output. `rootless=true` **does not automatically confirm** all resource controllers are delegated.

### 8.2. Resource-Limited Container Example

Assuming the lab image exists and includes `id`:

~~~bash
podman run --rm --pull=never \
  --user 10001:10001 \
  --memory=512m \
  --cpus=1 \
  --pids-limit=128 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  orders:lab id
~~~

If Podman reports `permission denied` on cgroups, `cannot set cgroup config`, or unsupported flags, **that is a prerequisite gap to investigate**, not a reason to enable `privileged` or open `/sys/fs/cgroup` to everyone. Check cgroup v2/systemd manager, controllers, and distro guidance.

### 8.3. Inspecting Through System Controls Instead of Guessing

Podman can run containers inside **systemd scopes or generated services**. Use inspect, process PID, `/proc/<pid>/cgroup`, and systemd unit properties to verify. For long-term monitoring, bind workloads to stably named units (e.g., Quadlet) rather than ad-hoc terminal commands whose owners are hard to track.

## 9. What Is `systemd` in a Rootless Environment?

### 9.1. System Manager vs. User Manager

On systemd-based Linux:

- **System manager** (typically PID 1) manages system services, `user.slice`, node-wide units, and permission policies.
- **User manager** (`systemd --user`) manages services for **one host account**, running under that account's privileges and resource bounds.

A rootless engine can run as a user service instead of a command typed directly in a terminal. This standardizes startup, restarts, logs, dependencies, and owner tracking, yet **does not grant host root privileges** to the service user.

### 9.2. `XDG_RUNTIME_DIR` and the Rootless Engine Socket

A proper user session typically provides `XDG_RUNTIME_DIR`, e.g., `/run/user/1001`. Rootless Docker and rootless services use this directory for sockets/PIDs/runtime state.

~~~bash
id
printf 'HOME=%s\nXDG_RUNTIME_DIR=%s\n' "$HOME" "$XDG_RUNTIME_DIR"

# Inspect socket only when path exists and belongs to the lab environment.
stat -c '%F %a %u:%g %n' "$XDG_RUNTIME_DIR/docker.sock"
~~~

**Never manually create** `/run/user/1001` via `mkdir` or set mode `0777` to patch errors. User runtime directories are provisioned and lifecycle-managed by the login/service manager; manual creation risks socket or permission vulnerabilities. If the environment lacks systemd/logind, use the runtime/OS-supported mechanism.

### 9.3. Login/Logout, Lingering, and Reboot

Depending on system config, user services can stop when the user manager exits or no active sessions remain. **Linger** is a `systemd-logind` mechanism allowing a user manager to remain active outside login sessions and potentially launch user services at boot.

**Observation-only** commands:

~~~bash
loginctl show-user "$USER" -p Linger -p State -p RuntimePath
systemctl --user list-units --type=service --no-pager
~~~

Administrative commands such as `loginctl enable-linger ci-runner` **alter host policy**; execute only via an authorized admin after confirming user, owner, service lifecycle, and monitoring. Never enable linger on personal accounts holding broad credentials to run untrusted jobs 24/7.

**Separate two facts:**

- Keeping the rootless daemon **alive after logout** is user manager/service management.
- Having containers **auto-restart after daemon crash/reboot** also depends on runtime, restart policies, persistent storage, and startup ordering.

Never assume enabling linger alone ensures every container recovers cleanly from a power outage.

## 10. Managing Rootless Docker Daemon via User Service

When rootless Docker is installed using official methods on systemd hosts, the setup tool typically provisions a **user unit** for the daemon. Observation commands (on configured machines):

~~~bash
systemctl --user status docker.service --no-pager
systemctl --user is-enabled docker.service
systemctl --user show docker.service \
  -p MainPID -p ControlGroup -p Delegate -p MemoryMax -p TasksMax
journalctl --user -u docker.service -n 100 --no-pager
~~~

Status commands may fail if the rootless Docker daemon is not managed by systemd or the user manager is inactive. Never assume rootful Docker switched to rootless simply because `docker.service` appears: **system units** and **user units** are separate.

### 10.1. Restarting and Troubleshooting

Operators can run `systemctl --user start/stop/restart docker.service` under approved procedures. In production, **restarting the daemon** can disrupt containers, networking, sockets, and active requests; exact behavior depends on configuration, with no guarantee all containers stay unaffected.

After changes:

1. Verify user manager and the exact rootless daemon/socket.
2. Check startup journals and cgroup/network/storage errors.
3. Confirm expected application containers start, pass healthchecks, and access valid data.
4. Check resource limits and process cgroups after restart.
5. Note impact on active CI jobs and rollback options.

### 10.2. Socket Access Remains Sensitive

The rootless Docker socket typically sits in the user runtime directory, e.g., `/run/user/1001/docker.sock`. Anyone able to connect to the socket can control containers/volumes/images under that rootless daemon and **read/write assets accessible to the host user**.

Never mount this socket indiscriminately into untrusted jobs; never `chmod 666` the socket; never share a service user holding broad registry/cloud rights across teams at differing trust levels.

### 10.3. When Should the Daemon User Service Itself Be Bounded?

Systemd supports `MemoryMax=`, `CPUQuota=`, `TasksMax=`, and other resource-control directives on units/user slices when controllers permit. However, **do not assume setting limits on `docker.service` limits all containers** if they run in separate cgroups or receive delegated subtrees.

To design accurately:

- Inspect `ControlGroup` and `Delegate` on the daemon unit.
- Verify which cgroup branch each container lands in.
- Check parent cgroups of both the daemon and containers.
- Set **budgets at the proper layer** (`user.slice`, app slice, or container) per governance.
- Test real load and OOM behavior; too low a `MemoryMax` on the daemon unit can kill the **daemon** itself rather than capping a single container, disrupting all jobs.

Never paste a drop-in with `MemoryMax=256M` onto a production daemon hosting multiple containers expecting only one job to feel it.

## 11. Podman Quadlet: Integrating Rootless Containers with Systemd

### 11.1. What Problem Does Quadlet Solve?

Podman supports **Quadlet** on compatible versions/platforms, allowing containers to be declared in files like `.container`, from which a systemd generator produces units managed by the user manager. This treats **containers as services**, integrating startup, restarts, dependencies, logs, and change control rather than unowned manual `podman run` commands.

Quadlet options depend on Podman and systemd versions. The example below is a **structural learning template**; replace the image digest, create the volume, and verify option semantics against your installed version.

### 11.2. Illustrative Service File

Commonly supported user-level Quadlet path:

~~~text
~/.config/containers/systemd/orders-api.container
~~~

Example contents:

~~~ini
[Unit]
Description=Orders API - rootless Podman lab

[Container]
# Replace with an actual signed/scanned and approved digest.
Image=registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_APPROVED_DIGEST
ContainerName=orders-api
PublishPort=127.0.0.1:18080:8080
Volume=orders-state:/var/lib/orders
ReadOnly=true
User=10001:10001
PodmanArgs=--memory=512m --cpus=1 --pids-limit=128 --cap-drop=ALL --security-opt=no-new-privileges

[Service]
Restart=on-failure
RestartSec=10s
TimeoutStopSec=60s

[Install]
WantedBy=default.target
~~~

**Line-by-line explanation:**

- `[Container]` defines the image and workload execution; the image is a placeholder and cannot run verbatim.
- `PublishPort=127.0.0.1:18080:8080` intends to publish solely on IPv4 loopback, subject to rootless backend behavior. A reverse proxy/ingress can sit in front for external access.
- `Volume=orders-state:/var/lib/orders` illustrates a persistent named volume; **write permissions for UID 10001** inside the user namespace and backup lifecycles must be prepared.
- `ReadOnly=true` restricts writes to the container root filesystem; the app needs appropriate writable temp/volume paths.
- `User=10001:10001` sets the application identity inside the container, **not** the Podman service user UID on the host.
- `PodmanArgs` illustrates runtime limits/flags; effective only when supported by the **Quadlet/Podman version** and delegated cgroup controllers.
- `Restart=on-failure` requests systemd restarts when the service fails; verify how Podman services report exit codes and states.
- `WantedBy=default.target` lets the generator link the unit into the user session. Do not confuse generated units with manually installed `.service` files.

**Option note:** Not all Quadlet versions process every option identically; `PodmanArgs` passes Podman flags lacking dedicated Quadlet keys. Before production, check `podman-systemd.unit(5)` and validate the **generator-produced unit**, rather than assuming a clean `.container` file is valid.

### 11.3. Starting and Verifying Quadlet

Once the file is created **in an authorized lab** with image and volume prepared:

~~~bash
# Instruct user manager to reload Quadlet definitions.
systemctl --user daemon-reload

# Inspect whether the generator created the unit.
systemctl --user cat orders-api.service

# Check status after explicitly starting per lab workflow.
systemctl --user status orders-api.service --no-pager

# View user service logs.
journalctl --user -u orders-api.service -n 80 --no-pager
~~~

`daemon-reload` merely makes systemd **reread definitions**; it does not prove the container runs. With generated units, `systemctl --user enable orders-api.service` may not apply because generated units are not regular unit files; use `[Install]` in Quadlet, systemd generator workflows, and version-specific docs.

On production hosts, manage Quadlet files via configuration management, validating digests, file permissions, volume provisioning, and rollbacks; never edit user files ad-hoc and treat them as reviewed deployments.

### 11.4. A Service Can Restart While the App Remains Unready

An `active` unit **does not prove** the API serves valid responses, the database is reachable, schemas match, or secrets remain valid. For APIs, check application-level readiness/health and route traffic only to healthy instances.

Prevent **restart loops** when apps fail to boot due to missing permissions, certs, or data volumes; apply restart-rate limits, alerts, and runbooks. If a process dies from OOM, rapid restarts can intensify load across the host.

## 12. Lifecycle Design: Boot, Login, Dependencies, Shutdown

### 12.1. Event Matrix

| Event | Expected Behavior | Evidence to Observe |
|---|---|---|
| Host reboot | User manager and rootless service start per policy without manual login if background service | `Linger`, service enable/install, fresh boot journal |
| User logout | Long-running workloads stay up rather than dying when SSH closes | User manager, daemon, and app state post-logout in lab |
| Network unready at boot | App retries with backoff without leaking secrets in logs | Startup logs, connectivity checks, readiness timing |
| Registry unreachable | Cached images follow policy; pulls fail clearly with errors | Image digest, registry auth, retries, and alerts |
| Volume mount/permission error | App fails cleanly without falling back to rootfs writes or wide chmods | Exit code, errno, mount/ACL, logs |
| App crash | User service restarts within configured bounds, preserving logs | Restart count, exit status, timestamp |
| Container OOM | Distinguish container OOM, parent user cgroup OOM, or host OOM | `memory.events`, journald/kernel logs, state |
| Rootless daemon crash | Clear recovery path and re-verification of container states | Daemon journal, runtime events, healthchecks |
| New version deploy | Image verification, data migration, permission checks, rollback | Image digest, change ticket, metrics |
| Controlled shutdown/reboot | Service receives stop signal with flush window; no unexpected data loss | Stop timeout, app logs, data integrity |

### 12.2. Dependencies in the User Systemd Manager

`After=` orders startup when involved units activate; `Wants=` or `Requires=` establishes activation dependencies per systemd semantics. **Neither guarantees** a network connection or database is ready once the unit starts.

Inside the user manager, system units like `network-online.target` **do not automatically carry the same semantics as in the system manager**. Never copy dependencies blindly from system-level services into user-level services assuming the network is ready. Favor application retry/backoff and healthchecks, and verify units supported by your environment.

### 12.3. Stop/Restart Policies and Data Consistency

Before setting `Restart=always` or `Restart=on-failure`:

1. Verify the main process, exit codes, `SIGTERM` handling, and stop timeouts.
2. Check whether restarting mid-migration could corrupt state.
3. Cap restart frequency over time windows to avoid crash loops.
4. Decouple persistent volumes from rootfs/container lifecycles.
5. On missing database/secrets, fail explicitly rather than falling back to unsafe configs.

In systemd, `[Service]` options like `Restart=`/`RestartSec=` and `[Unit]` start-rate limits help; exact support depends on systemd/runtime version and generated unit type.

## 13. Where to Place Budgets: Container, User Service, or `user.slice`?

### 13.1. Three Budget Tiers

| Tier | Example | Function | What to Verify |
|---|---|---|---|
| **Container** | `--memory=512m --cpus=1 --pids-limit=128` | Limits one specific workload | Does engine support it? Are kernel cgroup files accurate? |
| **User service/slice** | `MemoryMax=4G` or `TasksMax=1024` on suitable unit/slice | Budget for a user service or service group | Do containers sit inside child branches? Are controllers delegated? |
| **Host/VM/CI pool** | 16 GiB RAM, 8 CPUs, disk quotas, scheduling | Total available pool and workload distribution | Is there headroom for kernel, runtime, logging, and other jobs? |

If 10 containers each declare a 1 GiB memory limit on an 8 GiB host, **not all 10 can reach 1 GiB simultaneously**. Controlling job concurrency, capacity, and memory pressure matters as much as individual limits.

### 13.2. Setting Conditional Systemd Limits

Illustrative excerpt for an **application test unit**, not a direct edit onto an active rootless daemon:

~~~ini
[Service]
# Example limits on the unit's cgroup and its descendants.
MemoryHigh=768M
MemoryMax=1G
CPUQuota=150%
TasksMax=256
Restart=on-failure
RestartSec=10s
~~~

Conditions:

- Properties must be supported by the systemd/user manager, kernel, and controllers.
- `CPUQuota=150%` equals a 1.5-CPU quota in systemd's multi-core model; not "150% of the entire host".
- `MemoryHigh` applies reclaim/throttling pressure while `MemoryMax` enforces a hard bound; measure latency and OOM behavior.
- `TasksMax` bounds tasks in the unit; too low a value can break shells/helpers.
- If the runtime places workloads **outside** the unit's cgroup, these limits will not apply to them.

### 13.3. A Verifiable Budgeting Strategy

Suppose a lab host has 16 GiB RAM, reserving 4 GiB for OS/runtime/agents and capping the job group at 10 GiB with fluctuation headroom. With 4 concurrent jobs, each receives at most 2 GiB:

~~~text
Host physical memory:            16 GiB
Job group budget (guideline):    10 GiB
Max 4 jobs x 2 GiB:               8 GiB
Remaining:                        2 GiB within budget, plus host headroom
~~~

This is a **preliminary arithmetic example**, not a real resource guarantee: memory used by the daemon, kernel, page cache, CI controller, co-located workloads, and cgroup/accounting overhead must still be measured. Disk/CPU/I/O need separate budgets.

**Review questions:** Can a job with accurate `memory.max` still cause host OOM due to processes outside that budget? Can anyone launch extra jobs outside the scheduler? Who controls edits to parent cgroups?

## 14. Monitoring, Logging, and Alerting for Rootless Services

### 14.1. Observation Sources to Correlate

| Layer | Data | What to Detect |
|---|---|---|
| Host/kernel | Memory pressure, disk pressure, OOM, kernel logs | Node exhaustion, out-of-container faults |
| cgroup v2 | `memory.events`, `cpu.stat`, `pids.events`, usage/limits | Whether real limits triggered/throttled/OOMed |
| systemd user manager | Unit state, restart count, exit code, cgroup, user session | Service lost on logout, crash loops, startup errors |
| Docker/Podman runtime | Container state, inspect/config, events, disk usage | Engine ignoring limits, crashes, image/volume faults |
| Application | Latency, queue depth, request errors, saturation | Overly tight limits breaking business SLOs |
| CI/job orchestrator | Queue time, concurrency, timeouts, artifact sizes | Quotas misaligned with run schedules |
| Audit/IAM | Socket access, service unit edits, registry logins | Runtime control or credential abuse |

Do not measure solely **total host memory usage**. With multi-job rootless hosts, separate **per-container, parent user slice, and non-container processes** to find real root causes.

### 14.2. Systemd Log Inspection Commands

~~~bash
# When rootless daemon is managed by user manager:
journalctl --user -u docker.service --since "1 hour ago" --no-pager

# When Podman Quadlet generates an application unit:
journalctl --user -u orders-api.service --since "1 hour ago" --no-pager

# Unit status:
systemctl --user status orders-api.service --no-pager
~~~

**Do not assume all container logs land in the user journal.** Podman/Docker logging drivers and configurations may send output to `journald`, files, or external backends. Capture sufficient logs for investigations without placing private keys, bearer tokens, registry passwords, or customer data into logs.

### 14.3. Illustrative Alerts

| Alert | Suggested Trial Threshold | Premature Conclusion to Avoid |
|---|---|---|
| Rootless engine service inactive outside maintenance window | Per CI SLO | Do not guess crash vs. intentional stop yet |
| `memory.events:oom_kill` increments | Any unexpected OOM | Do not immediately assume malware; could be app memory spike |
| CPU throttling rises alongside latency | Per workload baseline | Do not assume CPU limit is wrong; could be legitimate job burst |
| `pids.current` nears `pids.max` | E.g., > 80% sustained | Do not conclude fork bomb; worker pool may grow legitimately |
| User data root disk/inodes near full | Per capacity and response lead time | Might be logs or volumes rather than image cache |
| Docker cgroup driver switches from `systemd` to `none` | Any change outside rollout | Inspect context/daemon and root cause |
| Rootless socket owner/mode changes | Any change outside policy | Check valid service manager/rotation |
| Container image digest changes outside pipeline | Against digest baseline | May be an approved rollout with stale inventory |

Tune thresholds to workloads, resource profiles, CI schedules, and response capacity. Never apply a single ratio across all apps or treat one alert as proof of compromise.

## 15. Protecting the Rootless Account and Integrating Secrets/Registries

A rootless service still belongs to a **host principal**, e.g., `ci-runner` or `orders-svc`. This user's privileges define which files, sockets, registry tokens, and cloud credentials the workload or daemon can touch.

### 15.1. Dedicated Service Account Principles

- Use separate users for workloads/runners at different trust levels when required by design.
- Never use a personal user holding SSH keys, home files, and broad credentials to run untrusted images long-term.
- Restrict read/write access to rootless data roots, sockets, and other users' volumes.
- Govern login/linger and service ownership as part of the host baseline.
- Separate permissions for deployers, log readers, and runtime API callers.
- Never add users to the rootful daemon's `docker` group just to bypass rootless engine access errors.

### 15.2. Keep Configs and Credentials Out of Units

Never embed passwords/tokens in `ExecStart=`, `Environment=`, or `PodmanArgs` where values can surface in unit files, process argv, metadata, or logs. For real secrets:

1. Use a secret manager/credential helper or platform-supported short-lived issuance.
2. Restrict file modes, owners, and lifetimes of secrets delivered to user services.
3. Verify reload/rotation capability without rebooting the entire host.
4. Never print tokens in debug logs/CI output; enforce redaction.
5. Scope registry/cloud permissions: read/pull only when a job does not need push.

`~/.docker/config.json` or XDG Podman auth locations can hold credentials exposed across a shared user home. When collecting debug bundles/artifacts, never copy the entire home/runtime dir without filtering.

### 15.3. Socket API Is a Trust Boundary

If multiple independent jobs can reach **one rootless daemon socket**, they can interfere with containers, images, volumes, and files owned by **that same host user**. Rootless reduces privileges relative to a rootful daemon, yet **does not automatically provide strong tenant isolation between jobs sharing a user**.

For CI running untrusted third-party code, consider adding **ephemeral VMs/nodes**, per-job dedicated host service users, or sandboxed runtimes. Evaluate desired isolation rather than checking only for a rootless flag.

## 16. Common Errors and Investigation Approaches

| Symptom | Possible Cause | Evidence to Collect | Resolution |
|---|---|---|---|
| Rootless Docker `--memory` ineffective | Cgroup driver `none`, cgroup v1, missing delegation/controller | `docker info`, `memory.max` and parent, daemon logs | Enable vendor-supported cgroup v2/systemd; never claim limits active |
| Podman errors setting cgroup | User manager lacks delegation or unsupported driver/OCI runtime | `podman info`, PID cgroup, audit/syslog | Use supported cgroup manager/infra or adjust design |
| Container OOMs despite memory limit > RSS | Memory accounting/cache, parent cgroup, or workload burst | `memory.events`, current/max, kernel journal, app metrics | Measure exact cgroup, profile memory, tune budget |
| CPU latency spikes after capping | Tight quota, CPU throttling, or host overload | `cpu.stat`, throughput, parent cgroup | Adjust quota, cap concurrency, or scale capacity |
| App fails to spawn threads/processes | `pids.max`/`TasksMax` too low | `pids.current`, `pids.events`, error logs | Measure real peak threads and raise limit minimally |
| Host hits ENOSPC despite free RAM | Image cache, logs, build layers, volumes, inodes/quotas | `df -h`, `df -i`, runtime disk usage | Enforce quotas/retention/cleanup via supported tools; avoid blind deletion |
| Rootless socket vanishes after logout | User manager/session lifecycle, linger unconfigured | `loginctl show-user`, journal, socket path | Configure service user/linger per policy; never chmod socket |
| `systemctl --user` fails to connect to bus | Missing user manager/session/DBus/XDG runtime env | `id`, `XDG_RUNTIME_DIR`, login/session | Use real user session; never create `0777` runtime dir manually |
| Quadlet generates no unit | Wrong file path, syntax, missing version/generator, or no reload | `systemctl --user cat`, generator logs, Podman docs | Fix syntax per version, run under real user manager |
| Unit active yet API fails | App unready, DB unreachable, volume permissions | App logs, healthchecks, sockets/ports, errno | Add readiness/retries and fix scoped permissions |
| Rootless cannot publish port 80 | Low-port bind privileges, network backend, firewall | Runtime logs, port config, kernel policy | Use high port + proxy/ingress; avoid broad host privileges |
| Container missing after host reboot | Restart/service install, volumes, image cache, user lingering | Boot journal, user service, Podman/Docker state | Manage unit/restore via workflow, test lab reboot |
| Rootless data volume unwritable | UID mapping, mode/ACL, read-only mount, LSM | `id`, `uid_map`, `stat`, `findmnt` | Provision proper owner/ACL or volume; never `chmod 777` |
| Disk quota set yet image cache keeps growing | Quota on wrong filesystem, storage driver, or user branch | Device/mount/driver, quota report, runtime data path | Verify quota on real data and GC schedule |

### 16.1. 5-Step Cgroup Investigation Method

1. **Reproduce exact context:** Which container, engine context, PID, and host user?
2. **Read intent:** CLI flags, Quadlet/user unit, CI scheduler, image, and runtime version.
3. **Read enforcement:** cgroup v2 files on container/host, controller delegation, and parent limits.
4. **Read impact:** latency, OOM/throttling/PID events, disk, and logs.
5. **Controlled remediation:** adjust policy/limits in lab, re-verify valid behavior, and prepare rollback.

**Never fix errors with broader privileges** before identifying the root cause. Moving a rootless engine back to rootful or adding `--privileged` strips defense layers without solving cgroup/volume root causes.

## 17. Safe Practice: Testing and Designing Resource Policies

Exercises focus on **observation and analysis** using authorized lab VMs. Never intentionally exhaust host RAM, launch fork bombs, or delete runtime storage on shared/production hosts.

### Lab A — Distinguishing Cgroup v2 from Effective Resource Limits

Given hypothetical output:

~~~text
Host kernel: cgroup v2
Docker engine: rootless=true
Docker CgroupDriver: none
docker run CLI: --memory=512m --cpus=1 --pids-limit=128
Container cgroup memory.max: max
Container cgroup cpu.max: max 100000
Container cgroup pids.max: max
~~~

**Question:** Have RAM, CPU, and PIDs been capped successfully? What else needs verification?

**Suggested Answer:** Insufficient evidence of enforcement; every file at the observed branch shows no hard limit. Inspect the exact PID/branch, parent cgroup, user manager/delegation, and runtime logs. Because the driver is `none`, never claim the flags are enforced. Fix vendor-supported cgroup tooling or isolate jobs within another controlled resource boundary.

### Lab B — Reading CPU Quota from `cpu.max`

Given three values sharing the same period:

~~~text
Container A:  100000 100000
Container B:   50000 100000
Container C:     max 100000
~~~

1. What CPU quota equivalent does A have?
2. What CPU quota equivalent does B have?
3. Does C have a hard CPU quota at the observed branch?
4. If the parent cgroup allows at most 1 CPU and A/B run concurrently, can A and B be guaranteed 1 CPU and 0.5 CPU simultaneously?

**Answer:** A ≈ 1 CPU, B ≈ 0.5 CPU, C has no hard quota at that branch. If the parent allows at most 1 CPU, combined child usage is bounded by the parent; A+B cannot simultaneously sustain 1.5 CPUs. CPU sharing/contention and throttling govern actual allocation.

### Lab C — Reading OOM Statistics and Self-Recovery

Suppose a service reports:

~~~text
memory.max:      536870912
memory.current:  420000000
memory.events:
  low 0
  high 0
  max 15
  oom 2
  oom_kill 1

systemd service: active
restart count:   3
application error rate: elevated after deploy
~~~

Analyze:

1. Is there evidence of cgroup OOM?
2. Why does `active` not mean the system is healthy?
3. Could the hard cap be too low, an app memory leak, or parent pressure? What data separates them?
4. Should the limit immediately be raised to all host RAM?

**Hint:** Incrementing `oom_kill` confirms OOM kills occurred per cgroup counters. The service may have restarted and look `active`, yet business requests are failing. Correlate deploys, request concurrency, memory profiles, parent events, host capacity, restart logs, and metric timestamps. Tune limits to capacity and test; never hand an entire host to one job.

### Lab D — Reviewing a Quadlet Design

Given an abbreviated snippet:

~~~ini
[Container]
Image=registry.example.invalid/team/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
PublishPort=0.0.0.0:8080:8080
PodmanArgs=--memory=512m --cpus=1 --pids-limit=16

[Service]
Restart=always
RestartSec=1s
~~~

**Questions:**

1. What risk arises from publishing on all IPv4 interfaces when the API only serves a local reverse proxy?
2. Does `--pids-limit=16` fit every web server?
3. What risk does `Restart=always` paired with `RestartSec=1s` pose if the app crashes from OOM/misconfig?
4. Why can't you yet claim resource limits are working?
5. What additional controls are needed for user, caps, rootfs, secrets, and volumes?

**Hint:** Consider binding `127.0.0.1`; measure peak threads/processes before choosing a PIDs limit; add restart backoff and alerts; verify cgroup controllers; add non-root UID, minimal capabilities, secret provisioning, real approved image digest, and properly permissioned data volumes.

### Lab E — Designing a Multi-Job Runner Budget

A lab host has 12 GiB RAM, reserving 3 GiB for OS/daemon/agents, leaving 9 GiB for jobs and buffer. Up to 3 concurrent jobs run, each limited to 2 GiB memory.

**Questions:**

1. What is the theoretical combined cap of three jobs?
2. Is the 9 GiB job/buffer pool sufficient in this example?
3. If one job causes disk pressure, can memory limits block it?
4. If the service user's parent cgroup is capped at 4 GiB, can three jobs concurrently use 6 GiB?
5. What additional limits/monitoring should be added?

**Answer:** Combined cap is 6 GiB; within the 9 GiB budget, 3 GiB remains for buffer/overhead as designed, yet still requires real measurement. Memory limits do not replace disk quotas. A 4 GiB parent cap constrains combined usage below individual caps. Add disk/inode quotas, PIDs, CPU, I/O where supported, concurrency limits, log rotation, and alerting.

### Lab F — Auditing Service Lifecycle via Event Matrix

A rootless service runs only while an admin is logged in; after a host reboot, logs are empty and the API stays down even though the container sets `Restart=always`.

List **verification points in order**:

1. Did the user manager start at boot per policy?
2. How are `Linger` and user unit/Quadlet install policies configured?
3. Does the rootless daemon/socket exist with right owner/mode?
4. Are images/volumes present, keys/registry auth valid, and network ready?
5. Did the application service start; what are its exit codes/healthchecks?
6. Were cgroup limits reapplied after reboot?

**Hint:** A container restart policy does not replace systemd user service lifecycle management. Fix via provisioning and vendor-aligned boot tests; avoid switching to a rootful daemon or exposing sockets over the network just to "keep jobs running".

## 18. Business Scenario: Rootless API Application on a VM

### 18.1. Requirements

A team runs `orders-api` via rootless Podman on a Linux VM. The app receives HTTP via a host reverse proxy, reads secrets via an approved mechanism, and writes state to a dedicated volume. Expectations:

- No host root required for container app or engine.
- Target max 512 MiB RAM, ~1 CPU, max 128 tasks.
- Open only a loopback port for the reverse proxy; never publish directly to the Internet.
- Boot startup, restart with backoff, and centralized logs.
- Every image pinned to a verified digest; SBOM and vulnerability records maintained.

### 18.2. Layered Design

| Layer | Choice | Required Evidence |
|---|---|---|
| Host OS | Cgroup v2 kernel, systemd user manager, supported rootless user namespaces | `/proc/self/cgroup`, `podman info`, host docs |
| Account | `orders-svc` without broad host/cloud admin privileges | UID/GID, ACL/socket, IAM inventory |
| Container | `User=10001:10001`, dropped capabilities, `no-new-privileges`, read-only rootfs | Inspect/process identity, policy |
| Resources | 512 MiB memory, 1 CPU, 128 PIDs | `memory.max`, `cpu.max`, `pids.max` in exact cgroup |
| Network | Loopback publish, reverse proxy + TLS | Socket listeners, firewall, request tests |
| Storage | Dedicated state volume and quota; rootfs unwritable | DAC/ACL, mount, quota, app write test |
| Secrets | Scoped secrets and approved delivery method | Read rights, rotation test, zero log leaks |
| Lifecycle | Quadlet user service + linger per policy | Boot/reboot tests, journal, restart counts |
| Monitoring | OOM/throttling/PIDs, disk, app latency, runtime events | Dashboards, alert tests, retention |
| Supply chain | Verified digest, SBOM/scan, registry IAM | Provenance/admission, image metadata |

### 18.3. Acceptance Tests

**Functional:**

1. Reboot lab VM; API starts without interactive login and answers solely via the reverse proxy.
2. App writes state to the authorized volume; cannot write to rootfs outside permitted paths.
3. Secrets arrive per policy and never appear in logs.
4. After controlled restart, committed data remains intact.

**Security:**

1. Runtime is genuinely rootless; host account and socket lack broad privileges.
2. Container app process is non-root; no `privileged` or unneeded capabilities.
3. Memory/CPU/PIDs cgroup limit files exist in the kernel and sit within parent budgets.
4. Host listens solely on intended address; egress is restricted per need.
5. Jobs under other accounts cannot access this container/volume/secret/socket.

**Operational:**

1. Logs pinpoint root cause when service fails due to permissions or registry outage.
2. Restart policy avoids infinite crash loops.
3. Alerts detect OOM, disk/inode pressure, and inactive services.
4. Image/config rollback works without losing state.

If a key test fails, never mark "rootless deployment succeeded" merely because `podman run` returned a container ID.

## 19. Incident Response When Limits or Service Lifecycles Fail

### 19.1. Scenario A — Job Exhausts Host RAM

1. Record timestamp, host/user/process, runtime context, cgroup placement, memory usage, OOM events, and affected apps.
2. Determine whether `--memory` was requested, applied to the kernel, and how controllers/parent limits behaved.
3. If the job keeps pressuring the host, isolate/stop per authorized playbook; avoid killing a daemon hosting many unrelated jobs recklessly.
4. Review CI concurrency, memory profiles, and user slice/job limits.
5. Fix in staging, test OOM/latency, then roll out via canary.

Do not immediately blame "rootless is unsafe"; the cause may be missing cgroup delegation, missing quotas, or inadequate budgeting.

### 19.2. Scenario B — Docker Socket Permissions Misconfigured

1. Record socket owner/mode/ACL and actual path before editing.
2. Check which accounts/processes gained access and check corresponding runtime activity.
3. Restore socket/user service config per vendor and policy; do not merely `chmod` temporarily and ignore what generated the socket.
4. Assess containers, volumes, and registry/cloud credentials within the host user's scope.
5. Tighten access controls, monitor, and rotate credentials if evidence or reasonable suspicion exists.

### 19.3. Scenario C — Service Fails to Start After Reboot

1. Check user manager/linger and user unit/Quadlet via fresh boot journals.
2. Inspect runtime socket and daemon, network readiness, image digest, volumes, secrets, and cgroup constraints.
3. Separate engine failures, generated unit failures, app failures, and healthcheck failures.
4. Fix controlled provisioning/lifecycle; retest reboot/logout.
5. Update runbooks and alerts to cut detection time.

### 19.4. Gathering Evidence Without Worsening Incidents

Never launch unbounded stress tools while a host is actively OOMing. Prioritize metadata, authorized logs, metrics/cgroup counters, redacted configs, and timelines. For suspected malware incidents, preserve image digests, audits, and credential scopes per incident response workflows; **resource limits are only one impact-mitigation layer**, never a substitute for investigating entry points.

## 20. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "Rootless Docker is on, so RAM is automatically capped." | Rootless reduces host privileges; RAM caps require real enforced cgroup/controller limits. |
| "Having cgroup v2 means every user can control all controllers." | Delegation and permissions on the exact cgroup subtree are required. |
| "CLI accepted `--memory=512m`, so kernel enforces it." | Inspect runtime/cgroup and parents, especially if rootless driver is `none`. |
| "`--cpus=1` locks process onto CPU #1." | It is usually a quota equal to one CPU, not CPU affinity. |
| "CPU weight is a CPU cap." | Weight governs relative sharing under contention; hard quotas are separate. |
| "`memory.current` is low, so the app cannot OOM." | Memory can spike suddenly, or parent limits/external pressure can intervene. |
| "`pids-limit` counts only main programs." | PIDs controller counts tasks, including threads in kernel terms. |
| "Full disk can be fixed by raising memory limits." | Disk quotas, caches, volumes/log retention are a separate problem. |
| "I/O limits automatically cap image cache size." | Throttling I/O does not replace filesystem capacity quotas. |
| "With `Restart=always`, containers survive every reboot." | Requires working user manager/daemon startup, service install, linger, storage/network, and runtime. |
| "Systemd unit `active` means API is healthy." | Readiness/healthchecks and functional tests are required. |
| "Setting `MemoryMax` on the daemon splits RAM evenly across containers." | Inspect cgroup hierarchy and placement; too low a cap can kill the daemon itself. |
| "One rootless account can be shared across all untrusted jobs." | Shared user/socket/volumes form a shared boundary; separate VMs/nodes may be needed. |
| "Rootless sockets need no protection since daemon isn't root." | Socket access still controls assets belonging to the host user. |
| "Linger is a harmless flag just to fix logout." | It alters host user service lifecycle; requires policy and auditing. |
| "Using `--privileged` makes rootless cgroups behave cleanly." | Can weaken other boundaries without fixing delegation. |
| "Containers run rootless so SBOM/registry scans aren't needed." | Supply chain and runtime resources are distinct risk layers. |
| "All Quadlets use identical syntax across versions." | Validate against generator/systemd/Podman version and the generated unit. |

## 21. Acceptance Checklist for Resource-Bounded Rootless Services

- [ ] Document host user, engine/runtime, Docker context/Podman mode, and OS/kernel versions.
- [ ] Verify the engine is **genuinely** rootless, not inferred from image `USER` or Docker client UID.
- [ ] Host supports cgroup v2; controllers, systemd delegation, and cgroup manager are suitable.
- [ ] Each container carries needed CPU/memory/PID limits, verified **directly in the target kernel cgroup branch**.
- [ ] Parent user slice/service budget, concurrent job count, and host headroom are calculated and monitored.
- [ ] Disk/inode quotas or storage caps alongside log rotation and cache retention are active.
- [ ] I/O and network controls verified against filesystem/network backends, distinct from memory/cgroup flags.
- [ ] Rootless services run under dedicated least-privilege accounts, not broad personal accounts.
- [ ] Runtime Unix sockets have tight owner/mode/ACL and are never mounted into untrusted workloads.
- [ ] User manager, `XDG_RUNTIME_DIR`, service install/enable policy, and lingering are formally governed.
- [ ] Tested across reboot, logout, crash, stop, and restart; data volumes and readiness preserved.
- [ ] For Quadlet, source files are versioned/reviewed, generator produces valid units, and logs/options match version.
- [ ] Apps run non-root where appropriate; dropped capabilities, `no-new-privileges`, read-only rootfs, and minimal mounts.
- [ ] Secrets/registry tokens excluded from units/argv/logs; scoped, rotated, and protected at host level.
- [ ] Monitoring tracks OOM, CPU throttling, PIDs, disk, service state, crash loops, and app health.
- [ ] Incident response/rollback plans avoid `0777` sockets, rootful fallback, or blanket `privileged` flags.
- [ ] Images digest-pinned, SBOM/CVE-scanned, provenance/signature-checked under secure release workflows.
- [ ] Owner, OS/runtime/systemd version docs, and real acceptance evidence recorded.

## 22. Summary

**Rootless runtimes address engine/container privileges against the host; cgroups address resource accounting and limits; systemd user services address lifecycle, startup, restarts, and logging.** These mechanisms complement rather than replace one another. A service can be rootless without RAM limits; a container can declare a RAM limit without kernel enforcement; a Quadlet unit can read `active` while the API remains unhealthy.

For **DEVSECOPS_CONTAINER_SECURITY**, effective hardening flows from **trusted artifacts → appropriate non-root/rootless workloads → enforced CPU/RAM/PIDs/disk limits → protected sockets and secrets → governed service lifecycles → runtime monitoring and recoverability**. A configuration passes only when it **cuts unnecessary privileges**, **handles legitimate load**, and carries **kernel/runtime/application evidence**, not merely a few CLI flags.

## References

1. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): cgroup v2/systemd requirements, cgroup drivers, daemon user service, sockets, and rootless limits.
2. [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, memory, swap limits, and container parameters.
3. [Podman Documentation](https://docs.podman.io/): rootless execution, cgroups, inspect, volumes, and networking by version.
4. [Podman — Quadlet/systemd unit documentation](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html): `.container`, `PodmanArgs`, user units, and systemd generator.
5. [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): cgroup hierarchy, delegation, CPU/memory/PIDs/I/O controllers, and event counters.
6. [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): `MemoryMax`, `MemoryHigh`, `CPUQuota`, `TasksMax`, and cgroup organization.
7. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): service execution environment, resources, and sandboxing.
8. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): restart, stop, timeout, and service states.
9. [loginctl](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html): user sessions and user manager lingering.
10. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): resource requests/limits at orchestration layer, contrasted with cgroup controls.
11. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): layered container defense from image/registry to host and runtime.

> **Application Note:** Controller names, cgroup paths, delegation support, rootless networking, user manager lifecycles, and Quadlet syntax depend on kernel, distro, systemd, Docker/Podman, OCI runtime, and their exact versions. Illustrative commands are mainly **read-only checks**; any service, linger, or resource limit changes on live hosts must follow authorized change control, canary rollout, impact monitoring, and rollback plans.
