# No-new-privileges and Preventing Process Privilege Escalation

## 1. Objectives and Scope

A container may run as a non-root user yet still face privilege escalation risks when executing other programs. On Linux, an executable with the set-user-ID (`setuid`) bit, set-group-ID (`setgid`) bit, or file capabilities can alter a process's credentials or capability sets after an `execve` call. If a workload can write files into an executed path or invoke a program carrying privileged metadata, the boundary between current privileges and post-execution privileges can become an attack vector.

Linux provides the **no-new-privileges** mechanism to prevent a process from gaining additional privileges through privileged transitions when executing a new program. Docker and container runtimes can enable this mechanism for processes inside containers. This is a useful protection layer when running applications with least privilege.

This lesson belongs to the **Container Runtime Security and Privilege Reduction** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. No-new-privileges adds a process-level control to reduce the likelihood of a workload elevating privileges when invoking another executable.

After this lesson, learners can:

- Explain privilege escalation mechanisms via `setuid`, `setgid`, and file capabilities.
- Describe the Linux `no_new_privs` flag and its impact on `execve` calls.
- Enable `no-new-privileges` using Docker CLI and Docker Compose.
- Configure `allowPrivilegeEscalation: false` in Kubernetes.
- Distinguish `no-new-privileges` from dropping capabilities, non-root users, seccomp, and rootless containers.
- Verify status through `/proc` and runtime configuration.
- Identify limitations of the mechanism and combine it with other security controls.

## 2. Why Can a Process Gain Privileges?

### 2.1. Linux Process Credentials

The kernel maintains credential information for each process, including user IDs, group IDs, and Linux capability sets. This information governs which operations a process can perform.

A program may start with a given UID/GID and capability set. When executing another executable via `execve`, the kernel can apply special rules based on the file's metadata and the process's state.

Common mechanisms include:

- **setuid bit:** an executable can run with the effective UID of the file's owner, commonly seen in certain system utilities.
- **setgid bit:** an executable can run with the effective GID of the file's owning group.
- **File capabilities:** a file can carry capabilities so the process receives specific kernel privileges when executed.
- **Linux Security Modules (LSM):** modules like AppArmor, SELinux, or other security mechanisms can apply policies when a process executes a file.

These mechanisms serve legitimate purposes on multi-user systems. In containers, they must be scrutinized because executables may be introduced by images, packages, or mounted data.

### 2.2. setuid Example

An executable with the `setuid` bit owned by root is displayed with an `s` in the owner execute permission position:

~~~text
-rwsr-xr-x 1 root root 12345 /usr/bin/example-tool
~~~

When a regular user executes this file, the process's effective UID can transition to the file owner's UID if kernel conditions permit. This allows the program to perform an operation requiring elevated privileges without running the user's entire session as root.

If a `setuid` program has a vulnerability or handles inputs unsafely, an attacker can try to abuse it to gain higher privileges. The `no-new-privileges` mechanism disables privilege-elevating transitions across `execve` for processes that have the flag enabled.

### 2.3. File Capabilities

Linux capabilities split privileges traditionally tied to root into smaller permissions. File capabilities can be attached to an executable—for instance, `cap_net_bind_service` allows binding certain privileged ports without running the entire program as root.

You can inspect file capabilities with:

~~~bash
getcap /usr/bin/example-tool
~~~

Example output:

~~~text
/usr/bin/example-tool cap_net_bind_service=ep
~~~

When the executable runs, the kernel can recalculate capability sets based on file metadata and process credentials. This creates an escalation path that must be controlled, especially when a container holds unnecessary binaries or packages.

## 3. What Is No-new-privileges?

### 3.1. Meaning of the no_new_privs Flag

Linux provides the `no_new_privs` flag, set via `prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)`. Once enabled, the process commits that subsequent `execve` calls will not trigger a transition granting the process greater privileges than its prior state.

Key consequences:

- The kernel does not apply the privilege-elevating effect of `setuid` and `setgid` bits when an executable is run.
- File capabilities cannot be used to grant additional capabilities to the process across that execution.
- Privilege transitions based on `execve` are restricted under the `no-new-privileges` commitment.
- Certain LSM policy transitions across `exec` are not permitted to relax the process's security constraints.

This mechanism does not remove privileges the process already possesses. If the process is already running as UID 0 or holding capabilities, enabling `no-new-privileges` does not turn it into a regular user and does not revoke existing capabilities.

### 3.2. One-Way Flag

Once `no_new_privs` is set to `1`:

- The process cannot clear it or reset it back to `0`.
- The flag is inherited across `fork` and `clone` by child processes/threads.
- The flag is preserved across `execve`.
- The flag persists for the lifetime of that process.

This is a crucial property: a process cannot enable the flag before running a program and then turn it off afterward to regain an escalation path via an executable.

The flag is bound to a Linux task/thread. If an application sets the flag itself after spawning multiple threads, setting it from one thread does not automatically alter the state of existing threads. Container runtimes normally configure `no-new-privileges` before launching the application process so all subsequently created processes and threads inherit the protected state.

### 3.3. Model Before and After Enabling

~~~mermaid
flowchart TD
    A["Application runs with current credentials"] --> B{"no_new_privs enabled?"}
    B -->|No| C["execve executable"]
    C --> D["Kernel evaluates setuid/setgid/file capabilities"]
    D --> E["Privilege transition may occur"]
    B -->|Yes| F["execve executable"]
    F --> G["Kernel grants no new privileges via file metadata"]
    G --> H["Process retains current or lower privilege level"]
~~~

The diagram illustrates the primary intent of the flag. Actual outcomes still depend on credentials, capability sets, mount options, user namespaces, LSMs, and runtime policies.

## 4. Linux API: PR_SET_NO_NEW_PRIVS

### 4.1. Setting the Flag via prctl

A Linux program can enable the flag using `prctl`:

~~~c
#include <sys/prctl.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1) {
        perror("prctl(PR_SET_NO_NEW_PRIVS)");
        return EXIT_FAILURE;
    }

    puts("no_new_privs enabled");
    return EXIT_SUCCESS;
}
~~~

The first argument selects the `PR_SET_NO_NEW_PRIVS` operation; the next argument sets the value `1`. Once successful, the flag cannot be turned off by the process.

A program can enable the flag before executing another executable. The new process created via `execve` continues under the `no-new-privileges` state.

### 4.2. Reading Status via /proc

Linux exposes the state in `/proc/<pid>/status`. You can check the current process:

~~~bash
grep '^NoNewPrivs:' /proc/self/status
~~~

Output:

~~~text
NoNewPrivs: 1
~~~

A value of `1` means the flag is enabled; `0` means it is not enabled. You can check another process if `/proc` access permissions allow:

~~~bash
grep '^NoNewPrivs:' /proc/1234/status
~~~

PID `1234` is only an example. Inside a container, visible PIDs depend on the PID namespace; on the host, identify the host PID corresponding to the container process.

### 4.3. Checking from the Host

You can look up the container PID with Docker tooling and read process status on the host:

~~~bash
docker inspect --format '{{.State.Pid}}' api
~~~

Then, on the Linux host:

~~~bash
grep '^NoNewPrivs:' /proc/<host-pid>/status
~~~

Replace `<host-pid>` with the actual PID. This approach is useful when the image has no shell or `grep` command. Accessing `/proc` on the host requires appropriate permissions and may be affected by `procfs` `hidepid` or security policies.

## 5. Enabling no-new-privileges with Docker CLI

### 5.1. Using security-opt

Docker provides the security option:

~~~bash
docker run -d \
  --name api \
  --security-opt=no-new-privileges:true \
  --user 10001:10001 \
  registry.example.com/team/api:1.0
~~~

Here:

- **`--security-opt=no-new-privileges:true`** instructs the runtime to enable the `no-new-privileges` flag for container processes.
- **`--user 10001:10001`** runs the application under a non-root UID/GID.
- The referenced image must be able to run as this user—for example, required data directories and files must have appropriate permissions.

These two options complement each other. A non-root user lowers initial privileges; `no-new-privileges` restricts subsequently invoked executables from escalating privileges.

You can enable `no-new-privileges` alone without changing the user, but if the container still runs as root, the process already starts with extensive privileges. Reduce initial privileges at the same time.

### 5.2. Inspecting Docker Configuration

View the container's security options configuration:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' api
~~~

The output reflects the Docker configuration option. To verify the kernel flag was actually applied, inspect `NoNewPrivs` in `/proc/<pid>/status`. The two checks answer two different questions: what configuration Docker received, and what kernel flag the actual process holds.

### 5.3. Creating a Lab Container to Verify

~~~bash
docker run --rm \
  --security-opt=no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status'
~~~

Expected output on a supported Linux host/runtime:

~~~text
NoNewPrivs: 1
~~~

The lab image includes `sh` and `grep`. For `distroless` or `scratch`, use host-side `/proc` or a separately packaged diagnostic binary.

### 5.4. Environment Support

`no-new-privileges` is a Linux kernel feature. Confirm that your Docker Engine, container runtime, kernel, and execution platform support this option. Docker Desktop runs Linux containers inside a virtualized Linux environment; the kernel state is applied inside that environment. Do not infer Linux behavior directly from Windows containers or a non-Linux runtime.

## 6. Configuring in Docker Compose

### 6.1. Using security_opt

Compose supports declaring security options at the service level:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    user: "10001:10001"
    security_opt:
      - no-new-privileges:true
~~~

This configuration instructs Compose to pass the security option to the runtime when creating the container. It can be combined with other settings such as a read-only root filesystem, `cap_drop`, and resource limits.

### 6.2. Multi-Layer Service Example

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    tmpfs:
      - /tmp
    pids_limit: 200
~~~

Meaning:

- `user` runs the process under a non-root UID/GID.
- `read_only` puts the container's root filesystem into read-only mode.
- `no-new-privileges:true` prevents the process from gaining privileges via exec.
- `cap_drop: ALL` removes Linux capabilities from the container config; add back only truly necessary capabilities if justified.
- `tmpfs` provides a writable temporary area for the application.
- `pids_limit` caps the task count.

This is an illustrative baseline, not a configuration applicable as-is to every image. An application might need to write to specific directories, bind ports, or use a certain capability; design appropriate mounts and permissions instead of arbitrarily removing controls.

### 6.3. Checking Compose Configuration

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker inspect --format '{{json .HostConfig.SecurityOpt}}' "$(docker compose ps -q api)"
~~~

After the container is created, check `NoNewPrivs` in `/proc` for the process on the host or inside the container if tools are available. Do not rely solely on valid YAML to conclude the kernel has applied the flag.

## 7. Kubernetes: allowPrivilegeEscalation

Kubernetes provides the `allowPrivilegeEscalation` field in a container's `securityContext`. Setting this field to `false` instructs the runtime to enable `no-new-privileges` for the container process.

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  containers:
    - name: api
      image: registry.example.com/team/api:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
~~~

Each field has a distinct meaning:

- `runAsNonRoot`: requires the container to run as a non-root user.
- `runAsUser` and `runAsGroup`: specify UID/GID.
- `allowPrivilegeEscalation: false`: enables `no-new-privileges` for the process.
- `capabilities.drop: ALL`: removes default-granted capabilities, adding back only required privileges.
- `seccompProfile`: applies a syscall filtering profile.

Kubernetes always allows privilege escalation when a container is configured as `privileged` or holds the `CAP_SYS_ADMIN` capability, per the field's semantics. Therefore, do not combine `allowPrivilegeEscalation: false` with a privileged configuration or broad administrative rights and expect the intended protective boundary.

When using a Deployment, set `securityContext` on each container in the Pod template. Admission policies or Pod Security Standards may require this field to be explicitly set.

## 8. No-new-privileges and Other Security Layers

### 8.1. Does Not Replace a Non-Root User

`no-new-privileges` does not automatically convert UID 0 into a regular UID. If a process launches as root, it still holds its current root privileges within the granted namespace and capabilities.

Configure `USER` in the Dockerfile or `--user` when running the container:

~~~dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --chown=app:app app /app/app
USER app
ENTRYPOINT ["/app/app"]
~~~

Then enable `no-new-privileges` at runtime. Dockerfile `USER` defines the default user; the runtime can override it with `--user`. Verify application read/write permissions.

### 8.2. Does Not Replace Dropping Capabilities

Linux capabilities are granular kernel privileges. `no_new_privs` prevents gaining privileges via `execve`, but does not automatically strip capabilities the process already holds.

Docker can drop capabilities:

~~~bash
docker run -d \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --user 10001:10001 \
  registry.example.com/team/api:1.0
~~~

If the application needs a capability, add back only that specific capability after confirming the requirement. Do not use `--privileged` to resolve ordinary permission errors.

### 8.3. Does Not Replace Seccomp

Seccomp filters system calls a process can invoke. `no-new-privileges` does not block syscalls on its own and is not a syscall allowlist.

An application without permission to install a seccomp filter by default may be allowed to install a filter once `no-new-privileges` is set, because the process has committed not to escalate privileges via exec. This is one reason the mechanism is useful for sandboxes and programs wishing to self-apply seccomp.

You can combine:

- `no-new-privileges` to prevent privilege escalation via executables.
- Seccomp to restrict syscalls.
- AppArmor or SELinux to restrict resource access via LSM policies.
- Dropping capabilities to reduce initial kernel privileges.
- Non-root users and user namespaces to reduce identity privileges.

### 8.4. Does Not Replace Read-Only Filesystems and Mount Policies

A process unable to escalate privileges can still write to any path permitted by its UID/GID and mount policy. If an application can write executables or scripts into a directory used later, control write permissions, mount with `noexec` where appropriate, and govern file update workflows.

Read-only root filesystems, dedicated volume mounts, file ownership, and `nosuid` on filesystems are complementary protection layers. `no-new-privileges` does not replace these settings.

### 8.5. Rootless and User Namespaces

Rootless Docker and user namespaces map container UIDs/GIDs to different identities on the host, reducing impact when a process has UID 0 inside the container. `no-new-privileges` focuses on preventing privilege escalation when executing executables.

The two mechanisms have different goals and complement each other. A rootless container should still drop capabilities, restrict syscalls, and enable `no-new-privileges` if the workload is compatible.

## 9. Limitations and What no-new-privileges Does Not Do

| Misconception | Actual Behavior |
|---|---|
| Enabling `no-new-privileges` turns root into non-root | No. Current UID/GID does not change automatically |
| The flag removes all Linux capabilities | No. Existing capabilities are not automatically revoked |
| All dangerous syscalls are blocked | No. Seccomp and other mechanisms are still needed |
| The container cannot be compromised | No. Application vulnerabilities can still be exploited within current privileges |
| Setuid executables cannot run | Executables can still run, but `setuid`/`setgid` will not cause privilege-elevating transitions across `execve` |
| File permission controls are unnecessary | Write permissions, mounts, file capabilities, and executable sources must still be controlled |
| The flag can be disabled when an app needs elevated privileges | Cannot be unset once enabled |
| Enabling the flag fixes a privileged configuration | No. Privileged mode and overly broad rights must be removed |

`no-new-privileges` closes one specific escalation vector. It is not a complete sandbox and does not guarantee a process cannot exploit kernel vulnerabilities, privileged daemons, or administrative sockets mounted into the container.

## 10. Situations Requiring Attention

### 10.1. Applications Relying on setuid Executables

Some system tools may rely on `setuid` to perform privileged operations. When `no-new-privileges` is enabled, the executable is still invoked but does not receive effective UID/GID transitions from the `setuid` bit. The application may fail or behave unexpectedly.

Before enabling in production, inventory `setuid`/`setgid` binaries and test startup, authentication, port binding, or system operation flows used by the application.

### 10.2. Applications Relying on File Capabilities

A binary with file capabilities may lose the ability to acquire those capabilities across `exec` once `no-new-privileges` is enabled. For instance, an application expecting file capabilities to bind a low port may no longer work as before.

Grant required capabilities explicitly at the runtime level if genuinely needed, then verify how capability sets are retained and applied. Do not rely on executable file capabilities as a silent way to elevate privileges.

### 10.3. Processes Already Holding Privileges Before Setting the Flag

If an application calls `prctl` itself after starting with elevated privileges, the flag does not revoke existing privileges. The process can still perform operations permitted by its current credentials and capabilities.

Therefore, let the runtime enable `no-new-privileges` before launching the application, while configuring minimal user and capabilities from the outset.

### 10.4. Threads Existing Before Setting the Flag

The `no-new-privileges` flag is a per-task state. If an application sets the flag late in a multi-threaded process, existing threads must be accounted for separately. The standard container deployment pattern is for the runtime to set the flag before `exec`ing the application process, ensuring the entire subsequent process tree inherits the state.

## 11. Inspecting setuid Binaries and File Capabilities

### 11.1. Listing setuid/setgid Executables

On a Linux host or image with `find`:

~~~bash
find / -xdev -type f -perm /6000 -print 2>/dev/null
~~~

This finds files with `setuid` or `setgid` bits within the scanned filesystem. Results differ between images and hosts; separate mounts, `procfs`, `sysfs`, or other filesystems may be skipped due to `-xdev`.

Do not bulk-delete `setuid`/`setgid` bits without understanding each file's role. Some packages need them for valid system behavior; remove unnecessary packages or permissions via supported means.

### 11.2. Listing File Capabilities

~~~bash
getcap -r / 2>/dev/null
~~~

`getcap` belongs to the `libcap` package or equivalent tools, which may be absent from minimal images. Output identifies which executables have attached capabilities.

Inspect image layers, mounted volumes, and runtime filesystems if the workload can execute files from those sources.

### 11.3. Verifying Process State

~~~bash
grep -E '^(Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|NoNewPrivs):' /proc/self/status
~~~

Fields:

- `Uid`, `Gid`: real/effective/saved/filesystem IDs.
- `CapInh`: inherited capability set.
- `CapPrm`: permitted capability set.
- `CapEff`: effective capability set.
- `CapBnd`: bounding capability set.
- `NoNewPrivs`: status of the `no-new-privileges` flag.

You can compare state before and after enabling the security option in a lab environment. When evaluating, inspect UID/GID and capabilities simultaneously; checking `NoNewPrivs: 1` alone is insufficient to conclude a process runs with minimal privileges.

## 12. Secure Deployment Workflow

A deployment workflow can proceed in order:

1. **Inventory executables:** identify `setuid`/`setgid` binaries, file capabilities, and programs invoked via `exec`.
2. **Determine the application user:** choose an unprivileged UID/GID and grant required file permissions.
3. **Strip unnecessary privileges:** drop capabilities, avoid privileged mode, and restrict sensitive mounts.
4. **Enable no-new-privileges:** configure via Docker CLI, Compose, or Kubernetes `securityContext`.
5. **Apply seccomp/LSM:** use appropriate profiles to restrict syscalls and resource access.
6. **Check filesystems:** use a read-only root filesystem when possible, restrict writable volumes, and consider `noexec`/`nosuid`.
7. **Test startup and business flows:** especially features previously relying on `setuid` or file capabilities.
8. **Verify kernel state:** read `NoNewPrivs` in `/proc/<pid>/status`.
9. **Monitor logs and permission errors:** distinguish `no-new-privileges` failures from UID/GID, capability, or mount errors.
10. **Document the baseline:** store the security baseline and check for drift when updating images or runtimes.

## 13. Common Troubleshooting

| Symptom | Possible Cause | Inspection or Resolution |
|---|---|---|
| App cannot bind a low port | Binary relied on file capabilities or lacks runtime capability | Check file capabilities and grant minimal runtime privilege if needed |
| `setuid` tool no longer works as before | `no-new-privileges` blocks `setuid`/`setgid` transitions on `execve` | Test behavior and replace with explicit privilege design |
| `NoNewPrivs: 0` | Security option was not passed to the runtime or wrong PID inspected | Check Compose/`HostConfig` and the right process in `/proc` |
| Docker reports unsupported option | Engine, runtime, or platform does not support the setting | Check version and active Linux environment |
| App still runs as root | Enabled `no-new-privileges` without setting a non-root user | Configure `USER` or `--user` and check UID |
| Process still holds dangerous capabilities | `no-new-privileges` does not revoke existing capabilities | Use `cap_drop`/`capabilities.drop` and verify `CapEff` |
| App cannot write files | Read-only root filesystem or mismatched volume permissions | Provide proper writable directory and UID/GID |
| Seccomp filter cannot be installed | Missing privilege conditions or `no-new-privileges` for unprivileged filter installation | Check filter installation method and process capabilities |
| Kubernetes still allows escalation | Pod/container is `privileged` or holds `CAP_SYS_ADMIN` | Remove `privileged` and broad administrative capabilities |

When troubleshooting, collect runtime configuration, `NoNewPrivs` status, UID/GID, capability sets, application logs, and mount options. Do not disable controls environment-wide just to make a legacy executable work; first identify the exact privilege the program needs.

## 14. Lab: Enabling and Verifying no-new-privileges

This lab uses Docker Engine on Linux or a compatible Linux container environment.

### Step 1: Run a Container Without the Flag

~~~bash
docker run --rm alpine:3.21 \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status'
~~~

Record the initial state. In default environments without the flag enabled, the result is typically `NoNewPrivs: 0`.

### Step 2: Run a Container With no-new-privileges

~~~bash
docker run --rm \
  --security-opt=no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status'
~~~

Expected result:

~~~text
NoNewPrivs: 1
~~~

### Step 3: Inspect Configuration of a Background Container

~~~bash
docker run -d \
  --name nnp-lab \
  --security-opt=no-new-privileges:true \
  alpine:3.21 \
  sleep 300

docker inspect --format '{{json .HostConfig.SecurityOpt}}' nnp-lab
docker inspect --format '{{.State.Pid}}' nnp-lab
~~~

Use the returned host PID to read `/proc/<pid>/status` on the Linux host and confirm `NoNewPrivs: 1`.

### Step 4: Check UID and Capabilities

~~~bash
docker exec nnp-lab sh -c 'grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'
~~~

You can re-run the lab with `--user 10001:10001` and `--cap-drop=ALL` to observe additional protection layers. The default Alpine image needs appropriate commands and permissions for each step; if a command is absent, select a compatible diagnostic image.

### Step 5: Clean Up

~~~bash
docker rm -f nnp-lab
~~~

This lab does not require creating `setuid` executables or granting file capabilities. If you want to test the effect on privileged binaries, use an isolated lab image and test executables without production data or access.

## 15. Pre-Release Security Checklist

- The application runs under an unprivileged UID/GID whenever possible.
- `no-new-privileges` is enabled at runtime.
- `NoNewPrivs: 1` state has been verified on the actual running process.
- No unnecessary `setuid`/`setgid` executables exist in the image.
- File capabilities are inventoried and restricted.
- Linux capabilities are dropped, adding back only mandatory privileges.
- The container does not run as `privileged` without a specialized requirement.
- Seccomp and AppArmor/SELinux are applied according to policy.
- Root filesystem is in read-only mode when supported by the application.
- Writable volumes are restricted to required paths and permissions.
- Any `setuid` or file-capability-dependent executables have been tested.
- Kubernetes `allowPrivilegeEscalation` is set to `false` where appropriate.
- Configuration is verified after each image/runtime update.
- Logs and telemetry do not leak sensitive information when permission errors occur.

## 16. Conclusion

`no-new-privileges` is a Linux flag preventing processes from gaining additional privileges via transitions when executing new programs with `execve`. When enabled, `setuid`/`setgid` bits and file capabilities cannot grant new privileges to the process across that execution. The flag is one-way, inherited across `fork`/`clone`, and preserved across `execve`.

Docker enables this mechanism via `--security-opt=no-new-privileges:true`; Docker Compose uses `security_opt`; Kubernetes expresses it via `allowPrivilegeEscalation: false`. Kernel status can be verified via the `NoNewPrivs` field in `/proc/<pid>/status`.

This mechanism does not automatically convert root to non-root, does not revoke existing capabilities, and does not filter syscalls. For effective privilege reduction, combine `no-new-privileges` with an unprivileged user, dropped capabilities, seccomp, LSMs, user namespaces, a read-only filesystem, and appropriate mount policies. Testing executables dependent on `setuid` or file capabilities before deployment surfaces behavioral changes and keeps applications compatible with the security baseline.
