# Docker Socket and Host Control From Inside a Container

## Objectives and Context

In the **Container Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, we focus on safely packaging applications into images, running them in containers, and using networking and volumes securely. Namespaces, cgroups, capabilities, seccomp, and filesystem policies can reduce the privileges of **processes inside a container**. However, none of those mechanisms protect the host if a container is granted **control over the Docker Engine** via the Docker socket without strict authorization controls.

The **Docker socket** is typically the Unix domain socket endpoint `/var/run/docker.sock` for Docker Engine on Linux. The Docker CLI, Compose, dashboards, and operational tools send commands to the **Docker daemon (`dockerd`)** over the Docker Engine API. Any process that can connect to the socket and is accepted by the daemon can request operations the daemon is permitted to perform: listing or creating containers, configuring mounts, networks, volumes, images, or other administrative tasks. With a **rootful daemon**, this broad control can translate into **root-equivalent privileges on the Docker host**.

Therefore, the core question is not “is the container already running non-root?”, but rather: **“Can this process call the API of a privileged daemon, which operations does the API permit, and who controls those requests?”**

### Learning Outcomes

After this lesson, you will be able to:

1. Trace the path **Docker client → Docker API endpoint → Docker daemon → host resources**, contrasting it with normal applications that only use container networking.
2. Understand that a Unix socket is a **control channel**, not merely a data file you read with `cat`.
3. Analyze why giving the socket to a container on a **rootful Docker Engine** can collapse the container–host security boundary.
4. Explain why `-v /var/run/docker.sock:/var/run/docker.sock:ro`, `read_only: true`, non-root `USER`, or `no-new-privileges` **do not restrict API rights** once a process can connect to the daemon.
5. Distinguish local Docker sockets, TCP Docker APIs, SSH/TLS contexts, `docker` group membership, rootless Docker, and `userns-remap`.
6. Identify common socket-exposure scenarios: CI runners, build agents, automation tools, dashboards, reverse proxy discovery, monitoring, backup sidecars, or web endpoints spawning containers.
7. Propose safer operational patterns: **do not mount the socket**, isolate daemons/runners, mediate operations through policy-enforcing dedicated services, restrict the API, enforce identity/authorization, audit, and protect credentials.
8. Perform **read-only host checks**, audit Compose files, and run an offline API authorization simulation without touching a real daemon.
9. Build a detection, monitoring, and incident-response checklist when a suspicious container or CI job previously received Docker socket access.

> **Core Thesis:** Containerization does not act as a host security boundary when an application inside the container is granted control over a rootful Docker daemon. Bind-mounting the socket is **delegating privileged API authority**, not merely “reading a file”; mounting the socket `:ro` does not make the Docker Engine API read-only.

## 1. Docker Engine Uses a Client–Server Model

The Docker CLI does not execute all kernel container operations directly itself. It sends API requests to a Docker daemon responsible for managing images, containers, volumes, networks, builds, and runtime state. Compose also communicates with the Docker Engine API via its client/backend.

```mermaid
flowchart LR
  ADMIN["User / CI / application"] --> CLI["Docker CLI / Compose / SDK"]
  CLI -->|"HTTP API via Unix socket<br/>or SSH / HTTPS"| DAEMON["Docker daemon: dockerd"]
  DAEMON --> RT["containerd / OCI runtime"]
  RT --> NS["Container processes<br/>namespaces + cgroups"]
  DAEMON --> FS["Host storage<br/>volumes + bind mounts"]
  DAEMON --> NET["Host networking<br/>bridges + port forwarding"]
```

### 1.1. Three Components to Distinguish

| Component | Example | Role |
| --- | --- | --- |
| **Docker client** | `docker ps`, `docker compose up`, API SDK | Requests operations |
| **API endpoint** | Unix socket `unix:///var/run/docker.sock`, SSH endpoint, or HTTPS endpoint | Transport channel for requests |
| **Docker daemon** | Rootful or rootless `dockerd` on the Docker host | Validates/processes requests and controls resources |

The Docker client **does not have to** run in the same namespace or even on the same machine as the daemon. If a laptop CLI targets a remote Docker context, command effects happen on the **remote daemon host**, not the laptop. When a container receives the host daemon's socket, processes inside that container become **another Docker API client**.

### 1.2. A Unix Domain Socket Is Not a Configuration File

On many rootful Linux installations, the socket appears at:

```text
/var/run/docker.sock
```

`/var/run` may be a symlink to `/run`; the exact path depends on OS, Docker Desktop, rootless mode, and daemon configuration. A Unix domain socket is an IPC communication object on the filesystem with owner/permissions controlling **who may connect**. It does not store a container list or database like a regular file you open and read line by line.

Once a client **connects successfully**, it can send Docker Engine API HTTP requests. One Unix socket carries both informational queries **and** daemon state-changing calls. **API authorization** and daemon privileges—not the `.sock` filename—determine what happens.

```text
Client                             Docker daemon
   |                                      |
   |  CONNECT Unix socket                 |
   |------------------------------------->|
   |  GET /... (observe)                  |
   |------------------------------------->|
   |  HTTP response                       |
   |<-------------------------------------|
   |  POST /... (mutate state)            |
   |------------------------------------->|
   |  API executes with daemon rights     |
   |<-------------------------------------|
```

API paths in this diagram are intentionally omitted because it is a **privilege-flow diagram**, not a guide to invoking privileged operations on a real host. Permission to open the socket means evaluating the **entire API surface** reachable by the client.

### 1.3. The Socket and Container Namespaces Are Separate Layers

Normal containers do not automatically receive access to the host socket. A Docker service that only serves business HTTP requests or accesses provisioned volumes **does not need** the Docker socket. Only when an operator deliberately mounts the socket, supplies remote daemon credentials, or grants equivalent access does the workload gain control over the Engine.

This is the boundary between the **data plane** and the **control plane**:

- **Data plane:** handles requests, queries databases, reads/writes scoped files, executes business logic.
- **Control plane:** creates/starts/stops/reconfigures containers, attaches host mounts, manages images, networks, volumes, and infrastructure resources.

Never give an application handling untrusted inputs access to the control plane merely because its author wants to call `docker ps` or spawn workers directly.

## 2. Why Is the Docker Socket Especially Dangerous with a Rootful Daemon?

Traditional Docker Engine runs its daemon with elevated host privileges to manage containers, filesystems, and host networking. Docker Documentation warns that only **trusted users** should control the daemon because powerful capabilities such as **bind-mounting host directories** can expose host files.

### 2.1. Risk Reasoning Flow

A typical control-flow assessment:

```mermaid
flowchart TD
  A["Compromised app / dependency<br/>inside container"] --> B{"Can it connect to<br/>Docker daemon API?"}
  B -- "No" --> C["Attacker remains constrained<br/>by isolation and workload permissions"]
  B -- "Yes, broad API rights" --> D["Issues container / mount requests"]
  D --> E["Rootful Docker daemon<br/>executes privileged operations"]
  E --> F["Can impact host, files,<br/>networking, volumes, and other containers"]
```

An essential condition: **the process must have permission to connect to the socket and the API requests must be allowed**. Seeing the socket file inside a container does not guarantee the current user can open it; check permissions, UID/GID, Unix socket ACLs, and authorization. Still, **if a client controls an unrestricted rootful daemon**, impact can extend far beyond the initial container's namespace.

### 2.2. Potential Categories of Impact

| Granted API Capability | Potential Impact |
| --- | --- |
| List and inspect containers | Leaks topology, image versions, env/labels, mounts, internal endpoints |
| Read container logs | Leaks business data or secrets accidentally logged by apps |
| Create/start containers | Alters running workloads and execution configs on the Docker host |
| Specify host bind mounts | Instructs the daemon to expose host paths not mounted in the original container |
| Manipulate volumes | Reads, alters, or destroys other data managed by the daemon |
| Manage networks/ports | Alters routing, published ports, and service reachability |
| Manage images/builds | Replaces artifacts or introduces new executable code into workloads |
| Stop/remove containers | Causes service outages and loss of ephemeral state |

This is a **consequence model for risk assessment**, not hands-on lab steps. You do not need to prove it by launching privileged containers or mounting the host root filesystem; Docker docs already establish this as high-privilege control needing protection.

### 2.3. How This Differs from Traditional Container Escapes

In many container escapes, an attacker must exploit a kernel/runtime bug or namespace misconfiguration to cross boundaries. With a mounted socket lacking narrow API authorization, the attacker **needs no kernel exploit**; the application was validly authorized to instruct the daemon to perform privileged tasks.

This is a **control-plane authorization risk**, not necessarily a flaw in Docker isolation. Kernel/seccomp patching remains necessary, yet **does not fix overly broad socket delegation**.

### 2.4. Why Is It Described as “Root-Equivalent”?

On a **rootful Docker Engine unconstrained by additional policies**, full API access typically lets a controller instruct the daemon to launch workloads with privileges and mounts unavailable to normal containers. Because the daemon administers host filesystems and other containers, that can yield host-administrative-equivalent impact.

This describes **privilege reach**, not a guarantee of identical behavior across all platforms: rootless Docker, Docker Desktop's VM, authorization plugins, user namespace policies, OS security modules, and managed environments alter limits. Yet **never use a platform-specific quirk to justify treating a raw socket on a rootful production host as safe**.

## 3. Mounting `/var/run/docker.sock` Into a Container Changes the Trust Boundary

A Compose service might look like:

```yaml
# ANTI-PATTERN: for risk identification only, DO NOT run this file.
services:
  dashboard:
    image: example/dashboard:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

**This is not an approved Compose file to deploy**: it uses a placeholder image and grants broad socket access to a service. In real projects, equivalent configs appear in monitoring dashboards, container-management UIs, auto-updaters, build agents, or job-spawning services.

### 3.1. Mounting a Socket Differs from Bind-Mounting Regular Data

Bind-mounting a config file `./config.yaml:/app/config.yaml:ro` primarily lets the process **read bytes from that file**. Mounting a **socket** lets the process **connect to another server**. Once connected, HTTP requests sent over the socket execute whatever the server/daemon permits.

```text
Regular ro bind file:
   container --read()--> bytes of the file

Docker socket ro bind:
   container --connect()--> HTTP request --> Docker daemon
                                     │
                                     └--> operations on the Docker host
```

Mount flags govern filesystem modifications to the mount/file object; **they do not parse the Docker Engine API** to filter out state-changing HTTP methods.

### 3.2. `:ro` Does NOT Make the Docker API Read-Only

A deceptive configuration:

```yaml
# STILL HIGH RISK — for analysis only, DO NOT launch.
services:
  monitoring:
    image: example/monitor:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

The `:ro` suffix makes the **bind mount read-only** at the filesystem layer. However, the mounted object is a **Unix socket**, and any process able to connect can still send Docker API requests to create/modify/delete objects unless the daemon enforces restrictive authorization. Therefore:

> **Filesystem read-only ≠ Docker API read-only.**

Achieving **read-only API access** requires an actual enforcement point inspecting routes, methods, and resources—such as a rigorously designed/tested gateway/proxy or a compatible Docker authorization mechanism. Even “read-only API access” can **leak sensitive data** via metadata/logs, so read-only never equals zero risk.

### 3.3. `read_only: true` Does Not Mitigate Socket Risk

```yaml
# ANALYSIS ONLY — still unsafe while raw socket is mounted.
services:
  monitor:
    image: example/monitor:1.0
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

`read_only: true` limits writes to the **container's own root filesystem**; `cap_drop: ALL` strips process Linux capabilities; `no-new-privileges` blocks certain privilege-gain paths. Those controls help **for standard containers**, yet **do not narrow the daemon's administrative power** once a client connects to the socket.

If a non-root process **lacks permission to open the socket**, it may be blocked from calling the API. That is a real barrier, yet changing group/ACL rights or switching to a permitted UID immediately reopens the broad delegation. **Never downgrade a design's risk rating merely because one test user happened to receive `Permission denied`.**

### 3.4. Having or Lacking the Docker CLI Inside the Image

A container **does not need** the `docker` binary to access the Docker Engine API. Any HTTP client or library capable of talking over a Unix domain socket with connection rights is a potential Docker API client. Conversely, having the `docker` CLI installed **grants zero daemon privileges** if no socket/context/credentials are supplied.

Therefore “removing the Docker CLI from the container” removes a convenient tool, **but is not a security boundary** if the socket remains accessible.

### 3.5. Audit Sockets Mounted at Alternative Paths Too

Not every exposure reads literally:

```yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

Configs can pick a different container target:

```yaml
# ANTI-PATTERN for analysis: Docker API is still the exact same raw socket.
volumes:
  - type: bind
    source: /var/run/docker.sock
    target: /tmp/engine-control.sock
    read_only: true
```

Always check the **host mount source**, not just grepping for `/var/run/docker.sock` as a target. A container can talk to the Unix socket via `DOCKER_HOST=unix:///tmp/engine-control.sock`; API rights do not shrink because the socket's path inside the container changed.

### 3.6. Indirect API Socket Features

The Compose Specification and certain runtimes can offer features giving a service **container engine API socket access** without a traditional `volumes` bind entry (for example `use_api_socket` in supporting implementations). Audit all flags and **actual granted permissions**, not just `volumes`.

If software claims “needs the Docker socket to pull images” or “to check container status,” clarify **which exact API operations** it needs, against which daemon, and whether a **lower-privilege** delegation pattern exists.

## 4. User Permissions, the `docker` Group, and Environment Layers

### 4.1. Owner and Unix Group Permissions

On many rootful Linux Docker Engine installs, the socket is owned by root and a special group `docker`, with permissions allowing group members to connect. Consequently, **the `docker` group is highly privileged**—explicitly treated in Docker Documentation as granting root-equivalent host authority when a rootful daemon executes admin requests.

Read-only metadata check example:

```bash
# On Linux host, not inside a container:
ls -l /var/run/docker.sock
stat -Lc 'type=%F owner=%U group=%G mode=%a' /var/run/docker.sock
id
id -nG
```

This illustrates a Linux host with the socket at that default path. Results differ on rootless Docker, Desktop, ACL-customized systems, or when the daemon is stopped. Never treat one numeric mode as a universal “correct value.”

### 4.2. Never Add Users to the `docker` Group Carelessly

Adding a user or service account to the `docker` group gives processes under that identity power to drive the rootful daemon. That is not “merely skipping `sudo`”; it is **granting administrative infrastructure privilege**.

Specifically:

- Never add a user running an external-facing web server to the `docker` group just to spawn jobs conveniently.
- Never give CI runners executing untrusted pull-request code access to a daemon shared with production.
- Never change socket permissions to `0666` or add world-writable ACLs to bypass `Permission denied`.
- Never mount the Docker socket into a container **merely** so an app can inspect another service's name/version; pass business APIs or scoped metadata instead.

Docker Documentation covers running the Docker CLI as a non-root user alongside rootless setups. Always distinguish a **non-root Docker client driving a rootful daemon** from a **genuinely rootless daemon**.

### 4.3. `USER 10001` Does Not Protect If That User Can Still Open the Socket

```dockerfile
# Sound pattern for an ordinary application:
USER 10001:10001
```

`USER` lowers process rights for many OS operations. Yet if the operator simultaneously configures UID/GID/ACLs allowing that user to open a rootful Docker socket, the process regains a path to **delegate privileged daemon actions**. Evaluate both client permissions **and** server authority.

Conversely, if the user cannot connect and socket permissions block it, that block is an effective control—**do not break it** by adding groups, `chmod 666`, or switching to root.

### 4.4. Rootless Docker: Reduces Scope, Does Not Eliminate Risk

In **rootless mode**, the Docker daemon and containers run under an unprivileged identity inside the host user namespace. The socket typically lives at:

```text
$XDG_RUNTIME_DIR/docker.sock
# Typical example: /run/user/<UID>/docker.sock
```

An actor controlling a rootless daemon is generally far more constrained regarding host privileges than with a rootful daemon. Even so, a client with full API access can manage all containers/data/resources **belonging to that daemon/user**, read files that user can read, disrupt that user's workloads, or halt services. Rootless **does not make the socket a safe public endpoint for every container**.

**Rootless Docker differs from `userns-remap`:** With `userns-remap`, containers map UID 0 to a low-privilege host UID, yet **the Docker daemon still runs as root**. It does not render a raw rootful Docker socket harmless. Verify the **exact daemon/context** before stating protection claims.

### 4.5. Docker Desktop and Windows Containers

On Docker Desktop for Windows/macOS, Linux Docker Engine typically runs inside a VM and socket connections pass through Desktop's forwarding/integration layer. Host-side socket paths may not directly represent a native Linux host's rootful Unix socket. Control over the **Docker Desktop VM, containers, host file shares, credentials, and integrations** remains sensitive.

Windows containers may use a **named pipe** or different API endpoint mechanism; never copy Linux `/var/run/docker.sock` instructions verbatim to Windows as standard. Evaluate host OS, Desktop/daemon backend, named-pipe ACLs, file sharing, and the controlling user's rights.

## 5. Real-World Scenarios That Commonly Over-Grant Docker Socket Access

Some tools legitimately need Docker metadata or container orchestration. Yet **needing partial operations** does not justify granting **unrestricted daemon control**.

### 5.1. Monitoring and Container Discovery

Suppose a dashboard wants to list container names, `running/healthy` status, published ports, or Docker labels. Mounting the raw Docker socket into that dashboard means an RCE flaw in the web UI or a malicious dependency turns it into a **privileged Docker API client**.

Alternatives:

- Use **metrics exporters/scoped daemon metrics endpoints** without exposing the control-plane write API.
- Feed metadata through a **separate collector/gateway** with explicit output schemas and ACLs.
- Use a rigorously designed/tested **socket proxy** restricting routes/methods and blocking sensitive operations; never mistake `:ro` for a proxy.
- Isolate hosts/daemons running untrusted workloads from production daemons.

Even read-only GET API calls can leak environment variables, mount paths, container image references, and logs; enforce authorization over **observed data** as well.

### 5.2. Reverse Proxies with Container Auto-Discovery

A reverse proxy may read Docker labels to configure routes dynamically. If an Internet-facing edge proxy mounts the raw socket, a vulnerability at the edge can escalate into Docker host administration.

Consider decoupling:

```text
Docker metadata collector (restricted privilege)
        ↓ publishes only validated route config
Internet-facing reverse proxy (no Docker socket)
        ↓ HTTP/TLS per network policy
Backend applications
```

If a product strictly requires the socket, audit its API proxy/authorization design, image provenance, plugin architecture, Internet exposure, and host/VM isolation. Never hand the exact same socket to **every reverse-proxy replica** by default.

### 5.3. CI/CD Runners and Build Agents

A CI runner executing pull-request code reads untrusted source, runs build scripts, and invokes the Docker CLI. If that runner mounts the host Docker socket of a daemon hosting production containers, **the boundary between untrusted code and the host control plane collapses**.

Common alternatives:

- **Ephemeral runners/VMs** dedicated to a single job or trust tier, destroyed upon completion.
- **Isolated Docker Engines** holding only CI artifacts, zero production secrets, and zero shared daemon/host mounts.
- **Rootless build tools/BuildKit workers** with narrow privileges and tightly scoped build secrets.
- Remote BuildKit/builder services enforcing policies, auth, logging, and egress limits.
- Never inject raw production Docker API credentials into pull-request workflows.

**Docker-in-Docker (DinD)** provides a separate Docker Engine for builds/tests, yet **is not automatically safe**. If DinD runs `--privileged`, shares host paths, or sits on a shared runner, kernel/host risks persist; evaluate live runtime, user namespaces, isolation, and secret handling.

### 5.4. “On-Demand Container Spawner” Web Apps

Suppose a service exposes an API to spawn worker containers on user request. If that endpoint passes raw Docker configuration fields from clients straight to a rootful daemon, clients can pick fields they **must never control** (mount sources, networks, images, users, privileged flags, entrypoints, resource limits).

Defensive pattern:

1. **Business-level authentication and authorization**: which user can request which job type?
2. **Server-side templates/allowlists**: image digest, command, mounts, network, secrets, CPU/RAM are fixed by the trusted scheduler.
3. **Never accept raw Docker API requests or arbitrary bind-mount options** from users.
4. **Quotas and timeouts**: job counts, network egress, disk, CPU, and logs.
5. **Independent daemon control**: run the scheduler on an isolated host/VM separate from the production control plane wherever possible.
6. **Auditing**: log request ID, user identity, approved job spec, and permitted actions.

Your application API must never accidentally become an **unauthenticated privilege relay** to the Docker daemon.

### 5.5. Sidecars, Backups, and Auto-Updaters

A backup tool copying data from a volume **does not necessarily** need the entire Docker API. Prefer:

- A backup agent granted **read-only access to the exact volume**, or snapshot/database-aware backups.
- A host-level service managed by administrators rather than mounting the socket into business workloads.
- A narrowly scoped job with limited identity/capabilities inside an isolated runner pulling only permitted data.

Auto-updaters may pull images and recreate containers. That is authority to **mutate production workloads**, demanding release approvals, signature/provenance checks, rollback, and auditing—never give a public service or untrusted image that authority just for “auto-updates.”

### 5.6. Untrusted Compose Files Are Also a Risk Vector

A Compose file can declare host bind mounts, the Docker socket, privileged containers, host networking, extra capabilities, external secrets/networks, and build contexts. **Treat running a Compose file like executing privileged code**, not merely reading YAML data.

Operators must review `compose.yaml`, override files, `include`/`extends`, and interpolated variables before `up`. A `compose.yaml` from an untrusted repository can ask the daemon for privileges the CLI user never intended.

```yaml
# BLOCK THIS in code review; DO NOT deploy.
services:
  service:
    image: example/untrusted:1.0
    volumes:
      - /var/run/docker.sock:/engine-control.sock:ro
```

Never assume `docker compose up` is safe simply because a repository appears “codeless.”

## 6. Docker API Over TCP, SSH, and TLS: Different Transports, Still Powerful

The Docker daemon commonly exposes a **local Unix socket**, and can also accept clients over SSH or HTTPS/TLS. That changes **transport and client authentication**, without automatically shrinking the set of API operations permitted once authenticated.

### 6.1. Unauthenticated/Unencrypted TCP APIs Are a Critical Exposure

In older Docker setups, enabling a plaintext TCP endpoint without TLS (historically port 2375) was a severe misconfiguration: any reachable network client could control the daemon directly. Modern Docker Engine versions warn, restrict, or reject this depending on release/policy. **Never** bind a plaintext HTTP Docker daemon API on `0.0.0.0` or publish it through ingress.

Exposing a TCP daemon endpoint without strong authentication and tight network isolation is **exposing your control plane**, not just another HTTP app. A standalone firewall layer does not replace TLS/mTLS, identity, and API authorization.

### 6.2. Using SSH Contexts for Authorized Operators

The Docker CLI supports contexts targeting remote Docker daemons over SSH:

```text
Trusted operator Docker CLI
        │
        └── SSH authenticated connection
                │
                └── Docker daemon on remote host
```

SSH encrypts the transport and authenticates host/user per SSH policy. However, **the remote SSH user still needs Docker socket access on that host**, which can equate to rootful daemon/host control.

Never place an SSH private key with production Docker rights inside a public container or a CI job executing untrusted code. Keep remote context credentials on trusted operators/runners with least privilege and real workload isolation.

**Read-only inspection of existing contexts:**

```bash
docker context show
docker context ls

# May return unix, ssh, or tcp endpoints.
# Scrub context output before sharing externally as it exposes hostnames/paths.
docker context inspect
```

Do not switch contexts or add new endpoints in this lesson: running `docker` against the wrong context can affect a **remote host**.

### 6.3. HTTPS/mTLS Protects Transport, Not Granular Roles

Docker Engine supports **TLS with client certificates** for its HTTPS API. An accepted client certificate typically grants broad daemon control unless an authorization layer explicitly restricts actions.

**Notes:**

- Protect daemon-controlling private keys/client certs like administrative credentials.
- Verify **both server and client identity**, CA trust, cert expiration/revocation, and key lifecycle.
- Never disable certificate verification to bypass hostname or CA errors.
- An accepted client cert **does not automatically provide per-container RBAC**. Narrow operation scopes require external policy enforcement beyond TLS.
- Blocking network egress from workloads not needing the Docker API adds another defensive layer.

**In summary:** Unix socket permissions, SSH, and mTLS govern **who can enter the API channel**. They do not define **which GET/POST/DELETE calls that caller may issue against which resources**.

### 6.4. Docker Authorization Plugins and Their Limitations

Docker Engine supports **authorization plugins (AuthZ)** so the daemon forwards request details to a policy decision point before executing. A plugin can decide based on authenticated client identity, method, URI, and supported fields—true authorization, unlike `chmod` or `:ro`.

Understand current Docker documentation caveats:

- Authorization covers **supported HTTP API requests**, and should not be assumed to protect every internal interface.
- Certain **gRPC/upgrade** flows and payload types limit what an AuthZ plugin inspects; for upgraded connections like `exec`, enforcement may occur only at initial handshake.
- Policy accuracy, client identity mapping, plugin availability, and fail-closed behavior are operational responsibilities.
- A naive method allowlist alone may **fail to protect sensitive metadata** exposed via allowed GET APIs.

For fine-grained RBAC, prefer a dedicated gateway/API service with **schema-level validation, policy tests, and auditing**, or a proven AuthZ solution matching your threat model. Never treat a few-line proxy or “block POST” rule as production-ready.

## 7. Alternative Designs: Grant Exact Capabilities, Not the Whole Daemon

When a service asks for the Docker socket, first ask: **“Which exact business operation requires the Docker daemon API?”** Many needs are solved with far lower-privilege interfaces.

### 7.1. Requirements vs. Alternatives Matrix

| Requirement | Preferred Alternative | When Engine Rights Remain Needed |
| --- | --- | --- |
| App needs **its own** version | Build-time metadata, image labels, versioned config vars | Almost never |
| Service health/readiness | HTTP `/health`/`/ready`, metrics endpoint | Almost never |
| Calling another service | Docker/Compose DNS + app ports | Never needs Docker socket |
| Reading app logs | Centralized logging agent/syslog/OTel with RBAC | No full Docker API if collector handles it |
| Collecting container metadata | Dedicated exporter/collector with filtered output | Maybe one trusted collector, never every workload |
| Building images in CI | Isolated BuildKit builder/ephemeral runner | Scoped builder, not production daemon |
| Deploying new releases | Trusted CD deployer/host agent, release approvals | Deployer needs admin rights but must be strictly hardened |
| Spawning on-demand job containers | Job scheduler + allowlisted templates + isolated workers | Needs a control-plane component; never give raw socket to web app |
| Backing up DB volumes | Database-aware backups or ACL-scoped snapshot/backup jobs | Host-level ops via trusted backup service |
| Auto-updating containers | Release pipeline with signature/digest checks and rollback | Management rights must include approvals/auditing |

If an app merely wants `APP_VERSION`, mounting the Docker socket to look up its image/tag is **disproportionate**. Injecting version via environment or build labels eliminates that entire risk class.

### 7.2. Pattern: “Separate App and Orchestration Agent”

```mermaid
flowchart TB
  USER["Untrusted user / Internet"] --> API["Web/API app<br/>no Docker socket"]
  API -->|"Authenticated, quota-checked<br/>job request"| QUEUE["Queue / trusted service boundary"]
  QUEUE --> SCHED["Trusted scheduler<br/>policy + allowlist + audit"]
  SCHED -->|"Engine rights exist ONLY here"| D["Isolated Docker daemon<br/>running only job workloads"]
  SCHED --> AUD["Audit / metrics"]
  D --> JOB["Ephemeral job containers"]
```

In this design:

- The web/API handling untrusted input **never receives** the Docker socket.
- The scheduler enforces **user identity/rights, job type, image digest, mounts, networks, privileges, and resource limits**.
- Only the scheduler controls the daemon, and the daemon is **isolated from production assets** when workloads are untrusted.
- Logs/events follow policy; secrets carry minimal scopes/TTLs.
- Operators review policy/schema changes and write tests ensuring sensitive Docker API fields cannot slip through.

A compromised trusted scheduler remains dangerous; this pattern **shrinks the attack surface and isolates blast radius**, rather than making Engine control low-privilege.

### 7.3. Pattern: “Export Only Needed Observability Data”

```mermaid
flowchart LR
  DAEMON["Docker Engine"] --> COL["Trusted collector<br/>controlled read scope"]
  COL -->|"Filtered metrics/metadata"| OUT["Metrics store / read-only API"]
  APP["Public dashboard"] --> OUT
```

A dashboard needs no socket if it receives **filtered health metrics and labels** over an RBAC-protected API. The collector can run at host/VM level or against a dedicated daemon with minimal rights. If the collector itself still needs the raw socket, treat it as a **privileged control-plane component** with hardening, auditing, and restricted network ingress.

### 7.4. Socket Proxies: A Conditional Solution

Some setups place a proxy in front of the socket so a container reaches only specific Docker API endpoints. This is viable when Docker API access cannot be eliminated, provided you rigorously verify:

1. **Default deny**, allowing only audited endpoints/methods.
2. Check resource scopes, not only HTTP methods (e.g., prevent inspecting/logging secrets of another project).
3. API versions, query params, upgraded connections, streaming, and endpoint aliases can affect enforcement.
4. The proxy must protect the raw socket behind it; client containers **must not bypass the proxy**.
5. Enforce client-to-proxy authentication, network isolation, and secret-free logging.
6. Write **negative tests** proving state-changing or sensitive-read operations are rejected.
7. Update rules alongside Docker Engine/API upgrades; never assume an old allowlist stays safe forever.

**Never advise “just stick any HTTP reverse proxy in front of docker.sock.”** The proxy becomes part of your **trusted computing base** and creates false confidence if special API paths slip through.

### 7.5. Decision Rule

```text
Does the app truly need the Docker Engine API?
    │
    ├─ No  → Remove socket; supply data via normal APIs/configs/metrics.
    │
    └─ Yes
         ├─ Can the task move to a trusted service? → Offload it.
         ├─ Needs only a few fixed operations? → Allowlisted API gateway/AuthZ.
         ├─ Executes untrusted code? → Isolated/ephemeral daemon or VM.
         └─ Needs full daemon administration?
                 → Trusted operators only, host/agent hardening, audit,
                   secrets/credentials/approvals, and recovery plan.
```

## 8. Defense in Depth: Which Measure Protects Which Layer?

No “magic flag” replaces **removing socket access from the container**. Classify controls by what they actually govern.

| Control | Risk Reduced | Limits Docker API Once Socket Is Opened? |
| --- | --- | --- |
| Do not grant Docker socket / remote creds | **Eliminates control-plane path** from workload | Not needed because no access path exists |
| Proper Unix socket owner/group/ACLs | Restricts which user/process can connect | Only at connection time, not per-action |
| Non-root `USER` | Limits process/container OS privileges | **No**, if that user can still connect |
| `cap_drop: [ALL]` | Strips container Linux capabilities | **No** |
| `no-new-privileges:true` | Blocks certain exec privilege-gain paths | **No** |
| `read_only: true` | Protects container rootfs from writes | **No** |
| `/var/run/docker.sock:ro` | Restricts filesystem edits to mount object | **No** |
| Seccomp, AppArmor, SELinux | Reduces syscall/OS access per host policy | Does not filter Docker API methods |
| User namespace remapping | Reduces host impact of container UIDs | Rootful daemon still holds high privileges |
| Rootless Docker daemon | Reduces daemon privileges and host blast radius | **No** per-operation filtering within rootless daemon |
| SSH/mTLS to daemon | Secures channel and authenticates peers | **Does not** automatically enforce per-action RBAC |
| Docker AuthZ plugin / policy gateway | Can enforce per-request/resource policy | **Yes**, if configured properly and caveats are handled |
| Network/firewall policy | Blocks unauthorized clients from TCP endpoint | Does not narrow privileges of permitted clients |
| Isolated host/VM/daemon | Isolates resources and shrinks blast radius | Does not reduce API rights inside that daemon, yet limits scope |
| Auditing, anomaly detection, recovery | Detects/recovers post-incident | Does not prevent unblocked actions upfront |

### 8.1. Hardening Flags Still Help Standard Containers

A service needing zero control-plane access can be hardened:

```yaml
# Hardening skeleton for an app that needs no Docker API.
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp
    networks:
      - appnet

networks:
  appnet:
    driver: bridge
```

`example/api:1.0` is a placeholder. This requires an image/app compatible with non-root, read-only rootfs, and tmpfs writable paths. Check whether the app needs low ports, cache/log writes, or data directories. **Never mount the Docker socket** or pass daemon credentials via env/secrets.

### 8.2. Never Use `--privileged` to Fix Socket Permissions

If Docker API calls fail with `Permission denied`, never try:

- Running `--privileged`.
- Setting `user: "0:0"` solely to open the Docker socket.
- `chmod 666 /var/run/docker.sock` on the host.
- Using `group_add` to hand socket access to an unvetted public app.
- Exposing the daemon over TCP without TLS.

These **expand privilege** instead of solving authorization. Re-examine why the app requests the API, safer alternatives, and who owns host control.

### 8.3. Multiple Defense Layers Are Needed Together

Even after removing the Docker socket from workloads, maintain:

- Image provenance/signatures/digests, vulnerability scanning, runtime patching.
- Least privilege, seccomp/AppArmor/SELinux per policy.
- Network segmentation between workloads and control-plane infrastructure.
- Secrets management with TTLs/rotation, never leaked to env/logs.
- Storage permissions, backups, tested recovery, observability.
- Resource limits, supply-chain policy, multi-tenant isolation.

Conversely, all those layers **cannot compensate** for handing full daemon admin API access to a service processing untrusted code.

## 9. Exercise A — Inspecting the Docker Socket on the Host Without Granting Container Access

**Purpose:** Identify which daemon the Docker CLI talks to, who owns the local socket, and whether rootless mode is active. This exercise **does not** spawn containers, mount sockets, edit daemon configs, send mutating API calls, or escalate privileges past ACLs.

### 9.1. Prerequisites and Scope

- A Linux host with Docker Engine installed, or an experimental Linux VM you own.
- Functioning Docker CLI/daemon to inspect runtime info; if denied access, record `Permission denied` as policy working as intended—**never attempt to bypass it**.
- Bash examples; Docker Desktop/Windows containers use different endpoints/sockets and require adjustment.
- **Never collect full inspect/metadata dumps from someone else's production Docker host.** Inspect only hosts you are authorized to operate.

### 9.2. Check the Docker Context

```bash
docker context show
docker context ls
docker version
```

`docker context show` reveals the active context; `context ls` lists local/remote contexts. In some setups `DOCKER_HOST`, `DOCKER_CONTEXT`, or CLI `-H` overrides the endpoint; never assume every `docker` command hits `/var/run/docker.sock`.

**Warning:** Hostnames/context endpoints can disclose internal infrastructure. Scrub verbatim output before posting in public forums.

### 9.3. Read-Only Metadata Check on the Local Socket

```bash
# Applies only on Linux with a rootful Docker Unix socket at the default path.
if [ -S /var/run/docker.sock ]; then
  ls -l /var/run/docker.sock
  stat -Lc 'type=%F owner=%U group=%G mode=%a' /var/run/docker.sock
else
  echo 'Default socket not found; check rootless/context/daemon.'
fi

id
id -nG
```

`[ -S PATH ]` tests whether the path is a Unix socket; `stat` shows file type/owner/group/mode. On rootful Linux, the socket commonly belongs to root and a Docker admin group, **with no single universal mode number**.

**Observation question:** Does your current user belong to a group permitted to connect to the socket? If not, is that intentional access control? Do not alter group or socket permissions in this exercise.

### 9.4. Confirm Whether the Daemon Runs Rootless

```bash
# Run only if current user is authorized to query the Docker daemon.
docker info --format 'SecurityOptions={{json .SecurityOptions}}'
```

A rootless daemon typically displays a `rootless` marker in `SecurityOptions`, depending on version. Cross-check with Docker context and actual daemon config; **never** judge rootless solely from a container's internal UID.

On rootless Linux, the socket typically sits at `$XDG_RUNTIME_DIR/docker.sock`. You may **read metadata only**:

```bash
if [ -n "$XDG_RUNTIME_DIR" ] && [ -S "$XDG_RUNTIME_DIR/docker.sock" ]; then
  stat -Lc 'type=%F owner=%U group=%G mode=%a' \
    "$XDG_RUNTIME_DIR/docker.sock"
fi
```

Never attempt to open **another user's** rootless socket or change ACLs.

### 9.5. Optional: Harmless API GET from an Authorized Host

If you own a Linux host with the default Docker socket, are authorized to use it, and have `curl`, you may issue **only a GET to `_ping`**:

```bash
# Run ONLY on the lab host, NEVER inside a container.
curl --fail --silent --show-error --max-time 3 \
  --unix-socket /var/run/docker.sock \
  http://localhost/_ping
```

Expected response is `OK` on compatible Docker Engines. This proves only that **the client can connect to the Docker API and run a read/health probe**; it does not mean the client is restricted to GETs. **Never send API requests with side effects** in this exercise.

If `Permission denied` is returned, stop and record the permission policy. If `No such file or directory`, check context/rootless/daemon—never create a socket file manually or open daemon TCP.

### 9.6. Evidence to Collect

| Question | Sufficient Evidence |
| --- | --- |
| Which endpoint is the Docker client calling? | Context name/endpoint type logged internally |
| Rootful or rootless? | `docker info` security options + daemon config/owner |
| Is the socket present on the host? | `[ -S ]`, `stat` |
| Unix group/permissions? | `stat`, `id -nG` |
| Connection allowed? | `docker version` or `_ping`, without escalating |
| Risk of exposing to an app? | Diagram of process identity and operations app needs |

**Never end this lab by running `chmod 666`, adding group memberships, or mounting the socket into a container to prove an attack.** Metadata evidence is sufficient to establish the trust boundary.

## 10. Exercise B — Auditing Compose Models and Docker Mounts

Goal: learn to **detect** Docker socket exposure in configuration and live state without launching a container with a raw socket mount.

### 10.1. Spotting the Anti-Pattern in YAML

Examine this Compose snippet:

```yaml
# FIXTURE FOR REVIEW ONLY — DO NOT docker compose up.
services:
  web:
    image: example/web:1.0
    ports:
      - "127.0.0.1:18080:80"

  helper:
    image: example/helper:1.0
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /run/control.sock
        read_only: true
    read_only: true
    security_opt:
      - no-new-privileges:true
```

Determine:

1. Does `web` receive Docker daemon access in this configuration?
2. Does `helper` receive the raw socket? Determined by **source** or target?
3. Do `read_only: true` on the service and bind mount create read-only API RBAC?
4. If the `helper` image is compromised, what is the potential impact on a rootful daemon?
5. What alternative design works if `helper` only needs container status/labels?

**Reference answers:** `helper` receives a raw socket bind; neither read-only flag makes the HTTP API read-only; offload to a metadata collector/gateway/metrics endpoint instead of giving raw daemon access to `helper`.

### 10.2. Inspecting Compose Config of a **Trusted Project**

On an **authorized project** with a **reviewed** Compose file, validate the resolved model:

```bash
docker compose -p trusted_demo -f ./compose.yaml config
```

**Do not run verbatim** unless `trusted_demo` and a matching file exist. `config` creates no containers, yet Compose parsing, variable interpolation, included files, or references **can still disclose sensitive configs/data**, especially with remote/untrusted Compose models. Run only on trusted configs; never treat `config` as a sandbox for malicious YAML.

Audit all of:

- Short syntax `- /var/run/docker.sock:/...` and long syntax `type: bind, source: ...`.
- Override files, `extends`, `include`, profiles, and interpolated source-path variables.
- `use_api_socket` in supporting Compose/runtime versions.
- `DOCKER_HOST` env vars, client TLS cert paths, SSH private keys, or volumes containing daemon credentials.
- Any host path **pointing indirectly** to the socket via symlinks or other privileged endpoints.

Simply grepping for `docker.sock` is an **initial filter**, not complete assurance.

### 10.3. Inspect Mount Metadata of an **Authorized Container**

```bash
# Pick a specific CONTAINER_NAME_OR_ID you manage; avoid wildcards.
docker inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Output shows `Type=bind`, `Source`, `Destination`, `RW`. If `Source` is a Docker Engine control socket, classify risk against the target daemon. **`RW=false` is not proof the API allows only GET.**

`docker inspect` reflects active mounts, not necessarily remote Docker API credentials, host networking, or SSH access. Never paste raw inspect/Compose outputs into public issues if they disclose sensitive host paths or env vars.

### 10.4. Scope Checks via Labels When Multiple Containers Exist

On an approved daemon, if you know the exact project:

```bash
# List only containers belonging to the target project:
docker ps -a --filter label=com.docker.compose.project=trusted_demo

# Inspect each target ID without changing configuration.
docker inspect CONTAINER_NAME_OR_ID \
  --format 'Name={{.Name}} Mounts={{json .Mounts}}'
```

Never automate `docker rm` or `docker restart` on every container holding a socket mount: that can take down monitoring, CI, or active control-plane services. Check owner, business need, and change windows before revoking access.

### 10.5. Finding Report Template

```text
Finding ID: DOCKER-SOCKET-ACCESS
Scope: <approved Docker daemon / project / container ID>
Source: <socket endpoint type, host details redacted>
Consumer identity: <UID/GID, service owner, trust level>
Permissions: <can connect? AuthZ restrictions? rootful/rootless?>
Business need: <operations actually required>
Potential impact: <host/daemon/containers/data scope>
Remediation: <remove socket / gateway / isolated daemon>
Validation: <readback inspect, negative tests, app continuity>
Owner + deadline: <per change management>
```

Never embed access tokens, TLS private keys, or sensitive host file contents in findings. **The goal is evidence-backed remediation decisions**, not publishing full infrastructure internals.

## 11. Exercise C — Simulating an API Policy in Python Without Connecting to Docker

A common misconception is “our monitoring app only sends GETs, so passing the raw Docker socket is effectively read-only.” In reality, **the Docker API server does not know** you *intend* to send only GETs unless a policy enforces it. This simulation creates a **standalone authorization function** with no Docker socket and no live Docker Engine API.

### 11.1. Simulation Objectives

- Distinguish **client author intent** from **server-enforced permissions**.
- Recognize that “allow all GETs” can still leak metadata/logs.
- Practice **default-deny** validation for requests outside the allowlist.
- Understand why **negative tests** and policy versioning are essential.

### 11.2. Run the Simulation in a Python Interpreter

This code **does not import the Docker SDK**, opens no sockets, and sends no network traffic; it evaluates in-memory structures only:

```python
# OFFLINE SIMULATION. Not a production Docker AuthZ plugin.
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    principal: str
    method: str
    resource: str
    owner_project: str


READABLE_SUMMARY = {
    ("metrics-agent", "GET", "health-summary"),
    ("metrics-agent", "GET", "project-metrics"),
}
ALLOWED_PROJECT = "team-a"


def permit(request: Request) -> bool:
    # Any request outside the two fixed operations is denied.
    if (request.principal, request.method, request.resource) not in READABLE_SUMMARY:
        return False
    # Do not let an agent read another team's project.
    if request.owner_project != ALLOWED_PROJECT:
        return False
    return True


cases = [
    (Request("metrics-agent", "GET", "health-summary", "team-a"), True),
    (Request("metrics-agent", "GET", "project-metrics", "team-a"), True),
    (Request("metrics-agent", "GET", "container-logs", "team-a"), False),
    (Request("metrics-agent", "POST", "create-container", "team-a"), False),
    (Request("metrics-agent", "DELETE", "delete-container", "team-a"), False),
    (Request("metrics-agent", "GET", "project-metrics", "team-b"), False),
    (Request("anonymous", "GET", "health-summary", "team-a"), False),
]

for index, (request, expected) in enumerate(cases, start=1):
    actual = permit(request)
    assert actual == expected, f"Case {index}: {actual} != {expected}"
    print(f"Case {index}: {'ALLOW' if actual else 'DENY'}")
```

**Expected:** The first two requests are allowed; the remaining five are denied. The simulation enforces checking **client principal + action + resource + project** simultaneously. Resource names like `health-summary` and `create-container` are **dummy values**, not real Docker API endpoints, and nothing is sent to a daemon.

### 11.3. From Simulation to Reality: What Is Still Missing?

To become production-grade authorization, a real solution also needs:

- Trusted authentication for `principal`, preventing header spoofing or self-asserted roles.
- Authoritative identity binding between requests and real projects/resources—never trusting client-supplied `owner_project`.
- API versioning, URI normalization, parameter parsing, and method matching.
- Request-body inspection for sensitive fields (mounts, capabilities, networking, user, image, secrets).
- Handling streaming, hijacked/upgraded connections, and interfaces outside plugin coverage.
- Default-deny when metadata is missing or no rule matches.
- Audit trails, rate limiting, observability, and policy rollout/rollback.
- Tests proving **the proxy cannot be bypassed** to reach the raw socket directly.

This Python snippet is **only a conceptual exercise and unit-level policy check**, never to be deployed as a real Docker Engine proxy. It illustrates why filesystem read permissions, HTTP GET, and per-resource RBAC are three separate layers.

### 11.4. Harmless Negative Tests

In the simulated environment:

```text
Test 1: metrics-agent GET health-summary team-a      -> ALLOW
Test 2: metrics-agent GET container-logs team-a      -> DENY
Test 3: metrics-agent POST create-container team-a   -> DENY
Test 4: metrics-agent GET project-metrics team-b     -> DENY
Test 5: anonymous GET health-summary team-a          -> DENY
```

In real systems, run equivalent tests against an **isolated test gateway/daemon** using **mock authorization decisions** or sandboxed integration tests—never send destructive commands to a shared Docker host. Run tests affecting a real daemon only under scoped, formal test approval.

## 12. Logging, Auditing, and Detecting Socket Exposure

A solid defense detects **privilege grants** before an incident, not solely during post-compromise forensics.

### 12.1. Evidence Sources

| Source | Evidence Provided | Limitations |
| --- | --- | --- |
| Git/Compose/Dockerfile review | Recent changes to mounts, groups, privileges, Docker context creds | Can miss runtime CLI flags or out-of-repo configs |
| `docker inspect .Mounts` | Bind mounts/volumes currently attached to a container | Does not prove client can open the socket or whether AuthZ blocks API calls |
| `docker context show/ls` | Local/remote endpoints configured for the CLI | Does not prove whether other workloads hold similar credentials |
| Socket owner/group/ACLs | Who can connect via local IPC | Provides no per-API method policy |
| Docker daemon logs/events | Container create/remove/start/stop or daemon errors | Does not automatically supply full caller identity for audits |
| Host audit/eBPF/OS logs | Socket connections, process identities, file accesses when configured | Requires privileges, retention, schemas, and sensitive-data filtering |
| AuthZ proxy/plugin logs | Request principal/method/resource/decision | Dependent on coverage; must not log credentials |
| CI runner logs/provenance | Which job/script received Docker API access and which image deployed | Can leak secrets; needs redaction and immutable storage |
| Registry/release records | Image digests, publishers, rollout history | Does not prove daemon API wasn't abused |

Docker `events` is useful for **observing container lifecycle changes**, yet **is not a complete audit log** of every API caller, request body, or historical daemon action.

### 12.2. Observing Docker Events on an Authorized Daemon

```bash
# Observe container lifecycle events; stop with Ctrl+C.
# Run only on a daemon you manage and within authorized scope.
docker events --filter type=container
```

Never treat this raw stream as long-term event storage without a collector and retention policy. Docker events omit the full **security audit trail** needed for user attribution.

If an unfamiliar container appears, identify its **workload owner, Compose project, change/release record, image digest, creation time, and mounts**. Do not assume every new container is malicious; equally, do not ignore an unexpected container simply because its image tag looks familiar.

### 12.3. Signals Warranting Investigation

- A public-facing service newly receives `docker.sock` via Compose/Kubernetes PodSpec/bind mounts.
- A service account or CI runner is newly added to a Docker-daemon-privileged group.
- A new Docker Engine API endpoint opens on a TCP interface.
- Docker context/SSH/TLS credentials appear inside a low-trust workload.
- Administrative containers spawned outside the release pipeline with no change record.
- Image/volume/network objects modified outside maintenance windows.
- A read-only monitoring service begins issuing state-changing API calls.
- Secrets in `docker inspect`/logs accessed unexpectedly or anomalously.
- A host executes untrusted pull-request jobs while sharing a production daemon.

These signals are **triage triggers**, not automatic proof of compromise. Correlate multiple log/metric sources under organizational incident response procedures.

### 12.4. Writing Alerts and Reducing False Positives

Do not fire high-severity production alerts solely on the literal string `docker.sock` appearing in source code—it may be a training example, test fixture, or unmounted path.

A stronger finding combines:

```text
trusted daemon/context
   + actual socket mount/credential
   + untrusted or exposed consumer
   + successful connect / broad API privileges
   + sensitive host/resources reachable through daemon
```

Each element should have verified evidence and an accountable owner. Remediation should start by **removing unnecessary access paths**, not merely hiding the socket name from scanners.

## 13. Responding When the Docker Socket Was Exposed to an Untrusted Container

Discovering a socket mount in Compose **does not automatically mean the host is compromised**. However, if that container ran untrusted code or shows signs of compromise while able to drive a rootful daemon, treat it as a **host/control-plane incident**, not a single-container incident.

### 13.1. Initial Scoping

Before making changes:

1. **Confirm owner/daemon:** Is Docker Engine rootful or rootless, which host runs it, and which projects' containers/volumes live there?
2. **Confirm access evidence:** Was the socket actually mounted, could the process identity connect, and did API authorization restrict anything?
3. **Assess workload trust level:** Internet-facing app, CI running untrusted PRs, third-party image, or controlled internal service?
4. **Identify at-risk assets:** Host files, mounted credentials, sibling projects, images, volumes, networks, container logs, cloud access credentials.
5. **Establish timeline and change history:** Compose commits, image digests, deploy records, daemon events/logs, host telemetry.

Never glance at `docker ps` and declare the host clean; an actor driving the daemon could have modified other workloads or read sibling services' credentials.

### 13.2. Containment and Evidence Preservation

In production, coordinate security incident response and operations:

- If host compromise is suspected, isolate **control-plane access paths** via approved changes: ingress, network segmentation, CI credentials, or API endpoint access.
- Preserve relevant logs, image digests, and file/process/network evidence per forensic policy before destructive cleanup.
- Avoid blindly running `docker system prune`, `docker container prune`, deleting volumes/logs, or rebooting hosts, as that destroys evidence and causes outages.
- Before stopping at-risk workloads, evaluate dependent services, database durability, production connections, and timing.
- Never run commands from **inside a suspected compromised container** as though it were a trusted admin machine.

A host where an attacker likely gained rootful daemon control may require **rebuilding the host from trusted images/infrastructure**, not just `docker rm` on the offending container—depending on forensic findings and risk appetite.

### 13.3. Credential Rotation and Revocation

Credentials at potential risk depending on actual scope:

- Docker API TLS client certs/private keys, SSH keys, daemon tokens.
- CI/CD service account tokens, registry pull/push credentials.
- Cloud provider credentials or instance roles readable from host/workloads.
- Application secrets mounted into sibling containers, database passwords, signing keys.
- Secrets previously printed into container logs or artifact metadata.

Merely deleting the Docker socket mount from `compose.yaml` **does not revoke** already-accessed credentials. Revoke, rotate, expire, audit, and update policies **at each credential issuer**. Also avoid injecting fresh secrets onto the suspect daemon before containment/recovery finishes.

### 13.4. Recovering Services Cleanly

Typical recovery flow:

```mermaid
flowchart TD
  A["Socket exposure / compromise indicator detected"] --> B["Triage: daemon + resources + identities"]
  B --> C["Contain scope and preserve evidence"]
  C --> D["Revoke/rotate credentials<br/>at respective issuers"]
  D --> E["Rebuild/redeploy on trusted host/runner"]
  E --> F["Remove raw socket access from workload"]
  F --> G["Validate functionality + negative access tests"]
  G --> H["Audit + monitoring + post-incident review"]
```

Do not assume **every** incident demands wiping the entire host; equally, never **underestimate** risk when an untrusted container controlled a rootful daemon.

### 13.5. Interim Risk Reduction When the Socket Cannot Be Removed Immediately

If a legacy system depends on the raw socket with no immediate replacement:

1. Record explicit business owner, migration deadline, and why removal is blocked.
2. Move the control-plane component off public-facing networks onto an isolated host/VM.
3. Restrict **who** reaches the API via Unix permissions, auth, or mTLS, **and** restrict **what** it can do via policy enforcement.
4. Audit exact required API operations; eliminate full daemon admin access.
5. Harden the image, pin digests, review dependencies, patch, monitor, and enforce runtime policies.
6. Set audits/alerts on anomalous daemon operations.
7. Test gradual socket removal with safe fallbacks to avoid availability regressions.

This is an **interim mitigation**, never validation that `:ro` is safe. If an Internet-facing container truly requires a rootful raw socket, treat it as a **formal infrastructure-level risk acceptance**.

## 14. Diagnosing Docker API Errors and Separating Permission Failures

Not every Docker CLI error signals a vulnerability or a need for broader privileges. Diagnose layer by layer:

| Symptom | Priority Hypotheses | Safe Investigation |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Daemon stopped, wrong context, wrong socket, or missing rights | `docker context show`, `docker version`, socket metadata |
| `permission denied ... docker.sock` | UID/GID/ACL bars opening Unix socket | `stat`, `id -nG`, service identity; **never `chmod 666`** |
| `no such file or directory` for socket | Rootless/remote Docker, daemon down, custom socket path | Context endpoint, `$XDG_RUNTIME_DIR`, daemon config |
| `docker` CLI missing inside container | Minimal image omits CLI | Do not rush to install CLI/socket; check business need |
| Container has CLI yet cannot connect | No socket/credentials, policy blocks | Confirm intentional isolation; do not bypass |
| Socket mount `RW=false`, still manages containers | Read-only mount does not stop Docker HTTP API | Remove raw socket; apply AuthZ/policy gateway |
| `Unauthorized`/`Forbidden` from API proxy | Authn or authz denied by gateway/plugin | Check policy/identity/authorized scope; do not bypass proxy |
| TLS error `unknown authority` | Wrong CA trust or certificate chain | Inspect CA/cert validity and endpoint identity |
| TLS hostname mismatch | Client calls hostname absent from cert SAN | Fix FQDN/certificate; never disable verification |
| Daemon is rootless yet client hits rootful | `DOCKER_HOST`/context or env override | `docker context`, `docker info SecurityOptions` |
| CI script gets Docker access on shared runner | Overly broad runner group/creds/host mounts | Audit runner trust level/daemon isolation |
| Dashboard wants container info and asks for raw socket | Design relies on admin API | Build minimal-data metrics/collector/gateway |
| Unexpected container created | Scheduled job, operator action, or API misuse | Cross-check change records, image digest, audits |
| Logs lack caller identity | Daemon events are not full per-request audit logs | Host audit, gateway/AuthZ logs, CI/release records |
| TCP API reachable from unexpected networks | Exposed daemon endpoint, misconfigured firewall/IAM/TLS | Isolate endpoint; verify authorized remote access |
| `--privileged` suggested to fix permissions | Solving the wrong layer | Re-check socket ACL/authorization/architecture |
| Rootless daemon still abused | Client can still manipulate that user's resources | Isolate workloads, policies, and identities per daemon |

### 14.1. Read-Only Diagnostic Sequence

```bash
# Start with the endpoint; never guess local sockets.
docker context show
docker version

# On a Linux host with a rootful socket:
if [ -S /var/run/docker.sock ]; then
  stat -Lc '%F owner=%U group=%G mode=%a' /var/run/docker.sock
fi

# If the user is permitted to query the daemon:
docker info --format '{{json .SecurityOptions}}'
```

**If denied access**, escalate to the owner/admin via standard channels. Never change ACLs, add users to the `docker` group, or restart a production daemon just to make a demo work.

### 14.2. Diagnostic Flowchart

```mermaid
flowchart TD
  A["App/CLI needs Docker API"] --> B{"Genuinely needs<br/>control-plane rights?"}
  B -- "No" --> C["Remove Docker socket;<br/>use app API/metrics/configs"]
  B -- "Yes" --> D{"Targeting right<br/>daemon/context?"}
  D -- "No" --> E["Fix endpoint in<br/>trusted operator config"]
  D -- "Yes" --> F{"Can connect<br/>and authenticate?"}
  F -- "No" --> G["Check Unix ACL, SSH/TLS;<br/>never widen rights blindly"]
  F -- "Yes" --> H{"Policy restricts<br/>operations/resources?"}
  H -- "No" --> I["Stop raw access design;<br/>isolate agent/daemon or AuthZ"]
  H -- "Yes" --> J["Verify policy negative tests,<br/>audit, isolation, recovery"]
  C --> K["Verify app functionality"]
  E --> K
  G --> K
  I --> K
  J --> K
```

### 14.3. Two Common Reasoning Errors

**Error 1 — “The container runs non-root so the raw socket isn't dangerous.”** Non-root limits OS process rights. If that internal user can still open a rootful socket, it can call the daemon API with daemon privileges. If it cannot open the socket, keep that barrier—never “fix” it with `chmod 666`.

**Error 2 — “I added `:ro` so the API is read-only.”** `:ro` applies to the filesystem bind mount. A Unix socket is a message channel to the daemon; action permissions reside on the server/API side. Either enforce **real API policy** or remove socket access.

## 15. Pre-Approval Checklist Before Granting Docker Daemon Access

Never approve a request to “mount the Docker socket” merely because a package's README includes a sample snippet. Every grant to the Docker Engine control plane should be reviewed like **infrastructure administrative access**.

| Control Area | Question to Answer | Required Evidence |
| --- | --- | --- |
| **Business need** | Which exact Docker API operations does the workload need? Any alternative? | List of actions/resources and evaluated alternatives |
| **Trust level** | Does the workload handle Internet inputs or untrusted PR code? | Threat model, code/CI provenance |
| **Daemon identity** | Is the Engine rootful, rootless, Desktop, or remote? | Docker context + daemon security options |
| **Access path** | Raw socket, named pipe, SSH, mTLS, or gateway? | Effective runtime config, credential scope |
| **Unix permissions** | Do UID/GID/ACLs open the socket to that process? | Socket metadata + service user |
| **API authorization** | Is per-action/per-resource default-deny enforced? | Policy tests, deny cases, audit logs |
| **Exposure** | Is a public-facing container receiving control-plane access? | Ingress/network architecture review |
| **Image trust** | Have image digest, build provenance, and dependencies been reviewed? | SBOM, scanning, signatures/digests where applicable |
| **Mounted resources** | Any host root paths, sensitive mounts, or external volumes? | Compose/inspect mount inventory |
| **Capabilities** | Does the workload use `--privileged`, host network, broad groups? | Compose/Docker runtime settings |
| **Docker socket `:ro`** | Did anyone mistake `ro` for read-only API? | Review finding + real API policy solution |
| **Secrets** | Are TLS/SSH keys, registry creds, or cloud tokens present? | Secret store/IAM ACL/TTL/rotation |
| **CI isolation** | Do untrusted jobs share a daemon holding prod resources? | Runner isolation + host inventory |
| **Network** | Can unintended network clients reach Docker API TCP/SSH endpoints? | Firewall/security groups/TLS/identity |
| **Logging** | Are caller/agent Docker actions logged? | AuthZ/gateway/CI/host audits with retention |
| **Incident response** | Can access be revoked and host/runners rebuilt? | Runbook, backups, exercised recovery |
| **Lifecycle** | When the app no longer needs the API, is access revoked? | Access review, expiration/owner |

### 15.1. Compose File Code-Review Checklist

On every Compose change:

- [ ] No `/var/run/docker.sock` or equivalent socket bind mount, absent reviewed exception.
- [ ] No unexpected `use_api_socket` or remote Docker credentials added.
- [ ] No `privileged: true` or `userns_mode: host` used to bypass permission errors.
- [ ] User-input-handling containers have zero raw host control-plane API access.
- [ ] No `/`, host secret directories, SSH private keys, or excess credential mounts.
- [ ] `docker compose config` inspected on trusted files including `-f`, project, and env.
- [ ] Images pinned/verified by source, logs secret-free, network egress constrained.
- [ ] Deployment plan tests the application **without the Docker socket**.
- [ ] Policy/negative test evidence recorded if using a trusted API gateway.
- [ ] Owner, auditing, and rollback/incident response defined for any exception.

This checklist aids review **but does not certify safety**: a malicious image or modified startup script can still introduce risk outside the listed Compose keys.

### 15.2. Risk Classification for Remediation Prioritization

| Access Pattern | Review Priority | Explanation |
| --- | --- | --- |
| Public API container + raw rootful Docker socket | **Critical / urgent per policy** | Internet input can directly threaten control plane |
| CI running untrusted PRs + shared production daemon | **Critical** | Untrusted code and production assets share a boundary |
| Internal monitoring agent + raw rootful socket | **High** | Compromised agent/dependencies can control the daemon |
| Trusted deployer + rootful daemon access | **Controlled admin privilege** | May be legitimate; demands IAM, approvals, audits, isolation |
| Dedicated rootless builder for job, zero prod assets | **Reduced blast radius** | Must still protect builder user's resources/credentials |
| Normal app container, no socket/daemon creds | **No direct Docker API path** | Still requires other security layers |

Actual severity depends on **connectivity, real API permissions, host/daemon assets, and environment**. This guides triage, not a formal CVSS score or compliance classification.

## 16. Applied Exercises

### Exercise A — Explaining a Trust-Boundary Diagram

Consider:

```text
Internet → Web container → /var/run/docker.sock → rootful dockerd → Docker host
```

Identify:

1. Which component handles untrusted input?
2. Which API is exposed to the Web container, and is it constrained?
3. Why are Docker namespaces/cgroups insufficient to protect the host in this model?
4. If the Web image is compromised, which host asset groups are exposed?
5. Propose an architecture **without granting the Docker socket to Web**.

**Hint:** Separate a trusted scheduler/control plane onto an isolated daemon/VM accepting only validated job specs.

### Exercise B — Does `:ro` Block HTTP POST?

Compose file:

```yaml
# FOR ANALYSIS ONLY, DO NOT RUN.
services:
  monitor:
    image: example/monitor:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Explain the difference between a read-only filesystem mount and a read-only Docker API. Why can a process with connect rights still trigger state-changing daemon actions without AuthZ? List **at least three real controls** to replace `:ro`.

### Exercise C — `USER` and Docker Group Permissions

A container runs `USER 10001:10001`. When accessing the Docker socket, it gets `Permission denied`. An operator suggests running `chmod 666` on the host socket or switching to `user: root`.

Analyze:

- Why might the current error indicate permission policy working properly?
- If permissions are opened to allow connect, how does rootful daemon reach expand?
- How can the workload obtain needed metadata without raw socket access?
- If the app truly needs one Docker API operation, who should hold authorization and through which control layer?

### Exercise D — Where Does Rootless Differ from `userns-remap`?

Compare three setups:

1. Rootful daemon, default containers.
2. Rootful daemon with `userns-remap`.
3. Rootless daemon under an unprivileged user.

For each setup, with what host privilege does the daemon run? If a client holds **full API access** to that daemon, what impact scope remains? Why does rootless not mean “the socket can be made public”?

### Exercise E — CI Runner Executing Pull-Request Code

A CI runner accepts external PRs while its Docker socket points to a daemon running staging and database containers.

Build a threat model covering untrusted code, runner rights, Docker API endpoint, secrets, registry, volumes, and cross-project impact. Propose an alternative build architecture using **ephemeral VMs/runners or isolated rootless builders** with protected release credentials.

### Exercise F — Dashboard Needing Only Container Health

A dashboard wants to display:

```text
service name
health status
last transition time
request count
```

Design a collector/API exporting only the needed fields. Which Docker metadata should not be exposed by default? Why can reading full `docker inspect` or container logs leak secrets? Which negative tests prove the dashboard cannot call the raw Docker API?

### Exercise G — Investigating Socket Exposure in Compose

A project uses multiple Compose override files. The base file omits `/var/run/docker.sock`, yet a live container shows:

```text
Type=bind
Source=/var/run/docker.sock
Destination=/tmp/daemon.sock
RW=false
```

Outline the exact inspection order across `docker context`, effective Compose model, `-f` files, `include`/`extends`, `docker inspect .Mounts`, user identity, and proxy/authorization. Why is grepping for `/var/run/docker.sock` as a **target** insufficient?

### Exercise H — Docker API HTTPS and mTLS

The Docker daemon allows a client certificate to connect over HTTPS. The operator claims: “We enabled mTLS, so this client cannot delete another project's containers.”

Explain:

- What does mTLS authenticate and protect?
- Does it automatically enforce per-container/per-project RBAC?
- Which fields must an authorization plugin/gateway also inspect?
- Why must the private key/client cert be protected like host administrative privileges?

### Exercise I — A Proxy Allowing Only HTTP GET

A team puts a proxy before the Docker socket allowing only GET requests, declaring it “least privilege.”

Analyze:

- What sensitive info can GET metadata/logs contain?
- Does the proxy block **every** bypass path to the raw socket?
- What challenges arise from API versioning, query/path normalization, and upgraded connections?
- Which per-resource/per-principal tests are needed?
- If the proxy fails the threat model, what architecture removes direct API access altogether?

### Exercise J — Host-Level Incident Response

Security discovers a public-facing container had the Docker socket of a rootful production host mounted for weeks, with signs of image compromise.

Draft a runbook covering:

1. Triage of daemon, container, service owner, and API exposure scope.
2. Isolating control-plane paths and preserving evidence.
3. Identifying at-risk credentials, volumes, images, and workloads.
4. Rotating/revoking at appropriate issuers.
5. Rebuilding/redeploying on trusted hosts/runners when warranted by investigation.
6. Removing the raw socket, adding authorization/segmentation, and negative tests.
7. Auditing, monitoring, and post-incident improvements.

Why is running `docker rm` on the offending container **insufficient proof** that the rootful host is clean?

### Exercise K — Scoping Privileges for an Auto-Updater

An auto-updater wants to pull new images and restart production containers. Contrast this requirement with a read-only status monitor. List necessary controls: image provenance/digests, release approvals, backups/rollback, trusted agents, IAM/credentials, and auditing. When should this move into a CD pipeline instead of running an auto-updater with raw Docker socket access alongside Internet-facing services?

### Exercise L — True/False Classification

| Statement | Assessment |
| --- | --- |
| “A Unix socket is a communication endpoint to the Docker Engine API.” | **True** |
| “Mounting socket `:ro` causes all Docker API POST requests to be denied.” | **False** |
| “Not installing the Docker CLI means a container cannot talk over the socket.” | **False** |
| “Rootless Docker reduces daemon privileges compared to rootful.” | **True**, within its design scope |
| “`userns-remap` turns a rootful Docker daemon into non-root.” | **False** |
| “mTLS protects the channel but does not define per-container RBAC.” | **True** |
| “Docker `events` alone is a complete forensic audit log for all API requests.” | **False** |
| “With a Docker socket, daemon privileges—not just container UID—must be evaluated.” | **True** |
| “Different Compose project names guarantee complete security isolation.” | **False** |
| “A trusted deployer may need Docker API access, yet must be treated as control plane.” | **True** |

### Self-Assessment Rubric

| Competency | Mastery Evidence |
| --- | --- |
| Architecture | Accurately maps Docker client → socket → daemon → runtime/host |
| Trust boundary | Explains root-equivalent potential of a rootful daemon API |
| Mount semantics | Proves why `:ro` does not make the API read-only |
| Unix permissions | Reads owner/group/mode without altering ACLs |
| Rootless/userns | Distinguishes both models and corresponding daemon rights |
| Network access | Distinguishes Unix socket, SSH, TLS, and API authorization |
| Compose security | Detects socket sources even under renamed container targets |
| Architecture | Proposes removing raw sockets or policy-enforcing delegation |
| Monitoring | Understands events/inspect are partial evidence, insufficient for full audit |
| Incident response | Plans containment, revocation, rebuild, verification, and audit |
| Safe practice | Never mounts sockets into untrusted containers or runs breakout demos |

## 17. Conclusion

**The Docker socket is a control channel to Docker Engine**, not an ordinary data file. When a container process can connect to a **rootful Docker daemon's** socket without narrow API authorization, it can instruct the daemon to manipulate **containers, images, volumes, networks, and host mounts** with privileges unavailable inside the original container. Consequently, a workload seemingly constrained by namespaces, cgroups, non-root `USER`, or seccomp can still threaten the entire Docker host.

Keep one core distinction clear: **mounting `docker.sock:ro` does not turn the Docker Engine API read-only**. `read_only: true` on the rootfs, `no-new-privileges`, and `cap_drop` harden the process, **yet do not replace policies controlling the daemon**. Rootless Docker lowers blast radius relative to rootful; `userns-remap` remaps container users while the daemon still runs as root. SSH and mTLS secure identity/transport without granting per-resource client RBAC.

The sound approach is **never granting the Docker socket to applications that do not genuinely require administrative rights**. When automation is needed, isolate a trusted scheduler/collector/deployer using allowlisted operations, authorization, and auditing, and run untrusted workloads on separate daemons/VMs/runners. Services holding Docker Engine rights must be governed as **control-plane components**: strong identity, image provenance, secret rotation, network segmentation, monitoring, and recovery runbooks.

This lesson's safe workflow is **identify daemon/context → inspect socket permissions → evaluate actual API rights → audit mounts/credentials → design lower-privilege architecture → verify negative tests and audits**. You never need to hijack a host by mounting root filesystems or spawning privileged containers to grasp the risk. Evaluating thoroughly and **refusing over-privileged grants upfront** is the strongest control.

## References

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): Docker daemon attack surface and consequences of letting clients manage host resources.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): Unix sockets, SSH contexts, TLS/HTTPS, managing client certificates.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): Unix socket owner/group, `docker` group privilege, and non-root client options.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): running daemon and containers in a user namespace without host root.
- [Docker Docs — Rootless mode tips](https://docs.docker.com/engine/security/rootless/tips/): rootless socket paths and runtime directories.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): remapping container UIDs/GIDs while a rootful daemon remains separately governed.
- [Docker Docs — Access authorization plugin](https://docs.docker.com/engine/extend/plugins_authorization): AuthZ request policies, method/URI checks, and API/upgrade/gRPC caveats.
- [Docker Docs — Docker Engine API reference](https://docs.docker.com/reference/api/engine/): client–server API, operations, and versioned endpoints.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): bind mounts, read-only rootfs, runtime flags, and host socket mount impact.
- [Docker Docs — Compose service specification](https://docs.docker.com/reference/compose-file/services/): `volumes`, `read_only`, `security_opt`, `cap_drop`, `privileged`, `user`, `group_add`.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): container runtime attributes and engine API socket features where supported.
- [Docker Docs — Compose trust model](https://docs.docker.com/compose/trust-model/): why Compose files from untrusted sources must be treated as host-modifying code.
- [Docker Docs — Docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): inspecting live mount metadata, status, and applied configuration.
- [Docker Docs — Docker events](https://docs.docker.com/reference/cli/docker/system/events/): lifecycle events and limitations of relying solely on event streams.
- [OWASP Cheat Sheet Series — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet): guidance against passing raw Docker sockets to untrusted containers, authorization, and runtime hardening.
