# Securing the Docker Daemon and Management API

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Host Protection  
> **Topic:** Securing the Docker Daemon and Management API
>
> **Core Question:** If an application running inside a container is configured as non-root with dropped capabilities, seccomp, and a read-only filesystem, yet is allowed to call the host's Docker Engine API, where does the real security boundary actually lie?

## 1. Learning Objectives and Role of the Docker Daemon

The Docker daemon, typically the `dockerd` process, manages images, containers, networks, volumes, and several host operations through the **Docker Engine API**. In a standard **rootful** Linux deployment, the daemon runs with high privileges to interact with the kernel, runtime, and host resources. A client permitted to invoke broad API operations can instruct the daemon to perform actions with far greater impact than the client's original Unix privileges.

After this lesson, learners can:

1. Distinguish the **Docker CLI**, **Docker Engine API**, **`dockerd`**, **containerd/OCI runtime**, and the Linux host.
2. Identify assets, actors, entry paths, and **trust boundaries** of the Docker management channel.
3. Explain why `/var/run/docker.sock` is sensitive and why membership in the `docker` group on a rootful daemon often carries capabilities equivalent to host administration.
4. Identify risks across Unix sockets, socket mounts inside containers, unencrypted TCP without TLS, SSH credentials, client TLS certificates, and CI runners.
5. Distinguish **channel encryption**, **client authentication**, **API authorization**, **daemon privilege limits**, and **monitoring**.
6. Describe remote administration options using SSH or verified TLS/mTLS combined with firewalls and identity management.
7. Compare rootful daemons, user namespace remapping, and rootless mode.
8. Evaluate API surfaces across Docker, Kubernetes/other container runtimes, and build pipelines.
9. Use **read-only observation commands in a lab** to inspect endpoints, socket permissions, listeners, and daemon events.
10. Design prevention, detection, and response checklists when Docker API exposure or abuse is suspected.

This lesson belongs to DEVSECOPS_CONTAINER_SECURITY, connecting host protection with **secure image building, CVE/SBOM scanning, registry protection, Linux privilege reduction, secret protection, Pod policies, runtime monitoring, and incident response**. A clean image or unprivileged Pod **cannot fully compensate** for granting overly broad Docker API access to a compromised application.

## 2. Architecture: Client Requests, Daemon Executes

### 2.1. The Docker CLI Does Not Create Namespaces Directly

When an operator runs `docker ps`, `docker build`, or `docker run`, the Docker CLI acts as a client sending requests to the **Engine API**. The daemon receives the request and coordinates the image store, network/storage drivers, containerd, and the OCI runtime to execute according to server-side permissions and configuration.

```mermaid
flowchart LR
    OPS["Admin / Docker CLI"] -->|"Unix socket / SSH / TLS"| API["Docker Engine API"]
    CI["CI runner"] -->|"Authorized API requests"| API
    AGENT["Monitoring / management agent"] --> API
    API --> DAEMON["dockerd: rootful or rootless"]
    DAEMON --> RUNTIME["containerd / OCI runtime"]
    DAEMON --> DATA["Images / networks / volumes"]
    RUNTIME --> HOST["Host kernel / filesystem / network"]
    DATA --> HOST
```

This is a simplified functional diagram and does not assert that every Docker version shares the exact same process chain. On Docker Desktop/Windows/macOS, the Linux daemon typically runs inside a Linux VM/WSL environment, so you must identify the **daemon host** rather than confusing it with the machine running the Docker CLI.

### 2.2. API Operation Groups

| API Group | Legitimate Purpose | Risk if Client Is Untrusted |
|---|---|---|
| Container lifecycle | Create/start/stop/remove | Service disruption, running unapproved workloads |
| Container exec/logs/inspect | Debugging and operations | Accessing processes, logs, or sensitive metadata |
| Image build/pull/remove | Artifact creation/deployment | Introducing untrusted code into runtime, altering the supply chain |
| Volumes and mounts | Providing data to containers | Exposing or modifying host paths if permitted by daemon and policy |
| Network | Creating networks / publishing ports | Altering exposure, lateral movement paths, or service connectivity |
| System/events/info | Inspecting daemon and resources | Disclosing topology, versions, config, and operational behavior |

Standard Docker API **does not automatically enforce fine-grained RBAC per Unix user** merely because they connect over a Unix socket. If you need separate "viewer," "deployer," and "host operator" roles, you must choose an **actual authorization mechanism** and verify the API scope it controls.

### 2.3. Client Privileges Differ from Server Privileges

For example, an application running as UID 10001 inside a container might:

- Be constrained by `capabilities.drop: ["ALL"]`.
- Have `no-new-privileges`.
- Be unable to write to its own container root filesystem.
- Still have network reachability or a socket mount leading to the Docker daemon.

If that process calls an API accepted by a rootful daemon, subsequent actions are executed by the daemon/runtime using the server's privileges. Thus, **low client privileges do not guarantee low server-side impact**.

This must be made explicit during threat modeling: a process does not necessarily need to exploit the kernel to affect the host if the operator has already exposed a daemon management channel to it.

## 3. Threat Model and Trust Boundaries

### 3.1. Assets to Protect

- Docker Engine sockets/APIs and listeners.
- Host OS/kernel, Docker data root, images, containers, networks, and volumes.
- Docker client credentials: SSH keys, TLS private keys, CAs/certificates, CI credentials.
- Secrets/volumes belonging to co-located workloads on the same daemon.
- Registry pull/push privileges, signing keys, build cache, and CI secrets.
- Audit trails: Docker events, daemon logs, host process/network audits, SSH/TLS identity logs.
- Ability to recover the server/node from trusted artifacts and configurations.

### 3.2. Who Needs Management Access and Who Does Not?

| Actor | Legitimate Need | Privilege Assessment |
|---|---|---|
| Host administrator | Managing daemon and node | Controlled high privilege, individual identity, audited |
| SRE/operator | Troubleshooting, scoped deployments | Time-bound, scoped, change-approved |
| Developer workstation | Building/testing on lab daemon | Should not directly access production daemons |
| CI/CD build job | Building and pushing images | Dedicated/ephemeral builder, no production socket |
| Observability dashboard | Metrics and health | Truly read-only telemetry/API, not full Docker API |
| Web application | Serving business requests | Normally **does not need** Docker API |
| Container security agent | Collecting telemetry or conditional management | Explicit exception, scoped, audited, node-segregated |

### 3.3. Condition Chain When the Docker API Is Abused

```mermaid
flowchart TD
    A["Entry point: app RCE / CI code / leaked key / exposed endpoint"] --> B["Does client have a path to Engine API?"]
    B -->|"No"| X["No API path from this entry point"]
    B -->|"Yes"| C["Does client pass Unix permissions / SSH / TLS?"]
    C -->|"No"| Y["Blocked at auth/access layer"]
    C -->|"Yes"| D["Does authorization restrict the request?"]
    D -->|"Yes, properly scoped"| E["Impact bounded by policy"]
    D -->|"No / overly broad"| F["Daemon executes API with its own privileges"]
    F --> G["Risk affecting containers, volumes, or host"]
    G --> H["Detect, contain, respond"]
```

Arrows represent **conditional possibilities**; not every application flaw reaches the socket, and not every daemon runs as host root.

### 3.4. Fields to Capture in a Threat Scenario

| Field | Question |
|---|---|
| Entry point | Internet request, compromised CI, credential leak, SSH, or network API? |
| Initial capability | Process UID, runner role, client cert, Docker group membership? |
| Transport | Unix socket, SSH, TCP/mTLS, proxy? |
| AuthN/AuthZ | Who is authenticated; which exact endpoints/verbs are permitted? |
| Daemon privilege | Rootful, rootless, `userns-remap`, additional policies? |
| Asset impact | Host paths, other containers, registry, secrets, network, availability? |
| Evidence | Socket mode, listeners, logs, CI run, TLS/SSH identity, events? |
| Mitigation | Remove exposure, restrict identities, reduce daemon privileges, isolation? |
| Residual risk | What remaining privileges and bypass paths require verification? |

## 4. The `docker.sock` Unix Socket: More Sensitive Than a Regular File

### 4.1. Management Socket on Linux

A **rootful** Docker Engine typically uses a Unix socket such as `/var/run/docker.sock` (sometimes symlinked to `/run/docker.sock`). The Docker CLI sends HTTP-based API requests over that socket. Host filesystem permissions, ACLs, and OS policies determine which processes may open the socket.

Observe on a lab Linux host:

```bash
ls -l /var/run/docker.sock
stat -c '%F %U:%G %a %n' /var/run/docker.sock
id
getent group docker
```

Not every host places the socket at this exact path: rootless mode, remote contexts, Docker Desktop, and custom configurations can differ. `stat` is for observation, not changing permissions.

### 4.2. The `docker` Group Can Carry Root-Equivalent Impact

On a rootful daemon with unrestricted API access, members of the `docker` group can typically instruct the daemon to act on the host using the daemon's privileges, making this membership **nearly equivalent to root administration** in practical impact.

This differs from a user merely allowed to run an application inside a container:

- Access to the **daemon socket** grants access to the management API.
- Access to a **container process** is governed by namespaces, capabilities, and policies established by the runtime.
- Low privileges on a non-root process do not restrict which requests an accommodating daemon will execute.

Therefore, do not routinely add developers, CI service accounts, or application users to the `docker` group to fix "permission denied" errors.

### 4.3. Serious Mistakes

1. Making the socket world-writable via `chmod 666`.
2. Sharing one rootful Unix socket across untrusted multi-tenant code.
3. Mounting the socket into web/sidecar containers or runners executing arbitrary code.
4. Exposing the Unix socket through an HTTP reverse proxy lacking authorization.
5. Treating Unix filesystem permissions as fine-grained Docker API RBAC.
6. Leaving sockets or client credentials in backups/shared directories readable by other processes.

**Default measure:** keep the socket at OS-designed permissions, restrict group membership, and remove API access from workloads that do not need it.

## 5. Socket Mounts Inside Containers and the Read-Only Misconception

### 5.1. Common Anti-Pattern

Example strictly for **review**—never deploy:

```yaml
# ANTI-PATTERN — management socket mounted into a web application.
services:
  dashboard:
    image: example.invalid/dashboard:review-only
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Even if the `dashboard` container runs as an unprivileged UID, if the process can connect to the socket, it can send API requests permitted by the server. If `dashboard` suffers an RCE, the Docker daemon's privileges dictate the blast radius.

### 5.2. Why `:ro` Does Not Create a Read-Only API

`:ro` restricts certain **filesystem write operations through the mount**, not the HTTP methods sent over the socket. A Unix socket is a **communication channel**, not a static content file from which the Docker API server infers read-only intent.

Therefore, mounting:

```text
/var/run/docker.sock:/var/run/docker.sock:ro
```

**does not mean** an API principal is limited to `GET`, nor does it **guarantee** state-changing requests are blocked. A real authorization/API boundary is required.

### 5.3. Alternatives by Business Need

| Need | Risky Design | Alternatives to Evaluate |
|---|---|---|
| Status-only dashboard | Full Docker socket inside web app | Metrics/exporters or filtered data APIs |
| Agent reading container logs | Full API access for every collector | Logging driver or trusted host agent |
| Web app launching jobs | Calling host daemon directly | Dedicated orchestrator service with allowlists and request validation |
| CI building images | Shared production Docker socket | Isolated/ephemeral builder, rootless BuildKit where suitable |
| Workload debugging | Exposing remote Docker API on shared network | Approved SSH/VPN/bastion channel with auditing and scoped privileges |

Even a Docker proxy appearing to allow only HTTP `GET` requires reviewing endpoints, response data, API versions, and bypass routes. **No proxy is safe simply because it is named "read-only."**

## 6. Docker API Access Channels: Unix, SSH, and TCP

### 6.1. Comparison

| Channel | Example | Protection | Primary Risk |
|---|---|---|---|
| **Local Unix socket** | `unix:///var/run/docker.sock` | OS permissions, groups/ACLs, host policies | Full API access on rootful daemons |
| **Rootless Unix socket** | Typically `unix:///run/user/<uid>/docker.sock` | Permissions of the daemon user | Controls resources owned by that user/daemon |
| **SSH** | `ssh://ops@docker-host.example` | SSH user/key, host verification, bastion/VPN, audit | SSH account may still get full Docker API |
| **Unencrypted TCP** | Typically `tcp://host:2375` | No TLS/AuthN guarantees in this config | Unauthorized clients can invoke the API |
| **TCP TLS/mTLS** | Typically `tcp://host:2376` | TLS server/client validation, firewall | Strong authentication, but no built-in per-action AuthZ |

Ports `2375`/`2376` are common conventions, **not** immutable rules. Docker can listen on other ports; listeners can be enabled by daemon options, systemd, Desktop, or a proxy.

### 6.2. Docker Contexts and Environment Variables

The Docker CLI can select an endpoint via **context** or environment variables such as `DOCKER_HOST`/`DOCKER_CONTEXT`.

```bash
docker context ls
docker context show
docker version
printenv DOCKER_HOST
printenv DOCKER_CONTEXT
```

`printenv` may print nothing if variables are unset. These commands do not modify containers or the daemon. Always check the **active endpoint** before running any create, delete, or stop operations.

An operational pitfall to avoid: the CLI is pointed at a production context while the operator believes they are working on a lab laptop. Use clear context naming and change guards, especially for destructive commands.

### 6.3. Docker Desktop/WSL2

On Windows/macOS, Docker Desktop typically uses a Linux VM/WSL backend for Linux containers. The Windows CLI may use a **Windows named pipe**, while the Linux daemon socket lives inside the VM. Therefore:

- `ss` or `stat` run in a Windows shell does not describe the Linux daemon's socket.
- A separate WSL distro is not necessarily the actual host of the Docker daemon.
- Always record the **client host**, **Docker context**, **daemon host**, and connection mechanism.

## 7. API Over Unencrypted TCP: High-Impact Misconfiguration

### 7.1. Risk of Exposing the Docker API

A rootful daemon listening for unauthenticated TCP API requests on a network address reachable by attackers is a **dangerous administrative surface**. Clients can request daemon-level actions, not just read info.

Risks include:

- No authentication of the API caller.
- Requests/responses lack TLS protection in transit.
- Accidental exposure via firewalls, VPN routing, container networks, or cloud security groups.
- Unauthorized actions on containers, mounts, images, networks, and the host.
- Pivot paths to other assets on the same daemon once an attacker gains a foothold in one workload.

A container having no published ports **does not prove** the daemon API is unreachable; those are two separate endpoints.

### 7.2. Anti-Pattern to Recognize, Not Apply

```json
{
  "hosts": ["tcp://0.0.0.0:2375"]
}
```

This is a **risky configuration example**—DO NOT put it into `daemon.json` or launch a daemon with this pattern. It illustrates a broad TCP listener showing no TLS/AuthN. Learners should only analyze its risk.

**Note:** Docker may use systemd unit `-H` flags. Declaring `hosts` in `daemon.json` when systemd already sets `-H` can cause a **conflict preventing the daemon from starting**. When modifying production, inspect all configuration sources and prepare a rollback.

### 7.3. Do Not Confuse Symptoms with Conclusions

| Observation | Reasonable Conclusion | Cannot Yet Conclude |
|---|---|---|
| TCP 2375 listener present | Verify process, protocol, and exposure | Definitely the Docker API |
| No TCP 2375 listener | No endpoint visible on that port | No Docker TCP API exists on another port |
| Docker TCP API on private network | Risk depends on reachability/AuthN | No workloads can reach it |
| Docker context points to SSH endpoint | Client uses SSH per that context | All other clients are blocked |
| TCP 2376 uses TLS | Transport protection may be present | Proper mTLS/AuthZ and key protection are enforced |

## 8. SSH: Remote Administration Without Exposing the Docker TCP API

### 8.1. Benefits and Limits

The Docker CLI supports SSH-based Docker contexts, connecting to the server over SSH. SSH provides user/host authentication and encryption, and integrates with organizational bastions, MFA, and auditing.

**However:** SSH only protects the ingress path. If the remote host account can access a rootful Unix socket, valid API requests from that account still wield full high-privilege management.

### 8.2. Example for Authorized Lab Hosts Only

```bash
# Creates no TCP listener; only stores endpoint context on client.
docker context create lab-ssh \
  --docker "host=ssh://ops@docker-host.example"

# Read-only commands when target account/host is an authorized lab.
docker --context lab-ssh version
docker --context lab-ssh info --format '{{.Name}}'
```

The hostname is an example; do not use it to attempt logins to real unauthorized machines. Creating a local context does not alter the daemon configuration on the host.

Ensure:

- Verify SSH host keys; never disable `StrictHostKeyChecking` to bypass errors.
- SSH accounts use individual identities with least-privilege permissions.
- Do not share private keys across multiple personnel or jobs.
- Log principals, hosts, and timestamps; maintain a revocation workflow.
- If rootful Docker socket access remains broad, document residual risk and restrict principals.

## 9. Securing TCP: TLS/mTLS, Firewalls, and Certificates

### 9.1. TLS Answers Two Questions

1. **Server identity and transport confidentiality:** the client verifies it is communicating with the legitimate server, preventing eavesdropping/tampering in transit.
2. **Client authentication (mTLS):** the server only accepts clients presenting a certificate/key signed by a trusted CA per configuration.

When using the TCP API, design **genuine TLS verification**, client credential lifecycles, and network allowlists. Never rely on a port merely "looking like TLS."

### 9.2. TCP API Protection Checklist

| Control | Goal | Evidence |
|---|---|---|
| Bind interface | Management interface/subnet only | Daemon config, `ss`, and firewall rules |
| Firewall/ACL | Block workloads/public networks from calling API | Network ACLs, security groups, checks from allowed zones |
| Server certificate | Matching CN/SAN/hostname, valid chain | TLS verification, certificate inventory |
| Client certificate verification | Allow only clients with approved identities | mTLS settings, testing authorized clients |
| Key protection | Private keys never copied/baked into images | Secret store, file modes, rotation policy |
| Authorization | Clients only execute approved actions | AuthZ policy/plugin/proxy, negative tests |
| Audit | Map client identity to requests/actions | TLS/proxy/daemon/host audit logs |
| Revocation | Ability to invalidate compromised credentials | CA/lifecycle, cert expiry, incident runbook |

Docker Engine supports flags such as `--tlsverify`, `--tlscacert`, `--tlscert`, and `--tlskey`. Follow Docker Engine documentation for your exact version, and **never open a public listener** just to test an example.

### 9.3. Common Mistakes

- Enabling server-side encryption only **without enforcing client authentication**.
- Issuing the same client certificate to every person and runner.
- Using self-signed certs while disabling server hostname/CA checks without governance.
- Storing TLS private keys in repositories, container images, or debug output.
- Exposing the TCP API to the Internet "because mTLS is enabled."
- Forgetting the underlying Unix socket remains accessible, bypassing proxy policies.
- Believing mTLS automatically provides fine-grained Docker API RBAC.

**Key takeaway:** mTLS authenticates who may connect; **what they may do** is a separate authorization problem.

## 10. Authentication and Authorization: Two Separate Layers

### 10.1. AuthN, AuthZ, and Accountability

- **Authentication:** who is the client? E.g., SSH principal or client TLS identity.
- **Authorization:** which API endpoints/operations may that principal invoke?
- **Audit/accountability:** can actions be attributed to a specific principal with timestamps and outcomes?

Tight Unix socket permissions restrict **who connects**, but when users share full-access access to a rootful daemon, Unix group membership provides no "view-only" differentiation.

### 10.2. Controlled Authorization Plugins or Proxies

Some deployments add policy via a **Docker authorization plugin** or API gateway/proxy. Verify:

1. Does it govern all supported HTTP methods/endpoints and API versions?
2. Does it enforce per-tenant/workload resource limits?
3. Does it prevent bypass via the underlying Unix socket or another TCP endpoint?
4. Does it fail closed when the plugin/proxy is unavailable?
5. Are negative test cases, policy changes, and ownership audited/tested?
6. Do supposedly read-only endpoints expose metadata or secrets?

A proxy that merely filters `GET` does not guarantee a safe read-only API, as semantics, secondary endpoints, and response payloads must be reviewed. No single Docker CLI flag turns the full Engine API into read-only RBAC for arbitrary user groups.

### 10.3. Minimize the API Instead of Granting the Full Socket

- Metrics-only dashboard → export filtered metrics.
- Job scheduler running one workload type → dedicated business API and orchestrator service with allowlists.
- Log collector → dedicated logging driver/agent without create/exec permissions.
- Builder → isolated build environment without privileges over production workloads.
- Operational support → temporary privileges, SSH/bastion, and change approval.

**Least privilege at the API layer** is usually achieved better by designing applications not to touch the Engine API directly at all.

## 11. Rootful, Rootless, and User Namespace Remapping

### 11.1. Rootful Daemon

A traditional rootful Docker daemon can perform privileged host operations. Full API access to it must be managed as high node privilege. Even if a container runs non-root, with NNP and seccomp, an attacker able to invoke the daemon can bypass those constraints **via the management interface** if the daemon accepts the request.

### 11.2. Rootless Mode

**Rootless Docker** runs the daemon and containers under an unprivileged user, using user namespaces and helper components to reduce host privileges.

- The socket typically resides under the user's runtime directory, e.g., `/run/user/<uid>/docker.sock`.
- Full API access still controls all containers/resources owned by that user's rootless daemon.
- Does not create a separate Linux kernel; kernel/runtime patching and app/secret protection remain necessary.
- Networking, device access, storage, and cgroup support can differ by platform.
- A rootless daemon does not render leaked SSH/TLS credentials harmless.

### 11.3. `userns-remap` Differs from Rootless

| Model | Can Daemon Be Root? | Main Risk Reduced | Residual Risk |
|---|---|---|---|
| Rootful + `--user 10001` | Yes | App process does not default to root | Daemon API remains high-privilege |
| Rootful + `userns-remap` | Yes | Maps container UID/GIDs to unprivileged host IDs | Daemon remains rootful; socket still requires protection |
| Rootless daemon | Typically no | Reduces daemon/container privileges against host | API remains sensitive and kernel is shared |
| Additional VM/sandbox | Model-dependent | Adds kernel/hypervisor/sandbox boundary | Still requires API/identity/artifact protection |

**Do not equate** Dockerfile `USER app` with a rootless engine. A Dockerfile directive does not prove the daemon runs as an unprivileged user.

## 12. Securing the Host Running the Docker Daemon

### 12.1. Host-Level Defense Layers

- Update the Linux kernel, Docker Engine, `containerd`, and OCI runtime per vendor advisories.
- Restrict root/`sudo` and `docker` group membership; use individual identities.
- Protect daemon configs, sockets, Docker data root, private keys, and registry credentials.
- Restrict management networks using firewalls/security groups/VPN/bastions.
- Apply appropriate SELinux/AppArmor/seccomp, user namespace, capability, and mount policies.
- Prohibit business containers from using `privileged`, host mounts, and runtime sockets absent explicit exceptions.
- Separate build runners from production hosts; consider rootless/ephemeral builders.
- Configure host auditing and secure log retention; monitor daemon config, listener, and workload changes.
- Manage disk/cgroup pressure, backup/restore, and reliable node replacement strategies.

### 12.2. The Docker Data Root Is Also a Sensitive Asset

On rootful Linux, Docker typically stores image layers, metadata, and volumes in a directory such as `/var/lib/docker` unless `data-root` is configured elsewhere. Do not:

- Share the data root with all users or mount all of it into application containers.
- Open broad `chmod`/`chown` permissions to fix permission errors.
- Edit internal engine data files directly using unsupported scripts.
- Treat a hot copy of the data root as a consistent backup without verifying the storage mechanism.

Backups must fit the volume/filesystem type and application needs; backup keys and secrets must be managed independently.

### 12.3. Managing Daemon Config Without Losing Recoverability

Config sources may include `daemon.json`, systemd services/drop-ins, startup flags, Docker Desktop, or rootless user configs. On Linux, if `hosts` in `daemon.json` conflicts with `-H` flags from systemd, the daemon may fail to start.

For listener, TLS, storage, or rootless changes:

1. Record the baseline and back up scoped configs.
2. Review the threat model, identity, and network impact.
3. Test in a comparable lab/staging environment.
4. Prepare a fallback management path and rollback plan.
5. Deploy within a change window.
6. Verify daemon health, sockets/ports, authentication, policies, logging, and workloads.
7. Document the owner, audit trail, and next review date.

**Do not** modify production daemons during the labs in this lesson.

## 13. Docker API in CI/CD and the Software Supply Chain

### 13.1. Why Are CI Runners Especially Sensitive?

A CI job routinely executes scripts pulled from source repositories, dependencies, Dockerfiles, or pull requests. If that job can call a **shared host's rootful Docker daemon**, untrusted code can abuse daemon privileges regardless of whether the job starts as a non-root UID.

```mermaid
flowchart LR
    PR["Source / pull request"] --> RUNNER["CI runner / job"]
    RUNNER --> BUILDER["Builder / Docker Engine API"]
    BUILDER --> ART["Image + SBOM + provenance"]
    ART --> REG["Registry"]
    REG --> PROD["Production runtime"]
    BUILDER -. "If using shared host daemon" .-> HOST["Build host / other workloads"]
```

A pipeline may need to build/push without **needing administrative privileges over a production Docker host**. Overly broad permissions turn a dependency or PR compromise into a host-wide risk.

### 13.2. Separating Privileges by Stage

| Stage | Privileges Actually Needed | Should Not Be Granted |
|---|---|---|
| Checkout/source analysis | Read source and dependency metadata | Production Docker socket, cloud-admin credentials |
| Build | Build images on dedicated builder | Full daemon API of production nodes |
| Scan/SBOM | Read artifact, match dependencies/CVEs | Host container create/exec privileges if unneeded |
| Sign/attest | Protected, scoped signing credentials | Signing private keys to arbitrary fork/PR jobs |
| Push registry | Token scoped to target repository | Org-wide registry admin |
| Deploy | Deploy exact approved image digest | Rootful Docker API for every developer or CI job |
| Runtime | Minimal UID, capabilities, secrets, networking | Runtime socket mounts, `hostPath`, `privileged` outside exceptions |

### 13.3. Options for Reducing Build Privileges

- **Ephemeral builders/runners** to limit data persistence across jobs.
- **Rootless BuildKit** where supported, combined with network/storage isolation.
- **Dedicated build host pools**, separate from production workload nodes.
- **Build secrets** via secret mounts rather than `ARG`/`ENV` or copying credentials into layers.
- **Provenance, attestations, SBOMs, image scanning**, and policy-enforced digest pinning.
- **Scoped registry tokens** rotated if a runner is suspected compromised.
- Enforce **trusted branch/PR boundaries** before granting build/sign/deploy permissions.

No builder technology solves everything by itself. You must check "who submits the job," "which secrets the job can read," "what privileges the builder daemon holds," and "how images move to registry/deploy."

## 14. Connection to Kubernetes and Other Container Runtimes

### 14.1. Kubernetes Does Not Always Use Docker Engine

Many modern Linux Kubernetes clusters use **containerd** or **CRI-O** via the Container Runtime Interface (CRI) and **do not run `dockerd`** on worker nodes. Consequently, `/var/run/docker.sock` or `docker ps` may not exist by default on every node.

However, the following interfaces carry their own administrative risks:

- Container runtime sockets (`containerd`/`CRI-O`), permissions to create/stop containers and mounts/namespaces.
- **Kubelet** and node credentials.
- Kubernetes API credentials, ServiceAccounts, and RBAC.
- Host filesystems/`hostPath` holding node configs or secrets.
- Privileged DaemonSets/agents requiring host resource access.

**Transferable principle:** protect **any runtime control socket/API**, not only sockets named `docker.sock`.

### 14.2. Pods with `hostPath` to Runtime Sockets

If a Pod mounts a daemon/runtime host socket, processes inside the Pod gain a control channel outside container privilege limits. Even `volumeMounts.readOnly: true` **does not make the protocol read-only**.

Coordinated defense layers:

1. Pod Security Admission/standards restricting `hostPath`, `privileged`, and host namespaces.
2. RBAC limiting who can create or modify sensitive workloads.
3. NetworkPolicy controlling network connections; note it **does not replace** filesystem/socket permissions.
4. SELinux/AppArmor and host permissions constraining processes.
5. Trusted node agents with least privilege and dedicated auditing if runtime API access is truly required.

### 14.3. Three Different Authorization Systems

| System | What Does It Protect? | What Does It Not Automatically Do? |
|---|---|---|
| Kubernetes RBAC | Kubernetes API verbs/resources | Does not directly enforce RBAC on Docker/CRI sockets |
| Pod Admission/PSS | Workload specs permitted to deploy | Does not replace host network/socket controls if a bypass path exists |
| Runtime/host endpoint control | Access to Docker/containerd/CRI API | Does not automatically restrict ServiceAccount tokens or cloud IAM |

A Pod with read-only Kubernetes API permissions that is handed the full Docker socket still poses major host risk. Threat modeling must examine **all boundaries**.

## 15. Policy for Preventing API Exposure and Over-Privileging

### 15.1. Default Closed; Open Only on Explicit Need

Design approach:

1. **Do not** enable remote TCP APIs by default.
2. For local admin: use Unix sockets with controlled Unix permissions/identities.
3. For remote admin: consider **SSH** or **TLS/mTLS** over management networks.
4. If roles require distinct privileges: use an authorization plugin/proxy or dedicated control plane, verified with negative tests.
5. For CI: use isolated builders without production Docker sockets.
6. For dashboards/apps: expose required telemetry/business APIs rather than the full Engine API.
7. For special workloads: time-bound exceptions with owners, auditing, isolation, and removal plans.

### 15.2. One Control Layer Is Never Enough

| Measure | Contribution | Residual Risk |
|---|---|---|
| Unix socket mode `0660` | Restricts which users/groups can open socket | Group members still hold broad API access |
| SSH | Authenticates user/host and encrypts channel | SSH account still holds host Docker permissions |
| mTLS | Authenticates client/server, protects transit | Valid client can still hold broad API privileges |
| Firewall | Limits source addresses | Workloads/attackers inside allowed zones can still connect |
| Authorization proxy/plugin | Restricts endpoints per policy | Can be bypassed via native socket or flawed rules |
| Rootless daemon | Reduces daemon host privilege | API remains sensitive within user scope; shared kernel |
| Non-root container | Reduces app process privileges | Does not reduce privileges of a connected daemon |
| Seccomp/SELinux | Restricts process kernel/file actions | Does not replace API authorization once daemon accepts requests |
| Image scan/SBOM | Identifies artifact vulnerabilities/inputs | Does not verify socket/daemon API safety |
| Audit/monitoring | Detects and aids investigation | Does not proactively block without preventive controls |

### 15.3. Exception Management

Some monitoring/system agents genuinely need runtime API access. Each exception needs:

- Named owner and business justification.
- Explicit list of permitted API functions/resources; never write "full access for convenience."
- Dedicated identity and node/namespace scope.
- Isolated deployment model, never internet-facing.
- Logging setup and response plan if the agent is compromised.
- Review date and privilege-reduction plan.

Never treat an "internal trusted agent" label as a permanent guarantee when the agent processes untrusted input, carries vulnerable dependencies, or has overly broad update permissions.

## 16. Observing and Auditing the Docker Engine

### 16.1. Available Data Sources

| Source | Questions It Can Answer | Limitations |
|---|---|---|
| `docker events` | What container/image/network/volume events happened and when? | Does not always identify the specific HTTP caller |
| Docker daemon logs | Engine errors/restarts/configs, some operations | Detail varies by logging config and platform |
| `systemd`/journal | Did the Docker service change, restart, or error? | Unavailable on some hosts/Docker Desktop |
| SSH auth logs | Which principal logged into the management host? | Does not map 1-to-1 to each API operation |
| TLS/proxy access logs | Client cert identity, requests when proxy auditing is configured | Logs must be protected; bypassable via native socket |
| Linux `auditd`/eBPF | Which process accessed sockets/files, what kernel activity occurred? | Requires tailored policies; potential false positives/overhead |
| CI/job audit | Who ran the job, which commit/branch, what artifacts? | Job itself may be compromised or under-logged |
| Registry audit | Who pushed/pulled/deleted images/tags? | Distinct from Docker host API audit |
| Kubernetes audit | Who called the Kubernetes API? | Does not log Docker socket/API requests |

### 16.2. Signals Worth Investigating

- A new user/process is added to the `docker` group.
- Socket mode/owner changes unexpectedly, or the socket is mounted into a new workload.
- The Docker daemon begins listening on TCP on an undesigned interface.
- New client certificates/keys are issued without a change request.
- `daemon.json` or systemd drop-ins change outside maintenance windows.
- New containers use `privileged`, host mounts, or special host/network namespaces.
- Mass container stops/removals, missing volumes, or new images from unapproved registries.
- A CI pipeline unexpectedly touches a Docker host outside the build pool.
- Daemon logs/audit agents stop running simultaneously with workload changes.

**Alerts alone are not proof of intrusion.** Correlate events by node, timestamp, container ID, image digest, identity, and change records.

### 16.3. Read-Only APIs Can Still Leak Data

A request that modifies no state can still return:

- Hostname, runtime version, and network topology.
- Workload lists and mount paths.
- Image metadata and container configurations.
- Logs or environment/arguments containing sensitive values if endpoints/permissions allow.

Thus, "read-only" access still requires **data minimization** and response filtering.

## 17. Incident Response When Daemon or API Abuse Is Suspected

### 17.1. Rapid Triage

- **Exposed endpoint with no evidence of access:** urgent risk requiring exposure closure and log review.
- **Credential leak:** SSH key/client TLS cert or API-authorized account compromised.
- **Unauthorized API access:** requests from unapproved clients.
- **Unauthorized changes:** modified containers, volumes, networks, or images.
- **Possible host compromise:** rootful daemon may have executed host-affecting requests.
- **Supply-chain impact:** registry/pipeline/images modified without authorization via daemon/CI rights.

### 17.2. Suggested Runbook

```mermaid
flowchart TD
    A["Docker socket/API/daemon alert"] --> B["Identify host, context, endpoint, client identity, timestamp"]
    B --> C["Preserve Docker events, host audit, SSH/TLS, CI, and registry logs"]
    C --> D{"Signs of host privilege abuse?"}
    D -->|"Unclear"| E["Restrict access; inspect timeline and scope"]
    D -->|"Yes / strongly suspected"| F["Isolate node per IR runbook; preserve evidence"]
    E --> G["Revoke keys/certs/accounts; block dangerous endpoints"]
    F --> G
    G --> H["Assess all workloads, volumes, secrets on daemon"]
    H --> I["Fix root cause, patch daemon, rebuild trusted host/artifacts"]
    I --> J["Verify authentication, authorization, listeners, and detection"]
```

**Do not** immediately delete containers or restart the daemon in every case: doing so can destroy volatile evidence. Order of collection and containment must weigh spread speed against organizational runbooks.

### 17.3. Expanding Scope When a Rootful Daemon May Be Controlled

Inspect:

1. Docker host/kernel/runtime and unusual host filesystem/process changes.
2. All workloads/volumes on the **same daemon**, not just the triggering container.
3. Docker data root and exposed mounts/credentials.
4. CI runner credentials, registry push/pull tokens, and signing keys if reachable.
5. Network changes and other hosts/clusters reachable via used credentials.
6. Log integrity; if host root control is suspected, **do not blindly trust data residing on the node**.
7. Need to **reimage/rebuild the host from trusted sources** and rotate secrets before returning workloads.

### 17.4. Remediation by Root Cause

| Root Cause | Primary Remediation |
|---|---|
| Unencrypted TCP API reachable from untrusted networks | Disable listener/reachability per change plan; use SSH or mTLS/management network |
| World-writable socket | Restore OS permissions, check for prior API calls, review groups/ACLs |
| Socket mounted in web container | Remove mount; use controlled telemetry/proxy instead of full API |
| Compromised SSH/client certificate | Revoke/rotate credentials, audit all related sessions |
| Untrusted CI code using production daemon | Separate builders, increase isolation, minimize registry/secret privileges |
| Daemon/kernel/runtime CVE | Patch per vendor and node lifecycle; check compromise indicators |
| Missing identity attribution in audits | Implement correlated SSH/TLS/proxy/host logs and retention |
| Widespread privileged containers | Enforce policy/admission, explicit exceptions, segregate nodes appropriately |

## 18. Lab 1 — Inspecting Docker Contexts and Endpoint Scope

### 18.1. Safe Preparation

Lab machine with active Docker CLI and Engine; inspect only within authorized environments. **Do not** open a TCP Docker API or run commands that delete/stop production workloads.

```bash
docker context ls
docker context show
docker version
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'
```

### 18.2. What to Record

| Attribute | Notes |
|---|---|
| Client host | Native Linux, Docker Desktop/WSL2, or remote workstation? |
| Docker context | Active name and purpose |
| Endpoint | Unix/SSH/TCP; do not copy secrets |
| Engine host | Server hostname and daemon version |
| Security options | Rootless/`userns` indicators, verified against real config |
| Trust boundary | Which users/CI can connect to this endpoint? |

**Question:** when `docker context show` returns a production context, should you run `docker stop` to prove admin access? **No**; use read-only commands and verify identity/authorization through approved methods.

## 19. Lab 2 — Observing the Unix Socket and OS Permissions

On a lab Linux host running rootful Docker:

```bash
id
getent group docker
ls -l /var/run/docker.sock
stat -c '%A %U:%G %n' /var/run/docker.sock
```

If socket access is permitted and `curl` supports Unix domain sockets:

```bash
# Simple GET endpoint; does not modify the daemon.
curl --silent --show-error \
  --unix-socket /var/run/docker.sock \
  http://localhost/_ping
```

The output is typically `OK` when accepted by the daemon. However:

- "Permission denied" for an unapproved user may be the **intended protective behavior**.
- Under rootless mode, the socket may reside at a different path.
- If Docker Desktop runs in a Linux VM, your current host shell may not see that socket.
- Success on `/_ping` only proves the client reached one endpoint, **not that the API enforces restricted authorization**.
- Never fix errors via `chmod 666` or arbitrarily adding users to the `docker` group.

**Question:** if a web process runs as a user permitted to open a rootful socket, how does the impact of an RCE in that web app change? Describe using the **process → socket → daemon → host** model without attempting dangerous actions.

## 20. Lab 3 — Analyzing Listeners on a Docker Host

Read-only commands on an authorized lab Linux host:

```bash
ss -ltnp
systemctl status docker --no-pager
systemctl cat docker
docker context ls
```

`systemctl` does not exist on every host or Docker Desktop. Without root privileges, `ss` may omit process names/PIDs while still showing listening addresses.

**Analysis scenarios:**

| Hypothetical Listener | What to Verify |
|---|---|
| `127.0.0.1:2375` | Is it actually the Docker API? Are loopback/forwarding/local access appropriate? |
| `10.20.5.4:2376` | Are mTLS verification, firewall/ACL rules, and per-client identities enforced? |
| `0.0.0.0:8080` | Docker API proxy, web UI, or another app? Are authorization and auditing active? |
| Neither port present | Is there an endpoint on another port, SSH, Unix socket, or Desktop pipe? |

**Answer:** port numbers alone cannot prove whether the Docker API is safe or exposed. You must correlate processes, daemon config, remote reachability, and auth controls. This lab is **analysis only**—do not scan networks or open new listeners.

## 21. Lab 4 — Reviewing a Socket Mount Anti-Pattern in Compose

The snippet below is for **paper discussion only**:

```yaml
# DO NOT DEPLOY
services:
  web-ui:
    image: registry.example.invalid/web-ui:latest
    ports:
      - "8080:8080"
    read_only: true
    cap_drop: ["ALL"]
    security_opt:
      - no-new-privileges:true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

### 21.1. Tasks

1. Identify settings that reduce process privileges.
2. Identify the boundary opened via the socket.
3. Explain why `read_only`, `cap_drop`, and `no-new-privileges` do not fix the full Docker API issue.
4. Propose a dashboard architecture receiving only filtered metrics/status.
5. Propose how to verify identity, API privileges, logs, and data exposure if a management service genuinely needs Docker API access.

### 21.2. Hints

The spec includes strong process-hardening layers worth keeping, yet mounting a rootful socket is a major risk. If the web app suffers RCE and can connect to the socket, the daemon can receive requests exceeding process privileges. The preferred solution is **removing the socket from the app** and shifting to a purpose-built agent or control plane.

Do not treat `:ro` as proof of a read-only API. If a proxy or authorization plugin is required, test all endpoints, API versions, bypass paths, and failure modes.

## 22. Lab 5 — Docker Events and Incident Auditing

### 22.1. Observing Events

Run only on an authorized lab engine without modifying workloads:

```bash
docker events --since 10m --until 1s \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

`--until 1s` sets an endpoint shortly before now so the command exits instead of streaming indefinitely. Empty output is normal if no events occurred.

### 22.2. Explaining Limitations

`docker events` helps build timelines, yet does not guarantee:

- Retaining full event history indefinitely.
- Identifying the exact TLS/SSH client that requested an operation.
- Capturing full HTTP requests/responses to separate authorized from unauthorized calls.
- Remaining untampered if the host shows signs of compromise.

For investigations, combine events with **SSH authentication logs, TLS/proxy request logs, host audits, CI job logs, image digests, and change management records**. Never log private keys, authorization headers, or raw secrets.

### 22.3. Discussion Question

If an unfamiliar container appears at 02:00 with no client principal in Docker events, what evidence sources do you need to determine whether it was a legitimate CI deployment? List at least four sources, distinguishing **observations** from **hypotheses**.

## 23. Docker Daemon and API Audit Checklist

Check off only with **corresponding evidence**, not merely because a configuration line exists:

- [ ] Correctly identified the Linux host/VM or server running the daemon.
- [ ] Checked Docker context, `DOCKER_HOST`, and active endpoints.
- [ ] Inventoried **all** Unix sockets, SSH/TCP listeners, and API proxies.
- [ ] No unauthenticated Docker Engine TCP API reachable from untrusted networks.
- [ ] Remote access uses verified SSH or TLS/mTLS.
- [ ] Management network enforces firewall/ACLs allowing only approved principals/IPs.
- [ ] Server/client authentication is valid; private keys are protected with rotation lifecycles.
- [ ] Authorization mechanism exists if roles need distinct privileges; bypass paths tested.
- [ ] Only approved users/agents hold Unix socket or `docker` group access.
- [ ] Socket is not world-writable and not mounted into unnecessary apps.
- [ ] Socket mount `:ro` is never treated as a read-only API.
- [ ] Inspected rootful/rootless/`userns-remap` mode and true privilege scope.
- [ ] Kernel, Docker Engine, and container runtime versions are tracked and patched.
- [ ] Daemon config and systemd flags have change management, rollback, and audit trails.
- [ ] Host filesystem, Docker data root, volumes, and backups have strict permissions.
- [ ] CI does not use production Docker daemons to build untrusted code.
- [ ] Registry/push credentials, SBOMs, scans, image digests, and provenance are pipeline-controlled.
- [ ] Runtime socket mounts, privileged containers, and `hostPath` are detected/enforced via policy.
- [ ] Events/daemon logs/SSH/TLS/host audits can be correlated into a timeline.
- [ ] Runbook exists for host isolation, credential revocation, node reimaging, and post-incident verification.
- [ ] Residual risks, exception owners, and review dates are documented.

## 24. Review Questions with Answers

1. **Does the Docker CLI create Linux containers directly?** No; it sends API requests to Docker Engine, and the daemon/runtime orchestrates operations on the host.
2. **Why is the `docker` group sensitive on a rootful daemon?** Broad API access lets clients instruct the daemon to act with high host privileges.
3. **Does `docker.sock:ro` create a read-only Docker API?** No; the Unix socket still carries API traffic, and a read-only mount does not restrict HTTP methods/actions.
4. **Does rootless Docker give every container its own kernel?** No; rootless reduces daemon/process privileges, while the Linux kernel remains shared.
5. **Does `--user 10001` indicate a rootless daemon?** No; that sets the container process identity, not the daemon's privilege level.
6. **What do TCP ports 2375/2376 prove by themselves?** Only common conventions; you must inspect the actual daemon, TLS/authentication, network reachability.
7. **What does an SSH Docker context solve?** Authenticates and encrypts the remote channel; it does not enforce per-resource Docker API RBAC.
8. **How does mTLS differ from API authorization?** mTLS proves client identity and protects transit; authorization decides which operations the client may call.
9. **Why is a firewall alone insufficient?** Attackers/workloads inside allowed zones or stolen credentials can still call the endpoint.
10. **Why shouldn't CI runners use a production rootful daemon?** Code from PRs/dependencies can exploit strong daemon privileges to impact other host assets.
11. **Why doesn't a clean image scan prove the Docker host is secure?** Scanners do not inspect all endpoints, socket permissions, TLS/RBAC, or kernel/runtime behavior.
12. **Does a Kubernetes Pod on `containerd` have `docker.sock`?** Not by default; identify the runtime in use and protect its corresponding APIs/sockets.
13. **Does `docker events` record complete client principals?** Not guaranteed; correlate with auth/host/network/CI logs.
14. **When a rootful daemon is suspected compromised, is restarting Docker enough?** No; investigate the host, workloads, volumes, secrets, and consider reimaging/rotation.
15. **If a dashboard only needs health status, what is the right design?** Use filtered telemetry/exporters or a dedicated API rather than granting full Engine API access.
16. **Why must rootless sockets still be protected?** Because the socket controls all workloads and data managed by the rootless daemon/user.
17. **If port 2375 is closed, is the Docker API definitely safe?** No; listeners may run on other ports, Unix sockets may have weak permissions, or SSH/credentials may be abused.
18. **What are three key evidence sources for an API incident?** Identity/access logs, Docker daemon events, and host audits—plus CI/registry/deployment metadata as applicable.

## 25. References and Conclusion

Official references to consult for your **exact Docker Engine version, Linux distribution, and runtime**:

- [Docker Engine security](https://docs.docker.com/engine/security/): daemon security model, Docker socket, and host protections.
- [Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): SSH and TLS configuration options.
- [Docker Engine daemon configuration](https://docs.docker.com/engine/daemon/): daemon configuration and setup sources.
- [Docker rootless mode](https://docs.docker.com/engine/security/rootless/): daemon privilege differences and rootless mechanics.
- [Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): selecting Docker endpoint connections.
- [Docker Engine API reference](https://docs.docker.com/reference/api/engine/): request scope and manageable objects.
- [Docker authorization plugins](https://docs.docker.com/engine/extend/plugins_authorization/): supplemental Engine API authorization.
- [Docker events CLI](https://docs.docker.com/reference/cli/docker/system/events/): daemon event timeline.
- [Docker Build secrets](https://docs.docker.com/build/building/secrets/): keeping credentials out of image layers and build logs.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): restricting privileges, `hostPath`, and host namespaces.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): auditing the Kubernetes API, distinct from the Docker API.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): lifecycle container risk analysis.

**Transition Point:** The Docker daemon and management API form a **host privilege boundary**, not merely a Docker CLI helper. Protect it along the chain: **who can reach the endpoint → how they authenticate → which API operations are authorized → what privileges the daemon holds → which hosts and workloads can be impacted → how abuse is detected, revoked, and recovered**. Combining endpoint controls with image/SBOM/registry security, secrets, Linux capabilities, Pod policies, and runtime monitoring establishes defense in depth across DEVSECOPS_CONTAINER_SECURITY.