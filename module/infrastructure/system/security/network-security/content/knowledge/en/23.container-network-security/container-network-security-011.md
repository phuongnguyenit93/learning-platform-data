# Controlling Images with Unnecessary Network Processes: From Supply Chain to Container Runtime

## 1. Why Control Network Processes Bundled in Container Images?

A Java application that only needs to accept HTTPS on one published port can end up packaged inside a container image carrying an **SSH daemon, remote administration utilities, an auxiliary web server, debugging services, TCP forwarding tools**, or a startup script that launches multiple processes on its own. Those components can creep in through overly broad base images, transitive packages, legacy startup scripts, vendor tooling, or suspicious supply-chain activity.

Suppose the operations team expects:

```text
Container: order-api
Main process: java -jar /app/order-api.jar
Inbound listener: TCP/8080 (application API)
Outbound: database TCP/5432, DNS as needed, HTTPS to approved services
Debug/admin listeners: none in Production
```

If running the workload reveals `sshd` on TCP/22, a debug server on TCP/5005, an HTTP admin listener on TCP/9090, or an outbound process connecting to an unknown target, that represents a **drift between expected and actual behavior**. Not every discrepancy proves malware, yet each must be investigated and justified for approval or removal.

**Fundamental distinction:** an *OCI/container image* is an **immutable artifact consisting of filesystem layers, metadata, and default launch configuration**. While sitting in a registry, the image **runs no processes, opens no sockets, and cannot accept connections**. Network processes appear only when a container is created/started—via **`ENTRYPOINT`/`CMD`, the application, a supervisor, hooks, injected code, operator actions, or runtime orchestration**. Therefore, "controlling images with unnecessary network processes" means governing the **capabilities, configuration, and runtime behavior** of software shipped in images.

Within the **SECURITY_NETWORK_SECURITY** module, this ties together **supply-chain security, network segmentation, firewalls, Zero Trust, IDS/IPS, egress filtering, TLS/mTLS, container/Kubernetes governance, and traffic monitoring**. A lean image shrinks the attack surface, **network policy enforces reachability limits**, and the application still needs authentication and authorization.

### Learning Objectives

After this lesson, learners will be able to:

1. Define **permitted** processes, sockets, and traffic under a workload contract.
2. Distinguish **image contents, build config, OCI metadata, container runtime, Pod, and host networking**.
3. Inspect **`ENTRYPOINT`/`CMD`, base images, packages, SBOMs, and runtime processes/listeners** safely.
4. Eliminate unnecessary software via **multi-stage builds, minimal runtimes, non-root execution, capability drops, and egress restrictions**.
5. Understand why **`EXPOSE`, `-p`, `hostNetwork`, `containerPort`, `Service`, `Ingress`, and `NetworkPolicy`** are not synonymous.
6. Design CI/CD gates, behavior baselines, negative tests, and response procedures for unexpected processes or sockets.

## 2. Distinguishing Four Entities: Image, Container, Pod, and Node

| Entity | Nature | Process/Network Evidence to Check |
|---|---|---|
| **Container image** | Layers, OCI config, manifest/digest, packages/binaries | Bundled daemons/tools, `ENTRYPOINT`/`CMD`, `EXPOSE`, user, startup scripts, SBOM |
| **Running container** | Processes executing in namespaces/cgroups with image rootfs | PIDs, subprocesses, listening sockets, established connections, privileges, env |
| **Kubernetes Pod** | Group of containers sharing select resources and a **shared network namespace** | App containers, sidecars, init containers, shared Pod IP/ports, traffic policies |
| **Node / host** | Kernel, container runtime, and host services | `hostNetwork`/`hostPort`, privileged containers, host processes, escape paths, CNI/firewall |

Having `openssh-server` on disk **does not prove `sshd` is running**. Conversely, **a single Java process** can bind TCP/8080, TCP/9090, and open outbound WebSockets; simply checking `PID count == 1` misses out-of-contract listeners.

### 2.1. Three Independent Questions

1. **Was anything packaged that shouldn't be there?** Inspect image/layers/SBOM.
2. **Is any process or socket running that shouldn't be?** Inspect runtime.
3. **Where can a socket or connection be reached from?** Inspect bind addresses, namespaces, published ports, Service/Ingress, network/firewall policies, and proxy paths.

**Clean image ≠ immune runtime. Zero listening ports ≠ zero outbound exfiltration. Inbound firewall ≠ zero risk from extra bundled software.**

## 3. Establishing a "Process and Network Contract" per Workload

Before stripping binaries or closing ports, define what **the application legitimately requires**. An HTTP/gRPC service behaves very differently from an offline queue worker.

Illustrative contract:

```yaml
# Illustrative governance document, NOT a Kubernetes/Docker manifest.
service: order-api
environment: production
image_owner: commerce-team
approved_image_reference: registry.example.com/orders/api@sha256:<approved-digest>
expected_processes:
  - role: application
    executable: java
    command_pattern: "-jar /app/order-api.jar"
    max_instances: 1
allowed_inbound:
  - transport: tcp
    port: 8080
    bind: "0.0.0.0"
    source_role: internal-api-gateway
allowed_outbound:
  - destination_role: orders-database
    transport: tcp
    port: 5432
  - destination_role: internal-dns
    transport: udp
    port: 53
  - destination_role: authorized-identity-endpoint
    transport: tcp
    port: 443
prohibited_listeners:
  - sshd
  - telnetd
  - unauthenticated-debug-server
runtime:
  run_as_non_root: true
  privileged: false
  allow_privilege_escalation: false
exception_requirements: [owner, reason, approval, expires_at]
```

`<approved-digest>` is a **placeholder**, not a deployable digest. Populate real values from approved build pipelines and policies.

### 3.1. What Should a Contract Cover?

- **Primary application PID** and valid child processes: worker pools, language helpers, exporters, sandboxed children.
- **Inbound listeners:** transport, bind address, port, purpose, and allowed sources.
- **Outbound flows:** DNS, databases, cloud metadata if required, secrets, registries/artifacts, telemetry, and approved external APIs.
- **Health, metrics, admin, and debug endpoints:** authorized callers and whether ports or workloads should be separated.
- **Sidecars / init containers:** ownership, rationale, and shared network namespace or host privileges.
- **Filesystem / runtime privileges:** user, capabilities, seccomp/AppArmor/SELinux profiles, mounts, and secrets.
- **Planned changes:** new releases introducing legitimate listeners must pass review rather than keeping a frozen allowlist forever.

### 3.2. Service Archetypes Requiring Distinct Contracts

| Workload Archetype | Expected Behavior | Example Anomaly |
|---|---|---|
| REST API | Listens on app port, outbound DB/IdP | Unexpected `sshd` or unauthenticated JMX outside contract |
| Background worker | Often **needs no inbound app port** | Unexpected HTTP admin listener on `0.0.0.0` |
| API gateway | Multiple managed listeners and upstreams | Dynamic proxy forwarding traffic to arbitrary targets |
| DNS proxy | UDP/TCP 53 per design | Out-of-policy public resolver forwarding |
| Service mesh sidecar | Internal interception listeners/redirects per mesh | Unowned new port or mesh bypass |
| Monitoring exporter | Scoped metrics port | Unauthenticated metrics/debug exposed publicly |
| Database | DB port and vendor replication/health ports | Ungoverned auxiliary web console |

**No port number is universally "evil."** TCP/22, 5005, or 9090 may belong in specialized infrastructure—provided there is documented justification, AuthN/AuthZ, network restrictions, and logging.

## 4. Threat Model: What Risks Does Extra Software Introduce?

An unneeded daemon or network library expands the **attack surface** even before active exploitation:

- **Unneeded listening service:** adds protocol parsers exposed to scanning or exploitation wherever reachable.
- **Debug/management endpoints:** can leak environment variables, heap/memory, stack traces, or expose dangerous operations depending on config.
- **Remote administration daemons:** create credential/authentication paths outside approved platform access.
- **Unknown outbound clients/agents:** can beacon externally, ship unapproved telemetry, or assist exfiltration.
- **Unneeded process supervisors:** automatically respawn daemons killed during containment if config isn't cleaned.
- **Extra packages with CVEs:** drive patching churn and risk exploitation when invoked.
- **Abusable utilities:** `curl`, `nc`, shells, interpreters, and package managers aid post-exploitation tasks, though **their presence alone does not prove malice**.

### 4.1. Balancing Two Defensive Tracks

**Shrink execution capability:** strip unneeded daemons/packages, avoid auxiliary entrypoints, disable remote debug flags, and disallow `privileged` mode.

**Constrain impact if execution happens:** enforce network allowlists, non-root users, least capabilities, seccomp, read-only root filesystems, runtime detection, workload identity, and app authorization.

**Core point:** image scanning covers only half the risk—**runtime and network enforcement must close the loop**.

## 5. OCI Image Metadata: What to Inspect Before Running?

An OCI/Docker image defines **filesystem layers**, runtime config, and metadata. Key fields include:

| Field | Role | What to Check |
|---|---|---|
| `ENTRYPOINT` | Default executable launched at start | Invokes shell scripts, supervisors, or extra daemons? |
| `CMD` | Default arguments/command (overridable) | Enables debug or management flags? |
| `USER` | Default execution UID/GID | Defaults to root unnecessarily? |
| `EXPOSE` | Metadata declaring expected ports | Matches contract? (**Does not open firewalls**) |
| `ENV` | Default environment variables | Enables debug listeners or **hardcodes bundled secrets**? |
| `WORKDIR` | Default working directory | Appropriate path permissions? |
| Image layers/history | Trace of Dockerfile build steps | Installs extra packages or unverified download scripts? |
| Manifest digest | Immutable content-addressable reference | Releases pinned/attested by digest? |
| Labels / annotations | Owner/build/provenance metadata | Useful for inventory; **not cryptographic trust by itself** |

### 5.1. Inspecting Image Config Read-Only

```bash
# Assumes the image is already pulled in an authorized local Docker daemon.
docker image inspect registry.example.com/orders/api:approved

# View targeted config fields rather than dumping full JSON.
docker image inspect \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{json .Config.User}} {{json .Config.ExposedPorts}}' \
  registry.example.com/orders/api:approved

# Inspect layer instructions and sizes for an existing image.
docker image history --no-trunc registry.example.com/orders/api:approved
```

These are **observation commands**; `docker image inspect` never starts a container. Output formats vary across clients and image types, and `image history` omits exact details of **every file copied into a layer**—pair with SBOMs and filesystem inspection.

### 5.2. Metadata Is Not Runtime Truth

- `EXPOSE 8080` does not force the app to listen on 8080.
- An image omitting `EXPOSE 22` can still launch `sshd` on TCP/22 from a startup script.
- `ENTRYPOINT ["java", ...]` does not stop Java from binding **multiple sockets**.
- `USER 10001` can be overridden by deployment config.
- In a Kubernetes Pod with **sidecars**, the main app image metadata never describes the whole Pod.

**Inspecting metadata catches design drift early; it does not prove which ports are open at runtime.**

## 6. Base Images: Why Bloated Bases Are Hard to Govern

A general-purpose OS base image bundles software that **serves no runtime workload need**:

- SSH servers/clients, telnet clients, FTP daemons, or network debug utilities.
- Background daemons, init systems, cron, and process managers.
- Shells, package managers, compilers, and interpreters unnecessary at runtime.
- Auxiliary web servers, metrics agents, or stale database clients.
- Libraries carrying CVEs in the dependency tree, even if not all are reachable.

**Distinguish carefully:** having an `ssh` **client binary** on disk does not mean an `sshd` **server process** is running. Having a package manager installed does not mean it opens a socket. Assess **functionality, runtime invocation, and actual necessity**.

### 6.1. Strategies to Shrink Surface Area

1. **Multi-stage builds:** keep SDKs/compilers in build stages and copy only runtime artifacts forward.
2. **Minimal runtime images:** choose JRE over JDK when runtime/observability tools allow; use governed slim bases.
3. **Distroless or equivalent:** remove unneeded shells and package managers while planning controlled diagnostics and patching.
4. **Run as a non-root user**, setting minimal file permissions.
5. **Avoid reflexively enabling init/supervisors** when running a single service.
6. **Avoid packing multiple apps** into one container without strict justification.
7. **Pin digests, scan, and rebuild regularly**, because even lean bases acquire CVEs and stale runtimes.

### 6.2. Minimal Does Not Mean Invulnerable

- A single Go or Java binary can still bind unexpected network listeners and expose dangerous features.
- A shell-less image remains vulnerable to application or library flaws.
- Distroless hinders **ad-hoc live inspection**, making host/eBPF telemetry and controlled ephemeral debug flows essential.
- Base freshness and patch cadence matter more than raw megabytes saved.
- "Zero scanner CVEs" never proves the absence of backdoors or runtime misconfiguration.

## 7. `ENTRYPOINT`, `CMD`, and Startup Scripts: The Real Launch Point

A container normally starts as **PID 1 in its PID namespace** or under a runtime shim. Dockerfile `ENTRYPOINT`/`CMD` only provide defaults; Kubernetes `command`/`args` and runtime overrides can replace them.

### 7.1. Example Startup Launching an Unintended Daemon

```sh
#!/bin/sh
# Anti-pattern example for analysis ONLY; DO NOT use as an entrypoint.
service ssh start
java -jar /app/order-api.jar
```

This script attempts to start SSH before launching Java. If init scripts and privileges exist in the image, an auxiliary daemon starts silently even though Dockerfile reviewers focused on Java.

**Better design:** if no SSH daemon is required, **never install or start it**. Rely on authorized platform admin workflows—`kubectl logs`, audited `kubectl exec`, or observability pipelines with RBAC—rather than embedding SSH inside app containers.

### 7.2. Exec Form and Signal Handling

```dockerfile
# Clean pattern for a single-application container:
ENTRYPOINT ["java", "-jar", "/app/order-api.jar"]
```

Exec form avoids an unnecessary shell wrapper and delivers termination signals straight to the app per runtime rules. If a wrapper script **is genuinely needed**, end with `exec java ...` so no extra shell lingers as parent, while handling signals/cleanup cleanly.

### 7.3. When Is a Supervisor or Multi-Process Container Legitimate?

Specialized containers—network gateways, monitoring agents, or legacy multi-process appliances—genuinely need supervisors. Treat those as **documented exceptions**:

- Catalog every child process and port.
- Verify lifecycle, restarts, logging, and signal propagation.
- Never grant root or host networking unnecessarily.
- Assign owners, admission exemptions, and tailored runtime alerts.

**Do not flag every multi-process container as malicious**; evaluate against the approved contract.

## 8. `EXPOSE` Does Not Open Ports: Separating Publication Mechanisms

| Mechanism | Purpose | Makes Service Public Automatically? |
|---|---|---|
| Dockerfile `EXPOSE 8080` | Declares **metadata** of expected app port | **No** |
| `docker run -p 127.0.0.1:8080:8080` | Maps host loopback port to container port | Not exposed across external NICs directly, still subject to host networking/policy |
| `docker run -p 8080:8080` | Publishes on host per default bind and Docker/network config | Externally reachable if host firewalls/routes permit |
| `docker run -P` | Publishes all image-declared `EXPOSE` ports per Docker rules | **Can publish unintended port mappings** |
| Kubernetes `containerPort: 8080` | Metadata/docs for port naming, probes, and tools | **Does not create a Service or public exposure** |
| Kubernetes `Service` | Virtual endpoint/routing to selected Pods by Service type | Reachability depends on ClusterIP/NodePort/LoadBalancer and networking |
| `Ingress` / Gateway API | HTTP/TLS routing from gateway into services | Depends on controller, LB, TLS, and routes |
| `hostPort` | Binds container port onto the node host per CNI support | Can expose path bypassing Pod isolation via node |
| `hostNetwork: true` | Shares the node's network namespace | Widens boundaries sharply; restrict strictly |
| Process binds `127.0.0.1` | Accepts connections on **that network namespace's** loopback | Not reachable directly via Pod IP |
| Process binds `0.0.0.0` | Listens on IPv4 interfaces inside namespace | Requires NetworkPolicy/Service/firewalls to restrict callers |

### 8.1. Undeclared Ports Can Still Listen

If an application calls `bind(0.0.0.0:5005)` or JVM flags enable JDWP on 5005, the socket opens **even without `EXPOSE 5005` in the Dockerfile**. Likewise, `EXPOSE 8080` does not prove a process is actually listening.

**Evaluating "port exposure" requires combining:** live listeners + bind address + container/Pod network + publishing/Service/Ingress + network/firewall policies + authentication.

### 8.2. IPv6 and Dual-Stack

A process listening on `[::]:8080` can behave differently across IPv6/IPv4 depending on socket options (`IPV6_V6ONLY`), kernel settings, runtime, and CNI. Never inspect only `0.0.0.0` and ignore IPv6. In dual-stack cloud/Kubernetes environments, verify both routes and IPv4/IPv6 firewall rules.

## 9. Linux Namespaces: Who Sees Processes and Ports?

Linux container isolation relies on **PID namespaces, network namespaces, mount namespaces, cgroups, and Linux security modules**. They deliver bounded isolation—**not a VM or separate kernel**.

### 9.1. Network Namespace

A network namespace owns isolated interfaces, IP addresses, routing tables, and sockets. Inside an ordinary container, **`127.0.0.1` is not the host's loopback**.

Inside a **Kubernetes Pod**, regular containers **share a single network namespace**: sharing one Pod IP and loopback, able to call each other's sockets on `127.0.0.1`, while **unable to bind the exact same address/port/protocol twice** in that namespace.

### 9.2. PID Namespace

Containers inside one Pod **do not necessarily share a PID namespace** unless `shareProcessNamespace` or platform configs enable it. Consequently:

- An app container may **see a sidecar's TCP port** over shared loopback/network namespace.
- Yet `ps` inside the app container **hides the sidecar's PID** when PID namespaces remain separate.
- Investigators must inspect the **entire Pod**, not just `ps` in the primary container.

### 9.3. Host Networking and Privileged Modes

`hostNetwork: true` attaches the Pod to the node's network namespace, breaking the assumption that "loopback stays inside the Pod." `hostPID`, `privileged`, `hostPath` mounts, and broad capabilities similarly erode isolation.

**Never blindly assume "binding `127.0.0.1` is safe"** when `hostNetwork` is enabled or untrusted sidecars share the Pod namespace.

## 10. Inspecting Container Runtimes: What Processes Are Actually Running?

For authorized triage, start with **read-only inventory**:

```bash
# List containers in an authorized Docker environment.
docker ps --no-trunc

# Inspect container config, entrypoint, user, network mode, ports, and state.
docker inspect <approved-container-name>

# View process list reported by the Docker daemon for the container.
docker top <approved-container-name>

# Check port mappings managed by the Docker daemon.
docker port <approved-container-name>
```

These are **inspection commands**, yet access to the Docker daemon/socket carries **high host privileges**. Grant daemon access strictly to approved operators/tools; never mount the Docker socket into app containers "for easier visibility."

### 10.1. Inspecting Inside an Authorized Container

```bash
# Inside a lab container containing diagnostic utilities:
ps -eo pid,ppid,user,comm,args

# Listening TCP/UDP sockets; process names may require extra privileges.
ss -lntup

# Active TCP/UDP sockets reported by kernel via ss.
ss -tunap

# Inspect process command line when authorized.
cat /proc/1/cmdline
```

`cat /proc/1/cmdline` returns NUL-delimited text that may look concatenated and **command-line flags sometimes contain secrets**; never paste raw output into public logs. Minimal/distroless containers often **lack `ps`, `ss`, `cat`, and shells**—their absence proves nothing about open sockets.

### 10.2. Observer Effect of Exec Commands

`docker exec`/`kubectl exec` spawns a **new process inside the container**, meaning it mutates runtime state slightly unlike `inspect`/`top`. In production, prefer **node/eBPF telemetry, platform observability, and logs**, or tightly governed debug sessions. Avoid running ad-hoc tools that disturb the runtime under investigation.

### 10.3. Limited Visibility Permissions

`ss -p`, `lsof`, or reading `/proc/<pid>` may **omit process names/owners** due to Linux permissions, namespaces, or AppArmor/SELinux profiles. Missing process mapping does not mean a socket has no owner. Use authorized tools in the right namespace/node and handle outputs carefully.

## 11. Listeners, Sockets, and Outbound Connections: Cases to Distinguish

| Indicator | Example | Accurate Interpretation |
|---|---|---|
| TCP `LISTEN` on `0.0.0.0:8080` | Application API | Listening across namespace IPv4 interfaces; **does not prove Internet reachability** |
| TCP `LISTEN` on `127.0.0.1:9090` | Local metrics/debug | Reachable by sibling containers sharing the same Pod network namespace |
| TCP `LISTEN` on `[::]:8443` | IPv6 server socket | Inspect IPv4/IPv6 dual-stack socket behavior |
| UDP socket on port 53 | DNS resolver/forwarder | UDP lacks TCP `LISTEN` states; inspect bindings and purpose |
| TCP `ESTABLISHED` to DB | API → database | Active connection; does not verify every query is authorized |
| TCP `SYN`/attempts to external IP | Outbound connector | Correlate with DNS, workload role, and egress policy |
| Unix-domain socket | `/run/app.sock` | Not an IP port; carries risk via bind mounts and file permissions |
| `SO_REUSEPORT` / multi-worker sockets | Multiple PIDs sharing a port | Can be legitimate multi-worker design; verify owners |
| Short-lived / closed connections | Absent in point-in-time snapshot | Snapshots miss transient processes and ephemeral sockets |

### 11.1. Few Inbound Listeners Does Not Guarantee Safe Outbound Behavior

A container opening zero inbound ports can still **beacon out over HTTPS**, query cloud metadata, tunnel over DNS, or connect to unapproved targets if egress is open. Inventories must cover **connections and destinations**, not merely listening sockets.

### 11.2. Open Ports Might Not Belong to the App Image

A mesh sidecar proxy, runtime agent, CNI helper, or admission-injected container can open sockets inside the Pod. Process lists inside one PID namespace may hide sibling containers; correlate by **Pod UID, container ID, namespace, and node**.

## 12. Java/Spring Boot: Secondary Ports Frequently Overlooked

A single `java -jar app.jar` can spawn **one process opening multiple network endpoints**:

| Feature | Connection/Listener Potential | Control |
|---|---|---|
| HTTP/Tomcat/Netty server | App port, e.g., TCP/8080 | Restrict gateway ingress and enforce authentication |
| Spring Boot Actuator | Health/metrics/admin routes on app port or separate management port | Limit `exposure.include`, auth, and network reachability |
| Remote JDWP debugger | Debug listener when JVM debug agent enabled | **Disable in Production** absent strictly controlled exceptions |
| JMX remote | Management listener ports when remote JMX enabled | Never expose publicly; require TLS/auth if genuinely needed |
| Embedded H2 console | Web UI for test DB | Disable in Production |
| DevTools / live reload | Development tooling bringing extra capabilities | Never package dev mode in production images |
| Micrometer / Prometheus exporter | Metrics scraping endpoint | Allow only approved monitoring identities/networks |
| HTTP/gRPC/DB clients | Outbound connections | Enforce egress allowlists, TLS hostname validation, minimal credentials |

### 12.1. Never Rely on Process Count Alone

A single JVM process can bind `0.0.0.0:5005` when JDWP is enabled or spin up an embedded management server via library config. Hence:

```text
process count == 1
  DOES NOT IMPLY
listening ports == 1
```

### 12.2. Illustrative Spring Boot Configuration

```yaml
# application-prod.yml — illustrative; pair with real security controls.
server:
  port: 8080
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: "never"
spring:
  h2:
    console:
      enabled: false
```

This snippet **merely restricts exposed endpoints and disables the H2 console**. It **does not configure authentication**, stop Java from opening other sockets, or prevent callers from querying `/actuator/health` if network paths permit. Production setups must review **Spring Security, actuator sensitivity, management address/port isolation, ingress routing, and logging**.

### 12.3. Separate Management Ports Affect Health Probes

Binding `management.server.address=127.0.0.1` for a dedicated management listener stops **standard kubelet HTTP probes targeting the Pod IP** from reaching loopback. Pick appropriate probe designs (reachable management port with controls, `exec` probes if compatible, or app-port health routes) and verify with live CNI/sidecars—**never expose an admin port externally just to pass probes**.

### 12.4. Keep Secrets Out of Debug Output

JVM arguments, system properties, heap dumps, thread dumps, and Actuator env/config endpoints frequently expose tokens, database URLs with credentials, and internal topology. Restrict collection to **authorized admin channels**, apply masking and retention rules, and never expose them broadly.

## 13. Dockerfiles: Packaging Only Approved Software

A clean runtime Dockerfile for a pre-built Spring Boot artifact:

```dockerfile
# Illustrative: select an org-approved runtime base, scan it,
# and pin by digest in Production CI/CD.
FROM eclipse-temurin:21-jre

WORKDIR /app

# Omit SSH daemons, cron, extra package managers, or debug servers.
# Artifact was built, tested, and scanned in a separate pipeline stage.
COPY --chown=10001:10001 target/order-api.jar /app/order-api.jar

USER 10001:10001

# EXPOSE is metadata only; does not open firewalls or publish ports.
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/order-api.jar"]
```

**Design highlights:**

- Chooses **JRE over JDK** when JDK tools are unneeded at runtime.
- Avoids extra daemons or shell wrappers hiding background processes.
- Sets a **non-root UID/GID** and matching artifact ownership.
- Documents only app port `8080`, enabling zero out-of-contract debug/admin listeners.
- Keeps the runtime image small and inspectable.

**Important caveats:**

- `eclipse-temurin:21-jre` is a **mutable tag**; production pipelines must **pin immutable digests** on an approved base-update cadence.
- Even a slim JRE contains OS utilities and libraries; combine **SBOM + scanning + runtime verification**.
- `USER` alone never replaces Kubernetes `securityContext`, seccomp, capabilities, or network rules.
- The Java binary can still bind extra listeners via config, env vars, or JVM options—measure sockets **after startup**.
- Volume mounts with wrong permissions can break startup; test writable paths (`tmp`/logs/heap) under your runtime mode.
- Verify application compatibility and JVM options carefully for Java 21 against real builds.

### 13.1. Multi-Stage Build Concept

```text
Stage 1: builder
  JDK + build tools + source/tests
  → produce artifact, SBOM, test results

Stage 2: runtime
  approved minimal JRE + app artifact
  → non-root, zero build tools, single declared entrypoint
```

Never copy entire `/usr/bin`, package caches, or build workspaces from builder to runtime. **Multi-stage builds do not stop upstream tampering**: if the artifact was compromised before copying, the slim runtime image still ships compromised code.

## 14. Checking Packages, Filesystems, and SBOMs Pre-Release

A **Software Bill of Materials (SBOM)** inventories components/dependencies from builds and images. It helps catch:

- Unneeded server packages: `openssh-server`, `dropbear`, `inetd`, database engines, legacy web servers.
- Unapproved network diagnostic utilities.
- Vulnerable or unowned libraries.
- Unexpected dependency shifts between releases.
- Non-baseline runtimes or frameworks bundled directly by apps.

### 14.1. An SBOM Is Not a Running Process List

An SBOM showing `libcurl` or `openssh-client` **does not prove** the container launches an SSH server. Conversely, a static binary or app-embedded server opening sockets **may not appear cleanly** in OS package-manager databases.

Combine five visibility layers:

1. **Package/dependency inventory (SBOM)** from build artifacts.
2. **Filesystem/binary inspection** plus Dockerfile/entrypoint review.
3. **Static/config analysis** catching debug flags, startup hooks, and listener configs.
4. **Runtime process/socket/network inventory** in staging and Production.
5. **Continuous behavioral monitoring** catching post-deploy drift.

### 14.2. Different Scanners Answer Different Questions

| Tool / Check Type | Typically Detects | Does Not Prove Alone |
|---|---|---|
| Vulnerability scanner | CVEs, package versions, known exposures | Whether a daemon runs or is reachable |
| SBOM generator | Packages, libraries, provenance inventory | Dynamically fetched binaries or runtime malice |
| Dockerfile / IaC linter | `USER`, digest pinning, privileged flags, image policies | Actual sockets opened at runtime |
| Secret scanner | Hardcoded secrets across layers/filesystems/logs | Permitted outbound network paths |
| Image signing / attestation | Origin, builder identity, provenance under trust policy | Absence of app logic bugs or extra flags |
| Runtime process/network sensor | `exec`, sockets, process ancestry, outbound flows | Full app business logic or API AuthZ |

**Takeaway:** combining **pre-release image controls** with **runtime enforcement/detection** achieves true coverage.

## 15. Image Provenance: Who Built It and Was It Tampered With?

Ask not just "what packages are inside?" but **"which pipeline built this image, and is this the approved artifact?"**

Key controls:

- **Registry allowlist:** pull strictly from approved registries/repositories.
- **Digest pinning:** deploy by immutable `sha256` digest instead of mutable tags.
- **Signature / provenance attestation:** verify builds came from trusted builders/identities via Sigstore/cosign or equivalent.
- **SBOM attestation:** bind SBOMs cryptographically to the exact image digest.
- **SLSA / SSDF controls:** secure build environments, dependencies, artifacts, and signing credentials.
- **Admission policies:** reject unsigned or unapproved images in Kubernetes/deployment planes.
- **Continuous rebuilds:** refresh bases/dependencies regularly and re-sign new digests.

### 15.1. A Signed Image Can Still Run Unwanted Daemons

Signatures verify **origin/provenance against trust policy**, not functional security of bundled software. If a trusted pipeline accidentally bundles an SSH daemon or enables debug ports, the resulting image carries a valid signature. Pair provenance with **package, entrypoint, socket, and network policies**.

### 15.2. Controlling Tag Drift

Deploying `image: registry.example.com/api:latest` lets successive pulls fetch different contents, breaking SBOM correlation, log attribution, and exception tracking. Record **image digest, build ID, provenance, and config version** in telemetry.

## 16. Runtime Hardening: Limiting Blast Radius if Unknown Processes Appear

Unexpected network processes cause far greater harm when containers hold broad privileges. Core Linux container hardening includes:

- **Non-root UID/GID**, plus user namespaces / rootless modes where supported.
- **Drop all Linux capabilities**, adding back only explicitly justified ones.
- **`allowPrivilegeEscalation: false` / `no-new-privileges`** where supported.
- **Seccomp** restricting syscalls via an approved profile.
- **AppArmor / SELinux** profiles when supported by host/runtime.
- **Read-only root filesystem** with narrowly scoped mounts.
- **Disallow `privileged`, `hostPID`, `hostNetwork`, and risky `hostPath`** absent approved exceptions.
- **Never mount Docker/containerd sockets** or host credentials into app Pods.
- **Resource limits** on CPU, memory, and PIDs tuned to workloads.

### 16.1. What Do `NET_ADMIN` and `NET_RAW` Mean?

`CAP_NET_ADMIN` authorizes powerful network operations (routing, firewalls, interfaces) within namespace scope; `CAP_NET_RAW` permits raw/packet sockets under kernel rules. Ordinary business APIs rarely need either.

**Never grant `NET_ADMIN` or `privileged` merely so an app binds TCP/8080.** Linux lets unprivileged processes bind high ports (`>= 1024`) natively. If an app ever needs a privileged low port, prefer **proxy/LB port mapping** or tightly scoped mechanisms over broad capabilities.

### 16.2. Seccomp Is Not a Network Firewall

Seccomp filters syscalls rather than providing an **FQDN/TCP destination allowlist** in place of NetworkPolicy. A process permitted to call `connect()` still requires egress firewalls and identity policies to constrain peers. Likewise, **running non-root never stops binding high ports**.

### 16.3. Read-Only Root Filesystems Still Need Valid Writable Paths

Java and sidecars often need `/tmp`, cache/temp space, truststore generation, or logs. Design `readOnlyRootFilesystem: true` with bounded **`emptyDir` volumes and proper permissions**, rather than disabling hardening at the first startup failure.

## 17. Kubernetes Deployment: Baseline for a Java API

Illustrative reference deployment:

```yaml
# Simplified learning manifest; omits Service, Ingress, and NetworkPolicy.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      automountServiceAccountToken: false
      hostNetwork: false
      containers:
        - name: api
          image: registry.example.com/orders/api@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests: {cpu: "100m", memory: "256Mi"}
            limits: {cpu: "1", memory: "512Mi"}
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          readinessProbe:
            httpGet: {path: /actuator/health/readiness, port: 8080}
            initialDelaySeconds: 10
            periodSeconds: 10
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Mandatory adjustments before deployment:**

- Placeholder digest is invalid; substitute a built, scanned, signed, approved digest.
- `/actuator/health/readiness` must exist with proper health groups exposing no sensitive info; verify Spring Boot profiles and Actuator config.
- `automountServiceAccountToken: false` fits workloads needing **no Kubernetes API access**; otherwise bind a dedicated minimal-privilege ServiceAccount.
- Additional writable `emptyDir` paths may be required for JVM/runtime temp needs; test thoroughly.
- `containerPort` **never filters ingress**; it is not a firewall.
- Even with strict `securityContext`, Java can still bind TCP/5005 if misconfigured; enforce **NetworkPolicies and runtime sensors**.
- Ensure kubelet/ingress/monitoring probes work cleanly with NetworkPolicies rather than opening whole namespaces.
- Platform Pod admission policies may mandate `seccompProfile` at Pod or container level.

**Scope limit:** this baseline omits `PodDisruptionBudget`, `Service`, `HPA`, IAM/cloud secrets, TLS, `imagePullSecrets`, admission configs, and app-layer authorization.

## 18. Kubernetes NetworkPolicy: Constraining Listener Reachability and Egress

Even when an image contains only the intended binary, an app vulnerability can still open rogue sockets or hijack existing code paths. **Kubernetes NetworkPolicy** restricts which peers can reach unintended listeners and constrains outbound targets.

### 18.1. Default-Deny Within a Namespace

```yaml
# Test in staging/lab before rolling out to production.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This selects all Pods in the namespace and isolates both directions under **standard NetworkPolicy semantics**. Because allow rules are **additive (unioned)**, this policy does not cancel traffic allowed by another matching policy.

**Effective only when enforced by your CNI/dataplane.** The API server stores YAML even if the plugin lacks enforcement. Always verify via flow tests, not merely `kubectl get networkpolicy`.

### 18.2. Allowing Only Ingress Gateway In and Approved Targets Out

```yaml
# Illustrative: namespace and labels must match live deployment.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-allowed-flows
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Breakdown:

1. Policy governs `app=order-api` in `production`.
2. Ingress permits only matching gateway Pods in `ingress-system` to TCP/8080.
3. Egress permits `orders-db` **in the same namespace** on TCP/5432.
4. DNS egress targets matching Pods in `kube-system` on UDP/TCP 53.
5. Putting `namespaceSelector` and `podSelector` **in one `from`/`to` entry** requires both simultaneously (AND). Splitting into **two entries** creates OR logic, widening access far beyond intent.

**Practical caveats:**

- Label `k8s-app=kube-dns` may **not match** clusters using NodeLocal DNSCache or differently labeled CoreDNS deployments.
- Service/VIP NAT and CNI translation affect enforcement points; never assume identical `ipBlock` or selector behavior across all CNIs.
- Egress for IdPs, cloud secret managers, telemetry collectors, and object storage **is omitted here** and must be added per dependency inventory.
- The database Pod itself needs matching ingress policies if ingress-isolated.
- Kubelet/node probes and sidecar traffic must be checked against the live dataplane.
- Labels are control-plane metadata; lock down **RBAC, admission, and namespace governance** so arbitrary apps cannot claim gateway labels.

### 18.3. NetworkPolicy Does Not Remove Daemons

If `sshd` still runs behind a blocking NetworkPolicy, external exposure drops yet **the unnecessary daemon and its CVEs stay present**. Shared-namespace Pods, `hostNetwork`, or special CNI paths can alter reachability. Full remediation requires **removing unneeded software and processes** while keeping network policies as defense in depth.

## 19. Sidecars, Init Containers, and Service Meshes: Inventory the Full Pod

A Pod can run multiple containers:

```text
Pod order-api
  ├─ init container (prepares config then exits)
  ├─ app container (java -jar ...)
  ├─ service mesh proxy sidecar
  └─ telemetry/secret agent sidecar (if architecture requires)
```

Under standard Pod networking, containers **share one network namespace**. Therefore:

- A sidecar may bind a **local admin port** reachable from the app container over loopback.
- The app container may reach that port while unable to see the sidecar's PID when PID namespaces stay separate.
- A compromised container inside the Pod can hit unauthenticated local admin ports.
- Sidecar ports evolve across mesh/agent upgrades, requiring versioned baselines and owners.
- Init containers exit before the app starts, yet can **write shared volumes**, mutate configs, or alter startup; include them in supply-chain reviews.

### 19.1. Are Internal Mesh Ports Anomalous?

Not automatically. Mesh proxies open interception listeners, health, admin, and metrics sockets. Maintain contracts per **proxy type and version**:

| Listener Type | Valid When | Control Conditions |
|---|---|---|
| Traffic interception | Sidecar/gateway injected by platform | Not externally exposed; verified CNI/iptables/eBPF redirects |
| Local admin interface | Required by control plane/agent | Strict bind and auth per product; do not implicitly trust all Pod processes |
| Metrics listener | Authorized monitoring collector | Restricted sources, redaction, zero secrets exposed |
| Certificate / SDS interface | Delivers workload identities | Harden Unix socket permissions and identity checks |
| Unexpected debug listener | No approved owner | Investigate and disable/remove if unnecessary |

### 19.2. Sidecar Injection and Policy Drift

When mutating webhooks inject sidecars automatically, app image scans **never see** those sidecars. Inventory:

1. Final `PodSpec` **post-admission mutation**.
2. Digests and versions of injected sidecar images.
3. Runtime process/socket telemetry mapped to the **same Pod UID**.
4. CNI/mesh interception/redirection rules.
5. Credentials, volumes, and host capabilities held by sidecars.

**Never disable mesh sidecars haphazardly** just to cut process counts; if mTLS enforces peer authentication, dropping sidecars removes transport protection or breaks traffic.

## 20. Egress: A Container With Zero Listeners Can Still Reach the Internet

A background worker opening zero listening ports is not automatically harmless. It can:

- Connect to approved DBs/queues per contract.
- Call DNS, IdPs, or secret managers.
- Export logs and metrics.
- Or, if compromised, connect to **unauthorized external infrastructure**.

### 20.1. Dependency-Driven Egress Policy

```mermaid
flowchart LR
    APP["Order API / Worker"]
    DB[("Orders DB")]
    DNS["Approved DNS resolver"]
    IDP["Identity / secrets endpoint"]
    LOG["Telemetry collector"]
    OUT["Unapproved Internet"]
    APP -->|"TCP 5432"| DB
    APP -->|"UDP/TCP 53"| DNS
    APP -->|"HTTPS 443"| IDP
    APP -->|"Approved telemetry"| LOG
    APP -. "DENY according to policy" .-> OUT
```

Avoid writing blanket `allow egress 443 to 0.0.0.0/0` when threat models guard against exfiltration. Equally, never rely on domain rules if your CNI/firewall lacks trustworthy FQDN enforcement.

### 20.2. Egress Filtering Limitations

- Standard Kubernetes NetworkPolicy expresses **IP blocks, Pod/namespace selectors, and ports**, not native FQDN allowlists.
- Cloud APIs use shifting IPs; pair **private endpoints, IAM/resource policies, and egress gateways** as appropriate.
- DNS answers rotate; allowing DNS never restricts subsequent TCP targets by itself.
- Govern IPv6 independently on dual-stack networks.
- NAT and mesh redirection alter source/destination IPs across observation points.
- `hostNetwork` and privileged workloads need node/cloud enforcement beyond Pod NetworkPolicy.

### 20.3. Egress Does Not Replace App Authorization

Allowing network reachability to cloud object storage never limits which **buckets or accounts** an app accesses. Enforce **cloud IAM/workload identity, resource policies, encryption/DLP, request auditing, and egress filters** together.

## 21. Image Scanning and Runtime Behavior: Two Consecutive Rings of Defense

An integrated operational pipeline:

```mermaid
flowchart TD
    SRC["Source + dependencies"] --> BUILD["Hermetic/controlled build"]
    BUILD --> SBOM["SBOM + CVE + secret + config scanning"]
    SBOM --> POL{"Image policy approved?"}
    POL -->|No| REJ["Reject / fix build"]
    POL -->|Yes| SIGN["Sign + attest digest"]
    SIGN --> ADM["Admission verifies image + Pod config"]
    ADM --> RUN["Run container in controlled network"]
    RUN --> OBS["Observe processes, listeners, outbound flows"]
    OBS --> MATCH{"Matches approved runtime contract?"}
    MATCH -->|No| TRIAGE["Alert, classify, isolate if needed"]
    MATCH -->|Yes| BASE["Baseline + continuous monitoring"]
```

**This illustrates a target pipeline, not a single tool.** Smaller teams can start with SBOM + basic image policies + Kubernetes `securityContext` + essential runtime alerts, maturing scope over time.

### 21.1. Build-Time Controls

- Enforce owned, versioned/digest-pinned base images with active patch cadences.
- Lint Dockerfiles for unnecessary daemons and network utilities.
- Audit `ENTRYPOINT`/`CMD` and startup scripts for debug flags.
- Scan dependencies, SBOMs, and embedded secrets.
- Inspect image layer history and multi-arch manifests.
- Run automated tests against the **built release image**, not solely source code.
- Record provenance and cryptographically sign exact digests.

### 21.2. Deploy-Time Controls

- Admit only approved registries, digests, and valid signatures.
- Reject or strictly gate **`privileged`, `hostNetwork`, `hostPID`, excess capabilities, root UIDs, and hostPath/socket mounts**.
- Constrain namespaces, ServiceAccounts, and `imagePullSecrets`.
- Enforce NetworkPolicies, cloud firewalls, and TLS settings.
- Audit `JAVA_TOOL_OPTIONS`/`JAVA_OPTS` so JDWP/JMX cannot sneak in outside contracts.

### 21.3. Runtime Controls

- Monitor process `exec` and **socket `bind`/`listen`** events.
- Monitor outbound `connect`s, DNS destinations, and anomalous patterns.
- Alert on unexpected listeners appearing post-deploy or outside baseline.
- Correlate container ID, image digest, Pod UID, namespace, node, and owner.
- Separate **approved release rollouts** from anomalous runtime shifts.
- On suspected compromise, preserve logs/evidence and execute incident playbooks.

## 22. Runtime Detection: Watching Behavior Over One-Off `ps` Snapshots

Point-in-time `ps` or `ss` snapshots miss short-lived processes, transient sockets, or listeners triggered only by specific features. Runtime sensors observe kernel-level **`exec`, socket `bind`, TCP `connect`, DNS, filesystem, and capability events** where platform-supported.

### 22.1. Valuable Detection Signals

| Signal | Example Trigger | Proper Assessment |
|---|---|---|
| Unexpected process `exec` | Network daemon outside process allowlist | Could be valid agent or compromise; check parent and image digest |
| New listening port | Debug socket outside release contract | Verify namespace, bind address, and reachability |
| Repeated outbound connects | Unlisted destinations outside dependency graph | Correlate rollouts, SDK updates, DNS, and egress policy |
| Raw sockets / elevated capabilities | Process invokes unusual networking capabilities | Check workload role; legitimate for some network agents |
| Shell spawned in minimal app | Interactive shell in production app container | Verify authorized incident/debug session vs. intrusion |
| Altered startup/config files | New listener following volume/env edits | Check change management and audit logs |
| New sidecar/container | Unexpected Pod mutation | Check admission webhooks, deploy, and mesh version |

### 22.2. eBPF and Kernel-Event Telemetry

Runtime detectors frequently leverage **eBPF or kernel audit hooks** to collect behavior without bundling `ss`/`ps` inside app images (via cloud-native sensors or tools like Falco/Tetragon depending on platform).

**Never assume eBPF sees everything automatically**: visibility depends on kernel versions, privileges, CNI integration, sampling, ring-buffer drops, container ID mapping, and sensor rules. Harden sensors themselves too—never run unvetted privileged agents solely to hunt extra processes.

### 22.3. Version Your Runtime Baselines

Avoid naive alerts like "PID != 1" or "every outbound 443." Bind baselines to:

```text
service + environment + image digest + deployment revision
  + container name + Pod UID + allowed process identities
  + allowed local listeners + allowed outbound destination roles
  + exception/version + owner
```

When legitimate releases evolve, update contracts and tests rather than muting alerts permanently over one false positive.

## 23. Governance via Admission, Policy-as-Code, and Cluster Config

**Admission policies** block deployments exhibiting traits linked to rogue network processes:

- Images from unapproved registries or lacking valid digests/signatures.
- `privileged: true`, `hostNetwork: true`, or `hostPID: true` without explicit exemptions.
- `runAsUser: 0` or missing non-root controls.
- Capabilities beyond a narrow allowlist.
- Host-mounted Docker sockets or hazardous `hostPath` mounts.
- Container `command`/`args` diverging from approved runtime config.
- Production namespaces missing baseline NetworkPolicies or workload identity rules.

### 23.1. Admission Cannot Inspect Code Compiled Inside Images

A PodSpec policy **cannot see** embedded packages inside layers or JVM flags baked inside config files. Combine admission with **SBOM/image attestations and runtime behavioral verification**.

### 23.2. Release Policy-as-Code

Conceptual rule example:

```text
IF environment == production
  REQUIRE approved_image_digest
  REQUIRE non_root_execution
  REQUIRE drop_unnecessary_capabilities
  DENY privileged_or_host_network_unless_approved
  REQUIRE workload_network_policy
  REQUIRE process_listener_contract
  REQUIRE exception_owner_and_expiry
END
```

This snippet is **not runnable OPA/Gatekeeper/Kyverno syntax**. Real implementations must use engine-specific policies, start in audit mode, configure safe `failurePolicy` settings, and canary test so webhook faults do not halt all cluster rollouts.

### 23.3. Preventing Admission Bypasses

Audit control-plane authority:

- Who can edit admission configs, mutating webhooks, and validation policies?
- Who can deploy into un-governed namespaces?
- Who can launch raw Pods bypassing CI/CD deployment pipelines?
- Who can grant `hostNetwork`/`privileged` exemptions or spin up ephemeral debug containers?
- Who can change ServiceAccounts, Pod labels, or image references?

Even a strict CI pipeline can be bypassed if operators wield un-audited direct cluster-edit rights.

## 24. Network Namespaces, Host Firewalls, and Common Bypass Paths

### 24.1. `hostNetwork` and `hostPort`

Pods configured with `hostNetwork: true` or `hostPort` mappings can expose app sockets straight via **node networking**, bypassing expected Pod IP paths. Standard Kubernetes NetworkPolicy **does not guarantee identical enforcement** for host-networked traffic across CNIs.

Whenever a workload genuinely requires host networking (e.g., node agents or network appliances):

1. Document the owner and why Pod networking cannot suffice.
2. Bind addresses/ports with least exposure.
3. Enforce **host firewalls / cloud SG/NSGs** and peer authentication.
4. Minimize Linux capabilities and host mounts.
5. Monitor sockets/listeners and runtime behavior via node-aware telemetry.

### 24.2. Docker Socket and Runtime APIs

Mounting `/var/run/docker.sock` or containerd runtime sockets into app containers can grant broad host/container control depending on runtime settings. Treat this as **control-plane escalation**, far beyond "an extra port."

Never mount runtime sockets for health checks or process listing; rely on RBAC-governed platform telemetry agents and authenticated APIs.

### 24.3. Additional Exposure Vectors

- Ad-hoc NodePort/LoadBalancer Services bypassing architecture review.
- Ingress/Gateway routes inadvertently targeting debug services.
- Host-level reverse proxies forwarding to Pod loopback/sidecars.
- Pods sharing special components' network namespaces.
- Cloud firewalls filtering IPv4 while leaving IPv6 rules open.
- Mesh bypasses, direct Pod IP calls, or missing NetworkPolicies skipping ingress.

**Never treat `EXPOSE` as a real boundary:** trace full request graphs from every caller to every listener, including accidental routes.

## 25. Supply Chain and Layers: "Deleting a File" Does Not Always Erase It

Docker/OCI layers are immutable content-addressed archives. If an earlier Dockerfile `RUN` downloads a package, secret, or tool and a later `RUN rm -rf` removes it, the file disappears from the **merged runtime filesystem** yet its bytes remain embedded inside distributed **image layers**.

### 25.1. Anti-Pattern

```dockerfile
# DO NOT use this pattern to store secrets or sensitive tools.
FROM some-approved-base
RUN download-and-install-debug-tools
RUN rm -rf /opt/debug-tools
```

`download-and-install-debug-tools` is a **symbolic placeholder**, not a real command. The underlying trap is that **layer history** retains deleted artifacts.

### 25.2. Stronger Design

- Use **multi-stage builds** copying strictly required artifacts into the final image.
- When installing/removing temporary build deps in one `RUN`, understand layer boundaries and verify the final artifact.
- Never place **build secrets/tokens** into `ARG`/`ENV` or layers; use ephemeral build secret mounts and scan for leaks.
- Scan the **final digest** across both merged rootfs and historical layers where supported.
- Record provenance and perform clean rebuilds whenever unwanted components surface.

**"Binary absent from live rootfs"** is not equivalent to **"binary absent from shipped registry layers."** Verify both per risk model.

## 26. Distinguishing CVE Noise from Truly Hazardous Listeners

Scanners flag CVEs in network libraries; runtime detectors flag new listeners. Both demand **structured triage**.

### 26.1. Risk Prioritization Checklist

| Question | Significance |
|---|---|
| Is the component actually inside the deployed digest? | Verify via SBOM/digest; avoid stale image false alarms |
| Is the binary/library invoked or loaded? | Filters noise, though **never disproves every exploit path** |
| Which interface and port host the listener? | Determines local vs. remote reachability |
| Which network sources can reach it? | Check firewalls, Service/Ingress, NetworkPolicies, host paths |
| What authentication/TLS and permissions apply? | Assesses exploitation impact |
| Under what privileges does the workload run? | Root, `privileged`, capabilities, mounted secrets |
| Which data or egress paths exist? | Evaluates lateral movement and exfiltration risk |
| Is there an owner and safe rebuild/patch path? | Turns triage into remediation |

### 26.2. Avoid Over-Correcting Diagnostic Access

Stripping shells works nicely for stateless APIs, while specialized network appliances or vendor troubleshooting flows may legitimately require controlled inspection utilities. Weigh **operational need + exploitability + access guardrails**, gating exceptions with strict scopes and expirations.

### 26.3. VEX and Exploitability Context

**Vulnerability Exploitability eXchange (VEX)** documents when a CVE is **not applicable** in a specific build/context. However, VEX never excuses **out-of-contract processes or sockets**: CVE status and unapproved runtime network exposure are separate checks.

## 27. Low-Impact Kubernetes Investigation Workflow

With valid authorization and cluster context, start read-only:

```bash
# Inspect containers, images, labels, and securityContext in PodSpec.
kubectl get pod order-api-0 -n production -o yaml

# View status and recorded Kubernetes Events.
kubectl describe pod order-api-0 -n production

# Inspect NetworkPolicies in the namespace.
kubectl get networkpolicy -n production

# Inspect Services; never infer exposure solely from containerPort.
kubectl get service -n production

# Read authorized application logs.
kubectl logs order-api-0 -n production -c api --tail=200
```

**Notes:**

- `order-api-0` is illustrative; Deployments generate Pod names differently than StatefulSets—pull real names from authorized inventory.
- `kubectl get pod -o yaml` can reveal env references, annotations, and internal metadata; keep outputs inside authorized channels.
- `kubectl logs` can leak tokens if apps log carelessly; enforce redaction and retention.
- Runtime-spawned processes and sockets do not all appear in PodSpecs or Events.
- `kubectl get networkpolicy` reflects declared API state only; verify **live CNI enforcement** via tests.

### 27.1. When the Image Has No Shell

Do not rebuild production images solely to install `ss` or `ps`. Prefer:

1. Approved **runtime/eBPF/network telemetry agents**.
2. Authorized **ephemeral debug containers** under RBAC, image controls, and auditing.
3. **Node/network namespace inspection** following IR procedures, without granting apps host privileges.
4. Correlating **container logs, deployment manifests, flow records, and process events**.

Note that launching an ephemeral debug container **modifies runtime/Pod state**; authorize it formally and account for forensic impact rather than assuming it is purely read-only.

### 27.2. Node-Level Inspection Carries Its Own Risk

Inspecting `/proc`, network namespaces, or eBPF on worker nodes requires elevated rights. Restrict to owned, audited agents. **Never run `nsenter` or edit `iptables` on production nodes** casually just to answer routine inventory questions.

## 28. Designing Negative Tests and Safe Reachability Checks

Thorough testing proves not only that **TCP/8080 returns HTTP 200**, but also that **unapproved ports are unreachable** under NetworkPolicy and zero unauthorized processes appear at runtime.

### 28.1. Three Complementary Test Types

1. **Image checks:** scan SBOMs, layers, entrypoints, and configs for prohibited software.
2. **Runtime checks:** in staging, capture process trees and listening sockets at startup, under traffic, and across normal workflows.
3. **Reachability checks:** from both authorized and **unauthorized** callers, probe contract and non-contract ports to verify real firewall/policy verdicts.

### 28.2. Point-in-Time Snapshots vs. Lifecycle Observation

Debug listeners may activate only when feature flags flip or admin commands arrive. Observe across:

- Initial container/Pod startup.
- Post-readiness.
- Active business traffic (GET/POST/queue work).
- Config/certificate reloads and rolling updates.
- Approved feature-flag toggles.
- Error recovery and network failovers.

Tests must **never inject harmful load or attack payloads** into external infrastructure. Execute in staging or authorized lab workloads with synthetic data.

### 28.3. Why "Connection Refused" Alone Is Ambiguous

A failed probe to TCP/5005 could stem from:

- No process listening at all.
- Process bound only to loopback in a different namespace.
- Host or Pod firewall rejection.
- Broken DNS or routing.
- Unready service despite unenforced NetworkPolicy.

**Correlate runtime socket state + live NetworkPolicy enforcement + test caller identity** to verify which control actually blocked the path.

## 29. Acceptance Test Matrix

| Test Case | Expected Result | Evidence |
|---|---|---|
| Image approved by digest | Valid owner and provenance | Admission / build attestation |
| Image contains unneeded SSH server package | Rejected or remediated/exempted | SBOM + package inventory |
| Dockerfile starts auxiliary services | Reviewed and allowed only with justification | Dockerfile / entrypoint audit |
| Docker `EXPOSE` diverges from contract | Flags drift without assuming socket is open | OCI metadata + runtime snapshot |
| Java API opens expected TCP/8080 listener | Passes when in contract | Runtime socket inventory |
| Java API enables TCP/5005 debug listener | Fails release without approved exception | Runtime sensor + JVM flags |
| New process outside allowlist | Alerts/triaged with owner verification | `exec` event + process ancestry |
| Non-root image user | Container actually executes under expected UID | Container inspect + Pod `securityContext` |
| Out-of-policy `privileged`/`hostNetwork` | Admission rejects | Admission decision + PodSpec |
| Container omits runtime socket mounts | Zero unauthorized socket mounts | PodSpec / mount inventory |
| Pod ingress from gateway to TCP/8080 | Permitted | CNI verdict + app test |
| Pod in another namespace probes TCP/8080 | Denied unless explicitly allowed | Connectivity test + policy |
| Gateway probes out-of-contract TCP/5005 | Denied | Unreachable + drop event |
| API egress to DB TCP/5432 | Permitted when contracted | Flow logs + DB auth |
| API egress to unauthorized Internet | Denied | Egress policy + negative test |
| Valid API DNS egress | Permitted to actual resolver | DNS lookup + flow evidence |
| Unknown sidecar listener | Alerted and injection owner checked | PodSpec + runtime process/socket |
| NetworkPolicy present yet unenforced by CNI | Test fails → release blocker | CNI check + negative test |
| Pod uses IPv6 | Parity with IPv4 controls | IPv6 sockets, routes, policies |
| Read-only rootfs + writable `/tmp` | App runs cleanly without rootfs writes | Startup health + Pod config |
| Secret exposed in env or logs | Fails security gate | Secret scanner / controlled audit |
| Image rebuilt without unwanted daemon | Binary/daemon absent as required | SBOM/layer diff + runtime check |
| Rollout / rollback | Introduces no out-of-baseline listeners | Canary runtime evidence |
| Ephemeral debug session | Permitted strictly under RBAC/auditing | Admission / audit trail |
| Service/Ingress adds out-of-contract port | Blocked / gated for review | Resource diff + exposure test |

**No single check proves complete safety.** Every test record requires **expected + actual + policy evidence**, distinguishing lab environment failures from working security enforcement.

### 29.1. Sample Test Record

```yaml
# Illustrative staging test record, NOT deployment config.
test_id: CONTAINER-NET-PROC-011
workload: order-api
environment: authorized-staging
image_digest: sha256:<approved-digest>
expected:
  process_roles: [java-application]
  listeners:
    - {transport: tcp, port: 8080, bind: "0.0.0.0"}
  prohibited_listeners: [22, 5005, 9090]
  outbound: [database-5432, approved-dns, approved-identity]
observed:
  image_inventory_complete: false
  runtime_listener_snapshot_complete: false
  network_negative_tests_complete: false
result: PENDING
review_owner: platform-security
```

Prohibited ports here **match the illustrative contract only**, not a universal rule. Another service may legitimately expose 9090 for internal metrics when properly authenticated and segmented.

## 30. Practical Case: Java API Exposes a Debug Listener

### 30.1. Context

A team deploys a Java API container on Kubernetes:

```text
Public HTTPS Load Balancer
  -> Ingress Controller
  -> Pod order-api (Java HTTP 8080)
  -> Database (5432)
```

The image uses a slim JRE with no SSH server. In staging, however, a runtime detector flags **a Java process listening on TCP/5005** alongside TCP/8080.

### 30.2. Structured Investigation

Do not jump straight to "the image contains malware." Test plausible hypotheses:

- JVM launched with **JDWP agent options** via `JAVA_TOOL_OPTIONS`, `JAVA_OPTS`, Pod `args`, or wrapper scripts.
- Release pipeline accidentally packaged a **debug build profile**.
- An engineer left a debug sidecar/agent sharing the Pod's network namespace.
- Admission/sidecar injection introduced another listener.
- Pod-level telemetry misattributed a sibling container's socket to the Java process.

### 30.3. Boundary-by-Boundary Checks

1. **Image:** check digest, Dockerfile, entrypoint, SBOM, and provenance.
2. **Deployment:** inspect post-admission `PodSpec`, env/config references, and `securityContext`.
3. **Runtime:** inspect process tree, socket owners, bind addresses, namespaces, and startup events.
4. **Network:** check NetworkPolicy, Services/Ingresses, Pod IP/`hostNetwork`, and reachability from gateways and other Pods.
5. **Identity:** evaluate whether the debug endpoint could dump memory/secrets or run code.
6. **Logs:** correlate image digest, deployment revision, node, timestamp, and recent edits.

### 30.4. Remediation

- Strip **JDWP remote listeners** from staging/production configs unless an approved exception applies.
- When brief remote debugging is genuinely required, use an **authorized workflow** with tight network scoping, authentication, and strict expiration.
- Block out-of-contract ports in NetworkPolicy/firewalls rather than **merely deleting `EXPOSE`**.
- Add CI config checks catching debug flags plus runtime listener assertions.
- Re-verify post-redeploy across image metadata, socket snapshots, and negative tests.
- Audit secret exposure and access logs if the debug port was ever reachable from untrusted sources.

### 30.5. Key Lesson

Here, **the image carried zero extra daemons**, yet **the legitimate Java process itself opened an unauthorized network listener**. Package scanning or `ps` alone would miss it—visibility requires **application config + runtime sockets + reachability checks**.

## 31. Managing Exceptions for Legitimate Network Processes

Workloads such as **VPN agents, DNS forwarders, mesh sidecars, IDS sensors, or legacy management appliances** legitimately run multiple processes or require raw/host networking.

Record every exception with:

| Field | Rationale |
|---|---|
| Workload / image digest | Pinpoints exact approved artifact and deployment |
| Executable / process + command fingerprint | Identifies exact permitted binary/invocation |
| Listener / protocol / bind / allowed sources | Constrains network exposure |
| Outbound destinations | Prevents arbitrary egress |
| Capabilities / privileges | Bounds OS-level rights |
| Authentication / TLS | Secures admin/management endpoints |
| Business justification | Proves genuine functional necessity |
| Owner / approver | Assigns accountability |
| Expiration / review date | Prevents permanent exception sprawl |
| Monitoring / alerts | Detects configuration drift or abuse |
| Removal / replacement plan | Drives technical debt reduction |

**An exception never excuses wide-open egress or `privileged` mode.** You can permit one internal listener on a specific namespace/port while preserving non-root execution and tight network rules.

## 32. STRIDE Threat Modeling for Image and Runtime Network Processes

| STRIDE | Scenario | Conditions Enabling Risk | Mitigation |
|---|---|---|---|
| **Spoofing** | Rogue process impersonates admin service or sidecar | Process/port names trusted over strong identity | Image provenance, Pod/workload identity, TLS/mTLS, reviews |
| **Spoofing** | Outsider accesses debug listener | Reachable debug port lacking AuthN | Disable debug, network deny, authenticated debug workflow |
| **Tampering** | Startup script modified to start extra daemon | Mutable build pipeline, volumes, or entrypoints | Image signatures, immutable digests, RBAC, read-only rootfs, audits |
| **Tampering** | PodSpec, labels, or NetworkPolicy altered | Over-broad cluster admin / RBAC | Admission policies, change control, drift alerts |
| **Repudiation** | Unclear who introduced a new listener | Missing `exec`/socket telemetry and deploy correlation | Runtime audit, digest tracking, deployment correlation |
| **Information disclosure** | Actuator, JMX, or debug leaks secrets | Unauthenticated endpoint, missing access logs | Disable endpoints, require auth, redact logs, isolate network |
| **Information disclosure** | Zero-listener app exfiltrates data outbound | Wide egress allow-any or compromised app code | Egress policy, IAM/resource controls, anomaly detection |
| **Denial of Service** | Extra daemon exhausts CPU/ports or connection limits | Missing process/port budgets | Resource limits, listener inventory, firewalls/rate limits |
| **Denial of Service** | Overly tight policies break health checks or DNS | Missing dependency inventory | Staging tests, canary rollouts, positive/negative suites |
| **Elevation of privilege** | Container with host socket or `CAP_NET_ADMIN` abused | Excess capabilities or host mounts | Non-root, least capabilities, seccomp, host isolation |
| **Elevation of privilege** | `hostNetwork` container exposes debug port publicly | Missing host-level firewall restrictions | Block `hostNetwork`, host firewalls, admission guardrails |

### 32.1. Trust Boundaries

```mermaid
flowchart LR
    DEV["Source + CI builder"] --> REG["Signed image registry"]
    REG --> ADM["Admission / deployment"]
    ADM --> POD["Pod / container runtime"]
    POD --> NET["CNI + cloud network policies"]
    NET --> DEST["Approved / unapproved destinations"]
    ADMIN["Operator / Platform IAM"] -. "Change authority" .-> ADM
    ADMIN -. "Network policy changes" .-> NET
    SENSOR["Runtime telemetry"] -. "Process + socket events" .-> POD
```

Every boundary needs clear **change authority**, explicit trust criteria, and forensic evidence. If an attacker compromises CI builders or deployment credentials, they can slip out-of-contract daemons into images that are **technically validly deployed**.

### 32.2. Residual Risk

Even lean images and compliant process baselines still face **app logic flaws, unsafe deserialization, compromised libraries, and credential leaks**. Hardening and segmentation shrink impact, while **application security, patching, IAM, and SOC monitoring** remain essential.

## 33. Playbook When an Out-of-Contract Network Process or Socket Is Detected

### A — Triage and Attribution

1. Record **timestamp, cluster/namespace, Pod UID, container ID, image digest, node, and release revision**.
2. Confirm the live process/socket; distinguish app, sidecar, and host processes.
3. Capture bind interface, protocol/port, process ancestry, and **actual network reachability**.
4. Compare against the workload contract, active exceptions, last deploy, and admission mutations.
5. Check for **unusual outbound connections, admin/debug traffic, secret reads, or file modifications**.
6. Classify based on evidence: **approved change, accidental misconfiguration, suspicious activity, or confirmed compromise**.

### B — Containment

For high-risk findings, coordinate with the incident commander and platform owner:

- Block network reachability to the unexpected listener using **verified effective NetworkPolicies/firewalls**.
- Isolate potentially compromised workloads while balancing **evidence preservation** and volatile memory loss.
- Revoke/rotate tokens and credentials if exposure occurred or is suspected.
- Block unapproved image digests/configs at admission/deployment gates.
- If injected via sidecar/webhook, investigate **control-plane credentials** and sibling Pods.
- Avoid mass destructive changes across nodes/containers before securing minimal forensic evidence per procedure.

**Important caution:** applying a `default-deny` NetworkPolicy **does not guarantee blocking** if overlapping policies still allow traffic, the CNI skips enforcement, or the Pod uses `hostNetwork`. Confirm real blocking and check node/cloud firewalls.

### C — Remediation and Recovery

1. Fix the Dockerfile, dependencies, entrypoint, or config enabling the extra daemon/port.
2. Rebuild from clean controlled sources/bases; run scans, SBOM, and digest signing.
3. Roll out clean deployments under change control rather than patching files inside running Pods permanently.
4. Re-verify startup sockets/processes, valid business traffic, and negative network tests.
5. Audit IAM, Kubernetes RBAC, admission controls, and active exceptions.
6. Assess data/secret exposure and log trails if the unexpected listener was reachable.
7. Add regression checks, alerts, and post-incident reviews.

### D — Incident Closure Criteria

- Root cause established with verifiable evidence.
- Newly deployed image omits violating components (or carries an approved exception).
- Live runtime listener/process inventory matches contract.
- Unapproved network paths proven blocked at verified enforcement points.
- Application meets SLOs with healthy DNS, readiness, and telemetry.
- Impacted credentials handled; audits confirm zero lingering misbehavior.

**Never mark remediation complete simply by removing `EXPOSE`**, because application code can still open the socket.

## 34. Phased Rollout Without Causing Outages

### Phase 1 — Inventory Without Blocking

- Catalog image digests, base images, owners, Dockerfiles/entrypoints, and live Pod manifests.
- Collect runtime process/listener snapshots and flow telemetry over representative windows.
- Tag observed processes/ports as **approved, unknown, or prohibited**.
- Cover dev/staging/Production differences and existing exceptions.

### Phase 2 — Define Baselines

- Author process/network contracts per workload archetype.
- Strip unnecessary daemons during image builds.
- Specify image admission, `securityContext`, and ingress/egress policies.
- Map DNS, IdP, DB, telemetry, readiness, and backup dependencies.
- Set alert thresholds, owners, and approvers.

### Phase 3 — Shadow / Monitor in Staging

- Run built images under production-equivalent configs.
- Diff runtime process trees, listeners, and outbound flows against contracts.
- Test business APIs, readiness, logging, certificate rotation, autoscaling, and shutdown.
- Tune out false positives from legitimate sidecars, ephemeral helpers, or agents.
- Avoid failing releases blindly on unfamiliar process names; require evidence-backed policy verdicts.

### Phase 4 — Canary and Enforce

- Enable admission rules and baseline NetworkPolicies across targeted canary workloads/namespaces.
- Test **permitted and denied flows** from real network identities.
- Monitor 4xx/5xx rates, latency, DNS errors, crash loops, and policy drop verdicts.
- Block releases introducing verified **prohibited listeners** or policy bypasses.
- Roll back safely under change control—**never open allow-all ingress/egress** just to restore availability.

### Phase 5 — Continuous Operations

- Review base updates and dependency/CVE exposure routinely.
- Reconcile runtime behavior by image digest and release revision.
- Maintain contracts and expire stale exceptions.
- Alert on policy drift, unexpected sidecar injections, mutable tags, and privileged flags.
- Run incident response drills on your organization's cadence.

## 35. Common Misconceptions

1. **"An image runs processes while sitting in a registry."** Images are static artifacts; processes launch at runtime.
2. **"Having `openssh-client` means the container runs `sshd`."** A client binary differs completely from a server daemon.
3. **"No SSH daemon means nobody can reach the container."** Control-plane APIs, debug ports, and app endpoints remain accessible if exposed.
4. **"`EXPOSE 8080` opens a port to the Internet."** It is metadata; port publishing, Services, routing, and firewalls govern reachability.
5. **"Omitting `EXPOSE 5005` means the debugger isn't listening."** Applications bind ports independently of Dockerfile metadata.
6. **"Setting `containerPort` creates a Kubernetes Service."** Services, Ingresses, and NetworkPolicies are separate objects.
7. **"Binding `127.0.0.1` is always safe."** Sibling sidecars sharing a Pod network namespace and `hostNetwork` change loopback exposure.
8. **"One PID equals one TCP port."** JVM or Go binaries commonly bind multiple sockets.
9. **"Distroless guarantees zero backdoors."** Minimal runtimes still execute app logic and bundled dependencies.
10. **"Zero scanner CVEs means no unexpected processes."** Vulnerability scanners do not monitor runtime behavior.
11. **"Seeing `curl` in an SBOM proves exfiltration."** Attribution requires observed execution, destinations, timing, and context.
12. **"Zero listening sockets means zero network risk."** Compromised apps still initiate outbound connections.
13. **"Applying NetworkPolicy YAML guarantees CNI enforcement."** Always verify dataplane behavior via negative tests.
14. **"A `default-deny` NetworkPolicy overrides overlapping allow rules."** Standard NetworkPolicies use additive allow semantics.
15. **"Each container in a multi-container Pod gets its own localhost."** Standard Pods share one network namespace across containers.
16. **"`ps` inside the app container always shows sidecar processes."** Separate PID namespaces can hide sibling processes.
17. **"Blocking inbound TCP/22 makes keeping `sshd` harmless."** Unused packages/daemons keep CVEs and local attack surface around.
18. **"Running non-root prevents opening sockets."** Unprivileged users bind high ports (`>= 1024`) freely.
19. **"Seccomp replaces destination-IP firewalls."** Seccomp filters syscalls, not network destination allowlists.
20. **"`CAP_NET_ADMIN` is needed for Java web apps."** High-port APIs require no network admin privileges.
21. **"Removing shells always improves troubleshooting."** Pair minimal images with telemetry and governed debug workflows.
22. **"Running `rm` in a later Dockerfile layer erases bytes from the image."** Earlier immutable layers preserve deleted bytes.
23. **"Image signatures approve every bundled daemon."** Provenance proves origin, not compliance with runtime security policy.
24. **"Blocking bad destinations via NetworkPolicy replaces app AuthZ."** Apps and DBs still require authentication and authorization.
25. **"A clean `ss` snapshot proves a port never opens."** Transient or flag-driven listeners only appear under certain conditions.
26. **"Docker socket access is just log reading."** Daemon APIs grant extensive host/container control.
27. **"Platform-injected sidecars need no scanning or audits."** Sidecars are images/processes that open sockets and hold credentials.
28. **"Connection errors prove NetworkPolicy blocked the port."** DNS, Service, routing, or TLS failures produce errors too.
29. **"Testing IPv4 alone is sufficient."** Dual-stack IPv6 listeners can expose separate paths.
30. **"Installing SSH inside production containers is normal for debugging."** Use authorized platform observability and controlled debug channels instead.

## 36. Self-Check Questions and Exercises

**Q1.** Why is saying "the image is running `sshd`" technically inaccurate? How do images and containers differ?

**Q2.** Distinguish the `openssh-client` package, `openssh-server` package, `sshd` process, and TCP/22 listener. Which evidence proves each one?

**Q3.** Why doesn't Dockerfile `EXPOSE 8080` publish a port, and why can an un-`EXPOSE`d listener still become reachable?

**Q4.** In a Kubernetes Pod with a Java app and mesh sidecar, why can the app hit `127.0.0.1:<sidecar-port>` yet fail to see the sidecar's PID via `ps`?

**Q5.** An image runs only one Java process. List five distinct network listeners or connections it could still maintain.

**Q6.** Compare SBOM generators, vulnerability scanners, image signatures, admission policies, and runtime socket detection. Which controls cannot substitute for which others?

**Q7.** In Spring Boot, why should Production disable the H2 console and restrict Actuator endpoints? What controls are still needed beyond `management.endpoints.web.exposure.include`?

**Q8.** Why can binding a management listener to Pod loopback cause kubelet HTTP readiness probes targeting the Pod IP to fail?

**Q9.** A `default-deny` NetworkPolicy was applied, yet a debug port stays reachable. Provide at least six plausible explanations.

**Q10.** How does placing `namespaceSelector` and `podSelector` in a single peer item differ from splitting them into two separate items?

**Q11.** Why does a container with zero inbound listeners still require egress policies and cloud IAM?

**Q12.** Explain the benefits and limitations of `runAsNonRoot`, `readOnlyRootFilesystem`, `drop: ALL`, and `seccompProfile: RuntimeDefault`.

**Q13.** Why should `CAP_NET_ADMIN` not be granted to an API merely serving TCP/8080?

**Q14.** A Dockerfile fetches a tool in layer A and removes it in layer B. Why can layer audits still detect bytes of that tool?

**Q15.** An image carries a valid pipeline signature yet opens an out-of-contract debugger at runtime. Which layered defenses catch and contain that risk?

**Q16.** Distinguish a process **listening**, a socket being **reachable**, and a caller being **authorized**. Give one example where each condition fails independently.

**Exercise A — Process/Network Contract:** write contracts for a Spring Boot API, background worker, and metrics sidecar specifying expected processes, inbound listeners, outbound roles, TLS, owners, and exception rules.

**Exercise B — Dockerfile Review:** audit a lab Dockerfile built atop a full OS base, using a shell launcher, and declaring `EXPOSE 22 8080 5005`. Propose a minimal runtime image, daemon/debug removal, and test plan without running risky services externally.

**Exercise C — OCI/SBOM:** on a self-owned image, collect `docker image inspect`, image history, and an SBOM, then compare against runtime process/socket snapshots. Note explicitly what **cannot be concluded** from each source.

**Exercise D — Kubernetes Policies:** in an authorized staging cluster, deploy demo Pods/namespaces using default-deny NetworkPolicy plus narrow allows for gateway → API TCP/8080, API → DB TCP/5432, and required DNS. Test both permitted and unauthorized Pods.

**Exercise E — Java Debug:** design a negative test detecting rogue JDWP/JMX listeners in release builds, separating image config, JVM options, process lists, listening sockets, Service/Ingress config, and network reachability.

**Exercise F — Egress:** model a worker needing only queue, DNS, and metrics access. Design egress segmentation, identity/resource controls, and alerts if the worker initiates out-of-contract Internet calls.

**Exercise G — STRIDE:** review a cluster with CI image builds, private registries, mutating admission webhooks, mesh sidecars, and runtime sensors. Map bypass paths if attackers gain rights to alter image tags, Pod labels, or privileged workloads.

**Exercise H — Incident Response:** assume the SOC detects a container binding TCP/9090 and opening HTTPS to an unapproved target. Build a checklist covering evidence preservation, false-positive vs. compromise triage, containment, clean rebuild, and pre-release verification.

## 37. Summary

**Controlling images with unnecessary network processes** goes far beyond scanning `EXPOSE` lines or counting OS packages. **An image is a static artifact**, while **processes, sockets, and flows happen at runtime**. An image holding an extra daemon may never start it; conversely, one legitimate Java process can quietly open a debug port or exfiltrate outbound data outside contract.

Effective engineering combines: defining **process/network contracts** per workload; inspecting **base images, `ENTRYPOINT`/`CMD`, packages, layers, SBOMs, and provenance**; shrinking runtime footprints via **minimal images and multi-stage builds**; hardening with **non-root users, least capabilities, seccomp, read-only filesystems**, **Kubernetes admission, NetworkPolicy, and cloud firewalls**; and continuously monitoring **`exec` events, socket binds, and outbound traffic** correlated to image digests and Pod identities.

Never equate **"no declared port"** with **"no listener,"** or **"port unreachable"** with **"extra software removed."** In cloud/Kubernetes environments, account for **shared Pod network namespaces, sidecars, `hostNetwork`, Services/Ingresses, IPv6, DNS, and egress**. Above all, verification must prove simultaneously that **legitimate traffic succeeds, unauthorized paths are blocked, and live runtime behavior stays aligned with baseline**.

**Further reading:** Open Container Initiative (*OCI Image Specification*, *OCI Runtime Specification*); Docker documentation (*Dockerfile reference*, *EXPOSE*, *ENTRYPOINT*, image layers, security/rootless mode); Kubernetes documentation (*Pods*, *Container Lifecycle*, *NetworkPolicy*, *Security Context*, *Pod Security Standards*, *Ephemeral Containers*); Linux kernel documentation on namespaces, capabilities, seccomp, cgroups, and eBPF; NIST SP 800-190 (*Application Container Security Guide*); NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-218 (*Secure Software Development Framework*); SLSA supply-chain security framework; SPDX/CycloneDX SBOM specifications; Sigstore/cosign provenance guidance; OWASP Docker Security, Kubernetes Security, SSRF, and API Security guidance; official Spring Boot Actuator, OpenJDK JDWP/JMX docs, and deployed CNI/runtime detector documentation.
