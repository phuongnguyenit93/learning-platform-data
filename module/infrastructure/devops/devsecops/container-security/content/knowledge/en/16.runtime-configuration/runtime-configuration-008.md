# Avoiding Mounting the Docker Socket and Sensitive Host Directories

## Learning Objectives and Context

Within the **Runtime Configuration** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson answers a crucial question: **why can adding just one misplaced volume mount erase most security boundaries between a container and its host?** An application running with `USER 10001`, dropped Linux capabilities, and seccomp can still cause severe impact if granted **the Docker daemon management socket** or **host paths holding keys, credentials, node configs, or sensitive data**.

This lesson focuses on two commonly misunderstood privilege grants:

1. **Mounting a control-plane socket** like `/var/run/docker.sock`: this grants permission to send requests to the container engine control API, **not merely a file to read**. With a default rootful daemon, access to the Docker Engine socket effectively grants administrative authority approaching root on the host running the daemon.
2. **Bind mounts / Kubernetes `hostPath` to the host filesystem:** exposes part of the **host machine** to reads and/or writes from inside the container. Even `readOnly` can leak passwords, private keys, API tokens, and metadata; writable mounts can alter host configs, data, or container runtime files.

This is a **defensive lesson** and does not demonstrate container escapes or Docker API exploitation. Risky examples are marked **DO NOT RUN**, avoiding commands that create privileged containers, write host files, read real secrets, or abuse the Docker daemon to break isolation. The labs use **harmless test fixtures, manifests intentionally rejected by admission, and read-only audit commands** on authorized machines/namespaces.

After this lesson, learners can:

- Explain the boundary **container process → UNIX socket → Docker daemon → host/other containers** and why `:ro`, non-root UID, or `privileged: false` are insufficient when a process can invoke administrative APIs.
- Distinguish standard bind mounts, named volumes, `tmpfs`/`emptyDir`, PVCs, projected Secrets/ConfigMaps, and Kubernetes `hostPath`; understand `readOnly` caveats/risks.
- Recognize sensitive paths such as **Docker/containerd/CRI-O sockets, `/etc/kubernetes`, `/var/lib/kubelet`, `/etc/shadow`, `/root/.ssh`, `/home/*/.aws`, `/proc`, `/sys`, `/dev`, and credential stores** on real systems.
- Spot Docker Compose, `docker run`, Deployment, DaemonSet, and Pod manifests with improper sockets, `hostPath`s, host-level namespaces, or mount propagation.
- Design alternatives for CI builds, log collection, configuration, storage, and diagnostics **without mounting host sockets into app workloads**.
- Apply Pod Security Admission `restricted`, admission policies blocking `hostPath`, Docker daemon hardening, least-privilege identity, seccomp, and threat-model-driven secrets management.
- Verify both **what must be allowed** and **what must be denied**, and build inventories, CI gates, and incident response plans when host sockets are improperly exposed.

> **Core principle:** A volume mount is a **capability**. For an administrative UNIX socket, the capability lies in the **API calls** a process can send; for a host directory, the capability lies in **the bytes/paths it can read, write, or manipulate**. Never judge safety solely from a mount's name, `readOnly` flag, or non-root process UID.

## 1. Security Boundary: Container Filesystems Are Not Host Filesystems

### 1.1. Mounts Change the Resource Set Visible to a Process

A Linux container normally runs in isolated namespaces with a root filesystem built from OCI image layers and a writable layer. Yet Docker/Kubernetes can **attach paths external to the container** into the process's filesystem namespace. Mounted targets can be host directories, Docker-managed named volumes, block/PVC storage, projected Secrets, sockets, or virtual filesystems. Effective access depends on **runtime, UID/GID, user namespaces, mount flags, Linux DAC/ACLs, LSMs, capabilities, and the actual backend filesystem**.

```mermaid
flowchart LR
    HOST[Host node filesystem and services]
    IMG[OCI image rootfs]
    P[Container process UID 10001]
    IMG --> P
    HOST -->|bind mount /host/data| DATA[Mounted directory in container]
    HOST -->|bind mount /var/run/docker.sock| SOCK[Docker control socket in container]
    DATA --> P
    SOCK --> P
    P -. possible API access if socket permissions permit .-> D[Docker daemon]
    D -->|rootful host management authority| HOST
```

Two containers running the identical image digest with different `volumes`, `securityContext`, or node privileges **have different security postures**. Scanning images with Trivy/SBOMs or signing with Cosign **does not reveal runtime host mounts**, as mounts are normally declared in Compose/Pod manifests or injected by orchestrators.

### 1.2. Volume Types Are Not Equivalent

| Type | Primary source | Scope and inspection points |
| --- | --- | --- |
| **Docker bind mount** | Path on **the machine running the Docker daemon** | Can expose host files/sockets; writable by default unless marked read-only; host-dependent |
| **Docker named volume** | Docker-managed storage, plugin/driver dependent | Convenient for app data, yet not automatically encrypted or tenant-isolated; drivers may map remote/host storage |
| **Docker `tmpfs`** | Runtime memory-backed mount inside container | For ephemeral non-durable data; still needs permissions, size caps, secret lifecycle, and memory limits |
| **Kubernetes `emptyDir`** | Pod-lifetime temporary storage on node; `medium: Memory` optional | Not an arbitrary app `hostPath`; still writable, consumes node ephemeral storage, needs size/quotas |
| **Kubernetes `persistentVolumeClaim` (PVC)** | Pre-provisioned PV/CSI driver | Decouples raw host paths from app manifests; **does not guarantee** safe storage backends, encryption/ACL/namespace separation |
| **ConfigMap volume** | Kubernetes ConfigMap API | **Non-secret** config data, mounted read-only; not a secret manager |
| **Secret/projected volume** | Provisioned Secret/ServiceAccount token/CA/Downward API | Must contain only needed identity/data with RBAC/audit/TTL; compromised processes can still read mounted secrets |
| **Kubernetes `hostPath`** | Path on the node **where the Pod is scheduled** | Directly exposes node resources; risks credential theft, runtime sockets, host tampering, node dependency |

**Avoid absolutes:** PVCs backed by local storage may rely on admin-configured PVs referencing host paths; privileged volume drivers may reach host storage via backends. Hence **"no `hostPath` in the Pod" is necessary yet insufficient** for assessing the entire storage supply chain.

### 1.3. `:ro` Limits Writes—It Does Not Render Sensitive Data Harmless

Mounting a directory holding private keys, credentials, or service account tokens **read-only** still lets the process **read and use** them if permissions permit. That remains a **confidentiality** risk even without write access. Mounting a UNIX socket under a read-only filesystem still allows opening the socket **to send API requests** if filesystem permissions/LSM allow; setting `:ro` **is not a Docker API method filter** and never restricts the socket to "GET only."

Docker also notes that read-only **recursive submounts** depend on kernel/runtime options; an outer `ro` bind mount does not guarantee every nested submount is read-only everywhere. In Kubernetes, `readOnly: true` restricts volume mount writes, yet still requires reviewing `hostPath` types, permissions, LSMs, mount propagation, and exposed contents.

### 1.4. Host Paths Belong to the Daemon/Node Host, Not Necessarily the User's Laptop

With a remote Docker context, `source=/var/log/...` references **the filesystem on the Docker daemon host**, not the machine running the Docker CLI. On Docker Desktop, the daemon usually runs inside a **Linux VM** with host file-sharing bridges. In Kubernetes, `hostPath` resolves on **the node running the Pod**. This causes common mistakes and risks: a manifest working on one node mounts different files/keys or leaks unexpected data on another node.

### 1.5. Three-Layer Verification Mindset

Deciding "this mount is safe" requires answering:

1. **Actual source:** are we mounting a **file, directory, or API socket**, on which daemon host/node, with what symlinks/submounts/permissions?
2. **Consumer authority:** which process, UID/GID, groups, namespaces, seccomp/LSM, Kubernetes ServiceAccount, and network can access it?
3. **Reachable operations:** can it read secrets, write host files, invoke Docker APIs, open sockets, call container runtimes, or trigger external side effects?

If any answer is unverified, record `NOT_VERIFIED`—never mark `SAFE` just because `volumeMount` sets `readOnly` or the image is signed.

## 2. The Docker Socket Is a Control-Plane API, Not a "Log File"

### 2.1. Docker CLI Connects to the Daemon via a UNIX Socket

On Linux with default rootful Docker Engine, the CLI normally connects to `unix:///var/run/docker.sock` (depending on setup, `/run/docker.sock`, another path, or a remote endpoint). The socket is typically owned by `root` and accessible to the `docker` group. **Members of the `docker` group wield massive power** on a rootful daemon: Docker officially warns this privilege is effectively equivalent to root, even without running `sudo docker`.

```text
Host:
  Docker CLI / API client
          |
          | UNIX-domain socket /var/run/docker.sock
          v
  dockerd (rootful by default)
          |
          +-- create/remove/inspect containers
          +-- configure mounts, namespaces, network, credentials
          +-- manage images/volumes/resources under daemon authority

Container:
  App process --[socket bind-mount + usable permissions]--> SAME dockerd API
```

Organizations should never let normal apps **talk directly to the control plane** administering the host and co-located containers. That crosses a major trust boundary, unlike reading a log directory.

### 2.2. Why Rootful Socket Access Approaches Host Root

A rootful Docker daemon can **spawn new containers, configure host mounts, join namespaces, and grant privileges the calling app lacks**. If an untrusted process sends Docker API requests to a reachable daemon, the daemon executes them **under its own authority**, bypassing the caller's `USER` restrictions. This is a textbook **confused-deputy/capability boundary**.

You neither need nor **should attempt container-escape exploits** to prove this principle: inspecting the Docker API permission model, socket permissions, security documentation, and **admission denials** for socket mounts suffices. Treat rootful Docker socket access as **host administrative authority** in threat models and identity design.

### 2.3. `:ro` on a Socket Is Not Read-Only API Access

A frequently misunderstood anti-pattern:

```yaml
# DO NOT RUN — Compose anti-pattern for analysis, not deployment.
services:
  web:
    image: registry.example.invalid/lab/web@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

**Why it remains dangerous:** `:ro` marks the filesystem mount read-only; **it does not restrict Docker HTTP API verbs** like create/update/delete on the daemon. If the process holds UNIX socket permissions to connect, daemon control remains exposed. Even if DAC/ACL/LSM blocks the connection **today**, that is not reliable API authorization: future changes to group memberships, image UIDs, or host permissions can reopen access.

**Never run exercises like "call the socket to spawn a privileged container"** to confirm risk. Checking **configuration and permissions** suffices for training, and real-world defenses must never rely on attackers not knowing API endpoints.

### 2.4. `privileged: false`, Non-Root, and Seccomp Do Not Fix Socket Exposure

| Setting on app container | What it mitigates | What it fails to fix if Docker API is reachable |
| --- | --- | --- |
| `USER 10001` | Limits initial file/capability operations inside process | Daemon still executes valid requests under daemon authority |
| `readOnlyRootFilesystem` | Prevents editing the current container's rootfs | Does not make the Docker daemon a read-only service |
| `capabilities.drop: [ALL]` | Strips Linux capabilities from running process | Does not revoke Docker API authority of a socket-connected client |
| `seccomp: RuntimeDefault` | Restricts certain syscalls per profile | Normal socket syscalls remain permitted; daemon runs outside sandbox |
| `allowPrivilegeEscalation: false` | Blocks setuid/setgid/`no-new-privs` elevation inside process | Does not restrict daemon actions invoked by an authorized API client |
| `:ro` socket mount | Blocks writes to the **filesystem mount** | Provides zero API authorization based on `ro` |
| Restrictive Kubernetes SA RBAC | Limits Kubernetes API calls of the SA | Does not govern the node's Docker Engine API |

**Security conclusion:** removing the socket from app containers is the primary boundary. Defense-in-depth helps, yet **never substitutes** for revoking control-plane capabilities from principals that do not need them.

### 2.5. The Docker Daemon Can Also Be Exposed Over TCP/SSH/TLS or Proxies

Do not search solely for the string `/var/run/docker.sock`. Docker clients can use `DOCKER_HOST=tcp://...`, `ssh://...` contexts, mTLS endpoints, `docker-socket-proxy`, or sidecars forwarding to the UNIX socket. Per Docker Docs, **SSH and mTLS protect the transport/client authentication**, yet a fully authorized client credential against a rootful daemon still carries high authority. **Unauthenticated** daemon endpoints are critical vulnerabilities; Docker warns exposed HTTP/TCP endpoints can yield root host compromise.

Assessing API authority requires asking **who holds private client certs/SSH keys, what authorization plugins/proxies enforce, which endpoints are reachable, and which API methods are permitted**. Moving from a UNIX socket to TCP+mTLS **does not solve** granting an untrusted app daemon administration rights.

### 2.6. Rootless Docker Shrinks Blast Radius, Yet Does Not Make Sockets Publicly Safe

Rootless Docker runs both daemon and containers inside a user namespace **without host root privileges**; the default socket typically sits at `$XDG_RUNTIME_DIR/docker.sock` (such as `/run/user/1001/docker.sock`). It reduces host-root compromise risks, yet anyone allowed to invoke the rootless daemon can still control **all containers, volumes, data, and resources accessible to that daemon user**. Therefore never mount even a rootless socket into **untrusted apps/PR jobs**; treat it strictly as a blast-radius-reduction layer inside dedicated builder architectures.

Rootless Docker differs from `userns-remap`: `userns-remap` remaps container UIDs while **`dockerd` still runs as root**; never cite `userns-remap` as proof that a rootful control socket is safe. Inspect actual daemon context, credentials, and OS policies rather than measuring process privileges inside one Pod alone.

## 3. Sensitive Host Paths: Classification by Asset Type

### 3.1. Host Mount Risks Span **Read**, **Write**, and **API Access**

The danger is not limited to mounting `/`. A narrow path containing **a high-privilege token, kubelet/runtime UNIX socket, or SSH private key** can be far worse than a large log directory. Classification by asset and impact:

| Host Linux path/resource (varies by distro) | Data/authority exposed | Impact if accessed by untrusted app |
| --- | --- | --- |
| `/var/run/docker.sock`, `/run/docker.sock` | Docker daemon control API | Manage containers/images/mounts/host within daemon scope; critical on rootful |
| `/run/containerd/containerd.sock` | Containerd control API socket | Risk of controlling runtime/namespaces per socket perms/API/service config; highly sensitive |
| `/var/run/crio/crio.sock` or other CRI socket | CRI runtime service API | Can manage sandboxes/containers via API if permitted |
| `/var/lib/kubelet/`, `/etc/kubernetes/`, kubelet PKI/creds | Node agent state, certs, configs, Pod data, token traces | Exposes node identity/certs, workload data, and cluster-level API risk |
| `/etc/shadow`, `/etc/gshadow`, `/etc/sudoers*` | Password hashes, group/sudo policies | Sensitive disclosure on read; host auth tampering if RW and permitted |
| `/root/.ssh/`, `/home/*/.ssh/`, SSH agents | Private keys, `authorized_keys`, control sockets | Impersonate SSH identities to access hosts/repos if permitted |
| `/root/.docker/config.json`, `/home/*/.docker/` | Registry auth, credential helper configs | Registry credential reuse; configs may point to helpers instead of plaintext tokens |
| `/root/.aws/`, `/home/*/.aws/`, `~/.config/gcloud/`, `~/.azure/` | Cloud CLI profiles/tokens/refresh credentials | Cloud API abuse across credential scope beyond the single node |
| `/etc/ssl/private/`, PKI roots/keys, `/etc/pki/` | TLS private keys, trust/CA material | Impersonation or breaking TLS trust if read/modified |
| `/etc/systemd/`, `/usr/lib/systemd/`, `/etc/cron*` | Service startup/persistence configs | Host persistence/startup tampering if writable and permitted |
| `/proc`, `/sys`, `/dev`, block devices | Kernel/process/device interfaces | Exposes host/process metadata or causes side effects with wrong namespaces/caps/mounts |
| `/var/lib/docker/`, `/var/lib/containerd/` | Image layers, runtime metadata, volumes, container state | Cross-container data leakage; host/runtime corruption if writable |
| `/var/log/`, system journal paths | App/node logs potentially holding identifiers/secrets | Data disclosure, log tampering/deletion if writable, forensic disruption |
| `/var/run/secrets/`, custom host credential dirs | Runtime-mounted tokens/credentials | Secret reuse and privilege escalation across scope |
| `/srv/data/`, `/mnt/backup/`, host DB directories | Business data, backups, stateful files | Data theft/deletion/tampering, ransomware-like impact, or corruption if RW |

**This table is an assessment guide, not a claim that every host holds these paths or that any mounting container can read everything.** Verify `realpath`, file ownership/mode/ACLs, user namespace mappings, LSMs, chroot/namespaces, SELinux labels, mount modes, and real credentials; never assume `/root/.aws` always stores secrets. Never practice labs by opening or printing real private keys, service account tokens, or `/etc/shadow`.

### 3.2. `hostPath` `readOnly: true` Can Still Leak Credentials

A security agent needing system logs may ask to mount `/var/log` read-only. That limits **integrity damage**, yet log files can contain secrets accidentally logged by apps. Mounting all of `/var/lib/kubelet/` read-only still exposes **node credentials, Pod state, and sensitive artifacts** despite lacking write access. Prefer **log streaming APIs, sidecars, OTel collectors, or curated log files** rather than mounting an entire sensitive directory for a single file.

### 3.3. Path Aliases, Symlinks, Bind Propagation, and Submounts

Naive string checks like `startsWith('/var/log')` can be tricked in some contexts: `/var/logsensitive` does not sit under `/var/log/`; symlinks, node bind mounts, nested mounts, and volume plugins can make **the effective path differ from what reviewers picture**. Admission-time prefix rules require extreme care and proper host-side canonicalization; **exact `hostPath` allowlists** for trusted node agents cannot be made secure by Pod YAML regexes alone.

With `HostToContainer`/`Bidirectional` mount propagation or Docker `rshared`/`rslave` bind propagation, processes can observe dynamic mounts across the host/container boundary. `Bidirectional` propagation affects **the entire node** and typically pairs with privileged workloads; never enable it just so an app sees mounts appear later. Every exception needs a threat model and dedicated tests.

### 3.4. `DirectoryOrCreate`/`FileOrCreate` Can Mutate the Host

Kubernetes `hostPath.type` supports `Directory`, `DirectoryOrCreate`, `File`, `FileOrCreate`, `Socket`, `CharDevice`, and `BlockDevice`. The `OrCreate` variants instruct kubelet **to create paths on the node if absent** (with corresponding default permissions/semantics), so they are never purely passive reads. If a Pod spec carries an unintended path, Pod setup alters host state before the app even runs. Banning `hostPath` for standard apps eliminates this entire class; never approve exceptions merely because type is `Directory` or `volumeMount` is `readOnly`.

### 3.5. `subPath` Does Not Validate Data Provenance

`subPath` mounts a portion of a volume to organize data inside a container. Yet `subPath` **does not erase the sensitivity** of the underlying volume or replace file access checks; multiple Kubernetes versions required security patches for symlink/path-traversal bugs involving `subPath`. Keep Kubernetes/node runtimes patched and avoid using `subPath` to "scope down" a broad `hostPath` that was unnecessary to begin with.

### 3.6. Read-Only Host Logs May Suit Dedicated Agents, Not General Apps

A platform DaemonSet may need read-only access to a **bounded host log directory** for node telemetry. Even then, enforce **explicit owner/image digest/signer, node affinity, dedicated SA/RBAC, host mount allowlist, no registry push keys, egress auditing, and retention**. Never extend a DaemonSet agent's exception to a whole namespace, and never copy agent manifests into Internet-facing services. If your platform supports secure API/OTLP log shipping, prefer **zero `hostPath` mounts**.

## 4. Threat Model: From One Bad Mount to Node and Cluster Impact

### 4.1. Initial Authority (T0) Determines Severity

An RCE in a public parser inside a Pod with a reachable rootful Docker socket yields far greater **host-level damage** than a process holding only a temporary `emptyDir` and a tenant-scoped read-only API token. Yet seeing a socket path does not prove exploitation occurred: check whether the Pod actually mounts it, whether the process can connect, daemon mode/authorization, network policies, and runtime evidence. Distinguish **exposure**, **capability**, and **observed abuse**.

| Attribute | Safer example | Risky example |
| --- | --- | --- |
| **Actor/T0** | Authenticated service caller, schema-validated input | Public upload/webhook with unbounded payloads |
| **Container runtime config** | Non-root, dropped caps, no host mounts | Rootful Docker socket + writable host root path |
| **Host API authority** | No runtime sockets or privileged APIs | Reachable Docker/containerd socket |
| **Host secrets** | No host credentials mounted; scoped projected identity | Host cloud profiles, kubelet PKI, signing key dirs |
| **Cluster identity** | ServiceAccount token not automounted; least RBAC | `cluster-admin` SA, admin kubeconfig mounted |
| **Filesystem scope** | Bounded `emptyDir`/PVC, read-only config | Bind mounts of `/`, `/var/lib/kubelet`, `/etc`, or writable backups |
| **Egress/network** | Service-specific allowlist + telemetry | Unrestricted egress from compromised process/agent |
| **Observability** | Audited mounts/policies/identities/events | Unlogged `hostPath` or socket grants |

### 4.2. Potential Attack Flows and Breakpoints

```mermaid
flowchart LR
    IN[Untrusted HTTP/file/queue input] --> APP[Compromised container process]
    APP -->|mounted docker.sock + permission| API[Docker daemon control API]
    API --> HOST[Host resources / other workloads]
    APP -->|sensitive read-only mount| SECRET[Host keys and tokens]
    SECRET --> CLOUD[Cloud/cluster API misuse]
    APP -->|writable hostPath| FILES[Host config/data integrity]
    P1[No daemon socket or privileged API] -. blocks path .-> API
    P2[No host sensitive mounts, scoped secrets] -. blocks/reduces path .-> SECRET
    P3[No hostPath, trusted storage provisioning] -. blocks path .-> FILES
    P4[Runtime monitor + audit + IR] -. detect and contain .-> HOST
```

**This is a conceptual threat model**, containing no payloads or sandbox-escape commands. Real paths depend on permissions, mounts, backends, and host policies; removing dangerous capabilities directly is **far more reliable** than assuming RCE will never happen.

### 4.3. Three Distinct Consequence Categories

1. **Confidentiality:** reading private keys, cloud/registry credentials, tenant data, container logs, backups, or node certificates. `readOnly` does not prevent this.
2. **Integrity:** modifying host files, daemon/container states, workload images/configs, logs, persistence mechanisms, or deleting data. RW mounts or Docker API authority escalate risk.
3. **Availability:** replacing/deleting containers, corrupting runtime state, exhausting node disk via `hostPath`, altering monitoring/recovery tools, and disrupting services or egress policies.

A single control usually mitigates **one** impact type: `:ro` stops file writes yet **not** exfiltration; `no-new-privileges` blocks in-process setuid escalation yet **not** daemon API calls; network egress controls restrict TCP destinations yet host UNIX sockets operate over local IPC outside TCP `NetworkPolicy` inspection. Select controls per layer.

### 4.4. Build Agents Differ from Production Apps, Yet Remain Hazardous

CI containers often build images, leading legacy configs to mount the host Docker daemon socket into runners. If jobs execute **untrusted pull-request code**, access to the Docker API lets untrusted source compromise **the entire daemon host, sibling builds, cached credentials, artifacts, and logs**. Naming a container "CI runner" does not make the mount safe. Standard design uses **isolated ephemeral trusted build runners**, never sharing rootful host sockets with untrusted PRs; better yet, run isolated/rootless builders with scoped authority and scoped registry credentials.

### 4.5. Host Networking/Namespaces Also Cross Mount Boundaries

Even without `hostPath`, a Pod setting `hostPID: true`, `hostIPC: true`, `hostNetwork: true`, or `privileged: true` widens access to node processes and services. When auditing host sockets/`hostPath`, inspect **all** of these flags alongside Linux capabilities, `allowPrivilegeEscalation`, `runAsUser`, SA/RBAC, and seccomp/LSM. Also **never assume** passing PSA Restricted eliminates app secret or network API risks; review runtime identity completely.

## 5. Docker and Compose: Avoiding Anti-Patterns and Designing Minimal Mounts

### 5.1. Docker Compose Anti-Pattern to **Identify, Never Deploy**

```yaml
# DO NOT RUN — illustrates forbidden mounts in application workloads.
# The app runs non-root yet still receives host control/data resources.
services:
  invoice-api:
    image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro   # CRITICAL: daemon API
      - /root/.ssh:/host-ssh:ro                         # credential exposure
      - /var/lib/kubelet:/host-kubelet:ro               # node identity/state exposure
      - /srv/production-data:/app/data:rw              # host data integrity risk
```

Here `user`, `read_only`, `no-new-privileges`, and `cap_drop` remain helpful, yet **fail to neutralize the privileges** conferred by the socket or host-path mounts if filesystem/permissions allow. Never deploy those volume lines in production tests. For the Docker socket, changing `:rw` to `:ro` does not make the daemon API read-only. For SSH/kubelet credentials, `:ro` does not prevent reading.

### 5.2. Safer Compose Configuration for a Standard API

Suppose an app only needs to read a config file, write to a temporary directory, and persist application data in a managed volume. It needs zero visibility into sibling containers or node configuration.

```yaml
# REFERENCE TEMPLATE — replace image digest and real app entrypoint.
services:
  invoice-api:
    image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m
    volumes:
      - type: volume
        source: invoice-data
        target: /app/data
      - type: bind
        source: ./lab-config/app.conf
        target: /etc/invoice/app.conf
        read_only: true
    networks:
      - app-net

volumes:
  invoice-data:

networks:
  app-net:
```

**Must be completed before deployment:** the placeholder image digest and `./lab-config/app.conf` do not exist yet; the config file must **contain no secrets**. Named volumes can be initialized owned by root, preventing UID 10001 from writing initially; provision **proper volume ownership** or CSI/storage mechanics rather than switching the app to root or running `chmod -R 777`. `tmpfs` does not guarantee data cannot leak via process memory/swap/host captures; size/retention and permissions still matter. Network `app-net` is not an egress firewall or user-level ACL.

### 5.3. Read Config Files from Build/Image/ConfigMap Instead of Mounting Host `/etc`

When an app needs `app.conf`, select options by lifecycle:

| Need | Suitable option | Notes |
| --- | --- | --- |
| Non-secret config, changes with release | `COPY` config file into reviewed image | Rebuild/redeploy on changes; never bake secrets |
| Non-secret config, varies per environment | Read-only ConfigMap / curated bind file from lab repo | ConfigMap is not a Secret; enforce naming/versioning |
| Sensitive credentials | Kubernetes Secret / external secret manager / projected identity | Namespace/RBAC/secret lifecycle; app still reads granted secrets |
| Host config file for an agent | Log/metrics API, or owner-provisioned single curated file if unavoidable | Avoid mounting all of `/etc`/`/root`; require node-owner exception |

**Never pass passwords via Dockerfile `ARG` or `ENV`** thinking you avoided host mounts: secrets remain visible in image history/layers, process environments, or CI logs. For build-time credentials, Docker BuildKit offers **secret mounts/SSH mounts** matching build lifecycles; for runtime secrets, use dedicated managers/identities instead of copying `~/.ssh` or `~/.aws` into containers.

### 5.4. Bind Mounts Only with Justification; Constrain Path and Mode

A development/test container might need to read a **harmless** source folder. When a valid bind mount is needed, prefer `--mount type=bind` with an exact pre-existing source, exact target, and `readonly`. **Safe practice example on a self-created lab directory**:

```bash
# ONLY on a learner-owned laptop/lab sandbox.
# Use dummy data; NEVER use home, root, /etc, /var/lib, or /var/run.
mkdir -p ./safe-lab-data
printf 'public-demo-data\n' > ./safe-lab-data/readme.txt

# Authorized lab image; reads only from the specific test path.
# Container shell has zero access to the Docker socket.
docker run --rm --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$(pwd)/safe-lab-data,dst=/input,readonly" \
  alpine:3.21 \
  cat /input/readme.txt
```

Expected: the container prints **public-demo-data** and exits. This command **only demonstrates read-only mounting of a lab file, not comprehensive security validation**; image tags shift over time and Docker engines vary by OS. For reproducibility, pin an approved Alpine digest; on Windows PowerShell, `$(pwd)` and quoting differ from Bash, so adapt syntax accordingly. Even though the lab mount is `ro`, **never treat it as precedent** for mounting `/root/.ssh` read-only in apps.

### 5.5. Avoid Source Path Mistakes Between `-v` and `--mount`

Per Docker Docs, `docker run -v <source>:<target>` can **auto-create a new directory** on the daemon host when missing (context-dependent), whereas `--mount type=bind,src=...,dst=...` normally errors if the source does not exist. This matters on typos: an intended file config mount turns into an empty directory, breaking the app or misleading source audits. In production templates, pre-provision/validate source paths and never allow PR inputs to inject arbitrary absolute host paths.

### 5.6. Writable Mounts Can Corrupt Host or External Data

When Docker bind-mounts a host directory in its default writable mode, processes with matching filesystem rights can alter host files. Root UID inside the container isn't even required if file ownership/ACLs permit. Conversely, if current UID mappings block writes today, future changes to `fsGroup`, userns mappings, permissions, or container users can reopen access. Hence **unnecessary mounts must be removed from configs**, never relying on current file permissions as the sole guardrail.

### 5.7. Never Treat the Entire Docker Data Root as a "Simple Cache"

Build tools love layer caching. Yet mounting `/var/lib/docker` into runners/app containers exposes state/images/volumes and risks corruption when two engines touch it concurrently. Prefer **BuildKit registry caches, dedicated builder caches, scoped named volumes, or isolated CI workspaces** instead of sharing the Docker daemon data root directly. Likewise, containerized apps should never mount host containerd state just to inspect image metadata; use **read-only registry APIs/SBOM inventory services** with dedicated identities.

### 5.8. Never Use `network_mode: host` or `privileged` to Work Around Mount Errors

Removing a socket can break diagnostic scripts or `docker ps` calls inside an app. Never restore them by turning on `privileged: true`, host network, host PID namespace, or mounting `/`/`/proc`. Identify the **underlying business need** (health checks, image releases, log shipping, discovery, debugging) and delegate it to **managed infrastructure with scoped APIs/identities**, rather than handing daemon authority to an untrusted input-processing app.

## 6. Kubernetes `hostPath`: Block at Admission, Not Only in Code Review

### 6.1. `hostPath` Mounts a Node Path Managed by Kubelet

Pod manifests can declare `spec.volumes[].hostPath.path` and `volumeMounts` mapping it into containers. Kubernetes docs warn **`hostPath` carries serious risks**, including exposing node credentials and runtime sockets, node-dependent behavior, and uncounted disk usage outside standard ephemeral accounting. `hostPath` is an escape hatch for trusted node-level agents, **not a standard volume for a web API**.

### 6.2. Anti-Pattern `hostPath` Docker Socket — DO NOT APPLY

```yaml
# DO NOT APPLY — for static anti-pattern review only.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-socket-demo
  namespace: security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: docker-api
          mountPath: /var/run/docker.sock
          readOnly: true
  volumes:
    - name: docker-api
      hostPath:
        path: /var/run/docker.sock
        type: Socket
```

**Issue:** `hostPath` points to the node's Docker daemon socket; `readOnly: true` provides zero API method-level authorization. If nodes **do not run Docker Engine** (most modern Kubernetes nodes run containerd/CRI-O), that path may be absent; failing to find it is an unavailability error, **not an active security control**. Another manifest could mount containerd/CRI sockets instead; policies must cover **all `hostPath`/CRI sockets**, not merely the string `docker.sock`.

### 6.3. Pod Security Standards: Baseline/Restricted Ban `hostPath`

Kubernetes **Pod Security Standards (PSS)** comprise `Privileged`, `Baseline`, and `Restricted`. Per documentation, **Baseline and Restricted prohibit `spec.volumes[*].hostPath`**, and Restricted adds requirements for non-root, seccomp, no privilege escalation, dropped capabilities, and restricted volume types. **Pod Security Admission (PSA)** enforces these per namespace via `enforce`, `audit`, and `warn`. `enforce` rejects violating Pods, whereas `audit`/`warn` **do not block deployments**.

Example operation **strictly inside an authorized lab namespace**:

```bash
# Verify current context before altering namespace labels.
kubectl config current-context
kubectl get namespace security-lab --show-labels

# Change labels ONLY with platform owner authorization.
# This may reject new Pods if their securityContexts don't meet Restricted.
kubectl label namespace security-lab \
  pod-security.kubernetes.io/enforce=restricted --overwrite

kubectl get namespace security-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
```

**Never apply to production namespaces** just to experiment; enabling `enforce` blocks new Pods/updates lacking compliant securityContexts. PSA applies at request/admission; pre-existing Pods **are not deleted automatically**. Check policy coverage for opt-out namespaces, version pinning, and DaemonSet exception owners.

### 6.4. A Deployment Without `hostPath`, Using Purpose-Built Volumes

```yaml
# REFERENCE TEMPLATE — provision real image digest and ConfigMap/PVC beforehand.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_VALID_DIGEST
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: app-config
              mountPath: /etc/invoice-config
              readOnly: true
            - name: app-data
              mountPath: /app/data
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
        - name: app-config
          configMap:
            name: invoice-config
        - name: app-data
          persistentVolumeClaim:
            claimName: invoice-data
```

Zero `hostPath`s, Docker sockets, or rootful runtime APIs exist here. Yet **this is not production-ready as-is**: add a real image digest, `invoice-config` ConfigMap, `invoice-data` PVC, UID 10001 filesystem rights, readiness/liveness probes, Services, DB/secret integrations, and network policies. A PVC does not stop the app from reading/writing beyond needed data; review StorageClass/CSI encryption, sharing modes, backups, and tenant isolation. ServiceAccount restraint remains essential: `automountServiceAccountToken: false` only skips automounting one token and does not prove no other credentials exist.

### 6.5. Never Confuse Internal `mountPath` with External `hostPath`

`volumeMounts[].mountPath: /var/run/docker.sock` could share that name while the **volume source** is harmless (e.g., an `emptyDir` test file). Conversely, a Docker runtime socket can be mounted at `/host-api/control.sock`, so checking container target paths alone is inadequate. Policies must inspect **`spec.volumes[].hostPath` joined with all `volumeMounts` by `name`**, plus API endpoints passed via env/network. A naive regex checking `mountPath == '/var/run/docker.sock'` easily misses exposures.

### 6.6. Image Signatures and SBOMs Do Not Verify Host Mounts

CI can sign an OCI image with `USER 10001` and zero CVEs, yet when a Deployment mounts a `hostPath` socket, **runtime privileges change completely**. Scan/validate manifests and enforce admission policies alongside image signatures, SBOM/CVE scans, and cluster RBAC. "Trusted image" is necessary for supply-chain security, **not equivalent to "trusted Pod."**

## 7. Admission Policies Blocking `hostPath` Before Pods Start

### 7.1. Prioritize Pod Security Admission Before Writing Custom Rules

For namespaces running standard application workloads, **PSA `restricted` in `enforce` mode** provides built-in enforcement denying `hostPath`, privileged containers, host namespaces, and other PSS-prohibited fields. **Avoid writing dozens of custom regex rules** that accidentally miss aliases and let `hostPath` through. Keep in mind namespace-based PSA can have **exemptions**, node-level workloads need separate namespaces, and every organization must verify mode (`enforce`/`warn`/`audit`) and exact policy scope.

### 7.2. Supplementary ValidatingAdmissionPolicy CEL on Supported Clusters

Kubernetes **ValidatingAdmissionPolicy (VAP)** evaluates admission rules using **Common Expression Language (CEL)**; API `v1` is available on modern supporting Kubernetes versions. An **illustrative** policy blocking every `spec.volumes[*].hostPath` on Pod `CREATE/UPDATE`:

```yaml
# ILLUSTRATIVE ONLY; verify Kubernetes version and permissions before applying.
# Policy must be Bound to enforce against matching requests.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-hostpath-app-pods.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: '!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))'
      message: 'hostPath volumes are not allowed for application Pods'
```

Bind it only to lab namespaces carrying platform-governed labels:

```yaml
# ILLUSTRATIVE ONLY; namespace must carry platform-owner-approved label.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-hostpath-app-pods-lab.example.com
spec:
  policyName: deny-hostpath-app-pods.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/no-hostpath: "enforced"
```

**Critical conditions:**

- Without a matching `Binding`, the policy enforces nothing on Pods; storing Policy YAML in Git alone is not enforcement.
- This scope checks **Pod CREATE/UPDATE** rather than validating nested `Deployment.spec.template` upon Deployment save; the controller fails creating Pods if the template holds `hostPath`. Add CI template/Helm/Kustomize policies to catch mistakes earlier.
- Namespace labels and bindings can be altered by over-privileged actors; **protect labels, VAPs/Bindings, and policy repos with RBAC** so app developers cannot disable checks.
- `failurePolicy: Fail` fails closed if evaluation errors occur; test admission behavior across API versions, apiserver rollouts, and exclusions.
- This policy bans **all** `hostPath`s, not just Docker sockets, making it ideal for app namespaces. Place daemon agents genuinely needing `hostPath` in **separately governed namespaces/node pools/roles** rather than punching broad cluster exemptions.
- VAP does not inspect **TCP Docker sockets, secrets in ConfigMaps, remote API credentials, or CSI volume driver backends**; enforce separate controls for those.

### 7.3. Never Block Only a Literal `docker.sock` Path

A rule like `deny path == '/var/run/docker.sock'` misses `/run/docker.sock`, containerd/CRI-O sockets, host root paths, symlinks, sockets mounted to alternate targets, and remote Docker TCP endpoints. A stronger application policy **denies all `hostPath` across `spec.volumes`**, paired with restrictions on `privileged`, host namespaces, capabilities, trusted image registries, and egress/credentials. Only **approved exact-scope node-agent exceptions** warrant allowlist rules covering exact path, mode, mount propagation, and service identity.

### 7.4. PSS Restricted vs. Real Docker Socket Controls

| Control | What it blocks | Limitations |
| --- | --- | --- |
| PSS Baseline `hostPath` prohibition | Pods declaring `spec.volumes.hostPath` | Blind to remote Docker TCP APIs/credentials |
| PSS Restricted | Adds limits on privileges, UID/caps/seccomp/volume types | Does not inspect Secret/ConfigMap contents or image CVEs |
| VAP CEL deny `hostPath` | Pod CREATE/UPDATE matching Binding | Does not retroactively block pre-existing Pods |
| Kyverno/Gatekeeper templates | Can inspect Pods/controller templates, images/policies per config | CRD/schema/version/exemption nuances require dedicated QA |
| CI IaC static checks | Flags `hostPath` in rendered YAML/Helm pre-deploy | May miss manifests generated dynamically by operators |
| Runtime inventory/alerts | Detects live Pods with risky mounts/sockets | Does not prevent exploitation if alerting only post-launch |

### 7.5. Admission Webhooks and `failurePolicy` Operational Risk

If a policy engine depends on network/registries/CAs and goes down, `failurePolicy: Ignore` lets unvalidated Pods start, whereas `Fail` can halt rollouts. Maintain **apiserver/admission latency monitoring, HA policy services, TTL caches, rollbacks, and IR runbooks**. Never use availability scares to permanently disable `hostPath` checks; handle true emergencies via **workload-, owner-, and time-bounded exceptions with compensating controls**.

### 7.6. Admission Dry-Run Does Not Replace Runtime Testing

`kubectl apply --dry-run=server` triggers **supported admission checks** depending on admission controllers and `sideEffects` declarations; it does not run containers or prove runtime policies enforce. When `hostPath` is blocked by PSA/VAP, dry-run should return an explicit denial; if the request misses namespace/label selectors, it may pass even when the policy works on other namespaces. **Never declare a cluster secure** from one passing `dry-run=server` on a benign manifest.

### 7.7. Policy Regression Testing Across Cluster Upgrades

Maintain test fixtures with `hostPath` sockets, `/etc`, `/var/lib/kubelet`, valid `emptyDir`, PVCs, ConfigMaps, and Secrets; re-test on every Kubernetes/admission upgrade. Verify whether Pod Security `restricted` requirements shift by version and audit exempt namespaces. **Existing Pods and controller-generated Pods** require separate review, especially DaemonSets/Operators creating Pods with unexpected securityContexts or mounts.

## 8. Safe Investigation/Auditing via Docker and Kubernetes Metadata

### 8.1. Auditing Running Docker Containers — **Without Touching Creation APIs**

On **admin-owned** Docker hosts, run read-only metadata inspection. Remember that anyone running `docker` holds very high daemon permissions; restrict to **authorized personnel**. Never mount the socket into an app just to run these audit commands:

```bash
# ONLY for admins / trusted inventory jobs on approved hosts/CI.
# Lists local Docker containers; NEVER writes or creates containers.
docker ps --format '{{.ID}} {{.Names}} {{.Image}}'

# Select an authorized CONTAINER_ID to inspect.
docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '.[] | {Type, Source, Destination, RW, Propagation}'
```

`.Mounts` shows actual mount metadata known to Docker; `RW: false` indicates non-writable mode only, **not** that readable contents are non-sensitive or that socket API verbs are blocked. Full `docker inspect` can dump environments, labels, networking, and sensitive paths; extract **only needed fields** and protect outputs with access controls.

### 8.2. Read Effective Compose Config Rather Than One Fragment

Docker Compose merges multiple files, environment interpolation, and overrides. A base `compose.yaml` may omit sockets while a CI-loaded `compose.override.yaml` mounts them. Inside an **authorized readable workspace**, inspect merged config with `docker compose config`:

```bash
# ONLY inside authorized/lab repos; may display env-substituted values.
# Never post full output to public CI logs if env secrets exist.
docker compose config --format json \
  | jq -r '
      .services | to_entries[]
      | .key as $service
      | (.value.volumes // [])[]
      | [ $service,
          (.type // "unknown"),
          (.source // ""),
          (.target // ""),
          (.read_only // false) ]
      | @tsv
    '
```

JSON volume shapes vary across Compose versions/normalization; unit-test parsers against **the exact Docker Compose version** in your pipeline. If parsing fails or yields empty volumes due to schema shifts, **never report zero unsafe mounts**. Cross-check with live `docker inspect` metadata and runner CLI flags.

### 8.3. Inventory Kubernetes Pods Using `hostPath`

On clusters where listing Pods is authorized (without reading Secret values), run via `kubectl`/`jq`:

```bash
# READ-ONLY metadata; requires cluster-wide Pod list permissions.
# Without cluster-wide rights, scope to an authorized namespace via -n.
kubectl get pods -A -o json \
  | jq -r '
      .items[] as $pod
      | ($pod.spec.volumes // [])[]
      | select(.hostPath != null)
      | [ $pod.metadata.namespace,
          $pod.metadata.name,
          .name,
          (.hostPath.path // ""),
          (.hostPath.type // "UNSPECIFIED") ]
      | @tsv
    '
```

This inventories **existing Pods**, missing Deployments/DaemonSets/CronJobs whose templates have not spawned Pods yet. Output may include **trusted node agents** holding valid exceptions; never delete them blindly. **Path listings can be sensitive** (e.g., customer directory names); store outputs only in authorized artifacts/CMDBs, never public CI logs.

### 8.4. Join Volume Names with `volumeMounts` and Read Modes/Propagation

To evaluate a Pod, join `spec.volumes[].name` with `spec.containers[].volumeMounts[].name` (plus init/ephemeral containers). Read-only check on an authorized Pod:

```bash
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         volumes: [(.spec.volumes // [])[] |
                   {name, hostPath: (.hostPath // null)}],
         containers: [(.spec.containers // [])[] |
                      {name,
                       mounts: [(.volumeMounts // [])[] |
                                {name, mountPath, readOnly, mountPropagation}]}]}'
```

`readOnly` may be **omitted** and defaults to `false`; in `jq` output, `null` is not `true`. For `hostPath`, check **which node runs the Pod** (`spec.nodeName`) and node-pool exception policies. One volume can be mounted by multiple containers with differing modes; audit **every consumer**, not just the `volumes` list.

### 8.5. Inspect Running Container `imageID`s and Identities in Parallel

A Pod with a sensitive `hostPath` might also run an **unsigned/unscanned** image, UID 0, an over-privileged SA, or `privileged`. Minimum audits correlate `namespace`, `pod`, `node`, image refs/digests, `serviceAccountName`, `hostPID/IPC/Network`, `securityContext`, volume names, mount paths, `readOnly`, LSM/seccomp, and exception IDs. **Never treat a trusted image digest as proof mounts are safe**; supply-chain trust and runtime authorization are separate layers.

### 8.6. Never Invoke Audit Commands from Inside the App Pod Itself

If an app does not need Docker/CRI APIs, the cleanest design is **zero sockets in the Pod**. Letting an app run `docker ps` to "self-audit" turns it into a host-managing principal; use a **platform-managed trusted inventory agent** with minimal outputs and **zero raw daemon credentials exposed to apps**.

### 8.7. Detect Paths Semantically, Not Only via String Search

A static `grep docker.sock` in Git misses containerd/CRI-O sockets, remote Docker endpoints, symlinks, OCI runtime sidecar proxies, Helm templating, Kubernetes operators, container `/var/run/` aliases, and daemon data-root paths. Combine **manifest rendering, schema-aware policies, cluster inventory, and host/network API audits**. Never claim "0 unsafe host mounts" if scanners lack coverage across clusters/namespaces/templates.

## 9. Building Images in CI Without Mounting the Docker Socket: Architectural Alternatives

### 9.1. First Ask: Does the CI Job Need to **Build** or **Administer the Host**?

An application/pipeline may need to "build OCI images," "push to a registry," "verify image signatures," or "spin up test services." None of those inherently require **calling a shared host's rootful Docker daemon**. Separate capabilities:

| Task | Strictly needs host Docker socket? | Safer design direction |
| --- | --- | --- |
| Build Dockerfile into OCI image | **No** | Isolated BuildKit (rootless if suitable), managed builders, or daemonless/remote builders with scoped authority |
| Vulnerability/SBOM image scanning | **No** | Read-only registry Trivy/Grype/Syft, or scan OCI archives where tool-supported |
| Push images to registry | **No** | Registry client/API with **repo-scoped push token**, provenance/signing gates |
| Pull/verify signatures, SBOMs, provenance | **No** | Cosign/Notation/read-only registry API, signer identity policy |
| Run containerized integration tests | Not necessarily a shared host socket | Ephemeral isolated runners/VMs, approved per-job rootless Docker/Podman, managed test envs |
| List Kubernetes workload states | **No** | Kubernetes API with namespace-scoped read-only ServiceAccount/RBAC |
| Collect Docker daemon events | May use a trusted host agent | Dedicated agent with host-owner authz and minimal outputs; never inside apps |
| Modify host container runtime | Platform admin task | Separate authenticated/authorized/audited admin service; never inside web apps |

Running **`docker build` via Docker CLI on a CI runner host** can be managed by the platform as a privileged operation, which differs completely from mounting **the same rootful socket** into a container executing untrusted PR/app code. The goal is **never giving host daemon authority to untrusted principals** and separating build from deploy.

### 9.2. BuildKit Can Run as a Dedicated Builder Without App Host Socket Mounts

BuildKit builds OCI images via `buildkitd` and `buildctl`. Rootless mode runs the daemon under a **non-host-root user** inside a user namespace, subject to kernel, storage driver, and RootlessKit prerequisites. An illustrative example using a **platform-owner-provisioned** builder without mounting `/var/run/docker.sock` into app workloads:

```bash
# Only on an authorized LAB builder with dedicated/rootless setup.
# BUILDKIT_HOST points to a dedicated buildkitd socket, NOT the host Docker daemon.
export BUILDKIT_HOST='unix:///run/user/1001/buildkit/buildkitd.sock'

# Inspect builder availability via buildctl version/help before building.
buildctl --version

# Build Dockerfile from current context; export an OCI archive in lab.
# Verify archive output flags per runner's buildkit version/setup.
buildctl build \
  --frontend dockerfile.v0 \
  --local context=. \
  --local dockerfile=. \
  --output type=oci,dest=./lab-image.oci.tar
```

Prerequisites: `buildkitd` must be running with its socket owned by an **authorized builder identity**, the job source directory must be a secret-free sandbox, and the output path must be writable with sufficient disk. You can choose **registry output** instead of archives to cut disk I/O, provided push credentials are scoped and kept out of CLI/logs. Never cite `--output type=oci` as vulnerability/signature verification; follow builds with **scan/SBOM/verify/push/sign** per policy, recording digest and architecture.

**Rootless warning:** Rootless BuildKit still requires specific kernel/userns/filesystem/network capabilities; upstream `moby/buildkit:rootless` docs sometimes suggest `seccomp=unconfined`/AppArmor tweaks or `--privileged` in certain setups. **Never copy sandbox-disabling flags blindly** into untrusted multi-tenant CI; review kernel/runtime versions, userns limits, node isolation, and target security rules. A **dedicated ephemeral VM builder** can be safer than a rootless builder stripped of confinement on a shared node.

### 9.3. Rootless Buildah/Podman Are Options Requiring Environment Review

**Buildah/Podman** can build/run OCI artifacts in rootless user namespaces without a **shared rootful Docker daemon socket**. Yet they still handle filesystems, namespaces, registry credentials, and caches under the runner's user identity, so they are not risk-free automatically. Verify subordinate UID/GID mappings, storage drivers, kernels, seccomp/SELinux, build cache isolation, CI PR trust, network egress, and credential scopes. Never pick a tool solely on "daemonless = absolute sandbox" marketing.

### 9.4. Docker-in-Docker (DinD) Is Not Automatic Total Isolation

Some CI setups run a Docker daemon **inside a service container** rather than binding the host socket. This isolates the **daemon API from the host daemon** architecturally, yet DinD commonly requires `privileged` or special kernel capabilities, introducing **shared node kernel/host** risks. Running `privileged: true` DinD on shared nodes for untrusted jobs **remains high risk**. Require **ephemeral VM/node isolation, rootless constraints where feasible, zero sensitive host mounts/credentials**, and security review.

| CI model | Strength | Remaining risks to check |
| --- | --- | --- |
| Host rootful Docker socket bound into job | Fast, convenient | **Unsuitable for untrusted jobs**; host-level daemon authority |
| Privileged DinD on shared Kubernetes node | Separate daemon API per job | Privileged node attack surface, shared kernel, creds/mounts |
| Dedicated ephemeral VM + Docker daemon | VM boundary, easy state reset | Host/VM breakout, network rules, VM hardening, secrets |
| Rootless BuildKit on dedicated builder | No rootful Docker socket, userns isolation | Kernel/userns caveats, build source escape, cache/registry auth |
| Managed trusted build service | Separates build runtime from app/K8s nodes | Vendor IAM, provenance quality, builder trust, network/data exposure |
| Registry-based scanner job | No container engine host API needed for SCA | Registry credentials, scanner supply chain, DB freshness |

### 9.5. Limiting CI PR Trust and Release Authority

A pull request from a fork can contain attacker-controlled **Dockerfiles, build scripts, or test code**. Even without a Docker socket, if the runner holds production registry push credentials, signing keys, cloud tokens, or wide internal network egress, risk remains severe. Design:

1. **Untrusted PR jobs** build/test strictly in isolated ephemeral environments with zero production signing/push credentials.
2. **Protected release jobs** require branch/tag approvals and trusted identities, using scoped registry tokens/KMS permissions, pinned bases/dependencies, and SBOM/provenance generation.
3. Promote only **approved digests** verifiable independently by CI/workflow identity; never let PRs alter policy/secret mount rules and self-approve.
4. Never share writable build caches between trusted releases and untrusted PRs if cache poisoning is possible; enforce content validation and cache ownership/versioning.
5. Scan **the final image digest** and run integration/security regression tests—never promote a PR build artifact directly into release.

### 9.6. Build-Time Secret Mounts Differ from Runtime Socket Mounts

Dockerfile BuildKit supports `RUN --mount=type=secret`/`type=ssh` to use secrets/SSH agents **during one specific build step** without baking secrets into image layers by default. That is a **build secret-management** feature, not a reason to mount private host directories or `/var/run/docker.sock` at runtime. Illustrative Dockerfile syntax:

```dockerfile
# syntax=docker/dockerfile:1
# Concept demo: only inside a trusted builder; secret ID provisioned externally.
FROM alpine:3.21

# Secret data can be read during this RUN step only, leaving no literal key
# in the Dockerfile and not COPYing it into final layers.
# NEVER print secret contents to logs or generated artifacts.
RUN --mount=type=secret,id=package_token,target=/run/secrets/package_token \
    test -r /run/secrets/package_token

CMD ["/bin/sh", "-c", "echo 'lab-only image'; sleep 1"]
```

**Do not use this example as a production Dockerfile** because the base tag is unpinned and the command only tests file readability; the build system must provision secrets safely and ensure build scripts never leak secrets into outputs/caches. Image-signing private keys must reside in KMS/CI signing services post-build, never inside Dockerfiles or OCI images.

### 9.7. Docker CLI over SSH/mTLS: Use Properly, Never Turn Apps into Admins

From a **trusted operations workstation**, Docker can use remote SSH contexts or mTLS daemon endpoints. This protects **transport and authentication** for legitimate operators—**not authorization for untrusted apps**. If an app Pod holds a private client certificate fully trusted by the daemon, host-level authority is still exposed over the network. Restrict **identities, endpoint reachability, authorization plugin/proxy API allowlists, audits, and release scopes**.

Reference commands **strictly for checking context in authorized environments** (requiring no app socket mount):

```bash
# On an authorized operator machine, ONLY inspect context metadata.
docker context ls
docker context show

# Never share DOCKER_HOST, SSH client private keys, or mTLS certs with app Pods.
# Avoid printing environment variables holding tokens while debugging.
```

### 9.8. CI Architecture Conclusion

**Not every builder is automatically secure**, yet building images **never requires** handing a rootful Docker control socket to untrusted apps/runners. Optimal replacements depend on threat model and platform: **CI managed/isolated builders, rootless BuildKit/Buildah if policy-compliant, dedicated ephemeral VMs, or external build services**. Every choice still requires inspecting builder images, networks, container privileges, secrets, caches, signer identities, registry roles, and runtime Pod policies.

## 10. Collecting Logs and Observability Without Granting Docker Daemon Access to Apps

### 10.1. "Just to Read Logs" Is Never Valid Justification for Socket Mounts

An app wanting to read sibling container logs is sometimes misdesigned as a `docker logs` sidecar over `/var/run/docker.sock`. That grants **excessive daemon admin authority** merely to read log streams. Depending on platform, use the Kubernetes **Pod logs API** with narrow RBAC, stdout/stderr collectors, OpenTelemetry, metrics endpoints, journal forwarding, or platform-managed logging agents. App code does not need Docker API access.

### 10.2. Comparing Log Collection Options

| Goal | Better implementation | Risks/conditions |
| --- | --- | --- |
| App emits its own logs | Write to stdout/stderr; orchestrator log pipeline ships them | Never log secrets; enforce retention/quotas and app context |
| View logs for a Pod/namespace | Kubernetes logs API with tightly scoped `pods/log` RBAC | Scope API tokens/permissions; audit log reads |
| Collect logs from nodes | Platform-managed DaemonSet log agent with read-only curated path if unavoidable | `hostPath` exception, restricted node/service identity, monitor exfil |
| Collect structured traces/metrics | OTLP/OTel collector or managed telemetry gateway | AuthN/TLS, egress allowlist, cardinality/PII controls |
| Read Docker events from host Engine | Trusted node agent on host with minimal API authz | Socket/API highly sensitive; never run in app containers |
| Inspect image scans/SBOMs | Read-only registry API + signature/scan tools | Needs no Docker socket; scope credentials and DB trust |

### 10.3. Kubernetes `pods/log` RBAC Still Needs Restraint

A ServiceAccount can receive `get` on `pods/log` in a **specific namespace** if genuinely needed—never `cluster-admin`. Remember logs often catch accidental **PII/API tokens**, so log-read access remains sensitive. Normal frontend web apps **rarely need a Kubernetes API token** to read logs themselves; route via a shared telemetry pipeline with dedicated owners and audits.

Skeleton Role **to understand resource structure, not a full RBAC design**:

```yaml
# Lab example; apply only with an approved service account and business need.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-logs-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

This Role only takes effect via a **RoleBinding** to a specific identity, and `pods/log` has nuances around `resourceNames`/pods; test with `kubectl auth can-i`/negative cases as that principal **without reading secrets**. Never bind this Role to every ServiceAccount in a namespace; application services have no business reading logs of neighboring workloads without explicit justification.

### 10.4. DaemonSet `hostPath` Exceptions Must Be Reviewed Like Trusted Node Agents

A log agent often needs read-only host logs or a journald socket, yet has **zero default reason** to receive Docker/containerd control sockets, kubelet PKI, `/etc/shadow`, full host root, or registry push keys. When a specific `hostPath` is required:

- **Dedicated namespace and service account**, narrow admission exemption, and node selectors/tolerations matching agent nodes.
- Exact path allowlist, read-only mounts for **read-only data**, and avoid API sockets when alternatives exist.
- Least-privilege UID/GID/caps/seccomp/LSM per runtime needs; never enable `privileged` wholesale.
- Ship logs over approved TLS/identity with secret/PII redaction and retention controls.
- Signed/scanned agent image digests with clear provenance and update cadence; never deploy arbitrary `:latest` tags.
- Audit configs/mount paths for drift and review exceptions/expirations periodically.

A **trustworthy exception** is strictly justified, scoped, and verified—never "DaemonSets are exempt from all policies."

### 10.5. Kubernetes Pod Logs Differ from the Docker Daemon API

`kubectl logs` routes through the Kubernetes API/kubelet flow per permissions without exposing the host Docker socket. That does not render Kubernetes API tokens harmless: broad RBAC can still expose logs or sensitive resources. Govern **both control planes** under least privilege and never mount either control plane's credentials into apps for convenience.

### 10.6. Audit Host Access via Telemetry Without Granting Docker Sockets to Workloads

eBPF/LSM audits, CNI flow logs, and node security agents can report **which processes open UNIX sockets, touch `hostPath`, create containers, or start privileged Pods** per platform capabilities and privacy policy. Deploy **platform-managed node agents** from trusted images/signers with tightly scoped runtime authority; if an eBPF agent requires kernel capabilities/root, govern it as a **high-sensitivity exception** with formal review. Never treat "we have a runtime security agent" as an excuse for apps to mount host `/proc` or `/var/run/docker.sock`.

## 11. Lab A — Docker Bind Mount **Strictly with Dummy Data** and Read-Only Verification

### 11.1. Safety Prerequisites Before Practicing

This lab demonstrates that a bind mount **grants real access** and `readonly` constrains **files** inside the mount—it does not test the Docker socket. You need an authorized lab Docker host where you can run Docker **without attaching sockets to containers**. Never run on production nodes, shared CI runners, or directories containing credentials. Without Docker access, perform **a paper review** and record `NOT_RUN`.

All example paths use **`./safe-lab-data`** inside a controlled working directory; never touch `/etc`, `/root`, `/var/lib`, `/var/run`, home credentials, or shared business data. Before starting, verify working directory and that Docker context targets your lab daemon rather than remote prod:

```bash
# Bash/Linux inside a lab directory containing no real data.
pwd
docker context show
docker version --format '{{.Client.Version}}'

# If context is NOT confirmed as LAB, STOP and do not run docker run.
mkdir -p ./safe-lab-data
printf 'public-demo-data\n' > ./safe-lab-data/readme.txt
```

`docker context show` prints only the context name—**it does not prove** the underlying endpoint is a lab; verify ownership/endpoint per team process. Avoid dumping full `docker info` or `docker context inspect` to public logs if sensitive network identifiers exist.

### 11.2. Positive Test: Reading Only the Permitted Dummy File

```bash
# Do not mount control sockets or sensitive host directories.
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$(pwd)/safe-lab-data,dst=/input,readonly" \
  alpine:3.21 \
  cat /input/readme.txt
```

Expected: `public-demo-data` prints and the process exits. No Docker API socket is mounted. **This is not a security scan of the alpine image**: pin digests, scan, and verify signers per release policy before sensitive use. Test directory UID/GID permissions must allow reads; otherwise `Permission denied` reflects file permissions, not sandbox guarantees.

### 11.3. Safe Negative Test: Cannot Write to Read-Only Test Bind Mount

```bash
# Attempt creating a new file ONLY in the dummy TEST DIRECTORY, never a sensitive host path.
# If the command in the if-branch succeeds, the negative test must FAIL.
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$(pwd)/safe-lab-data,dst=/input,readonly" \
  alpine:3.21 \
  sh -c 'if printf test > /input/should-not-exist.txt 2>/dev/null; then echo UNEXPECTED_WRITE; exit 1; else echo WRITE_DENIED_AS_EXPECTED; fi'
```

Expected: `WRITE_DENIED_AS_EXPECTED` and no `should-not-exist.txt` file in the lab directory. **Confirm on the host** that the file does not exist, yet do not treat this test as proof that all submounts/special sockets are neutralized. `readOnly` governs **filesystem writes**; it **does not** stop **data exfiltration** from readable files or **API calls** over permitted sockets.

### 11.4. Why Not Run the Same Test Against the Docker Socket?

A "negative test" attempting Docker API calls over a mounted socket or spawning new containers can unexpectedly modify **the host daemon** if permissions allow. You do not need that risky action to learn: reviewing Docker docs, manifest/Compose mounts, and socket permissions via **metadata inspection** suffices to conclude **apps must not receive sockets**. Block this at **policy/admission** rather than proving host attacks.

### 11.5. Reading Mount Metadata on Another Lab Container (If Available)

For a team-provisioned lab container authorized for inspection:

```bash
# CONTAINER_ID selected from an existing LAB container; never touch production.
docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '.[] | {Type, Source, Destination, RW}'
```

Once a `docker run --rm` container exits, **no metadata remains to inspect**; that is expected lifecycle behavior, not an audit failure. Labs can use a short-lived platform-provisioned container, without requiring special rootful privileges just to inspect.

### 11.6. Lab A Evidence Template

```yaml
# Internal worksheet, not a Docker Compose/Kubernetes manifest.
exercise_id: DOCKER-MOUNT-LAB-A
docker_context_approved: NOT_VERIFIED
host_is_lab: NOT_VERIFIED
image_ref: alpine:3.21
image_digest: NOT_VERIFIED
source_path: ./safe-lab-data
source_contains_real_secrets: false
mount_mode: readonly
container_user: 10001:10001
positive_read_test: NOT_RUN
negative_write_test: NOT_RUN
host_file_absence_verified: NOT_RUN
socket_mount_present: NOT_CHECKED
expected_security_conclusion: FILESYSTEM_READ_ONLY_FOR_THIS_TEST_BIND
result: INCONCLUSIVE
```

Change `NOT_RUN` to `PASS` only with real output and verified context. `source_contains_real_secrets: false` is a **lab-setup assumption**, meaningless if you point at a different directory.

## 12. Lab B — Blocking `hostPath` with Kubernetes Admission **Without Creating Host Mounts**

### 12.1. Lab Prerequisites

Requires an authorized lab cluster/`security-lab` namespace, a Kubernetes version with platform-configured PSA or VAP, and **the namespace set to `enforce`**. Learners must never alter production namespace policies. If the cluster lacks dry-run permissions or admission isn't configured, record `NOT_RUN`/`POLICY_NOT_ENFORCED` rather than marking non-existent controls `FAIL`.

Before testing:

```bash
# Read-only check of context/namespaces/policy labels in the LAB cluster.
kubectl config current-context
kubectl get namespace security-lab --show-labels

# Inspect VAP/VAP bindings if platform owner grants list access.
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

A namespace labeled `pod-security.kubernetes.io/warn=restricted` **does not** enforce `restricted`: warn-only policies let `hostPath` manifests pass. For custom VAPs using namespace selectors, verify the namespace carries matching labels and Binding `validationActions` includes `Deny`.

### 12.2. Negative Fixture: Pod Mounting a **Harmless Dummy `hostPath`**

```yaml
# NEGATIVE FIXTURE: do not apply live; server dry-run or policy unit test only.
# Harmless path, type Directory (NOT DirectoryOrCreate).
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: noop
      image: alpine:3.21
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: forbidden-hostpath
          mountPath: /input
          readOnly: true
  volumes:
    - name: forbidden-hostpath
      hostPath:
        path: /tmp/lab-forbidden-hostpath-only
        type: Directory
```

The fixture uses a dummy path to test rejecting **any** `hostPath`. Never use real Docker sockets; never use `DirectoryOrCreate`, which could create host paths if applied live. **Never run `kubectl apply` without dry-run**: missing or audit-only policies would start the Pod; the lab tests admission, not kubelet host mounting.

In the lab environment, save the fixture to a temporary file **created by the learner**, then run:

```bash
# Server dry-run: passes through API/admission where supported.
kubectl apply --dry-run=server -f ./deny-hostpath-fixture.yaml
```

**Expected with enforcing PSA/VAP:** the request is rejected for containing `hostPath`, citing Pod Security restricted or the VAP validation rule. If CLI succeeds, scope may be wrong, `enforce` may be missing, the Binding may not match, dry-run may bypass controller logic, or the policy engine may be inactive. **Do not proceed to apply live** to "see if it runs." Verify policy/cluster version with the platform owner.

### 12.3. Positive Fixture: Compliant Pod Without `hostPath`

```yaml
# POSITIVE FIXTURE for policy unit test/server dry-run, no host mounts.
apiVersion: v1
kind: Pod
metadata:
  name: allow-emptydir-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: noop
      image: alpine:3.21
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: workspace
          mountPath: /workspace
  volumes:
    - name: workspace
      emptyDir:
        sizeLimit: 16Mi
```

```bash
# Run in lab after saving the positive fixture to file.
kubectl apply --dry-run=server -f ./allow-emptydir-fixture.yaml
```

Expected: the **hostPath** policy permits it because no `hostPath` exists; PSA Restricted should also allow this `securityContext` **barring other policies**, though dry-run does not check runtime execution or image availability. If rejected by quotas, image policies, or other namespace constraints, classify **the exact blocking policy** rather than disabling gates to force PASS. **Never treat a passing positive fixture dry-run as proof Alpine is CVE-free** or that the app works.

### 12.4. Additional Tests: Mount Aliases and Controller Types

Because policies must block the **hostPath source** rather than just target `/var/run/docker.sock`, add fixtures with `hostPath.path: /tmp/lab...` mounted at `mountPath: /random-alias` to verify it is still denied. Test Deployment/DaemonSet templates via pipeline render/lint as well as Pod admission; test init and ephemeral containers too. A Deployment template with `hostPath` might be accepted by the API if VAP only matches Pods, leaving the controller unable to spawn Pods later; catch it early in CI to prevent silent rollout failures.

### 12.5. Observing Without Creating Unsafe Pods

Inspect `kubectl apply --dry-run=server` responses, cluster admission events/audits (if authorized), namespace PSA labels, VAP bindings/versions, and expected failures. No `kubectl exec` or privileged containers are needed to inspect node paths. If an environment's dry-run skips a webhook due to `sideEffects` config, use **policy unit tests** or equivalent validation rather than real `hostPath` mounts.

### 12.6. Lab B Results Table

| Test | Expected under enforcing policy | Observed |
| --- | --- | --- |
| `K8S-01`: dummy `hostPath` `/tmp/lab-forbidden...` | **DENY** | `NOT_RUN` |
| `K8S-02`: dummy `hostPath` mounted at different alias | **DENY** | `NOT_RUN` |
| `K8S-03`: positive `emptyDir` | **ALLOW** by no-hostPath gate, barring other policies | `NOT_RUN` |
| `K8S-04`: `hostPath` in rendered Deployment template | Flagged by CI/static check; Pod admission denies on create | `NOT_RUN` |
| `K8S-05`: `warn`-only namespace | Emits warning without blocking | `NOT_RUN` |
| `K8S-06`: VAP Binding does not match namespace | VAP does not enforce; flag coverage gap | `NOT_RUN` |
| `K8S-07`: Pod pre-dating policy | Still requires inventory/cleanup; doesn't disappear automatically | `NOT_RUN` |

Successful completion means **understanding policy boundaries and scope**, not launching containers to test host escapes. Archive **namespace, Kubernetes version, policy/Binding revision, enforce verification, test fixtures, and outcomes**—never credentials or Secret values.

## 13. CI/GitOps: Blocking Sockets and `hostPath` from Review to Runtime

### 13.1. Multiple Enforcement Layers Are Needed Because Manifests Change in Many Places

Helm/Kustomize apps may toggle `extraVolumes` via `values.yaml`; operators may spawn DaemonSets from CRs; privileged users may create Pods directly outside GitOps. Simply `grep`-ing a repo before merging PRs is insufficient. Strong designs layer **shift-left + admission + runtime inventory + auditing**:

```mermaid
flowchart TD
    PR[Dockerfile / Compose / Helm / Kustomize PR] --> RENDER[Render effective configuration]
    RENDER --> STATIC[Policy-as-code: no hostPath/socket and risky mounts]
    STATIC --> REVIEW{Codeowner/security approval?}
    REVIEW -->|No| DENY[Block merge/release]
    REVIEW -->|Yes| DEPLOY[GitOps promotion]
    DEPLOY --> ADMIT[PSA Restricted / admission deny hostPath]
    ADMIT -->|Denied| DENY
    ADMIT -->|Allowed| POD[Scheduled Pods + runtime metadata]
    POD --> INV[Periodic drift/volume/host-identity inventory]
    INV --> ALERT[Alert and owner remediation]
    POLICY[Scoped exceptions + policy revision] --> STATIC
    POLICY --> ADMIT
```

A policy running **only in PR CI** can be bypassed by users with high `kubectl` access; admission blocks at the API boundary. Yet admission **does not retroactively remove older Pods**, so runtime inventory must persist. Users permitted to edit namespace labels, policy bindings, or controller deployments can defeat enforcement; protect those exact permissions via RBAC/audits.

### 13.2. Mount Checking Contract for Compose/Manifests

```yaml
# Illustrative policy contract, NOT direct Kyverno/OPA schema.
policy_id: runtime-no-host-controlplane-v1
scope:
  - application_namespaces
  - application_docker_compose_services
default_rules:
  deny_kubernetes_hostPath: true
  deny_rootful_docker_socket_mount: true
  deny_container_runtime_control_sockets: true
  deny_sensitive_host_directories: true
  deny_privileged_for_application: true
  deny_hostPID_IPC_network_by_default: true
  require_explicit_mounted_secrets_inventory: true
  require_nonroot_no_privilege_escalation: true
  require_trusted_image_digest: true
exceptions:
  require_platform_owner: true
  require_security_approver: true
  require_exact_namespace_workload_node_scope: true
  require_path_or_api_scope: true
  require_expiration_and_revalidation: true
failure_behavior:
  unknown_volume_type: REVIEW_OR_DENY
  policy_parser_error: FAIL_CLOSED
  admission_unavailable: FAIL_CLOSED_BY_ORG_POLICY
```

A YAML file reading `deny_kubernetes_hostPath: true` **does not configure Kubernetes by itself**. Implement it in PSA/VAP/Kyverno/Gatekeeper/admission, verify scopes/versions/canonicalization, and test with fixtures. Never normalize unreadable `volumes` to `[]` and call it compliant.

### 13.3. Static Checks Must Inspect Effective Rendered Configs

- **Docker Compose:** `docker compose config` with exact compose files/profiles/env; inspect `services[*].volumes` by `type`, `source`, `target`, `read_only`, plus remote daemon URLs/credentials.
- **Helm:** `helm template` in CI using exact chart version and environment values; inspect Pods/Deployments/DaemonSets/Jobs/CronJobs post-render, plus hooks/operator manifests.
- **Kustomize:** render production overlays rather than scanning `base` and missing patches adding `hostPath`.
- **Raw YAML:** schema-aware parsing of Pods and controller Pod templates; enumerate volume sources, mount modes, and user/namespace fields.
- **IaC:** inspect Terraform/cloud runner setups for rootful Docker sockets, remote Docker TCP APIs, or privileged daemon services.

If any release path lacks coverage, emit **`COVERAGE_GAP`** rather than reporting "0 unsafe mounts" after reading a single file.

### 13.4. CI Statuses to Distinguish

| Result | Meaning | Decision |
| --- | --- | --- |
| `PASS_NO_HOST_MOUNT` | Rendered/effective config contains no forbidden mounts in scope | Eligible for remaining quality gates |
| `BLOCK_HOST_CONTROL_SOCKET` | Docker/containerd/CRI socket or API authority exposed to app | Block release; require redesign |
| `BLOCK_HOSTPATH` | Pod volume uses `hostPath` outside approved exceptions | Block or route to dedicated node-agent workflow |
| `BLOCK_SENSITIVE_PATH` | Compose bind-mounts credentials/host configs/daemon data root | Block and review secret/data migration |
| `BLOCK_PRIVILEGED_HOST_NAMESPACE` | Anomalous `privileged`/hostPID/hostIPC/hostNetwork | Block/review per threat model (`hostNetwork` isn't `hostPath` yet elevates risk) |
| `APPROVED_EXCEPTION` | Legitimate agent needing narrow path, audited with owner/expiry | Allowed within scope under monitoring |
| `INCONCLUSIVE_PARSER_ERROR` | Render/config parsing failed | Fail closed, fix pipeline; never report clean |
| `INCONCLUSIVE_SCOPE_GAP` | CI missed critical controllers/namespaces/daemon contexts | Gather evidence or manual review; never auto-PASS |

### 13.5. Mandatory Negative Tests to Prevent False PASS in Pipelines

Before enabling gates, run unit fixtures covering:

1. Mounting `docker.sock` with `:ro` (still **DENY**).
2. Mounting runtime sockets from containerd/CRI-O (DENY under host control-plane category).
3. Mounting `/etc/shadow`, `/root/.ssh`, `/var/lib/kubelet` read-only (DENY in app scope due to data exposure).
4. Mounting host root under a target alias omitting the word `host` (DENY on forbidden `hostPath`/bind source).
5. Pod using valid `emptyDir` and ConfigMap/PVC (PASS **no-hostPath gate**).
6. Base Compose file clean yet override adds socket (DENY effective config).
7. Admission policy missing namespace match or in `warn` mode (flag **not enforced**, not PASS).
8. Build job calling remote Docker API via `DOCKER_HOST=tcp://...` (audit credentials/network, not only mounts).
9. Unknown/unsupported manifest API types, malformed JSON/YAML, and parser crashes (fail closed / coverage gap).
10. Trusted node agent with **valid exception** scoped to exact namespace/identity/node/path (ALLOW in scope; DENY for other apps).

**Tests 1–4 never require launching a `hostPath` Pod.** Fixtures serve as **inputs to static policy engines or server-side admission dry-runs** on lab clusters, never calling Docker daemon commands from inside containers.

### 13.6. Metadata Attached to Verification Artifacts

```yaml
# Illustrative handoff record, not output from a CI/GitOps tool.
service: invoice-api
git_commit: REPLACE_WITH_REAL_COMMIT
ci_run_id: REPLACE_WITH_APPROVED_RUN
manifest_renderer_version: NOT_VERIFIED
compose_or_helm_inputs: []
admission_policy_revision: NOT_VERIFIED
cluster_and_namespace: security-lab
image_digest: NOT_VERIFIED
host_control_socket_mounts_found: NOT_EVALUATED
hostPath_mounts_found: NOT_EVALUATED
sensitive_host_bind_mounts_found: NOT_EVALUATED
render_coverage: INCOMPLETE
runtime_pod_inventory_timestamp: NOT_RUN
exceptions_used: []
policy_result: INCONCLUSIVE
owner: security-platform
```

Never set `hostPath_mounts_found: 0` if the scanner skipped execution or the API denied namespace reads; `0` is a **measured observation**, never a default for missing data. Restrict artifact store access and sanitize absolute host paths if they expose sensitive tenant IDs or layouts.

## 14. Migrating Workloads: Removing Host Mounts Without Breaking Apps

### 14.1. Inventory Genuine Needs Before Editing Configs

A legacy app might mount `/srv/prod` to "read one settings file," mount the Docker socket to "check container status," or mount `/var/log` to "push logs to a dashboard." Deleting mounts blindly breaks functionality. Identify **which files/APIs are used, frequency, owners, read/write behavior, data classification, update cadence, and required rights**, separating the actual need from over-granted host capabilities.

### 14.2. Replacement Matrix by Need

| Legacy mount / need | Recommended replacement | Migration verification |
| --- | --- | --- |
| `/var/run/docker.sock` to list containers | Platform inventory API or scoped read-only Kubernetes API/logs service | App has no socket; sees only authorized resources |
| Rootful Docker socket for PR image builds | Isolated trusted builder, rootless BuildKit/Buildah, ephemeral VM/managed build | Untrusted jobs cannot reach host daemon; scoped build/push works |
| Host `/etc/hosts`, `/etc/resolv.conf` | Platform DNS/service discovery; approved Pod DNS config | DNS/TLS succeed without node filesystem reliance |
| Host `/etc` just to read config | ConfigMap / curated non-secret file in image / scoped read-only volume | No full `/etc` mount; explicit config versions |
| `/root/.ssh` for Git/API calls | Dedicated deploy key / short-lived workload identity / scoped cred helper | Full SSH keychain unexposed; narrow/TTL access works |
| Host `~/.aws`/cloud CLI configs | Workload identity federation or scoped secret manager | Scoped cloud roles/actions only; refresh and revoke verified |
| `/var/lib/kubelet` for agent Pod metadata | Kubernetes API / downwardAPI / metrics/log APIs | No kubelet certs/tokens exposed; accurate Pod inventory |
| Host `/var/log` for app telemetry | App stdout / OTLP; platform-managed collector | Sufficient logs/traces, zero secret leaks |
| RW host `/srv/app-data` for business files | PVC / managed storage / object storage / APIs | Ownership, persistence, backups, tenancy, and latency verified |
| Host `/tmp` as workspace | Bounded container `tmpfs` or Pod `emptyDir` | Writable paths, cleanup/size caps, no host exposure |
| Docker data root as build cache | BuildKit registry cache / dedicated cache / scoped named volume | Cache hit rate and isolation without touching daemon state |
| Containerd/CRI socket for runtime stats | Platform-managed node metrics / OTel / eBPF agent | App holds zero container management authority |

### 14.3. Phased Migration Process

1. **Discover** all effective mounts and remote Docker API credentials across Compose/Pod templates/live runtimes; confirm **actual paths** and consumers.
2. **Classify** mounts as `control-plane socket`, `host secret`, `host mutable system path`, `business data`, `curated public config`, or `ephemeral data`.
3. **Design** narrower alternatives; never replace a socket with **full-privilege remote Docker TCP credentials**.
4. **Provision** ConfigMaps/PVCs/identities/telemetry/build services and align read/write ownership while keeping a rollback plan.
5. **Functional tests:** startup, file permissions, DNS/TLS, DB/queues, uploads, logs, rolling restarts, and persistent data integrity.
6. **Negative tests:** no Docker/CRI sockets or sensitive `hostPath`s, unauthorized resources inaccessible, SA/RBAC unexpanded.
7. **Canary** with error budgets and alerts; roll out gradually and inspect live Pod manifests/volumes post-update.
8. **Remove** legacy mounts/credentials; revoke unused host rights/extra groups (`docker`), registry tokens, and namespace exceptions.
9. **Document** new trust boundaries, SBOM/image verification, continuous policy gates, and risk-owner approvals.

### 14.4. Data May Require Migration and Backups, Not Just Changing `volumeMount`

Moving a host business-data directory to a PVC/object store can require **controlled data copying, snapshots/backups, consistency locks, permission mapping, checksums, integration tests, and rollback**. Never `rm -rf` legacy host directories immediately when the new app starts; confirm data integrity and restore readiness first. PVC backends vary between `ReadWriteOnce` and `ReadWriteMany` per CSI driver, so scaling stateful apps into multi-replica Deployments requires testing access modes, locking, volume expansion, and consistency guarantees.

### 14.5. Migrating One App Must Not Shift Risk Elsewhere

If removing `hostPath` leads you to grant the ServiceAccount `cluster-admin`, open `NetworkPolicy` to `0.0.0.0/0`, or bake cloud secrets into the image so it keeps running, **remediation is incomplete**. You merely swapped a direct escalation path for a credential/network path. Re-audit **least privilege, secret managers, KMS, CI identities, Docker daemon API access, and runtime telemetry**.

### 14.6. Distinguishing `MOUNT_REMOVED` from `RISK_MITIGATED`

| Status | Meaning | Ticket closure condition |
| --- | --- | --- |
| `CONFIG_UPDATED` | Manifest/Compose removed the mount line | Insufficient; runtime state unconfirmed |
| `BUILD_OR_DEPLOY_PENDING` | PR merged while older Pods/containers still run | Track rollout/`imageID`/controller revisions |
| `MOUNT_REMOVED_IN_RUNTIME` | Runtime metadata confirms no banned sockets/`hostPath` in new Pods | Verify exceptions, app function, and replacement authority |
| `OLD_CAPABILITY_REVOKED` | Old `docker` group/daemon certs/registry tokens/kubelet access revoked | Closes lingering side paths to control plane |
| `RISK_MITIGATED_VERIFIED` | Policy enforces, tests pass, data/identity integrity intact, full evidence | Ticket eligible to close after approval |
| `INCONCLUSIVE` | Missing inventory/RBAC/cluster access or tests unexecuted | Never close solely on green Git status |

### 14.7. Node/Daemon Differences Must Be Tested

In Kubernetes, a `hostPath` may resolve to different files across nodes; verifying one node does not prove **every replica/node pool** migrated cleanly. On remote Docker contexts, bind sources sit on **the daemon host**, so laptop migration scripts can target the wrong host; have owners confirm old/new data locations. With Docker Desktop/WSL2, file-sharing bridges map paths specifically; verify the real daemon context and paths rather than inferring risk from path strings alone.

## 15. Node-Level Exceptions, Rootless/Remote Daemons, and Other Platforms

### 15.1. Every Rule Needs Clear Governance for Exceptions

Clusters have tasks **genuinely operating at node level**: CSI drivers, CNI plugins, runtime/network security agents, hardware device plugins, host log collectors, and backup agents. They may need `hostPath`, host namespaces, or kernel privileges. Yet "needing" them must be proven via **technical docs, vendor support, threat models, and runtime verification**—never exempted just because a Pod's name contains `agent`.

| Exception property | Minimum requirement |
| --- | --- |
| **Owner** | Designated platform/security team, escalation contact |
| **Workload** | Exact namespace, ServiceAccount, controller name, image digest/signer, `nodeSelector`/tolerations |
| **Purpose** | Exact API/file/host behavior needed; why Kubernetes/registry APIs cannot replace it |
| **Scope** | Exact `hostPath` source/volume type/mode/propagation, mount target, required users/nodes |
| **Trust** | Verified publisher/image provenance/SBOM, protected config repo, approved CI release |
| **Least privilege** | Non-root/caps/seccomp/LSM/SA/RBAC/network where applicable; prefer read-only for data files |
| **Audit** | Monitor mounts/API calls/accesses, incidents, host/path drift, and unexpected edits |
| **Lifecycle** | Exception ID, approver, expiry/review date, alternative plan, rollback/runbook |

**An exception allowing a log collector to mount `/var/log` read-only must never silently include `docker.sock`, `/var/lib/kubelet`, or host root.** Never create a broad `privileged` namespace for general apps just because real node agents need privileges.

### 15.2. When Only One API Action Is Needed, Never Grant the Full Docker Control-Plane API

An app needing to "spawn a job container to run a task" does not need management over all containers. Rather than mounting the socket, consider a **narrow platform-managed orchestration service** enforcing authenticated requests, schema validation, image allowlists, resource budgets, network/volume constraints, and audit trails—executing only **designed business actions** instead of forwarding arbitrary Docker APIs.

A `docker-socket-proxy` can reduce risk **if configured deny-by-default across routes/methods, blocking create/exec/mount-modifying endpoints**, yet it becomes a **trusted control-plane component** itself requiring review. Many Docker API endpoints carry complex side effects where HTTP verb filtering is subtle; exposing a poorly restricted proxy attached to a raw socket merely **shifts the risk** from UNIX to TCP. Prefer **narrow Kubernetes Jobs API RBAC** or well-defined service APIs over rolling your own full-access socket proxy.

### 15.3. Rootless Docker Differs from Rootful Sockets, Yet Remains Administrative Authority

Docker Docs note rootless sockets typically live at `$XDG_RUNTIME_DIR/docker.sock` (e.g., `/run/user/<uid>/docker.sock`) rather than `/var/run/docker.sock`. Never block only the literal rootful `hostPath`; **every runtime control-plane socket** warrants review. If a compromised app accesses a builder user's rootless socket, it can control user-owned containers, volumes, registry credentials, caches, and CI artifacts within that user's scope even though modifying root-owned host files is restricted.

In multi-tenant CI, rootless builders **must not share user identities, caches, or credential stores** between untrusted PRs and trusted production releases. Rootless uses user namespaces yet still shares the host kernel and carries resource-control, networking, and storage-snapshot limitations; validate with real tests and ACL isolation.

### 15.4. `userns-remap` Does Not Alter Rootful Daemon Authority

With Docker `userns-remap`, container UID 0 maps to an unprivileged subordinate UID on the host, reducing direct host-file risk. However, **`dockerd` normally still runs as root**. Thus, an app handed the rootful daemon socket bypasses its container UID remapping via daemon API authority. Never mark a socket safe because `/proc/self/uid_map` shows subordinate IDs; verify Docker daemon mode and active API endpoints.

### 15.5. Docker Desktop, WSL2, and Windows Containers

On Windows/Docker Desktop, Docker Engine communicates over **named pipes** (such as `//./pipe/docker_engine`) or inside WSL/Linux VMs via UNIX sockets; native bind mounts traverse file-sharing bridges into the VM. Never look solely for Linux `/var/run/docker.sock` and assume Windows lacks Docker control risks. Service containers granted access to the **Docker Desktop engine named pipe** or elevated Windows container management APIs pose severe risks within daemon/service bounds; threat models must cover **platform/OS isolation, named-pipe ACLs, Docker Desktop VM boundaries, WSL integration, and host users**.

| Environment | Common API/mount | Questions to ask |
| --- | --- | --- |
| Native Linux rootful Docker | UNIX socket `/var/run/docker.sock` | Socket permissions, root daemon, `docker` group, host bind paths |
| Linux rootless Docker | `$XDG_RUNTIME_DIR/docker.sock` | Userns/daemon owner, local user files, build caches/credentials |
| Remote Docker context | `ssh://...` or TLS TCP endpoint | Client identity, authority, API ACLs, daemon host source paths |
| Docker Desktop on Windows/macOS | VM/WSL backend, file-sharing bridges, Windows named pipe | Desktop settings, integration exposure, VM/host filesystem mapping |
| Kubernetes containerd/CRI-O nodes | `containerd.sock`/CRI socket, kubelet state | Runtime API authority, node `hostPath`, admission/agent exceptions |

### 15.6. Rootless/Remote Tools Are Not Automatically a "Container Escape"

Not every socket grants host root; actual privilege depends on **daemon mode, runtime APIs, authorization rules, OS user permissions, and isolation domains**. In reports, classify as `HIGH_RISK_CONTROL_API_EXPOSURE` or `ROOTFUL_HOST_ADMIN_EQUIVALENT` **only with evidence** of a rootful daemon. Avoid claiming every read-only socket mount automatically achieves root escape without checking effective permissions, yet **never allow** socket mounts in untrusted apps merely because current file modes happen to deny connection.

### 15.7. Node Pool Partitioning and Exception Namespace Policies

Clusters hosting legitimate node agents should combine **isolated node pools, tolerations/node affinity, dedicated namespaces with tightly restricted workload-edit permissions, SA-scoped admission policies, auditing, and CNI/IAM boundaries**. Remember taints/tolerations are not standalone security boundaries if untrusted users can add tolerations/affinities or bypass scheduling rules. Protect **RBAC rights to alter PodSpecs/node labels** and enforce at admission; never treat a self-declared `trusted-node=true` label as security proof.

### 15.8. Log Agents Mounting Host Logs Read-Only Remain Scoped Strictly

A `hostPath` reading `/var/log` may be approved for a log agent, yet still inspect **which logs carry secrets, UID/groups, SELinux labels, and submounts** rather than checking `readOnly: true` alone. Restrict to required log files/directories, apply DLP/retention, and audit. If mounting the journald UNIX socket is needed, treat it as a **service API** and audit socket semantics/permissions like other control sockets—never assume every socket is just a text file.

## 16. Secrets and Filesystem Permissions: Closing Side Paths to the Host Control Plane

### 16.1. You Can Omit Socket Mounts Yet Still Expose Host/Docker Authority via Credentials

A service with zero `hostPath`s can still receive a **Docker mTLS client key, host admin SSH private key, cloud VM management token, or `cluster-admin` kubeconfig** via environment variables or Secrets. If that credential unlocks **remote daemon APIs** or privileged node workloads, equivalent control-plane compromise still occurs. Audit **every pathway to privileged actions**, covering filesystem mounts, named pipes, environment variables, mounted/projected secrets, network API endpoints, and cloud IAM roles.

### 16.2. Host Secrets vs. Pod Secrets

| Secret source | Risk | Better design |
| --- | --- | --- |
| Bind-mounting host `/root/.aws` read-only | Exposes extra profiles/refresh tokens beyond app scope | Per-service/role workload identity, least-privilege cloud IAM |
| Bind-mounting host SSH key directory read-only | Exposes host/admin keys and unrelated credentials | Repo/action-scoped deploy key, short-lived identity, policy-gated SSH agent |
| Bind-mounting kubelet PKI/config read-only | Can expose node identity/certs/client configs per filesystem | Read-only scoped SA via Kubernetes API; never mount kubelet state |
| Docker mTLS client cert/key in app Pod | App can control remote daemon per certificate authority | Trusted admin/release service with scoped API roles and dedicated certs |
| Scoped Kubernetes Secret volume | App can still read granted secrets, risking theft on RCE | Mount only needed secrets, enforce modes, expiry/rotation, RBAC/review |
| App credentials baked into OCI layers | Secrets persist in image/registry caches/history | Secret managers, workload identities, build-only BuildKit secret mounts |

### 16.3. Read-Only Secrets/ConfigMaps Are Still Readable by the Process

In Kubernetes, ConfigMaps hold non-secret configuration; Secrets and ServiceAccount projected tokens carry sensitive identities. A `readOnly: true` volume prevents **writes via the mount** per semantics, not reads by authorized processes. Under RCE, attackers can abuse **every credential validly granted to the process** across its role scope. Enforce **least privilege on backend services/IAM, token audiences/TTLs, auditing, and separation of duties** rather than relying on read-only mounts for confidentiality.

### 16.4. Never Print Full Env, Tokens, or `docker inspect` While Investigating Mounts

Diagnostic commands like `env`, raw `docker inspect`, `kubectl get pod -o yaml`, or `set -x` can dump **authenticated registry URLs, service tokens, cloud auth hints, file paths, or sensitive annotations** into CI logs. When auditing host mounts, output only **Mounts Source/Destination/Mode, volume type, Pod/namespace/node, image digest, and policy status**. When checking permissions, log **identity names/scopes**, never raw tokens or private keys.

### 16.5. Revoke Lingering Group Memberships and Endpoint Credentials Post-Migration

After removing Docker socket mounts from apps/containerized CI, audit **residual paths**: runner users still in the `docker` group, Docker remote mTLS certs in secret stores, admin SSH keys, cloud IAM roles able to launch rootful hosts, or broad API proxies. Lingering alternate paths merely relocate risk. Remediation must **revoke/rotate credentials**, separate trusted vs. untrusted identities, restrict daemon exposure, audit changes, and verify unauthorized actions fail.

### 16.6. Restrict Privileges Beyond Socket File Modes

A Linux socket has owner/group/mode/ACL, yet modes can shift after package upgrades, daemon restarts, group edits, shared mount namespaces, or backup restores. Even if app UID 10001 currently sits outside the `docker` group, mounting the socket **unnecessarily** leaves a latent risk path ready to activate on drift. Security by design means **never mounting the endpoint**; ACLs/LSMs serve as secondary layers for authorized administrators.

### 16.7. Prove Authority Restrictions Without Reading Real Secrets

You never need to open `/root/.ssh/id_rsa` or `/var/lib/kubelet/pki` in labs to evaluate risk. Use **metadata-only inventories, policy parsers, dummy key fixtures, namespace admission, and IAM scope reviews**. To prove a service cannot read host data, ensure **no mount/API capability** is granted in the first place—never attempt accessing real secrets just to screenshot "Access denied."

## 17. Incident Response When Exposed Docker Sockets or Host Credentials Are Detected

### 17.1. `HOST_SOCKET_EXPOSED` Differs from `HOST_COMPROMISED`

Discovering an app Pod/container mounting a rootful Docker socket is a severe **configuration vulnerability** or exposure, yet **does not alone prove** an actor called the Docker API or compromised the host. Classify across at least three tiers:

| Tier | Scenario | Conclusion/action |
| --- | --- | --- |
| **Configuration exposure** | Socket/`hostPath` exists, zero evidence of unauthorized calls | P0/P1 triage by exposure, immediate containment/change control, historical review |
| **Suspected misuse** | Unexpected Docker/runtime requests, out-of-band containers, unauthorized image/tag ops, host file anomalies | Activate IR investigation, scope identities/nodes, preserve evidence |
| **Confirmed host/cluster compromise** | Confirmed abuse of daemon authority/host creds or persistence/data tampering | Host/node containment, credential rotation, clean rebuild/recovery, data integrity review |

**Never treat "no alerts seen" as proof of non-abuse**: Docker daemon/audit plugins may not log all API calls, eBPF/security telemetry may lack coverage, and attackers could pivot via alternate host credentials.

### 17.2. Phased Playbook

| Phase | Actions | Key evidence |
| --- | --- | --- |
| **1. Detect** | Policy/admission alerts, GitOps diffs, Docker/K8s volume inventory, node security agents | Namespace/Pod/container/node, source/target paths, API type, policy revision, first-seen |
| **2. Scope** | Map image digests, SA/RBAC, CI identities, mounted host paths, runtime sockets, co-located workloads | Pod status/manifests, Docker inspect Mounts, node pools, owners |
| **3. Contain** | Restrict input/traffic to affected apps, block rollouts reintroducing sockets, revoke needed creds | Change approvals, admission denials, network/IAM actions, availability |
| **4. Preserve evidence** | Archive audit logs, runtime/process/flow events, CI/SCM history, registry events, node/daemon configs with timestamps | Access-controlled evidence store, chain of custody, zero raw secret dumps |
| **5. Assess misuse** | Hunt unauthorized container/volume/image edits, host file integrity, privileged workloads, cloud/API credential usage | Activity diverging from release/ops timelines and attack vectors |
| **6. Remediate** | Remove socket/`hostPath`, deploy replacements, revoke `docker` group/client certs/SSH/admin keys | Updated Compose/Pod + CI/admission PASS, old capability revoked |
| **7. Recover** | If compromised, replace nodes/runners from trusted images; verify data/volumes/PVCs/backups and credentials | Clean host attestation, app/DB function, live Pod `imageID`s |
| **8. Follow-up** | Root cause, exception audits, negative tests, runtime alerts, policy onboarding | Owners/deadlines, verified CI and admission coverage |

**Never perform reflexive mass deletions or force-delete stateful Pods.** If nodes/hosts hold business data or uncollected forensics, hasty deletion destroys evidence and corrupts data/leases/queues. Coordinate containment, backup/restore, and availability with IR and SRE owners.

### 17.3. Assessing Impact After Unauthorized Rootful Docker Daemon Access

If evidence shows attackers invoked the rootful Docker API, assume **the host daemon and every host resource within its authority** may be impacted, not solely the initial container. Inspect:

- New containers spawned outside CI/release approvals, abnormal host mounts, or containers with altered privileges/host namespaces.
- Image/tag/volume/network changes and uninventoried containers; correlate against registry/CI/Kubernetes events.
- Host process/file/service integrity, startup persistence mechanisms, and SSH/registry/cloud credentials possibly read or altered.
- Kubernetes node identity/kubelet PKI/API actions if the host holds cluster privileges; assess cluster-wide blast radius.
- Deleted/altered logs or telemetry gaps following the suspected window; never treat missing data as proof of innocence.
- Business data/backup integrity across mounts and remote stores; post-incident credential/client-cert misuse.

**Never run daemon-mutating commands to "see what an attacker could do"** during a live incident. Rely on IR-approved audit metadata/forensic tooling; if a host is compromised, outputs queried directly from that host lose full trustworthiness, so correlate with external audit, registry, and cloud logs.

### 17.4. Rootless Daemon Exposure Can Still Be a Severe Incident

If an app mounts a rootless daemon socket, impact may stop short of rootful host root, yet attackers can still seize **user-owned build containers/volumes, registry push tokens, and CI artifacts**. A rootless builder authorized to sign/release production images enables **supply-chain compromise** without ever touching `/etc/shadow`. IR must evaluate **user/builder/registry privileges**, not focus narrowly on host UID 0 escalation.

### 17.5. Host Secret Read Exposure Must Evaluate Exfiltration

A Pod mounting `/root/.ssh` or `/var/lib/kubelet` read-only without a socket still incurs credential theft risk. If file reads or egress occur, determine **key/token types, lifetimes, audiences/scopes, and destination systems**. Revoke/rotate potentially exposed identities per IR approval and inspect anomalous activity at registry, cloud, Kubernetes, and SSH servers. Never paste private key contents into incident tickets as "evidence."

### 17.6. Kubernetes Rollback and Node Replacement

For unauthorized `hostPath` Pods without misuse, remediation updates **manifests, images/policies via GitOps, and rolls out cleanly**. With confirmed host compromise, **restarting Pods alone never guarantees a clean node**: attackers may have altered host services/data or stolen node credentials. Evaluate cordon/drain/node replacement/immutable node re-provisioning per IR/SRE runbooks and stateful impact, audit cloud control planes, and rotate affected credentials. Draining/recreating nodes never revokes copied registry or Kubernetes keys.

### 17.7. Incident Record Template — Intentionally Avoids Jumping to Conclusions

```yaml
# Security case worksheet, not proof an actual incident occurred.
incident_id: HOST-MOUNT-DEMO-001
trigger: UNEXPECTED_RUNTIME_SOCKET_MOUNT
cluster_or_docker_context: NOT_VERIFIED
namespace: security-lab
workload: invoice-api
image_digest: NOT_VERIFIED
node: NOT_VERIFIED
mount_source: /var/run/docker.sock
mount_target: /var/run/docker.sock
mount_mode: readonly
daemon_mode: UNKNOWN_ROOTFUL_OR_ROOTLESS
socket_accessible_to_process: NOT_TESTED
host_credentials_present: NOT_REVIEWED
first_observed_at: NOT_VERIFIED
api_misuse_evidence: UNKNOWN
host_integrity_review: NOT_RUN
cloud_or_registry_identity_review: NOT_RUN
data_integrity_review: NOT_RUN
containment_status: NOT_DECIDED
old_capabilities_revoked: NOT_RUN
alternative_implemented: NOT_RUN
policy_enforced: NOT_RUN
incident_owner: NOT_ASSIGNED
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
decision: INCONCLUSIVE
```

This file is a **lab template** for practicing reviews without mounting real sockets. `mount_mode: readonly` never lowers Docker API risk. `api_misuse_evidence: UNKNOWN` **does not mean** `NO_MISUSE`; if telemetry is missing, explicitly record the blind window.

### 17.8. Fixing Configuration and Responding to Compromise Are Parallel Tracks

Removing a socket from a Deployment closes **future exposure for new Pods**, yet does not sanitize compromised hosts/nodes, revoke leaked tokens, or verify data integrity. When IR confirms compromise, execute **host, supply-chain, identity, and data recovery**. Conversely, catching an anti-pattern inside an unmerged PR calls for **blocking merge, adding static checks, and developer education**—not declaring a production breach.

## 18. Comprehensive Lab Exercise: Controlling Mounts in `invoice-api`

### 18.1. Simulated Scenario and Safety Boundaries

In a DevSecOps environment, `invoice-api` is packaged as a non-root OCI image, yet a legacy Compose template and Kubernetes Deployment mount the Docker socket for a monitoring script. The team wants to **remove the mount**, migrate logging/inventory to managed services, and enforce policies against recurrence. This lab requires neither calling socket APIs nor reading real sensitive paths.

| Simulated component | Data/function | Constraint |
| --- | --- | --- |
| `invoice-api` | Web API handling requests and writing data | Zero host mounts or Docker/CRI credentials |
| `invoice-config` | Non-secret ConfigMap | Mounted read-only, zero passwords/tokens |
| `invoice-data` | Lab storage-driver PVC | Zero direct `hostPath` references in Pod |
| Log pipeline | stdout/stderr + platform-managed collector | No `docker.sock` granted to app |
| CI build | Dedicated trusted builder or rootless/managed build | Untrusted PRs get zero host daemon sockets |
| Admission | PSA Restricted and/or VAP denying `hostPath` | `enforce` on lab namespace, not merely `warn` |
| User credentials | Function-scoped SA/IAM | `automountServiceAccountToken: false` when app skips K8s API |
| Test host filesystem | `./safe-lab-data` with public dummy content | Never mount `/var/run`, `/etc`, `/root`, `/var/lib` |

### 18.2. Step 1 — Identify Risky Configurations During Review

Learners review the **anti-pattern manifests** in Sections 5.1 and 6.2 and classify every mount:

| Source | Classification | Action |
| --- | --- | --- |
| `/var/run/docker.sock` | Host control-plane API; rootful admin-equivalent if reachable | **DENY** app workload; remove, migrate business logic to trusted service |
| `/root/.ssh` | Host identity private keys; confidentiality risk | **DENY**; replace with scoped identity |
| `/var/lib/kubelet` | Node state/credentials; cluster impact | **DENY**; use Kubernetes API/downwardAPI properly |
| `/srv/production-data` | Mutable host business data | Migrate to PVC/storage/backups with testing; never delete data blindly |
| `/tmp/lab-forbidden-hostpath-only` | `hostPath` test fixture | **DENY** by policy even though path is harmless |
| `emptyDir`, curated ConfigMap/PVC | No direct `hostPath` in Pod | **Potentially ALLOW**, subject to storage/identity review |

**Never use public production nodes** to test whether the Docker socket can be abused; identify risk via **metadata/policy** and redesign.

### 18.3. Step 2 — Inventory Live Runtime and Document Scope

On an authorized lab cluster:

```bash
kubectl config current-context
kubectl -n security-lab get pods -l app=invoice-api -o wide

# List only hostPath source paths without reading file contents.
kubectl -n security-lab get pods -o json \
  | jq -r '
      .items[] as $pod
      | ($pod.spec.volumes // [])[]
      | select(.hostPath != null)
      | [$pod.metadata.name, .name, .hostPath.path]
      | @tsv'
```

Empty output indicates no `hostPath` on current Pods **inside the inspected namespace**, yet Deployment/DaemonSet templates, container runtimes/remote Docker API creds, other namespaces, and RBAC visibility gaps still need auditing. Never declare "zero host mounts across the cluster" after scanning only `security-lab`.

### 18.4. Step 3 — Prepare Replacement Designs Before Removing Mounts

- Replace in-app `docker ps` scripts with a **platform inventory API** or platform-owned read-only Kubernetes metrics/logging service if genuinely needed.
- Replace host data bind paths with PVCs/object storage verified for ownership, backups, and consistency.
- Replace host configs with ConfigMaps or non-secret files baked into images.
- Replace host cloud/SSH credentials with narrowly scoped workload identities/credential services; **never copy host private keys**.
- Use trusted build services/isolated builders for CI without mounting runtime sockets into app Pods.
- Add negative tests for `hostPath` in both CI rendered manifests and admission.

Never remove a `hostPath` holding a **production database** simply by editing YAML without migration/rollback plans; data loss is a severe operational risk alongside host escapes.

### 18.5. Step 4 — Prove Policy Rejects Invalid Configs

Use the **two fixtures** from Lab B in an authorized namespace and run **server dry-run**; `deny-hostpath-fixture` is expected to be denied, while `allow-emptydir-fixture` passes the `hostPath` gate. Without active admission, run **static policy unit tests** instead of creating live `hostPath` Pods. Record:

```yaml
# Verification worksheet — no live results yet.
namespace: security-lab
cluster_version: NOT_VERIFIED
psa_enforce_level: NOT_VERIFIED
vap_policy_and_binding: NOT_VERIFIED
negative_hostpath_dry_run: NOT_RUN
positive_emptydir_dry_run: NOT_RUN
existing_hostpath_pods_inventory: NOT_RUN
template_render_check: NOT_RUN
```

A `DENY` from `kubectl apply --dry-run=server` does not prove **no older `hostPath` Pods remain running**; run live inventory/rollout checks. A positive fixture may still fail another policy like unsigned images or quotas; classify the exact cause rather than disabling policies wholesale.

### 18.6. Step 5 — Migrate, Canary, and Verify New Runtime State

1. Review the revised Compose/Deployment **free of sockets/`hostPath`**, with data/config volumes provisioned.
2. Build/scan the image through a pipeline enforcing signers/digests/registry trust per module; never widen app permissions to compensate for removing the socket.
3. Run functional tests: startup, readiness, DB writes, temp files, config reads, queues/logs, API AuthN/AuthZ, and graceful shutdown.
4. Canary/rollout to authorized namespaces, monitoring error rates, resource metrics, and policy denial events.
5. Inspect Pod `imageID`s, volume specs, and effective runtime mounts across **all replicas/node pools**.
6. Review leftover Docker/CRI/SSH/mTLS/cloud credentials and SA/RBAC, revoking anything unused.
7. Document **residual risks** (PVC backend/identity/logging agent exceptions) and next review date.

### 18.7. Step 6 — Security Failure Scenarios

| Scenario | Expected decision | Rationale |
| --- | --- | --- |
| App has no `hostPath`, only `emptyDir`/PVC/ConfigMap | **PASS no-hostPath check** if scan coverage is complete | Still needs checks for PVCs/secrets/RBAC |
| App declares read-only Docker socket mount | **DENY** | `readOnly` does not restrict Docker APIs |
| App declares containerd/CRI socket instead of `docker.sock` | **DENY** | Still a host runtime control plane |
| Remote Docker context with mTLS admin key given to app | **DENY/REDESIGN** | Changing transport does not revoke authority |
| CI PR job wants rootful Docker socket mount | **DENY untrusted job** | Isolated/managed builder required |
| Pod Security namespace only warns instead of enforcing | **POLICY_NOT_ENFORCED** | Requires `enforce`/admission scope and audit |
| App fails due to missing PVC/file permissions | **NOT READY**, fix storage/ownership | Never disable `hostPath` policy as a workaround |
| DaemonSet node log agent has scoped `hostPath` exception | **MANUAL/APPROVED_EXCEPTION** | Owner, exact path/mode, node identity, expiry, audit |
| Policy parser crashes or API unreachable | **INCONCLUSIVE/FAIL_CLOSED** | Never report 0 mounts on missing data |
| Socket removed from Pod yet node shows compromise evidence | **IR CONTINUES** | Removing mount does not sanitize host/credentials |

### 18.8. Grading Rubric

| Criterion | Meets expectations when |
| --- | --- |
| **Root cause** | Explains why a rootful Docker socket is host daemon authority, not a log file |
| **Sensitive mounts** | Distinguishes API sockets vs. host credentials/data vs. curated app configs |
| **Semantics** | Never treats `:ro`, non-root, seccomp, or `privileged:false` as substitutes for removing sockets |
| **Alternatives** | CI builds, logging, and app data migrate to properly scoped builders/APIs/PVCs/ConfigMaps/Secrets |
| **Policy** | PSA/VAP match namespace/mode/Bindings, tested with denied and allowed fixtures |
| **Runtime** | Inventories Pods/Compose effective mounts and actual node/daemon scope rather than PR YAML alone |
| **Regression** | App functions, storage stays consistent, and non-root/network/identity remain unweakened |
| **Incident readiness** | Playbooks cover credential rotation/node IR without running live exploits |
| **Governance** | Exceptions hold owners/scope/expiry and monitoring; scanner errors never yield false PASS |

### 18.9. Gherkin Acceptance Tests

```gherkin
Feature: Application runtime does not expose host control-plane mounts

Scenario: A regular application Pod cannot request hostPath
  Given Pod Security Restricted or equivalent admission policy is enforced
  And the namespace and policy binding cover the application
  When a Pod manifest contains any hostPath volume
  Then admission denies the request
  And an audit record identifies the denied workload and reason

Scenario: Read-only Docker socket is still forbidden
  Given a Docker or Compose service mounts /var/run/docker.sock read-only
  When the configuration is evaluated for an untrusted application
  Then the security policy blocks the configuration
  And the service owner must select an alternative to daemon API access

Scenario: Safe data mounts remain functional
  Given a test-only directory contains no secrets
  And it is bind-mounted into a container with read-only semantics
  When the container reads the expected fixture file
  Then the read succeeds
  And writing to the read-only test mount is denied

Scenario: Application migration removes effective host mounts
  Given an existing app has an unauthorized hostPath in its template
  When a reviewed configuration replaces the mount with scoped volumes
  And CI and admission checks pass
  Then runtime inventory confirms no forbidden hostPath in new Pods
  And application functionality and data integrity tests pass

Scenario: Scanner failure does not mean no unsafe mounts
  Given cluster inventory cannot list a required namespace
  When the runtime mount audit runs
  Then the result is incomplete or inconclusive
  And the release report does not claim zero unsafe mounts
```

Gherkin represents **expected test specifications**, not live cluster runs; implementation requires independent fixtures and recorders capturing exact policy/source versions, timestamps, Pod/CRI identities, and approval trails—never record PASS without evidence.

## 19. Common Mistakes When Mounting Sockets and Host Directories

| Inaccurate claim | Why it is wrong or incomplete | Proper design or verification |
| --- | --- | --- |
| "`docker.sock` is just a file; mounting read-only makes it safe." | UNIX sockets are API endpoints; filesystem RO does not restrict Docker API verbs | Never mount sockets into apps; audit daemon authority and identity |
| "`docker.sock:ro` only allows `docker ps`." | API clients can invoke mutating methods over the socket if permitted | Separate inventory API with allowlists, RBAC/audit; never forward raw Docker APIs |
| "A `USER 10001` container can't abuse the Docker daemon." | If socket permissions allow, the daemon executes requests under daemon authority | Remove the mount; UID/GID/ACLs are secondary, not primary controls |
| "`privileged: false` proves the Docker socket isn't risky." | Unprivileged processes can still call the daemon to spawn privileged resources | Block socket/API capabilities at runtime/admission |
| "`allowPrivilegeEscalation: false` disables the Docker daemon API." | `no-new-privs` affects the process, not daemon authorization | Remove sockets/control credentials; restrict admin services separately |
| "seccomp `RuntimeDefault` stops all UNIX socket abuse." | Standard socket open/send syscalls normally remain allowed | Enforce API/authorization boundaries rather than relying on seccomp alone |
| "Dropping ALL Linux capabilities means zero host privilege." | Docker API, Kubernetes, and cloud IAM rights live outside process capabilities | Review mounts/sockets/SA/credentials/network alongside capabilities |
| "Adding users to the `docker` group is harmless CLI convenience." | On rootful daemons, the `docker` group holds very high authority | Restrict group membership/host logins; use trusted admin contexts |
| "Rootless Docker makes sharing sockets with all Pods safe." | User-owned images, volumes, caches, and credentials remain exposed via socket | Rootless shrinks impact yet still forbids sockets in untrusted apps |
| "`userns-remap` means the Docker daemon isn't root." | `userns-remap` maps container UIDs while `dockerd` remains root | Inspect daemon mode; distinguish rootless from `userns-remap` |
| "Switching the Docker socket to TCP/mTLS solves everything." | Transport authentication does not narrow API authority of valid clients | Enforce AuthZ/identity/scope; never hand admin certs to apps |
| "A password-protected socket proxy makes all operations safe." | Proxies may still expose create/modify container endpoints | Deny-by-default API design, path/method/semantic tests, and audits |
| "No literal `/var/run/docker.sock` means no engine API access." | Misses aliases, containerd/CRI sockets, rootless paths, Windows pipes, remote APIs | Inventory source volumes + env/context/credentials + host daemon endpoints |
| "Mounting `/var/lib/docker` for caching is harmless." | Holds daemon state/images/volumes, risking leaks and corruption | Use BuildKit registry caches, dedicated caches/runners |
| "A `hostPath` is only risky if it mounts `/`." | A single socket, key file, or narrow node cred dir can be critical | Classify by authority/secret/data; deny app `hostPath` by default |
| "Mounting `/root/.ssh:ro` doesn't leak data." | Read-only still allows reading private keys if permissions permit | Use scoped identities/secret managers; never mount host keychains |
| "A `hostPath` with type `Socket` means Kubernetes blocks it." | `hostPath.type` describes source type, not an access restriction | Enforce PSA/VAP denying `hostPath` and RBAC |
| "Kubernetes dropped Docker, so runtime sockets aren't a worry." | Containerd/CRI-O and kubelet endpoints remain node control planes | Block all `hostPath`/runtime control APIs, not just Docker filenames |
| "PSA Restricted checks all remote Docker APIs and cloud tokens." | PSS inspects Pod security fields, not arbitrary network credentials | Enforce IAM/network credential controls, API inventories, secret scans |
| "PSA label `warn=restricted` blocks dangerous Pods." | `warn` only warns; `enforce` blocks within configured scope | Verify `enforce`, exemptions, and namespace coverage |
| "Having a VAP Policy means every Pod is enforced." | Requires a Binding, `matchResources`, namespace labels, and matching modes/versions | Verify Bindings plus negative and positive admission tests |
| "VAP blocking Pods stops bad Deployment templates at API save." | Pod-matching policies may let controller objects save while failing Pod creation | Combine CI render/static checks + Pod admission + events |
| "Pre-existing Pods vanish automatically when PSA/VAP is enabled." | Admission checks requests, not already-running Pods | Maintain runtime inventories, rollouts, and owned remediation |
| "Regexing `mountPath` detects `hostPath` sufficiently." | Target paths can be renamed; source paths and types decide risk | Join volume names and check `spec.volumes[].hostPath` across all consumers |
| "Grepping `docker.sock` in the repo is enough." | Overrides, Helm templates, remote endpoints, and daemon proxies stay hidden | Effective rendering, schema-aware CI, runtime audits, endpoint inventories |
| "`hostPath` `readOnly: true` stops reading secrets." | Restricts mount writes only, not content reads | Never mount host secret paths; supply scoped/TTL secrets |
| "Read-only rootfs means zero writable host access." | Volume mounts remain writable independent of rootfs | Review every volume, source, mode, ACL, and side effect |
| "ConfigMaps are suitable for cloud passwords." | ConfigMaps are non-secret configs lacking secret semantics | Use Kubernetes Secrets / external secret managers / workload identities |
| "A read-only Secret volume prevents token theft." | Compromised processes can read tokens granted to them | Enforce scopes, TTLs, audits, rotation, and workload separation |
| "PVCs never touch the host filesystem." | CSI/local PV backends may use node storage with separate authority | Review StorageClasses/PVs/CSI drivers, tenant ACLs, and encryption |
| "`emptyDir` needs no size cap since it deletes with the Pod." | Can cause node disk pressure/OOM and expose temp data while Pod lives | Enforce `sizeLimit`, quotas, cleanup, and app security/privacy |
| "`subPath` always prevents reading outside scope." | Still depends on parent volume, runtime version, and path handling | Never rely on `subPath` to justify overly broad `hostPath` |
| "`DirectoryOrCreate` merely checks directory existence." | Creates directories on the host node if missing | Ban `hostPath` in apps; use PVCs/ConfigMaps/`emptyDir` |
| "`hostNetwork` and `hostPID` are irrelevant to mounts." | Combined host namespaces transform blast radius and trust boundaries | Audit complete Pod `securityContext`/namespaces/mounts together |
| "Node log agents need `/var/run/docker.sock` to read stdout." | Platforms provide stdout/OTLP/read-only collector APIs without daemon sockets | Use stdout/OTLP/read-only APIs, or narrow exceptions if truly needed |
| "DaemonSets are trusted and exempt from all policies." | Compromised agents hold high node privilege | Enforce exact image/signer/SA/node/path, expiry, and monitoring |
| "Enabling `privileged` fixes volume permission errors cleanly." | Expands kernel/host attack surface and opens escalation paths | Fix UID/GID/`fsGroup`/storage ownership and run functional tests |
| "Host bind mount source paths come from the CLI laptop." | With remote Docker, sources reside on the Docker daemon host | Inspect actual daemon context/host paths |
| "Docker Desktop VM means the native host is completely insulated." | File-sharing bridges, named pipes, and integrations create distinct boundaries | Review Desktop/WSL/Windows access and engine/named-pipe permissions |
| "Only Linux has sockets; Windows has zero Docker control risk." | Windows Engine/Desktop expose named pipes and remote endpoints | Audit Windows named-pipe ACLs, containers, and remote Docker APIs |
| "Signed images/clean SBOMs make `hostPath` Pod mounts safe." | Image content trust is independent of granted runtime capabilities | Enforce admission/runtime config policies alongside image verification |
| "No runtime alert means the Docker socket wasn't abused." | Telemetry can lack coverage or abuse can mimic valid API calls | Separate exposure vs. misuse; correlate daemon/host/registry events |
| "Deleting the socket line in Git fixes production." | Older Pods/containers or remote certs/tokens remain active | Deploy/reconcile runtime, audit mounts, and revoke credentials |
| "Deleting the Pod suffices after unauthorized socket abuse." | Hosts, nodes, credentials, and data may already be compromised | Execute host-scope IR, rotate/revoke creds, rebuild nodes, check data integrity |
| "Scanner parser errors mean zero host mounts." | Missing evidence is never a clean bill of health | Fail closed/`INCONCLUSIVE`; fix scanner coverage |
| "Negative tests must launch a privileged container via the socket." | Unnecessary and dangerous on real hosts | Verify static/admission denials and endpoint authority via docs/metadata |
| "Migrate data by wiping host directories and creating PVCs." | Risks data loss with zero rollback/consistency | Back up/snapshot, copy/verify, canary, and decommission safely |

### 19.1. Defining a Verifiable `NO_UNSAFE_HOST_MOUNTS` Conclusion

Such a conclusion holds value only with an **explicit scope**: clusters, Docker daemon contexts, namespaces, Pods/controllers, Compose files/profiles, date/time, policy versions, tool permissions, and exception boundaries. Never claim "zero host mounts across the system" from inspecting a single Deployment. Use explicit statuses:

```yaml
# Illustrative logical statuses for dashboards/policy backends.
mount_evaluation_statuses:
  - PASS_IN_SCOPE
  - DENY_HOST_CONTROL_SOCKET
  - DENY_SENSITIVE_HOST_PATH
  - APPROVED_PLATFORM_EXCEPTION
  - INCONCLUSIVE_MISSING_INVENTORY
  - INCONCLUSIVE_PARSER_ERROR
  - RUNTIME_DRIFT_DETECTED
```

Every status requires **machine-readable evidence and human review**. Observing a mount does not prove whether the container user can read/write/invoke the socket; however, policies **prohibit unnecessary mounts by design** to eliminate risk before file permissions ever drift.

### 19.2. Initial Triage Priorities by Finding Type

| Finding | Initial priority | Action |
| --- | --- | --- |
| Public app with reachable rootful Docker socket | **Emergency/security review** | Curb exposure, cut socket, start IR assessment, remediate immediately per policy |
| Untrusted CI PR job mounting rootful socket | **High/critical supply-chain risk** | Isolate runner, switch builder, revoke credentials, audit recent jobs |
| Pod mounting kubelet PKI/host cloud creds read-only | **High confidentiality/identity risk** | Remove mount, assess reads/sharing, rotate/revoke if needed |
| Business app with writable `/srv/data` bind mount | **Integrity/availability risk** | Controlled storage migration, backups, tenant isolation |
| Trusted node log agent with scoped read-only logs and valid exception | **Review/monitor** | Keep least-privilege mounts, classify data, enforce expiration |
| App lacks host mounts yet holds Docker admin mTLS cert | **Control-plane remote access risk** | Revoke credential, migrate to narrow functional API |
| Cluster audit blocked by missing namespace RBAC or parser error | **INCONCLUSIVE** | Obtain proper permissions/evidence; never report clean |

These are suggested groupings rather than rigid SLAs; real urgency depends on exposure, app inputs, daemon mode, host data, CI trust, node/cluster blast radius, and vulnerability intelligence. Never assume confirmed compromise solely from a manifest.

## 20. Pre-Release Prevention and Verification Checklist

### 20.1. Preflight: Images, Docker Daemons, and Nodes

- [ ] Verified Docker contexts/daemon hosts, distinguishing Linux rootful, rootless, remote SSH/mTLS, and Docker Desktop/Windows named pipes.
- [ ] Enumerated **control-plane API endpoints**: reachable Docker/BuildKit/containerd/CRI-O/kubelet sockets and remote endpoints per principal.
- [ ] Audited `docker` group membership, rootless daemon owners, and remote client certs; limited to trusted admin/build identities.
- [ ] Zero untrusted apps/PR runners mount a **rootful Docker daemon socket**, even with `:ro`, non-root, or seccomp.
- [ ] Rootless sockets are not shared with untrusted apps solely because the daemon lacks host root; CI/cache/registry credentials remain protected.
- [ ] Separated tag/image digests and OCI signatures/SBOMs from runtime mounts (trusted image **does not equal trusted Pod**).
- [ ] Checked Docker bind mount sources on **the daemon host**, never confusing with local CLI paths.

### 20.2. Host Filesystem Mounts and Sensitive Data

- [ ] App workloads never mount `/`, `/etc`, `/root`, host SSH/cloud creds, kubelet PKI/state, Docker/containerd data roots, or host `/proc`, `/sys`, `/dev` without extraordinary approved exceptions.
- [ ] Classified every `hostPath`/bind source as **control socket API / host identity secret / mutable host system / business data / curated non-secret input**.
- [ ] Evaluated `readOnly` accurately: restricts file writes, **does not stop secret reads or socket API methods**.
- [ ] Reviewed `DirectoryOrCreate`, `FileOrCreate`, symlinks, nested mounts, propagation/`subPath`, and node-dependent paths.
- [ ] Zero secrets in ConfigMaps, Dockerfile `ARG/ENV`, app logs, image layers, or mounted registry push tokens.
- [ ] App data uses **PVCs/managed storage/object stores** per ownership/encryption/backup/tenant policy rather than arbitrary writable host paths.
- [ ] Temp data uses `emptyDir`/`tmpfs`/managed volumes with proper sizes/quotas/permissions to avoid node disk exhaustion.
- [ ] Granted Secrets/ServiceAccount tokens are genuinely needed, scoped, TTL-bounded, audited, and rotated; rootless/remote daemon credentials governed too.

### 20.3. Docker/Compose Controls

- [ ] Validated `docker compose config` across exact release files/overrides/profiles/env rather than inspecting a single fragment.
- [ ] Audited live Docker effective mounts (`docker inspect .Mounts`) via trusted admin access without dumping env/secrets.
- [ ] App workloads run non-root/`no-new-privileges`/dropped caps/read-only rootfs where compatible, **never relying on them to allow sockets**.
- [ ] Legitimate non-secret bind mounts verified for exact pre-existing sources, `readonly`, mount propagation, and permissions.
- [ ] Never enabled `privileged`, `hostNetwork`, `hostPID`, or mounted `/var/lib/docker` just to keep legacy build/logging scripts working.
- [ ] Migrated legacy data mounts with backups, consistency checks, tests, and rollbacks; never wiped host data unverified.

### 20.4. Kubernetes Admission and Runtime Verification

- [ ] App namespaces enforce PSA Baseline/Restricted appropriately without mistaking `warn` or `audit` for rejection.
- [ ] VAP/Kyverno/Gatekeeper deny `spec.volumes[*].hostPath` across target namespaces/Pods/controllers with verified bindings, ownership, audits, and fail behavior.
- [ ] Policies cover init/ephemeral containers, controller Pod templates, and non-GitOps workloads rather than main app containers alone.
- [ ] Node-agent exceptions document **exact paths, node pools, workload identities, volume modes, owners, approvers, expirations**, and supporting evidence.
- [ ] App service accounts cannot edit namespace PSA labels, admission policies, VAP bindings, or spawn arbitrary privileged Pods.
- [ ] `securityContext` validated: non-root, dropped caps, seccomp/LSM, no privilege escalation, no unnecessary host namespaces.
- [ ] Executed **negative `hostPath` DENY / positive `emptyDir` PASS** fixtures against static policy/server dry-run where authorized.
- [ ] Inventoried live Pod specs/volumes/`volumeMounts`/nodes/`imageID`s, covering older Pods, sidecars, init containers, and operator workloads.
- [ ] Missing inventory RBAC or policy-controller errors report **INCONCLUSIVE**, never 0 unsafe mounts.
- [ ] Drift monitoring alerts if manifests change to add sockets, `hostPath`, `privileged`, or network/control-plane credentials.

### 20.5. CI/Build/Registry and Logging Alternatives

- [ ] Untrusted PR CI jobs never use shared rootful Docker daemon sockets, host KMS keys, prod registry push tokens, or broad cloud IAM.
- [ ] Replacement builders (isolated BuildKit/rootless/Buildah/managed/ephemeral VMs) audited for userns/kernel/network/privileges/caches/secrets.
- [ ] Never swapped host sockets for privileged DinD on shared tenant nodes without separate risk/exception review.
- [ ] Build-time secrets use BuildKit secret/SSH mounts per policy rather than baking private keys/tokens into layers/history/logs.
- [ ] Release CI verifies signed image digests/provenance/SBOMs/scans with scoped registry tokens; untrusted source builds never promote to prod.
- [ ] App logs route via stdout/stderr, Kubernetes logs API, OTLP, or platform-managed collectors rather than direct Docker sockets.
- [ ] Node agents with approved mount exceptions stay least-privileged and monitored for security/PII/egress logs.
- [ ] Remote Docker/mTLS/SSH credentials restricted by owner/API authority; transport encryption never mistaken for Docker API authorization.

### 20.6. Incident Readiness and Remediation Closure

- [ ] Separate runbook exists for **socket/`hostPath` exposure** vs. confirmed host/cluster compromise.
- [ ] Auditing covers unauthorized daemon/container changes, host file integrity, Kubernetes API/registry/cloud credential usage, and `securityContext` drift.
- [ ] Suspected compromises follow evidence preservation, containment, credential rotation/revocation, node/runner replacement, and data integrity recovery.
- [ ] Stateful Pods are never force-deleted nor hosts rebooted without SRE/IR approval when forensics/data are at stake.
- [ ] Mounts removed from **effective runtime**, not just PRs; live Pod specs/node placements and Docker mount metadata re-verified.
- [ ] Legacy `docker` group memberships, SSH keys/daemon mTLS certs, and unused registry/cloud tokens revoked.
- [ ] Expired policy exceptions blocked/reviewed; no wildcard `*` or perpetual skips exist.
- [ ] Reports record owners, timestamps, tool versions, cluster/daemon contexts, policy revisions, CI runs, and evidence references.
- [ ] Tickets close as `RISK_MITIGATED_VERIFIED` only once the app runs cleanly, host control capability is eliminated, and incident/credential scopes are fully evaluated.

## Technical References

When applying to specific Docker/Kubernetes versions, consult **official documentation and live states of the daemon, CNI, CSI, admission controllers, and node OS**. Examples in this lesson are **defensive templates with placeholders**, not live test output from production systems:

1. [Docker Engine — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): protecting UNIX sockets, SSH, and mTLS; client certificate authority.
2. [Docker Engine — Docker daemon attack surface](https://docs.docker.com/engine/security/): sensitivity of rootful daemons, host bind mounts, and API authority.
3. [Docker Engine — Linux post-installation: manage Docker as non-root](https://docs.docker.com/engine/install/linux-postinstall/): privileges of the `docker` group on rootful daemons.
4. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): differences from rootful/`userns-remap` and system prerequisites.
5. [Docker Engine — Rootless tips](https://docs.docker.com/engine/security/rootless/tips/): default `$XDG_RUNTIME_DIR/docker.sock` and runtime details.
6. [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): read-only, daemon host source paths, nested mounts, propagation, and Desktop.
7. [Docker Engine — Configure remote access for Docker daemon](https://docs.docker.com/engine/daemon/remote-access/): risks of remote daemon endpoints, SSH/TLS.
8. [Dockerfile reference — BuildKit `RUN --mount=type=secret/ssh`](https://docs.docker.com/reference/dockerfile/): build-time secrets without baking into images.
9. [Moby BuildKit — Rootless BuildKit](https://github.com/moby/buildkit/blob/master/docs/rootless.md): user namespaces, limitations, and builder deployments.
10. [Kubernetes — Volume types, `hostPath` security warnings](https://kubernetes.io/docs/concepts/storage/volumes/): node credentials, host filesystems, read-only, and `hostPath` types.
11. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `hostPath` banned in Baseline/Restricted and related controls.
12. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `warn`, `audit` modes and namespace labels.
13. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL, Bindings, `matchResources`, `failurePolicy`, and validation actions.
14. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `automountServiceAccountToken: false` and projected identities.
15. [Kubernetes — Configure a security context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID, capabilities, seccomp, `no-privilege-escalation`, and volume ownership.
16. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): curbing lateral movement/egress (does not replace host UNIX socket controls).

## Conclusion

**Never mounting the Docker socket or sensitive host directories into app workloads is a privilege-boundary decision, not merely YAML hygiene.** With rootful Docker Engine, access to `/var/run/docker.sock` turns a container process into a client commanding the host daemon—regardless of `USER 10001`, `read_only`, dropped capabilities, or `:ro` on the socket. With host paths holding keys, kubelet state, OS configs, or business data, **read-only** still leaks credentials; **write** or API access directly threatens node/cluster integrity and availability.

In `DEVSECOPS_CONTAINER_SECURITY`, the sustainable solution is **eliminating unnecessary capabilities**, routing builds/logging/config/data to **properly authorized builders/telemetry/APIs/ConfigMaps/Secrets/PVCs**, banning `hostPath` in app namespaces via PSA/VAP, and auditing **effective Compose/Kubernetes runtime mounts** rather than PRs alone. Node agents genuinely needing host access require **exact-scope exceptions, owners, expirations, admission/RBAC, and auditing**. When risky mounts appear in production, **separate exposure from compromise, revoke legacy rights, preserve evidence, and assess hosts/credentials/data under IR**. **Success is not a scanner reporting "docker.sock not found"—it is verified proof that live workloads cannot access the host control plane or host resources beyond approved bounds.**
