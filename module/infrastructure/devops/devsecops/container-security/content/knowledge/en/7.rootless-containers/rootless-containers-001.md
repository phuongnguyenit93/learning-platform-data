# Distinguishing Rootless Runtime from Running Applications as a Non-Root User

> **Context:** This lesson belongs to the **Running Rootless** chapter in the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking from image design/build, vulnerability scanning and SBOM, registry protection, Linux privilege restriction, secrets management, and Pod/Kubernetes policies to runtime monitoring and incident response. In this lesson, we distinguish **the identity of the application process**, **the privileges of the engine/runtime**, and **how the kernel maps UID/GID between the container and the host**.

A Dockerfile declaring `USER 10001:10001` is a useful step to reduce privileges, but **it does not mean the Docker daemon is running rootless**. Conversely, a rootless daemon can run a container that sees `uid=0(root)` inside; that UID 0 is typically mapped to an **unprivileged identity on the host**. These two statements do not contradict each other: they describe **two different security boundaries**. A proper configuration can combine both.

## 1. Learning Objectives

By the end of this lesson, learners will be able to:

1. Explain the differences between a **rootful engine**, a **rootless engine/runtime**, a **non-root application process**, and **user namespace remapping**.
2. Read `id`, `/proc/self/uid_map`, `/proc/self/gid_map`, and engine information to distinguish the **UID inside the container** from the **UID on the host** without relying on usernames.
3. Describe the roles of `/etc/subuid`, `/etc/subgid`, `newuidmap`/`newgidmap`, rootless networking, cgroup delegation, and storage when deploying rootless.
4. Compare rootless Docker, rootful Docker with `--user`, rootful Docker with `userns-remap`, rootless Podman, and Kubernetes Pod user namespaces.
5. Diagnose common errors related to bind mounts, privileged ports, cgroups, and access to the runtime socket based on evidence.
6. Choose appropriate defenses, recognize the **limitations** of rootless, and build both functional and security tests.

## 2. Opening Scenario: "We already set USER, why is there still risk?"

A DevSecOps team operates a CI machine to build and test containers. The Dockerfile for the `orders-api` service has:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /opt/orders
COPY . .
USER 10001:10001
CMD ["python", "app.py"]
~~~

When running `docker exec ... id`, learners see `uid=10001 gid=10001` and conclude: "The CI runner cannot touch the host with root privileges."

However, on the CI machine, Docker Engine may still be using a rootful daemon. If the CI account has unrestricted access to the Docker daemon socket, that account can issue container management requests through a **highly privileged daemon**, even when the application container runs as non-root.

These are two separate questions that must be answered independently:

- **What UID/GID does the application inside the container have?** Check `USER`, `--user`, or `runAsUser` and the actual runtime identity.
- **With what privileges is the component providing the API to create and manage containers running on the host?** Check the daemon/engine, socket, user namespace, and runtime information.

> **Initial Conclusion:** `USER 10001` reduces the privileges of the application process. **Rootless mode** aims to reduce the host privileges of the engine and related components. One property must not be inferred from the other.

## 3. Separating Three Identity Layers to Avoid Confusing Root

### 3.1. Layer A — Identity Inside the Container

A Linux process has a UID, GID, supplementary groups, and capabilities. UID 0 **within the corresponding namespace** is called root. UID 10001 is commonly a non-root application identity; usernames such as `app`, `node`, or `www-data` are just mapped names and do not necessarily correspond to the same numeric UID across images.

Ways to set the application identity:

~~~dockerfile
# Dockerfile: default value when running the image.
USER 10001:10001
~~~

~~~bash
# Docker: override the image's default user for a lab container.
docker run --rm --user 10001:10001 <image-lab> id
~~~

~~~yaml
# Kubernetes securityContext excerpt.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
~~~

These three approaches mainly specify **which identity the process runs with**. They do not automatically fix image/volume ownership, do not change Kubernetes service account permissions, and **do not indicate whether the runtime daemon runs under host root or not**.

### 3.2. Layer B — Identity of the Engine/Daemon on the Host

Traditional Docker Engine typically has a `dockerd` running with high privileges on the host; the daemon controls container creation via the runtime. **Rootless Docker** allows the daemon and related components to run under a host account other than UID 0, with support from user namespaces and helper tools.

Podman has a different architecture from the traditional Docker daemon: many tasks can run without a persistent management daemon. **Rootless Podman** executes work under an unprivileged host user identity. If the Podman API service/socket is enabled, the **user's socket** must still be managed securely; "daemonless" does not mean no API exists anywhere in the system.

### 3.3. Layer C — UID/GID Mapping Performed by the Kernel

A **user namespace** provides a mapping from UID/GIDs inside the namespace to UID/GIDs outside. For example, UID 0 inside a container can map to UID 1000 of a user account on the host.

~~~text
Without a separate user namespace (illustrative):
  Container UID 0     -> host UID 0
  Container UID 10001 -> host UID 10001

Rootless engine with UID mapping (illustrative example):
  Container UID 0     -> host UID 1000 (engine operator account)
  Container UID 1     -> an allocated UID in the subordinate range
  Container UID 10001 -> another UID belonging to the subordinate range
~~~

In practice, exact numbers depend on the mapping, nested namespaces, engine configuration, UID preservation options, and the kernel. Do not treat the example above as the mandatory default output of every Docker/Podman setup or every volume.

### 3.4. Diagram of the Two Boundaries

~~~mermaid
flowchart TB
  subgraph R["Host using rootful runtime"]
    A["Non-root CI account"] --> B["Daemon API/socket"]
    B --> C["Rootful daemon on host"]
    C --> D["App container: UID 10001"]
  end
  subgraph L["Host using rootless runtime"]
    E["Host account UID 1000"] --> F["Rootless engine / daemon"]
    F --> G["Container: UID 0 or UID 10001 in user namespace"]
    G --> H["Mapped to unprivileged UID on host"]
  end
~~~

The diagram illustrates the **difference in privilege models**; it does not imply that rootless automatically prevents all kernel attacks, all mounts, or all credential abuse.

## 4. Comparison Table: Four Non-Equivalent Mechanisms

| Approach | Engine/daemon on host | App UID in container | User namespace / host mapping | Primary improvement |
|---|---|---|---|---|
| **Rootful Docker, default root app** | Daemon typically root | May be UID 0 | Usually not remapped unless configured | No non-root benefit; should be avoided when unnecessary |
| **Rootful Docker + `USER`/`--user`** | Daemon **still root** | Non-zero UID | Does not automatically change mapping | Reduces direct privileges of the application process |
| **Rootful Docker + `userns-remap`** | Daemon **still root** | May be UID 0 in namespace | UIDs remapped to unprivileged range on host | Limits certain host filesystem impacts of container processes |
| **Rootless Docker** | Daemon under non-root host user | May be UID 0 **in container** or another UID | User namespace/rootless mapping | Reduces host privileges of both daemon and container compared to default rootful |
| **Rootless Podman** | Runs as unprivileged host user; typically no persistent daemon | May be UID 0 in container | User namespace; may support `keep-id` depending on config | Reduces host privileges of container creation/execution |
| **Kubernetes Pod `runAsNonRoot`** | **Not determined by this Pod field** | Non-root per Pod policy | Does not automatically enable user namespace | Reduces application process privileges at Pod level |
| **Kubernetes Pod user namespace** | Kubelet/CRI managed by node; not automatically rootless | Depends on `runAsUser`/image | Kernel remaps per configuration and runtime support | Isolates Pod UID/GIDs from host identity |

These scenarios can be **combined**. For example, rootless Docker + `USER 10001:10001`, or Kubernetes user namespaces + `runAsNonRoot: true`. Conversely, merely running `docker run --user 10001` is not a way to "enable rootless Docker".

**Key phrase during architecture review:** Ask specifically "*rootless of which component?*" — the daemon, the container process, the Pod namespace, or a build tool — instead of merely asking "is it rootless?".

## 5. User Namespace: The Key to Understanding Rootless

### 5.1. Two Mapping Tables

Linux exposes a process's UID/GID mapping via:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Each line typically has three columns:

~~~text
Starting ID in this namespace    Starting ID in parent namespace    count of IDs
~~~

An **illustrative** example, not a default result:

~~~text
# uid_map observed from a hypothetical namespace
         0       1000          1
         1     231072      65536
~~~

Interpretation:

- UID 0 in the namespace maps to UID 1000 in the parent namespace.
- UIDs from 1 onward within the defined range map into the subordinate range starting at 231072.
- Mapping tables in **nested** namespaces may require tracing multiple levels to find the UID on the initial host.

There is no rule that UID 10001 in every rootless container is always 241072. You must inspect the actual mapping of **that exact container/process**.

### 5.2. What Are Subordinate IDs?

The `/etc/subuid` and `/etc/subgid` files on many Linux distributions manage the UID/GID ranges **allocated for mapping** in user namespaces. Illustrative example:

~~~text
# /etc/subuid
devops:231072:65536

# /etc/subgid
devops:231072:65536
~~~

This indicates that user `devops` has a subordinate range under the host's administrative mechanism. Ranges must be allocated **without unintended overlap**, according to system policy. Verify the actual user/host/engine; do not copy example numbers directly to production.

Notes:

- Entries may use usernames or numeric UIDs depending on the tool/configuration.
- Having an entry **does not automatically enable** rootless mode.
- Overly broad account grants or overlapping mapped ranges create administrative issues; use supported user/subid allocation tools.
- When deleting accounts, rotating host images, or migrating data, consider ownership of files created under subordinate UID/GIDs.

### 5.3. Why Are `newuidmap` and `newgidmap` Needed?

On many Linux systems, utilities from UID mapping support packages such as `newuidmap` and `newgidmap` help configure UID/GID mappings under conditions where an unprivileged process cannot set up broad ranges on its own. These helpers have their own privilege mechanisms and must come from **trusted packages**.

**It does not mean** rootless completely avoids any setuid binaries on the system. Rootless Docker may rely on controlled setuid helpers to initialize namespaces, while the daemon/containers still run with restricted privileges by design.

Do not arbitrarily change helper modes or permissions in `/etc/subuid`/`/etc/subgid` based on unverified instructions. Misconfigured mappings can cause namespace creation failures, incorrect volume permissions, or an expanded host privilege surface.

### 5.4. The Limited Nature of UID 0 in a User Namespace

If a rootless container reports:

~~~text
uid=0(root) gid=0(root)
~~~

…then **that is root within the granted namespace**, which does not automatically make it host root. Capabilities, mounts, networking, and kernel permissions are checked relative to the **relevant namespace and resource**. For many host resources, the process only has the permissions of the unprivileged host UID or mapped subordinate UID.

However, this **is not an absolute security guarantee**:

- Certain operations inside the namespace can still harm data accessible to the host user.
- Kernel user-namespace implementations and subsystems may contain vulnerabilities.
- The host user running the engine may own its own credentials such as SSH keys, cloud tokens, or registry credentials.
- Shared mounts, file ACLs, devices, sockets, or external services can open additional impact paths.

Security assessments must evaluate **the host principal, data scope, and permissions outside the namespace**, not merely compare UID 0 vs. 10001 on screen.

## 6. Rootless Docker Is Not the Same as `userns-remap`

Both mechanisms involve user namespaces, but the privilege scope of the **daemon** differs:

| Attribute | Rootful Docker + `userns-remap` | Docker rootless mode |
|---|---|---|
| `dockerd` on host | Remains a rootful daemon | Runs under an unprivileged host user |
| Container user namespace | UIDs/GIDs are remapped | Engine/containers operate under rootless user namespaces |
| Daemon API/socket | Typically a rootful daemon API; access is highly sensitive | Typically a socket in the host user's runtime directory |
| Impact if a user with daemon API access is compromised | Can be very severe due to rootful daemon | More limited by host user permissions, though still able to read/modify that user's assets |
| Low ports, storage, cgroups | Generally close to default rootful, with remap constraints | May require rootless networking/storage/delegation solutions |
| Primary goal | Isolate workload UID/GIDs from the host | Reduce privileges of both the engine/daemon and management processes |

**Important:** `userns-remap` does not make the Docker daemon run with an unprivileged UID. If a CI account has unrestricted access to the socket of a rootful daemon using `userns-remap`, daemon API risk must still be evaluated separately.

In rootless Docker, the daemon and storage run under a host user, so **that account's own privileges** must be managed. The rootless engine account should not be a daily employee account holding extensive credentials/cloud privileges if the engine runs untrusted workloads.

## 7. Prerequisites for an Environment to Support Rootless

### 7.1. Pre-Conversion Checks

| Factor | Check Question | Consequence if Overlooked |
|---|---|---|
| Kernel/user namespace | Are unprivileged user namespaces supported/allowed by OS policy? | Engine fails to create namespaces or host policy denies it |
| UID/GID ranges | Does the host user have appropriate, non-overlapping subuid/subgid ranges? | Incomplete mapping, broken volume ownership |
| Mapping helpers | Are mapping utilities/capabilities from trusted versions present? | Initialization failure or risk from privileged helpers |
| Cgroups | Are cgroup v2 and appropriate delegation/systemd user session available? | CPU/memory/pids limits may not enforce as expected |
| Storage | Do the filesystem and driver support rootless overlayfs or solutions like fuse-overlayfs when needed? | Slow images/volumes or permission/operation errors |
| Networking | Are RootlessKit, slirp4netns, pasta, or network backends supported by the runtime version? | Differences in NAT/port publishing, DNS, and performance |
| Runtime socket | Does the user's socket have proper mode, owner, path, and lifetime? | Cannot connect to engine or control privileges exposed |
| Service lifecycle | Does Docker rootless daemon/systemd user or Podman service have the necessary startup mechanism? | Engine lives only during login session or is hard to operate |
| Observability and recovery | Are logging, auditing, metrics, updates, and backups appropriate for the rootless account? | Poor incident detection/recovery |
| Workload compatibility | Does the app require low ports, devices, host networking, mounts, or special kernel features? | Rootless fails requirements without redesign |

**Rule:** Consult documentation matching **the exact Docker/Podman version, kernel, distro, and virtualization environment**. A feature working on a laptop does not prove it is supported and suitable across all cluster nodes.

### 7.2. User Namespaces Have Their Own Administrative Cost and Risks

Allowing unprivileged user namespaces expands the ability to run rootless containers, but also makes kernel user-namespace functionality more accessible. Some hardened systems lock down this feature due to specific threat models.

Do not bypass OS policies just to turn on rootless. If a requirement to enable user namespaces conflicts with the host baseline, evaluate supportability, kernel updates/CVEs, LSM/seccomp policies, and make a formal risk decision.

### 7.3. Rootless Does Not Eliminate the Need for Kernel Patching

All containers still share the host kernel. Rootless can reduce the impact of many misconfigurations or daemon privilege abuses, but **it does not guarantee isolation from all kernel bugs**, nor does it replace updates, LSMs, seccomp, or network policies.

## 8. Checking a Docker Environment: Rootless or Just Non-Root?

The commands below are for a **host/lab with a Docker client** that the learner is authorized to query. They primarily read configuration details and do not change engine state.

### 8.1. Checking Which Engine the Client Connects To

~~~bash
docker context ls
docker context show

# On the engine pointed to by the current context:
docker info --format '{{json .SecurityOptions}}'
~~~

Docker can have multiple contexts: local rootful, local rootless, remote, or managed. Seeing a context named "rootless" **is not enough** to conclude the backing server is actually rootless; verify details from the server/daemon.

Typically `docker info` on rootless Docker reports a security option related to `rootless`, though the exact field and representation depend on the version. Do not rely on a single formatted string as invariant proof across every Docker release.

**Privacy note:** `docker context inspect` or CLI output may expose endpoints, hostnames, or socket paths. When sharing evidence, redact sensitive connection details and never post tokens/keys.

### 8.2. Checking the Daemon Socket

For rootful Docker Engine on Linux, the socket is typically at `/var/run/docker.sock` (often a symlink to `/run/docker.sock`). For rootless Docker, the socket is typically at `$XDG_RUNTIME_DIR/docker.sock`, for example:

~~~text
/run/user/1000/docker.sock
~~~

Only inspect metadata of an actually existing socket; do not open permissions on your own:

~~~bash
id
printf 'XDG_RUNTIME_DIR=%s\n' "$XDG_RUNTIME_DIR"

# Only use if XDG_RUNTIME_DIR is set and this file exists.
stat -c '%F %a %u:%g %n' "$XDG_RUNTIME_DIR/docker.sock"
~~~

Do not assume every socket under `/run/user/1000` is safe. **Any process permitted to connect** to the rootless daemon can affect containers, volumes, images, and assets controlled by **that host account**.

### 8.3. Checking Application Identity Inside the Container

Assuming an approved lab image is already loaded and includes `id` and `cat`:

~~~bash
# Replace <image-lab> with the lab image/digest; do not run unknown workloads.
docker run --rm --pull=never --user 10001:10001 \
  <image-lab> id

# Read mapping from the lab container environment, if cat is available.
docker run --rm --pull=never <image-lab> \
  cat /proc/self/uid_map
~~~

`--user 10001:10001` proves you **requested** a non-root process. To know whether the engine is rootless, you must still inspect `docker info` and verify the host-side socket/process. A container can be inside a user namespace via rootful `userns-remap` even when the app is non-root.

**Mental check:** If `id` outputs UID 10001 while the `dockerd` daemon is root on the host, this environment **is not rootless Docker**.

## 9. Rootless Docker Lab: Controlled Configuration and Verification

### 9.1. Preparing an Authorized Environment

Practice on a dedicated Linux VM or lab environment where rootless Docker has been approved by the administrator. Requirements:

- A dedicated non-UID-0 host account for the lab workload.
- User namespaces, subuid/subgid, and helpers configured properly per the documentation of the Docker version in use.
- Update path and rootless daemon configuration matching systemd/user services or the OS startup mechanism.
- A small vetted image pinned by digest if pulled from a registry.

**Do not run installation scripts downloaded from unverified sources**, do not disable production host user namespace policies, and do not modify `/etc/subuid` just to force an example to work.

### 9.2. Rootless Docker Installation Details

Per Docker documentation, a supported Linux environment can use the `dockerd-rootless-setuptool.sh` tool to install/run the daemon in a user session. Installation **modifies host/user configuration**, so the lab only outlines the verification framework:

~~~bash
# Run under a non-root account, on a prepared lab VM,
# only after cross-checking requirements for the Docker version.
command -v dockerd-rootless-setuptool.sh
command -v newuidmap
command -v newgidmap

# Observe user services only when the OS uses systemd.
systemctl --user status docker.service
~~~

Docker releases may instruct:

~~~text
dockerd-rootless-setuptool.sh install
docker context use rootless
systemctl --user enable --now docker
~~~

These are **names of operations capable of changing configuration or starting services**, not mandatory commands suggested to run blindly on the current machine. `docker context use` only changes the default client context; by itself it does not turn a rootful daemon into a rootless one. Systems without systemd or where a rootless daemon is provisioned by the organization have different operational workflows.

### 9.3. Verification After the Lab Environment Is Configured

~~~bash
docker context ls
docker --context rootless info --format '{{json .SecurityOptions}}'

# If the lab image has sh, id, and cat:
docker --context rootless run --rm --pull=never <image-lab> \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

If the context does not exist, the daemon is not running, or the image is not loaded, the command will report an error. Record the error in the lab report and investigate the **root cause**; do not change socket permissions to world-writable.

### 9.4. Running a Non-Root Application **on** a Rootless Engine

Once the rootless engine is operational, defense-in-depth can be combined:

~~~bash
docker --context rootless run --rm --pull=never \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  <image-lab> id
~~~

This is an example for checking identity and restriction flags; the lab image needs `id`. For real applications, verify writable directories, volumes, secrets, file execution permissions, liveness, and performance. **Rootless + non-root + dropped capabilities** provide multi-layered defense, but image signing/scanning, registry protection, credential control, and runtime monitoring are still needed.

## 10. Rootless Podman: Not Just Renamed Docker

Podman can run in rootful or rootless mode. In rootless mode, an unprivileged host user typically initializes containers via an OCI runtime within a user namespace.

Lab checks:

~~~bash
id
podman info --format '{{.Host.Security.Rootless}}'

# Inspect the rootless environment mapping using Podman-supported tools.
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

`podman unshare` creates an auxiliary namespace context for the command session and does not directly prove the mapping of **every container**. Output formatting depends on the Podman version. Verify the actual UID inside a specific container.

### 10.1. File Permission Issues with Bind Mounts

Podman offers the `--userns=keep-id` mapping mode on supported versions/platforms, which maps the host user's UID/GID into the container according to that mode's semantics. It can be convenient when the user needs to edit files in a host workspace from a container, though it does not mean every UID in the image gets the desired mapping.

Concept:

~~~bash
# Illustration for rootless Podman on a lab VM with an approved image.
podman run --rm --userns=keep-id \
  --volume "$PWD/lab-work:/work:Z" \
  <image-lab> id
~~~

The `:Z` suffix is an SELinux relabeling option on supported environments and can **change the security label of the host path**. Do not use `:Z` on shared/production workspaces or OSes without SELinux without understanding the impact. For example, create `lab-work` beforehand and verify the container has appropriate permissions for the data.

**Do not treat** Podman's `--userns=keep-id` as an equivalent option across all Docker engines; userns syntax and semantics differ across products and versions.

### 10.2. Podman Service/Socket

Podman usually does not need a persistent root daemon for routine CLI commands; however, when the API service/systemd socket activation is enabled, the user's endpoint may reside under `$XDG_RUNTIME_DIR/podman/`. Anyone permitted to connect to the API service can control workloads within Podman's host identity scope, so the socket requires appropriate owner/mode/ACL and isolation.

## 11. Kubernetes: Non-Root Pod and Pod User Namespace Are Two Different Things

### 11.1. `runAsUser`/`runAsNonRoot` Does Not Make Kubelet Rootless

In Kubernetes, a Linux Pod can be configured with:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
~~~

This is an identity policy for **processes inside the Pod**. It does not say whether kubelet or the CRI runtime on the node runs under host UID 0, nor does it automatically create a user namespace for the Pod.

On the other hand, a user namespace for a Pod in Kubernetes can be expressed via `spec.hostUsers: false` on supported versions/platforms. This configuration aims to separate the Pod's UID mapping from the host; **it does not mean kubelet/containerd/CRI-O has become a rootless engine**.

### 11.2. Illustrative Manifest Combining Both Layers

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-userns-lab
  namespace: demo
spec:
  # Only use if the cluster version, CRI, and node OS support Pod user namespaces.
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.org/team/orders-api@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temporary
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 64Mi
~~~

**Explanation:**

1. `hostUsers: false` requests a user namespace for the Pod per the API and support of the running cluster. Whether the feature is available, enabled by default, and volume-compatible depends on **Kubernetes version, CRI, kernel, and node OS**; do not use this manifest to claim every cluster can run it.
2. `runAsUser: 10001` and `runAsGroup: 10001` set the process identity **inside the namespace**, without directly guaranteeing a fixed host UID.
3. `allowPrivilegeEscalation: false`, `drop: ["ALL"]`, and seccomp help reduce additional privileges; they do not replace user namespaces, DAC, or network policies.
4. `readOnlyRootFilesystem` restricts writes to the rootfs; `emptyDir` provides a temporary writable area; data is not persistent after the Pod is deleted.
5. `automountServiceAccountToken: false` is appropriate if the app does not need the Kubernetes API. If it does, design dedicated RBAC.

**Accurate distinction:** Kubelet/CRI may still run under the node's privileged model. A Pod user namespace **limits the identity mapping of workload processes**, rather than making the entire control plane or node rootless.

### 11.3. Questions Before Enabling on a Real Cluster

- Which Kubernetes version, feature gates, and runtime conditions support the field?
- Do the kernel, container runtime, and filesystem have suitable UID/GID mapping capabilities?
- What restrictions apply to volume types, CSI drivers, image layers, hostPath, and SELinux/AppArmor?
- Are there privileged Pods or agents needing host filesystem access whose behavior would be altered by user namespaces?
- Are admission policies, Pod Security Standards, and monitoring components compatible?
- After rollout, what are the **actual** UID/GID/ownership and file permissions inside the Pod?

Do not use `hostUsers: false` to fix a PVC permission error without verifying storage driver support and understanding the mapping.

## 12. Storage and Bind Mounts: Where UID Mapping Shows Most Clearly

### 12.1. Why Can an Image with Correct `chown` Still Fail to Write to a Volume?

Suppose an image creates `/var/lib/orders` owned by `10001:10001`. When bind-mounting a host directory to that exact path, data and metadata on the host **obscure** the image directory. With a rootless engine, file IDs inside the mount may map differently from IDs inside the image, depending on the namespace and filesystem.

~~~text
In image:
  /var/lib/orders owner 10001:10001, mode 0750

Host directory:
  /srv/lab-orders owner 1000:1000, mode 0750

Rootless container:
  /var/lib/orders -> bind mount of /srv/lab-orders
  Internal UID 10001 may not have a host mapping matching owner 1000.
~~~

Therefore, a process inside the container may report `EACCES` even though it previously ran fine on the image's filesystem.

### 12.2. Safe Remediation Steps

1. Check `id` inside the container and `uid_map`/`gid_map` of that exact process.
2. Check owner/mode/ACL of the **host directory and parent directories**.
3. Determine whether it is a bind mount, managed volume, or CSI/PVC; check whether the filesystem supports idmapped mounts or appropriate ownership adjustment.
4. If shared writable data is needed, design stable groups/ACLs/mappings instead of opening mode `0777`.
5. For Podman, consider `keep-id`/user namespace options supported by your version; for Docker/other rootless setups, use storage/ID mapping mechanisms described in official documentation.
6. After fixing, verify **both valid read/write access and expected denials**, and test the application across restarts/upgrades.

### 12.3. Avoid `chown -R` on Out-of-Scope Data

Changing the entire ownership of a persistent mount to a subordinate ID range can break permissions for host users, backup agents, other services, or rootful containers using that data. Never run `sudo chown -R` on multi-user workspaces or production PVCs just to "make rootless work".

In enterprise environments, it is better to standardize provisioning/storage ownership, UID strategy, and change mechanisms with review and rollback.

### 12.4. Rootless Storage Also Holds Data Requiring Protection

Rootless Docker typically stores daemon state in the host user's data directory (e.g., `~/.local/share/docker` under appropriate defaults), and runtime sockets/PIDs in `$XDG_RUNTIME_DIR`. Rootless Podman has its own data/config paths per `XDG` and configuration.

**Do not treat user directories as low-importance areas**:

- Images/layers may contain private artifacts or mistakenly embedded secrets.
- Named volumes may hold business data.
- Registry credentials may reside in client config, credential helpers, or user credential stores.
- Deleting a home directory, changing UID/GID, cleanup jobs, or quotas can destroy images/volumes/daemon state.

Use a **dedicated service account for the rootless runtime**, restrict granted credentials, enforce quotas/backups/retention, and maintain a clear host replacement procedure.

## 13. Networking: Rootless Does Not Possess All Host Network Privileges

### 13.1. Network Handling Can Differ from Rootful

Rootless engines often use user-mode networking or helpers such as **RootlessKit**, **slirp4netns**, or **pasta** depending on engine, version, and configuration. This affects:

- Port publishing from host to container.
- DNS resolution, MTU, routing, latency, and throughput.
- Visibility of the client's true source IP address.
- Semantics of certain network mode options, including `host`, on a rootless stack.
- Connectivity to services bound only on loopback, IPv4/IPv6, UDP, and proxies/VPNs.

Do not copy a rootful network design to rootless without testing. **Rootless does not replace firewalls and NetworkPolicies**; applications can still make outbound connections within their allowed network scope.

### 13.2. Privileged Ports Below 1024

On Linux, binding low ports such as 80/443 may be subject to restrictions related to `CAP_NET_BIND_SERVICE` and sysctls governing the unprivileged port threshold. With rootless port forwarding, the ability to publish low ports depends on the helper/kernel/configuration.

**Preferred option for web applications:** Listen on a high port such as 8080/8443 inside the container, and expose TLS/port 443 via a managed reverse proxy/ingress/gateway with appropriate privileges.

Do not elevate helper privileges, lower `net.ipv4.ip_unprivileged_port_start` across the host, or run a root daemon solely to switch from 8080 to 80; those changes alter the system's privilege surface and require their own threat model.

### 13.3. Observing Network Ports and Host User

In a lab VM, when authorized:

~~~bash
# Observe ports currently open on the host; adapt as appropriate for the OS.
ss -lntup

# Check the user ID operating the rootless daemon.
id
~~~

Interpret results alongside the engine's network backend. Do not conclude that a rootless container's port is unreachable from external networks simply because the daemon does not run as root — a published port can still listen on the host and accept connections from other machines.

## 14. Cgroups, Resources, and Service Lifecycle

Rootless is not only about UIDs. An engine run by an unprivileged user can be restricted from writing/configuring cgroups when the host does not grant proper **cgroup v2 delegation**. Consequences:

- Certain CPU, memory, or pids limits are not enforced as in rootful mode, or the engine warns that they are unsupported.
- Metrics/accounting may differ between systemd-based OSes and others.
- A rootless daemon may terminate with the login session if service lifecycle is not properly managed.

### 14.1. Checking Cgroups Without Modifying the Host

~~~bash
cat /proc/self/cgroup

# If the host uses systemd:
systemctl --user status

# Docker daemon reports cgroup info on the selected engine.
docker info --format 'CgroupVersion={{.CgroupVersion}} Driver={{.CgroupDriver}}'
~~~

Client/daemon output depends on version and permissions; do not assume a warning is a security flaw, nor ignore non-enforced limits. When deploying resource-sensitive workloads, **empirically verify** limit enforcement and engine warnings.

### 14.2. Rootless Daemon in a Systemd User Session

Many rootless Docker deployments manage the daemon with `systemctl --user`. If the service must survive logout and run after boot, service lifecycle mechanisms such as user lingering may be needed per OS guidance.

**Note:** Enabling lingering keeps user services alive outside login sessions, changing host operational state. Perform this only for service accounts with an owner, monitoring, and approved permissions; do not use a personal account containing sensitive credentials as a long-lived rootless runner.

### 14.3. Designing Resource Limits

Rootless **does not mean** resources are tightly bounded. Even a non-root container can exhaust CPU, RAM, disk, I/O, or network, impacting the host user or co-located workloads.

Monitor effective cgroups, quotas, image/volume disk usage, process counts, and logs; use CI timeouts, concurrency limits, and namespace/resource isolation where appropriate.

## 15. Rootless Security Under the Defense-in-Depth Model

### 15.1. Which Risks Does Rootless Reduce?

In a rootful daemon scenario, an account allowed to control the daemon can wield massive influence over the host. Switching the engine to rootless can **reduce the host privileges held by the daemon and the containers it spawns**, especially when user namespaces isolate container UID 0 from host UID 0.

This reduces the **blast radius** compared to rootful in many cases, rather than guaranteeing a process cannot cause harm.

### 15.2. Risks Rootless Does Not Solve

| Risk | Why It Still Exists | Additional Controls |
|---|---|---|
| Malware in images/dependencies | Rootless only restricts certain privileges; it does not evaluate code trustworthiness | Signing/verification, digest pinning, CVE/SBOM scanning, build provenance |
| Secret theft inside the container | Applications must read secrets to operate | Minimal secret scope, rotation, no secrets in images/logs |
| Access to the rootless daemon socket | Any actor with socket access can manipulate workloads within the host user's scope | Proper owner/mode/ACL, no indiscriminate socket sharing, auditing |
| Host user credential exposure | The daemon/containers run under a specific host principal that may hold credentials | Dedicated service account, restricted cloud/registry creds |
| Kernel/user namespace vulnerabilities | All containers share the host kernel | Patch kernel/runtime, seccomp/LSM, reduce kernel surface |
| Arbitrary port binding or egress | Non-root does not stop an app from sending data over permitted network paths | Firewall, network policy, proxy/egress controls |
| Incorrect file/volume permissions | User namespaces and bind mounts can map IDs inconsistently | Scoped owner/GID/ACL, ID strategy, and mount policy |
| Resource exhaustion | Non-root processes can still consume CPU, RAM, I/O | Actually enforced cgroup limits, quotas/monitoring |
| Overly broad Kubernetes/cloud API rights | RBAC and identity are independent of host UID | Least-privilege ServiceAccount/role, admission, auditing |
| Risks from sharing a single host user | Multiple rootless workloads under the same user can read that user's assets | Separate principals or nodes if stronger tenant boundaries are required |

### 15.3. Do Not Equate Rootless with a Strong Multi-Tenant Sandbox

Rootless is a useful protective component, but **it does not by itself establish a sufficiently strong security boundary between mutually hostile tenants** if all workloads share the same host user, data, socket, network, and kernel. For mutually untrusted workloads at high risk, evaluate node isolation, virtual machines/sandboxed runtimes, or additional tenant-separation models.

### 15.4. `privileged` and Rootless

In a rootless engine, options like `--privileged` can significantly alter privileges within the container/namespace context and drop certain default restrictions, though **it does not automatically grant host UID 0** if the rootless mechanism operates properly. Do not treat `--privileged` as safe when running rootless; it weakens multiple control layers.

For standard workloads, prefer **non-privileged**, dropped capabilities, `no_new_privileges`, read-only rootfs, restricted devices/mounts, and network policies.

## 16. Evidence-Based Rootless Troubleshooting

Do not fix errors by running `sudo chmod -R 777`, adding users to the `docker` group, or switching to rootful to "make the error go away" without understanding the root cause.

| Symptom | Plausible Hypothesis | Evidence to Inspect | Proper Remediation |
|---|---|---|---|
| Cannot create user namespace, `Operation not permitted` | Kernel/LSM/sysctl blocks it or rootless prerequisites unmet | Kernel, userns support, audit denials, engine logs | Check OS policy; deploy on a supported and approved host |
| `newuidmap`/`newgidmap` or mapping range error | Missing helper/subuid/subgid or unsuitable range | User UID, mapping entries, helper version | Allocate subids properly through administrative workflow |
| Cannot connect to Docker daemon | Wrong context/`DOCKER_HOST`, missing socket, stopped user service | `docker context ls`, socket path/owner, user service status | Connect to the right daemon, start via proper procedure, do not loosen socket mode |
| App sees UID 0 but cannot read host file | Different user namespace mapping/ACL/mount | `id`, `uid_map`, `stat` on host file | Design proper mapping and volume permissions |
| Non-root app cannot write to bind mount | Misaligned owner/GID/subuid mapping, RO mount, or LSM | File/dir mode, mount, ACL, errno | Provision least-privilege permissions on the exact path |
| Cannot publish port 80 | Privileged port/port-forward restriction | Port config, helper/runtime logs, host sysctl | Use 8080 + ingress/reverse proxy; do not open host privileges broadly |
| Cannot use overlayfs storage | Kernel/FS/driver lacks required rootless support | Storage driver, filesystem, kernel, logs | Use a supported driver or suitable host/node OS |
| Cgroup limit has no effect | Missing cgroup v2 delegation/appropriate driver | Docker/Podman info, systemd user/cgroup, metrics | Configure official delegation, test limits |
| Container stops when user logs out | User service lifecycle tied to session | systemd user state, logs, login/session policy | Use a managed service account/lifecycle |
| `permission denied` reading secret | Secret owner/group/mount differs from mapped ID | Process ID map, mode, mount policy | Provision secret to the right identity; avoid world-readable permissions |

### 16.1. Distinguishing Errors by Errno

- `EACCES`/`EPERM`: may stem from DAC/ACL, LSM, capabilities, namespaces, or API policy — must verify.
- `EROFS`: read-only filesystem or mount; changing `chmod` will not make the mount writable.
- `ENOENT`: path/socket does not exist, wrong context, or helper not installed; do not assume missing permissions by default.
- `ENOSPC`: out of space/inodes/quota; rootless user storage can hit this even when file permissions are right.

### 16.2. Minimal Verification Command Set

~~~bash
# Host: identity and user data area.
id
printf 'HOME=%s XDG_RUNTIME_DIR=%s\n' "$HOME" "$XDG_RUNTIME_DIR"

# Docker: actual engine in use.
docker context show
docker info --format '{{json .SecurityOptions}}'

# Kernel mapping of the current process (on host or container).
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Commands run **on the host** may show different mappings from those run **inside a container**. Clearly annotate the execution context in reports, otherwise readers can easily draw wrong conclusions.

## 17. Design Scenario: Multi-Project CI Runner

### 17.1. Requirements and Assets

An organization wants to build a runner to test container images across multiple projects. The runner must:

- Build/pull images from an approved registry, authenticating with an appropriate scope.
- Run tests without host devices or privileged mode.
- Write build artifacts in an isolated workspace and clean up on schedule.
- Collect logs/audits, and limit CPU/memory/disk and network.

If all projects are permitted to send unrestricted commands to **a single rootful Docker daemon**, control over the daemon could far exceed testing needs and impact the host.

### 17.2. Options

| Option | Benefits | Trade-offs to Address |
|---|---|---|
| Shared rootful Docker daemon | High compatibility in familiar environments | High-privilege API, risk of jobs affecting host/each other; unsuitable for untrusted jobs |
| Rootless Docker with dedicated host service user | Reduces daemon host privileges, convenient for some jobs | Storage/network/cgroups, socket scope, host user credential permissions, multi-tenant isolation |
| Per-user rootless Podman | Does not require a persistent root daemon; limited host privileges | CLI/build workflow compatibility, volumes/networks, service lifecycle |
| Ephemeral VM/node running rootless or sandboxed runtime | Stronger isolation between jobs/tenants and node can be destroyed after task | Resource overhead, bootstrapping, caching, image/credential management |
| Non-root Kubernetes Job + user namespace where supported | Pod/namespace policy, quotas, admission, scheduling | Kubelet/CRI still follow node model; `hostUsers` support depends on cluster, node/tenant risks remain |

**Conditional recommendation, not absolute:** If projects have **different trust levels**, a rootless engine should be one protective layer **inside an appropriate job isolation boundary** (e.g., ephemeral VM/node), not an excuse for all jobs to share the same host account and long-lived secrets.

### 17.3. Security Flow from Source to Runtime

~~~mermaid
flowchart LR
  A["Reviewed source"] --> B["Build in isolated runner"]
  B --> C["SBOM + scan + provenance signing"]
  C --> D["Least-privilege registry"]
  D --> E["Test non-root in rootless engine"]
  E --> F["Runtime policy + logging"]
  F --> G["Clean workspace/credentials, recycle runner"]
~~~

When supported by the pipeline, control **both the input image source and the daemon/socket**. A rootless build runner does not automatically prevent build code from reading a registry token placed in the job environment.

## 18. Exercises: Distinguishing Models Using Evidence

Labs use a dedicated VM or lab host, dummy data, and approved images. Do not attempt to mount production sockets/credentials or open permissions on real hosts to prove a risk.

### Lab A — Classify Four Scenarios

Given:

| Environment | Observed Facts | Question |
|---|---|---|
| A | Dockerfile `USER 10001`, `dockerd` host UID 0, no `userns-remap` | Is there a rootless engine? |
| B | Rootful Docker with `userns-remap` enabled, `dockerd` host UID 0, container sees UID 0 | Is this rootless or workload remapping? |
| C | Docker daemon runs under host UID 1100, container sees UID 0 mapped to host UID 1100 | Rootless engine? Non-root app inside container? |
| D | K8s Pod `runAsUser: 10001` and `hostUsers: false`, kubelet/node CRI still runs under rootful config | Non-root Pod? User namespace? Rootless kubelet? |

**Answers:**

1. A: **Not rootless**; only non-root application.
2. B: **Not a rootless daemon**, only user namespace remapping for containers managed by a rootful engine.
3. C: Rootless engine based on facts; the application **may still be UID 0 inside the container**. This UID 0 is mapped to host UID 1100; further check capabilities/mounts/engine info.
4. D: Non-root Pod and requests a user namespace if supported by the cluster; **insufficient grounds to call kubelet/CRI rootless**.

### Lab B — Reading `uid_map`

Given a dummy file:

~~~text
         0       1001          1
         1     300000      65536
~~~

Questions:

1. Which UID in the parent namespace does UID 0 in the namespace map to?
2. Which UID does UID 1 in the namespace map to?
3. Which UID does UID 10001 map to if it falls within the range of the second line?
4. Why is it impossible to conclude from this file alone whether the daemon has host root privileges?

**Answers:** UID 0 → 1001; UID 1 → 300000; UID 10001 → 310000 per `300000 + (10001 - 1)`. However, the mapping table belongs only to **the observed process/namespace**. Other daemons may run in another namespace or under a different host UID. You must cross-check the daemon identity, socket, and engine context.

### Lab C — Inspecting Rootless Docker and Non-Root App Separately

In an environment with two managed engines/contexts:

~~~bash
docker context ls

# Read security options separately for each existing context.
docker --context default info --format '{{json .SecurityOptions}}'
docker --context rootless info --format '{{json .SecurityOptions}}'
~~~

Example contexts **may not exist** in your lab; replace with actual names. Then run a lab image with `id`/`cat` to record:

| Engine/context | Daemon host UID | UID in container | `uid_map`/`gid_map` | Conclusion |
|---|---|---|---|---|
| `<context-A>` | `<number>` | `<number>` | `<mapping>` | Rootful/rootless? |
| `<context-B>` | `<number>` | `<number>` | `<mapping>` | Non-root app? |

If you lack permission to inspect host processes or the engine is remote, explicitly note the observation limitation. Do not infer the daemon UID from the Docker client's UID.

### Lab D — Analyzing a Bind Mount Error

Suppose:

~~~text
Host user of rootless engine:   UID 1000, GID 1000
Container application:          UID 10001, GID 10001
Host mount directory:           owner 1000:1000, mode 0700
Container /work:                bind mount to host directory
Error:                          Permission denied when creating /work/output.json
~~~

List at least **four verification steps** before changing permissions and **two remediation options**:

- Check process UID/GID and `uid_map`/`gid_map`.
- Check host directory owner, mode, ACL, parent directories, read-only mount, and LSM.
- Inspect rootless storage/mount mapping, engine, and filesystem.
- Verify whether the workload needs to write to the same host directory or can use a separate volume.

**Hint:** You can design an appropriate mapped mount/group/ACL according to engine capabilities, or use a dedicated volume for the container's UID; with rootless Podman, `keep-id` is an option in some situations. **Do not** open `0777`, `chown -R` on a shared workspace, or run a rootful engine just to suppress the error.

### Lab E — Reviewing Runner Privileges

Requirement: The runner executes tests from **not fully trusted** projects, has a pull-only registry token, and does not need to call the Kubernetes API.

Evaluate the following table:

| Control | Design X | Design Y |
|---|---|---|
| Engine | Shared rootful Docker socket | Rootless engine under a dedicated host service user |
| App | `USER 10001` | `USER 10001` |
| Registry token | Shared push/delete token across all jobs | Pull-only, per-job, short-lived |
| Storage | Long-lived shared host workspace | Isolated workspace, cleanup and disk quota |
| Network | No egress policy | Egress restricted to test needs |
| Lifecycle | Indefinitely reused node | Recreated runner/node |

**Hint:** Y significantly reduces several attack paths, but you must still verify how the rootless engine/namespace operates, protect the socket, enforce cgroup limits, and patch the kernel. For mutually untrusted jobs, evaluate **isolation beyond rootless**.

### Lab F — Building a Decision Matrix

Select one workload from:

1. Normal HTTP Web API, running UID 10001, needing no host devices.
2. Agent controlling the container runtime on the host with administrative privileges.
3. Build runner executing code from multiple customers/teams.
4. A Kubernetes Pod requiring a specific PVC/CSI and running on a node where user namespace support is unverified.

For each workload, fill in:

| Question | What to Record |
|---|---|
| Rootless of **which component**? | Engine/daemon, container process, Pod namespace, or build tool |
| Minimum privileges app needs? | UID/GID, capabilities, mounts, network, secrets |
| Host principal risks? | Credentials, socket, volumes, home directory, cloud IAM |
| Technical dependencies? | Kernel/userns, subuid/subgid, CNI/CSI, storage, cgroups, ports |
| Acceptance tests? | App works, unauthorized access denied as expected, audit and performance |
| Rollback? | Return to approved environment without arbitrarily opening host privileges |

A decision that merely states "enable rootless" without explaining identity boundaries, volumes, and compatibility is **insufficient**.

## 19. Identifying Common Misconceptions

| Incorrect Statement | Accurate Correction |
|---|---|
| "`USER app` in Dockerfile means Docker daemon is rootless." | `USER` only sets the default UID/GID for the image process; the daemon may still be rootful. |
| "`docker run --user 10001` eliminates all host risks." | Runtime socket, daemon, kernel, mounts, and host credentials still require control. |
| "Container shows `uid=0`, so it definitely has host root." | UID 0 can be mapped to an unprivileged host UID inside a user namespace. |
| "Rootless means the application inside must be non-root." | The app can be UID 0 inside the container's namespace; separate the two choices. |
| "`userns-remap` makes the Docker daemon non-root." | The daemon remains rootful in this approach. |
| "Kubernetes `runAsNonRoot` enables user namespaces." | It checks process identity; it does not automatically set up UID/GID mapping. |
| "`hostUsers: false` means kubelet is rootless." | It requests a Pod user namespace where supported; it does not change node daemon privileges. |
| "Rootless lets users read any host file because the container has root." | The kernel maps identity and checks host permissions; namespace root is not host root. |
| "Rootless does not need `newuidmap`/`newgidmap` because it uses no setuid." | Some implementations use controlled mapping helpers; follow actual requirements. |
| "Rootless never gets volume permission errors." | ID mapping, DAC/ACL, mounts, and storage can still deny access. |
| "Rootless cannot open public ports or send data outbound." | Port forwarding/egress can still work; network policies remain necessary. |
| "Rootless automatically restricts CPU/RAM completely." | Cgroup/delegation and verification of actual limit enforcement are needed. |
| "A rootless socket is safe because there is no root daemon." | Anyone controlling the socket holds the privileges of the host user running the engine; still very sensitive. |
| "Using `--privileged` in rootless is completely harmless." | It can drop many in-namespace restrictions; avoid it for normal workloads. |
| "Rootless replaces image signing, SBOM, CVE scanning, and registry protection." | Rootless is a runtime privilege-reduction layer; it does not evaluate artifact trustworthiness. |
| "A single shared rootless daemon is sandbox enough for all tenants." | Workloads sharing a user/engine/socket still share assets and kernel; extra isolation is needed. |

## 20. Deployment and Verification Checklist

- [ ] Clearly distinguish container **process UID**, **daemon host UID**, and **UID/GID mapping**.
- [ ] Verify the engine/context is genuinely rootless via server info and host state, not just context name.
- [ ] Check `/proc/self/uid_map`/`gid_map` in the **exact process/namespace** and distinguish internal from host mapping.
- [ ] Use a dedicated rootless service account; restrict cloud/registry credentials, home directory, and socket access.
- [ ] Allocate subuid/subgid without unintended overlap; keep mapping helpers updated from trusted sources.
- [ ] Permit kernel/user namespaces in accordance with the threat model and current host patches.
- [ ] Test storage driver, bind mounts, SELinux/AppArmor, and idmapped mounts (if used) per OS/runtime.
- [ ] Verify cgroup resource limits, disk quotas, and daemon lifecycle on hosts using systemd or other managers.
- [ ] Test published ports, DNS, networking backend, egress, and performance; do not open low-port binding privileges across the host.
- [ ] Inside containers, still use non-root where appropriate, drop capabilities, `no-new-privileges`, read-only rootfs, and scoped volumes.
- [ ] On Kubernetes, do not confuse `runAsNonRoot`, `hostUsers`, and kubelet/CRI privileges; check version/feature/runtime/CSI.
- [ ] Do not mount host runtime sockets into regular workloads; audit who can connect to rootful/rootless sockets.
- [ ] Pin images by digest, verify provenance/signatures, generate SBOMs/scan CVEs, and control registry sources.
- [ ] Keep Secrets/RBAC/cloud IAM minimal; rootless does not permit skipping credential audits.
- [ ] Have metrics/logs/alerts for the engine, containers, systemd user service, namespace errors, storage, and network.
- [ ] Ensure recovery procedures do not rely on `chmod 777` or wholesale fallback to privileged/rootful.
- [ ] For CI/multi-tenant setups, evaluate principal/node/VM isolation alongside rootless, managing runner lifecycle and short-lived credentials.

## 21. Summary

**Running an application as a non-root user** answers *"which UID/GID does the process inside the container hold?"*. **Rootless runtime/engine** answers *"what host privileges can the component creating/managing containers use?"*. **User namespace** answers *"which identity in the parent/host namespace does the kernel map the container's UID/GID to?"*. Meanwhile, **userns-remap** is a way to change container mapping while the managing daemon may still be rootful.

These concepts **can be combined but do not replace one another**. A sound configuration for standard workloads can combine a rootless engine where appropriate, non-root processes, dropped capabilities and `no-new-privileges`, properly permissioned mounts/volumes, enforced cgroup and network policies, along with secrets/registry protection and monitoring. Choices must rest on **threat models, OS/runtime/Kubernetes supportability, and test results**, not solely on a `USER` line in a Dockerfile or `id` output.

## References for Version Cross-Checking

1. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): architecture, host requirements, daemon/socket, systemd, and feature limitations.
2. [Docker — Isolate containers with a user namespace](https://docs.docker.com/engine/security/userns-remap/): differences between container user namespace remapping and rootful daemon.
3. [Dockerfile reference — USER](https://docs.docker.com/reference/dockerfile/#user): image default UID/GID and build/run behavior.
4. [Docker Engine — Running containers](https://docs.docker.com/engine/containers/run/): `--user`, capabilities, security options, networking, and mounts.
5. [Podman — Official Documentation](https://docs.podman.io/): rootless, user namespaces, `keep-id`, networking, storage, and service/socket.
6. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping and privilege scope in user namespaces.
7. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): subordinate UID ranges allocated to users.
8. [Linux man-pages — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): subordinate GID ranges.
9. [Kubernetes — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): how Pod user namespaces work and version-specific support conditions.
10. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `runAsNonRoot`, and Linux privilege reduction.
11. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container security across lifecycle, host, runtime, image, and registry.

> **Technical Scope:** Examples primarily apply to Linux. Details of user namespaces, rootless networking, cgroup delegation, overlay storage, socket locations, and `hostUsers` may vary by Docker/Podman version, Kubernetes, kernel, distro, and CSI/CNI. Only operate on authorized systems; for production, verify vendor documentation, runtime capabilities, process/host evidence, and a rollback plan before switching.
