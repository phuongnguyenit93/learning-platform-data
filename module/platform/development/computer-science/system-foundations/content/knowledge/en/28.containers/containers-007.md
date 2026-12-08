# Users, Capabilities, Seccomp, and Dropping Privileges

Containers help package applications with their libraries and isolate multiple workloads on one kernel. However, a container is not a virtual machine with its own kernel. Processes inside a container still use the host kernel, so identity, kernel privilege, and syscall configuration directly affect host safety.

A web application only needs to read configuration, accept network connections, and write logs. If it runs as UID 0, retains broad Linux capabilities, is allowed to call every syscall, and can write to the host filesystem, a remote code execution vulnerability can escalate far beyond the application's scope.

This lesson focuses on privilege-reduction mechanisms in Linux containers:

- **UID/GID and user namespaces:** defining process identity and mapping container identities to the host.
- **Rootless containers:** running the runtime and containers under an ordinary user account, limiting reliance on a root-privileged daemon.
- **Linux capabilities:** splitting traditional root power into smaller privileges.
- **Seccomp:** filtering which system calls a process is allowed to invoke.
- **`no_new_privs`:** preventing a process from gaining new privileges via certain mechanisms when executing a new program.
- **LSM and runtime configuration:** adding access control, filesystem, device, and execution policies.

These mechanisms complement one another. No single configuration flag turns a container into a perfect sandbox.

## 1. Threat Model and Least-Privilege Principles

Before choosing configurations, identify what needs protection and what an attacker could do.

A container may execute untrusted code due to:

- Vulnerabilities in the application or libraries.
- Compromised dependencies during image building or distribution.
- Users with deployment access running arbitrary commands in the container.
- Processes handling externally supplied files, requests, or plugins.
- Leaked secrets or tokens allowing attackers to interact with the application.

The goal of dropping privileges is to limit damage if a process is compromised. For example, if an application only needs to bind port 8080, read `/app`, and write `/tmp`, it does not need permissions to modify network interfaces, load kernel modules, access arbitrary devices, or write to the root filesystem.

### Assets to Protect

| Asset | Risk when a container has overly broad privileges |
|---|---|
| Host kernel | Syscalls and kernel code paths can be exploited. |
| Host filesystem | Writable bind mounts can allow modifying files outside the container. |
| Host network | Network administration privileges can alter network configuration. |
| Other processes | `ptrace` privileges or shared namespaces can expose process data. |
| Devices | Access to device nodes can extend privileges to hardware or kernel interfaces. |
| Secrets | Tokens, keys, and credentials can be read and used outside container scope. |
| Host resources | Fork bombs, memory exhaustion, or excessive I/O can cause denial of service. |

### Least-Privilege Principles

1. Run applications under a non-root UID/GID when administrative privileges are unnecessary.
2. Grant only the capabilities genuinely required.
3. Enable appropriate seccomp and LSM profiles.
4. Set `no_new_privs` to block certain privilege-escalation paths across `execve`.
5. Use a read-only root filesystem; provide writable mounts only for exact data directories.
6. Do not share host PID, host IPC, host network, or devices unless the workload requires them.
7. Limit CPU, memory, process count, and I/O via cgroups.
8. Verify the actual configuration after the container starts.

Least privilege is an iterative process of determining minimum required rights from application behavior. Do not keep a broad list of privileges just because "it worked" on one attempt; observe the actual operations needed and re-test after tightening permissions.

## 2. UID, GID, and Process Identity

Linux associates each process with identity and permission attributes. Two basic fields are:

- **UID (User Identifier):** identifier of the user owning the process.
- **GID (Group Identifier):** identifier of the process's primary group.

A process also has supplementary groups—additional groups of which it is a member. File access permissions are typically evaluated using UID, GID, supplementary groups, mode bits, ACLs, and other security policies.

### Relevant UIDs/GIDs

Linux tracks multiple ID types for a process:

- Real UID/GID: real identity associated with the process.
- Effective UID/GID: identity normally used in many permission checks. For filesystem access, Linux typically uses filesystem UID/GID (by default matching effective UID/GID) to check file permissions.
- Saved set-user-ID/set-group-ID: supports programs transitioning between privilege levels.
- Filesystem UID/GID: IDs used in certain filesystem permission checks.
- Supplementary groups: list of additional groups.

In typical container applications, these IDs are identical, though privileged programs can alter them. When investigating permissions, do not look only at the user name in the Dockerfile; inspect the credentials of the running process.

### Is Root in a Container Always Root on the Host?

Not necessarily. If a container runs in a user namespace, UID 0 inside the namespace can map to an unprivileged UID on the host. The process then sees itself as root within the namespace, whereas the host sees the mapped UID.

Example mapping:

~~~text
Container UID    Host UID
0                100000
1                100001
2                100002
...
65535            165535
~~~

A line in `/proc/<pid>/uid_map` has three columns:

~~~text
inside-uid   outside-uid   length
0            100000        65536
~~~

The line above describes a UID range in a user namespace. GID mapping is represented similarly in `gid_map`. Writing `gid_map` also interacts with `setgroups` and kernel policies; the runtime usually sets up these files on the application's behalf.

Without a user namespace, or if the user namespace does not remap UID 0, root inside the container can correspond to UID 0 on the host. Combined with capabilities, devices, bind mounts, or weak namespace settings, that dramatically increases the impact of a compromise.

## 3. User Namespaces

A user namespace allows a process to have a separate set of UIDs/GIDs and capabilities within the namespace's scope. A process can be UID 0 inside the user namespace while holding an unprivileged UID when observed from a parent namespace or the host.

~~~mermaid
flowchart TB
    H["Host user namespace"] --> M["UID mapping"]
    M --> U["Container user namespace"]
    U --> R["UID 0 inside container"]
    R --> P["Privileges within namespace scope"]
    M --> X["UID 100000 on host"]
~~~

### Capabilities Are Scoped to a User Namespace

A process's capabilities are evaluated relative to the user namespace that owns the resource or target namespace. Holding `CAP_SYS_ADMIN` inside a child user namespace is not equivalent to holding `CAP_SYS_ADMIN` in the initial host user namespace.

This lets root inside a user namespace manage certain namespaced resources without granting arbitrary privileges on the host. Even so, processes still invoke shared kernel code. User namespaces do not eliminate the risk of kernel vulnerabilities.

### User Namespaces Do Not Replace Other Isolation Layers

A user namespace does not itself restrict:

- Which syscalls a process can invoke.
- Which host files are mounted into the container.
- Which devices the container is permitted to access.
- How much CPU, memory, PIDs, or I/O the workload consumes.
- Non-namespaced kernel operations.

Therefore, capabilities, seccomp, LSMs, mount policies, and cgroups are still required.

### Checking Mappings

Inside a container, you can inspect:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/status | grep -E '^(Uid|Gid|Groups|Cap)'
~~~

Interpret the output in the proper namespace context. `id` shows the identity perceived by the process; `uid_map` shows how ID ranges are mapped.

## 4. Rootful, userns-remap, and Rootless Containers

Three deployment approaches are frequently mentioned and carry distinct meanings.

### Rootful Containers

The runtime or daemon has root privileges on the host. Containers may run as UID 0 in the host user namespace if user namespace remapping is not enabled.

Rootful does not mean containers always receive unrestricted privileges. The runtime can still drop capabilities, apply seccomp, LSMs, namespaces, and filesystem restrictions. However, a misconfiguration such as `--privileged`, mounting host `/`, or sharing the Docker socket can widen the blast radius.

### User Namespace Remapping

With `userns-remap`, the daemon may still run as root on the host, while container process UIDs/GIDs are mapped to an unprivileged UID/GID range. This reduces the privileges container root holds on the host.

This is not the same as a rootless runtime: the daemon itself remains a privileged component that must be protected.

### Rootless Containers

In rootless mode, an ordinary user launches the runtime and containers inside a user namespace. The runtime does not need a daemon running as root for normal container operations.

Rootless reduces impact if the runtime or container is compromised, since a compromised process initially holds only the host user's privileges. Still, accessible scope depends on whichever files, sockets, devices, and resources that host user can access.

Limitations you may encounter:

- Networking and port forwarding may require user-space helpers or mechanisms.
- Cgroup management depends on systemd, cgroup delegation, and host configuration.
- Certain mount, device, or filesystem operations are unavailable compared to rootful mode.
- Bind mounts can access only files the host user is allowed to access.
- Subordinate UID/GID ranges must be properly configured for the runtime.

### Comparison

| Model | Runtime/daemon on host | UID 0 inside container | Identity isolation level |
|---|---|---|---|
| Rootful, no remap | May run as root | May be host UID 0 | Relies heavily on other protection layers. |
| Rootful + `userns-remap` | Daemon still has root privileges | Maps to unprivileged host UID | Reduces host privileges of container root. |
| Rootless | Runs under a regular user account | Usually root inside child user namespace | Runtime/container lacks direct root privileges on host. |

Do not treat rootless as an absolute guarantee of safety. If the host account can read SSH keys, cloud credentials, or another Docker socket, a compromised container can still reach those resources.

## 5. Linux Capabilities — Splitting Root Privileges

Before capabilities, many privileged operations were tied to UID 0. Linux capabilities break administrative powers into discrete units so a process receives only the privileges it needs.

Examples:

- `CAP_NET_BIND_SERVICE`: bind to privileged Internet ports below 1024.
- `CAP_NET_ADMIN`: perform various network interface, route, firewall, and network configuration administration operations.
- `CAP_NET_RAW`: use raw or packet sockets where permitted.
- `CAP_SYS_PTRACE`: use `ptrace` operations bypassing normal checks.
- `CAP_CHOWN`: change file owner/group.
- `CAP_DAC_OVERRIDE`: bypass traditional read/write/execute permission checks.
- `CAP_SETUID` and `CAP_SETGID`: change UIDs/GIDs subject to kernel rules.
- `CAP_SYS_ADMIN`: very broad set of administrative operations; widely considered a capability to avoid granting unless strictly required.
- `CAP_SYS_MODULE`: load or unload kernel modules within corresponding permission scope.
- `CAP_MKNOD`: create certain device nodes.

A capability's name does not capture every check the kernel performs. Consult kernel documentation and test on your exact system version.

### Capability Sets

Linux tracks a thread's privileges across multiple sets:

- **Permitted (P):** capabilities the thread is permitted to raise into the effective set.
- **Effective (E):** capabilities actively checked during capability checks.
- **Inheritable (I):** capabilities that can participate in capability calculations when executing a new file.
- **Bounding (B):** upper bound on certain capabilities acquirable across `exec`.
- **Ambient (A):** capabilities preserved across `execve` for programs without file privileges.

These sets follow intricate transition rules across `fork()`, `execve()`, UID changes, and file capabilities. They are tracked per thread; in multithreaded processes, pay attention to individual thread states.

### Why Clearing Only the Effective Set Is Not Enough

A capability absent from the Effective set can still remain in Permitted, Inheritable, or Ambient depending on configuration. A child program executed later might acquire capabilities via `exec` rules. The Bounding set also governs privilege acquisition.

When designing containers, configure the runtime to drop unnecessary capabilities from the relevant sets and avoid re-granting privileges through file capabilities or other mechanisms.

### Drop All, Add Back Only What Is Needed

An easily auditable policy is to start by dropping all default capabilities and then adding back only justified ones.

Example for a web app that only needs to bind port 8080:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --pids-limit=128 \
  --memory=512m \
  my-web-image:stable
~~~

In this example, the application binds port 8080, so it does not need `CAP_NET_BIND_SERVICE`. If an app genuinely needs to bind a port below 1024, consider changing the internal port or granting only `NET_BIND_SERVICE` with documented operational justification. Never grant `NET_ADMIN` just because an application opens ordinary network sockets.

Default capabilities vary by runtime, version, and configuration. Inspect actual runtime state instead of assuming a fixed default list.

### Why Is `CAP_SYS_ADMIN` Dangerous?

`CAP_SYS_ADMIN` covers numerous administrative operations and touches many kernel code paths. Granting it to an ordinary application severely undermines the value of dropping capabilities. If a container demands `CAP_SYS_ADMIN`, review the design: can the operation be moved to a small privileged helper, split into an admin container, or use a narrower API?

## 6. Seccomp — Filtering System Calls

Processes interact with the kernel through system calls such as `read`, `write`, `openat`, `socket`, `mmap`, `clone`, and `ioctl`. An application rarely needs every syscall the kernel provides.

Seccomp (secure computing mode) restricts which syscalls a thread can invoke. A seccomp filter uses BPF to inspect syscall metadata and choose an action such as allowing, returning an error, or terminating the process.

Filters can inspect architecture, syscall number, and argument values passed directly. They cannot safely dereference pointers passed to syscalls, so seccomp must not be treated as a filter for file contents, path strings, or application payloads.

### Seccomp Reduces Attack Surface

If a web application does not need to load kernel modules, manipulate raw devices, or invoke administrative syscalls, a filter can block those syscalls. If an application vulnerability gives an attacker control over the process, seccomp reduces the kernel code paths reachable by the process.

Seccomp does not inspect the business meaning of requests and does not replace file permissions, network policies, or LSMs. An allowed syscall can still act on resources the process has permission to touch.

### Common Actions

| Action | General behavior |
|---|---|
| `SCMP_ACT_ALLOW` | Allows the syscall to proceed. |
| `SCMP_ACT_ERRNO` | Denies the syscall and returns a configured `errno`. |
| `SCMP_ACT_KILL_PROCESS` | Terminates the entire process when the filter matches. |
| `SCMP_ACT_TRAP` | Raises `SIGSYS` so the process can handle it per policy. |
| `SCMP_ACT_LOG` | Logs the matching syscall and allows it to continue. |
| `SCMP_ACT_TRACE` | Delegates decision to a tracer if attached; without a suitable tracer, the syscall typically fails with `ENOSYS`. Not a substitute for production policy. |
| `SCMP_ACT_NOTIFY` | Sends a notification to a seccomp user-notification supervisor to decide how to handle it. |

Exact behavior and support depend on the kernel, `libseccomp`, and runtime. When mixing actions with different precedence levels, read seccomp precedence rules rather than guessing from action names.

### Allowlist vs. Denylist

- **Allowlist:** deny by default and permit only identified syscalls. This generally provides tighter control, though missing a needed syscall can break the application.
- **Denylist:** allow by default and block known dangerous syscalls. Easier for compatibility, yet can miss new syscalls or risky kernel paths.

Default runtime seccomp profiles are usually curated allowlists, though contents vary across runtimes and versions. Do not assume every Docker, Podman, or Kubernetes node uses the exact same profile.

### Seccomp Filters Attach to Threads

Seccomp filters attach per thread and are inherited across `fork()`/`clone()` and `execve()` per kernel rules. Multithreaded processes must synchronize filters across threads; the `TSYNC` flag helps apply a filter across threads when supported and used properly.

### Conceptual Profile Example

A tight profile might default to returning `EPERM` or `EACCES`, then allowlist required syscalls. There is no universal minimal syscall list for all applications: runtime, `libc`, DNS, TLS, logging, threads, allocators, and CPU architecture all influence the actual syscall set.

Workflow for building a profile:

1. Run a representative workload in a test environment under an observing or default profile.
2. Collect needed syscalls using appropriate tracing/audit tools.
3. Categorize by workload and execution paths.
4. Create a controlled allowlist, specifying syscall architecture and arguments where possible.
5. Test startup, shutdown, error paths, updates, health checks, and heavy load.
6. Monitor denied syscalls and update the profile with review.

Never copy a short example profile from the Internet straight into production without testing your application. A profile missing `futex`, `mmap`, `openat`, or another needed syscall can cause hard-to-diagnose failures.

### `no_new_privs` and Seccomp

For an unprivileged process to install a seccomp filter, the kernel requires appropriate conditions—usually enabling `no_new_privs` or holding `CAP_SYS_ADMIN` in the relevant user namespace. Runtimes normally handle these steps for the application.

A seccomp filter does not create an isolated user namespace and does not guarantee zero kernel bugs. It simply narrows the syscall surface.

## 7. `no_new_privs` — Blocking Privilege Gains Across `exec`

`no_new_privs` is a process attribute enabled via `prctl(PR_SET_NO_NEW_PRIVS, 1, ...)`. Once enabled, it cannot be unset by that process and is inherited across `fork()`/`clone()` and `execve()`.

Its goal is to prevent a process from gaining new privileges via certain mechanisms when executing programs, such as set-user-ID/set-group-ID binaries or file capabilities under kernel-defined conditions.

### What Does `no_new_privs` Not Do?

- Does not strip existing UIDs/GIDs or capabilities.
- Does not revoke permissions on already-open file descriptors.
- Does not block every identity change the process already has permission to perform.
- Does not replace seccomp, LSMs, or user namespaces.
- Does not stop the process from using privileges it already holds.

Therefore, enable `no_new_privs` together with running under an unprivileged UID and dropping capabilities. If a process already holds a dangerous capability, `no_new_privs` will not remove it.

### Checking Status

On Linux, inspect:

~~~bash
grep -E '^(NoNewPrivs|Seccomp|Seccomp_filters|CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
~~~

`NoNewPrivs: 1` confirms the attribute is enabled. `Seccomp` and `Seccomp_filters` report the active mode/filter counts on kernels supporting those fields.

## 8. LSMs: AppArmor and SELinux

Linux Security Modules (LSM) provide kernel hooks to enforce access-control policies. AppArmor and SELinux are the two common LSMs found on container hosts.

### AppArmor

AppArmor enforces profiles bound to programs or processes. Profiles can restrict:

- File paths allowed for read/write/execute.
- Capability access.
- Certain network operations.
- Mount permissions and other operations per profile.

The runtime can attach an AppArmor profile to containers. An `unconfined` profile bypasses this protection layer and is generally unsuitable for untrusted workloads.

### SELinux

SELinux uses labels and policies to decide which objects a process may access. Container runtimes typically assign appropriate labels to processes and volumes. Options like `:Z` or `:z` in certain container tools relabel bind mounts per runtime conventions.

Never disable SELinux merely to make a mount work. Inspect labels, policies, and audit logs to grant minimum required access.

### How LSMs Work with Capabilities and Seccomp

Each layer addresses a distinct question:

- Capabilities: which administrative privileges does the process have?
- Seccomp: which syscalls may the process call?
- LSM: which objects may the process access under policy?
- DAC/ACL: which files do UID/GID and mode bits allow accessing?

A syscall permitted by seccomp can still be denied by an LSM or DAC. Conversely, seccomp permitting a syscall does not imply the target object is accessible.

## 9. Filesystems, Mounts, and Devices

Privilege reduction is not just setting a UID. A container might also see sensitive mounts or devices.

### Read-Only Root Filesystem

A read-only root filesystem limits an attacker's ability to alter binaries, libraries, configs, or scripts inside the image after compromising the application.

Directories needing writes such as `/tmp`, caches, or logs should be mounted separately with appropriate sizes and options. Example:

~~~bash
docker run --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  my-image:stable
~~~

`noexec`, `nosuid`, and `nodev` reduce capabilities on that mount, though they do not replace UIDs, capabilities, and seccomp. An application may need other writable directories; provision only those exact paths.

### Host Mounts

Bind-mounting host directories into a container expands the data the container can reach. It is especially risky when:

- Mounting `/` or host system directories read-write.
- Mounting directories holding SSH keys, cloud credentials, or admin sockets.
- Mounting the Docker/Podman socket into an application container.
- Allowing containers to write to directories holding host executables or config.

The Docker socket typically lets clients control the daemon. If the daemon runs as root, socket access can equate to host administrative privileges. Never mount the socket into application containers without a dedicated management design and full awareness of the consequences.

### Devices

Avoid `--privileged` and avoid passing all of `/dev` into a container. Expose only specific devices when the workload genuinely requires them, with appropriate read/write/mknod permissions. Device cgroups and runtime policies can restrict allowed devices, though configuration depends on the runtime and kernel version.

### Namespaces Shared with the Host

Do not enable host PID, host network, or host IPC just for convenience. Sharing these namespaces weakens visibility and interaction boundaries between the container and the host or other workloads.

## 10. Least-Privilege Docker Configuration

The following example illustrates a web application running as UID 10001, dropping all capabilities, enabling `no-new-privileges`, and using a read-only root filesystem:

~~~bash
docker run --rm \
  --name web \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --pids-limit=128 \
  --memory=512m \
  --cpus=1.0 \
  --network=bridge \
  my-web-image:stable
~~~

This command does not enable `--privileged`, does not share host PID/network, and does not mount admin sockets. The runtime normally applies its default seccomp profile unless overridden; verify the actual profile of the version you use.

### Declaring User in a Dockerfile

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY --chown=10001:10001 requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=10001:10001 . .

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
~~~

The image should set proper ownership on files and directories the application reads. If the application needs to write, create a dedicated data directory and grant ownership to the chosen UID/GID. Avoid running `chmod -R 777` to fix permission errors, as it opens write access to all users.

`USER` in a Dockerfile sets the default user for the container, yet an operator can override it via runtime flags. Always verify the final deployment config, not just the Dockerfile.

## 11. Least-Privilege Kubernetes Configuration

Kubernetes lets you configure `securityContext` at both Pod and container levels. Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example/web:stable
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        medium: Memory
        sizeLimit: 64Mi
~~~

This example assumes the application does not need to write to the root filesystem, needs no capabilities, and needs no service account token. If a workload needs privileges or tokens, grant only the exact scope, lifetime, and audience needed.

### Meaning of Key Fields

- `runAsNonRoot`: requires the container not to run as UID 0.
- `runAsUser` and `runAsGroup`: sets UID/GID for processes.
- `allowPrivilegeEscalation: false`: asks the runtime to enforce policies preventing privilege escalation; typically tied to `no_new_privs`.
- `capabilities.drop: ["ALL"]`: drops all Linux capabilities granted to the container.
- `readOnlyRootFilesystem: true`: mounts the root filesystem read-only.
- `seccompProfile.type: RuntimeDefault`: applies the default seccomp profile provided by the runtime.
- `automountServiceAccountToken: false`: skips auto-mounting a token if the app does not call the Kubernetes API.

Pod Security Standards at the `Restricted` level enforce additional requirements. Check your cluster's Kubernetes version, admission policies, runtime classes, and user namespace support. Not every cluster shares the same defaults.

## 12. Verifying Actual Privileges Inside a Container

A YAML manifest or `docker run` command is only intent. Verify the process state after the runtime starts it.

### Checking Identity

~~~bash
id
whoami
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Verify the actual UID/GID used by the process, supplementary groups, and user namespace mapping.

### Checking Capabilities and Seccomp

~~~bash
grep -E '^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
~~~

Capability fields are typically displayed as hexadecimal bitmasks. Tools like `capsh --print` or `getpcaps` can decode them if installed in the image/host.

### Checking Container Config from the Host

~~~bash
docker inspect web
docker top web
~~~

In Kubernetes:

~~~bash
kubectl get pod web -o yaml
kubectl exec web -- id
kubectl exec web -- cat /proc/self/status
~~~

Results inside the container and from the host can differ due to namespaces. When checking mappings, note which namespace you are reading `/proc` from.

### Debugging Errors Caused by Privilege Reduction

When an application encounters `EPERM`, `EACCES`, or `Operation not permitted`, do not immediately revert to root or `--privileged`. Pinpoint the failing operation:

1. Check application logs and the failing syscall.
2. Check UID/GID and file ownership.
3. Check whether a capability is actually needed.
4. Check seccomp logs/audit to see if a syscall was blocked.
5. Check AppArmor/SELinux denials.
6. Check read-only mounts, device policies, and namespaces.
7. Relax only the missing permission and add a regression test.

## 13. Cgroups and Resource Limits

Capabilities, seccomp, and UID/GID primarily limit access privileges. They do not by themselves stop a container from consuming excessive CPU, memory, processes, or I/O.

Cgroups help limit or distribute resources:

- CPU quota/weight limits or regulates CPU time.
- Memory limit caps memory charged to the cgroup.
- PID limit caps the number of processes/tasks.
- I/O controller throttles bandwidth or IOPS on supported devices.

Docker example:

~~~bash
docker run --rm \
  --memory=512m \
  --cpus=1.0 \
  --pids-limit=128 \
  my-worker:stable
~~~

Resource limits are part of DoS mitigation and fairness. They do not replace privilege controls; a container with zero capabilities can still exhaust memory if left unconstrained.

## 14. Risky Configurations to Avoid

| Configuration | Risk |
|---|---|
| `--privileged` | Broadly expands capabilities, device access, and other restrictions depending on runtime. |
| Running UID 0 without user namespace | Processes may carry host root identity. |
| `--cap-add=SYS_ADMIN` | Grants an overly broad set of administrative powers. |
| `--security-opt seccomp=unconfined` | Disables seccomp syscall filtering. |
| `apparmor=unconfined` or disabling SELinux | Disables or weakens the LSM layer. |
| Mounting `/var/run/docker.sock` | Can grant daemon control, often equivalent to host admin privileges. |
| Writable host path bind mounts | Container can alter host data in that mount. |
| `hostPID`, `hostNetwork`, `hostIPC` | Reduces namespace isolation and widens host/workload interaction. |
| Running `chmod 777` | Opens permissions broader than actual need. |
| Secrets in image layers | Secrets can remain in layers or registries even after deletion in later layers. |

Special workloads such as network appliances or node management agents may require exceptions. In such cases, isolate the workload into a minimal component, restrict nodes/namespaces, tightly control images, and audit granted privileges.

## 15. Example Analysis of a Web Application

Suppose an application has these requirements:

- Listen for HTTP on port 8080.
- Read configuration files at `/app/config`.
- Write logs to `stdout`/`stderr`.
- Write temporary files in `/tmp`.
- Call APIs over TCP/TLS.
- No need to administer network interfaces, load modules, access devices, or change file ownership.

A minimal configuration could include:

| Mechanism | Choice | Reason |
|---|---|---|
| UID/GID | `10001:10001` | Does not need root. |
| User namespace | Runtime supporting rootless or remap | Reduces host privileges of container identity. |
| Capabilities | Drop `ALL` | App needs no kernel admin privileges. |
| Seccomp | `RuntimeDefault`, then evaluate custom profile if needed | Reduces syscall surface. |
| `no_new_privs` | Enabled | Blocks certain privilege-escalation paths across `exec` per kernel rules. |
| LSM | Default or custom AppArmor/SELinux profile | Restricts object access. |
| Root filesystem | Read-only | Prevents modifying image after startup. |
| Writable path | Bounded `tmpfs /tmp` | Grants only temporary write space. |
| Cgroups | CPU, memory, PID limits | Reduces resource DoS risk. |
| Network | Bridge/Pod network policy | Avoids sharing host network unnecessarily. |

### What If the Application Fails to Start After Dropping `ALL`?

Do not add capabilities in bulk. Find the specific failing operation. For example:

- If the app tries to bind port 80, move it to port 8080 or consider adding only `NET_BIND_SERVICE`.
- If the app needs to write `/app/cache`, attach a separate writable volume for the cache.
- If the app fails to read a file, fix file ownership or group rather than running as root.
- If a syscall is blocked by seccomp, inspect logs and verify the syscall is truly needed before updating the profile.

Every exception must have a rationale, scope, owner, and test so temporary permissions do not become permanent.

## 16. Container Hardening Workflow

1. **Profile the workload:** list files, sockets, ports, devices, syscalls, and resources needed.
2. **Choose an identity:** create a dedicated UID/GID, avoid UID 0, and verify file ownership.
3. **Enable user namespaces/rootless if appropriate:** verify UID mapping and operational limits.
4. **Drop capabilities:** start with `ALL` and add back minimally based on evidence.
5. **Enable seccomp:** use a supported default profile; build custom profiles only after observing the workload.
6. **Enable `no_new_privs`:** prevent certain privilege escalations via `exec`.
7. **Keep LSM active:** enforce appropriate AppArmor or SELinux policies.
8. **Restrict filesystems/devices:** read-only rootfs, narrow writable mounts, never mount admin sockets.
9. **Limit resources:** CPU, memory, PIDs, and I/O.
10. **Test functionality and security:** startup, requests, file access, networking, signals, shutdown, and updates.
11. **Inspect runtime state:** read `/proc/self/status`, UID mappings, and host-side configuration.
12. **Monitor and review:** regularly update images, kernels, runtimes, profiles, and exceptions.

## 17. Common Misconceptions

- **UID 0 in a container is always host root:** user namespaces can map UID 0 to an unprivileged host UID; always check the mapping.
- **Rootless means zero risk:** processes can still access anything the host account is permitted to access.
- **Dropping capabilities is enough:** syscalls, file access, mounts, devices, and resources still need other control layers.
- **Seccomp stops all kernel vulnerabilities:** seccomp only filters syscalls; permitted syscalls can still reach buggy kernel code.
- **`no_new_privs` removes current root privileges:** it prevents certain privilege gains across `exec`, rather than revoking existing privileges.
- **Read-only rootfs makes every path unwritable:** separate volumes or `tmpfs` mounts remain writable.
- **`RuntimeDefault` is identical everywhere:** default profiles depend on runtime and version.
- **Kubernetes `runAsNonRoot` automatically creates UID mappings:** that field controls the running UID; user namespaces are a separate mechanism.
- **Cgroups are an authorization mechanism:** cgroups manage resources and do not replace DAC, capabilities, seccomp, or LSMs.
- **Every permission error can be fixed with `--privileged`:** that masks root causes and grants excessive privileges.

## 18. Review Checklist

Before deploying a container to production, verify:

- [ ] Processes run under a dedicated non-root UID/GID when root is unnecessary.
- [ ] User namespaces or rootless mode has been evaluated and configured appropriately.
- [ ] UID/GID mappings do not inadvertently grant write access to host resources.
- [ ] All capabilities are dropped before adding back only genuinely needed ones.
- [ ] `CAP_SYS_ADMIN` is not granted unless the workload has a proven requirement.
- [ ] A seccomp profile is active and not `unconfined`.
- [ ] `no_new_privs` is enabled where appropriate.
- [ ] AppArmor or SELinux remains enforced.
- [ ] Root filesystem is read-only if supported by the application.
- [ ] Writable mounts cover only strictly needed paths.
- [ ] Docker/Podman sockets or host root filesystem are not mounted into the app.
- [ ] `privileged`, host PID/network/IPC, or device access are not enabled unnecessarily.
- [ ] CPU, memory, PIDs, and I/O are capped according to workload.
- [ ] Secrets are not baked into image layers or logs.
- [ ] Actual runtime state has been verified inside the container and from the host.
- [ ] Every exception has a rationale, owner, and tests.

## 19. Self-Check Questions

1. What roles do UID, GID, effective UID, and supplementary groups play in file permission checks?
2. How does a user namespace map UID 0 in a container to the host?
3. How do rootless containers differ from `userns-remap` regarding where runtime/daemon privileges sit?
4. Why is root inside a child user namespace not equivalent to root in the host's initial user namespace?
5. What limitation of the traditional root model do Linux capabilities solve?
6. Distinguish permitted, effective, inheritable, bounding, and ambient capability sets.
7. Why should you drop `ALL` capabilities and add back only required ones?
8. How does `CAP_NET_ADMIN` differ from `CAP_NET_BIND_SERVICE`?
9. At which layer does seccomp filter syscalls, and which mechanisms does it not replace?
10. Compare seccomp allowlists and denylists.
11. Why must a seccomp profile be tested per workload and architecture?
12. Which privilege-escalation paths does `no_new_privs` block, and which privileges does it not revoke?
13. What do AppArmor/SELinux add beyond capabilities and seccomp?
14. Why can mounting the Docker socket equate to host administrative privileges?
15. How do you combine a read-only rootfs, `tmpfs`, and writable volumes?
16. How do cgroups help reduce resource DoS risks?
17. Which fields in `/proc/self/status` verify hardening configuration?
18. When an app encounters `EPERM` after hardening, in what order should you investigate?

If you can explain identities in user namespaces, capability sets, seccomp filters, and `no_new_privs`, and design a non-root container config that drops capabilities and constrains syscalls, filesystems, and resources, you have mastered the fundamentals of privilege reduction in containers.

## Conclusion

Containers share the kernel with the host, so process identity and privileges heavily determine the blast radius if an application is compromised. UID/GID and user namespaces govern how identities are perceived; rootless mode and `userns-remap` curb the host privileges of container root. Capabilities split administrative powers, seccomp filters syscalls, `no_new_privs` restricts certain `exec`-time privilege gains, and AppArmor/SELinux control object access.

These layers must be paired with a read-only root filesystem, narrow mount and device allowlists, appropriate namespaces, and cgroups. Start from least privilege, inspect actual runtime state, and add exceptions only when workload evidence proves the need. A secure configuration is one that satisfies functional requirements while remaining explainable, testable, and auditable over time.
