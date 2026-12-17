# Root Users Inside Containers vs. on the Host

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building container security thinking across image design, build, vulnerability scanning, SBOM, registry protection, Linux privilege restriction, secrets, Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Linux Privileges.  
> **Core Question:** When a process shows `uid=0(root)` inside a container, what permissions does it hold with respect to the container, the host, and the Kubernetes cluster? Where must permissions be constrained to reduce damage if the application is exploited?

## 1. Scenario: Is Root Inside Equal to Root on the Host?

A team deploys a payment-processing API in a container. The application runs smoothly, yet upon inspection:

```bash
id
# Example output:
# uid=0(root) gid=0(root) groups=0(root)
```

One team member claims: "The app is running as root of the entire server and can read all data." Another argues: "Containers are completely isolated; root inside a container isn't dangerous at all."

**Both claims are overly absolute.** You need to know more:

- Does the container use a **user namespace** to map UID/GID to different IDs on the host?
- Which **Linux capabilities** has the runtime dropped? Is `--privileged` enabled or are special permissions granted?
- Does the container attach **hostPath/bind mounts**, devices, or a **container runtime control socket**?
- What resources can the process see through **mount, PID, and network namespaces**?
- Are **Seccomp, AppArmor/SELinux, no-new-privileges**, and other policies in effect?
- Are the kernel, runtime, and host patched?
- Does the application hold **secrets, service account tokens, cloud identities**, or DB permissions that an attacker could abuse?

In essence: **root** is only one part of the Linux permission model. Effective permissions are the combined result of **identity, user namespaces, capabilities, shared resources, and enforced security policies**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish UID 0 in a container, UID 0 on the host, root inside a user namespace, and container daemon privileges.
2. Explain why root inside a container is generally **more restricted than full root on the host**, yet still remains a risk requiring management.
3. Read `id`, `/proc/self/uid_map`, `/proc/self/status`, and understand capability/namespace meanings.
4. Identify conditions that weaken boundaries: privileged containers, powerful capabilities, hostPath, host namespaces, runtime sockets, and kernel/runtime vulnerabilities.
5. Differentiate Dockerfile `USER`, Docker `--user`, Kubernetes `runAsUser` and `runAsNonRoot`, as well as rootless and user namespace remapping.
6. Read, adjust, and test Pod configurations that run non-root, drop capabilities, block privilege escalation, and restrict write access.
7. Analyze the impact of an application RCE incident on the container, host, or Kubernetes API based on actual evidence.

## 2. How Is Root Defined in Linux?

In Linux, the **root** account is typically associated with **User ID (UID) 0**. Permission checks may rely on UID, GID, file permissions, capabilities, and related policies.

Traditionally, root is the administrative account with broad power to alter the system. On modern Linux, however, it is important to distinguish:

| Concept | Role | Why Distinguish It? |
|---|---|---|
| **UID/GID** | User/group identity of a process | UID 0 is root within the current user namespace context |
| **Real / effective / filesystem UID** | Identity values participating in different checks | `id -u` alone does not show all credentials |
| **Linux capabilities** | Special privileges split into discrete capabilities | UID 0 can be restricted from performing privileged operations |
| **User namespace** | Scope of UID/GID mapping and related privileges | UID 0 inside may correspond to a different UID in the parent namespace |
| **Mount namespace** | Filesystem/mount tree visible to the process | Not seeing or not mounting host data limits access paths |
| **Seccomp** | Filters system calls the process is allowed to invoke | Limits part of the kernel attack surface |
| **AppArmor/SELinux** | Mandatory Access Control | Enforces additional policies even against processes with UID 0 |
| **No new privileges** | Restricts privilege gain paths via `execve` | Reduces risk from setuid programs/file capabilities |
| **Kernel, runtime, host config** | Shared foundation enforcing boundaries | Bugs or misconfigurations can weaken isolation |

### 2.1. UID 0 Does Not Mean Having Every Capability

The Linux kernel defines a set of **capabilities** representing special privileges, for example:

- `CAP_CHOWN`: change file ownership within applicable permission scope.
- `CAP_DAC_OVERRIDE`: bypass certain file permission checks depending on context.
- `CAP_NET_BIND_SERVICE`: allow binding privileged ports when required by the mechanism.
- `CAP_NET_ADMIN`: alter various network configurations managed by the corresponding namespace.
- `CAP_SYS_ADMIN`: broad-scoped capability requiring particular caution.
- `CAP_SYS_PTRACE`: allow certain process tracing operations under kernel conditions.
- `CAP_SYS_MODULE`: manipulate kernel modules, typically an extremely sensitive host privilege.

Container runtimes usually **do not grant every capability** to a container even when the process runs as UID 0. Exact privilege levels depend on the runtime, configuration, kernel, and policies.

### 2.2. Why Should UID 0 Still Be Reduced?

An exploited program can operate using **the permission set and resources granted to that process**. If running as UID 0, the program may be able to:

- Read/write more files in the container filesystem than the application actually needs.
- Modify ownership and permissions within allowed scope.
- Use un-dropped capabilities, expanding privileged operations.
- Corrupt data in writable volumes or access mounted host paths if mapping/permissions allow.
- Leverage kernel/runtime bugs if exploitation conditions align.

On the other hand, even a **non-root** process can read credentials granted to it, send DB queries, or call APIs. Running non-root **reduces one category of risk**; application security and target-service permissions must still be managed separately.

## 3. Kernel, Container, and Host: Which Layers Are Actually Separated?

A standard Linux container is a group of processes sharing the **host's Linux kernel**; it does not boot a separate kernel like a VM. The kernel applies namespaces, cgroups, and policies to create corresponding views/limits for processes.

```mermaid
flowchart TB
    subgraph HOST["Linux Node / VM worker node"]
        K["One shared Linux kernel"]
        D["Container runtime + kubelet/engine"]
        subgraph A["Container A"]
            A1["App UID 0 or another UID"]
            A2["Filesystem + namespace + policy"]
            A1 --> A2
        end
        subgraph B["Container B"]
            B1["App + separate filesystem"]
        end
        A2 -->|"system calls"| K
        B1 -->|"system calls"| K
        D --> K
    end
```

Isolation prevents container A from seeing all processes/files/networks of B or the host by default. However:

- **Namespaces** restrict the view of certain resources; they do not replace authorization checks across all services.
- **cgroups** track and limit resource usage; they are not a boundary against all kernel exploits.
- **The container runtime** remains a highly trusted component for creating and operating containers.
- **Kernel/runtime vulnerabilities** or overly broad granted permissions can create boundary-escape opportunities.
- Intentionally shared resources, such as volumes/hostPath/sockets/networks, establish real communication paths.

**Host** here refers to the Linux environment directly running the container. If a Kubernetes node is a VM, the "container's host kernel" is **the Linux kernel of that VM node**, not necessarily the underlying physical machine's kernel.

## 4. Three Completely Different UID 0 Scenarios

### 4.1. Case A — UID 0 Inside Container, No User Namespace Remapping

When a container does not use a separate user namespace, the process's UID 0 typically corresponds to UID 0 in the host's **initial user namespace** in terms of identity.

This **does not automatically turn the container into full host root**, because it may still be constrained by:

- Namespaces separating processes, network, and mounts.
- A reduced capability set.
- Seccomp and AppArmor/SELinux.
- Device configurations, mounts, and read-only filesystems.
- Daemon controls, runtime policies, and OS restrictions.

However, **UID 0 sharing the identity of the initial namespace** is a risk that must be examined, especially when:

- Attaching host paths into the container where owner/permission rules allow access.
- Granting additional powerful capabilities.
- Opening host namespaces or sensitive devices.
- The runtime/kernel has exploitable vulnerabilities.

Therefore, you can neither say "root in a container is immediately full host root" nor say "container root is just fake root and nothing to worry about."

### 4.2. Case B — UID 0 in a User Namespace, Mapped to an Unprivileged ID

Suppose a container has the mapping:

```text
/proc/self/uid_map:
         0     100000      65536

/proc/self/gid_map:
         0     200000      65536
```

If the parent namespace is the host initial namespace:

- Container UID 0 → Host UID 100000.
- Container UID 1000 → Host UID 101000.
- Container GID 0 → Host GID 200000.
- Container GID 1000 → Host GID 201000.

```mermaid
flowchart LR
    C0["UID 0 in container"] -->|"uid_map"| H100["UID 100000 on host"]
    C1000["UID 1000 in container"] -->|"uid_map"| H101["UID 101000 on host"]
    HROOT["Host UID 0"] -. "Not the mapping of C0" .-> C0
```

In this example, "root" inside **is not host UID 0** in terms of mapping. However, the scope of permissions still depends on which user namespace owns the resources/mounts and other kernel mechanisms. Capabilities inside a child user namespace do not automatically apply to resources governed by the host's initial namespace.

> **Note on nested namespaces:** The second column of `uid_map` is the ID in the **immediate parent user namespace**, not necessarily the final ID on the physical host. When multiple levels exist, mappings must be composed to deduce the identity in the initial namespace.

### 4.3. Case C — Application Running with a Non-Root UID

The container specifies:

```dockerfile
USER 65532:65532
```

or the runtime enforces UID 65532.

This limits the process's privileges **inside the container**. Without a separate user namespace mapping, UID 65532 still usually corresponds to UID 65532 on the host; with remapping, the external ID differs.

**Two dimensions to control independently:**

1. **UID inside the container:** does the application need to run as UID 0?
2. **Mapping to the host:** does a user namespace establish an additional identity boundary?

For ordinary APIs and workers, a good choice is **non-root inside**, combined with user namespaces when the platform supports and has tested them. At the same time, drop capabilities, block privilege escalation, and restrict mounts.

## 5. Reading Actual Permissions: Do Not Just Run `whoami`

To know what permissions a container is actually running with, multiple observations are required rather than a single command.

### 5.1. Read-Only Inspection Commands

Inside an authorized test container:

```bash
id
grep -E '^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Meaning:

- `id`: UID, GID, and groups from the process's perspective.
- `Uid/Gid` in `/proc/self/status`: information on real, effective, saved, and filesystem IDs.
- `CapEff`: effective capability set, represented as a hex bitmask.
- `CapBnd`: capability bounding set; limits capabilities that can be acquired through related mechanisms.
- `NoNewPrivs`: whether "no new privileges" mode is enabled.
- `Seccomp`: status of the applied syscall filtering mode.
- `uid_map/gid_map`: UID/GID mappings of the current user namespace.

**Cautious interpretation:** a non-zero `CapEff` bitmask **does not by itself tell you** which specific capabilities are granted; use an appropriate decoding tool to list them. A value of `Seccomp: 2` only indicates that a seccomp filter mode is active; it does not prove the filter is strict enough or matches policy requirements.

### 5.2. The `whoami` Command Can Be Misleading

`whoami` typically relies on the effective UID and account names in the environment's user database. The name `root` is primarily **a human-readable string mapping for UID 0**.

- A container has its own `/etc/passwd` in the image's user space.
- A UID can lack a name in `/etc/passwd` and still be valid to run.
- An account name reveals nothing about user namespace mapping to the host.
- Filesystem permissions involve numeric IDs, groups, ACLs, and policy mechanisms, not just name strings.

Therefore, `uid=0` combined with `uid_map` and capabilities tells you far more than "I see the shell displaying root."

## 6. Capabilities: What Can Root Do Within Its Granted Scope?

Linux capabilities split special privileges into categories so you do not have to grant all of root's powers. They are critical in containers because the runtime can **drop** unneeded capabilities.

| Capability | Example Function | Why Restrict It? |
|---|---|---|
| `CAP_CHOWN` | Change file ownership per kernel rules | Can alter ownership of mounted data |
| `CAP_DAC_OVERRIDE` | Bypass certain permission bits/ACL checks | Expands ability to read/write files within applicable scope |
| `CAP_FOWNER` | Bypass certain owner checks on file operations | Expands file manipulation rights beyond need |
| `CAP_NET_BIND_SERVICE` | Bind privileged ports if required by kernel | Retain only if the application genuinely needs it |
| `CAP_NET_RAW` | Certain raw socket operations | Expands network interaction unnecessary for ordinary APIs |
| `CAP_NET_ADMIN` | Manage various network configs in authorized namespace | Can alter network configuration and traffic paths |
| `CAP_SYS_ADMIN` | Numerous administrative operations depending on resource/namespace | Broad scope, easily expands attack surface; avoid unless mandatory |
| `CAP_SYS_PTRACE` | Certain process inspection/control operations | Can affect data of other processes within permission scope |
| `CAP_SYS_MODULE` | Kernel module operations within permitted scope | Especially sensitive for the host kernel |
| `CAP_SETUID` / `CAP_SETGID` | Certain user/group identity switching operations | Can complicate identity boundaries |

### 6.1. Drop ALL Is a Sensible Starting Point

In Docker:

```bash
docker run --rm --cap-drop=ALL \
  --user 65532:65532 \
  --security-opt=no-new-privileges \
  alpine:3.20 id
```

This example only runs `id`, uses a demo image, and mounts no host directories or sockets. Its purpose is to observe how **privilege reduction** is configured, not to prove every application runs under those settings.

In Kubernetes:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
  allowPrivilegeEscalation: false
```

If functionality requires a specific capability, verify the need and **add back only that capability**—do not pick privileged mode as a shortcut.

### 6.2. Is a Capability Always Effective on the Host?

No. Capabilities are governed by rules tied to the **user namespace owning the resource**. For instance, holding a capability in a child user namespace does not automatically let you control network interfaces or mounts belonging to the host's initial namespace.

Therefore, ask simultaneously:

- In which scope does the process hold that capability?
- Which namespace owns the target resource?
- Is there a mount/device/socket path to that resource?
- Do seccomp, MAC, and other policies allow the operation?

### 6.3. Dropping Capabilities Does Not Fix Application Vulnerabilities

If an API has an authorization flaw letting users read other users' data, dropping capabilities does not fix business logic. If the API holds DB credentials with broad privileges, an attacker can exploit those DB privileges even if the process is UID 65532 with zero special capabilities.

**Capability hardening** narrows OS-level impact; it must be combined with application security, secret management, and target-service authorization.

## 7. Privilege Gain via Setuid, File Capabilities, and `no_new_privs`

In Linux, a program with the setuid bit or file capabilities can alter privileges when a process executes that file, if kernel/filesystem/policy conditions allow.

Hence, looking solely at the UID at container startup does not capture all potential **privilege escalation paths**.

### 7.1. What Does `no_new_privs` Do?

The Linux `no_new_privs` flag requires `execve` not to grant additional privileges via mechanisms like setuid/setgid and file capabilities beyond existing rights, per kernel rules. It is a valuable mitigation layer in containers.

Docker example:

```bash
docker run --rm --user 65532:65532 \
  --security-opt=no-new-privileges \
  alpine:3.20 id
```

In Kubernetes, the corresponding setting is typically requested via:

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

**Limitations:** `allowPrivilegeEscalation: false` does not automatically block all attacks, credential theft, or kernel bugs. Under Kubernetes/Linux behavior, this attribute does not provide the desired guarantee when a container is privileged or granted `CAP_SYS_ADMIN`; avoid granting such rights to normal applications.

### 7.2. How Does `nosuid` on Mounts Relate?

The `nosuid` mount option restricts privilege mechanisms via setuid/file capabilities on that filesystem per corresponding rules. It is a separate layer from `no_new_privs`. For temporary application volumes, `noexec`/`nodev` can also be considered if infrastructure and functionality allow; these options likewise have limits and do not replace least privilege.

**Learning point:** do not rely on a single option; combine **non-root UID + minimal capabilities + no privilege escalation + mount and syscall policies**.

## 8. `--privileged`: Why Is This Such a Major Exception?

`docker run --privileged` or `securityContext.privileged: true` generally expands container privileges significantly, broadens device access, and removes or weakens many runtime security controls.

Many people use privileged merely to bypass errors such as:

- Application cannot write to a directory.
- Cannot bind a port.
- Cannot see a device.
- Build tool fails due to missing kernel capabilities.
- A network operation fails.

These are usually signs of **not having pinpointed the exact required permission**, not proof that the container must run privileged.

### 8.1. Comparing Alternatives

| Need | How to Verify | What to Prioritize Before Privileged |
|---|---|---|
| Write cache files | Owner/mode/ACL/mapping, path, rootfs/volume | Writable volume at exact path, minimal permissions |
| Listen on HTTP port | Actual port, service routing, kernel behavior | Listen on port 8080 and use Service/ingress |
| Access device | Actual device needed, driver, interface | Grant exact device and platform-appropriate permissions |
| Tool needs capability | Which syscall/capability fails? | Add only the reviewed capability, not ALL |
| Host observability | Which data is needed, supported collection method | Dedicated system agent, restricted permissions, and node isolation |
| Build images | Which daemon does builder need, what credentials? | Rootless/remote builder or dedicated pipeline |

A special system workload **may genuinely require** certain privileges. In that case, establish an exception with an owner, namespace/node scope, technical justification, testing, auditing, and compensating policies.

### 8.2. Privileged Is Not the Only Condition for Host Risk

A **non-privileged** container can still pose host risks if granted:

- Sensitive host mounts with write access.
- A highly privileged container daemon control socket.
- A service account with broad create/modify resource permissions.
- Excessive cloud/DB credentials.
- Unnecessary powerful capabilities.
- Broad network access to critical services.

Reviews must therefore **inventory all granted resources and permissions**, rather than checking only the `privileged` field.

## 9. HostPath, Bind Mounts, and the Docker Socket: Bridges to the Host

Data-sharing and management mechanisms are where the distinction between container root and host root becomes especially critical.

### 9.1. Bind Mounts/HostPath Create Direct Access Paths

When a host path is mounted into a container:

- The process can interact with that path through its filesystem view.
- Read/write access depends on UID/GID mapping, permissions, ACLs, capabilities within applicable scope, mount options, and MAC.
- A read-only mount restricts writes through that mount, though it does not prove all host data is safe.
- Attaching highly sensitive host directories with incorrect permissions can breach the intended container boundary.

Example **to avoid in ordinary applications**: mounting the host's entire system configuration directory into a container for "easier debugging." A better choice is providing only specific files/volumes, read-only if sufficient, with policies controlling who can create Pods containing hostPath.

### 9.2. Why Is `chmod 777` Not the Right Permission Fix?

If an app cannot write to a bind mount, it may be because the container UID/GID **does not match** the external owner, particularly when user namespace remapping is enabled. Opening `0777` can allow unintended principals to read/modify data.

Proper procedure:

1. Identify the process's UID/GID inside.
2. Read `uid_map`/`gid_map` to determine the corresponding IDs in the parent namespace.
3. Inspect owner/mode/ACLs of the path on the corresponding storage.
4. Check whether the mount is read-only or read-write.
5. Determine whether SELinux/AppArmor or a specialized storage backend is involved.
6. Grant exact permissions on a **dedicated** data path and test in a staging/lab environment.

Do not mass-change ownership on shared data without evaluating other workloads.

### 9.3. Where Is the Danger in a Container Runtime Socket?

Suppose a container has access to `/var/run/docker.sock` of a Docker daemon running with host root privileges. If the process can send commands to the daemon, **the daemon acts with its own privileges** and can create/manage containers according to its capabilities.

This differs from asking "does the process inside have UID 0?":

- A non-root process can still be risky **if granted access to the socket**.
- User namespace remapping does not automatically constrain a root daemon's privileges.
- The runtime API can become a host-control path independent of the caller process's capabilities.

**Principle:** Do not mount the runtime socket into application Pods or CI jobs by default; if build tools require container management, use a builder architecture and an appropriately scoped identity.

## 10. User Namespaces: A Layer That Reduces Internal Root Privileges

User namespaces allow **UID/GIDs inside a container not to match UID/GIDs on the host**. This is an important mechanism for threat models where an application or tool must operate as UID 0 in its own environment.

### 10.1. Reading Mappings Accurately

A `uid_map` line has the format:

```text
inside_start outside_start length
```

Example:

```text
0 100000 65536
```

Within the range 0..65535:

\[
UID_{\text{parent}} = 100000 + UID_{\text{inside}}
\]

Thus internal UID 0 becomes 100000 in the parent namespace; UID 1000 becomes 101000. UIDs outside the range **are not mapped**.

### 10.2. `uid_map` and `gid_map` Are Two Independent Mappings

Example:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

Internal UID 1000 → 101000 in parent, whereas GID 1000 → 201000. This difference affects group access and volumes.

The kernel controls who may establish mappings; an unprivileged process cannot arbitrarily map internal UID 0 to host UID 0.

### 10.3. "Root in a User Namespace" Still Holds Certain Privileges

When creating a user namespace, a process may hold capabilities within the scope of the new namespace per kernel rules. Those privileges can still be exercised against **resources owned by that namespace**. Therefore, do not grant extra capabilities or unnecessary mounts just because "it is remapped."

User namespaces do not automatically:

- Encrypt or hide credentials the application is allowed to read.
- Block network egress to DBs/APIs.
- Prevent vulnerabilities inside the application.
- Patch the kernel/runtime.
- Invalidate Kubernetes service account tokens.
- Verify image provenance.

They are an isolation layer for **identity and a portion of kernel privileges**, not a replacement for overall system defense.

## 11. Rootless Container Engine, userns-remap, and Non-Root: Three Distinct Terms

A common confusion is calling any system where UID 0 maps to another ID "rootless."

### 11.1. Non-Root Application

The application runs as UID 1000/65532 inside the container, determined by Dockerfile `USER` or runtime `--user`/`runAsUser`.

- Goal: avoid giving root privileges to the application process.
- Does not automatically ensure the runtime daemon runs non-root.
- Does not automatically enable user namespaces.

### 11.2. User Namespace Remapping

The container runtime maps container UID/GIDs to an ID range in the parent namespace.

- Goal: eliminate identity overlap between internal root and host root.
- A host-root daemon may still operate the engine.
- Has requirements regarding subordinate IDs, mounts, and filesystems/storage.

### 11.3. Rootless Engine

Some engines support running both the daemon and containers under an unprivileged user account, using user namespaces and helper mechanisms.

- Goal: reduce privileges of the **container management component** on the host.
- Has limitations or differences regarding networking, ports, storage, devices, and administration.
- Does not automatically eliminate root inside containers or fix application bugs.

| Scenario | App UID Inside Container | UID Mapping | Host Root Daemon? | Key Consideration |
|---|---|---|---|---|
| Using only `USER 65532` | Non-root | Possibly none | Depends on engine | App has fewer privileges, yet engine/host still need protection |
| Root app with userns-remap | Can be UID 0 | Maps root to unprivileged ID | Possibly yes | Reduces host privileges per mapping; app remains root in namespace |
| Non-root app + userns-remap | Non-root | Yes | Possibly yes | Combines two identity layers |
| Rootless engine | Depends on image/config | Typically uses user namespaces | Designed to avoid root daemon | Must verify implementation and specific socket permissions |

**A rootless engine does not mean all organization images/Pods run non-root.** Each layer must be verified independently.

## 12. Dockerfile: Designing Applications That Do Not Need Root

Right from build time, minimize the application's need for privileges.

Example Node.js application serving an HTTP service on port 8080; illustrative structure:

```dockerfile
# Use a verified, digest-pinned base image in real pipelines.
FROM node:22-alpine

WORKDIR /app

# Separate dependencies for cache control; ensure lockfile exists.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY --chown=10001:10001 . .

# Avoid requiring write access to the source directory.
USER 10001:10001
EXPOSE 8080
CMD ["node", "server.js"]
```

**Points to understand:**

- `USER 10001:10001` sets the default UID/GID of the process when launching the image.
- `COPY --chown` helps ensure files the app must read belong to the right owner. Verify exact file permissions and do not grant more write access than needed.
- `EXPOSE 8080` documents the intended port; it does not publish host ports or perform authorization.
- The image still needs scanning/SBOM, registry management, dependency checks, and testing.
- In practice, use multi-stage builds when appropriate; avoid copying secrets/build artifacts unnecessarily.
- Base image versions and tags in examples are **illustrative**; production should use verified digests and update policies.

Not every application can become non-root with just a `USER` line: write paths, ports, cache permissions, certificates, health checks, and logging often need adjustments. **Diagnosing actual requirements** avoids falling back to unconditional root.

## 13. Docker: Comparing Runtime Configurations

### 13.1. Default UID 0 Containers Are Not Automatically Safe Just Because They Run in Docker

Some images start as root by default. While Docker runtime provides various default restrictions, keeping root can increase impact if the app is compromised, especially with broad mounts/credentials.

### 13.2. Observing Non-Root and Restricted Privileges

On an authorized test machine with Docker:

```bash
docker run --rm \
  --user 65532:65532 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

This lab mounts no host directories/sockets and grants no privileged mode. When run successfully:

- `id` shows non-root UID/GID.
- `uid_map` reveals whether user namespace remapping is actually active.
- `--read-only` makes the root filesystem unwritable, while `/tmp` serves as the designated scratch space.
- `--cap-drop=ALL` removes extra capabilities.
- `no-new-privileges` restricts privilege gain via program execution.

**Interpretation:** do not conclude "user namespaces are enabled" just because you see UID 65532. If the mapping reflects the initial namespace, it is a non-root application without additional remapping.

### 13.3. Applying a "Deny by Default" Approach

If an app reports `Permission denied` under a hardened configuration, determine **which permission it needs for legitimate functionality**, rather than immediately:

- Enabling `--privileged`.
- Reverting to UID 0.
- Adding all capabilities.
- Mounting the host root filesystem.
- Opening `chmod 777`.

An ordinary API usually needs only an unprivileged TCP port, one or a few temporary writable areas, and scoped access to data services.

## 14. Kubernetes: Configuring `securityContext` and Pod Policies

In Kubernetes, `securityContext` is where many identity requirements and runtime privilege limits are set.

### 14.1. Sample Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payment-api-demo
  namespace: demo-security
  labels:
    app: payment-api-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Replace <verified-digest> with a real digest of an inspected image.
      image: registry.example.com/payments/api@sha256:<verified-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

This is a **learning sample**: you must create the namespace, replace the placeholder digest with a real digest, ensure the image supports the UID, and test the application. Using a bare Pod suits illustration; production typically uses Deployment/StatefulSet/Job and appropriate policies.

### 14.2. Reading Each Field

| Field | Purpose | Limits/Conditions |
|---|---|---|
| `runAsNonRoot: true` | Requires workload not to run as UID root in container | Does not automatically create user namespaces or fix volume ownership |
| `runAsUser: 65532` | Sets process UID | Image/file permissions must be compatible |
| `runAsGroup: 65532` | Sets primary GID | Supplementary groups and volume policies still need verification |
| `seccompProfile: RuntimeDefault` | Uses runtime's default seccomp profile | Actual behavior/profile depends on runtime |
| `allowPrivilegeEscalation: false` | Restricts privilege escalation mechanisms | Does not replace capability/mount policies |
| `capabilities.drop: ["ALL"]` | Drops additional capabilities | Add back only when clearly needed and approved |
| `readOnlyRootFilesystem: true` | Restricts writes to rootfs | Writable mounted volumes can still be written to |
| `automountServiceAccountToken: false` | Avoids auto-mounting K8s API token when unused | Does not replace DB/cloud or other credential controls |
| `resources.requests/limits` | Resource management | Not a defense against all DoS vectors |
| `emptyDir` | Provides temporary write area as needed | Data persists for Pod lifetime; permissions and limits still required |

### 14.3. Is `securityContext` Alone Enough for Policy Compliance?

Yes and no: the configuration must be **accepted by admission/runtime**, and you must verify the Pod actually runs with the expected values. Kubernetes Pod Security Standards (Baseline/Restricted) help block dangerous configs, yet do not replace image verification, RBAC, NetworkPolicy, secrets management, or host patching.

**Pod Security Admission** can enforce Pod Security Standards at the namespace level; know whether namespaces run policies in `enforce`, `audit`, or `warn` mode, and whether cluster policies add further controls.

## 15. How Do `runAsUser`, `runAsNonRoot`, and `hostUsers` Differ?

Several settings are frequently confused:

| Mechanism | Question It Answers | What It Does Not Guarantee Automatically |
|---|---|---|
| Dockerfile `USER 1000` | What UID does the image suggest running with? | Runtime can override; does not auto-enable user namespaces |
| Docker `--user 1000:1000` | What UID/GID does the runtime start the container with? | Does not ensure rootless engine or remapping |
| Kubernetes `runAsUser: 1000` | What UID does the process run with inside the container? | Does not auto-create a user namespace |
| Kubernetes `runAsNonRoot: true` | Is a non-root UID mandatory? | Does not assign a specific UID or fix file permissions |
| Kubernetes `runAsGroup` | What is the primary GID? | Does not manage all supplementary groups |
| Kubernetes `fsGroup` | Group supporting access to certain volumes per K8s/storage rules | Does not replace UID mapping or ACLs across all filesystems |
| Kubernetes `hostUsers: false` (if supported) | Does the Pod request a separate user namespace from the host? | Does not fix kernel CVEs or replace token/RBAC/network controls |
| Runtime user namespace remapping | What external UID does an internal container UID map to? | Does not automatically run apps non-root or daemon rootless |
| Rootless engine | Does the container management component run without host root? | Does not automatically protect the app and its data |

**In secure design**, use `runAsNonRoot` with an appropriate UID/GID, and then consider user namespaces to eliminate host identity overlap where the runtime/cluster and volume types support them.

### 15.1. When Is Kubernetes `hostUsers: false` Useful?

On Linux clusters supporting **Pod user namespaces**, this setting can create an identity-mapping layer separate from the host. However, support depends on Kubernetes version, kubelet, runtime, kernel, volume types, and actual deployment.

Do not assume every cluster enables or supports this field. Before using it, check documentation for your exact platform version, admission policies, and test storage/volumes.

When non-root is enabled alongside it, the benefits combine:

1. The process does not run as UID 0 inside the container.
2. Container UID/GIDs can map to distinct unprivileged IDs on the host.
3. Capabilities/syscalls/mounts remain constrained by separate policies.

## 16. Volume Permissions: Why Switching to Non-Root Can Break Apps

An application writes cache to `/var/lib/app`. The old image ran as root and could write. After changing to `runAsUser: 10001`, the Pod fails with `Permission denied`.

Possible causes:

- The directory in the image is owned by root, with a mode denying writes to other users.
- Bind mount/volume is owned by another UID/GID.
- User namespace remapping causes the external UID to differ from the internal UID.
- The root filesystem was switched to read-only.
- Filesystem ACLs, mount options, or AppArmor/SELinux block the operation.
- The CSI/storage backend has its own ownership policy.

### 16.1. Troubleshooting Workflow

1. Confirm whether the failing path lies in the **image rootfs or a mounted volume**.
2. Read the process's `id` and `uid_map`/`gid_map`.
3. Check owner/permissions of the file and all parent directories, including ACLs if present.
4. Inspect read-only/read-write mount flags, `fsGroup`, and storage policies.
5. Adjust the design so the app writes only to genuinely needed data areas.
6. Apply precise ownership/ACLs to dedicated areas or use idmapped mounts when supported by the platform.
7. Test read/write with the target UID/GID and maintain backup/rollback plans.

### 16.2. Why Not Just "Run as Root and Call It Done"?

Switching back to root masks filesystem permission design flaws. If the API suffers RCE, the attacker will also gain broader file permissions.

It is far better to **initialize volumes or directories through a controlled process** and then run the application non-root. A higher-privileged init container, if genuinely required, must still be minimized, risk-assessed, and never used as a default shortcut.

### 16.3. Group Permissions to Watch Out For

Kubernetes supports `runAsGroup` and `fsGroup` for different purposes. Inheritance/injection of supplementary groups depends on image configuration, policies, and platform capabilities.

Do not assume a Pod with the right UID automatically has the right group permissions. Check owner GID, supplementary groups, mount policies, and storage driver behavior.

## 17. Service Account Tokens and Cloud Identity: Non-Root Can Still Be Abused

Consider this scenario:

- An API runs as UID 65532, drops ALL capabilities, and uses seccomp RuntimeDefault.
- The Pod has a mounted Kubernetes service account token.
- RBAC allows the service account to read Secrets beyond its needs.
- The application has an RCE vulnerability.

Even though the process is **non-root** at the Linux level, an attacker can exploit **tokens or credentials the app is permitted to read**. The target service evaluates the identity/token and RBAC, independent of the container's filesystem UID.

### 17.1. Distinct Boundaries Requiring Separate Control

| Permission Layer | Example | Control |
|---|---|---|
| Linux process UID/capabilities | UID 65532, drop ALL | `securityContext`, user namespace, seccomp, MAC |
| Kubernetes API identity | `system:serviceaccount:payments:api` | Minimal RBAC, disable token automount if unused, API audit |
| Cloud identity | OIDC federation/managed identity | Minimal IAM role, narrow trust policy, audit, token lifetime |
| Database credentials | Dedicated DB user for API | Schema/action-scoped grants, rotation, DB audit |
| Registry/CI credentials | Image push token | Repo/release-scoped rights, short lifetime, audit and provenance |

This is why **you cannot evaluate risk solely by looking at UID 0 vs. UID 65532**.

### 17.2. Blast Radius Example

```mermaid
flowchart TB
    START["RCE vulnerability in API"]
    ROOT{"Process has root/strong capabilities?"}
    HOST["Risk of filesystem / node impact rises"]
    LIMITED["OS privilege layer helps limit impact"]
    TOKEN{"Has tokens/credentials to other services?"}
    DEST{"What does RBAC/IAM/DB authz allow?"}
    IMPACT["Can access data/resources per target permissions"]
    DENY["Path blocked by permissions, policy, or network"]
    START --> ROOT
    ROOT -->|"Yes"| HOST
    ROOT -->|"No / limited"| LIMITED
    HOST --> TOKEN
    LIMITED --> TOKEN
    TOKEN -->|"No"| DENY
    TOKEN -->|"Yes"| DEST
    DEST -->|"Authorized"| IMPACT
    DEST -->|"Denied"| DENY
```

The diagram shows **two independent risk branches**: OS/host privileges and target-service credentials. Reducing root helps one branch, while RBAC/IAM/secrets and network controls are needed for the other.

## 18. Security Scenario: Does RCE Automatically Lead to the Host?

A report finds RCE in a process running as UID 0 inside a container. Jumping to "the host is compromised" may misstate the scope, yet ignoring root privileges is also dangerous.

Use a conditional model:

```mermaid
flowchart TB
    RCE["RCE in container application"]
    ID["Identify UID/GID, uid_map, CapEff"]
    MOUNTS["Inspect mounts, devices, namespaces, runtime socket"]
    POL["Inspect seccomp, MAC, no_new_privs, kernel/runtime patches"]
    PATH{"Is there an escape path and sign of exploitation?"}
    POD["Investigate within Pod: permitted data and credentials"]
    NODE["Escalate scope: node and co-located workloads"]
    K8S["Cross-check API/cloud/DB audits by identity"]
    RCE --> ID
    ID --> MOUNTS
    MOUNTS --> POL
    POL --> PATH
    PATH -->|"No evidence yet"| POD
    PATH -->|"Credible indicators"| NODE
    POD --> K8S
    NODE --> K8S
```

### 18.1. What Must Be Verified

- **UID 0 in which namespace?** `uid_map` may show a different mapping from the host.
- **Which capabilities exist?** `CapEff/CapBnd`, `securityContext`.
- **Are host resources shared?** hostPath/bind mounts, devices, sockets.
- **Is privileged mode or a host namespace enabled?**
- **Are there known kernel/runtime vulnerabilities or signs of exploitation?**
- **What credentials does the process hold?** tokens, DB roles, cloud identities.
- **Are there real indicators on the node?** process/network/filesystem/audit anomalies outside the Pod.
- **Do image/digest and registry permissions match the source?** RCE may stem from an app bug or a compromised artifact.

### 18.2. Four Conclusions to Distinguish

| Observation | Appropriate Conclusion |
|---|---|
| `id` returns UID 0 in container | Process holds UID 0 in its context; insufficient to conclude host rights |
| Container has userns remap | Internal/external identities are separated by mapping; insufficient to conclude all risk is gone |
| Container mounts root daemon socket | Sensitive control path requiring priority review even if process is non-root |
| Node exhibits anomalous processes/credentials correlated in time | Must investigate potential boundary breach and impact on co-located workloads |

The essence of investigation is **indicator → evidence → scope**, not jumping from one config field to a system-wide conclusion.

## 19. Securing Root in the Image Supply Chain and Registry

Root security does not start when a Pod runs. A Dockerfile using root to install packages and copy files can produce an image with unexpected ownership/permissions, making the app dependent on root at startup.

### 19.1. Image Design

- Choose trusted, maintained base images with minimal unnecessary components.
- Separate build/runtime using multi-stage builds when suitable.
- Install dependencies in the build stage; avoid leaving package managers/debug tools in the final image unless needed.
- Create writable directories with exact permissions; set a non-root `USER` in the final stage.
- Avoid secrets in `ARG`/`ENV`/Dockerfile layers or accidentally copying sensitive files with `COPY`.
- Scan dependencies/images, generate an **SBOM**, and verify image attributes before release.

**An SBOM does not fully describe runtime privileges.** It identifies software components; UID, capabilities, mounts, and kernel version are separate state/configurations that must be verified.

### 19.2. Build Privileges Differ from Runtime Privileges

Image builds sometimes need root to install packages or set file ownership. That **does not force** the runtime application to run as root.

Common model:

```mermaid
flowchart LR
    CODE["Source + dependencies"] --> BUILD["Build stage: build tools and needed privileges"]
    BUILD --> FINAL["Final image: app only, exact file permissions"]
    FINAL --> REG["Registry: digest, scan, SBOM, provenance"]
    REG --> DEPLOY["Deploy: non-root UID + securityContext"]
    DEPLOY --> RUN["Runtime: node kernel + policy + monitoring"]
```

Attackers can inject malicious code into artifacts via pipelines/registries or exploit the API at runtime. Thus, limiting root must coordinate with **image provenance and deployment policies**.

### 19.3. Be Careful with Image Tags

A tag like `api:prod` can change contents without changing its name. Use verified digests and policies checking signatures/provenance if required by your system. An image signed by a valid source **does not automatically prove** it is bug-free or that container permissions are constrained.

## 20. Monitoring Root and Privileges at Runtime

Monitoring should detect **deviations from baseline** and behaviors inconsistent with workload function, rather than blindly alerting on every UID 0 process.

### 20.1. Useful Signals

| Signal | Question to Ask | Evidence to Cross-Check |
|---|---|---|
| New Pod runs as root despite standard manifest requiring non-root | Did image, securityContext, or admission change? | Pod spec, deploy diff, image digest, policy result |
| Pod created with `privileged: true` | Who requested it, and why? | Kubernetes API audit, user/SA, change request |
| `CAP_SYS_ADMIN` or unusual capability granted | Does any function genuinely need that privilege? | Pod spec, process events, exception record |
| New HostPath or runtime socket mount | Scope and permissions of the data/daemon? | Pod volumes, admission log, node telemetry |
| Process spawns unexpected shell/exec | Legitimate debugging or exploited app? | Process tree, container image, deployment history |
| Write to sensitive path or unusual ownership change | What do UID mapping/mounts permit? | File events, `uid_map`/`gid_map`, owner/ACL |
| Out-of-scope Kubernetes API calls | Which token/RBAC does the service account have? | API audit, response codes, bindings |
| Kernel/runtime alerts | Which workloads share the node, what is the patch state? | Node inventory, kernel/runtime logs, Pod placements |

### 20.2. Correlating Events to the Exact Identity

A "UID 0" event alone is insufficient when user namespaces are active. Cross-reference:

- Cluster, node, Kubernetes namespace, Pod UID, container ID.
- Image digest and Deployment/revision.
- Internal UID/GID along with parent namespace mapping when needed.
- Capability sets and `securityContext`.
- Host mounts, volumes, sockets, devices.
- Process path/cmdline, syscall/network/DB/API telemetry.
- Timestamp, release changes, and actor identity.

**Do not log secrets** or raw bearer tokens into alerts. Store evidence in locations with appropriate access controls and retention.

## 21. Incident Response When Container Root Abuse Is Suspected

### Step 1 — Triage Actual Privileges

Determine the affected process's UID/GID, mapping, and capabilities; check for host mounts, sockets, or privileged mode. Do not draw conclusions about the host before verifying.

### Step 2 — Preserve Evidence

Save the Pod spec, image digest, container/runtime events, process tree, logs, network flows, Kubernetes API audit, RBAC, and relevant node info. Choose collection methods that avoid altering critical evidence.

### Step 3 — Contain Spread

Depending on operational policy:

- Isolate network connectivity of the suspected Pod.
- Revoke/rotate potentially exposed credentials.
- Pause rollouts of suspicious artifacts.
- If indicators of node compromise exist, evaluate isolating/replacing the node and co-located workloads.
- Do not just delete the Pod and assume the incident is over: credentials, the node, and source code may still be impacted.

### Step 4 — Eradicate Root Cause

Fix the application or pipeline bug, return image/runtime to non-root configuration, drop excess privileges and mounts; patch kernel/runtime and tighten RBAC/network/secret scoping as needed.

### Step 5 — Recover and Verify

Rebuild the image from a trusted source, verify digest/provenance, deploy through policy, verify actual running privileges, monitor for anomalous events, and confirm normal service operation.

### Step 6 — Post-Incident Review

Construct an evidence-based timeline, identify conditions that allowed the attack path to succeed, add guardrails (admission, policy-as-code, tests), and assign owners for each action.

## 22. Safe Practice: Comparing Root and Non-Root

> **Prerequisites:** use a test machine or lab environment authorized for Docker/Kubernetes. Only observe permissions; do not start privileged containers, mount host sockets, or alter host data permissions.

### 22.1. Observing UID and Mapping in a Demo Image

```bash
docker run --rm alpine:3.20 sh -c '
  echo "Identity:"
  id
  echo "UID mapping:"
  cat /proc/self/uid_map
  echo "GID mapping:"
  cat /proc/self/gid_map
  echo "Security flags:"
  grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/self/status
'
```

**Question:** If `id` displays UID 0, can we say the container has full host privileges?  
**Answer:** No. Mapping, capabilities, mounts, policies, runtime, and node context are needed. This is a data point for analysis, not a conclusion.

### 22.2. Observing with Non-Root UID and No Capabilities

```bash
docker run --rm \
  --user 65532:65532 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  alpine:3.20 sh -c '
    id
    cat /proc/self/uid_map
    grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status
  '
```

Compare:

- Non-zero UID/GID.
- `CapEff` usually drops to 0 when capabilities are dropped; inspect actual values.
- `NoNewPrivs` may vary by runtime configuration.
- `uid_map` may look identical to before, since picking non-root does not automatically enable a user namespace.

Do not use `uname -r` to infer image distro: Linux containers share the Linux host kernel (which may be a VM under Docker Desktop).

### 22.3. Inspecting Kubernetes Pods with Read-Only Access

```bash
kubectl get pods -A -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

From the Pod spec/status, record:

- `runAsNonRoot`, `runAsUser`, `runAsGroup`, `allowPrivilegeEscalation`.
- `privileged`, `capabilities`, and `seccompProfile`.
- `hostPID`/`hostNetwork`/`hostIPC`, `hostPath`, and volume mounts.
- Service account token and related permissions.
- Node, image ID/digest as reported in status.

**Note:** Omitting a field in YAML does not necessarily mean "safe" or "no policy." Values can come from defaults, admission, or runtime. Proving enforcement requires combining Pod status, runtime, and infrastructure evidence.

### 22.4. Self-Check Questions

1. Can `USER 65532` alone confirm user namespaces are enabled? **No.**
2. If container UID 0 has `uid_map: 0 100000 65536`, what is UID 0 in the parent namespace? **100000.**
3. Can a non-root container with access to a root daemon socket be risky? **Yes, socket access is an independent control path.**
4. Does `allowPrivilegeEscalation: false` fix SQL injection? **No; that is an application vulnerability.**
5. Does `readOnlyRootFilesystem` forbid writing to all volumes? **No, it applies only to the root filesystem; mounts have their own permissions.**

## 23. Analysis of Four Scenarios with Solutions

### Scenario A — RCE in Web API Running as UID 0, Non-Privileged

An API container runs as UID 0 without a separate user namespace, drops many capabilities, has seccomp enabled, and uses a read-only root filesystem. The API has an RCE bug.

**Question:** Is the host server immediately compromised?  
**Answer:** Not conclusively. UID 0 sharing the host identity namespace increases risk to accessible resources, yet runtime boundaries remain active. Inspect mounts, capabilities, kernel/runtime, process/network events, and credentials. Fix the RCE, switch to non-root if feasible, and assess data accessible to the Pod.

### Scenario B — UID 0 Remapped to Host UID 100000

The application runs as UID 0 inside, with `uid_map: 0 100000 65536`. Host storage holds a `0600` file owned by host UID 0.

**Question:** Can internal root read this file simply because it is root?  
**Answer:** Not by default. Internal UID 0 maps to 100000 in the parent namespace; permission/capability checks depend on the user namespace owning the resource and mount policy. Do not assume internal UID 0 bypasses host file permissions.

### Scenario C — Non-Root Yet DB Credentials Exposed

A Pod runs as UID 65532, drops ALL, has no hostPath, yet mounts DB credentials with read rights to many tables. RCE exposes the credentials.

**Question:** Did Linux hardening eliminate all risk?  
**Answer:** No. A compromised process can use credentials granted to the app. Fix RCE, restrict DB grants, apply network policies, rotate credentials, audit data access, and verify impact scope.

### Scenario D — Build Job Mounts Docker Socket

A CI job runs a non-root process yet has access to a Docker daemon socket with high host privileges; the job executes untrusted source code.

**Question:** Is adding `--user 1000` enough?  
**Answer:** No. Control over the daemon via the socket can exceed the caller process's UID. Design an isolated builder with scoped permissions and environment; do not use a privileged host socket as a shortcut.

## 24. Situation-Based Permission Analysis Table

| Observation | What Can Be Concluded? | What Cannot Be Inferred Yet |
|---|---|---|
| `whoami` returns `root` | Effective UID maps to name root in the current environment | Full host root or holding all capabilities |
| `id -u` is `0` | Effective UID is 0 in the current namespace | Ability to read all host files |
| `uid_map` shows `0 100000 65536` | UID 0 in current namespace maps to UID 100000 in parent | Column 2 is always the physical host when namespaces are nested |
| `runAsNonRoot: true` | Pod requires process not to run as root under Kubernetes rules | User namespace is enabled |
| `capabilities.drop: ["ALL"]` | Drops additional container-level capabilities | Kernel has no CVEs or app leaks no secrets |
| `privileged: false` | Container does not set the privileged flag | No dangerous hostPath/socket/capabilities |
| `readOnlyRootFilesystem: true` | Restricts writes to rootfs | All volumes/hostPaths are read-only |
| `automountServiceAccountToken: false` | Standard K8s API token is not auto-attached when unneeded | App lacks cloud/DB credentials |
| Image by digest and valid signature | Artifact references exact content and has provenance along trust chain | Code has no bugs or Pod runs non-root |
| NetworkPolicy exists | Network policy is declared | CNI definitely enforces it or DB lacks broad permissions |

## 25. DevSecOps Checklist Before Moving Containers to Production

### Application and Image Security

- [ ] Application does not require running as root unless justified and verified.
- [ ] Final image configures a non-root `USER` when feasible.
- [ ] Verified write/cache paths, listening ports, health checks, and file permissions with the intended UID/GID.
- [ ] SBOM, vulnerability scanning, and dependency/CVE remediation processes are in place.
- [ ] Image is published via an access-controlled registry; deployed by digest under appropriate provenance policies.
- [ ] No secrets exist inside the image, Dockerfile layers, or logs.

### Runtime/Container Security

- [ ] `runAsNonRoot`/`runAsUser`/`runAsGroup` are appropriate and verified at runtime.
- [ ] Capability set is minimized; `CAP_SYS_ADMIN` or similar privileges are not granted unless strictly needed.
- [ ] `allowPrivilegeEscalation: false` is enforced for ordinary applications.
- [ ] `seccompProfile: RuntimeDefault` or a tested custom profile and MAC policies are applied where supported.
- [ ] Rootfs is read-only when permitted by the app, with writable areas clearly scoped.
- [ ] No privileged containers, host namespaces, unnecessary hostPath/devices, or runtime sockets.
- [ ] If using user namespaces, `uid_map`/`gid_map` and storage/volume compatibility are verified.
- [ ] Resources, network policies, and service accounts are restricted to functional needs.

### Host and Cluster Security

- [ ] Node/kernel/runtime/kubelet and related components are inventoried, patched, and monitored.
- [ ] Admission policies restrict privileged mode, capabilities, hostPath, and enforce runtime baselines.
- [ ] User, controller, and service account RBAC follow least privilege.
- [ ] Secrets/cloud/DB identities are provisioned separately with rotation/revocation and auditing.
- [ ] Low-trust workloads consider appropriate node/VM/sandbox isolation.
- [ ] Runtime/process/network telemetry and incident response procedures exist for Pod or node compromise.

## 26. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Container root immediately has full host root powers." | Must evaluate user namespaces, capabilities, mounts, seccomp/MAC, and actual permissions. |
| "Container root is completely harmless because it is isolated." | Shared kernel, runtime privileges, and mounted resources still pose risks. |
| "Using `USER 1000` is enough." | Must also control capabilities, tokens, network, volumes, kernel, and application code. |
| "Docker rootless means apps are always non-root." | Rootless primarily concerns the engine; internal process UID is configured separately. |
| "Userns remap means the Docker daemon doesn't run as root." | A root daemon can still manage remapped containers. |
| "`uid_map` shows an offset, so all host issues are eliminated." | Kernel/runtime bugs and credential/mount/socket paths still remain. |
| "Running non-root prevents DB password leaks." | A process can still read credentials granted to itself. |
| "Must run privileged to use volumes." | Most volume issues are ownership/mapping/mount problems requiring scoped fixes. |
| "Having seccomp blocks all code execution." | Seccomp filters syscalls; it does not replace secure coding, patching, and authz. |
| "Pod Security Standards protect the entire application." | Still need RBAC, network, registry, secrets, and node security. |
| "Deleting a Pod after RCE resolves the incident." | Exposed credentials, bad images/configs, and nodes may still need investigation. |

## 27. Knowledge Self-Check

**Q1.** A container runs as UID 0, yet `uid_map` shows `0 150000 65536`. If the parent user namespace is the host initial namespace, which host ID corresponds to internal UID 0?  
**Answer:** UID 150000.

**Q2.** Why is a root container granted `CAP_SYS_ADMIN` more concerning when it only needs to serve HTTP?  
**Answer:** This capability encompasses many administrative operations and expands the attack surface far beyond HTTP needs. Drop unneeded capabilities.

**Q3.** Can a root account inside a container automatically read Secrets from all Kubernetes namespaces?  
**Answer:** Not automatically. Kubernetes API permissions depend on credentials/tokens, RBAC, and other authentication/authorization rules.

**Q4.** Does an application that only needs to write to `/tmp` require root or a fully writable rootfs?  
**Answer:** Usually not. It can run as a non-root UID, with a read-only rootfs and a suitably scoped writable volume/tmpspace.

**Q5.** What does `allowPrivilegeEscalation: false` do?  
**Answer:** Requires no privilege escalation via corresponding mechanisms upon process execution; it does not replace capability drops, seccomp, patching, or code checks.

**Q6.** Can we conclude the engine is rootless if an image specifies `USER 65532`?  
**Answer:** No. The image user and container engine privileges are two separate layers.

**Q7.** A non-root container still has access to a root Docker daemon socket. Why is it still dangerous?  
**Answer:** The socket lets the caller instruct the daemon to act with daemon privileges; the caller's non-root UID does not restrict the daemon.

**Q8.** When an application fails to run under a non-root UID, what is the next step?  
**Answer:** Identify the exact port, file, volume, group, mapping, and permissions needed; adjust the design or grant minimal rights and test—do not rush to enable privileged mode.

## 28. Key Terms to Remember

- **Root / UID 0:** Traditional Linux administrative identity within the user namespace context.
- **Effective UID:** Effective UID participating in most permission checks.
- **Linux capability:** A discrete unit of special privilege split from traditional root power.
- **Initial user namespace:** The root user namespace of the host Linux operating system.
- **User namespace remapping:** Mapping UID/GIDs inside a container to different IDs in the parent namespace.
- **Rootless engine:** Container engine model running management components with reduced host privileges, avoiding a traditional root daemon.
- **Privileged container:** Runtime mode typically granting very broad privileges and relaxing many default boundaries.
- **`no_new_privs`:** Kernel flag restricting acquisition of new privileges via `execve`.
- **Seccomp:** Mechanism restricting system calls.
- **AppArmor/SELinux:** Mandatory Access Control systems.
- **HostPath/bind mount:** Mechanism exposing a host filesystem path into a container's space.
- **Runtime socket:** Container engine/runtime control interface; can be highly sensitive if the daemon holds elevated privileges.
- **Pod Security Standards:** Kubernetes standard defining Pod security constraint tiers.
- **`securityContext`:** Identity and runtime privilege configuration at Pod/container level.
- **SBOM:** Software Bill of Materials, supporting dependency/vulnerability tracking.
- **Least privilege:** Granting only the permissions necessary for the assigned function.
- **Defense in depth:** Coordinating multiple protective layers to limit impact if one fails.

## 29. Conclusion: Design by Actual Privileges, Not the "Root" Label

Inside a Linux container, `uid=0` indicates **identity within the observed user namespace context**. It does not fully answer what the process can do to the host, node, Kubernetes API, or databases.

To assess accurately, ask in order:

1. **Who is the process?** Which UID/GID, user namespace mapping, and capabilities?
2. **What can it see and control?** Which mounts, networks, devices, host namespaces, runtime sockets, and writable volumes?
3. **What kernel/runtime barriers exist?** Seccomp, no-new-privileges, MAC, kernel patches, and admission policies?
4. **Does it hold external system credentials?** Kubernetes service accounts, cloud/DB identities, secrets, and target access rights?
5. **If exploited, how is impact contained and detected?** Non-root, appropriate userns/rootless, least privilege, network controls, auditing, and runbooks.

**Practical rule:** prioritize **running apps non-root**, dropping capabilities, blocking privilege escalation, restricting mounts, and granting write access only where needed; add user namespaces/rootless where appropriate while maintaining image, registry, node, Kubernetes policy, and runtime monitoring security. Combined, these measures prevent container root from becoming a shortcut to losing control of the host or system data.
