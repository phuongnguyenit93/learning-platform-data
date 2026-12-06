# Linux Capabilities and Keeping Only the Minimal Required Privilege Set

## Context and Objectives

In Linux, traditional administrative privileges are tied to the root user. A process running with UID 0 can perform many privileged operations such as changing network configurations, modifying file permissions, changing file owners, or managing processes. When packaging applications into containers, running every process as root and keeping all default privileges increases the impact if an application is exploited or misconfigured.

Linux capabilities split a portion of broad administrative privileges into smaller, distinct permissions. Instead of granting full root privileges, the system can grant a process only the exact capability needed—for example, allowing it only to bind to privileged ports, change file ownership, or manage specific network settings. Container runtimes such as Docker and Podman let you drop default capabilities and add back only the permissions required.

The guiding principle is **least privilege**: a process receives only the permissions required for its current function. You must inspect UID/GID, capability sets, file capabilities, user namespaces, seccomp, and other control mechanisms to understand a container's actual privileges.

This lesson belongs to the **Container Runtime Security and Privilege Reduction** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Explain why Linux breaks administrative privileges down into capabilities.
- Distinguish UID 0 from the capability sets a process actually holds.
- Understand the permitted, effective, inheritable, bounding, and ambient capability sets.
- Identify common capabilities encountered in containers.
- Drop capabilities with `cap-drop` and add back only required permissions with `cap-add`.
- Inspect actual capabilities via procfs and tools like `capsh`.
- Distinguish process capabilities from file capabilities.
- Combine capabilities with non-root users, user namespaces, seccomp, and LSMs.
- Configure capabilities in Docker, Podman, and Kubernetes.
- Build a testing workflow to determine the minimal capabilities an application requires.

## What Problem Do Linux Capabilities Solve?

### From All-or-Nothing Root to Granular Privileges

Previously, many privileged operations in Linux were checked solely based on whether a process had UID 0. This approach was simple, yet granted an overly broad scope of privileges to programs needing only a small administrative function.

Capabilities decompose special privileges into more independent permission groups. For example:

- `CAP_NET_BIND_SERVICE` allows binding to privileged Internet ports, typically ports lower than 1024.
- `CAP_CHOWN` allows changing a file's owner or group subject to kernel rules.
- `CAP_SETUID` and `CAP_SETGID` allow changing a process's UID/GID.
- `CAP_NET_RAW` allows using raw and packet sockets within controlled scope.
- `CAP_SYS_CHROOT` allows changing a process's root directory with `chroot`.
- `CAP_SYS_ADMIN` encompasses many broad administrative operations and is generally regarded as a very powerful capability.

A process can hold a few capabilities without holding full administrative privileges. This limits the impact when an application is compromised.

### UID 0 Does Not Equal Full Root Privileges

UID 0 still carries special meaning in Linux, but capability sets govern many specific privileged operations. In containers, the runtime typically creates a restricted capability set for processes running as root inside the container.

Therefore, the following two questions are distinct:

- Which UID/GID does the process run under?
- Which capabilities does the process hold in its current namespace and context?

A UID 0 process that has had `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, or other privileges dropped still lacks the full privileges held by root on the host. Conversely, a non-root process can be granted specific capabilities if permitted by the runtime and kernel.

Capabilities also do not replace user namespaces. A user namespace maps UIDs/GIDs between the container and the host, allowing UID 0 inside the container to correspond to an unprivileged UID on the host. The effective scope of a capability depends on the user namespace owning the target resource.

## Linux Capability Sets

Linux tracks capabilities per process/thread across several permission sets. On Linux, these fields can be observed via procfs in a process's `status` file.

### Permitted Set

The permitted set (`CapPrm`) is the set of capabilities a process is allowed to move into its effective set. A process cannot arbitrarily add a capability to its permitted set without valid authorization from its current state, file capabilities, or kernel privilege-granting mechanisms.

Permitted can be understood as the upper bound of privileges the process can activate to perform privileged operations.

### Effective Set

The effective set (`CapEff`) is the set of capabilities currently active when the kernel performs permission checks for a process's operations.

If a capability is in permitted but not in effective, the process may not yet be able to exercise that privilege until it moves it into effective under rules allowed by the kernel.

In many containers, the effective set is the key set for understanding which privileged operations a process can currently perform.

### Inheritable Set

The inheritable set (`CapInh`) is the set of capabilities that can participate in inheritance across `execve` when combined with file inheritable capabilities and capability transformation rules.

Inheritable does not mean every child process automatically receives all privileges from its parent. Privilege transfer across `execve` also depends on permitted, bounding, file capabilities, `securebits`, and ambient state.

### Bounding Set

The bounding set (`CapBnd`) caps which capabilities can be granted during certain privilege transitions, particularly involving file capabilities on `execve`. Once a capability is dropped from the bounding set, a process cannot restore it merely by calling `capset` or relying on standard file capabilities.

The bounding set is an important restriction layer in container design. Runtimes can drop capabilities from the bounding set to prevent processes or child programs from regaining those privileges via `execve` mechanisms.

### Ambient Set

The ambient set (`CapAmb`) allows certain capabilities to be preserved across `execve` for executables without special file capabilities, when kernel conditions are satisfied. Ambient capabilities were designed to support passing a controlled set of privileges to child programs without running executables that carry file capabilities.

The ambient set must be a proper subset of permitted and inheritable; capabilities in ambient are also constrained by the bounding set. Executing a file with set-user-ID/set-group-ID or file capabilities can clear the ambient set under kernel rules.

### Summary Table

| Set | Name in `/proc/PID/status` | General Role |
|---|---|---|
| Permitted | `CapPrm` | Privileges the process is allowed to activate |
| Effective | `CapEff` | Privileges currently active during operation checks |
| Inheritable | `CapInh` | Privileges eligible to participate in inheritance across `execve` |
| Bounding | `CapBnd` | Limit on capabilities grantable during specific transitions |
| Ambient | `CapAmb` | Privileges preserved across `execve` under specific conditions |

These sets interact with one another. You should not read a single field in isolation and infer a process's entire privilege set. To investigate, inspect `CapEff`, `CapPrm`, `CapBnd`, `CapInh`, and `CapAmb` alongside UID/GID, user namespace, and file capabilities.

## How the Kernel Processes Capabilities on execve

When a process calls `execve` to replace the running program with another executable, the kernel recalculates capability sets based on the current state and the executable file's metadata.

General model:

    Process capability state
                  |
                  v
             execve(file)
                  |
        +---------+---------+
        |                   |
        v                   v
    File capabilities   UID/GID and securebits
        |                   |
        +---------+---------+
                  |
                  v
       Bounding / inheritable / ambient
                  |
                  v
        New process capability sets

Actual rules have multiple branches. A general formula used to understand transitions includes:

- File permitted capabilities can contribute to the new permitted set, capped by the bounding set.
- File inheritable capabilities combine with the process's inheritable set to produce inherited privileges.
- Ambient capabilities can be added to the new permitted set when the executable has no file capabilities and other conditions hold.
- The new effective set depends on the file capability's effective flag or ambient transition.
- UID/GID changes, set-user-ID, `securebits`, and `no_new_privs` can alter the outcome.

Practical takeaway: do not assume child processes always share the same capability sets as their parent. When an application spawns a shell, helper, or another executable, inspect the capabilities of the exact PID performing the operation under investigation.

## Common Capabilities in Containers

Not every application needs capabilities. The table below describes privileges commonly encountered when analyzing containers.

| Capability | General Effect | Example Need |
|---|---|---|
| `CAP_CHOWN` | Change file owner/group | Process needs to change ownership within a permitted data area |
| `CAP_DAC_OVERRIDE` | Bypass certain traditional read/write/traverse checks | File admin tools needing access outside normal mode permissions |
| `CAP_FOWNER` | Bypass certain file owner checks | Metadata operations requiring non-owner access |
| `CAP_SETUID` | Change process UID | Entrypoint dropping privileges from root down to an application user |
| `CAP_SETGID` | Change process GID | Entrypoint configuring groups before dropping privileges |
| `CAP_NET_BIND_SERVICE` | Bind privileged ports | Service needing to listen on ports below the unprivileged port threshold |
| `CAP_NET_RAW` | Raw/packet sockets | Certain network diagnostic tools or `ping` |
| `CAP_NET_ADMIN` | Administer network interfaces, routes, and network config | Process dedicated to managing a network namespace |
| `CAP_SYS_CHROOT` | Invoke `chroot` | Certain runtimes or filesystem isolation tools |
| `CAP_KILL` | Send signals to processes outside normal permission scope | Supervisor managing processes owned by other UIDs within allowed scope |
| `CAP_SYS_PTRACE` | Trace/debug processes | Debugger or profiler needing to attach to another process |
| `CAP_SYS_ADMIN` | Many system administration operations | Certain specialized infrastructure workloads; requires very careful review |

Capability names do not capture every relevant kernel check. Actual privileges also depend on the user namespace, target namespace, LSMs, seccomp, and other conditions.

### Why Should CAP_SYS_ADMIN Be Avoided Unless Truly Required?

`CAP_SYS_ADMIN` covers numerous administrative operations, including mounts and other system actions. In practice, this capability is often treated as a very broad bucket of privileges that can significantly weaken container isolation.

If an application requests `CAP_SYS_ADMIN`, identify the specific syscall and operation requiring that privilege. Consider an alternative design, such as performing the administrative operation in a separate component with bounded privileges, or using an interface prepared beforehand by the host.

Do not add `CAP_SYS_ADMIN` just to make a permission error disappear. Identify the failing operation and find the smallest capability that meets the exact need.

## Default Capabilities of Container Runtimes

Docker typically grants containers a default set of capabilities to balance running common applications with isolation. This default set can change depending on engine version, platform, and daemon configuration.

High-impact privileges such as `SYS_ADMIN`, `SYS_MODULE`, `SYS_RAWIO`, `SYS_PTRACE`, `SYS_BOOT`, and many others are normally excluded from the standard default set. However, inspect the actual runtime in use instead of relying on a memorized list.

You can view actual capabilities from inside the container:

    grep '^Cap' /proc/self/status

Or inspect the process on the host:

    cat /proc/CONTAINER_PID/status

Capability values in procfs are shown as hexadecimal bitmasks. Use a tool like `capsh` to decode them if installed:

    capsh --decode=00000000a80425fb

The value above is an illustrative example, not a universal default list for every runtime.

Do not assume Docker and Podman have identical capability sets in all configurations. Rootless mode, user namespaces, runtime versions, and security options can alter actual privileges.

## Reducing Capabilities in Docker

### Drop All, Then Add Back Only What Is Needed

Docker supports:

- `--cap-drop` to remove capabilities.
- `--cap-add` to add capabilities.
- `--privileged` to grant a very broad set of privileges and relax multiple isolation boundaries.

A least-privilege configuration pattern:

    docker run -d \
      --name web \
      --cap-drop=ALL \
      --cap-add=NET_BIND_SERVICE \
      --user 10001:10001 \
      nginx:alpine

This example is only suitable if the application truly requires `CAP_NET_BIND_SERVICE` and the image can run with the chosen UID/GID. Many web server images are designed to start as root and drop privileges, or write to certain directories; when switching to non-root, adjust ports, filesystems, and runtime settings accordingly.

If the application needs no capabilities, try:

    docker run -d \
      --name app \
      --cap-drop=ALL \
      --user 10001:10001 \
      my-app:1.0

Then test startup, networking, file access, and application operations. If errors occur, find the specific syscall or operation being denied before adding any capability.

### Adding Individual Capabilities Intentionally

For example, an application needing to create files and change owners inside a mounted data directory:

    docker run -d \
      --name file-worker \
      --cap-drop=ALL \
      --cap-add=CHOWN \
      --user 10001:10001 \
      my-worker:1.0

However, `CAP_CHOWN` does not guarantee the application can change ownership on any file on the host. Privileges remain constrained by namespaces, mounts, filesystems, and security policies. If the volume is mounted with appropriate owner/mode from the start, the application may not need `CAP_CHOWN` at all.

### Do Not Use --privileged to Fix Permission Errors

The command:

    docker run --privileged ...

grants far broader privileges than adding a specific capability, and typically expands device access, kernel interfaces, and relaxes other isolation mechanisms. It is not a substitute for capability analysis.

If a container only needs `NET_BIND_SERVICE`, grant only that capability. If it needs access to a device, evaluate dedicated device mapping and related permissions instead of enabling privileged mode.

### Verifying Applied Configuration

After starting the container:

    docker inspect --format '{{json .HostConfig.CapAdd}}' web
    docker inspect --format '{{json .HostConfig.CapDrop}}' web

Check the actual running process's capabilities:

    docker exec web sh -c 'grep "^Cap" /proc/1/status'

If PID 1 is not the application under inspection, identify the right PID and read its `/proc/PID/status`. Capabilities can change after an entrypoint calls `setuid` or `exec`s another program.

## Managing Capabilities with Podman

Podman has similar options:

    podman run -d \
      --name web \
      --cap-drop=all \
      --cap-add=net_bind_service \
      --user 10001:10001 \
      nginx:alpine

Capability names are generally accepted in lowercase or corresponding forms supported by the CLI. Check `podman run --help` to confirm version syntax.

Rootless Podman runs containers inside a user namespace and has its own constraints. A capability inside a user namespace is not equivalent to host administrative privileges. Operations requiring rights over resources in another user namespace will fail even if the capability bit appears inside the container.

Inspect configuration and actual state:

    podman inspect web
    podman exec web sh -c 'grep "^Cap" /proc/1/status'

Do not infer host privileges solely from `CapEff` inside a container; account for user namespace mapping and the namespace owning the target resource.

## Using Capabilities in Kubernetes

Kubernetes declares capabilities in a container's `securityContext`. Example:

    apiVersion: v1
    kind: Pod
    metadata:
      name: api
    spec:
      containers:
        - name: api
          image: example/api:1.0
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
              add:
                - NET_BIND_SERVICE

This example requires the process to run non-root and drops all capabilities before adding `NET_BIND_SERVICE`. Confirm that the image can run under this UID/GID and that the capability is genuinely required.

Kubernetes may also apply Pod-level `securityContext`, seccomp profiles, AppArmor, or SELinux policies depending on the cluster. Some settings are managed at the Pod level, whereas capabilities are set in container `securityContext`.

### Inspecting a Running Pod

Use:

    kubectl get pod api -o yaml
    kubectl describe pod api

To view status and security context:

    kubectl get pod api -o jsonpath='{.spec.containers[*].securityContext}'

However, the Pod spec shows the requested configuration, which is not always enough to prove a process's actual capability set after the entrypoint runs. When necessary, exec into the container and read:

    kubectl exec api -- sh -c 'grep "^Cap" /proc/1/status'

If the image lacks a shell or `grep`, use an appropriate observation tool or inspect from the node. Do not alter production privileges just to run diagnostic commands.

### allowPrivilegeEscalation and no_new_privs

Kubernetes:

    allowPrivilegeEscalation: false

instructs the runtime to enable the `no_new_privs` mechanism for the process. This prevents the process from gaining privileges through paths such as set-user-ID executables or file capabilities on `execve`. It does not remove existing capabilities; therefore, `capabilities` drop/add must still be configured.

The two settings complement each other:

- `capabilities.drop/add` limits granted capabilities.
- `allowPrivilegeEscalation: false` restricts gaining privileges via exec.

Docker also has an option:

    --security-opt=no-new-privileges:true

Combined with `--cap-drop=ALL` and a non-root user, this forms a solid baseline for standard application containers.

## File Capabilities and Process Capabilities

Linux allows attaching file capabilities to executables via extended attributes. For example, a program can be granted `CAP_NET_BIND_SERVICE` via file metadata:

    sudo setcap cap_net_bind_service=+ep /usr/local/bin/server

Inspecting:

    getcap /usr/local/bin/server

File capabilities can affect a process's capability sets when the executable runs, governed by `execve` rules, the bounding set, and `securebits`.

This does not mean file capabilities always bypass container settings. If a capability has been removed from the bounding set, file capabilities cannot restore that privilege. `no_new_privs` can also block privilege elevation via file capabilities. Filesystems, user namespaces, and runtime policies can affect whether extended attributes apply.

Do not place file capabilities into images indiscriminately. Know which executables carry privileges, why they need them, and whether the runtime preserves that metadata across copy/build steps.

## Combining Capabilities with Other Protection Layers

Capabilities are one layer in the container security model, not the entire sandbox.

### Running Non-Root

Use `USER` in the Dockerfile or `--user` at runtime to avoid running applications with UID 0 unless necessary. When running non-root, prepare permissions on data, log, cache, and temp directories for the right UID/GID.

### User Namespaces

User namespaces map container UIDs/GIDs to host UIDs/GIDs. Root inside a container can be constrained to an unprivileged UID on the host. This adds a protection layer if the process is compromised.

### Seccomp

Seccomp filters restrict which syscalls a process can invoke. Holding a capability for a group of operations does not guarantee every related syscall is allowed by seccomp. Conversely, seccomp can block a syscall even if the process holds the corresponding capability.

### AppArmor and SELinux

LSMs such as AppArmor and SELinux enforce policies on files, processes, sockets, and other resources. Capabilities do not bypass LSM policies. An operation can be denied by SELinux/AppArmor even when `CapEff` has the corresponding bit set.

### Read-Only Filesystems and Mounts

Read-only filesystems, mount propagation, bind mounts, and device access restrict which objects a process can modify. `CAP_CHOWN` does not allow modifying a read-only mount; Linux DAC permissions and mount policies still apply per kernel rules.

### No New Privileges

`no_new_privs` restricts privilege-gaining paths across `execve`. Combining it with dropped capabilities reduces the likelihood of child processes acquiring unexpected privileges.

Combined model:

    Container process
       |
       +-- UID/GID and user namespace
       |
       +-- Capability sets
       |
       +-- Seccomp syscall filter
       |
       +-- AppArmor / SELinux
       |
       +-- Mount, filesystem, and device policy
       |
       +-- no_new_privs
       |
       v
    Kernel authorization checks

An operation succeeds only when all relevant control layers permit it.

## Workflow for Finding the Minimal Capability Set

Do not pick capabilities by adding several privileges at once. Start from a restricted configuration, observe failing operations, and add the smallest justified privilege.

### Step 1: Identify Application Functions

List special operations the application needs to perform:

- Binding ports below the unprivileged port threshold.
- Changing file ownership.
- Creating raw sockets.
- Modifying routes or interfaces.
- Performing tracing/debugging.
- Switching UID/GID in an entrypoint.

Distinguish operations the application genuinely requires from behaviors left over by startup scripts or legacy images.

### Step 2: Start with Non-Root and Drop All

Try:

    docker run --rm \
      --cap-drop=ALL \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      my-app:1.0

If the application works, no additional capabilities are needed. If it fails, record the specific syscall, file path, port, or operation.

### Step 3: Observe Permission Errors

Use application logs, audit logs, or tracing tools in a lab environment to pinpoint the denied operation. A `Permission denied` message alone is not enough to choose a capability because the cause could also be:

- UID/GID lacking permissions on a file.
- A mount configured read-only.
- Seccomp blocking the syscall.
- AppArmor/SELinux denying access.
- Namespace lacking rights over the target resource.
- Capability missing from the effective or bounding set.

### Step 4: Add One Small Capability

If you have confirmed the application needs to bind a privileged port, try adding `NET_BIND_SERVICE`:

    docker run --rm \
      --cap-drop=ALL \
      --cap-add=NET_BIND_SERVICE \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      my-app:1.0

Re-run the same test suite and verify functionality. Do not add `NET_ADMIN` or `SYS_ADMIN` just because they have `NET` or `SYS` in their names.

### Step 5: Check Child Processes

If the entrypoint spawns a shell, init, or supervisor, inspect the capabilities of both the main process and the process performing the operation. `execve` can change capability sets.

### Step 6: Document the Policy

Store the capabilities configuration in your Dockerfile, Compose file, Kubernetes manifest, or deployment policy in a reviewable manner. Document why each capability is added, which service needs it, and how to verify it post-deploy.

### Step 7: Re-Verify After Runtime Updates

After upgrading images or runtimes, re-run functional tests and inspect `CapEff`/`CapBnd`. Required capabilities can change when entrypoints or application architectures evolve.

## Lab: Running a Service with Minimal Capabilities

The goal is to compare a container with default capabilities against a drop-all container, then add one specific privilege if needed.

### Step 1: Check Current Capabilities

Run a diagnostic container:

    docker run --rm alpine:3.20 sh -c 'grep "^Cap" /proc/self/status'

If the image has `capsh`, you can decode `CapEff`:

    docker run --rm alpine:3.20 sh -c 'capsh --print'

Basic Alpine images may not include `capsh`; in that case, use a suitable tooling image or simply read the bitmasks in procfs.

### Step 2: Run with Drop-All

    docker run --rm \
      --cap-drop=ALL \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      alpine:3.20 \
      sh -c 'id; grep "^Cap" /proc/self/status'

Observe `CapEff` and `CapBnd`. Certain privileged operations will not succeed.

### Step 3: Test Bind Service Capability

On Linux, low ports normally require `NET_BIND_SERVICE`, though the unprivileged port threshold can be changed via `sysctl net.ipv4.ip_unprivileged_port_start` within a network namespace. Thus, test results depend on kernel and namespace configuration.

You can test a demo application binding port 80 with and without the capability. When testing, check the `sysctl` inside the exact network namespace and use the same image/UID for comparison.

Configuration with the capability:

    docker run --rm \
      --cap-drop=ALL \
      --cap-add=NET_BIND_SERVICE \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      my-bind-demo:1.0

If the environment already allows non-root binding to port 80 via `sysctl`, the capability might not be needed. Record actual conditions rather than adding privileges by default.

### Step 4: Inspect Runtime Configuration

    docker inspect --format '{{json .HostConfig.CapAdd}}' CONTAINER
    docker inspect --format '{{json .HostConfig.CapDrop}}' CONTAINER

Check `CapEff`/`CapBnd` of the actual PID inside the container. Compare the requested configuration against the privileges granted by the kernel.

### Step 5: Move to Compose

Example:

    services:
      api:
        image: my-api:1.0
        user: "10001:10001"
        read_only: true
        security_opt:
          - no-new-privileges:true
        cap_drop:
          - ALL
        cap_add:
          - NET_BIND_SERVICE

Retain `cap_add` only if tests prove the application needs it. Compose configures capabilities for the service; whether the application can actually exercise the privilege also depends on user namespaces, seccomp, LSMs, and the kernel.

### Step 6: Clean Up the Lab

Delete test containers and demo images if no longer needed. Do not modify host settings or enable privileged mode to complete this lab.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| UID 0 always has full host privileges | Container root is constrained by capabilities, namespaces, and other security layers |
| Having `CapPrm` means the capability is immediately active | `CapEff` represents privileges currently in effect |
| Inheritable means every child process receives the privilege | Inheritance across `execve` depends on multiple sets and file metadata |
| `CapBnd` is just a descriptive list | The bounding set limits the ability to acquire capabilities in certain transitions |
| Dropping capabilities replaces non-root users | Combine dropping capabilities with an unprivileged UID/GID |
| `CAP_SYS_ADMIN` only permits one operation | It is a broad capability encompassing many administrative privileges |
| Adding `NET_BIND_SERVICE` is always required to bind port 80 | Unprivileged port `sysctl` settings can alter the required threshold |
| Holding a capability guarantees the syscall succeeds | Seccomp, LSMs, namespaces, DAC, and mount policies can still deny it |
| File capabilities bypass `cap-drop` | The bounding set and `no_new_privs` can prevent privilege elevation |
| `--privileged` is equivalent to adding one capability | Privileged relaxes multiple protection mechanisms and has a much broader scope |
| `CapEff` in a container equals root privileges on the host | Must account for user namespaces and the namespace owning the target resource |

## Key Takeaways

Linux capabilities divide administrative privileges into smaller permissions. UID 0 and capability sets are related but distinct concepts. Permitted indicates privileges eligible for activation, effective indicates currently active privileges, inheritable participates in inheritance across `execve`, bounding limits privileges grantable in transitions, and ambient helps preserve certain privileges across `execve` under kernel rules.

In containers, start with a non-root user, drop all capabilities, and add back only the smallest privilege proven necessary. Docker uses `cap-drop`/`cap-add`; Podman has similar options; Kubernetes declares capabilities in container `securityContext`. Inspect `CapEff`, `CapPrm`, `CapBnd`, and related sets on the actual process instead of trusting YAML configurations alone.

Capabilities must be combined with user namespaces, seccomp, AppArmor/SELinux, `no_new_privs`, and mount/device policies. If an operation is denied, identify which control layer rejected it before adding privileges. Avoid `CAP_SYS_ADMIN` and privileged mode unless a workload has an explicit specialized administrative requirement. Document the rationale for each granted capability and re-test after any image or runtime change.
