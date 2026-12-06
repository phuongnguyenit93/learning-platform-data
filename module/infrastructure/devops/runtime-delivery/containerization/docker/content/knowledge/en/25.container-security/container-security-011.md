# Verifying Actual Process Privileges Instead of Relying Only on the Dockerfile

## 1. Why Is `USER app` in a Dockerfile Insufficient Proof That a Container Is Safe?

A Dockerfile may end with:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["sleep", "3600"]
```

Many people see `USER app` and conclude: “The container doesn't run as root, so it's secure enough.” That is only the **image's default intent**, not complete evidence of the privileges held by the **actually running process**. At container creation, the runtime/Compose can override the user, add Linux capabilities, expose devices, bind-mount a sensitive path, or let the process talk to the Docker socket. A process starting with a non-root UID can also execute setuid programs, trigger file capabilities, belong to privileged groups, or encounter different kernel rules than the Dockerfile author imagined.

The right questions to answer are:

- **Which process** actually handles requests or business work? Is PID 1 the app process itself, or merely a shell/wrapper? Do child workers share the same identity or differ?
- What are the current **real, effective, saved, and filesystem UID/GID**, what supplementary groups are held, and how does the user namespace map them?
- Which **Linux capabilities** actually sit in `CapEff`, `CapPrm`, `CapBnd`, `CapInh`, and `CapAmb`? Were they narrowed via `cap_drop`?
- Are `NoNewPrivs`, seccomp, AppArmor/SELinux, and user namespaces/rootless genuinely enforced?
- Do the root filesystem, bind mounts, named volumes, sockets, and device nodes permit **reads/writes/executions** beyond required scope?
- How could the Docker daemon, Compose, orchestrators, or API-authorized users **override** safe image defaults?
- Have both **permitted** and **denied** behaviors been tested in a lab environment, with evidence recorded?

This lesson belongs to the **Container Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It applies Docker Engine, images, runtime configs, volumes, resource controls, Compose, and security assurance: not merely declaring controls, but **verifying live evidence** that processes hold just enough privilege for their task.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Dockerfile image defaults**, **container creation Docker/Compose settings**, and **live running process credentials**.
2. Read `id`, `/proc/<pid>/status`, and Linux capability/security fields without confusing PID 1 with a debug shell.
3. Inspect `Config.User`, `HostConfig.Privileged`, `CapAdd`, `CapDrop`, `SecurityOpt`, `ReadonlyRootfs`, and `Mounts` using `docker inspect`.
4. Understand the boundary between container UID 0 and host privileges with or without user namespaces or rootless Docker.
5. Design a low-privilege runtime: non-root user, `cap_drop: [ALL]`, `no-new-privileges`, read-only rootfs, tightly scoped tmpfs/volumes, minimal network exposure.
6. Practice on an Alpine lab running `sleep` as PID 1, inspect credentials/capabilities of the **exact process**, and verify a read-only filesystem.
7. Identify risks of `privileged`, the Docker socket, host namespaces, device mounts, group memberships, setuid binaries, and runtime overrides.
8. Build a traceability matrix (**privilege requirement → configuration → runtime evidence → negative test → pass/fail decision**) for CI/CD or deployment reviews.

> **Safety:** Practice only on authorized Docker hosts/labs. Never run `--privileged`, mount the Docker socket, test kernel exploits, or tamper with host security policies. “Denied” tests below write only a marker file into a lab path and read non-sensitive metadata, never touching real application secrets. No commands in this lesson were executed against a live host while authoring this document.

## 2. Three Layers to Verify: Image, Container, and Process

```mermaid
flowchart TD
    Dockerfile["Dockerfile / image defaults\nUSER, CMD, file owners"] --> Runtime["Docker / Compose runtime config\nuser, capabilities, seccomp,\nsecurity_opt, mounts, namespaces"]
    Runtime --> Kernel["Linux kernel enforcement\nUID/GID, capabilities, LSM,\nseccomp, namespaces, filesystem"]
    Kernel --> Process["Actual process\nPID 1 + worker processes"]
    Process --> Evidence["Evidence\n/proc/PID/status, id,\ninspect, mount behavior"]
    Evidence --> Gate{"Meets least-privilege criteria?"}
    Gate -->|No| Fix["Adjust image, policy,\nCompose, or application"]
    Gate -->|Yes| Record["Store evidence and monitor drift"]
```

For example, a Dockerfile sets `USER 10001` yet an operator launches the container with `docker run --user 0`. In the image, `Config.User` still shows default `10001`, while the live process starts as UID 0. Inspecting only the image misses the override.

Conversely, a root-default image may be launched with `user: "10001:10001"` in Compose. Checking only the Dockerfile falsely concludes the process runs as root. Yet overriding the user still leaves other vectors unchecked—such as privileged mode, devices, capabilities, or bind mounts.

### 2.1. Evidence Table by Layer

| Layer | Config / Information Source | Can Confirm | Cannot Confirm Alone |
| --- | --- | --- | --- |
| Dockerfile | `USER`, `RUN chown`, `ENTRYPOINT`/`CMD` | Image defaults and build contents | Live runtime effective UID/caps of all processes |
| Image metadata | `docker image inspect .Config.User` | Default user baked into image | Compose `user` override, process self-switching identity |
| Container configuration | `docker inspect .Config.User`/`.HostConfig` | Runtime settings stored by Engine | Effective file/LSM/capability state **enforced** on every process |
| Kernel process view | `/proc/1/status`, `/proc/<pid>/status` | Live kernel credentials/capabilities/seccomp/NNP | Privileges of **other** processes if checking only PID 1 |
| Host enforcement | LSM status, userns mapping, filesystem ACLs, device perms | Complementary control layers | Entire security posture from a single value |
| Behavioral test | Run an **allowed** read/write/access and a safe negative test | Real behavior in test context | Absolute immunity against exploitation |

**Rule:** A strong security declaration is the **input** to verification, not the output. A sound conclusion requires at least **configuration + kernel process state + behavioral tests** aligned with the threat model.

### 2.2. Root Is Not the Only Dimension of “High Privilege”

Linux combines multiple mechanisms:

- **DAC (Discretionary Access Control):** UID/GID, supplementary groups, mode bits, file/dir ACLs.
- **Capabilities:** Splits traditional UID 0 privileges into bit flags such as `CAP_NET_BIND_SERVICE`, `CAP_CHOWN`, `CAP_SETUID`.
- **Mandatory Access Control (MAC):** AppArmor or SELinux per host setup; can deny operations even when DAC allows them.
- **Seccomp:** Restricts invokable system calls; does not govern file permissions by pathname.
- **Namespaces:** Isolates/maps process IDs, networking, mounts, users, IPC, and other resources.
- **Cgroups:** Bounds/accounts for CPU, memory, PIDs, and I/O; does not replace access control.
- **Filesystem/mount controls:** Read-only rootfs, read-only bind mounts, mount flags, ownership/ACLs.
- **Runtime configuration:** `privileged`, `userns`, host PID/network, devices, security options, and Docker API access.

A non-root process with a writable bind mount onto a sensitive host directory can still cause damage. A root container with `privileged` and the Docker socket holds vastly greater host impact than a non-root/cap-drop container with tightly scoped network and file access.

### 2.3. Threat Models Must Name Protected Assets

Consider an HTTP service needing only port 8080 and non-sensitive configs. Appropriate security targets might be:

1. HTTP-serving process runs under a dedicated non-root UID/GID.
2. No extra Linux capabilities needed; bounding/effective sets narrowed.
3. No new privileges gained via `execve` unless required.
4. No host network/PID namespaces, no Docker socket mount, no special devices.
5. Code/rootfs read-only; only size-bounded `/tmp` if scratch space is needed.
6. Service cannot read out-of-scope secrets or write to host source paths.
7. Publish only topology-required host ports, with auth/TLS if external clients connect.
8. Verification evidence covers both PID 1 and request-handling workers.

These are **example requirements**, not rules identical for every container. Admin agents, network tools, or low-port daemons may need specific capabilities—prove the need and grant **the right bit, to the right process, for the right duration** instead of dropping controls.

## 3. Dockerfile `USER` Is a Default Overridable at Runtime

### 3.1. `USER` Affects Runtime Defaults and Subsequent Build Steps

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

WORKDIR /app
USER 10001:10001

CMD ["sleep", "600"]
```

In this Dockerfile:

- `RUN addgroup/adduser` executes during **build** (no prior `USER`).
- `USER 10001:10001` sets the default user for **later build steps** and runtime processes when not overridden.
- `CMD` specifies the default command at container creation, not necessarily the final worker process after entrypoints/wrappers.
- Numeric UID/GID avoids reliance on `/etc/passwd` name resolution across images, while still requiring matching filesystem ownership.

A build may require root **during build time** to install packages and lay out files, while runtime drops to low privileges. Never equate “Dockerfile runs `RUN apk add` as root” with “runtime runs as root” if a final `USER` is properly set.

### 3.2. Runtime CLI or Compose Can Override It

Syntax examples—**run only on lab containers you own**:

```bash
# Using a lab image built from the corresponding Dockerfile.
docker run --rm --user 10001:10001 alpine:3.21 id

# Dockerfile USER 10001 can still be overridden via Docker CLI:
docker run --rm --user 0:0 alpine:3.21 id
```

These illustrate `--user` choosing the created process's UID/GID using standard Alpine so no prior Dockerfile build is required. **Never use `--user 0` on production workloads for debugging convenience**: users holding strong Docker API rights can launch high-privilege containers, so govern runtime/admission/host access carefully.

In Compose:

```yaml
services:
  app:
    image: registry.example.com/team/app:1.0
    user: "10001:10001"
```

Compose `user:` overrides the image's `USER` for new containers. One-off commands like `docker compose run --user 0` or `docker exec --user 0` also spawn **another process** with a different identity depending on policy. Always record exactly which process was inspected. Default `docker exec id` checks the exec command's user, **not necessarily** the running app process's user/capabilities.

### 3.3. Why Can `docker inspect` and `id` Differ?

```bash
# Use lab container names only; replace TEN_CONTAINER_ID with a real ID.
docker inspect --format \
  'container_user={{.Config.User}} image={{.Image}}' \
  TEN_CONTAINER_ID

docker exec TEN_CONTAINER_ID id
```

If an app spawns children via `su`, `setpriv`, a custom entrypoint, or setuid binaries, PID 1 and child processes can have distinct identities. If someone runs `docker exec -u 0`, the debug shell runs as UID 0 even while the main service runs non-root.

That is not automatically a sign of compromise, yet proves you **cannot deduce all processes' privileges** from a single `id` in a shell. Inspect `/proc/<pid>/status` for the target process when authorized.

### 3.4. Startup Process Need Not Match `CMD`

A Dockerfile may have:

```dockerfile
ENTRYPOINT ["/usr/local/bin/start.sh"]
CMD ["serve"]
```

`start.sh` may start as root and then drop privileges before exec'ing the app, or conversely invoke a privileged setuid helper. In that case:

- `USER`/`Config.User` describes startup state, not the entire process tree.
- Identify whether PID 1 is the app server or which worker handles requests.
- Inspect `Exec/CapEff` of the target process plus startup logs.
- If the image omits `ps`, inspect `/proc`, org-provided observability tools, or host telemetry; never add `--privileged` just to install a debugger.

### 3.5. Container `root` vs. Host `root` Must Be Distinguished

Container UID 0 **without user namespace mapping** typically aligns directly with host UID 0 at the DAC layer, though host impact remains constrained by namespaces, capabilities, mounts, LSMs, and runtime policy. Thus container UID 0 **does not automatically grant full host root**, yet remains an unnecessary risk surface worth removing.

With **user namespaces** or **Rootless Docker**, container UID 0 can map to an unprivileged host UID. Read `/proc/<pid>/uid_map`, `gid_map`, and the Docker daemon context to see the mapping. **Never conclude** “container UID 0 is harmless because rootless” or “non-root is completely safe” without inspecting devices, socket mounts, host privileges, and the threat model.

## 4. Reading Live Credentials of a Linux Process

### 4.1. `id` Describes Only the Process Running `id`

Inside a container shell:

```bash
id
id -u
id -g
id -G
```

`id` displays UID, GID, and supplementary groups **of the process executing `id`**. It verifies a debug shell, yet does not prove an HTTP worker shares those credentials if an entrypoint/child switched UID/GID or the shell started via `docker exec --user ...`.

For real services, locate PID 1 and worker PIDs, then read `/proc/<pid>/status` on the **exact target process**.

### 4.2. `/proc/<pid>/status` and the Four UID/GID Values

On Linux with compatible procfs:

```bash
# Container PID 1, if it is actually the main application:
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups):' /proc/1/status
```

**Illustrative** values:

```text
Name:   sleep
Pid:    1
PPid:   0
Uid:    10001   10001   10001   10001
Gid:    10001   10001   10001   10001
Groups: 10001
```

The four values on `Uid:`/`Gid:` are ordered:

1. **Real UID/GID:** process's underlying identity per kernel rules.
2. **Effective UID/GID:** typically evaluated for most permission checks.
3. **Saved set-user-ID/GID:** lets certain programs restore prior identity per kernel semantics.
4. **Filesystem UID/GID (fsuid/fsgid):** credentials checked for most filesystem access operations.

Although all four usually match, setuid programs or identity-switching code can make them **differ**. Therefore “`id -u` printed 10001” does not describe all file-access checks if fsuid, capabilities, or ACLs differ.

### 4.3. Supplementary Groups, ACLs, and Mount Permissions

In `/proc/<pid>/status`, `Groups:` lists supplementary group IDs. A non-root process can still read/write sensitive files if it belongs to a permitted group. Beyond `chmod` mode bits, POSIX ACLs, SELinux/AppArmor labels, and mount flags apply.

Example:

```bash
# Read-only metadata check; target paths belong to the lab.
ls -ld /app /tmp
cat /proc/1/status | grep -E '^(Uid|Gid|Groups):'
```

Never assume usernames in `/etc/passwd` carry identical privileges across images. If a host bind mount has mismatched UID/GID, `Permission denied` may stem from DAC/ACLs or labeling rather than missing capabilities.

### 4.4. PID Namespaces and Identifying the Exact Process

`/proc/1/status` describes PID 1 **in the PID namespace you are observing**. Under `pid: host` or shared PID namespaces, `/proc/1` may be a different process, **not the container app**. When a container runs an init wrapper, PID 1 is not the application worker either.

One check from Docker Engine:

```bash
docker inspect --format \
  'init_pid_on_host={{.State.Pid}} pid_mode={{.HostConfig.PidMode}}' \
  TEN_CONTAINER_ID
```

`.State.Pid` is the PID observed by the daemon on standard Linux hosts; `.HostConfig.PidMode` reports the PID namespace mode. **Never assume** container PIDs match host PIDs or that `/proc` exposes everything identically across Docker Desktop/rootless setups.

To inspect child workers, use `ps` if available, or scan `/proc/[0-9]*/status` in an authorized environment matching process identity. The lab below intentionally uses `sleep` as PID 1 to eliminate ambiguity.

### 4.5. User Namespace Mappings

When user namespaces apply:

```bash
cat /proc/1/uid_map
cat /proc/1/gid_map
readlink /proc/1/ns/user
```

Mappings show container-to-host UID ranges, yet **no single value fits every daemon**. Expect either identity mapping or subuid/subgid ranges depending on rootful `userns-remap`, rootless daemon, host OS, and namespaces. Never infer from `UID=0` inside the container that the host sees UID 0 with full host rights.

## 5. Linux Capabilities: Non-Root Alone Is Insufficient Evidence

### 5.1. Capabilities Are Granular Kernel Privileges

Common container-relevant Linux capabilities:

| Capability | General Purpose | Risk When Unnecessarily Granted |
| --- | --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind privileged low ports (depends on sysctl/userns) | Unneeded network expansion if app already uses 8080 |
| `CAP_CHOWN` | Change file ownership under suitable conditions | Can alter ownership on writable mounts |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC mode-bit checks | Weakens standard file access controls |
| `CAP_SETUID` / `CAP_SETGID` | Switch UID/GID per kernel semantics | Enables identity transitions |
| `CAP_NET_ADMIN` | Administer broad network settings | Expands network manipulation surface |
| `CAP_SYS_PTRACE` | Certain process tracing/debugging ops | Risk of reading memory/data of other processes |
| `CAP_SYS_ADMIN` | Broad sensitive administration ops | Extremely wide capability; avoid unless mandatory |
| `CAP_SYS_MODULE` | Load/unload kernel modules where permitted | Unsuitable for application containers |
| `CAP_MKNOD` | Create special files/device nodes within limits | Ties to device access risks |
| `CAP_KILL` | Send signals to processes under conditions | Can impact sibling processes if namespaces/perms allow |

No single capability grants unrestricted syscall power; namespaces, seccomp, LSMs, and kernel policies still apply. An HTTP app listening on port 8080 normally **needs no extra capabilities**, making `cap_drop: [ALL]` a strong lab starting point.

### 5.2. Five Capability Sets in `/proc/<pid>/status`

```bash
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/1/status
```

May return hex bitmasks:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
```

**This illustrates post-hardening output, not the default of every Docker container.** Meanings:

- `CapInh` — Inheritable: capabilities eligible for inheritance across `execve` per kernel rules.
- `CapPrm` — Permitted: capabilities the process may raise into its effective set under valid conditions.
- `CapEff` — Effective: capabilities **currently active** for kernel privilege checks.
- `CapBnd` — Bounding: ceiling limiting capabilities acquirable via eligible `execve` paths; narrowing bounding helps block escalation.
- `CapAmb` — Ambient: capabilities preserved across `execve` of unprivileged binaries per kernel mechanics.

`CapEff=0` is a good indicator yet **does not absolutely prove** the process can never gain privileges later or cannot modify host mounts. Inspect `CapPrm`, `CapBnd`, `CapAmb`, `NoNewPrivs`, and filesystem rights. Never guess capability names from hex masks: use `capsh --decode=...` or `getpcaps` on authorized hosts/tool images (**absent by default in Alpine/distroless**).

### 5.3. `cap_drop: [ALL]` and Adding Back Minimal Capabilities

Compose can enforce:

```yaml
services:
  app:
    image: example/app:1.0
    cap_drop:
      - ALL
```

If a feature genuinely needs `CAP_NET_BIND_SERVICE`:

```yaml
services:
  app:
    image: example/app:1.0
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
```

Before granting it, ask: **can the app listen on container port 8080 instead of a privileged port?** Host publishing `-p 443:8080` does not require binding 443 inside the container. Also, on modern Linux setups, `net.ipv4.ip_unprivileged_port_start` can alter low-port rules in the network namespace; never assume port numbers alone dictate capability requirements.

### 5.4. File Capabilities and Setuid Programs Can Affect Future Privileges

On-disk executables can carry setuid bits or file capabilities (xattrs). On `execve`, these can alter credentials/capability sets per kernel rules unless constrained by `NoNewPrivs`, `nosuid` mounts, LSMs, or policy.

Hence **never inspect only `CapEff` of a debug shell**; check the actual business-logic process and verify the app does not rely on unexpected privilege-elevating helpers. Never run setuid exploits or add arbitrary capabilities to “test security” on shared hosts; the lab below inspects only config and harmless filesystem checks.

## 6. `NoNewPrivs`, Seccomp, and LSMs: Verify Privileges Across Multiple Layers

### 6.1. `no-new-privileges`: Blocking Certain Privilege Gains on Exec

Linux supports the `no_new_privs` flag. When active, a process and its descendants cannot gain **new privileges** via `execve` through mechanisms like setuid/setgid or file capabilities. In Compose:

```yaml
services:
  app:
    image: example/app:1.0
    security_opt:
      - "no-new-privileges:true"
```

Inspect from kernel state:

```bash
grep '^NoNewPrivs:' /proc/1/status
```

`NoNewPrivs: 1` confirms the flag is active for that process. If `0`, check runtime config, startup path, and kernel support; never claim Compose enforced it solely because YAML contains `security_opt`.

**Control scope:** `no_new_privs` does not strip already-held capabilities, does not change UID 0 to non-root, does not restrict the Docker socket, and does not make filesystems read-only. Pair it with `cap_drop`, user, seccomp, LSMs, mount policies, and Docker API controls.

### 6.2. Seccomp Controls System Calls, Not Filename Policies

Docker typically loads a default seccomp profile on supported Linux Engines. Kernel seccomp filters limit which syscalls processes can invoke—restricting sensitive operations around namespaces, keyrings, or debugging. On Linux:

```bash
grep -E '^(Seccomp|Seccomp_filters):' /proc/1/status
```

`Seccomp: 2` normally denotes **filter mode**. `Seccomp: 0` indicates no active seccomp filter for that field; `1` denotes strict mode. Some kernels also report `Seccomp_filters` showing the number of attached filters.

Caveats:

- `Seccomp: 2` **does not disclose which exact profile** is enforced or which syscalls are blocked.
- Docker Engine/rootless/kernel/OS combinations vary in default policies.
- `HostConfig.SecurityOpt` may omit the **default profile** applied implicitly by the daemon.
- A syscall failing with `Operation not permitted` may come from missing capabilities, LSMs, or seccomp—never guess the cause from that error string alone.
- **Never** add `seccomp=unconfined` in production just to bypass an error; determine syscall requirements and review profiles first.

To verify critical rules, load a controlled profile, confirm enforcement, and test legitimate/denied behavior in isolation. Never trigger real exploit syscalls or probe the host kernel unnecessarily.

### 6.3. AppArmor/SELinux: Host-Level Complementary Controls

Depending on OS, Docker integrates with AppArmor or SELinux. These MAC layers can deny operations even when UID/GID and capabilities look sufficient.

On some Linux systems:

```bash
cat /proc/1/attr/current
```

Output may show an AppArmor profile like `docker-default (enforce)`, an SELinux context, or another value; the file may be absent or unreadable depending on kernel/LSM/container config. You can also query Docker Engine security options:

```bash
docker info --format '{{json .SecurityOptions}}'
```

This reflects **daemon capability/mode**, not proving all containers share one policy or that a profile enforces every expected rule. Inspecting host mount/process SELinux labels may require host tools and permissions; never grant `--privileged` just to read status if unauthorized.

### 6.4. Read-Only Rootfs, Mount Permissions, and `nosuid`

Compose `read_only: true` mounts the container root filesystem read-only per runtime capability. Still, a **writable** bind/named volume remains writable if UID/GID/ACLs/LSMs permit.

```yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - type: volume
        source: app-data
        target: /var/lib/app
        read_only: false

volumes:
  app-data:
```

Intent: code/rootfs cannot be altered via normal filesystem calls; `/tmp` serves scratch needs; `/var/lib/app` holds persistent state. **Never assume** “read-only rootfs” means the container cannot write anywhere or reach the network. Mount flags like `nosuid`, `noexec`, `nodev` and volume rights depend on host/runtime/mount-type policies; inspect each mount point and write path.

Conversely, if an app needs temp/log writes without provisioned paths, it can crash with `EROFS`, `Permission denied`, or startup errors. Fix by **separating temp/state paths** from code, never by stripping read-only protections.

### 6.5. Network and Device Rights Cannot Be Inferred from UID Alone

A non-root process can still initiate outbound network calls, listen on high ports, open UNIX sockets, or reach internal services. `cap_drop: [ALL]` does not sever networking. Control ingress/egress via network topology, DNS, firewalls, and policies.

Device access depends on `devices`, device cgroups, and capabilities/LSMs. `privileged` containers receive far wider device/kernel access; avoid them unless uniquely justified under separate approval policies.

## 7. User Namespaces, Rootless Docker, and Host Boundaries

### 7.1. Why Does `id -u = 0` Not Identify the Host UID?

A process sees UID 0 **inside its user namespace** yet may map to an unprivileged UID outside the namespace. On a host with user namespace mapping, `/proc/1/uid_map` might look like:

```text
# ILLUSTRATIVE ONLY; actual IDs and ranges depend on host.
         0     100000      65536
```

This means container UID 0 maps to a non-zero host UID per active mapping. Other hosts show identity mapping. **Never copy these illustrative numbers directly to configure userns.**

Inspect inside the container:

```bash
cat /proc/1/uid_map
cat /proc/1/gid_map
readlink /proc/1/ns/user
```

Understanding the security boundary requires knowing **which namespace** the process occupies, whether the daemon is rootful/rootless, and how volumes/devices map.

### 7.2. Rootless Docker Does Not Mean Non-Root App Process

**Rootless Docker** refers to running the Docker daemon and container runtime inside the user namespace of an unprivileged host account. A container running under a rootless daemon can still see UID 0 **inside its own namespace**, or run UID 10001 via `USER`. These are two distinct layers:

- Privileges of the **Docker daemon on the host**.
- Credentials of the **application process inside the container**.

Rootless reduces host daemon/runtime risks, yet does not eliminate the need to restrict mounts, secrets, networking, capabilities, and host-account permissions. A rootless daemon's socket still lets callers manage containers and resources controlled by that host account—never treat it as safely public.

### 7.3. `userns-remap`, Ownership, and Bind Mounts

If a host file is owned by UID 1000 while the container process maps to another UID, bind mounts may raise `Permission denied` even when `USER app` looks valid. Identify:

1. Process UID/GID inside the active namespace.
2. Host/container mapping via `uid_map`/`gid_map`.
3. Owner, group, ACLs, SELinux labels, and mount mode of the **file on the Docker host**.
4. Rootless/`userns-remap` policies and platform idmapped-mount support if used.

Avoid fixing file access via `chmod 777`, `privileged`, or disabling user namespaces. For dev bind mounts, align UID/GID and ownership; for deployments, provision named volume ownership cleanly in reviewed image/init steps.

### 7.4. Shared Namespaces Can Break Isolation Expectations

A container with `network_mode: host`, `pid: host`, or sensitive host mounts no longer holds standard Docker bridge/PID isolation. Live privileges must account for **host namespace exposure**:

| Setting | Watch Out For |
| --- | --- |
| `network_mode: host` | Shares host networking per OS/runtime support; alters ingress/egress boundary vs. bridge |
| `pid: host` / `--pid=host` | Exposes host process namespace; high risk combined with capabilities/debug tools |
| `privileged: true` | Expands capabilities/devices and can weaken multiple sandbox controls |
| `devices:` | Grants specific hardware devices; verify paths, permissions, and device cgroups |
| Bind-mount `/`, `/etc`, `/var/run` | Exposes sensitive host files or sockets |
| Bind-mount Docker socket | Process can drive the Docker daemon via API; risk far exceeds current UID |

Container security practice must always ask: **What do UID and capabilities allow against the resources actually attached to the container and the namespaces it shares?** Never ask only “is it root?”

## 8. Building a Privilege and Evidence Matrix Before Selecting Checks

For an HTTP service listening only on port 8080, define a target verification matrix:

| Requirement | Expected Declaration | Verification Evidence | Safe Negative Test |
| --- | --- | --- | --- |
| Main process non-root | Dockerfile `USER` and Compose `user` | `/proc/1/status` UID/GID | Confirm effective UID is not 0 |
| No extra capabilities | `cap_drop: [ALL]` | `CapEff/CapPrm/CapBnd/CapAmb` | Do not test capability exploits |
| No privilege gain on exec | `no-new-privileges:true` | `NoNewPrivs: 1` | Check flag; do not run setuid exploits |
| Suitable syscall sandbox | Docker default/custom seccomp | Process `Seccomp`, runtime policy | Test only permitted lab syscalls if needed |
| LSM enforcing | Host AppArmor/SELinux policy | `/proc/1/attr/current`, host telemetry | Never disable LSM “to test” |
| Rootfs non-writable | `read_only: true` | `HostConfig.ReadonlyRootfs` | Attempt `touch /app/probe` on lab path |
| Scratch writable | `tmpfs: [/tmp]` | Mount config + write test | Run `touch /tmp/probe` then delete |
| No host source binds | No host source mounts declared | `docker inspect .Mounts` | Inspect mount list |
| No host networking | `network_mode: none` in lab | `HostConfig.NetworkMode` | Never scan the host |
| Not privileged | `privileged: false` | `HostConfig.Privileged=false` | Check config and devices; never run privileged |
| Process cap | `pids_limit: 32` | `HostConfig.PidsLimit`/cgroup | Never fork-bomb; read limit only |
| No Docker socket mount | No `/var/run/docker.sock` | `docker inspect .Mounts` | Inspect paths only; never connect to socket |

**Pass/fail is more than ticking checkboxes:** If a service needs persistent writes and a read-only rootfs breaks it, provision a **properly scoped data volume** instead of declaring victory on broken functionality. If the server needs a database, lab `network_mode: none` **does not fit production**—design a tight network policy permitting only required business flows.

### 8.1. Did the Requested Settings Take Effect?

Distinguish:

1. What did `Dockerfile`/Compose **request**?
2. What did Docker Engine **store** in `HostConfig`?
3. Which UID/GID/capability/security state does the kernel **currently apply** to the process?
4. Did a **harmless behavioral test** confirm permitted/blocked boundaries?
5. Is the evidence tied to **container ID, image digest, config revision, and timestamp**?

If step 3 or 4 disagrees with expectations, mark the check **FAIL or investigate**, even if the Dockerfile looks spotless.

## 9. Lab: Minimal Container Requiring No Internet or Special Host Rights

This lab uses Alpine and `sleep` for an **unambiguous PID 1**, requiring no external security scanners or downloaded scripts. Commands touch only the **lab container**; the base image may pull once from your registry per policy.

### 9.1. Prepare Files

Inside a new lab folder on an authorized host:

```text
effective-rights-lab/
├── Dockerfile
└── compose.yaml
```

POSIX shell setup:

```bash
mkdir effective-rights-lab
cd effective-rights-lab
```

If that folder already exists, choose another name; never overwrite existing files. Create the two sample files below yourself.

### 9.2. Dockerfile: Create User and Set Appropriate Ownership

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app \
    && mkdir -p /app \
    && chown 10001:10001 /app

WORKDIR /app
USER 10001:10001

CMD ["sleep", "3600"]
```

In this lab:

- Alpine includes `sh`, `id`, `grep`, `cat`, and `touch` for inspection; distroless images omit these utilities.
- `USER 10001:10001` is only the image default; we will verify runtime separately.
- `/app` is owned by UID/GID 10001, deliberately creating a directory **that user could write if the filesystem were writable**. That helps our negative test avoid failing merely from a different DAC owner.
- `CMD ["sleep","3600"]` ensures PID 1 is `sleep` inside a standard PID namespace rather than a shell wrapper.
- Contains zero secrets, Docker sockets, network services, or host-modifying steps.

### 9.3. Compose: Apply Runtime Controls

```yaml
name: effective-rights-lab

services:
  locked:
    build:
      context: .
      dockerfile: Dockerfile
    image: local/effective-rights-lab:1.0

    user: "10001:10001"
    command: ["sleep", "3600"]

    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"

    read_only: true
    tmpfs:
      - /tmp

    pids_limit: 32
    network_mode: "none"
```

Security controls:

- `user` enforces the service identity; even if the Dockerfile changed its default user, Compose requests this UID/GID.
- `cap_drop: [ALL]` requests dropping default container capabilities.
- `security_opt` enables `no-new-privileges` to block exec-based privilege escalation.
- `read_only: true` locks the rootfs read-only; `tmpfs: /tmp` provides scratch space.
- `pids_limit` bounds task counts per kernel/cgroup support.
- `network_mode: none` attaches no normal network interfaces since `sleep` needs no communication.
- No `ports`, `devices`, host PID namespace, or host bind mounts.
- `privileged: false` makes intent explicit **without replacing** runtime inspection.

**Never copy this file verbatim to HTTP production:** apps needing databases, networks, or persistent data volumes will break under `network_mode: none` and tmpfs-only storage. Least privilege means **sufficient privilege for business requirements**, not breaking the service.

### 9.4. Build and Start the Lab

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
```

Logs will be empty because `sleep` emits no stdout; that is normal if `ps` shows the container running. If the base image cannot pull, follow approved registry policy rather than swapping in unverified images.

If `no-new-privileges`, `tmpfs`, or `pids_limit` reports unsupported errors, investigate Docker/Compose/OS/rootless support. **Never silently delete a control** and mark the test PASS; record which control failed to enforce.

### 9.5. Retrieve the Service Container ID

```bash
docker compose ps -q locked
```

Substitute the output for `TEN_CONTAINER_ID` in the commands below; never pass literal placeholder strings. Each `up --force-recreate` generates a new container ID, so avoid hardcoding stale IDs.

## 10. Verification Lab: Comparing Docker Inspect Against Kernel Process State

### 10.1. What Does the Image Say About User?

```bash
docker image inspect --format \
  'image_default_user={{.Config.User}} image_id={{.Id}}' \
  local/effective-rights-lab:1.0
```

Expected: `image_default_user=10001:10001`. Yet this is **only the image default**; it does not prove runtime did not override it.

### 10.2. Which Runtime Controls Did Docker Engine Record?

```bash
docker inspect --format \
  'user={{.Config.User}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}} pids={{.HostConfig.PidsLimit}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security_opt={{json .HostConfig.SecurityOpt}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'network_mode={{.HostConfig.NetworkMode}} mounts={{json .Mounts}}' \
  TEN_CONTAINER_ID
```

Expected per config: UID/GID `10001:10001`, `privileged=false`, read-only rootfs, pids limit 32, cap drop ALL, `no-new-privileges`, network mode none, and `/tmp` tmpfs. `.Mounts`/`HostConfig.Tmpfs` report mounts depending on runtime; also verify:

```bash
docker inspect --format \
  'tmpfs={{json .HostConfig.Tmpfs}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  TEN_CONTAINER_ID
```

`HostConfig` shows the **configuration stored by the Engine**, not absolute proof that every OS/kernel layer enforced it as expected; proceed to inspecting `/proc` credentials.

### 10.3. Inspect PID 1, Not Just the `docker exec` Shell

```bash
docker compose exec locked sh -c '
  echo "=== shell credentials ==="
  id
  echo "=== PID 1 credentials and confinement ==="
  grep -E "^(Name|Pid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/1/status
'
```

Because `locked` runs `sleep` as PID 1, `Name: sleep` confirms you are reading the main process. In a normal lab run, PID 1's `Uid` and `Gid` show four `10001` values, `CapEff`/`CapBnd` are expected to be 0 under `drop ALL`, and `NoNewPrivs: 1` confirms enforcement. `Seccomp` may show filter mode on Linux Docker Engines using default seccomp; **never demand one hardcoded Seccomp value across every host**.

Seeing the debug shell's `id` match is helpful, yet **the primary evidence to store is `/proc/1/status` of the main process**. If you later change `CMD` to a wrapper spawning workers, locate and inspect `/proc/<worker_pid>/status` as well.

### 10.4. Check User Namespace, LSM, and Mount Config

```bash
docker compose exec locked sh -c '
  echo "=== UID/GID namespace mappings ==="
  cat /proc/1/uid_map
  cat /proc/1/gid_map
  echo "=== LSM label if supported ==="
  cat /proc/1/attr/current 2>/dev/null || true
'
```

User mapping/LSM output differs across native Linux, Docker Desktop, rootless, `userns-remap`, and AppArmor/SELinux setups. If `/proc/1/attr/current` fails or is unreadable, **never mark that check PASS or FAIL**: record `NOT_OBSERVABLE` and consult authorized host/daemon telemetry.

### 10.5. Harmless Negative Test: Rootfs Non-Writable, Tmpfs Writable

```bash
docker compose exec locked sh -c '
  if touch /app/probe 2>/dev/null; then
    echo "FAIL: /app unexpectedly writable"
    rm -f /app/probe
  else
    echo "PASS: /app is not writable"
  fi

  if touch /tmp/probe; then
    echo "PASS: /tmp is writable"
    rm -f /tmp/probe
  else
    echo "FAIL: /tmp is not writable"
  fi
'
```

In our lab Dockerfile, `/app` belongs to user 10001, so a read-only rootfs blocks file creation even by the normal directory owner. `/tmp` is a dedicated tmpfs allowing temp files under runtime permissions. This test creates only two marker files named `probe` inside the lab container and removes them if created.

If results differ, inspect `HostConfig.ReadonlyRootfs`, mounts, uid/gid, and stderr (stderr was suppressed on the `/app` write to print clean PASS/FAIL lines). Never rush to grant root or `privileged` to “fix” it.

### 10.6. Why Not Conclude All Privileges from One Negative Test?

`touch /app/probe` failing can result from read-only rootfs, permissions, ACLs, LSMs, or mount flags. Our lab gave `/app` owner 10001 to eliminate one confounding variable, yet other hosts may enforce extra policies. Attributing the **exact control** requires combining config, kernel/mount state, and live behavior.

Similarly, `CapEff=0` does not mean the app cannot read mis-mounted secrets; `network_mode: none` fits only offline labs and proves nothing about production networking; `NoNewPrivs=1` does not prove seccomp is active. **Each security requirement needs its own evidence.**

### 10.7. Safe Cleanup of the Lab Container

After recording outputs:

```bash
docker compose down
```

Run from the **exact lab project folder**. This stops/removes the project's container and network; this lab uses no named volumes. Never run `docker system prune`/`docker volume prune` or `down -v` just to clean up an exercise. Before removing local images, confirm no other container still references them.

## 11. Runtime Overrides and Helper Processes: Dockerfile Is Not Immutable Privilege

### 11.1. Proving `USER` Is a Default, Not an Enforcement Boundary

In our lab, both Dockerfile and Compose specify user 10001. Anyone **with sufficient Docker API privileges** can still start a new exec process with another identity. Example **on the lab container only**:

```bash
# Default user context of an exec process.
docker compose exec locked id

# Credentials of the actual running PID 1.
docker compose exec locked \
  sh -c 'grep -E "^(Name|Uid|Gid|CapEff|CapBnd|NoNewPrivs):" /proc/1/status'

# Illustrating an authorized operator's capability:
# New exec process has UID 0, WITHOUT altering PID 1's credentials.
docker compose exec --user 0 locked id
```

That final command is not advice to use root when debugging production; it illustrates the **Docker API privilege surface**. `sleep` PID 1 keeps UID 10001, while a separate exec process inside the exact same container runs as UID 0. Root inside a namespace still faces capability drops/userns/LSM/mount restrictions, yet API-level identity overrides must be governed.

**Conclusion:** `docker exec id` returning 10001 in a debug shell does not prove every process in the service runs non-root. Inspect `/proc/<actual_PID>/status` of the business-serving process; if an image uses a supervisor, inventory all workers/helpers to check.

### 11.2. Startup as Root Then Dropping Privileges: Inspect the Whole Lifecycle

Some entrypoints start as UID 0 during initialization to create directories/`chown` volumes, then use `gosu`, `su-exec`, or `setpriv` to run the non-root app. Conversely, a worker or helper with a setuid bit/file capability can elevate credentials upon execution.

Ask:

- Is PID 1 the app, an init, or a shell wrapper?
- During startup, does any phase run as root, and which filesystems does it touch?
- Did the main runtime app **actually** drop privileges?
- Do child workers share the exact same effective/fs UID/GID and `CapEff/CapBnd`?
- Do supplementary groups or writable host mounts grant unexpected access?
- Do any setuid helpers/file capabilities even belong in the runtime image?

If one-time volume ownership setup is needed, prefer doing it in build/provisioning or an approved init step, then running the app under a low UID. Never leave an HTTP process holding root/capabilities solely because startup creates one data directory.

### 11.3. `docker exec`, `docker run`, and `docker compose run` Spawn Separate Processes

| Tool | Created Entity | Evidence Limitation |
| --- | --- | --- |
| `docker exec ... id` | New process inside existing container | Does not describe credentials of pre-existing workers |
| `docker exec --user 0 ... id` | New exec process as UID 0 if runtime permits | Does not change PID 1's UID |
| `docker run --user ... IMAGE` | Brand-new container with chosen runtime user | Does not represent already-deployed Compose containers |
| `docker compose run --user ... SERVICE` | One-off container from service config with override | May differ in port bindings/lifecycle from `compose up` |
| `cat /proc/1/status` | Metadata of PID 1 in observed namespace | Does not prove credentials of all workers |
| `cat /proc/<pid>/status` | Metadata of target process | Point-in-time snapshot; does not replace behavioral tests |

Never write in a report “image is non-root so production workload is non-root” without checking the **exact container ID, PID, and timestamp**. Processes can transition UIDs across lifecycle phases; audit at meaningful steady-state points.

## 12. Turning Manual Verification into CI/CD Security Assurance

### 12.1. Different Gates Address Different Risks

| Gate | Evidence | Does Not Prove Alone |
| --- | --- | --- |
| Dockerfile/image review | `USER`, file ownership, base image scan, no secrets | Runtime overrides, capabilities, host mounts |
| Compose/config review | `user`, `cap_drop`, `security_opt`, `read_only`, network | Whether the kernel enforces them on processes |
| Container inspect | `Config.User`, `HostConfig`, mounts, devices, namespaces | Live credentials of every process |
| Kernel process check | UID/GID, `CapEff/CapBnd`, NNP, seccomp, userns mapping | All file-access/LSM rules and business permissions |
| Behavioral verification | Allow/deny tests, startup and healthchecks | Absence of app/kernel vulnerabilities |
| Ongoing monitoring | Runtime changes, privileged/host-mount drift, audit events | Replaces root-cause investigation |

Security assurance pipelines must link **requirement → configuration → kernel evidence → behavioral test → gate decision**. Passing Dockerfile linting is just one early step.

### 12.2. Sample Results Matrix

The rows below are **hypothetical results** illustrating a report format, not captured live output:

| Control | Requirement | Required Evidence | Example Status |
| --- | --- | --- | --- |
| USER | App non-root | `/proc/<app_pid>/status` Uid/Gid 10001 | PASS |
| CAPS | Zero capabilities | `CapEff=0`, `CapBnd=0` + `CapDrop=ALL` | PASS |
| NNP | No exec privilege gain | `NoNewPrivs: 1` | PASS |
| SECCOMP | Filter mode per policy | `Seccomp: 2` and vetted profile | Conditional PASS |
| LSM | Expected profile enforcing | LSM label and host policy evidence | `NOT_OBSERVABLE` if unreadable |
| ROOTFS | Read-only rootfs | HostConfig + `touch /app/probe` fails | PASS |
| TMPFS | Scratch writable | Tmpfs config + `touch /tmp/probe` succeeds | PASS |
| MOUNTS | No sensitive host mounts | `.Mounts` verified against allowlist | PASS |
| PRIVILEGED | No privileged/arbitrary devices | HostConfig + policy review | PASS |
| AVAILABILITY | App still serves | Startup/health/functional smoke test | PASS |

When a control cannot be observed, record `NOT_OBSERVABLE`, `NOT_APPLICABLE`, or `NEEDS_REVIEW` **with explanation**—never mark it PASS automatically. Equally, a container locked down so tightly it breaks business functionality fails deployment acceptance.

### 12.3. Metadata Making Evidence Reproducible

Record at minimum:

- Source commit, Dockerfile/Compose revision, and image registry digest.
- Docker Engine/Compose versions, host/kernel, rootless/userns/LSM details where relevant.
- Docker context, project/service/container ID, exact process PID, timestamp with timezone.
- Image `Config.User` and container `HostConfig` for user, caps, privileged, security options, namespaces, and mounts.
- Kernel fields `Uid`, `Gid`, `Groups`, `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp`.
- Positive/negative test outputs and logs **with sensitive data redacted**.
- Exceptions/skips, reviewer, remediation actions, and next verification date.

Container IDs change on recreate and image tags are mutable; never rely on an undated `id` screenshot lacking instance identity.

### 12.4. Release Gate Workflow

```mermaid
flowchart TD
    Build["Source commit / build image"] --> Static["Review Dockerfile + scan"]
    Static --> Config["Review Compose/runtime config"]
    Config --> Start["Run isolated test container"]
    Start --> Proc["Inspect actual PID credentials\ncaps, NNP, seccomp, userns"]
    Proc --> Test["Functional positive tests\n+ harmless negative tests"]
    Test --> Gate{"Controls + app behavior PASS?"}
    Gate -->|No| Fix["Fix and retest"]
    Fix --> Config
    Gate -->|Yes| Evidence["Store evidence + exceptions"]
    Evidence --> Deploy["Controlled rollout"]
    Deploy --> Monitor["Audit/monitor runtime drift"]
```

Production needs policies governing **override power**: who controls the Docker API, which Compose configs are approved, and hard bans on `privileged`, host PID/network, the Docker socket, `CAP_SYS_ADMIN`, and sensitive bind mounts. Never assume an image lint PASS stops a host-privileged user from launching a container with different flags.

### 12.5. Detecting Post-Deployment Drift

A container passing in staging can diverge in production due to Compose overrides, image versions, userns/rootless modes, LSM policies, mounts, or entrypoint helpers. An operator debugging live can also spawn exec processes with different UIDs.

Signals to audit:

- New containers running `Config.User=0` despite non-root policy.
- `HostConfig.Privileged=true` or `CapAdd` containing sensitive capabilities.
- Host-sensitive mounts or `/var/run/docker.sock` appearing.
- `SecurityOpt` dropped or seccomp/LSM disabled outside policy.
- Rootfs switched from read-only to writable.
- Container running host network/PID mode outside approved exceptions.
- Image digest diverging from the approved release.
- App worker showing different `CapEff`/UID from baseline.

Combine Docker events/audit records with periodic checks on newly spawned container instances; **stale snapshots do not cover new containers**. Where admission/policy engines exist, reject dangerous configurations before containers are created.

### 12.6. Scoped Exceptions for Specialized Privileges

If an agent or network appliance genuinely needs a capability/device, document: owner, business rationale, exact privilege, duration, host/network scope, compensating controls, and review date. Never default to `privileged: true` upon hitting `Operation not permitted`.

## 13. Operational Scenarios and Evidence-Based Conclusions

### 13.1. Non-Root Dockerfile Yet Compose Requests UID 0

```yaml
services:
  api:
    image: example/api:1.0
    user: "0:0"
```

**Conclusion:** Runtime overrides the image default. Inspect `docker inspect .Config.User` and `/proc/<app_pid>/status`, investigate who/what requested UID 0, and fix the runtime policy or app to run non-root. The image here is a placeholder.

### 13.2. Non-Root Yet Able to Write Sensitive Host Files

App UID 10001 holds a supplementary group granting write access to bind-mounted `/srv/shared`. **Conclusion:** DAC/ACL/group and mount permissions allow unexpected writes. Check `Groups`, host ownership/ACLs, and `.Mounts`; narrow the bind source/rights. Never treat non-root as sufficient security proof alone.

### 13.3. `CapEff=0` Yet Container Mounts Docker Socket

The container holds zero effective capabilities yet mounts `/var/run/docker.sock` with permission to connect to the Docker daemon. **Conclusion:** Docker API access creates high resource-management risk independent of `CapEff`. Remove unneeded sockets, enforce daemon permissions, and use low-privilege APIs/collectors.

### 13.4. App Cannot Bind Port 80

A non-root app gets permission denied listening on container port 80 under low-port restrictions. **Conclusion:** Before adding `NET_BIND_SERVICE`, prefer container port 8080 with host mapping 80→8080; inspect `net.ipv4.ip_unprivileged_port_start`, current caps, and policy. Never add `NET_ADMIN`/`privileged` over a single port error.

### 13.5. Read-Only Rootfs Breaks the App

The app writes caches to `/app/cache` and hits `EROFS`. **Conclusion:** Separate scratch space to tmpfs or a suitable volume; grant the minimal write path instead of dropping read-only rootfs. Re-verify startup/health and persistence.

### 13.6. `Seccomp: 2` Yet a Syscall Returns EPERM

**Conclusion:** Seccomp filter mode is active, yet `EPERM` may come from capabilities, LSMs, DAC, or seccomp. Identify the exact syscall and approved profile; never disable seccomp or use privileged mode to mask the error.

### 13.7. UID 0 Inside a Rootless Daemon Container

**Conclusion:** `uid_map` and daemon mode govern how UID 0 maps to the host; it does not equate to host root. Still apply least privilege for the app, mounts, and protecting the rootless socket.

### 13.8. `docker exec id` Is Non-Root Yet a Helper Process Runs as Another UID

**Conclusion:** Debug shells do not represent helpers; find the helper's PID and read `/proc/<pid>/status`, inspecting startup and identity transitions.

### 13.9. Dockerfile Scan Passes Yet Compose Sets `privileged`

**Conclusion:** Static image scans do not verify runtime posture. `HostConfig.Privileged`/`Mounts`/caps policy can FAIL even with a spotless Dockerfile; enforce admission review and release audits.

### 13.10. Two Containers Share `USER 10001` Yet Hold Different Privileges

Container A runs `cap_drop ALL`/read-only rootfs/no host mounts; Container B runs `CAP_SYS_ADMIN` with a writable host bind mount. **Conclusion:** Same UID **does not mean equal effective privileges**. Compare `CapEff/CapBnd`, mounts, userns, LSM/seccomp, networking, and live behavior.

## 14. Troubleshooting: Finding Which Control Blocked Which Action

### 14.1. Symptom, Hypothesis, and Evidence Table

| Symptom | Plausible Hypothesis | Proper Verification |
| --- | --- | --- |
| Dockerfile has `USER app` yet `Uid: 0 ...` | Compose/CLI `user` override, entrypoint switched UID, checked wrong PID | `docker inspect .Config.User`, `/proc/<app_pid>/status`, process tree |
| `docker exec id` non-root, HTTP worker still privileged | Exec shell differs from worker; worker holds different creds | Read status of **worker PID**; check `CapEff`/`Groups` |
| `CapEff=0` yet process modifies host files | Writable bind mount and DAC/ACLs allow writes without capabilities | `.Mounts`, UID/GID/Groups, ACLs, behavioral test |
| `NoNewPrivs: 0` despite Compose declaring NNP | Security opt unapplied, stale container, unsupported version/runtime | `docker compose config`, HostConfig, proper recreate, `/proc/PID/status` |
| `Seccomp: 0` | Runtime omitted filter, policy opt-out, or platform difference | Daemon security options, container config, host/kernel support |
| `Seccomp: 2` yet an operation is blocked | Seccomp, capabilities, DAC, or LSM | Identify syscall/action, profile, audit logs; avoid disabling filter |
| `/proc/1/attr/current` missing | Different host/LSM/procfs or lacks read permission | Record `NOT_OBSERVABLE`; check host LSM via authorized tools |
| `/app` non-writable despite user owning it | Read-only rootfs, LSM, permissions, or mount flags | `ReadonlyRootfs`, mount mode, `ls -ld`, lab path test |
| `/tmp` non-writable after enabling RO rootfs | Missing tmpfs or bad permissions/mode/size | `HostConfig.Tmpfs`, `Mounts`, UID/GID, error stderr |
| `Permission denied` on named volume | Host/container UID/GID mismatch, ACL, SELinux, RO mount | `uid_map/gid_map`, owner/mode/LSM label, mount RW |
| App binds 8080 cleanly, fails on 80 | Low-port permission or syscall policy | `CapEff`, `net.ipv4.ip_unprivileged_port_start`, bind requirements |
| `CAP_NET_ADMIN` granted yet network op still fails | Seccomp/LSM, userns, or network mode still restricts | Process caps + daemon policy + exact namespace |
| Rootless container modifies host user's files | Bind mounts fall inside the daemon user's host rights | Inspect host user, path permissions, daemon socket policy |
| Container unexpectedly `privileged: true` | Compose override, operator flags, missing admission gate | `HostConfig.Privileged`, config sources, change records |
| `docker image inspect .Config.User` differs from container `.Config.User` | Runtime override | Compare image ID, container ID, merged Compose config |
| New container fails where staging passed | Different LSM, rootless/userns, mounts, digest, or Compose settings | Compare runtime evidence, host traits, policy exceptions |
| `docker compose config` passes yet app fails startup | Valid YAML, app lacks needed permissions/paths/network | Logs, `State.ExitCode`, positive smoke test, negative test |
| App needs zero caps yet `CapBnd` keeps bits | Missing `drop ALL` or different bounding set | Process `CapBnd` + `HostConfig.CapDrop`, policy review |
| Helper runs as UID 0 despite PID 1 UID 10001 | Setuid/helper/supervisor, process privilege transitions | Inventory PIDs, status per PID, startup policy |
| Rootfs RO yet app writes `/data` | Writable volume mounted per policy | `.Mounts` RW and target; verify data intent |
| No Docker socket in image yet present at runtime | Runtime bind mount injected socket | `docker inspect .Mounts`, security admission policy |

Never blame a single control for `EPERM` from a lone log line: the same operation can be blocked by DAC, capability checks, seccomp, AppArmor, SELinux, mount flags, or namespace restrictions. Fix by identifying the **business need** and the **exact blocking control**, relaxing only what is required with review and re-testing.

### 14.2. Runbook When an App Fails After Hardening

**Step 1 — Verify the right Docker daemon/project/container.**

```bash
docker context ls
docker compose version
docker compose config
docker compose ps --all
```

If the service already exited, `docker compose exec` will not work. Read logs, exit code, and HostConfig **before** recreating; never edit unrelated files or enable privileged “to test quickly.”

**Step 2 — Read application errors and status.**

```bash
docker compose logs --tail=100 locked

docker compose ps --all
```

This uses lab service `locked`. For real workloads, substitute the actual service and inspect log timelines; never mistake empty logs for a healthy app (`sleep` emits no logs).

**Step 3 — Compare declarations against live config.**

```bash
docker compose config

docker inspect --format \
  'user={{.Config.User}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security_opt={{json .HostConfig.SecurityOpt}}' \
  TEN_CONTAINER_ID
```

If Compose config changed without recreating the container, status/HostConfig still reflect the old config. **Never confuse `docker compose restart` with applying new config.** Recreate via `up -d` once impact is understood.

**Step 4 — Check whether the process is running.** If running, inspect `/proc/<pid>/status` on the real process, not just an exec shell. If the app needs file writes, determine whether the path sits in image rootfs, tmpfs, a named volume, or a bind mount. If it needs networking, check `network_mode` and target endpoints.

**Step 5 — Adjust one control at a time with justification.** Needs scratch space: add a scoped tmpfs. Needs a database: attach an authorized network instead of `network_mode: none`. Needs port 80: prefer binding 8080 and publishing on the host. Needs persistent state: mount an appropriately owned volume. **Never** fix issues by turning off seccomp, LSMs, NNP, read-only rootfs, and capabilities simultaneously.

**Step 6 — Re-test both security and functionality.** Record both parts: negative tests for paths/actions that must be blocked, and positive tests for required business behavior. Re-inspect process credentials after startup and once real workers spawn.

### 14.3. Do Not “Fix” Operational Errors with High-Risk Changes

Never:

- Enable `privileged: true` to clear an uninvestigated permission error.
- Set `--security-opt seccomp=unconfined` or disable LSMs without policy analysis/approval.
- Mount `/var/run/docker.sock` just to read one metric without a least-privilege mechanism.
- Bind-mount host `/`, `/etc`, `/proc`, or home directories “for easy debugging.”
- Run `docker exec --user 0` in production as a routine habit.
- Run `chmod -R 777` or broad `chown` across critical data volumes.
- Add longer capability lists than the app genuinely needs.
- Ignore userns/rootless mappings when fixing host file permissions.
- Paste `.Config.Env`, process `cmdline`, or secret files into public tickets.
- Claim `CapEff=0` alone certifies a container safe against all attacks.

## 15. Exercises, Self-Check Questions, and Security Assurance Checklist

### 15.1. Exercise 1 — Classifying Evidence

Given four hypothetical outputs:

```text
Dockerfile:        USER 10001:10001
docker inspect:    Config.User=0:0
/proc/1/status:    Uid: 0 0 0 0
docker exec id:    uid=10001 gid=10001
```

**Questions:** What could cause `docker exec id` to differ from PID 1? Which line proves the **current** runtime user of the main process? Is the security status PASS or FAIL if policy requires non-root PID 1?

### 15.2. Exercise 2 — Selecting Minimal Capabilities

An app only serves HTTP on container port 8080, uses no raw sockets, and manages no host networking. Compose currently grants `NET_ADMIN` and `SYS_ADMIN`.

**Task:** Propose `cap_drop: [ALL]`, test a positive HTTP request, and inspect `CapEff`/`CapBnd`. Why drop unneeded rights instead of assuming `USER 10001` makes them harmless?

### 15.3. Exercise 3 — Read-Only Rootfs with a Writable Data Volume

An app saves uploads to `/var/lib/app` and temp caches to `/tmp`. Runtime needs zero source modifications.

**Task:** Design `read_only: true` + `tmpfs: [/tmp]` + a named volume at `/var/lib/app`. Define positive tests for the two allowed paths and a negative test at `/app`; explain why “read-only rootfs” does not mean zero writes anywhere in the container.

### 15.4. Exercise 4 — Are Seccomp/LSM Actually Enforced?

A process shows `NoNewPrivs: 1` and `Seccomp: 2`; `/proc/1/attr/current` returns `Permission denied`. The Docker daemon runs a different kernel/rootless mode from staging.

**Task:** Report which controls are observed, which are `NOT_OBSERVABLE`, and what extra evidence to collect. Why can't you infer from a `Seccomp` number alone that all sensitive syscalls are blocked?

### 15.5. Exercise 5 — Docker Socket Breaking Non-Root Assumptions

A container runs UID 10001 with `CapEff=0`, yet group membership lets it open a Docker socket bind-mounted at `/var/run/docker.sock`.

**Task:** Assess risk scope via the Docker API without exploiting the socket. Explain how to restrict daemon control, remove the mount, and supply telemetry via a lower-privilege collector/API.

### 15.6. Exercise 6 — Rootless and User Namespaces

A process reports `id -u=0` inside the container; `uid_map` maps container UIDs to an unprivileged host UID.

**Task:** Why do these two observations not contradict each other? What additional checks on mounts, capabilities, host account/socket, and kernel/LSM are needed to determine true risk?

### 15.7. Exercise 7 — Runtime Overrides Invalidating Image Review

A security scan confirms the Dockerfile has `USER app`. Deployment is created with `user: "0:0"` and `privileged: true` via an unreviewed Compose override.

**Task:** Identify which controls FAIL, which fields to inspect, how to inspect `/proc/PID/status`, and how to build a gate blocking dangerous overrides before rollout.

### 15.8. Exercise 8 — Debug Commands Misrepresenting App Processes

A container runs a supervisor as PID 1 and four worker PIDs. `docker exec id` prints UID 10001, yet a worker writes an unexpected sensitive file.

**Task:** Explain how to inventory processes, inspect `/proc/<worker_pid>/status`, supplementary groups, fsuid, `CapEff`, and bind mounts—avoiding false conclusions from a debug shell.

### 15.9. Self-Check Questions

1. Why does Dockerfile `USER app` **not** prove PID 1 always runs non-root?
2. How does `docker image inspect .Config.User` differ from `docker inspect .Config.User` in target object?
3. Which Compose field overrides the image user at container creation?
4. Why is `docker exec id` insufficient to prove an HTTP worker's credentials?
5. In what order are the four values on `Uid:` in `/proc/<pid>/status` listed?
6. In which situations can effective UID and filesystem UID differ?
7. How can `Groups:` and filesystem ACLs let a non-root process write host files?
8. How do `CapEff`, `CapPrm`, `CapBnd`, `CapInh`, and `CapAmb` differ?
9. Why is `CapEff=0` insufficient to conclude a process cannot gain privileges later or access sensitive resources?
10. What roles do `cap_drop: [ALL]` and `cap_add: [NET_BIND_SERVICE]` serve?
11. Does an app listening on port 8080 normally need `CAP_NET_BIND_SERVICE`?
12. What does `NoNewPrivs: 1` restrict, and which controls does it not replace?
13. What does `Seccomp: 2` tell you, and what does it fail to tell you?
14. Which control layer can `/proc/<pid>/attr/current` help observe?
15. Why can `EPERM` originate from DAC, capabilities, seccomp, or LSMs?
16. How does service-level `read_only: true` differ from `volumes[].read_only` at the mount layer?
17. Why can a read-only rootfs container still write to tmpfs or named volumes?
18. Which aspect of user namespaces does `/proc/1/uid_map` clarify?
19. Does Rootless Docker force every application process inside containers to be non-root?
20. Why can bind-mounting the Docker socket into a non-root container remain dangerous?
21. Which isolation boundaries do `network_mode: host` and `pid: host` alter?
22. How do you verify `privileged` is actually off on a live container?
23. Why can two containers with identical user IDs hold very different host impact?
24. Why must both **negative tests** and **positive application smoke tests** be run?
25. When a container is recreated, do the old container ID and evidence snapshot still represent the new instance?
26. When a control cannot be observed, should you mark `PASS` or `NOT_OBSERVABLE`?
27. Which privileges generally require enforcement at the Docker daemon/admission layer rather than Dockerfile alone?
28. Which metadata must be recorded to make a privilege verification reproducible?
29. Why separate volume initialization privileges from the app's HTTP-serving privileges?
30. Why can security hardening never rely solely on a static checklist?

### 15.10. Pre-Acceptance Checklist for Container Runtime Privileges

**Identity and Configuration**

- [ ] Exact Docker context/daemon, project/service, and container ID identified.
- [ ] Recorded image source digest, Dockerfile/Compose revision, timestamp, and host environment.
- [ ] Checked image `Config.User` **and** container `Config.User` after runtime overrides.
- [ ] Checked `HostConfig.Privileged`, `CapAdd`, `CapDrop`, `SecurityOpt`, `ReadonlyRootfs`, and `PidsLimit`.
- [ ] Reviewed network/PID/user namespace modes and userns/rootless mapping.
- [ ] Audited mounts/devices: no Docker socket, host-sensitive paths, or unapproved devices.
- [ ] Policies in place preventing unauthorized operator/CI/orchestrator overrides.

**Processes and Kernel Enforcement**

- [ ] Verified whether PID 1 is actually the app; inventoried workers/helpers if present.
- [ ] Read `Uid/Gid/Groups` on the **exact target PID**, not only `docker exec id`.
- [ ] Cross-checked effective/fs UID/GID against mount file ownership/ACLs.
- [ ] Read `CapEff/CapPrm/CapBnd/CapInh/CapAmb` and verified against capability allowlist.
- [ ] Verified `NoNewPrivs`, seccomp, and LSM within observability bounds.
- [ ] Never automatically marked a control PASS solely from a config field existing.
- [ ] Checked worker/child processes and privilege transitions for special business needs.

**Permitted and Denied Behavior**

- [ ] Positive test: process starts, handles requests/tasks, and accesses permitted paths.
- [ ] Safe negative test: unneeded source/rootfs write paths are blocked.
- [ ] Scratch/state writes go strictly to tmpfs/data volumes, never rootfs.
- [ ] Network access restricted strictly to needed endpoints/ports.
- [ ] Never elevated privileges via `privileged`/capabilities/host mounts to mask unanalyzed errors.
- [ ] Inspected health/logs, exit codes, and errors after applying hardening.

**Long-Term Governance**

- [ ] Pass/fail results and exceptions backed by evidence, owner, timestamp, and retention.
- [ ] CI/admission policies block high-privilege configurations outside approved allowlists.
- [ ] Auditing and drift detection active when images/configs/hosts/runtimes change.
- [ ] Logs/inspect outputs redacted to omit secrets or user data.
- [ ] Rollback and re-verification procedures defined for every security context change.
- [ ] Docker API and socket permissions governed separately under least privilege.

### 15.11. Concise Conclusion Rules

| Claim | Required Evidence |
| --- | --- |
| “Image defaults to non-root” | Dockerfile and image `Config.User` |
| “Container is configured non-root” | Container `Config.User`/Compose config |
| “App process actually runs non-root” | `/proc/<app_pid>/status` UID/GID at steady state |
| “Process currently holds zero capabilities” | `CapEff`, `CapPrm`, and related sets |
| “Cannot easily gain capabilities via exec” | `CapBnd`/`NoNewPrivs` + actual policy |
| “Container cannot alter source/rootfs” | Mount/read-only settings + negative test |
| “No unintended host admin channel” | Mount/device/socket/network review |
| “Secure enough to deploy” | All relevant controls **and** app meets business/SLO goals |

**Key Takeaway:** A Dockerfile expresses the **image's intended default privileges**, not **actual live process privileges**. Evaluating container security requires combining `docker inspect`, `/proc/<pid>/status`, Linux capabilities, `NoNewPrivs`, seccomp, LSMs, user namespaces, mounts, and behavioral tests. Above all, inspect **the exact business-serving process, exact container instance, and exact point in time**, confirming both allowed functionality and denied boundaries. Only then does least-privilege configuration carry clear evidence for review, rollout, and ongoing drift monitoring.
