# Managing Devices, Capabilities, and Privileged Options Only When Truly Needed in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Service Definitions  
> **Lesson:** Managing Devices, Capabilities, and Privileged Options Only When Truly Needed

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish host **device** access from **Linux capabilities**, user permissions, and `privileged` mode.
2. Know when to use `devices`, `group_add`, `cap_add`, `cap_drop`, `device_cgroup_rules`, and `security_opt`.
3. Grant the smallest permission set required by a service instead of reaching for `privileged: true` at the first permission error.
4. Declare, inspect, and troubleshoot container permissions using the Docker Compose CLI and `docker inspect`.
5. Understand limitations when running Linux containers on Docker Desktop, rootless Docker, CI, or hosts with specialized hardware.
6. Keep the rest of the stack—networks, volumes, secrets, healthchecks, and service dependencies—working without expanding unnecessary privileges.

## 1. Why Do Some Containers Need Special Privileges?

In the Docker Compose model, each **service** defines how to create and operate one or more containers. Most application services—such as HTTP APIs, queue workers, or PostgreSQL—can run with Docker's default permissions without direct access to host hardware devices.

However, special cases exist:

- A worker reading data from a **USB serial** device or measurement instrument attached to a Linux machine.
- An image-processing service needing **GPU** access through a compatible runtime and driver.
- A network monitoring tool needing to manipulate settings inside a container's **network namespace**.
- A debugger needing to trace processes via `ptrace`, where permitted by OS policy and sandboxing.
- A system-level build or testing tool requiring operations beyond default container privileges.

Linux containers share a kernel with the host, while Docker creates **namespaces** and enforces **cgroups**, a **Linux capabilities** list, **seccomp** policies, **LSM** profiles such as AppArmor/SELinux (when active), and user/file permissions. Granting a device path alone **does not guarantee** processes inside can use it; granting a capability alone **does not guarantee** bypassing all other security layers.

That is why you must analyze **the actual operation the application must perform** before adjusting permissions.

### Design Rule

> Grant **only the specific devices, capabilities, or access permissions required** by a single service. If broader protections must be relaxed, identify the technical justification and the exact environment scope where it applies.

A sensible Compose config might give one collector service access to a single serial device while the stack's API and database continue running with restricted privileges. You neither need nor want to elevate privileges for the entire stack just because one helper service has special requirements.

## 2. Six Layers That Typically Decide Whether an Operation Is Allowed

| Layer | Question to answer | Related Compose/Docker setting |
| --- | --- | --- |
| Is the device visible? | Is the `/dev/...` node exposed inside the container? | `devices` or suitable GPU/CDI allocation mechanism |
| Does the device cgroup allow it? | Are the device's type and major/minor numbers permitted for read/write/create? | `devices`, `device_cgroup_rules` |
| Are UNIX permissions sufficient? | Does the process UID/GID have access to the device node or file? | `user`, `group_add`, and host permissions |
| Are capabilities sufficient? | Does the kernel operation require a specific capability? | `cap_add`, `cap_drop` |
| Do system filters block it? | Do syscalls, LSM profiles, or user namespaces block the operation? | `security_opt`, Engine/host configuration |
| Does the runtime environment support it? | Are the hardware, driver, runtime, and context valid? | Docker Engine, Docker Desktop, rootless, GPU toolkit |

**Example:** a service reads `/dev/ttyUSB0`. If the container cannot see the node, check `devices`. If the node exists yet returns `Permission denied`, the cause may be device GID ownership; inspect `group_add` and host permissions before even thinking about `privileged`. If `Operation not permitted` occurs on a network action, it may involve capabilities, seccomp, namespaces, or runtime limits.

Identical error messages do not always point to the same fix.

## 3. `devices`: Exposing a Host Device to a Service

### 3.1. Basic Syntax

On a Linux Docker Engine with serial device `/dev/ttyUSB0`:

~~~yaml
services:
  serial-reader:
    image: alpine:3.21
    command: ["sh", "-c", "ls -l /dev/ttyUSB0; sleep 3600"]
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rw"
~~~

A `devices` entry follows the format:

~~~text
HOST_DEVICE_PATH:CONTAINER_DEVICE_PATH:CGROUP_PERMISSIONS
~~~

Where:

- `HOST_DEVICE_PATH`: path to the device node that actually exists on the machine **running Docker Engine**.
- `CONTAINER_DEVICE_PATH`: path where processes inside the container see the device.
- `CGROUP_PERMISSIONS`: combination of `r` (read), `w` (write), `m` (mknod). This field can be omitted to use Docker's default device handling.

`rw` requests read/write access at the device cgroup layer in this config. It **does not automatically alter** `crw-rw----` file permissions on the device node, UID/GID permissions, drivers, or seccomp policies.

### 3.2. Pick the Exact Device—Do Not Expose All of `/dev`

If a service needs one device, pass **that exact node**. Bind-mounting all of `/dev` or exposing all devices grants far broader access than necessary. Paths like `/dev/ttyUSB0` can also shift after replugging; if the host provides stable udev symlinks like `/dev/serial/by-id/...`, check that path and how Docker/the host resolves symlinks before using it.

In a complete configuration, there is no need to add `privileged: true` just to make `devices` work.

### 3.3. Not Every Host Has the Same Devices

**Docker on Linux:** `/dev/ttyUSB0` must exist on the Docker Engine host; hardware attached directly to the machine can be passed via `devices` when drivers, permissions, and container settings allow.

**Docker Desktop on Windows/macOS:** Linux containers run inside a virtualization layer. A USB device plugged into your desktop OS **does not automatically** appear at `/dev/ttyUSB0` inside the Linux VM. Appropriate passthrough or hardware integration for that environment is required; editing a YAML path cannot conjure a device that does not exist in the Engine.

**Remote Docker context:** source paths refer to where the Engine runs, not necessarily the laptop invoking `docker compose`.

**CI on shared runners:** physical devices may not exist, or the runner may forbid passthrough. For testing business logic, consider a device mock/emulator when real hardware tests are unnecessary.

## 4. `user` and `group_add`: Handling Device Node Permissions

On many Linux systems, a serial device has permissions like:

~~~text
crw-rw---- root dialout ... /dev/ttyUSB0
~~~

This means processes belonging to the device's managing group can read/write it, whereas processes with unmatched UID/GID are denied.

### 4.1. Find the GID on the Linux Host

~~~bash
ls -l /dev/ttyUSB0
stat -c '%g' /dev/ttyUSB0
~~~

`ls -l` shows owner, group, and mode; `stat -c '%g'` prints the numeric GID on Linux systems with GNU coreutils. Read the **actual GID** from the host rather than assuming every distribution uses the same numeric GID for `dialout`.

### 4.2. Example Adding a Supplementary Group to the Process

Once you know the right GID, place it in `.env`:

~~~dotenv
SERIAL_GID=20
~~~

**`20` is only an example number**; replace it with the GID measured on your host. In `compose.yaml`:

~~~yaml
services:
  serial-reader:
    image: alpine:3.21
    user: "10001:10001"
    group_add:
      - "${SERIAL_GID:?SERIAL_GID is required}"
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rw"
    command: ["sh", "-c", "id; ls -l /dev/ttyUSB0; sleep 3600"]
~~~

Explanation:

- `user: "10001:10001"` runs the process with an explicit UID/GID instead of defaulting to root.
- `group_add` adds a supplementary group matching the device's GID. Docker passes that group membership to the process; you do not necessarily have to create a matching group name inside the image when passing a numeric GID.
- `${SERIAL_GID:?...}` requires the interpolation variable to be set beforehand; if missing, Compose raises a configuration error.
- `devices` is still needed so the device node appears and is allowed by the device cgroup.

Do not blindly open device permissions to `chmod 666` on the host as a quick fix. Changing host device mode/ownership affects all other host processes and can be overwritten by udev.

### 4.3. Two Distinct Kinds of "Permissions"

| Component | What it controls | If missing |
| --- | --- | --- |
| `devices` / device cgroup | Whether the container sees and is allowed by cgroup to access that device | Node is missing, or access is blocked at the device layer |
| `user` / `group_add` / host mode | Whether the process has sufficient UNIX permissions on the node | Node is usually visible, yet reading/writing gets `Permission denied` |

Fixing permissions at one layer does not automatically fix the other layer.

## 5. `device_cgroup_rules`: When Dynamic Device Rules Are Needed

`devices` fits when you know **one exact device node**. In some system-level workloads, devices are created dynamically or a service needs access across multiple nodes of the same device class. Compose supports `device_cgroup_rules` to specify device cgroup rules.

Illustrative example for character devices with major number `188` (common for USB serial on Linux):

~~~yaml
services:
  serial-service:
    image: alpine:3.21
    command: ["sleep", "3600"]
    device_cgroup_rules:
      - "c 188:* rw"
~~~

Breaking down the expression:

~~~text
c 188:* rw
│  │   │
│  │   └─ Read and write permissions
│  └───── Major 188, any minor (*)
└──────── Character device (c)
~~~

Cgroup rules govern **type/major/minor and access rights**, but **do not automatically place `/dev/...` nodes inside the container**. The application still needs a way to reach the device node—such as mounting an appropriate path—and matching UNIX permissions.

Because `188:*` covers all minor numbers, its scope is **broader** than `devices` targeting a single node. Use it only when your workload genuinely needs dynamic multiple devices and you control mounting, permissions, and host device changes. Actual major/minor numbers must be checked using OS tools like `ls -l` and `stat`; never copy examples blindly for other hardware.

On rootless Docker or specialized cgroup/runtime setups, device rule support may be restricted. Engine errors must be diagnosed per environment rather than defaulting to `privileged`.

## 6. Linux Capabilities: Fine-Grained Kernel Privileges Instead of All-Powerful Root

### 6.1. What Is a Capability?

The Linux kernel splits traditional root privileges into distinct **capabilities**. Docker grants containers a restricted default set of capabilities. Compose lets you **add** or **drop** capabilities per service:

~~~yaml
services:
  network-tool:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cap_add:
      - NET_ADMIN
    cap_drop:
      - NET_RAW
~~~

This example adds `CAP_NET_ADMIN` and drops `CAP_NET_RAW` from Docker's container capability set. This is only syntax illustration; for a real tool, verify exactly which operation needs which privilege. Do not add `NET_ADMIN` when a program only makes normal TCP connections.

Commonly encountered capabilities:

| Capability | Typical related operations | Scope notes |
| --- | --- | --- |
| `NET_ADMIN` | Modify network config, routes, interfaces, some firewall actions | Usually scoped to the container's network namespace; high risk if sharing host network |
| `NET_RAW` | Create raw sockets and certain packet-level operations | Unnecessary for most HTTP APIs or databases |
| `NET_BIND_SERVICE` | Bind privileged TCP/UDP ports on systems enforcing a privileged port threshold | Threshold varies by sysctl; do not assume every container requires this for port 80 |
| `SYS_PTRACE` | Trace or debug processes with ptrace | Still constrained by seccomp, PID namespaces, and kernel policies |
| `MKNOD` | Create special files via mknod | Creating a node does not grant access to host hardware |
| `SYS_ADMIN` | Broad set of kernel admin, mount, and namespace operations | Very wide scope; scrutinize carefully before granting |

Names in `cap_add`/`cap_drop` are typically written like `NET_ADMIN`, `SYS_PTRACE`, `ALL`; Docker applies them to the container's capability sets. Seeing a capability declared **does not prove** a given syscall will succeed, since sandboxing and system settings still apply.

### 6.2. Dropping Privileges Instead of Adding Them

For an application needing no capabilities:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cap_drop:
      - ALL
~~~

`cap_drop: [ALL]` reduces the capability set Docker assigns. Many data-processing services and standard socket apps continue working fine; however, do not apply it blindly if an app genuinely needs capabilities such as switching UIDs, changing file ownership, special binds, or system calls.

You can add back **one specific capability** once the need is verified:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
~~~

This illustrates declaring a minimal target privilege set. Whether a task can actually exercise a capability also depends on UID, process capability sets, kernel, and runtime; verify on the target environment.

### 6.3. `cap_add: ALL` Differs from `privileged: true`

`cap_add: [ALL]` requests granting all Linux capabilities supported by the runtime. That is already a huge privilege expansion, **yet it is not identical to** `privileged: true`: the container still has device cgroups, security profiles, and other boundaries. `privileged`, by contrast, relaxes many protection layers at once. Do not use either one simply because a command returned `Operation not permitted` before finding the root cause.

## 7. `privileged: true` and Options That Weaken Isolation

### 7.1. What Does `privileged` Change?

The declaration:

~~~yaml
services:
  system-tool:
    image: alpine:3.21
    command: ["sleep", "3600"]
    privileged: true
~~~

creates the container in privileged mode, granting very broad access to devices and kernel operations; Docker also relaxes isolation controls such as capabilities, device policies, and other protective settings. This is a major privilege escalation **toward the host**, not merely within the container app.

**This snippet is only for syntax recognition, not a recommended configuration for everyday apps.**

Privileged mode may appear in specialized system-level tasks, such as tools deeply manipulating container runtimes or isolated test harnesses. Even then, verify the exact technical justification, control the image being run, and restrict dedicated hosts/runners. In some rootless or Docker Desktop setups, effective access is still bounded by the virtualization layer and Engine permissions.

### 7.2. Pragmatic Selection Order

| Actual need | Evaluate first | Is `privileged` needed? |
| --- | --- | --- |
| HTTP API, job worker, database | Docker defaults; `user`, `cap_drop` if compatible | Normally no |
| Reading a specific USB serial device | `devices` + `group_add` / host permissions | Normally no |
| Configuring networking inside a container | `NET_ADMIN` capability if proven necessary | Normally no |
| Debug tool requiring ptrace | `SYS_PTRACE` + check seccomp/PID namespace | Not by default |
| GPU processing | GPU runtime/toolkit integration and proper GPU assignment | Not by default |
| Specialized system-level utility | Analyze specific syscalls, capabilities, devices, and namespaces | Consider only if narrower options cannot work and the environment is isolated |

A frequent mistake is immediately switching to `privileged: true` upon hitting `Permission denied`. That hides diagnostic clues: the missing permission might simply be a device GID or a single capability.

### 7.3. `security_opt`

Compose provides `security_opt` to pass security options to Docker Engine, for example:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    security_opt:
      - no-new-privileges:true
~~~

`no-new-privileges:true` prevents the process from gaining **new privileges** via privilege-escalation mechanisms during program execution, such as setuid/setgid binaries where applicable. It **does not strip** privileges the process already held.

You may encounter settings like `seccomp=unconfined` or `apparmor=unconfined` in online debugging posts. Those weaken syscall/LSM protections and should never be treated as routine fixes. Consider them only after identifying which profile blocks an operation, with a clear testing reason and environmental policy approval.

### 7.4. Privilege-Reducing Options to Consider Together on a Service

~~~yaml
services:
  worker:
    image: alpine:3.21
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp
    command: ["sleep", "3600"]
~~~

- `user` runs the process under a non-root UID/GID.
- `cap_drop: ALL` drops capabilities; confirm the image does not rely on any dropped capability.
- `no-new-privileges` blocks privilege escalation on `exec`.
- `read_only: true` mounts the container's root filesystem read-only.
- `tmpfs: /tmp` provides an in-memory writable area for processes needing temporary files.

When an app needs persistent writes, attach a named volume or bind mount to the specific writable directory, manage its permissions, and back it up. `read_only` does not make writable volumes read-only. Distinguish the **root filesystem** from **additional mounts**.

## 8. Safe Lab: Comparing Default Capabilities vs. a Reduced-Privilege Service

This lab **needs no physical hardware** and does not use `privileged`. It lets you observe how Compose applies security configurations per service.

### 8.1. `compose.yaml` File

In a lab directory, create:

~~~yaml
name: service-permissions-lab

services:
  baseline:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "id; grep '^Cap' /proc/self/status; sleep 3600"

  reduced:
    image: alpine:3.21
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp
    command:
      - sh
      - -c
      - "id; grep '^Cap' /proc/self/status; sleep 3600"
~~~

Both services use the same image, yet:

| Property | `baseline` | `reduced` |
| --- | --- | --- |
| User | Image default (`root` in this Alpine example) | UID/GID 10001 |
| Linux capabilities | Docker's default set | All dropped via `cap_drop: ALL` |
| No-new-privileges | Not explicitly set | Enabled |
| Root filesystem | Default container behavior | Read-only |
| `/tmp` | Part of container filesystem | Mounted `tmpfs` for temporary writes |

No `ports` are used because there is no HTTP server; no `volumes` are needed because no persistent data is stored. Each service runs as an independent container with its own privileges applied.

### 8.2. Start and Observe

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec baseline id
docker compose exec reduced id
docker compose exec baseline grep Cap /proc/self/status
docker compose exec reduced grep Cap /proc/self/status
~~~

`id` shows the current UID/GID/groups. In `/proc/self/status`, `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, and `CapAmb` show capability sets as hexadecimal bitmasks.

`CapEff` for the default process can differ from `reduced`. Exact values depend on Docker Engine, runtime, kernel version, and the process inspected. Do not hardcode a single bitmask as universally expected on every machine.

Test writing files:

~~~bash
docker compose exec reduced touch /tmp/probe.txt
docker compose exec reduced touch /etc/probe.txt
~~~

The first command is expected to succeed because `/tmp` is a writable `tmpfs`. The second is expected to fail because the root filesystem is read-only and the user lacks permission to modify `/etc`. This tests **filesystem and user permissions**, not a specific capability directly.

### 8.3. Cross-Check Effective Configuration with `inspect`

Fetch the container ID:

~~~bash
docker compose ps -q reduced
~~~

Replace `CONTAINER_ID` with the returned ID and run:

~~~bash
docker container inspect CONTAINER_ID --format '{{json .HostConfig.CapDrop}}'
docker container inspect CONTAINER_ID --format '{{json .HostConfig.CapAdd}}'
docker container inspect CONTAINER_ID --format '{{.HostConfig.Privileged}}'
docker container inspect CONTAINER_ID --format '{{.HostConfig.ReadonlyRootfs}}'
docker container inspect CONTAINER_ID --format '{{json .HostConfig.SecurityOpt}}'
~~~

You will see the settings Compose passed to Docker Engine, with `Privileged` for `reduced` equal to `false`. If the configuration is right yet an operation inside the container still fails, keep checking UID/GID and other runtime constraints.

Clean up the environment:

~~~bash
docker compose down
~~~

This example creates no named volumes, so there is no database data to preserve. In projects with volumes, plain `down` keeps named volumes; only pass `down -v` when intentionally deleting data.

### 8.4. Why Not Add Capabilities in This Example?

The goal here is **observing and distinguishing privilege layers**. Adding `NET_ADMIN` or `SYS_ADMIN` to a service merely running `sleep` does not demonstrate an actual need. In real projects, adding a capability should start from a specific failing operation that is reproducible and clearly requires that capability.

## 9. Real-World Scenario: Sensor Data Collection Over Serial

Suppose an integration stack includes:

- `api` receiving requests and writing to PostgreSQL.
- `db` storing data in a named volume.
- `collector` reading a sensor via `/dev/ttyUSB0` and posting data to the API over the internal network.

Only `collector` needs the host device. That **does not mean** `api` or `db` should receive the same privileges. Isolation model:

~~~mermaid
flowchart LR
    D["Host device /dev/ttyUSB0"] -->|"devices: rw"| C["collector"]
    C -->|"HTTP over backend"| A["api"]
    A -->|"DB connection via service name"| P["db"]
    P --> V[("Named volume data")]
    subgraph B["Compose network backend"]
      C
      A
      P
    end
~~~

Privilege-related configuration for `collector`:

~~~yaml
services:
  collector:
    image: example/serial-collector:1.0.0
    user: "10001:10001"
    group_add:
      - "${SERIAL_GID:?Set SERIAL_GID}"
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rw"
    networks:
      - backend
    environment:
      API_URL: http://api:8080

networks:
  backend: {}
~~~

**This is a design excerpt, not a standalone runnable stack:** `example/serial-collector:1.0.0` is illustrative, and the `api` service must be declared and deployed separately. In real applications, use a collector image with the appropriate drivers/libraries.

Notice there is **no `privileged` and no `cap_add`** on `collector`. In many cases, passing through the serial device and granting the right group membership is all that is required.

If the app needs a token to call the API, supply it via secrets or an appropriate secret-management mechanism. Having a token **does not substitute** for device node permissions, and device permissions **do not substitute** for application authentication.

### 9.1. Device Availability

`depends_on` combined with `healthcheck` can help ensure the API or database is ready at startup, but it **cannot guarantee** physical hardware stays plugged in and streaming data.

`collector` should implement logic to:

1. Detect whether the configured device exists.
2. Open the device with timeouts and handle permission errors.
3. Detect when the device disconnects or is replugged.
4. Retry in a controlled manner, log failure reasons, and expose health status reflecting data-reading readiness.
5. Avoid data loss or duplicate sends upon reconnection.

A container marked `unhealthy` **is not automatically restarted by Docker** solely because its healthcheck failed. Design suitable restart policies, in-app recovery, and monitoring.

## 10. GPUs and Container Device Interface (CDI): Specialized Hardware

Not every device should be mapped via a single `/dev/...` path. GPUs typically require **host kernel drivers**, user-space libraries, and compatible container runtime integration.

With a Compose plugin supporting `gpus` on a properly configured GPU host, you may see an illustrative config like:

~~~yaml
services:
  gpu-worker:
    image: your-gpu-ready-image:tested-tag
    gpus: all
~~~

This snippet only expresses a GPU requirement. `your-gpu-ready-image:tested-tag` is a placeholder to replace with a prepared image; `gpus: all` will not install drivers or turn a CPU-only machine into a GPU host. For stricter requirements, Docker/Compose also supports device reservations by capabilities and runtime depending on the deployed version.

**CDI** (Container Device Interface) is a specification for describing devices via vendor/runtime-provided identifiers; Compose can use valid CDI identifiers in supported setups. Access control still depends on the runtime and device driver. Do not copy CDI names from another machine if the host has not configured that device.

### What to Check Before Debugging Compose

- Docker Engine and Compose plugin versions support the expected syntax.
- The host actually has a GPU and functioning drivers.
- The GPU container runtime/toolkit is installed and configured properly.
- The application image contains compatible libraries and binaries.
- The CI runner actually has a GPU allocated rather than being CPU-only.

Never try to "fix" GPU issues with `privileged: true` when the root cause is a missing driver/toolkit or misconfigured device requirement.

## 11. Common Errors and Remedies

| Symptom | Possible cause | How to check / resolve |
| --- | --- | --- |
| `error gathering device information` or `no such file` | Host device path does not exist | Check the device on the Engine host, not just the CLI machine |
| Container sees `/dev/ttyUSB0` but gets `Permission denied` | Process UID/GID or node mode denies access | Check `id` inside container, `ls -l`, and actual device GID; use appropriate `group_add` |
| `Operation not permitted` modifying routes/interfaces | Possibly missing `NET_ADMIN` or blocked by sandbox/namespace | Verify the operation and network namespace, check capabilities/Engine; add only required capabilities |
| Debugger cannot attach | Possibly missing `SYS_PTRACE`, or blocked by seccomp or kernel policy | Inspect error output and PID namespace/host settings; do not blindly disable all sandboxing |
| `cap_add` set yet operation still fails | File permissions, seccomp, LSM, cgroups, or user namespaces still restrict it | Check each layer; do not assume capabilities are the only factor |
| `devices` does not work on Docker Desktop | Physical device not forwarded into the Linux VM | Check passthrough support and Engine-side paths |
| `device_cgroup_rules` configured yet device missing | Cgroup rules do not create device nodes | Provide a way to expose the node inside the container and verify UNIX permissions |
| GPU not detected | Missing host driver/toolkit, wrong image, or wrong runtime | Check host/runtime before modifying Compose |
| `privileged` makes it work yet root cause is unclear | Overly broad privileges mask the missing piece | Narrow permissions step by step and retest; document actual needs and remove `privileged` if possible |
| Container creation blocked by CI policy | Shared runner forbids devices/privileged containers | Use a dedicated runner or mock hardware in tests |
| Service turns `unhealthy` when sensor is unplugged | Healthcheck reflects hardware unavailability | Check logs and device state; implement reconnect/recovery |
| Changed privileges in Compose but old container ignores them | Container not recreated with new config | Check `docker compose config`, run `up -d`, and verify with `docker inspect` |

### Diagnostic Flow from Narrow to Broad

~~~text
Identify failing syscall / device / action
                 │
                 ▼
Confirm host/Engine actually has the device or feature
                 │
                 ▼
Check devices and device cgroup
                 │
                 ▼
Check UID/GID, permissions, group_add
                 │
                 ▼
Check needed cap_add / cap_drop
                 │
                 ▼
Check seccomp, LSM, namespaces, rootless constraints
                 │
                 ▼
Retest in a controlled environment and record minimal change
~~~

When unsure which container belongs to a service or what config it runs with, start with:

~~~bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 SERVICE_NAME
docker compose ps -q SERVICE_NAME
~~~

Replace `SERVICE_NAME` with the actual service name, then pass the ID to `docker container inspect`. `config` validates syntax; `inspect` and in-container tests confirm runtime privileges.

## 12. Checklist Before Approving a Privilege Change

Whenever a service requests changes to `devices`, `cap_add`, `security_opt`, or `privileged`, document at least the following so reviewers understand why it is needed:

| Question | Example good answer |
| --- | --- |
| Which service needs the privilege? | Only `collector`, not the entire stack |
| Which specific operation fails? | Opening `/dev/ttyUSB0` to read the sensor |
| What host/runtime is used? | Docker Engine on Linux with physical USB serial |
| Were file and group permissions checked? | Verified GID with `stat`; using `group_add` |
| Is any extra capability needed? | None needed for standard serial read/write |
| Is `privileged` required? | No; `devices` with `rw` satisfies the requirement |
| How is it verified? | `compose config`, `inspect`, testing device open and app health |
| What happens if the device disappears? | `collector` logs error, reports unhealthy, and retries connection |

A solid Compose design explains **why privileges are granted**, **which single service receives them**, **how to verify them**, and **how to narrow them again if no longer needed**. This is especially important when stacks are reused across laptops, integration-test runners, and long-lived servers.

## 13. Self-Check Questions and Exercises

**Exercise 1 — Distinguish permission layers.** A service declares `devices: ["/dev/ttyUSB0:/dev/ttyUSB0:rw"]` but runs with a UID not in the group allowed to open the device. Why is `devices` alone insufficient? Which layer will you inspect and fix?

**Exercise 2 — Capabilities.** Compare `cap_add: [NET_ADMIN]`, `cap_drop: [ALL]`, and `privileged: true`. Give a scenario suited to a tool needing to configure networking inside its own network namespace, and explain why `privileged` should not be the default choice.

**Exercise 3 — Read runtime state.** Bring up the stack from section 8 and use `docker compose exec` plus `docker container inspect` to compare UID, `CapDrop`, `Privileged`, and `ReadonlyRootfs` across the two services. Explain why `read_only` differs from `cap_drop`.

**Exercise 4 — Diagnose a device cgroup error.** A service has `device_cgroup_rules: ["c 188:* rw"]` yet does not see `/dev/ttyUSB0`. What did the cgroup rule do, and what step is still missing for the device node to appear?

**Exercise 5 — Docker Desktop.** A serial device is plugged into a Windows laptop, yet Docker Desktop's Linux Engine has no `/dev/ttyUSB0` node. Why might copying a `devices` declaration from a Linux host fail to run? Which environment capability must you verify?

**Exercise 6 — Stack design.** An API, PostgreSQL, and collector run in one Compose project. Only the collector reads a serial device. Write `services.collector` with `devices`, `user`, and `group_add`; indicate which part belongs in `.env` and how to verify it works without enabling `privileged`.

**Exercise 7 — Privilege decision.** A debug tool fails with `Operation not permitted`. Write the inspection order across user permissions, capabilities, namespaces, and seccomp/LSM; explain why disabling every filter immediately makes evaluation harder.

**Completion criteria:** You can identify the privileges needed for a concrete use case, configure them at the **service** level in Compose, verify runtime state via CLI/inspect, and explain why granting only needed devices or capabilities is better than enabling full privileged mode.

## Conclusion

`devices`, `group_add`, `cap_add`, `cap_drop`, `device_cgroup_rules`, and `security_opt` address **different container permission layers**. `privileged: true` is a sweeping privilege expansion suitable only for well-defined special cases in properly isolated environments. Within the `DEVOPS_DOCKER_COMPOSE` module, the goal is declaring services accurately, wiring networks and volumes cleanly, supplying secrets securely, monitoring healthchecks, and troubleshooting with evidence. Understanding privilege boundaries keeps multi-container stacks reproducible while adhering to least privilege.
