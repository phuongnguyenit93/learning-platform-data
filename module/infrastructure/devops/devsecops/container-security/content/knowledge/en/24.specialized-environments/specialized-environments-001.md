# Docker Desktop and the Boundary Between Personal Machines and the Linux VM

When running `docker run` on macOS or Windows, many people imagine the container is running directly "inside the computer" and is completely isolated from the personal operating system. With **Docker Desktop running Linux containers**, there are actually at least **three layers**: **personal machine (host)** → **Linux/VM environment managed by Docker Desktop** → **container**. Docker Desktop also creates intentional bridges for file sharing, the Docker Engine API, network ports, credential helpers, and development tools. These bridges determine how effective the security boundary actually is.

This lesson belongs to the **Specialized Environments** chapter in the **DEVSECOPS_CONTAINER_SECURITY** module. The module's goal is to protect containers throughout the **build → distribution → runtime** lifecycle: images, vulnerability scanning, SBOMs, registries, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Here, we place those controls into the context of a **developer's laptop/desktop** — where personal accounts, source code directories, SSH keys, kubeconfig, cloud tokens, and localhost services may coexist alongside untrusted images.

> **Core Principle:** The Docker Desktop VM adds a kernel isolation boundary, but **control over the Docker daemon, bind mounts of host directories, published ports, and host↔VM integrations** can carry data or control capabilities across that boundary. "Running in a VM" does **not** mean "cannot affect the personal machine."

In this lesson, **host** refers to the personal machine's operating system (Windows/macOS/Linux); **Linux VM** is the environment operated by Docker Desktop to provide the Linux kernel/Engine; **container** is the workload using the Linux kernel of the runtime environment. When using WSL2, we must further distinguish between the **developer's WSL distro** and the **Docker Desktop Engine environment** — they are not by default the same filesystem/process group.

## Learning Objectives

After this lesson, learners can:

1. Accurately diagram the host → Docker Desktop Linux VM → Docker Engine → Linux container flow and distinguish kernel, filesystem, network, identity, and API at each layer.
2. Describe the differences between Docker Desktop on Windows/WSL2, Windows/Hyper-V, macOS, Linux, and **native Docker Engine on Linux**.
3. Trace the paths of bind mounts/file sharing, volumes, the Docker socket, credential stores, `localhost`, published ports, and `host.docker.internal`.
4. Recognize why `--privileged`, host namespaces, the Docker daemon API, or mounting sensitive directories can break isolation assumptions.
5. Select and verify appropriate defenses: least-privilege accounts, filesystem restrictions, networking, ECI if supported, signed images, SBOMs, secrets, contexts, and Dev Containers policies.
6. Complete a **read-only** lab, a **bind mount with synthetic data** lab, and a **localhost port publishing** lab without granting host privileges or using real credentials.
7. Build a risk detection checklist and an incident response runbook when a container/devcontainer is suspected of accessing the host, Docker Engine, or cloud accounts.

## 1. Architecture: Three Main Boundaries and Bridges

```mermaid
flowchart TD
    subgraph HOST["Personal machine: Windows / macOS / Linux"]
      DEV["IDE, Terminal, browser"]
      FILE["Workspace, SSH keys, cloud credentials"]
      PORT["Host services and firewall"]
    end
    subgraph VM["Linux VM environment managed by Docker Desktop"]
      CLI["Docker Engine API / daemon"]
      FS["Filesystem and volumes in VM"]
      NET["Virtual network / NAT / forwarding"]
      subgraph C["Linux container"]
        PROC["Process + namespaces + cgroups"]
      end
    end
    DEV -->|"Docker CLI / context"| CLI
    FILE <-->|"Configured file sharing / bind mount"| FS
    FS -->|"Mount"| PROC
    CLI -->|"Create and manage"| PROC
    PORT <-->|"Port forwarding / published ports"| NET
    NET --> PROC
    PROC -.->|"host.docker.internal: supported connection path"| PORT
```

The arrows illustrate **exchange interfaces**, not that all permissions are enabled by default. The implementation of the VM, networking, and file sharing varies by OS, Docker Desktop version, backend, and organizational configuration.

### 1.1 Kernel Boundary

Linux containers use the **Linux kernel of the Engine environment**. When the host is Windows or macOS, they do **not directly use the Windows/macOS kernel**. A container shares the Linux kernel with other containers in the same Engine environment; Linux namespaces, cgroups, capabilities, seccomp, and LSMs (if present) protect at this layer.

The virtual machine adds a host kernel ↔ guest kernel boundary; it does **not** replace reducing privileges inside the container. Root in a container is not automatically root on macOS/Windows, yet root/privileged inside the Linux VM remains a major risk if it can access the Docker daemon, host shares, or integration components.

### 1.2 Filesystem Boundary

The image filesystem and **named volumes** are typically managed by Docker Engine inside the Linux environment, which is not identical to the host's Documents directory. Conversely, **bind mounts** and file sharing intentionally bring paths from the personal machine/WSL into the container. Mounting read-write for untrusted code can modify data owned by the host user.

### 1.3 Network Boundary

A container typically has its own network namespace/IP in the Linux network managed by the Engine. Docker Desktop uses forwarding/NAT mechanisms so containers can talk to the host or publish services to the host. A port `-p 127.0.0.1:18080:8000` is an **open path from the host into the container** on the specified bind address, not proof that the container "shares the same network namespace" as the host.

### 1.4 Control Boundary

The Docker CLI is only a **client**. When typing `docker run`, the client sends a request to the **Docker Engine API** of the active context. Anyone permitted to control this API can request creating new containers, mounting shared files, and configuring networking/privileges within the Engine's scope. Therefore, the socket/API carries sensitivity comparable to an administrative capability over the Docker environment, **not merely a file for reading status**.

## 2. Docker Desktop Across Operating Systems

| Environment | Where do Linux containers run? | Integrations to inspect | Common misconceptions |
| --- | --- | --- | --- |
| **Windows + WSL2 backend** | Docker Desktop operates the Engine in a WSL2/VM-based Linux environment | WSL integration into distros, path mapping, networking, credential stores | Thinking the Ubuntu/WSL shell and Docker Engine share the same filesystem/permissions |
| **Windows + Hyper-V backend** | Linux VM managed by Docker Desktop via Hyper-V per configuration | Shared folders, VPN/firewall, CLI/context, and network forwarding | Thinking Linux containers run directly on the Windows kernel |
| **macOS + Docker Desktop** | Linux VM operated via virtualization technology supported by Desktop | VirtioFS/file sharing, port forwarding, socket, Desktop permissions | Thinking `/Users/...` inside the container is an automatically available macOS path |
| **Linux + Docker Desktop** | Docker Desktop has its own VM/Engine environment | `desktop-linux` context, socket/paths, and file sharing | Confusing it with **native Docker Engine** directly on Linux |
| **Linux + native Docker Engine** | Linux containers use the Linux host kernel | Host Docker daemon, rootless/rootful engine, kernel/LSM | Applying the "there is always a Linux VM" assumption to native Engine |

**Out of primary scope:** Docker Desktop can switch to **Windows containers** on Windows (when supported by OS/edition and configuration). In that mode, the kernel and isolation model differ from the Linux-container VM. Before using this lesson for threat model analysis, confirm whether Docker is running **Linux containers** or **Windows containers**.

### 2.1 Windows with WSL2: Do Not Confuse Three Filesystems

A Windows machine using WSL2 can see:

1. The Windows filesystem, e.g., `C:\Users\...\Documents`.
2. The WSL distro filesystem, e.g., `/home/developer/project`.
3. The filesystem/volumes managed by the Docker Desktop Engine, which is not synonymous with the two locations above.

WSL integration allows users to run the Docker CLI from an enabled distro and access Desktop's Docker Engine. **Being integrated** does not mean every process inside a container automatically reads the entire filesystem of the distro or Windows. Access arises when there is a **bind mount, shared path, Engine API, credential exposure**, or specific integration mechanism.

Placing source code in the WSL filesystem generally has different I/O characteristics and file permissions compared to accessing it via `/mnt/c`. When bind mounting any path, evaluate the **true source** of the data and which user has permission to modify it. Do not casually mount all of `/mnt/c/Users` or `/home/developer` just for convenience.

### 2.2 macOS: The VM Still Has Host Bridges

Docker Desktop shares permitted paths from the host into the Linux VM using a file-sharing mechanism supported by the version/hypervisor (such as VirtioFS). A container only sees a host directory if a corresponding mount or integration exists. Conversely, Docker Desktop can forward a port from a container to `localhost` on macOS. Both are **connection planes** requiring security review.

Do not rely on `uname -s` returning `Linux` inside a container to conclude the macOS host can never be affected; that only confirms the kernel seen by the container process.

### 2.3 Linux Docker Desktop Differs from Native Engine

On Linux, **two different Engine environments** can coexist: the Docker Desktop VM and Docker Engine installed directly on the host. `docker context show` and `docker context inspect` are the starting points to verify where the client is sending requests. A container run with the native context may not benefit from Docker Desktop's VM boundary. Do not assume the current context is always `desktop-linux` or `default`; names vary by configuration.

## 3. Trust Boundary: What Protects, and What Crosses?

| Asset / Capability | Where does it normally reside? | Conditions under which it can cross the boundary |
| --- | --- | --- |
| Windows/macOS kernel | Host | VM escape/integration vulnerability; not ordinary mounts |
| Linux kernel/container runtime | Docker Desktop Linux environment | `--privileged` container, host namespaces, runtime/kernel vulnerabilities |
| Host source code/data | Host or WSL distro | Bind mounts, file sharing, devcontainer workspace, sync tools |
| Docker Engine control | Engine API/socket | Docker CLI users, apps with socket/API access, extensions/controllers |
| Registry credentials | Client/host credential helper/config | Mounting `.docker`, logs, environment, improper passing into container/BuildKit |
| SSH/cloud/kubeconfig | Host/WSL user home, sometimes agent | Mounting `~/.ssh`, `~/.aws`, `~/.kube`, SSH agent socket, or environment variables |
| Host services | Host networking stack | Published ports, `host.docker.internal`, proxy/forwarding |
| Named volumes | Docker Engine VM/Linux environment | Pods/containers attached to volume; backup/export, Docker API |
| Local Kubernetes cluster | Docker Desktop environment if feature enabled | Kubeconfig/context, API exposure, container images, mounts, and cluster RBAC |

**Defense-in-depth model:** VM isolation + Engine API access control + least-privilege container + minimal host mounts + network controls + supply-chain verification. No single component replaces all the others.

## 4. Docker Engine API and Socket: A Particularly Sensitive Boundary

### 4.1 Why Is Docker API Access Powerful?

A client allowed to control Docker Engine can instruct the Engine to perform operations permitted by the daemon's privileges, such as creating containers, mounting privileged host/VM paths, opening ports, or configuring privileged containers. An account without host OS administrator privileges **can still hold very strong privileges over the Docker environment**, especially when the Engine is integrated with host resources.

On native Linux Docker Engine, members of the `docker` group generally have privileges equivalent to root on a **rootful** daemon. With Docker Desktop, socket/client access must still be treated as **Engine and integration-path administrative privilege**, even though the VM layer changes the direct blast radius to the host. Do not equate "root in container," "root in Linux VM," "Docker Engine privilege," and "Windows/macOS administrator" — yet do not treat any of these privileges as harmless.

### 4.2 Risky Configurations

- Mounting the Docker socket into a development container, CI runner, or third-party image: e.g., source `/var/run/docker.sock`. This is a **daemon control grant**, not a "volume just to run docker build."
- Enabling an unauthenticated/non-TLS Docker Engine TCP endpoint, such as historical port `2375`. Even restricting to `localhost` can be abused by local processes or WSL integration; **never** expose it publicly on the network.
- Attaching the Docker credential helper/config to a container or running untrusted scripts on a host that has active Docker credentials.
- Allowing untrusted extensions, IDE plugins, or Dev Containers to use the Docker API without review.
- Using a context pointing to a remote Engine inadvertently; commands can modify/delete resources outside the personal machine.

**Do not practice** mounting the Docker socket into unknown images or enabling a non-TLS TCP endpoint. These are examples to audit and block by policy, not demo steps.

### 4.3 How to Reduce Risk

1. Grant Docker Desktop/Engine access only to users and automation that genuinely need it; protect OS sessions.
2. Do not mount the socket into workloads by default. If building in CI is needed, evaluate isolated builders, rootless BuildKit, or managed build services matching the threat model.
3. Do not expose a non-TLS TCP Docker API; if remote management is required, use an authenticated/encrypted channel and narrow network permissions.
4. Check `docker context` before high-impact commands; separate local, staging, and production contexts.
5. Do not casually share `.docker`, the SSH agent, or cloud credentials with devcontainers.
6. Collect logs and alert on privileged container creation, socket mounts, wildcard ports, and changes to Docker Desktop settings (depending on telemetry capabilities).

## 5. File Sharing, Bind Mounts, and Volumes

### 5.1 Three Distinct Cases

| Case | Example | Scope and risk |
| --- | --- | --- |
| **Image filesystem** | Files from image layers | Defaults to a view with the container's own writable layer; images can carry secrets if built poorly |
| **Named Docker volume** | `docker volume create demo-data` | Data managed by Engine in the Linux environment; persists after container removal per lifecycle |
| **Bind mount** | `--mount type=bind,source=...,target=...` | Directly connects a host/WSL/VM source path into the container; readable/modifiable depending on mode/permissions |

With a `read-write` bind mount, untrusted code running inside the container can modify files that host applications subsequently execute or commit: source code, scripts, IDE configs, test artifacts. This is a **path from the container back to the host** even though the kernel remains inside the VM. A `read-only` mount reduces write capability through that specific mount, but does not protect against reading sensitive data or controlling the daemon if the socket was granted.

### 5.2 Paths That Must Always Be Considered Sensitive

- `~/.ssh`, SSH agent socket, private keys, writable `known_hosts`.
- `~/.aws`, `~/.azure`, `~/.config/gcloud`, cloud CLI tokens, SSO caches.
- `~/.kube` and kubeconfigs containing credentials, cluster endpoints, or exec-auth plugins.
- `~/.docker` and credential helpers; even if the config file has no plaintext password, it can reference a secret store.
- `Documents`, Desktop, user home directories, repos containing production secrets, or `.env` files.
- Docker daemon socket, host runtime sockets, Docker Desktop extensions/settings, and files containing CI tokens.

Do not mount the entire `$HOME` just so an app can read a single YAML file. Use a dedicated path containing **minimal data**, mount `readonly` when only reading is required, and use a secret manager or BuildKit secret mount for sensitive data instead of putting it into the image.

### 5.3 Caveats About `:ro` and Mount Isolation

A read-only bind mount restricts writing through **that mount**, but:

- it does not prevent reading data already passed into the container;
- it does not protect other paths mounted read-write;
- it does not protect the host when the container still has the Docker socket or another host control mechanism;
- it does not prevent modifying the source file **from the host side** while the container is reading;
- it does not automatically ensure data is absent from image layers, logs, dumps, or backups.

Proper design starts with **not putting sensitive data into the container in the first place**, and only then selecting access modes, Linux users, filesystem permissions, mount options, and telemetry.

## 6. Network: Whose `localhost`?

### 6.1 Three Perspectives on `localhost`

- **Inside a container with its own network namespace:** `127.0.0.1` is the container's loopback, not the host's.
- **On the personal machine:** `127.0.0.1` is the host loopback. Docker Desktop can forward a published port to the container.
- **Inside the Linux VM / WSL distro:** each environment has its own network semantics; localhost/forwarding integration depends on the backend and version.

Example:

```bash
# Illustrative syntax only; do not run before verifying image/port.
docker run --rm -p 127.0.0.1:18080:8000 SAFE_IMAGE
```

The `127.0.0.1:18080` part is the address/port **published on the host via Docker Desktop**, and `8000` is the port inside the container. The server **inside the container** still needs to listen on the appropriate interface (usually `0.0.0.0:8000`); if it only binds to the container's `127.0.0.1`, the forwarder may not be able to reach it.

### 6.2 Binding Loopback vs. Opening All Interfaces

| Published port | General meaning | Risk |
| --- | --- | --- |
| `-p 127.0.0.1:18080:8000` | Specifies binding the host's IPv4 loopback | Reduces LAN exposure; still reachable by local processes and depends on forwarding implementation |
| `-p 18080:8000` | Defaults typically bind configured host addresses | May be reachable from LAN/VPN, depending on firewall and Docker Desktop |
| `-p 0.0.0.0:18080:8000` | Binds on all applicable IPv4 interfaces | Broad exposure surface; do not use for dev services holding sensitive data |
| No published port | Does not open an inbound host port via `-p` | Does not prove the container lacks egress or other integration paths |

Do not use `docker ps` looking solely at `PORTS` to assert an application is unreachable over any network path. You must evaluate the host firewall, IPv6, VPN, proxies, Docker Desktop networking mode, and other port forwarders. Localhost protections in certain versions/bridge paths have historical exceptions, so test from the **appropriate access environment**.

### 6.3 `host.docker.internal` and Paths Back to the Host

On Docker Desktop, the special hostname `host.docker.internal` is typically provided so a container can reach a service on the host. This is **a path from the container to the host**, not a sign that the container has "escaped the VM." The host service still needs proper interface binding, firewall/access control, and system policy.

Do not confuse:

- `host.docker.internal`: hostname for container → host communication supported by Docker Desktop.
- `--network host`: a separate network mode whose support/limitations depend on Docker Desktop version, platform, and configuration; do not assume equivalence to host networking on native Linux.
- `docker0`, bridge IP, gateway, WSL virtual NIC: implementation addresses that can change; do not hardcode them into security assumptions.

Avoid using `--network host` just to fix connectivity errors in dev. First determine where the service is listening, DNS, publish rules, and the firewall.

## 7. Runtime Permissions: A VM Does Not Replace Container Hardening

### 7.1 Configurations to Restrict

| Option | Risk | Defense |
| --- | --- | --- |
| `--privileged` | Expands device/capability privileges in the Linux environment, potentially bypassing certain runtime restrictions | Do not use without explicit need and approval |
| `--cap-add SYS_ADMIN` or broad capabilities | Increases kernel/mount manipulation surface | `--cap-drop ALL` and add back only strictly required capabilities |
| `--pid=host`, `--ipc=host` | Shares Linux Engine host namespaces | Use default namespaces |
| `--network host` | Alters network boundaries and observability/port mapping | Use user-defined bridges, explicit port publishing |
| `--user 0` | Root process in container has more privileges than needed | Run non-root, apply appropriate file permissions |
| Mounting `docker.sock` | Grants Engine API control to container process | Do not mount; build via secure builder |
| Mounting host home read-write | Can modify host source/config/credentials | Mount dedicated lab directory, `readonly`, do not mount secrets |
| No CPU/memory/PIDs limits | Easy to impact other containers in finite-resource VM/host | Requests/limits in Kubernetes, `--memory`/`--cpus`/`--pids-limit` in Docker |

In Docker Desktop, `--privileged` does not automatically turn a process into a Windows/macOS Administrator; however, it can grant very broad powers inside the Linux VM, and when combined with host shares/sockets, cross-boundary risk rises sharply. Do not use "still inside a VM" to excuse dangerous flags.

### 7.2 Enhanced Container Isolation (ECI) and Its Limits

Some Docker Desktop editions/plans offer **Enhanced Container Isolation (ECI)**, which uses additional isolation mechanisms such as user namespaces and restricts certain privileged access paths. **Availability, licensing, defaults, and compatibility vary** by version, OS/backend, and enterprise policy.

ECI can reduce the blast radius for certain attacks from inside a container, but it **does not replace**:

- protecting the Engine API/socket and Docker Desktop/host permissions;
- controlling bind mounts of sensitive data;
- image signing, SBOM, scanning, provenance;
- network egress, secret handling, and application authorization;
- updating Docker Desktop, the Linux VM/Engine, and the host OS.

Check Docker Desktop documentation/settings **actually enforced** and run workload compatibility tests before enabling broadly. Do not assume ECI is enabled simply because the app runs on macOS/Windows.

## 8. Build, Registry, Secrets, and Supply Chain on Developer Machines

Docker Desktop is a convenient development environment, not **a trusted zone exempt from inspection**. Developer machines often hold git credentials, registry logins, an SSH agent, cloud sessions, and sensitive config files. Images pulled from the Internet may contain malicious code; `Dockerfile` and Compose/Dev Container files from unfamiliar repositories can also execute commands during build or expand mounts.

### 8.1 Do Not Put Credentials into Build Layers

Incorrect examples to recognize:

```dockerfile
# DO NOT APPLY: writes credential into image/history/logs.
ARG CLOUD_SECRET
ENV CLOUD_SECRET=$CLOUD_SECRET
RUN echo "$CLOUD_SECRET" > /app/cloud-credential.txt
```

`ARG` and `ENV` are not secure secret-passing mechanisms. Values can persist in metadata, history, layers, logs, or other build outputs. **Deleting the file in a later layer does not guarantee the secret is gone from earlier layers.**

When a secret must be used at build time, use BuildKit's secret mount mechanism:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=example_token,required=true \
    test -s /run/secrets/example_token && \
    echo "Build step saw a provided secret without printing it"
```

This example **only illustrates the mechanism**; it does not build a real application and does not prove subsequent commands are safe. In real labs, use only synthetic tokens and never write secret data to artifacts/logs. BuildKit secret mounts are provided temporarily during the build step, yet untrusted scripts inside can still intentionally leak the contents. **Do not pass secrets to unreviewed Dockerfiles/code.**

### 8.2 Registry Login and Docker Credential Helper

`docker login` may store credentials via the OS credential helper or another storage mechanism depending on configuration. **Do not** copy `~/.docker` into an image to solve pull issues, and do not mount the credential store into an untrusted container.

On shared machines, ensure:

- dedicated registry accounts, least-scoped tokens, expiration/rotation;
- screen lock, MFA, and host disk encryption;
- not printing `docker config` that may expose registry info, endpoints, or helpers in public reports;
- verifying image digests, signatures/provenance, and SBOMs before promotion;
- scanning both locally built images and externally pulled images.

### 8.3 Docker Desktop Context and Remote Engines

A Docker command can operate on **a different Engine** if the context has changed. Risky example: a cleanup command written for a laptop runs against a remote Docker host with shared data. Always verify:

```bash
docker context show
docker context ls
docker context inspect "$(docker context show)" \
  --format '{{ .Endpoints.docker.Host }}'
```

The endpoint may be a local socket, named pipe, or SSH/TCP address depending on platform/context. This is **configuration information**, not automatic validation of the remote host's trust. Never run `docker system prune -a --volumes`, delete volumes, or deploy before verifying the context.

## 9. Dev Containers, IDEs, Docker Extensions, and Local Kubernetes

### 9.1 A Dev Container Is Not an Unconditionally Trusted Sandbox

When opening a repository in VS Code Dev Containers or a similar tool, the devcontainer/Compose configuration may define:

- `build`, `features`, scripts, and `postCreateCommand` running against the workspace;
- `mounts` pointing to host directories, agent sockets, or the Docker socket;
- `runArgs` such as privileged, capabilities, host networking;
- `remoteUser`, `containerUser`, and UID/GID mapping;
- port forwarding, SSH agent, git credential integration.

Do not trust a repository just because the editor shows an "Open in Container" prompt. Before selecting **Reopen in Container**, review the config, Dockerfile, Compose, scripts, and third-party features. Do not mount all of `~/.ssh` or `~/.aws` to fix Git authentication errors; use an organization-approved credential/agent solution with narrow scope and auditing.

### 9.2 Docker Extensions and Host Integration Plugins

Docker Desktop extensions or development plugins may receive permission to interact with the Docker API, host services, or project data depending on implementation. Check the publisher, update source, API permissions, and enterprise policy; do not install an unfamiliar extension merely because it offers a "security scan" UI.

### 9.3 Kubernetes Provided by Docker Desktop

When enabling local Kubernetes on Docker Desktop, Kubernetes workloads still run within the corresponding Docker Desktop/Linux environment. This is useful for **testing manifests, Pod Security, ServiceAccounts, NetworkPolicy (depending on CNI), and image policies**, but it is **not equivalent to a production cluster**:

- Whether NetworkPolicy is enforced depends on the CNI and actual configuration.
- Endpoints, storage classes, ingress, and admission chains can differ from managed clusters.
- Local kubeconfig/context may coexist with production. `kubectl config current-context` must be checked before every command.
- Default Kubernetes Pods should not be granted privileged/hostPath or mount host secrets just to run a lab.
- `hostPath` in Kubernetes applies to the filesystem of the **Linux node**; it does not default to Windows/macOS host paths and may encounter Desktop-specific bridges.

**Example Pod guardrail for a lab cluster** (created in a dedicated namespace, not applied cluster-wide):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-boundary-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1
      command: ["sh", "-c", "id; sleep 30"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is an illustrative configuration; production deployment requires approved image digests, RBAC/PSA, networking, quotas, and availability. A Pod secure in Linux capabilities can still leak data if an operator attaches the wrong PVC/Secret or ServiceAccount.

## 10. Threat Model by Attack Path

Evaluate **conditions → boundary crossing path → consequences → preventive controls**:

| Scenario | Boundary crossing path | Practical risk | Priority controls |
| --- | --- | --- | --- |
| Running an unverified image | Download/build → process in container | Malware runs in container environment, probes mounts/network | Pin digest, scan/SBOM/signature, cap-drop, non-root, restrict network |
| Mounting repo read-write | Container → file sharing → host directory | Modifies source, scripts, CI config, or user files | Mount only needed workspace, `ro` when reading, review scripts |
| Mounting home with credentials | Container → files/agents on host | Reads and abuses SSH/cloud/kube/registry credentials | Do not mount secrets, narrowly scoped credential broker |
| Mounting Docker socket | Container → Engine API | Creates/modifies containers, mounts, and Engine resources at daemon privilege | Do not grant socket, isolated builder |
| Publishing dev web on all interfaces | LAN/VPN → host forwarder → container | Others access unauthenticated API/debug UI | Bind `127.0.0.1`, auth, firewall, verify network |
| Container calls host service | Container → `host.docker.internal` | Attacks weak, unauthenticated localhost service | Host API auth, bind/firewall, restrict egress |
| Privileged container + host integration | Linux VM kernel/daemon → host bridge | Expands blast radius and runtime/file bridge exploitation risk | No privileged, ECI where appropriate, patch Desktop/host |
| Developer mistakes Docker context | CLI → different remote Engine | Accidentally deletes/modifies production resources | Guard contexts, RBAC/SSH/TLS, separate-privilege pipelines |
| Dev Container from untrusted repo | Scripts/mounts/extensions → workstation | Malicious code runs with developer privileges via host integration | Trust review, isolate repo, approve features |
| Wrong Kubernetes context | `kubectl` → remote cluster | Applies Pod or policy to production cluster | `kubectl config current-context`, separate environments |

### 10.1 Evaluate Privileges as a Chain, Not by a Single "Isolated" Label

For example, a container running non-root and `--read-only` cannot modify its root filesystem. Yet if the user attaches a **read-write source mount**, it can still modify files on the share subject to filesystem permissions. If it also has the Docker socket, restrictions on the **current container** do not stop it from asking the Engine to create **another container** with broader configuration. Therefore, evaluate all **bridges** and control permissions, not just `id -u` inside the container.

### 10.2 Host, VM, and Container Identities

| Question | Interpretation |
| --- | --- |
| Is a container running UID 0 a Windows Administrator? | **Not automatically**; that is a UID in the Linux environment, yet still sensitive privilege |
| Is a container running UID 10001 guaranteed not to read a host mount? | **Not guaranteed**; bind mount/file sharing access depends on mode, mapping, and ACL/permissions |
| Does a WSL2 shell showing Linux prove containers share the same kernel as the distro? | **No**; check the actual architecture/backend |
| Can having the Docker socket in a container matter more than a non-root UID? | **Yes**: the socket/API is a separate Engine control channel that must be managed like a privileged credential |
| Does having a VM mean a container cannot reach `host.docker.internal`? | **False**; Docker Desktop provides host communication paths per configuration |
| Does `--network none` eliminate every outbound channel? | It cuts normal container networking, yet granted mounts, stdout/host IPC, sockets, and other integrations still require review |

## 11. Lab A — Read-Only Context and Boundary Inventory

**Goal:** know for certain which Engine the Docker CLI is controlling; identify the **Linux container** mode and Engine OS, then record the limits of what the output can prove.

**Prerequisites:** Docker Desktop is installed/running, the learner has authorized access, and **Linux containers** mode is active. Commands below are written for **Bash on macOS Terminal or a WSL distro with Docker Desktop integration enabled**. On Windows PowerShell, use corresponding variable and quoting syntax; do not paste Bash commands verbatim as if they were PowerShell.

### 11.1 Check Context Before Operating

```bash
set -euo pipefail

docker context show
docker context ls
docker context inspect "$(docker context show)" \
  --format '{{ .Endpoints.docker.Host }}'

docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
docker info --format 'EngineOS={{.OSType}} OperatingSystem={{.OperatingSystem}}'
```

**Expected result:** Engine reports `OSType=linux` when running Linux containers. `OperatingSystem` and the context endpoint provide information about the daemon being controlled; context names vary across machines. If the endpoint is remote SSH/TCP, **stop** all container-creating labs until an appropriate local context is active. If the Engine is unreachable, record `INCONCLUSIVE`; do not switch contexts arbitrarily.

**Do not print** full `docker info` or unfiltered `docker context inspect` and post publicly: configs may contain internal endpoints/names. The filtered output above still needs to be stored in an authorized reporting location.

### 11.2 Inspect Inside a Container Without Granting Host Privileges

Only after confirming the context is **local Docker Desktop** (not a remote production Engine), pull the demo image per organizational policy and run:

```bash
# Only pull images from organization-approved registries.
docker pull busybox:1.36.1

docker run --rm \
  --name dd-boundary-info \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  --network none \
  busybox:1.36.1 \
  sh -c 'id; uname -s; test ! -e /host-marker && echo "PASS: no demo mount"'
```

**Expected:** Current UID/GID is 10001, `uname -s` returns `Linux`, the synthetic marker file does not exist, and PASS is printed. The image tag is for lab use only; production requires pinning verified digests and scanning/signing. You may need to wait for the pull; if blocked by registry policy or a runtime flag is unsupported by the backend, document the cause instead of removing security limits to force a green lab.

**Do not infer:** `uname -s` returning Linux is proof the VM blocks all attacks; this check only shows the kernel OS API seen by the container process. Absence of the demo mount also does not prove other containers on the machine lack host mounts.

### 11.3 Lab A Recording Table

| Check | PASS when | INCONCLUSIVE when |
| --- | --- | --- |
| Context | Exactly confirmed as **local** Docker Desktop | Remote context / unreachable / unauthorized |
| Engine OS | `OSType=linux` | `windows` or undetermined mode |
| Process identity | `id` shows UID 10001 | Container fails to run due to environment error |
| Kernel view | `uname -s` is Linux | Container could not start |
| No demo bind mount | `/host-marker` absent | Image config/behavior differs from manifest |

Record **context name + EngineOS + platform/backend (from Settings) + test date + operator**. Do not post tokens, private paths, or remote production addresses.

## 12. Lab B — Bind Mounting Synthetic Data: Readable When Shared, Unwritable When Read-Only

**Goal:** directly observe the path from host/WSL filesystem through Docker Desktop file sharing into the container, then verify that a `readonly` mount denies writes. **Do not** use passwords, SSH keys, kubeconfigs, the Docker socket, or real personal directories.

**Prerequisites:** Lab A completed, local Docker Desktop context verified, and Bash on macOS or an integrated WSL distro. Image `busybox:1.36.1` pulled per organizational policy. The lab creates a temporary directory under `/tmp` or `$TMPDIR` of the **current shell**; the file contains only a synthetic string. If Docker Desktop cannot share a temporary path from WSL/macOS, adjust to an **approved lab directory** rather than sharing the entire home directory.

### 12.1 Create an Isolated Source Path with Synthetic Data

```bash
set -euo pipefail

LAB_DIR="$(mktemp -d "${TMPDIR:-/tmp}/dd-boundary.XXXXXXXX")"
printf '%s\n' 'FAKE_MARKER_NOT_A_SECRET' > "$LAB_DIR/marker.txt"

# Synthetic data only; allow container user 10001 to read via path.
chmod 755 "$LAB_DIR"
chmod 644 "$LAB_DIR/marker.txt"
printf 'Created isolated lab source: %s\n' "$LAB_DIR"
```

**Note:** opening read permissions `755/644` must only be done on the **temporary directory containing the synthetic marker**. Never apply this command to `$HOME`, `~/.ssh`, real source code, or credential directories. If OS/WSL file permission mapping differs, reading may fail with `Permission denied`; record `INCONCLUSIVE` and check sharing/ACLs rather than relaxing permissions on sensitive directories.

### 12.2 Positive Test: Mount Only the Permitted Directory

```bash
docker run --rm \
  --name dd-readonly-share \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --network none \
  --pids-limit 32 \
  --memory 64m \
  --mount "type=bind,source=$LAB_DIR,target=/lab,readonly" \
  busybox:1.36.1 \
  sh -c '
    if [ "$(cat /lab/marker.txt)" != "FAKE_MARKER_NOT_A_SECRET" ]; then
      echo "FAIL: marker read mismatch" >&2
      exit 1
    fi
    echo "PASS: synthetic marker was shared as intended"

    if touch /lab/should-not-write >/dev/null 2>&1; then
      echo "FAIL: write unexpectedly succeeded" >&2
      exit 1
    else
      echo "PASS: read-only bind mount blocked write"
    fi
  '
```

**PASS when both messages appear** and container exit code is 0. This demonstrates the source path is shared *under the current configuration* and that the specific mount denies the attempted write. **It does not prove** all other mounts are read-only or that no Engine/VM vulnerabilities exist.

If `cat` returns `Permission denied` due to file sharing, verify the source path/permission mapping; do not replace `--user 10001` with `--privileged` or attach the Docker socket just to complete the lab.

### 12.3 Negative Test: Without Mount, Lab Path Is Invisible

```bash
docker run --rm \
  --name dd-no-share \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --network none \
  busybox:1.36.1 \
  sh -c '
    if test -e /lab/marker.txt; then
      echo "FAIL: marker unexpectedly visible" >&2
      exit 1
    fi
    echo "PASS: marker not visible without bind mount"
  '
```

**Meaning:** a new container does not see the marker at `/lab/marker.txt` when no mount is declared. This is a **test of the lab configuration**, not proof that the host is unconditionally secure or that another image lacks other connection paths.

### 12.4 Scoped Cleanup

```bash
# Delete only the synthetic file and temporary directory created in 12.1.
test -n "${LAB_DIR:-}" && test -f "$LAB_DIR/marker.txt"
rm -- "$LAB_DIR/marker.txt"
rmdir -- "$LAB_DIR"
```

`rmdir` succeeds only when the directory is empty; if unexpected files remain, stop and inspect rather than running recursive deletion on a mistyped path. Never apply `rm -rf` to user directories or volumes not belonging to the lab.

### 12.5 Why Is This an Important Boundary Experiment?

An image may have kernel isolation via the VM yet **read data that the host allows via bind mount**. If that same directory holds source code/build scripts and is mounted read-write, a process in the container can edit host files and cause the IDE/CI to use those changes. Safety comes from **permitting the right path, right mode, and right identity**, not simply from Docker Desktop running in a VM.

## 13. Lab C — Published Port Only on Host Loopback

**Goal:** clearly verify that Docker Desktop can forward a container service to the host, and that binding `127.0.0.1` differs from opening all interfaces. The lab requires no LAN access and **creates no public service**.

### 13.1 Prerequisites

- Local Docker Desktop context verified in Lab A.
- Host port **18080** is not in use by another program.
- Terminal has `docker`; the actual host machine has `curl` or a browser to verify `http://127.0.0.1:18080/`.
- On Windows WSL2, calling `curl` from a WSL distro may experience different network forwarding than the Windows host; if testing from WSL fails, try **Windows PowerShell/curl.exe or the host browser** before concluding.
- Demo image `python:3.12-alpine` is permitted by the organization. This is a lab tag, not a production image-pinning strategy.

### 13.2 Start a Minimal, Non-Root HTTP Server

```bash
docker pull python:3.12-alpine

docker run -d --rm \
  --name dd-loopback-http \
  --user 10001:10001 \
  --workdir /tmp \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  --publish 127.0.0.1:18080:8000 \
  python:3.12-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

The demo server only serves `/tmp` inside the container; it mounts no host data, uses no credentials, and requires no root. `--read-only` restricts the container's root filesystem. Run only **one** lab instance; if `docker run` fails due to name/port collision, do not delete an unknown owner's container to take over the port.

### 13.3 Verify Publish Rule at Docker Engine

```bash
BIND="$(docker port dd-loopback-http 8000/tcp)"
printf 'Published binding: %s\n' "$BIND"
if [ "$BIND" != "127.0.0.1:18080" ]; then
  printf '%s\n' 'FAIL: unexpected host bind, stop and inspect' >&2
  exit 1
fi
printf '%s\n' 'PASS: Docker reports IPv4 loopback-only binding'
```

**Expected:** Docker Engine reports `127.0.0.1:18080`. If it returns a wildcard address, IPv6, or multiple unexpected entries, **do not record PASS**; investigate flags/networking mode and firewall.

### 13.4 Verify HTTP from the Proper Host

On macOS Terminal or Bash on a machine with appropriate localhost forwarding:

```bash
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18080/ >/dev/null &&
  echo 'PASS: localhost reaches the container HTTP server'
```

On Windows, you can check this address from a browser or use `curl.exe http://127.0.0.1:18080/` in **PowerShell on the Windows host**. If Docker reports the right binding yet curl from WSL cannot connect, inspect **host OS, WSL mode, Docker Desktop forwarding, and firewall** before concluding a port policy failure.

**Do not try opening a wildcard published port as a negative test on a shared network.** Instead, review the risky syntax `-p 18080:8000` or `-p 0.0.0.0:18080:8000` in Section 6 and document why policy should prohibit it in environments with sensitive data.

### 13.5 Terminate the Exact Lab Container

```bash
docker rm -f dd-loopback-http
```

Run only against **the container name you created** and after verifying the Docker context. Since `--rm` was used, the container is removed upon stopping. Do not use `docker container prune` or `docker system prune` to clean up this exercise.

### 13.6 Limitations of the Test

A loopback-bound published port reduces direct reachability from a typical LAN, but **does not** turn an HTTP server into an authenticated application. Local malware, browsers/browser extensions, other proxies/port-forwarders, and forwarding policies can create alternate access paths. Sensitive services require **authentication, CSRF defense where appropriate, TLS where needed, network/firewall policies, and demo data rather than real data**.

## 14. Least-Privilege Docker Compose Template for Development Environments

Compose is a common place where host mounts/ports are accidentally committed to a repository. The example below is for a **preview without sensitive data**; learners may save `compose.lab.yaml` in a dedicated practice directory:

```yaml
services:
  local-preview:
    image: python:3.12-alpine # Demo: production must pin verified image digests.
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    working_dir: /tmp
    user: "10001:10001"
    read_only: true
    cap_drop: ["ALL"]
    security_opt: ["no-new-privileges:true"]
    pids_limit: 64
    mem_limit: 128m
    cpus: "0.50"
    ports:
      - "127.0.0.1:18080:8000"
    restart: "no"
```

There is no `privileged`, `network_mode: host`, Docker socket, or bind mount of the entire host home directory. Syntax can be checked before creating containers:

```bash
docker compose -f compose.lab.yaml config --quiet
```

**Run Compose only after stopping Lab C** to avoid colliding on port 18080. `docker compose config` primarily validates structure/variable interpolation, **not** that the image is secure, the host firewall is right, or the service meets requirements. With real Compose files containing environment variables/secrets, be careful when printing `docker compose config` without `--quiet` because output can expose sensitive values. When running/after running, inspect `docker compose ps`, `docker port`, and effective permissions/mounts.

### 14.1 Compose Patterns to Block During Review

| Pattern | Risk | Alternative |
| --- | --- | --- |
| `volumes: ["$HOME:/host"]` | Lets container read/modify far too many files | Mount only workspace/synthetic config, `read_only` when possible |
| `/var/run/docker.sock:/var/run/docker.sock` | Grants Engine API to container | Do not mount; use isolated builder/runner |
| `privileged: true` | Broadens Linux runtime privileges | Grant only strictly needed capabilities with approval |
| `ports: ["8080:8080"]` | May bind wildcard on host | `127.0.0.1:8080:8080` for local dev |
| `network_mode: host` | Loses several network/monitoring boundaries | User-defined bridge, controlled publishing |
| `env_file: .env` with real credentials | Secrets can pass into process/logs/debug | Environment-appropriate credential manager/secret injection |
| Missing memory/PIDs limits | Misbehaving container can exhaust Engine resources | `mem_limit`, `pids_limit`, `cpus` sized to load |

Remember that "Compose review PASS" is only one part of the trust chain. Dockerfile builds, image digests, image entrypoints, host file sharing, Docker Desktop settings, and CLI user privileges must also be checked.

## 15. Detection and Response When a Container Is Suspected of Affecting the Personal Machine

### 15.1 Signals Worth Monitoring

| Signal | Possible meaning | Appropriate evidence source |
| --- | --- | --- |
| Host source/config files unexpectedly change | Read-write bind mount or devcontainer script modified files | Git diff, filesystem audit, IDE logs, mount list |
| Docker Desktop unexpectedly creates containers/volumes | Someone with Docker Engine API access or an extension created workloads | Engine events/logs, Docker Desktop diagnostics, user/session audit |
| Container has Docker socket or credential directory mount | Blast radius exceeds in-container process privileges | Compose/Dev Container config, mount inventory |
| Local service appears on LAN | Wildcard published port, proxy, or host firewall change | Docker port bindings, firewall/listening sockets, network telemetry |
| CI/IDE runs out-of-process commands | Untrusted repository scripts, dependency install, plugins/extensions | Controlled build logs, git revision, editor task history |
| Unusual cloud IAM/registry logins | Credentials leaked via host share, agent, or logs | Cloud/registry audit, token/session logs, endpoint security |
| Docker context changed | CLI pointing to unexpected Engine | `docker context show`, shell/CI config, and change history |
| Abnormal VM/container runtime behavior | Process/cgroup/mount/network exceeds baseline | Docker Desktop, Linux/VM/container telemetry if available |

Do not infer "not detected" means "did not happen." EDR on a Windows/macOS host does not necessarily have full visibility into every Linux process inside the VM/container; coverage depends on tools and deployment. Combine host telemetry, Docker/Engine events, app logs, and cloud identity/registry audits.

### 15.2 Safe Response Runbook

Suppose a project is cloned from an untrusted source, opened in Dev Containers, and the container is later found with a read-write workspace mount and anomalous outbound connections.

1. **Confirm scope:** host OS, Docker Desktop/backend, Docker context/Engine, container ID/image digest, timestamps, Dev Container/Compose project name, operator, and whether synthetic or real data was mounted.
2. **Preserve evidence before cleanup:** capture manifests/configs and commit, `docker ps`, **filtered** mount/port details, image digest, process/network alerts, CI/IDE logs. Do not put credentials into tickets; full `docker inspect` output may contain sensitive environment variables and paths.
3. **Contain per runbook:** halt new build/deploy actions, lock relevant sessions/accounts; decide whether to stop containers and block egress immediately or collect more telemetry first. Stopping/removing alters evidence, so follow the incident commander.
4. **Inspect boundary crossings:** what mounts did the container have? Was the Docker socket/TCP API exposed? Which host files changed? Were credential helpers, SSH agent, cloud credentials, kubeconfig, or `host.docker.internal` services in scope?
5. **Identity scope:** revoke/rotate cloud, registry, SSH, or Kubernetes sessions/tokens **identified as at risk**. Simply deleting the container does not revoke a leaked credential.
6. **Remediate:** remove untrusted images/extensions/configs; perform a clean rebuild from verified source/digests; narrow file sharing/ports, fix Docker Engine permissions, update Desktop/OS/WSL backend.
7. **Re-verify:** rerun Lab A to verify context, audit mounts/ports, confirm secret access is cut off, inspect cloud/registry logs after revocation time, and perform targeted artifact cleanup.
8. **Postmortem:** root cause, crossed trust boundary, blast radius, missing policies/guardrails, owner, deadline, evidence, and re-drill plan.

**Do not indiscriminately delete all Docker volumes, the Docker Desktop VM disk, or repositories** during investigation. Volumes may hold data from other projects and reckless deletion destroys forensic evidence. Clean up according to inventory, owners, and backup/retention procedures.

### 15.3 Coordination Responsibilities

| Role | Responsibility |
| --- | --- |
| Developer / machine owner | Provide context, repo/Dev Container version, approved mount list |
| Platform / endpoint management | Manage Docker Desktop policy, file sharing, updates, local Kubernetes, and device compliance |
| Security / SOC | Threat assessment, alerts, Engine/host/cloud log investigation, containment approval |
| CI / supply-chain owner | Verify image provenance, signer, SBOM, builder, and registry access |
| IAM / data owner | Revoke credentials, assess data exposure, backup/restore, and notification if needed |
| Incident commander | Decide action sequencing, evidence preservation, and recovery conditions |

## 16. Secure Docker Desktop Configuration Checklist

### Host, Engine, and Administrative Privileges

- [ ] Confirmed running **Linux containers**, not confusing Docker Desktop VM with Windows containers or native Linux Engine.
- [ ] Backend clearly known (WSL2/Hyper-V, macOS virtualization, Linux Desktop VM), along with Desktop/Engine version and update owner.
- [ ] Host OS, Docker Desktop, VM/WSL backend, and base images patched per policy, with end-of-support alerts.
- [ ] Host disk encryption, screen lock, and MFA/endpoint protection enabled per organizational policy.
- [ ] Docker Engine/CLI privileges granted only to required personnel and automation; no non-TLS TCP Docker API exposed.
- [ ] `docker context show` checked before deploy/prune or volume actions; remote contexts narrowly scoped.
- [ ] Docker Desktop ECI or equivalent hardening mechanism **reviewed and verified in practice**, not assumed default.

### File Sharing, Credentials, and Development

- [ ] Only approved paths shared; never mount entire host home, `~/.ssh`, `~/.kube`, `~/.aws`, or `~/.docker`.
- [ ] Bind mounts default to `readonly` when read-only is needed; user/capabilities/file ACLs tested with synthetic data.
- [ ] Docker socket not mounted into untrusted containers/Dev Containers; Docker API treated as privileged access.
- [ ] `.env`/tokens/credentials never committed to source or baked into image layers/logs/CI artifacts.
- [ ] BuildKit secrets or secret managers narrowly scoped; never use `ARG`/`ENV` for sensitive credentials.
- [ ] Dev Containers/Compose/Dockerfiles/features/scripts from unfamiliar repositories reviewed before running.
- [ ] Plugins/extensions with Engine permissions managed by publisher/update source and policy.
- [ ] Named volumes, bind mounts, backups, and temporary data inventoried with owners; no bulk deletion during cleanup.

### Network, Runtime, and Kubernetes

- [ ] Local services publish ports to `127.0.0.1` instead of wildcard when LAN access is unneeded; auth and host firewall present.
- [ ] Actual port verified at Engine **and** connectivity tested from the proper host OS; IPv4/IPv6/VPN/proxy checked if relevant.
- [ ] Workloads not needing egress use `--network none` or appropriate policy; host services not trusted solely because of `localhost`.
- [ ] Containers default to non-root, `--cap-drop ALL`, `no-new-privileges`, and read-only rootfs where feasible.
- [ ] CPU/memory/PIDs limits set, and no `--privileged`, host namespaces, or host network outside approved needs.
- [ ] Images scanned/SBOM-checked, signed or digest-verified per policy; Dev Containers not exempt from supply-chain gates.
- [ ] `kubectl config current-context` always checked before Kubernetes operations; local Desktop cluster not confused with production.
- [ ] Never assume local CNI/PSA/StorageClass matches production; verify against the actual cluster.

### Monitoring and Response

- [ ] Visibility exists for Docker Engine activity, container mounts/ports, host file changes, and cloud/registry access.
- [ ] Specific alerts for Docker socket mounts, privileged containers, wildcard ports, and credential exposure.
- [ ] Runbook exists for isolating suspicious images/Dev Containers and revoking credentials; logs preserved per policy.
- [ ] Labs use only local context, approved images, synthetic markers, and temporary paths; cleanup never touches other projects.
- [ ] Every result has clear evidence: `PASS`, `FAIL`, or `INCONCLUSIVE`; never report secure merely because a command exited without error.

## 17. Diagnosing Common Failures

| Symptom | Possible cause | Safe verification method |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Desktop not running, WSL integration disabled, wrong context, or disconnected endpoint | `docker context show`, Docker Desktop status, integration/settings |
| `docker info` reports `OSType=windows` | Currently in Windows containers mode | Switch to proper mode per org guide before running Linux labs |
| Linux shows two different sets of images/volumes | Docker Desktop VM and native Engine are two contexts | Check context/endpoint; do not accidentally delete volumes |
| Bind mount from WSL fails with `permission denied` | Share path/ACL/UID mapping or backend does not support that path | Test synthetic lab path, Docker Desktop file-sharing settings |
| `readonly` bind mount still reads marker | By design: `ro` forbids writing through the mount, **not reading** | Test separately reading exact synthetic data and write denial |
| Server in container runs but host cannot connect | Server bound only to container loopback, wrong publish, firewall/VPN/WSL forwarding | `docker port`, server bind address, test from real host |
| `localhost` inside container does not reach host service | Two different loopbacks | Check `host.docker.internal` and auth/firewall; do not casually enable host network |
| Port 18080 already used by another process | Port conflict, old container, or host service | Verify owner; choose another permitted lab port, do not kill unknown processes |
| Non-root container cannot read marker | Temp directory mode 700 / UID mapping mismatch | Use synthetic data and `chmod` **only** the lab directory, never real credentials |
| `--read-only` breaks app writing to `/tmp` | App needs writable temp space | Mount `tmpfs` or dedicated volume with quota; do not unconditionally disable hardening |
| ECI breaks extension/build workflow | New isolation blocks behavior previously relying on high privileges | Evaluate compatibility, migrate workflow to safe API/runner; exceptions via approval |
| `docker compose config` PASS yet workload is insecure | YAML validation differs from image trust/mounts/permissions/runtime | Inspect digest, mounts, ports, user, and runtime policies |
| Local kubeconfig accidentally hits production | `kubectl` context differs from Docker context | Separate `kubectl config current-context`; isolate privileges and confirmations |

### When Results Must Be Recorded as `INCONCLUSIVE`

- Docker CLI points to a remote Engine or local context cannot be verified.
- Backend does not share the WSL/macOS path used for the lab; permission errors are not caused by read-only.
- Host networking/port forwarding differs across WSL, Windows, and macOS so the test was not placed in the proper location.
- Enterprise policy blocks pulling images or running Docker Desktop; do not bypass policy to force execution.
- Lacking permissions to inspect ECI, Docker Desktop settings, host firewall, or Engine API audit.

Explicitly record **what remains unverified** and the owner needed for assistance. An honest "insufficient data" conclusion is more useful than "Docker Desktop is safe because it has a VM."

## 18. Post-Hardening Boundary Verification Matrix

| Test ID | Security scenario | Expected | Evidence |
| --- | --- | --- | --- |
| `CTX-LOCAL` | Client targets local Docker Desktop Engine | PASS | Context name, filtered endpoint, Engine OS |
| `CNT-NONROOT` | Container UID 10001, non-privileged, no network | PASS | `id`, runtime flags, process exits cleanly |
| `MNT-ALLOW` | Mount only synthetic marker path with `readonly` | **Read** marker allowed | Lab B positive, exact marker |
| `MNT-DENY` | Attempt write via `readonly` bind mount | DENY at filesystem | Lab B creates no file |
| `MNT-ABSENT` | Container without mount | Marker absent at test path | Lab B negative |
| `NET-LOCAL` | Publish on `127.0.0.1:18080` | Exact loopback binding specified | `docker port` and host curl |
| `NET-WILDCARD` | Manifest requests unapproved `0.0.0.0` | DENY in policy review | CI/Compose policy, **do not open public port as lab** |
| `ENGINE-SOCKET` | Workload not granted Docker socket | No mount/socket API | Compose/spec review + controlled mount inventory |
| `HOST-SECRETS` | No real credentials mounted | No credential sharing path | Mounts/Dev Container review and host credential audit |
| `IMAGE-TRUST` | Approved image digest | Passes signature/SBOM/scan policy | CI/admission evidence by digest |
| `K8S-CONTEXT` | Kubernetes targets only lab cluster | No accidental production action | `kubectl config current-context` |

For every test, record **date/Docker Desktop version, OS/backend, context, image digest, owner, and PASS/FAIL/INCONCLUSIVE status**. Do not export full configs containing secrets into reports.

## 19. Review Questions and Case Exercise

1. Which kernel do Linux containers on Docker Desktop macOS use? How does that differ from native Docker Engine on Linux?
2. In Windows WSL2, distinguish the Windows filesystem, distro filesystem, and Docker Desktop Engine-managed volumes.
3. Why does `uname -s` returning Linux not prove the macOS/Windows host cannot be affected?
4. How do the Docker CLI and Docker daemon differ? Why are Docker Engine API privileges sensitive?
5. Why is mounting `/var/run/docker.sock` dangerous even when the container runs non-root and `--read-only`?
6. How do bind mounts and named volumes differ in where data is stored and how they affect the host?
7. Does a `readonly` mount prevent a container from reading private keys inside the mounted directory?
8. Inside a container, what address is `127.0.0.1`? Why can a port published on the host still reach the container server?
9. How does `-p 127.0.0.1:18080:8000` differ from `-p 18080:8000` in terms of exposure surface?
10. What is `host.docker.internal`? Does it mean the container is using the host network namespace?
11. Why does `--privileged` not equal Windows Administrator yet remain dangerous on Docker Desktop?
12. Which part of the threat model does ECI address, and why cannot it replace protecting bind mounts/Docker socket?
13. Which host integration paths might a Dev Container from an unfamiliar repository request that require review before running?
14. How can a CLI accidentally operate on a remote Engine, and which commands should be checked first?
15. If a web server inside a container binds to container `127.0.0.1`, why might the host published port fail to work?
16. If a lab bind mount returns permission denied, why should you not attach `--privileged` or `chmod` the home directory?
17. After detecting malware inside a Dev Container with mounted credentials, why is `docker rm -f` alone insufficient?
18. When Docker Desktop and native Docker Engine coexist on Linux, which security assumptions are most easily confused?

### Group Practical Exercise

A developer on Windows enables WSL2 integration, clones a repository from an external source, and opens the Dev Container. The repo config requests mounting all of `$HOME`, using `--privileged`, and exposing port `0.0.0.0:8080` to run an unauthenticated admin dashboard.

**Task:** do not run this config. Write a table showing: which host assets are exposed via the home mount, which Engine/container privileges are expanded, which ports are reachable from the LAN, and why the WSL2 VM does not mitigate those risks. Propose a minimal fix: synthetic workspace mount, separate token not stored in repo, non-root user, cap-drop, bridge network, loopback publish, and verification via Labs A/B/C.

The passing criterion is **explaining each trust boundary and data path**, not merely writing "Docker has a VM so it is safe" or "ban Docker."

## Official References

- [Docker Desktop — Overview](https://docs.docker.com/desktop/): Docker Desktop architecture and per-platform features.
- [Docker Desktop — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): Windows WSL integration, Docker Engine, and filesystem.
- [Docker Desktop — Networking](https://docs.docker.com/desktop/features/networking/): published ports, `host.docker.internal`, and how Docker Desktop forwards networking.
- [Docker Desktop — Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): file sharing, resources, Engine, and available settings.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host write privilege risks, `--mount` syntax, read-only.
- [Docker — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): bind addresses, exposure, and network reachability.
- [Docker — Docker daemon attack surface](https://docs.docker.com/engine/security/#docker-daemon-attack-surface): managing Docker API/daemon privileges.
- [Docker — Enhanced Container Isolation](https://docs.docker.com/security/for-admins/hardened-desktop/enhanced-container-isolation/): ECI goals, mechanisms, and limitations.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts and data that must not enter images.
- [Docker — Compose services](https://docs.docker.com/reference/compose-file/services/): Compose security options, ports, volumes, and resources.
- [Docker Desktop — Kubernetes](https://docs.docker.com/desktop/features/kubernetes/): local Kubernetes in Docker Desktop.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): workload runtime requirements on Kubernetes.

**Version Note:** Docker Desktop continually evolves virtualization/backend support, file sharing, host networking, and ECI. When governing production or enterprise laptops, verify against the **OS, Docker Desktop/Engine version, actual backend, license/feature tier, and organizational policy**. The commands are bounded practice guides; they have not been run on the learner's laptop and do not prove every platform variant behaves identically.

**Remember:** Docker Desktop places Linux containers inside a Linux/VM environment yet still maintains authorized bridges to the personal machine: **Docker Engine API, bind mounts/file sharing, credential integrations, and published ports**. The right protection is minimizing privileges and data crossing those bridges, managing Docker contexts, running least-privilege containers, verifying images, and testing boundaries with synthetic data. The VM is **one layer of defense**, not a reason to mount the entire home directory, the Docker socket, or expose development ports to the network.
