# Learning Path and Prerequisite Linux, Networking, and Docker Knowledge

> **Module:** DEVSECOPS_CONTAINER_SECURITY — Container security in DevSecOps.
>
> **Lesson objective:** identify required foundational knowledge, set up a lab environment, and build a learning roadmap from Linux, networking, and Docker to image security, software supply chain, Kubernetes, and runtime monitoring.

## 1. Why prepare foundations before studying container security?

Containers package applications and dependencies into consistently deployable units. However, containers **share the host kernel**, relying on runtime configuration, OS permissions, networking, images, and distribution services. Consequently, to understand how a container vulnerability can be exploited, learners must know:

- Which **UID/GID, file permissions, capabilities**, and kernel policies govern a Linux process.
- What **namespaces** isolate and which resources **cgroups** bound; why these mechanisms **do not automatically eliminate all attack paths** to the host.
- How packets travel from client to a container process across **IP, port, DNS, bridge, NAT, and routing**.
- How a **Dockerfile** produces a multi-layered image, and how images are tagged, stored in a registry, and deployed as containers.
- Why defensive layers such as **vulnerability scanning, SBOMs, registry controls, image verification, Pod policies, Linux privilege restriction, secret protection, and runtime monitoring** must work together.

This lesson provides the knowledge map and entry-level labs. Topics such as detailed seccomp profiles, CVE triage, image signing, and incident response are covered deeply in subsequent dedicated lessons.

### 1.1. Expected learning outcomes

After this lesson, you will be able to:

1. Explain the differences among **image, container, runtime, host kernel, and registry**.
2. Identify **process, user, filesystem, and network** isolation boundaries along with their limits.
3. Inspect which **user, capabilities, filesystem, and resources** a running process/container uses.
4. Trace a network traffic flow across **DNS → IP → port → container** and identify risks of publishing ports.
5. Read a Dockerfile, `docker run` command, and basic Pod `securityContext`.
6. Create a study plan with **hands-on practice, verification evidence, and completion criteria** for each stage.

## 2. Mental model: containers inside a larger system

Picture two parallel flows that must be secured:

- **Supply chain:** source code → dependencies → Dockerfile/build → image → registry → deployed image.
- **Runtime environment:** orchestration → container runtime → processes → host kernel → networking, storage, and surrounding services.

```mermaid
flowchart LR
    A["Source code and dependencies"] --> B["Dockerfile / build"]
    B --> C["Image and SBOM"]
    C --> D["Registry"]
    D --> E["Deployment / admission"]
    E --> F["Container and processes"]
    F --> G["Host kernel"]
    F --> H["Network / secrets / data"]
    I["Scanning, signing, policies"] -.-> B
    I -.-> C
    I -.-> D
    I -.-> E
    J["Logs, alerts, response"] -.-> F
    J -.-> G
```

For example: an image containing a library with a CVE is an **artifact** risk; a container running with `--privileged` and mounting the host Docker socket is a **runtime configuration** risk; a service exposing an administrative port to the Internet is a **network** risk. Image scanning catches the first group, yet cannot substitute for inspecting the other two.

### 2.1. Distinguishing commonly confused concepts

| Concept | Nature | Security question to ask |
|---|---|---|
| Image | Digest-immutable artifact composed of filesystem layers and metadata | Which components have CVEs? Where did the image come from, and who built it? |
| Tag | Mutable reference name that can be repointed to another image | Does deployment control tag changes? |
| Digest | Hash identifying exact image/manifest content | Is the workload running the exact vetted content? |
| Container | Running instance of an image with runtime settings | What are its user, mounts, capabilities, networking, and resource limits? |
| Runtime/engine | Software managing and launching containers | How is the runtime control API/socket protected? |
| Host/kernel | Operating system and kernel providing isolation mechanisms | Is the kernel patched? Are isolation-escape privileges restricted? |
| Registry | System storing and distributing images | Who can push/pull/delete? Is integrity checked and protected? |
| Orchestrator | E.g., Kubernetes, scheduling workloads and enforcing policies | Who can create privileged Pods? How are admission and RBAC configured? |

**Key principle:** Container security is *defense in depth*. A clean Dockerfile cannot compensate for deploying with excessive privileges; a cluster with NetworkPolicies does not fix vulnerabilities inside images.

## 3. Prerequisite knowledge matrix

You do not need to master the entire DevOps ecosystem before starting. Prioritize the ability to **inspect state, explain causes, reproduce scenarios, and verify outcomes**.

| Knowledge area | Minimum baseline | Signs of readiness |
|---|---|---|
| Linux CLI | `pwd`, `ls`, `cat`, `grep`, `find`, `ps`, `id`, `stat`, pipes and redirects | Can locate running processes and identify file owners |
| Accounts, filesystem | UID/GID, root, `rwx` permissions, permission bits, mounts | Can explain why a user succeeds or fails when reading/writing a file |
| Processes and kernel | PID/PPID, signals, `/proc`, namespaces, cgroups, capabilities | Can distinguish namespace isolation from resource limits |
| Basic networking | IPv4, subnets, gateways, DNS, TCP/UDP, ports, HTTP/TLS | Can trace a request from client to service port |
| Linux networking | Network interfaces, routing, veth/bridges, NAT, firewalls | Understands the impact of binding `127.0.0.1` vs `0.0.0.0` |
| Docker | Images, tags/digests, Dockerfiles, build, run, exec, logs, networks, volumes | Can read a Dockerfile and list privileges a container gets when run |
| Dependency management | Package managers, versions, lockfiles, patch updates | Can explain how updating a base image resolves CVEs |
| Git/CI basics | Commits, pull requests, build jobs, artifacts, CI secrets | Can pinpoint where to scan or verify images before release |
| Kubernetes intro | Pods, Deployments, Services, Namespaces, ServiceAccounts, RBAC | Can locate where `securityContext` and workload rights are defined |

If a foundation row is missing, complete the corresponding exercises below before diving into advanced security controls.

## 4. Linux foundations: understanding process privileges

### 4.1. Users, groups, and filesystem permissions

Linux assigns each process an **effective UID/GID** to determine permitted actions. File permissions are divided among **owner, group, and others**, each potentially holding **read (r), write (w), and execute (x)** rights.

Examples:

- `-rw-r--r--` equals `0644`: owner can read/write; group and others can only read.
- `drwxr-xr-x` equals `0755`: owner can traverse/write directory contents; others can traverse and list when appropriate.
- Permission `x` on a **directory** allows traversing/accessing paths within it; its meaning differs from executing a file.
- UID `0` is normally **root**. Inside default containers, root holds more privileges than regular users, though effective capabilities remain constrained by Linux capabilities, namespaces, and kernel policies.

Inspection commands on a **Linux lab machine**:

```bash
id
whoami
stat -c '%U:%G %a %n' /etc/passwd
ls -ld /tmp /etc /var
ps -eo pid,ppid,user,comm | head
```

**Must understand before studying security:** `USER` in a Dockerfile or `--user` at runtime reduces the app process's privileges; however, **running non-root does not mean the container is completely safe**. Sensitive mounts, kernel privileges, and runtime settings can still expose attack paths. Conversely, UID 0 inside a **user namespace** can map to an unprivileged UID on the host; inspect the actual runtime mode rather than guessing from usernames alone.

Never solve permission errors with `chmod 777`. Identify the exact file, owner, group, and minimal required access instead.

### 4.2. Processes, PID 1, and `/proc`

A container normally runs an application as a group of Linux processes. Each process has a PID, parent PID, identity, file descriptors, environment, namespaces, and resource limits. The kernel exposes much of this state under `/proc`.

```bash
ps -eo pid,ppid,user,stat,comm | head
cat /proc/self/status | grep -E '^(Name|Uid|Gid|CapEff|NoNewPrivs):'
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
```

Inside a PID namespace, the first process sees itself as **PID 1**, even though its host PID differs. PID 1 must handle signals and reap child processes properly; otherwise, workloads may hang on shutdown or leave zombie processes. When needed, use a minimal init (such as Docker's `--init` flag) and understand application lifecycle behavior.

From a security standpoint, process inspection answers: **what program is actually running, as which user, with which privileges**, rather than blindly trusting Dockerfile contents.

### 4.3. Namespaces: isolating visibility, not creating separate VMs

Namespaces restrict which resources a group of processes can **see or manage**.

| Namespace | Primarily isolates | Example risk when boundary is broken |
|---|---|---|
| PID | PID space and process tree | Sharing the host PID namespace exposes host processes |
| Mount | Filesystem mount tree | Mounting sensitive host paths into the container |
| Network | Interfaces, routes, network stack, sockets | `--network host` shares the host network namespace on Linux |
| UTS | Hostname, domain name | Leaking or confusing environment identities |
| IPC | Certain inter-process communication mechanisms | Sharing IPC expands interaction surface |
| User | UID/GID mapping and scoped capabilities | Missing or misconfigured user namespaces raise host-privilege concerns |
| Cgroup | View of cgroup hierarchy | Confusing cgroup visibility with resource enforcement |

On Linux, you can run `lsns` or compare symlinks in `/proc/<pid>/ns/`. Identical namespace identifiers on two processes indicate they share that namespace. Commands and outputs can differ on Docker Desktop/WSL2 because the Docker engine runs inside a separate Linux environment.

**Distinction:** namespaces protect **visibility and interaction scope**; they do not regulate every system call or dangerous action. Layers like capabilities, seccomp, AppArmor/SELinux, file permissions, and orchestrator policies complement namespaces.

### 4.4. Capabilities, seccomp, and Linux Security Modules

Traditional root power is split into **Linux capabilities**, enabling finer-grained granting or revoking of specialized kernel privilege groups.

| Mechanism | Effect | Key takeaways |
|---|---|---|
| Capabilities | Divide special privileges into distinct units | `CAP_NET_ADMIN` can configure networking; `CAP_SYS_ADMIN` is very broad and sensitive |
| `--cap-drop` / `--cap-add` | Drop or add allowed capabilities | Start by dropping `ALL`, adding back only genuinely needed rights |
| `no-new-privileges` | Prevents gaining additional privileges across `execve` (e.g., setuid/file capabilities) | Does not strip privileges the process **already** holds |
| seccomp | Filters system calls a process may invoke | Default/custom profiles depend on runtime; does not replace permissions |
| AppArmor / SELinux | Enforces mandatory access control (MAC) policies | Effectiveness depends on kernel, host policies, and runtime config |
| User namespaces / rootless engine | Reduces mapping of container privileges to the host | Does not make the app immune to CVEs or network misconfigurations |

Inspect `CapEff` in `/proc/<pid>/status` to view the effective capability bitmask. Decode it with tools like `capsh --decode` where available. Never troubleshoot by adding `--privileged`: it disables vital boundaries and masks the real permission issue.

### 4.5. Cgroups, resources, and filesystems

**Control groups (cgroups)** track/limit resources like CPU, memory, and process count (pids). Resource limits mitigate risks of workloads monopolizing the host and curb damage from certain bugs or attacks.

Docker example:

```bash
docker run --rm --memory 128m --cpus 0.5 --pids-limit 64 busybox:1.36 sh -c 'id; echo container-ready'
```

These three limits **do not restrict host access** and do not replace privilege-escalation defenses. Nor do they prevent every DoS vector; monitor resource usage and tune for workload behavior.

Clearly distinguish three storage areas:

- **Image layers:** stored in the artifact and can remain distributable even if files are deleted in a later layer.
- **Writable container layer:** ephemeral instance edits; never rely on it for durable storage.
- **Mounts/volumes/bind mounts:** bring external data into the container; **bind mounts** can expose host access and require careful read/write review.

In particular, mounting `/var/run/docker.sock` into a container typically grants control over the Docker daemon, which in common privileged daemon setups leads to very high host privileges. Never treat socket mounting as a routine workaround for missing capabilities.

## 5. Networking foundations: understanding access flows and exposure

### 5.1. Essential concepts

A typical HTTP request traverses: **domain name → DNS resolution → destination IP → route selection → TCP handshake → TLS (if HTTPS) → HTTP request/response**. When analyzing container exposure, answer:

1. **Which IPs** can reach the application over IPv4 or IPv6?
2. Which **address and port** does the app listen on?
3. Is the port **published** to the host or only listening on the internal container network?
4. Which firewalls, NAT, reverse proxies, cloud security groups, or **NetworkPolicies** apply?
5. Where do **ingress** and **egress** flows go, and are they required for business functionality?

| Concept | Example | Security significance |
|---|---|---|
| Loopback | `127.0.0.1` | Reachable only within the same network namespace; excludes external interfaces |
| All interfaces | `0.0.0.0` | Listens on all eligible IPv4 addresses inside that namespace |
| TCP/UDP port | `443/tcp`, `53/udp` | Distinguishes services, protocols, and network paths |
| DNS | `api.internal` → IP | Spoofed or misconfigured DNS can redirect destinations |
| TLS | HTTPS, certificate validation | Authenticates endpoints and protects data in transit |
| Bridge/veth | Docker bridge network | Connects containers to virtual networks and the host |
| NAT/port publish | `-p 8080:80` | Forwards traffic from a host port to a container port |
| Routing/firewall | Routes, nftables/iptables, cloud ACLs | Determines whether packets actually reach the workload |

Diagnostic commands on Linux:

```bash
ip addr
ip route
ss -lntup
getent hosts example.com
curl -I https://example.com
```

`ss -lntup` lists listening sockets, though process info may require elevated rights. Distinguish **socket binding** from **externally reachable service**; multiple firewall and routing layers also govern reachability.

### 5.2. Docker networks and what publishing ports means

Docker typically provides a **bridge** network on Linux hosts. Containers receive their own network namespaces, connected via virtual Ethernet pairs, bridges, and NAT/forwarding rules configured by the engine. User-defined Docker networks also provide built-in name resolution across containers on the same network.

```bash
docker network ls
docker network inspect bridge
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Key distinctions:

- `-p 8080:80` normally publishes container port 80 on port 8080 across **all host interfaces** by default; actual reachability still depends on firewalls and environment setup.
- `-p 127.0.0.1:8080:80` binds the port on the host's IPv4 loopback; generally safer for personal lab machines. Always verify behavior on your engine version and network setup.
- `EXPOSE 80` in a Dockerfile is primarily **metadata** and does not publish the port to the host.
- `--network host` on Linux shares the host's network namespace, removing standard container network isolation.

**Do not assume "no published ports" means total workload isolation:** co-networked containers may still connect depending on setup, and the application can still initiate **egress** connections.

### 5.3. Path from Docker networking to Kubernetes

Kubernetes introduces additional constructs:

- **Pod:** deployment unit whose containers usually share a network namespace and localhost.
- **Service:** stable endpoint for reaching Pods, such as `ClusterIP`; does not imply application authorization.
- **Ingress/Gateway:** external entry point routing HTTP(S) or other traffic.
- **NetworkPolicy:** rules permitting ingress/egress traffic by selector and port; requires a **CNI supporting NetworkPolicy enforcement** to take effect.
- **Cluster DNS:** resolves service names; track where Pods send traffic.

A frequent mistake is creating NetworkPolicy YAML and assuming traffic is automatically blocked. Always **verify CNI support, policy scope, ingress/egress directions, and actual connectivity**. For Pods not selected by any policy, default behavior depends on the NetworkPolicy model; isolation policies must be designed intentionally.

## 6. Docker knowledge needed before securing images

### 6.1. Image and container lifecycle

```text
Dockerfile ──build──> image ──tag/push──> registry
                         │                     │
                         │                  pull by tag/digest
                         └─────run─────────────┴──> container
                                                     ├── process
                                                     ├── namespace / cgroup
                                                     ├── network
                                                     └── mounts / secrets
```

An **Image** is a distributable artifact; a **container** is a running instance created from an image with runtime flags. After editing a Dockerfile, you must **rebuild** to produce a new image. When a registry updates the content behind a tag, already-running containers do not automatically transform into the new image.

Status-inspection commands to master:

```bash
docker version
docker info
docker images
docker ps -a
docker image inspect busybox:1.36
docker history busybox:1.36
docker network ls
docker volume ls
```

`docker history` and image metadata can reveal build commands, environment variables, or previously embedded details. Therefore, keep tokens/passwords out of `ARG`, `ENV`, `RUN`, or `COPY`ed files; use proper build/runtime secret mechanisms.

### 6.2. Five essentials when reading a Dockerfile

| Instruction | What to understand | Security mindset |
|---|---|---|
| `FROM` | Base image, OS/libraries, tag and digest | Prefer trusted sources, keep patched; pin digests for reproducibility/verification |
| `RUN` | Layer-creating commands and package installs | Minimize packages, clean temp artifacts, never write secrets to layers |
| `COPY` / `ADD` | Brings build-context files into the image | Use `.dockerignore`, avoid copying `.env`, private keys, sensitive docs |
| `USER` | Default process UID/GID | Use non-root whenever supported by the app |
| `ENTRYPOINT` / `CMD` | Startup command | Verify actual running process, signal handling, and avoid unneeded shell wrappers |

Directional example for an unprivileged user:

```dockerfile
FROM alpine:3.22

RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --chown=app:app app.sh /app/app.sh
USER app:app

ENTRYPOINT ["/bin/sh", "/app/app.sh"]
```

This assumes `app.sh` has been vetted and does not need to write to read-only directories. This snippet illustrates only separating the app user from root; a production Dockerfile also needs **base image digests, version pinning, CVE updates, SBOMs, secrets handling, build provenance, and proper write paths**. Multi-stage builds are helpful for excluding compilers, package managers, or build tools from the final runtime image.

**Tags and digests:** a tag like `service:1.2` can shift targets; a digest like `image@sha256:<digest-thực-tế>` selects exact verified content. Pinning digests improves reproducibility yet **does not automatically make an image vulnerability-free**; you still need a workflow to rotate digests for security updates.

### 6.3. Docker Engine is also an attack surface

Distinguish three concepts often lumped together as "not using root":

1. **Application process running non-root inside the container:** configured via `USER` or `--user`.
2. **User namespaces / `userns-remap`:** maps container UID/GIDs to distinct host UID/GIDs.
3. **Rootless Docker engine:** daemon and containers run under an unprivileged user using rootless mode.

These three mechanisms have different scopes and do not fully substitute for one another. On hosts running a privileged Docker daemon, members of the `docker` group or users able to reach the daemon socket typically hold capabilities equivalent to very high host privileges; treat daemon access as sensitive administrative authority.

### 6.4. From build to registry: concepts you will revisit

- **Dependencies/SBOM:** knowing what is inside an image, including OS packages and app libraries; an SBOM is an inventory, **not** proof of safety.
- **Vulnerability scan:** matching components against CVE/advisory feeds. Evaluate versions, impact, exploitability, exposed surface, and fixes—not just CVE counts.
- **Artifact identity:** using digests, signatures, and provenance/attestations per policy to confirm artifact origin.
- **Registry security:** TLS, authentication, separated push/pull/delete rights, CI account protection, auditing, retention, and tag controls.
- **Deployment policy:** admitting only images meeting provenance, trust, and runtime configuration rules.

Sample mental workflow: **know what you build → inspect contents → verify exact artifact → deploy with least privilege → monitor runtime behavior**.

## 7. Kubernetes concepts to prepare

To learn Pod policies and workload hardening next, be comfortable reading YAML and understanding each control layer:

| Object / mechanism | What to recognize | Pitfalls to avoid |
|---|---|---|
| Kubernetes Namespace | Logical scope organizing objects | Namespaces are **not** strong isolation boundaries equivalent to VMs |
| ServiceAccount | Workload identity when calling the Kubernetes API | Never grant tokens/API permissions if the app doesn't need them |
| RBAC | Permissions over API resources | Avoid overly broad rights like managing all Secrets/Pods |
| Pod `securityContext` | Pod-level user and seccomp settings | Don't confuse user config with network restrictions |
| Container `securityContext` | Capabilities, privilege escalation, filesystem | Never leave `privileged` or host mounts on by default |
| Pod Security Standards/Admission | Privileged, Baseline, Restricted profiles and enforcement | Don't confuse declared labels with actively enforced policies |
| NetworkPolicy | Network-level Pod traffic controls | Don't forget to verify CNI support and egress rules |
| Requests/limits | Pod/container resource bounds | Don't use resource caps in place of permissions |

**Illustrative** example of Pod-level defensive settings:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: prep-security
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "id; sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

This YAML only helps learners **locate where fields belong**. Real deployments must pick appropriate images, pin digests if required by policy, handle temp files/volumes, and add network policies, identities, secrets, and logging. Always validate security settings on real target clusters since runtimes, kernels, and admission policies differ.

## 8. Preparing the lab environment and verification practices

### 8.1. Recommended environment

A **Linux** lab machine is ideal for directly observing kernel namespaces, cgroups, and networking. On Windows, use **WSL2 with Docker Desktop** or a Linux VM; keep in mind the Docker engine normally runs inside the WSL2/VM Linux environment, so host/network outputs may differ from bare-metal Linux.

| Component | Readiness level | Role |
|---|---|---|
| Linux terminal (or WSL2/VM) | Required | Inspect processes, permissions, networking |
| Docker Engine/CLI or Docker Desktop | Required | Build, run, inspect images/containers |
| Editor + Git | Recommended | Read Dockerfiles, YAML, track changes |
| `curl`, `ip`, `ss`, `grep`, `stat` | Recommended | Diagnose HTTP, sockets, routes, files |
| `kubectl` + lab cluster (kind/minikube) | After Docker section | Practice Pods, policies, RBAC, networking |
| Trivy/Grype, Syft, Cosign, or equivalents | At corresponding stages | Scanning, SBOMs, artifact verification |

Provision enough resources for images and test clusters; no production cluster is needed to learn. Check tool versions and compatibility notes before installing, as CLI flags and defaults change across releases.

### 8.2. Minimal tool verification

The commands below assume **Bash on Linux/WSL2**. In PowerShell, line continuation and quoting rules differ from Bash.

```bash
docker version
docker info
docker run --rm hello-world
docker ps
docker network ls
```

At the Kubernetes stage, add:

```bash
kubectl version --client
kubectl cluster-info
kubectl get nodes
```

Cluster commands succeed only once connected to a lab cluster. For Docker, if commands cannot reach the daemon, check whether the engine is running, your Docker context, and socket permissions; **never grant broad root rights or make the socket world-writable**.

### 8.3. Safe lab practices

- Practice on **personal machines, VMs, or lab clusters**, never on production workloads.
- Use **dummy data, dummy tokens, and test accounts** only; never place real secrets in Dockerfiles, shell history, screenshots, or repositories.
- When publishing test service ports, prefer binding `127.0.0.1` and verify actual exposure before widening.
- Do not run labs with `--privileged`, host PID/network, or Docker socket mounts unless required by the exercise and you understand the impact.
- Proactively stop containers and clean up lab resources; watch resource usage and logs during experiments.
- Record **command → observed output → explanation**; a configuration only counts once verified.

## 9. Competency-based learning roadmap

Time estimates are **approximations for learners already comfortable with basic CLI usage** and may increase if Linux/networking are new. Every stage requires concrete hands-on evidence.

| Stage | Focus | Reference duration | Deliverable / pass criterion |
|---|---|---|---|
| **0. Entry baseline** | Linux CLI, IP/ports, Git, images/containers | 2–4 hours | Run containers, explain image vs process |
| **1. Linux boundaries** | UID/GID, permissions, PID, namespaces, cgroups | 4–6 hours | Contrast isolation with resource limits |
| **2. Privileges & kernel policies** | Capabilities, `no-new-privileges`, seccomp, AppArmor/SELinux | 4–6 hours | Compare process privileges before/after hardening |
| **3. Docker & secure images** | Dockerfiles, layers, multi-stage, non-root, mounts, build secrets | 6–8 hours | Produce a Dockerfile and runtime review checklist |
| **4. Scanning & SBOMs** | Inventory, CVEs, prioritization, fix/rebuild | 4–6 hours | Write a finding → impact → remediation report |
| **5. Registry & distribution** | Registry auth, digests, signing/attestations, policies | 4–6 hours | Pinpoint verified artifact vs deployed artifact |
| **6. Kubernetes & networking** | Pod Security Standards, RBAC, NetworkPolicy, service accounts | 6–10 hours | Audit Pod YAML and test ingress/egress connectivity |
| **7. Runtime & response** | Logs, anomaly detection, containment, recovery | 6–8 hours | Write a sample incident timeline with response decisions |
| **8. Capstone integration** | End-to-end build → registry → deployment → runtime | 6–10 hours | Complete control dossier from source to operations |

This can be completed in **5–7 weeks** studying a few sessions weekly. Learners experienced with Docker/Kubernetes can move quickly through stages 0–1, yet should still complete the verification exercises: knowing a concept doesn't always catch over-privileged settings in real systems.

### 9.1. Three cross-cutting tracks

- **Artifact track:** base image → dependencies → Dockerfile → SBOM/CVE → digest/signatures → registry.
- **Execution-privilege track:** Linux user → namespaces → capabilities/seccomp/LSM → container flags → Pod security context.
- **Exposure & observability track:** DNS/routes/ports → network segmentation → runtime logs/events → anomaly detection → response.

Whenever encountering a new tool, ask: **Which track does it govern? What are its inputs? Which risks can it miss? How do we verify its effect?**

## 10. Four introductory hands-on labs

Complete these labs sequentially in a lab environment. None require production services or real secrets.

### Lab A — Observing users and privileges inside a container

**Objective:** verify how process identity changes between default user and explicitly specified user runs.

```bash
docker run --rm busybox:1.36 id
docker run --rm --user 10001:10001 busybox:1.36 id
```

**What to observe:** UID/GID in the output of `id` and the shift between runs. In many standard BusyBox images, the default process is root inside the container; the second command forces UID/GID `10001`. This **does not** indicate whether capabilities were dropped or seccomp applied—verify each layer separately.

**Question:** If a non-root process can still write to a sensitive directory bind-mounted from the host, where does that access originate?

### Lab B — Verifying privilege and resource restrictions

**Objective:** inspect status when dropping capabilities, blocking privilege escalation, enforcing a read-only root filesystem, and applying resource limits.

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 \
  sh -c 'id; touch /tmp/probe; grep -E "^(CapEff|NoNewPrivs):" /proc/self/status'
```

**What to observe:** `CapEff` holds zero effective capability bits (typically `0000000000000000`), `NoNewPrivs` equals `1` on supported Linux systems, the temp file succeeds in `/tmp`, while the root filesystem denies writes. Exact outputs may vary by engine version and host; if a command fails, read the actual error before relaxing permissions.

**Explanation:** `--read-only` locks down root filesystem writes; `--tmpfs` provides an isolated temp write area; `--cap-drop ALL` cuts kernel privileges; `no-new-privileges` blocks future escalation vectors; `--memory` and `--pids-limit` cap resource consumption. Each mitigates **different risks**.

**Question:** Why might a service writing logs/temp files break under `--read-only`, and how should writable locations be designed?

### Lab C — Tracing ports and DNS across containers

**Objective:** distinguish a service reachable on the container network from one published to the host.

```bash
docker network create sec-prep-lab

docker run -d --rm \
  --name web-sec-prep \
  --network sec-prep-lab \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine

docker port web-sec-prep
curl -I http://127.0.0.1:8080
docker run --rm --network sec-prep-lab busybox:1.36 nslookup web-sec-prep

docker stop web-sec-prep
docker network rm sec-prep-lab
```

**What to observe:** the host port maps to container port 80; HTTP requests from the lab host receive responses; the BusyBox container on the same user-defined network resolves `web-sec-prep`. Special host proxy/firewall policies can change live behavior; record actual evidence rather than inferring solely from YAML or command flags.

**Question:** How does exposure change if you switch to `-p 8080:80`? If you omit `-p` altogether, can other containers on the same network still reach it?

### Lab D — Checking differences between tags, images, and runtime

**Objective:** see that image metadata alone does not fully describe a running container's privileges.

```bash
docker pull busybox:1.36
docker image inspect busybox:1.36
docker history busybox:1.36

docker run -d --rm --name inspect-sec-prep \
  --user 10001:10001 --read-only \
  busybox:1.36 sleep 60

docker inspect inspect-sec-prep
docker stop inspect-sec-prep
```

**What to observe:** default image config versus live container instance config, especially `Config.User`, `HostConfig.ReadonlyRootfs`, and other runtime fields. `docker history` only surfaces recorded layer/build history—not CVE lists, signatures, or trust guarantees.

**Question:** If you only scan `busybox:1.36` pre-deployment, what evidence are you still missing to assess the actual running workload?

## 11. Connecting foundations to real-world risk patterns

| Situation | Foundations needed to analyze | Control layer to consider |
|---|---|---|
| Image has packages with exploitable CVEs | OS packages, versions, layers, exposed service | Image scanning, SBOM, version upgrades, impact review |
| App runs as root unnecessarily | UID/GID, file permissions, capabilities | Non-root, minimal capabilities, proper file permissions |
| Pod created with `privileged` or broad `hostPath` | Namespaces, mounts, kernel, Pod spec | Admission policy, Pod Security Standards, minimized mounts/privileges |
| Container can call many internal services | DNS, routes, ingress/egress, network namespaces | Network segmentation, NetworkPolicy, firewalls, egress controls |
| Secrets appear in image layers or logs | Dockerfile, image history, environment, logging | Build/runtime secrets, secret rotation, log controls |
| Registry tag changed after approval | Tags/digests, push rights, registry audits | Access control, digest deployment, provenance/signature verification |
| Anomalous process initiates outbound traffic | Process tree, syscalls, network connections, DNS | Runtime detection, network telemetry, egress restrictions, investigation |
| Container consumes abnormal CPU/RAM/PIDs | Cgroups, processes, metrics | Resource limits, alerting, workload isolation, root-cause analysis |

When working through incidents, follow this questioning sequence:

1. **What are the assets and entry point** (API, image, registry, secret, runtime socket)?
2. **Which trust boundary** was crossed (artifact source, identity, namespace, host rights, network)?
3. **What effective privileges** does the attacker or process currently hold?
4. **What technical evidence** tests the hypothesis (digest, image scan, processes, mounts, routes, audit logs)?
5. **Which controls** fix the root cause versus merely limit impact?
6. **Which tests verify the fix**, and what operational side effects need watching?

This questioning discipline prepares you for threat modeling, hardening, deployment verification, and incident response later in the module.

## 12. Pre-advancement self-assessment checklist

Apply **Can explain** and **Can prove with commands/output**; memorizing commands without interpreting output is not enough.

- [ ] I can explain why containers share the host kernel yet have isolated namespaces.
- [ ] I can distinguish **UID/GID**, **capabilities**, **seccomp**, and **cgroups**.
- [ ] I know how to inspect processes, users, and file permissions using Linux tools.
- [ ] I can describe the effects of `--user`, `--cap-drop ALL`, `--read-only`, and `--memory`.
- [ ] I can distinguish binding `127.0.0.1`, `0.0.0.0`, and Docker port publishing.
- [ ] I can use `docker inspect` to verify runtime configuration rather than reading only the Dockerfile.
- [ ] I can explain how image **tags** differ from **digests** and why pinned digests still require updates.
- [ ] I know why secrets must never enter image layers, build contexts, or Docker daemon socket access.
- [ ] I can read a basic Pod `securityContext` and know NetworkPolicy requires a compatible CNI.
- [ ] I have completed at least **two labs** and documented outputs, observations, and test limits.

### 12.1. Short self-check questions

1. **How do namespaces and cgroups differ?** Namespaces restrict visibility/scope of resources; cgroups track and limit resource consumption.
2. **Is root inside a container always root on the host?** You cannot conclude without inspecting user namespaces, mappings, daemon mode, and effective privileges; never treat container root as harmless.
3. **Why does `EXPOSE 80` not mean port 80 is open to the Internet?** Because `EXPOSE` is metadata; port publishing, routing, and firewalls govern actual reachability.
4. **Why is `docker run --privileged` a bad way to fix permission errors?** It relaxes multiple protective boundaries, expands privileged surface area, and masks specific permission needs.
5. **Does image scanning detect a container mounting the Docker socket?** Standard image-package scans do not describe runtime mounts; inspect deployment/runtime configs separately.
6. **How do SBOMs and vulnerability scans differ?** SBOMs inventory components; scanners cross-reference data/versions to flag known weaknesses requiring further analysis.
7. **Why is referencing an image by digest not enough to guarantee security?** Digests identify content; they do not evaluate risk, runtime privileges, or source trustworthiness.
8. **Why might a NetworkPolicy fail to block traffic despite valid YAML?** The CNI may not enforce it, or the policy might mismatch Pod selectors/directions/ports; test actual connectivity.
9. **When switching to a non-root user, where do apps typically break?** Unreadable config/files, insufficient write permissions on log/tmp/cache directories, or binding privileged ports depending on environment.
10. **Which tools should be learned first?** Start with Linux processes/permissions, networking, and `docker inspect`; then add scanners, SBOMs, artifact signing, and runtime monitoring.

If you cannot yet answer questions 1–5 with hands-on lab examples, reinforce sections 4–6 before moving deeper into Kubernetes or supply-chain security.

## 13. Official reference documentation

Use these resources as references while studying; always match instructions against your lab's kernel, Docker, and Kubernetes versions:

- Linux namespaces: [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html).
- Linux capabilities: [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html).
- Kernel cgroup v2: [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).
- Docker Engine: [Security](https://docs.docker.com/engine/security/) and [Rootless mode](https://docs.docker.com/engine/security/rootless/).
- Docker Build: [Building best practices](https://docs.docker.com/build/building/best-practices/).
- Kubernetes: [Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).
- Kubernetes: [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) and [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
- OCI: [Image Specification](https://github.com/opencontainers/image-spec).

**Transition point:** once you can read Linux privileges, network flows, image metadata, and runtime configuration using concrete evidence, you are ready to tackle threat modeling, secure image design, SBOM/CVE scanning, registry protection, Kubernetes policies, runtime behavior detection, and incident response in the upcoming sections of DEVSECOPS_CONTAINER_SECURITY.
