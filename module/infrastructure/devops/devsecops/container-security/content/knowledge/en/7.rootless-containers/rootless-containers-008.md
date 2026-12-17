# Assessing Residual Risk Before Choosing Rootless

## Learning Objectives and Context

In the **Running Rootless** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson guides **architecture decision-making based on residual risk** when evaluating rootless Docker/Podman, `userns-remap`, non-root containers, or Kubernetes Pod user namespaces. The question is not merely "can it run rootless?", but rather: **after shifting daemon/process privileges away from host root, which attack paths remain, how acceptable are they, and what evidence proves compensating controls actually work?**

Within the module, container security spans image design, build and dependency management, vulnerability/SBOM scanning, registry protection, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Rootless reduces part of the host privilege at the runtime layer, yet **does not automatically solve** application vulnerabilities, supply-chain attacks, secret leaks, network misconfigurations, Kubernetes/IAM permissions, or operational errors.

After this lesson, learners will be able to:

1. Distinguish **inherent risk**, **existing/proposed controls**, **residual risk**, and **accepted risk**; never treat enabling rootless as the finish line.
2. Identify assets, actors, initial privileges, trust boundaries, and impact chains when a rootless daemon/process is compromised.
3. Assess residual risks across **kernel/user namespaces**, host users and credentials, Docker/Podman sockets, filesystems/volumes, networking, resources, CI/CD, registries, and operations.
4. Compare rootless daemons, rootful `userns-remap`, non-root containers, and Kubernetes Pod user namespaces by **protected target**, compatibility, and risk level.
5. Use conditional risk matrices, evidence, owners, confidence ratings, and go/no-go thresholds to make defensible decisions.
6. Write security requirements, positive/negative tests, exception records, and monitoring/response plans for a concrete rootless deployment.

> **Decision Principle:** Choose rootless when it **reduces the exact risk targeted** without introducing unacceptable residual risk from lost resource limits, widened network exposure, sensitive mounts, blind telemetry, or rootful fallbacks. Never choose it merely because a tool prints `rootless: true`.

## 1. Rootless Reduces Privileges, But Whose Privileges?

### 1.1. Four Commonly Confused Models

| Model | Daemon/Engine Privilege on Host | App UID/GID | Significantly Reduced Risk | Residual Risk Needing Assessment |
| --- | --- | --- | --- | --- |
| **Non-root container** with rootful daemon | `dockerd` may still run as root | App uses non-zero UID, e.g., `10001` | Abuse of UID 0 inside the app and certain permission bugs | Exposed rootful daemon socket or engine-control credentials can still cause major host impact |
| **Rootful Docker + `userns-remap`** | Daemon stays root on host | Container UID 0 maps to unprivileged host UID in proper configs | Reduces container process file/UID authority toward the host | Rootful daemon API/socket remains a high-privilege control point; bind mounts/exceptions can defeat protection |
| **Rootless Docker Engine / Rootless Podman** | Engine/daemon or container manager runs under an unprivileged host user per product model | Container may see UID 0 **inside** user namespace or an app UID | Reduces host privileges wielded by engine and containers if hijacked | Attacker can still access engine user's assets, cause scoped DoS, or exploit shared kernel/volumes/network/engine API |
| **Kubernetes Pod user namespace** (`hostUsers: false` where supported) | Does not automatically make kubelet/CRI rootless daemons | Pod processes receive dedicated UID/GID mapping per runtime | Separates Pod process identity from host | Control plane/RBAC, kubelet/CRI, volumes/CSI, host mounts, network, and kernel risks still require review |

**Lesson focus:** If the main threat is *someone able to drive a rootful Docker daemon impacting the host*, moving the **daemon** to rootless can cut privileges. Setting only `USER 10001` in an image leaves the daemon rootful. If the main threat is **leaking credentials inside the container**, rootless does not replace secret scoping. If the issue is **multi-tenant workloads sharing one user**, rootless workloads under one host user still need identity, resource, and network separation.

### 1.2. Separating Privilege from Real Risk

Rootless does not bring a dedicated kernel like a virtual machine. Processes still invoke a **shared kernel** and often retain read/write rights to files owned by the host user, reach permitted network endpoints, and call service APIs with available tokens. Moving from rootful to rootless **changes the preconditions of many attack paths**, rather than dropping attack probability to zero.

Avoid both extreme statements:

- "Rootless is completely safe; no other controls needed." — false because applications, kernels, storage, networks, and identities remain exposed.
- "Rootless is useless because the kernel is still shared." — false because eliminating host control via a rootful daemon or host UID 0 cuts real risk substantially.

Assessments must answer **which privileges were removed**, **which privileges remain**, and **which assets stay reachable**.

### 1.3. Trust Boundary Diagram Before and After

```mermaid
flowchart TB
    A[Actor with foothold in build or app] --> CH{Choose runtime}
    CH -->|Rootful daemon/socket| R[Engine with high host privileges]
    CH -->|Rootless engine| U[Engine under unprivileged user]
    R --> H[Host resources / other workloads per daemon rights]
    U --> M[User namespace and UID/GID mapping]
    M --> S[User assets: home / secrets / volumes / socket]
    M --> K[Shared kernel + network + cgroups]
    S --> RR[Residual risk to evaluate]
    K --> RR
```

Arrows indicate **conditional reachable surfaces**. Never claim an actor owns the host solely from a socket, or holds host-wide root just because UID 0 appears in the container. Identify which daemon owns the socket, host UID mapping, file permissions, LSM/seccomp, mounts, networking, and actual actor privileges.

## 2. Assessment Framework: Assets, Actors, Foothold, and Impact

A useful residual risk assessment starts with **concrete scenarios**, never a product checklist.

### 2.1. Listing Assets to Protect

| Asset Group | Examples | Trust Boundary Question |
| --- | --- | --- |
| **Host/node** | Kernel, filesystem, devices, daemons, node management services | What can a rootless process still touch on the host via the low-privilege user or kernel? |
| **Engine user data and secrets** | `$HOME`, SSH keys, registry tokens, configs, volumes | Do mounts/ACLs/sockets expose these assets to untrusted workloads? |
| **Co-located workloads** | Other containers owned by the same rootless daemon, caches, volumes | Can one compromised container drive the engine or read another container's data? |
| **CI/CD and supply chain** | Runners, build caches, signing keys, provenance, registry pushes | Can an untrusted job touch release credentials, builder/daemon sockets, or another job's artifacts? |
| **Control plane/Kubernetes** | ServiceAccounts, RBAC, CRI/kubelet, admission policies | What effect does Pod userns have on Kubernetes API and host runtime rights? |
| **Network and external services** | Databases, metadata APIs, control endpoints, Internet egress | Does rootless networking block unauthorized flows or still allow valid network requests? |
| **Availability and recoverability** | CPU, memory, PIDs, disk, user manager, backups | Are cgroups and storage capped; does the service recover after logout/reboot? |

### 2.2. Different Actors Carry Different Risks

| Actor or Initial Access (*T0*) | Entry Point | What Rootless Changes | What Can Still Happen |
| --- | --- | --- | --- |
| Unauthenticated Internet user | Public HTTP API, untrusted input | If RCE occurs, host rights of the process/engine can be narrowed | Actor can still read app data/tokens and connect over networks per app rights |
| Pull-request contributor | Source code/build scripts run by CI | Rootless builder cuts host rights of engine compared to rootful builder | CI tokens, caches, user home, or signing credentials can still leak |
| Client with Docker socket access | Local user, mounted socket, SSH/TLS Docker API | Rootless daemon is not a rootful daemon in standard models | Can manage all containers/images/volumes of the rootless user; not read-only by default |
| Co-located tenant on same node | Co-scheduled workloads, separate or shared host user | Mapping can restrict access to other host UIDs | Shared kernel, shared resources, networking, backend storage, and multi-user config |
| Maintainer/operator | Deployment/config/registry permissions | Can enforce engine least privilege if model is governed | Misconfigured CI/Kubernetes/host IAM can still swap workloads or widen rights |
| Attacker holding cloud/API credentials | Mounted or config-stored tokens | Does not revoke tokens or narrow API scopes | APIs still accept credentials per assigned RBAC/IAM |

### 2.3. Testable Threat Scenario Template

```text
Threat ID: T-RL-<nn>
Asset: <host kernel / CI registry token / user volume / availability>
Actor + T0: <anonymous HTTP / untrusted PR / compromised CI token>
Foothold: <RCE UID 10001 / control rootless socket / ability to deploy>
Trust boundary crossed: <app to user / userns to host / CI to release>
Runtime mode: <rootful / rootless / userns-remap / Pod userns>
Preconditions: <mounts, UID map, credentials, kernel/CRI, network, cgroups>
Plausible impact: <confidentiality/integrity/availability and scope>
Controls: <rootless and other independent control layers>
What rootless reduces: <specific removed capability>
Residual paths: <paths still possible, not presumed exploited>
Evidence and confidence: <verified/assumed/unknown, test reference>
Owner and decision: <risk owner, status, expiry, reassessment trigger>
```

**How to apply:** A statement like "RCE in the API compromises every node" lacks preconditions and is usually wrong. A sharper statement is: "Under API RCE, the actor gains the app user's rights; which volumes/secrets and endpoints are reachable; which host rights does rootless UID mapping remove; and what kernel/mount preconditions could lead to node impact?"

## 3. Inherent Risk, Residual Risk, and Acceptance Decisions

### 3.1. State Definitions

- **Inherent risk:** Risk of a scenario evaluated prior to **the controls under assessment**. Document the baseline clearly; this does not mean ignoring all physical/legal controls on the system.
- **Controls:** Rootless, user namespaces, seccomp, LSMs, restricted host mounts, user separation, cgroups, network policies, CI isolation, secret management, monitoring, and incident response.
- **Residual risk:** Remaining likelihood/impact **once controls with verified effectiveness are factored into the scenario**.
- **Accepted risk:** Residual risk exceeding ideal thresholds yet formally approved by an authorized owner **with defined scope, expiry, and monitoring conditions** — never a default state for every design.
- **Unverified risk:** Insufficient evidence to estimate residual level; never mark `LOW` merely because no incident has happened yet.

### 3.2. An Illustrative Rating Scale, Not a Universal Standard

For practice, you can use **Likelihood (L) 1–5** and **Impact (I) 1–5**; score `R = L × I`. This is strictly a prioritization aid, **not a calibrated mathematical probability**. Thresholds below are **learning examples**; organizations must substitute real risk appetites and policies.

| Score | Illustrative Tier | Reference Decision |
| --- | --- | --- |
| `1–4` | Low | Eligible for acceptance if controls are verified and an owner is assigned |
| `5–9` | Medium | Requires remediation plan, monitoring, and periodic review |
| `10–16` | High | Block broad rollout until reduced further or an authorized controlled exception is approved |
| `17–25` | Very High | Default **no-go** for production workloads until architecture/controls change; exceptions require executive authority |

**Do not mechanically add/subtract points per tool.** For example, image scanners and SBOMs supply evidence on dependency risk, yet do nothing to reduce the impact of mounting the Docker socket into an app. Without tests on memory limits, never lower DoS `L` merely because `--memory` was declared.

### 3.3. Estimating L/I and Confidence

**Likelihood** considers actor foothold feasibility, exposure, exploit prerequisites, chain complexity, interaction frequency, and the strength of **proven controls**. **Impact** considers confidentiality, integrity, availability, node/runner/cluster blast radius, data sensitivity, recoverability, and operational obligations. Across distinct C/I/A impacts, an aggregate score must not mask rare severe impacts; document plausible worst-case impact and assumptions.

Track **confidence** separately from score:

| Level | Evidence | Usage |
| --- | --- | --- |
| **High** | Effective config + positive/negative tests + relevant telemetry on target environment | Usable in rollout decisions within tested scope |
| **Medium** | Manifests and near-production lab; some edge paths/architectures untested | Conditional go / canary if risk policy permits |
| **Low** | Docs, assumptions, or context-free tool output only | Mark `INCONCLUSIVE`; require evidence prior to major decisions |

### 3.4. Residual Risk Does Not Equal the Sum of Enabled Tools

```mermaid
flowchart LR
    T[Threat scenario with T0, asset, conditions] --> I[Inherent risk and confidence]
    I --> C[Controls at right boundary]
    C --> V{Effective evidence present?}
    V -->|No| U[Unverified: do not lower score]
    V -->|Yes| R[Residual risk + scope + confidence]
    R --> D{Within risk appetite?}
    D -->|Yes| G[Go within guardrails]
    D -->|No| M[Mitigate / redesign / explicit exception / no-go]
```

Good assessments distinguish **designed**, **declared**, **enforced**, and **verified**, because those states are non-equivalent. Rootless may be enabled in a test lab while production deploy scripts still target a rootful daemon: that is an execution-path failure, not proof of reduced risk.

## 4. Residual Risk #1: Kernel and User Namespace Attack Surface

### 4.1. Rootless Still Traverses the Same Kernel

Rootless engines rely on Linux user namespaces, UID/GID mappings, and runtime components to cut host privileges. Yet syscalls are still served by the **host kernel**. When a process is compromised, an actor can try exercising any kernel interfaces remaining accessible to that process. Rootless removes many capabilities in the host's **initial user namespace**, yet **does not block all kernel vulnerabilities** and does not eliminate user-namespace attack surface.

Conversely, letting unprivileged users create user namespaces can expose kernel paths previously reachable only by root within the namespace scope. Some OSes intentionally restrict unprivileged user namespace creation via **LSMs, sysctls, or security policies** to balance rootless gains against added surface. There is no "always enable everywhere" answer: decisions tie to threat models, kernel patches, workloads, and vendors.

| Residual Risk | Preconditions | Additional Defenses | Evidence |
| --- | --- | --- | --- |
| Kernel bug triggered from user namespace | Buggy kernel/interface; process can invoke relevant syscall sequence | Kernel patching, syscall/capability/LSM limits where feasible, curb untrusted code | Kernel/LSM policy, patch inventory, effective seccomp, applicable vulnerability info |
| Namespace creation abuse | Userns allowed; actor has foothold in host user or container | User/namespace quotas per design, cgroups/PIDs, hardening | Userns policy and testing from target account/path |
| Runtime sandbox bug or weak config | Flawed OCI runtime/helper/kernel or privileged exception | Runtime updates, signed packages, policy reviews, workload isolation | Versions, applied advisories, regression tests |
| Namespace privileges confused with host privileges | Unverified UID map/volume/privilege boundaries | Test UID/GID mappings, mount permissions, LSM, and capabilities | `uid_map`, `gid_map`, file ACL/ownership tests |

**Never write `kernel compromise impossible`** after enabling rootless. A more accurate statement is: "Rootless removes the need for a rootful daemon and cuts multiple host-escalation paths by privilege design; shared-kernel attack surface remains under specific preconditions."

### 4.2. Relationship with Seccomp, LSMs, and Kernel Patching

Seccomp filters syscalls by profile and ABI; AppArmor/SELinux add access decisions. These layers act **additively**, yet not all rootless workloads automatically receive identical seccomp/LSM policies. A `privileged` container or relaxed sandbox can weaken certain layers depending on the runtime. Verify the **actually loaded profile**, not just a config file.

Assessment checklist:

1. Which kernel/distro does the node run, and what is the security patch and reboot cadence?
2. Which unprivileged userns policies/LSMs are enforced, and for which users or workloads?
3. Which engine/runtime versions run, and how are they updated from trusted signed sources?
4. Have seccomp and LSM profiles on containers and the rootless daemon been verified?
5. Are kernel/audit event monitoring and node-isolation playbooks ready on suspected compromise?

When host policy forbids unprivileged user namespaces, **do not disable all protections just to force rootless**. Choose a different node pool, upgrade to an approved platform, or skip rootless for that case; base the decision on total risk.

## 5. Risk of the Host Account Owning the Rootless Engine

### 5.1. Rootless Shifts Focus to the Host User's Privileges

In many rootless Docker/Podman setups, engine management processes run as **a regular Linux user**. When the engine or a workload owned by that user is compromised, an actor can affect any asset **reachable by that user**, even without host-wide root. That can still include critical assets: registry credentials, SSH private keys, Git configs, cloud tokens, the rootless socket, build caches, package signing keys, or data files of co-located workloads under the same user.

For instance, `buildrunner` can read `$HOME/.docker/config.json`, which may hold registry auth or credential helper references. If an untrusted build job runs with mounts or paths reaching that resource, rootless does not stop theft of credentials **already granted to that host user**. The real fix is separating accounts/runners and scoping credentials per job, not merely lowering daemon privileges.

### 5.2. Rootless Sockets Remain Administrative Sockets

Rootless Docker commonly exposes a user socket such as `/run/user/<uid>/docker.sock` per system config. Any client authorized to connect can manage **all containers, images, volumes, and networks under that user-level daemon**, unless separate authorization restrictions exist. Never treat a rootless socket as read-only or "harmless" just because the daemon is non-root.

```mermaid
flowchart TD
    R[RCE app or untrusted CI job] --> B{Access to rootless socket?}
    B -->|No| C[Bounded by process/volume/network permissions]
    B -->|Yes| D[Rootless Engine API]
    D --> E[Other containers and volumes under same engine user]
    D --> F[Image build caches and credentials used by engine]
    E --> G[Host user privilege scope, not host root by default]
    F --> G
```

Attack paths via a rootless socket stop at the **host user**, yet cross the boundary between **two applications** managed by the same engine/user. Hence, **one host user is not a safe boundary for mutually untrusted workloads**.

### 5.3. Multi-Tenancy and the Danger of Shared Accounts

| Design | Risks to Evaluate | Mitigation |
| --- | --- | --- |
| Multiple apps/tenants sharing one rootless daemon and host user | Compromise of one client/socket/volume hits co-located apps | Separate host accounts/engines/runners by trust domain, ACLs, and networks |
| PR builds and release builds sharing a user/rootless engine | Untrusted job can touch caches, images, credentials, or sockets of release jobs | Dedicated ephemeral runners, separated identities, caches, and secret scopes |
| App bind-mounts the engine user's entire `$HOME` | User secrets readable by app processes | Mount strictly needed data, read-only where suitable, dedicated service user |
| Rootless daemon exposes remote HTTP/TCP API | Authorized clients wield broad API rights over engine user's assets | Avoid exposing if unneeded; SSH/mTLS + ACLs + authz/logging if required |
| Engine user has `sudo` or rootful `docker` group membership | High host privilege path exists outside the rootless design | Audit host rights, restrict `sudo`/`docker` group, verify all sockets/contexts |

One viable pattern is **per-workload/trust-domain service accounts**, isolated homes, non-overlapping subordinate ID ranges, owner-only socket permissions, short-lived registry credentials, and CI isolation preventing cross-job reuse. However, multiplying accounts/engines adds operational overhead and resource cost; evaluate monitoring, patching, quotas, and backups.

### 5.4. Identity Controls and Evidence

- Verify **daemon process identity** using authorized host tools — **not solely** `docker version` succeeding.
- Inspect Docker context/`DOCKER_HOST`, user-level socket, and filesystem permissions on the socket.
- Inventory user groups, `sudo` rights, SSH keys, credentials, cloud workload identities, and accessible mount paths.
- Test that standard workloads **cannot connect** to the rootful socket or rootless sockets of other trust domains.
- Audit container creation/modification, registry actions, and user-level service changes.

**Never conclude simply "this user is non-root".** Assess **that user's real effective rights**, because a regular user may hold wide indirect privileges.

## 6. Filesystem, Volume, Ownership, and Data Risks

### 6.1. Rootless Limits Host Rights, Not Mounted Data

Linux user namespaces map UID/GIDs; they do not stop a process from reading data **validly mounted with read permissions**. If a rootless container bind-mounts a directory containing reports, tokens, or customer data, exploited code can read that exact data. If mounted writable, an actor can alter/delete files within filesystem permissions and remaining policies.

Areas to inspect before choosing rootless:

1. Where do the engine's data root/image store reside, who owns them, and how are disk quotas and backups managed?
2. Which bind mounts/volumes go to which apps, read-only or read-write, and do any hold secrets?
3. What host IDs do container UID/GIDs map to? Do file owners and ACLs stay consistent across nodes and backup restores?
4. Is the rootless storage driver supported on the backing filesystem, and are there performance/compatibility risks?
5. Are rootful Docker/CRI sockets, host `/proc`, or sensitive host filesystems mounted unnecessarily?

### 6.2. Mistakes That Nullify Privilege Reduction

| Mistake | Impact | Better Approach |
| --- | --- | --- |
| `chmod -R 777` on volumes to fix permissions | Opens read/write access out of scope; hurts traceability | Determine UID mapping, owner/ACLs; use dedicated volumes |
| `chown -R` across all host data to subordinate UIDs without understanding mapping | Risk of lost access, wrong owners, broken backups/migrations | Test on dummy data with an approved conversion/rollback plan |
| Mounting `$HOME`/`~/.ssh`/`.docker` into apps | Leaks private keys and registry/cloud tokens under user rights | Mount only needed files; use secret broker/credential manager |
| Placing rootless data root on unsupported filesystem | Startup/unpack failures, wrong ownership, high latency | Choose supported local filesystem/driver; run functional and load tests |
| Sharing sensitive volumes between untrusted apps | UID/process isolation may not block sharing of granted data | Separate volumes/users/trust boundaries; restrict permissions and access policies |
| Running rootless yet still mounting rootful Docker socket | App gains path to high-privilege daemon | Remove mount; use narrow admin API or isolated builder |

### 6.3. Data Ownership Risks During Migration

When migrating from rootful Docker to rootless or altering subordinate ID ranges, numeric owners in image stores/volumes can change. Directly copying a rootful data root to a rootless user **is not a universally safe operation**. Identify supported image/volume export/import methods, back up application data, take consistent snapshots, and test restores — especially for databases and stateful workloads.

If backups carry UIDs outside the new mapping range, files can become unreadable or show overflow IDs. Never declare migration complete solely because containers start; verify **accurate data reads/writes, owners, ACLs, recovery time, and post-restart integrity**.

### 6.4. Required Test Results

| Test Type | Goal | Valid Evidence |
| --- | --- | --- |
| Positive storage | Approved process reads/writes test volume and survives restart intact | UID map + file owner + data checksum tests |
| Negative host file | Container cannot read/write dummy root-owned file outside host user rights | Proper permissions and mapping; denial confirmed for permission reason |
| Negative secret scope | Workload cannot read unmounted/ungranted credentials | Mount inventory, file ACLs, identity scope, and lab test |
| Backup/restore | Data restores into rootless runtime under new mapping | Restore drill, data integrity, logs, and ownership |
| Storage performance | Pull/build/run stay within SLO and quotas | Disk/inode/latency metrics per driver and filesystem |

**Note:** A negative test failing because "the file does not exist inside the container" only proves the path was not mounted, not that UID mapping is strong. To test host rights, prepare dummy resources, verify mounts and real permissions, and confirm the exact blocking mechanism.

## 7. CI/CD and Supply Chain: Rootless Builders Can Still Hold High-Privilege Credentials

### 7.1. Building Images Rootless Does Not Guarantee Pipeline Security

Rootless builds reduce the chance that a Dockerfile step, build dependency, or builder exploit directly impacts a rootful host. Yet pipelines still hold **registry push tokens, package registry credentials, signing keys, build caches, and source/artifact access**. If an untrusted PR job holds those credentials, an actor can tamper with artifacts or harvest secrets even on a rootless builder.

```mermaid
flowchart LR
    PR[Untrusted PR code] --> RUNNER[Rootless CI runner]
    RUNNER --> CACHE[Build cache / user home]
    RUNNER --> REG[Registry token if injected]
    RUNNER --> SOCK[Rootless builder socket]
    CACHE --> R[Residual risk: poisoned data/cache]
    REG --> R2[Residual risk: push rights or secrets]
    SOCK --> R3[Residual risk: containers/artifacts under same daemon user]
    RELEASE[Separate trusted release] --> SIGN[Signer + provenance + deploy gate]
```

**Distinction to make:** Running a build tool in a separate user namespace does not isolate **two jobs sharing a user/runner** if they share `HOME`, Docker socket, cache, or secret mounts. Different rootless build tools (Docker RootlessKit, rootless BuildKit, rootless Podman, containerized builders) carry distinct prerequisites and limits; never infer from a product name that every underlying tool runs unprivileged.

### 7.2. Pipeline Trust Matrix

| Job / Code Source | Suitable Builder Privileges | Permitted Credentials | Residual Risk & Controls |
| --- | --- | --- | --- |
| Untrusted PR | Isolated, low-privilege, short-lived builder/runner | Only tokens needed to read public/narrow-scoped source/deps | No signing keys, deploy keys, production registry push tokens, or rootful sockets |
| Internal integration test | Rootless builder with controlled caches | Scoped, expiring environment test credentials | Prevent PR caches from overwriting trusted artifacts without validation |
| Trusted release | Builder/release job separated by identity, network, and approval | Time- and scope-limited signing/provenance/registry push | Protect release workflows, signers, and registry rights; verify digests |
| Production deploy | Policy-enforced deploy service/controller | Environment-scoped deployment identity | Never grant full Docker Engine/Kubernetes API to unneeded jobs |

**Verification path:** For PR jobs, test that the environment lacks signing/production tokens, cannot open release/host sockets, and cannot write to out-of-scope target artifacts. For release jobs, verify digest pinning, scan/SBOM/provenance, and policy gates. A passing `docker build` never proves supply-chain isolation.

### 7.3. Rootless Does Not Replace Secrets Management

Inside containers, mounted Secrets, environment variables, workload identities, or token files remain readable by authorized processes. An attacker exploiting app code can use valid tokens to call databases, cloud APIs, or registries regardless of host UID mapping.

Separate controls include least-privilege service accounts, per-task secret injection, short-lived tokens, rotation, keeping credentials out of images/CI logs, isolating user homes, and withholding trusted release secrets from untrusted jobs. If a workload needs no Kubernetes API access, consider `automountServiceAccountToken: false`; for cloud workload identity, audit effective RBAC/IAM rather than Linux UIDs alone.

## 8. Networking: Rootless Networking Is Not Policy-Isolated Networking

### 8.1. User-Mode Networking Still Allows Outbound Connections

Rootless Docker/Podman can use RootlessKit, `slirp4netns`, `pasta`, or other backends per version/config. This solves connectivity when the host user lacks root rights to configure the network stack. **It is not a deny-all firewall**, nor does it block an RCE-compromised process from calling databases, cloud metadata, or the Internet if routing and auth permit.

Meanwhile, port forwarding can alter **source IP**, localhost semantics, IPv6/UDP support, and performance depending on backend. That affects both **security** (IP-based policies, identity audits) and **operations** (latency, reconnects, DNS).

### 8.2. Path-Based Network Risk Analysis

| Network Path | Residual Risk | Control at the Right Boundary |
| --- | --- | --- |
| Internet → rootless app | App flaws, authn/authz bypass, DoS, public listeners | TLS ingress/proxy, application auth, rate limits, WAF where appropriate |
| App → database | Credentials or network paths enabling over-broad queries | DB auth/roles, network ACLs/egress controls, secret scoping |
| App → cloud metadata API | Reachable metadata endpoint dispensing credentials | Cloud IAM, metadata access blocks, egress policies, SDK identity controls |
| App → host-local services | `localhost`/host namespace varies by backend, differing from rootful | Verify reachability and auth on admin services, host firewall |
| Rootless engine → registry | Image trust, tokens, and supply-chain paths need protection | TLS verification, registry ACLs, signatures/provenance, digest pinning |
| Admin → rootless engine API/socket | Clients can control engine user's assets | Socket permissions, SSH/mTLS, admin network, API authorization, auditing |

Never assume rootless Docker `--network=host` behaves like rootful daemons; some RootlessKit configs target the rootless environment's network namespace. To check whether "host ports/localhost are exposed", test directly on the target engine/backend/node rather than guessing from flag names.

### 8.3. Low Ports, Port Publishing, and Host Privilege Changes

Rootless typically faces limits publishing low ports like 80/443 due to host user rights and forwarder mechanics. The preferred approach is binding **unprivileged ports** (e.g., 8080/8443) behind a platform-managed reverse proxy/gateway. Altering `net.ipv4.ip_unprivileged_port_start`, adding file capabilities to port helpers, or widening host rights to bind low ports is an **additional security decision** requiring independent review.

If adopting rootless leads to exposing unprotected public ports just to keep an app running, **total residual risk can rise** even though the daemon holds fewer host privileges. Always verify client auth, source IP propagation, firewalls, ingress routes, and stability across backend switches.

## 9. Availability: Cgroup Limits, User Services, and DoS Risk

### 9.1. Rootless Can Run Without Enforcing Resource Limits

A rootless engine can launch containers even when user-level cgroups lack delegated controllers. In rootless Docker, many CPU/memory/PIDs limits depend on **cgroup v2 with systemd delegation**, varying by version and configuration. If the engine skips or lacks support for a limit, a buggy app or code-execution actor can consume unexpected resources within node/user bounds.

**Residual risk here is availability**, not just host compromise. A rootless multi-tenant runner setup might curb root takeovers while causing node contention/OOM if resource accounting fails to enforce. Having `--memory=256m` in a script is not evidence; verify the kernel actually caps processes.

### 9.2. User Services, Socket Lifecycles, and Logout/Reboot

Rootless Docker running under a regular user account places its socket in `XDG_RUNTIME_DIR` and may use the systemd user manager. Linger policy, user sessions, startup units, storage permissions, and login/logout decide whether the daemon stays alive or restarts on reboot. Instability breaks build/deploy pipelines, causes CI to connect to the wrong daemon, or tempts operators into manually switching back to the rootful socket.

### 9.3. Availability Risk Table

| Hazard | Conditions Causing Impact | Required Evidence | Remediation |
| --- | --- | --- | --- |
| RAM/CPU/PID exhaustion | Cgroup limits un-delegated or unenforced | Cgroup mode/controllers, bounded limit tests, and metrics | Cgroups v2/systemd delegation, quotas, and workload isolation |
| Disk/inode exhaustion | User data root/cache/volumes lack quotas/cleanup | Disk/inode metrics, build cache inventory, alerts | Quotas, cache policies, storage capacity plans |
| Daemon stops on logout | Improper user manager/linger lifecycle | Lab logout/relogin tests, service logs | Reviewed user service startup/linger, recovery playbook |
| Incompatible data root/volumes | Unsupported backing NFS/overlay/FUSE/idmap | Pull/build/run/backup tests and real driver | Supported local storage, right driver, migration plan |
| Network backend regression | Userspace network throughput/semantics mismatch design | P95/P99, error rates, DNS/source-IP tests | Revise proxy/network driver architecture, canary/rollback |
| CI silently falls back to rootful | Rootless daemon errors and script hits default Docker socket | Context/endpoint audits, intentional failure tests | Fail closed, explicit socket/context, no silent fallback |

Embed availability **go/no-go gates** into security reviews: if a high-SLA app's rootless setup currently lacks cgroup enforcement or tested data recovery, **it is not yet production-ready**. Options include updating node OS, isolating runners, adopting another supported backend, or deferring migration with documented compensating controls.

## 10. Kubernetes: Pod User Namespaces Do Not Mean a Rootless Platform

### 10.1. Real Scope of `hostUsers: false`

On Kubernetes, kernel, and CRI runtime versions supporting it, `spec.hostUsers: false` requests a **user namespace for the Pod**. This reduces Pod process UID/GID privileges relative to the host. It **does not make kubelet, CRI/`containerd`/`CRI-O`, or the control plane run unprivileged**, nor does it replace `runAsNonRoot`, seccomp, capabilities, NetworkPolicy, RBAC, or image trust.

| Control | Scope | Residual Risk |
| --- | --- | --- |
| Pod user namespace | Maps Pod process UID/GID per runtime | Shared kernel, volume compatibility, Kubernetes API/SA tokens, networking |
| `runAsNonRoot` | Application process identity | Kubelet/CRI retain privileges; secrets/capabilities/mounts need review |
| Pod Security Standards (Baseline/Restricted) | Admission policy for Pod configurations per standard version | Does not guarantee network flows, secrets, IAM, or image provenance |
| Kubernetes RBAC | API authorization by identity and resource | Does not curb process syscalls/files; does not protect leaked credentials |
| Runtime/cgroup/kernel hardening | Node processes and resource controls | Does not replace app policies or tenant isolation |

Pod user namespace support varies across Kubernetes version, kubelet/CRI, kernel, filesystem, volume, and CSI driver. **Never assume every cluster fully supports `hostUsers: false`**, and never treat a `Running` Pod as proof all volume data mapped UID/GIDs cleanly. Test volume ownership, persistence, secret mounts, init containers, and admission policies on the target environment.

### 10.2. Risk of Enabling Userns with Over-Privileged Kubernetes Identities

Suppose Pod `orders-api` runs inside a dedicated user namespace yet holds a ServiceAccount permitted to read all namespace Secrets or update Deployments. Under RCE, if the ServiceAccount token stays accessible, an actor can call the **Kubernetes API using that token**. User namespaces do not render tokens harmless. Likewise, with high-privilege cloud workload identities, cloud rights live in IAM/APIs, not host UIDs.

Additional requirements: dedicated ServiceAccounts; least-privilege RBAC; disabling token auto-mount when unneeded; secret protection policies; API auditing; image digests/provenance; admission/PSA; restricting `hostPath`/host namespaces/`privileged`; network segmentation; and runtime monitoring. **Kubernetes API permissions and Linux permissions are two independent axes to assess.**

### 10.3. Combinations Requiring Compatibility Proof

With Pod userns, settings like `hostPID`/`hostIPC`/`hostNetwork`, `privileged`, `hostPath`, CSI volumes, `fsGroup`, idmapped mounts, and LSMs interact per runtime/version rules. Never write policies claiming "turning on `hostUsers: false` permits sensitive `hostPath`s" or "every volume automatically maps owners".

The real proof is: **PodSpec passes admission**, **runtime creates the user namespace**, **UID/GID mappings are verified**, **volumes read/write with right permissions**, and **functional and security tests pass on each node group**. A valid manifest whose Pod fails to mount volumes is an unresolved availability risk — never bypass it with `privileged`.

## 11. Building a Scored Risk Register Before and After Controls

### 11.1. Example: An Organization's Rootless Builder

Suppose a DevOps team wants to swap a rootful Docker builder for rootless BuildKit / rootless Docker on a runner VM. Code sources include external contributor PRs; release jobs are protected separately. Below are **illustrative scores for learning**, not real test results. Record `residual` strictly as a **conditional estimate**; keep status `INCONCLUSIVE` until infrastructure evidence arrives.

| ID / Asset | Threat Scenario and Conditions | Inherent `L×I` | Proposed Controls | *Estimated* Residual | Missing Evidence / Owner |
| --- | --- | --- | --- | --- | --- |
| `R-01` Host kernel/daemon | Untrusted build step hijacks rootful daemon/socket | `4×5=20` | Rootless builder, userns, no rootful socket; kernel updates | `2×4=8` | Socket/process/UID map check; Platform |
| `R-02` Release registry | PR job reads registry push token | `4×5=20` | Separated runners, per-job secrets, protected release workflow | `2×4=8` | Negative PR secret access test; CI owner |
| `R-03` User home data | Build container mounts runner's entire `$HOME` | `4×4=16` | Isolated home, narrow mounts, no signing keys, ACLs | `2×3=6` | Mount inventory + file permission test; DevOps |
| `R-04` Availability | Rootless cgroups un-delegated; job exhausts RAM/PIDs | `3×4=12` | Cgroup v2 delegation, quotas, bounded tests | `2×3=6` | Cgroup enforce test; SRE |
| `R-05` Supply chain | Malicious dependency enters released image | `3×5=15` | SBOM/scan/provenance, protected signer, release review | `2×4=8` | Trusted release simulation; Security |
| `R-06` Shared kernel | Namespace/kernel vulnerability exploited | `2×5=10` | Patching, seccomp/LSM, runtime updates, isolation | `1×5=5` | Host inventory/advisories + mitigation coverage; Platform/SecOps |
| `R-07` Shared rootless socket | Untrusted job under same user manipulates release container | `4×4=16` | Separate sockets/accounts/runners per trust domain | `2×3=6` | Cross-job socket denial test; CI owner |

**How to read:** `R-01` drops visibly because rootless caps engine privileges, yet max impact stays high if a kernel bug or indirect privilege path exists. `R-02` **is not reduced by rootless alone**: reduction comes from separating credentials/runners. `R-04` could even **increase** post-migration if cgroups stop enforcing; the residual score in the table holds **only after** delegation/tests pass.

`L×I` scores are chosen for comparison, **not measured probabilities**. While a control remains unverified, record `residual = UNKNOWN` or retain the inherent score for decisions rather than claiming `8/25` is achieved. Risk owners must sign off per organizational risk appetite and review intervals.

### 11.2. Traceable Risk Register Record Template

```yaml
# Risk assessment template, NOT a Kubernetes resource.
risk_id: R-ROOTLESS-EXAMPLE-01
asset: build-runner-host
scenario: untrusted_pr_job_can_use_builder_daemon_socket
actor_and_initial_access: contributor_code_executed_by_ci
inherent_risk:
  likelihood: 4
  impact: 5
  score: 20
proposed_architecture: isolated_rootless_builder_per_trust_domain
controls:
  - no_rootful_docker_socket_in_untrusted_jobs
  - unprivileged_user_and_reviewed_uid_mapping
  - no_release_secrets_in_pr_runner
  - enforced_cgroup_limits_and_egress_policy
  - updated_kernel_and_runtime_with_seccomp_lsm
required_evidence:
  - runtime_rootless_identity_readback
  - negative_cross_domain_socket_access
  - negative_release_secret_access
  - resource_limit_test
residual_risk:
  likelihood: NOT_ASSESSED
  impact: NOT_ASSESSED
  confidence: LOW
decision: INCONCLUSIVE
owner: platform-security
risk_approver: designated-risk-owner
review_by: REPLACE_WITH_APPROVED_DATE
```

This YAML is a **worksheet**; it creates no enforcement or admission rule on its own. In practice, results and evidence IDs belong in a central store linked to commits/image digests/runner versions/policy revisions. Replace `NOT_ASSESSED` only once evidence exists; never pre-fill `ACCEPTED` to bypass approval.

### 11.3. Assessing Residual Risk by Layer Rather Than One Label

```text
ROOTLESS_DECISION
  Host privilege:       Reduced / Not reduced / Unknown
  Kernel attack surface:Reduced / Remaining / Unknown
  Secrets/IAM exposure: Reduced / Remaining / Unknown
  Storage/volume access: Controlled / Overbroad / Unknown
  Network reachability: Controlled / Overbroad / Unknown
  Resource isolation:   Enforced / Not enforced / Unknown
  Supply chain trust:   Verified / Missing / Unknown
  Audit and recovery:   Ready / Not ready / Unknown
  Overall decision:     GO / CONDITIONAL_GO / NO_GO / INCONCLUSIVE
```

**Never average away a severe flaw:** if a rootless builder still holds release signing keys inside an untrusted job, supply-chain risk can be a **blocker** even if CPU/disk/network tests pass. Similarly, if the host kernel is end-of-life without security patches, rootless rights cannot make residual risk low.

## 12. Deciding: Rootless, Alternative Controls, or Not Yet Deploying

### 12.1. Options and Trade-Offs

| Option | Key Benefit | Conditions and Costs | Best Fit When | Avoid When |
| --- | --- | --- | --- | --- |
| **Rootless Docker Engine** | Reduces daemon rights compared to rootful | Userns/subuid/subgid, rootless networking/storage, cgroup delegation, user service | Compatible builders/dev workstations/APIs with clear socket/identity governance | Workloads need irreplaceable host devices/net admin; resource controls unmet |
| **Rootless Podman** | Containers belong to regular user without equivalent Docker daemon architecture | Network/storage backends, systemd user, OCI runtime support | Podman-compatible workflows needing account isolation | Toolchains strictly require Docker-specific APIs with no compatibility plan |
| **Rootful Docker + `userns-remap`** | Bounds container process host UIDs | Daemon remains root; mapping and volumes can be complex | Cannot move daemon rootless yet, still want lower process rights | Rootful socket/API is handed to untrusted jobs and assumed safe |
| **Rootful daemon + non-root app/hardening** | Minimal toolchain disruption, supports host features | Engine API stays high-privilege; must protect socket and host | Legacy systems incompatible yet, governed by exception and containment | Non-root image is used to claim the daemon is rootless |
| **Kubernetes Pod userns** | Separates Pod process UID/GID from host where supported | API/kubelet/CRI/kernel/CSI versions and policy combinations | Cluster supports it and volumes/mounts pass testing | Expected to make kubelet/CRI rootless or replace RBAC/PSA |
| **Isolated VM or node pool** | Different isolation boundary reducing cross-domain blast radius | Resource/operational overhead, separate patching | High-risk untrusted multi-tenancy or kernel risk needs stronger isolation | Lacking capacity to maintain and monitor VMs/nodes |

**No single option always wins.** If enabling rootless for a workload forces adding `privileged` exceptions, sensitive bind mounts, or running an unmonitored rootful daemon alongside it, evaluate the **final resulting architecture** rather than comparing a rootless flag against an imaginary baseline.

### 12.2. Conditional Decision Tree

```mermaid
flowchart TD
    A[Specific workload / actor / asset] --> B{Can run supported userns and runtime?}
    B -->|No| X[Change node/OS/runtime or pick another option]
    B -->|Yes| C{Does functional need require high host rights?}
    C -->|Yes| D[Redesign: API, narrow node agent, device plugin, dedicated VM]
    C -->|No| E{Do rootless storage/network/cgroup tests pass?}
    D --> E
    E -->|No| F[Mitigate/redesign architecture; current NO_GO]
    E -->|Yes| G{Secrets, socket, CI, IAM, kernel controls reviewed?}
    G -->|No| H[Residual risk INCONCLUSIVE or high]
    G -->|Yes| I[Score residual risk and confidence]
    I --> J{Within risk appetite and guardrails?}
    J -->|Yes| K[GO / canary / monitor]
    J -->|No| L[NO_GO, mitigate further, or authorized exception]
```

### 12.3. Decide Per Workload, Not by Slogan

**Case A — Stateless API:** The app only needs HTTP 8080, DNS, database access, and an owned cache volume. Engine/rootless is supported, cgroups/network/volume tests pass, and secrets are scoped. This can typically reach **GO after canary**, needing no special host devices/privileges; still verify app auth and database roles.

**Case B — Node exporter:** Needs specialized APIs to inspect host networking/processes/devices. A rootless engine may fail requirements; piling on exceptions creates fresh risks. A sounder design splits out a dedicated, least-privilege, reviewed node agent while keeping the remaining API/collector non-root or rootless. Never treat "vendor agent asks for `privileged`" as proof of full assessment.

**Case C — Untrusted CI build:** A rootless builder cuts risk to a rootful daemon, yet if untrusted PR jobs hold registry push/signing keys, the decision must be **NO_GO or INCONCLUSIVE** until runners and credentials are separated. Rootless is one layer, not a substitute for the PR-to-release trust boundary.

**Case D — Contending multi-tenant workloads:** If mutually untrusted parties share one rootless user and socket, an actor can affect other tenants' containers/volumes in that engine. Separate users/engines/nodes or adopt VMs/other sandboxes and verify cross-tenant isolation. One shared rootless daemon never makes multi-tenancy safe on its own.

### 12.4. Go, Conditional Go, and No-Go Criteria

| Decision | Illustrative Conditions | What to Record |
| --- | --- | --- |
| `GO` | Evidence on target environment, critical controls pass, residual risk within appetite | Owner, revisions, scope, alerts, rollback, review trigger |
| `CONDITIONAL_GO` | Minor low/medium risks open with guardrails and approver sign-off | Canary scope, expiry, metric thresholds, remediation plan, stop conditions |
| `NO_GO` | Critical secret exposure, uncontrolled rootful socket use, missing critical cgroups, unsupported kernel, or no recovery | Blocker, owner, alternative design, and reassessment date |
| `INCONCLUSIVE` | Missing evidence/test permissions or unverified active backend | Open questions, test assignee, environment, and deadline |

Exact thresholds depend on organizational policy and data classification. **Never use `CONDITIONAL_GO` as an indefinite exception**, nor treat `INCONCLUSIVE` as temporary safety. For high privileges or critical data, missing evidence may itself act as a blocker.

## 13. Security Requirements and Compensating Controls per Residual Risk

To move past vague statements like "rootless is better", translate the risk register into **testable requirements**. A good requirement states *target, scope, pass criteria, test, evidence, and owner*.

| ID | Proposed Security Requirement | Positive Test | Negative Test | Control Owner |
| --- | --- | --- | --- | --- |
| `SEC-RL-01` | Designated workloads must run on a **verified rootless engine**, never hitting a rootful socket via another path | Engine info + process identity + `uid_map` + matching user socket | Untrusted job cannot connect to `/var/run/docker.sock` or production daemon | Platform |
| `SEC-RL-02` | Each trust domain has dedicated accounts/sockets/caches/volumes; no shared release secrets | In-domain job builds/pulls approved images | PR job cannot read signing keys, registry push tokens, or release sockets | DevOps/Security |
| `SEC-RL-03` | User namespaces and filesystem permissions bound host file access | App reads/writes granted volumes per mapping | Accessing dummy out-of-permission host-owned file is denied for right reason | Platform/Storage |
| `SEC-RL-04` | CPU/memory/PIDs cgroups enforce per resource plan | Test workload within limits runs cleanly | Bounded small-limit test is capped by expected controller | SRE |
| `SEC-RL-05` | Rootless networking opens no extra admin endpoints/egress beyond requirements | Designed DNS/TLS/DB/reverse proxy traffic works | Endpoints outside allowlist blocked by policy in the right dataplane | Network/SRE |
| `SEC-RL-06` | Kernel/runtime, seccomp/LSM, and userns policies governed against baseline | Engine operates with approved patches/profiles | Relaxed profiles/rights or drifted engine versions trigger policy/alerts | Platform Security |
| `SEC-RL-07` | Image/registry provenance and credentials separated from runtime rights | Trusted release signs/publishes exact image digest | Untrusted job cannot push/overwrite release artifacts | AppSec/DevOps |
| `SEC-RL-08` | User services, storage, and workloads recover within operational bounds | Lab reboot/restore drill passes | Simulated service outage triggers no silent rootful fallback | SRE |
| `SEC-RL-09` | For Pod userns, version/CRI/CSI policies tested on target environment | Pod with userns and valid volume runs with right owners | Unsupported or policy-violating configs rejected with clear reasons | Kubernetes Platform |
| `SEC-RL-10` | Audits link actor, engine, image, container, and permission changes | Benign test generates audit event to right owner | Missing audits/unauthorized socket access triggers actionable alert | SecOps |

**Important:** Testing "file not visible" differs from testing "file present yet UID mapping blocks reads". Testing "port unrouted" differs from testing "TLS rejects client"; both can be useful yet prove different boundaries. Evidence must state **where** the request was blocked and why.

### 13.1. Control Classification: Preventive, Detective, Corrective

| Type | Examples | Risk Addressed | Limitations |
| --- | --- | --- | --- |
| **Preventive** | Rootless userns, enforced cgroups, no rootful socket mounts, network deny, RBAC, seccomp/LSM | Blocks or narrows attacker actions | Does not guarantee every exploit path is gone |
| **Detective** | Runtime process/socket telemetry, kernel/LSM events, CI audits, registry logs, inventory drift | Detects compromise indicators or loosened permissions | Without coverage/logging or owners, alerts cannot guarantee recovery |
| **Corrective** | Credential rotation, approved image rollout, runner/node isolation, data restore, kernel patching | Cuts dwell time and post-incident damage | Restarting a rootless daemon alone fails if secrets or nodes were affected |

Organizations must never reduce residual likelihood for a *detective control* as if it blocked the initial exploit syscall. Monitoring lowers **dwell time and impact**, whereas initial exploit success still depends on preventive controls.

## 14. Plan for Verifying Rootless and Residual Risk in an Authorized Environment

### 14.1. Distinguishing Three Evidence Tiers

| Tier | Examples | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| **Declared** | Docker context named `rootless`, Pod `hostUsers: false`, CI policy | Intended design is written down | Engine/processes actually run that way and limits enforce |
| **Runtime state** | Rootless engine identity, security options, socket path, UID map, cgroup driver | Runtime signals align with active rootless | App data/secrets/networks are protected along every path |
| **Positive/negative tests and observation** | Userns mapping, resources, file ACLs, secret separation, network policy, recovery tests | Concrete proof across each tested boundary | Absolute proof of zero future bugs |

**No single command proves both rootless and low risk.** Multiple checks are needed because the Docker CLI can target the wrong daemon; container UID 0 can be mapped; and a container can declare cgroup limits that remain unenforced.

### 14.2. Read-Only Checks for Rootless Docker

Run these only on **authorized** hosts/VMs under the user account expected to run the engine. Context name `rootless` is common yet not guaranteed in every install; substitute your verified socket/context.

```bash
# View Linux host identity and allocated ID ranges.
id
grep -F "$(id -un):" /etc/subuid /etc/subgid 2>/dev/null || true

# Distinguish active context/daemon endpoint.
docker context ls
docker context inspect rootless

# Specify context explicitly rather than relying on default context.
docker --context rootless info --format '{{json .SecurityOptions}}'
docker --context rootless info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Inspect host cgroups and user manager state where supported.
stat -fc %T /sys/fs/cgroup
systemctl --user status docker 2>/dev/null || true

# Read mapping of current shell (NOT container mapping).
cat /proc/self/uid_map
cat /proc/self/gid_map
```

**Proper interpretation:** `docker context inspect rootless` reveals only endpoint config; `docker info` must be checked for **SecurityOptions containing rootless indicators**, data root, and daemon process user. `cat /proc/self/uid_map` in a host shell usually describes only the shell's current user namespace, **not container mappings**. To see a container's map, inspect a process inside that exact container/namespace or via authorized platform telemetry.

Never run `docker run --privileged`, `sudo docker`, mount the rootful socket, or disable LSMs to prove rootless. If an inspection tool asks for unusual privileges, follow approved observability workflows or staging labs; never break the boundary you are testing.

### 14.3. Observation Commands for Rootless Podman and Kubernetes Pod Userns

```bash
# On a host with validly installed Podman, run as regular user.
podman info

# Some Podman versions allow querying rootless flag directly.
podman info --format '{{.Host.Security.Rootless}}'

# On a cluster and namespace with read permissions.
kubectl -n security-lab get pod <pod-name> -o yaml
kubectl -n security-lab describe pod <pod-name>
kubectl -n security-lab get events --sort-by=.lastTimestamp
```

In Kubernetes, cross-check `hostUsers`, `runAsUser`, `securityContext`, volumes, actual PodSpecs, and kubelet/CRI events. Runtime mapping checks must follow cluster access rights and image contents (many distroless images lack shells). A `Running` Pod with `hostUsers: false` **does not prove kubelet or CRI became a rootless daemon**; these are two distinct models.

### 14.4. Mandatory Separation of Positive and Negative Tests

| Test ID | Positive Test (Valid Behavior) | Negative Test (Out-of-Scope Right/Path) | Expected Evidence |
| --- | --- | --- | --- |
| `VER-MODE` | Rootless engine starts and app serves requests | Commands/CI do not silently fall back to rootful context | Process identity, socket, `SecurityOptions`, CI logs |
| `VER-IDMAP` | UID/GID mapping and test volume operate | Host-root-owned dummy data cannot be written illicitly | Mapping, owner/ACL, lab-prepared test file |
| `VER-SOCKET` | Authorized admin user reads engine metadata | Other users/workloads cannot call out-of-scope rootless/rootful sockets | Socket permissions, denied access test, audits |
| `VER-SECRET` | Trusted release obtains scoped token in authorized session | PR job cannot read release registry tokens/signing keys | CI secret mapping, negative test, identity logs |
| `VER-NET` | HTTP/DNS/TLS/DB/registry operate | Out-of-policy egress/admin endpoints denied | Flow tests, firewall/CNI logs, auth logs |
| `VER-CGROUP` | Small workload runs within resource budget | Bounded lab workload cannot exceed declared controller | Engine cgroup details, measured limits, test results |
| `VER-STORAGE` | Build/pull, volume restart, and restore succeed | Out-of-permission host files stay unreachable | Driver info, checksums, ACLs, restore records |
| `VER-LIFECYCLE` | User service works across reboot/logout as required | User service outage triggers no automatic privileged/rootful fallback | Service logs, pipeline fail-closed test, recovery report |
| `VER-KERNEL` | Engine runs with approved kernel/runtime seccomp/LSM | Configuration drift or policy-violating userns exceptions detected | Host inventory, advisories, policy/alert test |

Never attempt destructive tests, fork bombs, reading real secrets, or kernel exploits to "prove" rootless. Negative tests should use **dummy files with prepared permissions**, **empty dummy endpoints**, and **lab runners/clusters**. For cgroups, use bounded test workloads with timeouts and small resource budgets per approved workflow.

### 14.5. Gherkin Acceptance Criteria

```gherkin
Feature: Rootless engine and residual-risk controls

Scenario: An approved application runs through the intended rootless daemon
  Given an approved image digest and a dedicated unprivileged engine user
  And the platform meets documented userns, storage and cgroup requirements
  When the application starts, handles requests and completes a restart test
  Then the engine identity and socket correspond to the rootless configuration
  And UID/GID mappings and resource limits match the approved evidence
  And the application's functional checks pass

Scenario: An untrusted CI job cannot access release assets
  Given a job executing untrusted pull-request code
  When the job attempts to use resources outside its assigned trust domain
  Then it cannot connect to the production daemon socket
  And it cannot read release signing keys or registry push credentials
  And the denial and execution identity are recorded for review

Scenario: Failure does not trigger an uncontrolled privilege fallback
  Given the rootless user service is intentionally unavailable in a lab
  When a build job requests its configured builder endpoint
  Then the job fails with an actionable error
  And it does not silently switch to a rootful Docker daemon
```

Gherkin is a **test specification**, not execution evidence. Switch test `status` to `PASS` only after capturing observed results, context (image digest, user, node, runtime, identity), and evidence links.

### 14.6. Sample Acceptance / Non-Acceptance Evidence Template

```yaml
# Illustrative worksheet, NOT executed test results.
verification_id: ROOTLESS-RISK-REVIEW-EXAMPLE-01
workload: buildrunner
environment: staging-lab
engine_mode: expected_rootless
host_user: REPLACE_WITH_APPROVED_IDENTITY
image_digest: REPLACE_WITH_TRUSTED_IMAGE_DIGEST
kernel_version: REPLACE_WITH_OBSERVED_KERNEL
engine_version: REPLACE_WITH_OBSERVED_ENGINE
storage_driver: REPLACE_WITH_OBSERVED_DRIVER
cgroup_mode: REPLACE_WITH_OBSERVED_MODE
security_policy_revision: REPLACE_WITH_ACTUAL_REVISION
tests:
  - id: VER-MODE
    expected: PASS
    observed: NOT_RUN
  - id: VER-SOCKET
    expected: DENIED_OUT_OF_SCOPE
    observed: NOT_RUN
  - id: VER-SECRET
    expected: DENIED_OUT_OF_SCOPE
    observed: NOT_RUN
  - id: VER-CGROUP
    expected: LIMIT_ENFORCED
    observed: NOT_RUN
decision: INCONCLUSIVE
owner: platform-security
evidence_reference: REPLACE_WITH_SECURE_TEST_REPORT
```

After testing, append timestamp, tester, commit SHA, rootless runtime version, firewall/CI rules, and test bounds. **Never include keys/tokens or sensitive details in open reports**, even when evidence intends to prove security.

## 15. Exceptions, Accepted Risk, and Risk-Reduction Plans

### 15.1. When Is an Exception Needed?

A workload may not yet fit rootless cleanly because it requires a specific host device/interface, the kernel lacks the needed storage driver, cgroup delegation is incomplete, or vendor software is incompatible. That **does not force** choosing `--privileged` or keeping a rootful daemon for everything. You can isolate a specialized agent from the app, use official APIs/drivers, switch storage backends, select a compatible node pool, or schedule upgrades.

If the organization still chooses rootful/privileged or relaxed modes, the record must state the **residual risk accepted by an authorized approver**, never "it's rootless so no exception needed".

### 15.2. Exception Record Template

```yaml
# Governance exception record, not a policy automatically enforced by runtime.
exception_id: EX-ROOTLESS-EXAMPLE-01
workload: host-device-observer
environment: restricted-node-pool
owner: platform-observability
risk_approver: designated-security-risk-owner
requested_exception: rootful_component_for_specific_device_api
business_justification: REPLACE_WITH_VERIFIED_TECHNICAL_REQUIREMENT
reason_rootless_not_yet_possible: REPLACE_WITH_TEST_OR_VENDOR_EVIDENCE
alternatives_considered:
  - dedicated_host_service_with_narrow_API
  - supported_device_plugin_or_kernel_interface
  - separate_rootless_application_and_privileged_observer
scope:
  hosts: APPROVED_NODE_SET_ONLY
  service_account: APPROVED_IDENTITY_ONLY
  image_digest: REPLACE_WITH_APPROVED_DIGEST
  mounts_and_capabilities: REPLACE_WITH_REVIEWED_MINIMAL_SCOPE
compensating_controls:
  - host_and_daemon_socket_access_restrictions
  - isolated_node_placement_and_patch_baseline
  - image_provenance_and_registry_policy
  - runtime_telemetry_and_incident_playbook
acceptance_tests:
  - function_test_with_minimal_required_access
  - deny_unapproved_workload_privilege_escalation
  - check_no_untrusted_ci_job_has_host_socket
residual_risk: NOT_ASSESSED
confidence: LOW
expiry: REPLACE_WITH_APPROVED_DATE
reassessment_trigger: kernel_or_runtime_or_vendor_capability_changes
remediation_plan: replace_rootful_requirement_with_narrow_supported_API
decision: PENDING_APPROVAL
```

This record does not automatically activate RBAC, admission, kernel policies, or firewalls. **Enforcement configs must match the approved scope**: an exception for a host device observer must never expose the full rootful socket to all CI jobs or all workloads in a namespace.

### 15.3. Compensating Controls Cannot Replace Core Preventive Measures

| Unresolved Risk | Temporary Compensating Control | Exception Retirement Condition |
| --- | --- | --- |
| Must run one rootful component | Dedicated node, restricted RBAC/SSH/daemon access, no untrusted code, monitoring | Tested alternative least-privilege API/agent available |
| Userns blocked by distro security policy | Use authorized VM/node pool or keep hardened model; never disable LSM globally | Approved kernel/OS/runtime policy support |
| Cgroup resource limits unenforced | Cap concurrent jobs, VM quotas, resource monitoring, and node isolation | Cgroups delegation and bounded resource tests pass |
| Rootless storage lacks stateful workload support | Keep stateful service on supported backend, backups/restore tests | Volume/CSI/storage-driver compatibility verified |
| Registry token not yet isolated from build runner | Pause running untrusted PRs on that runner; implement CI isolation | Negative token-access test passes |
| Runtime auditing still missing | Restrict to small canary plus extra host/runner/CI logs | Alert/evidence pipeline has owner and end-to-end test |

Never "compensate" for host compromise risk solely with monitoring if isolation and access control are missing. Likewise, to curb DoS when cgroups are absent, you may enforce **infrastructure-level VM limits** if tested, yet never claim cgroup limits inside the rootless engine are active; record the exact layer enforcing policy.

### 15.4. Mandatory Reassessment Triggers

- Kernel, distro, or user namespace/LSM/seccomp configuration upgrades.
- Container runtime, RootlessKit/Podman backend, image runtime, or OCI runtime changes.
- Subordinate UID/GID range edits, host user ownership shifts, or NFS/local storage/CSI driver changes.
- CI runner trust model, Git permissions, registry signing/push tokens, or build cache strategy changes.
- Network backend, reverse proxy, egress policy, public port exposure, or cloud identity changes.
- Added/changed volumes, runtime socket mounts, `privileged`/host namespaces, or ServiceAccount permissions.
- Discovery of kernel/runtime CVEs affecting active user namespace models.
- Changes in SLO, tenant sensitivity, node placement, incidents, or audits invalidating prior assumptions.

Approvers may mandate periodic reviews even without visible changes. Exception expiry dates should trigger review alerts rather than silently rolling over to `ACCEPTED` indefinitely.

## 16. Monitoring Residual Risk and Incident Response

### 16.1. Signals to Track

| Layer | Signal | Why It Matters to Residual Risk | Primary Owner |
| --- | --- | --- | --- |
| Host/kernel | Kernel/LSM audits, userns policy drift, unpatched runtime advisories | Shared-kernel attack surface persists | Platform/SecOps |
| Engine/socket | New rootless daemon, changed socket permissions, out-of-scope clients, CLI targeting rootful | Designed user/engine boundary may be lost | Platform |
| Host user | User added to `sudo`/`docker` group, new SSH keys/creds, anomalous home mounts | Host user risk rises even if engine is rootless | IAM/Platform |
| CI/registry | Signing keys invoked by strange jobs, out-of-process registry pushes, artifact drift | Rootless does not stop release/token abuse | DevOps/AppSec |
| Storage | Owner UID/GID drift, anomalous cache/volumes, disk/inode saturation | Loss of integrity/availability or exposure of shared user assets | SRE/Storage |
| Network | New listeners/egress, unexpected reachability to host admin endpoints | User-mode networking does not auto-block policy-violating flows | Network/SecOps |
| Cgroups | Memory/PIDs limits unenforced, node resource pressure | DoS remains viable even without host root | SRE |
| Kubernetes | `hostUsers`, PSA labels, `privileged`, `hostPath`, RBAC/SA token drift | Pod userns does not protect those other privileges | K8s Platform/SecOps |

Alerts should carry `cluster/host`, host user, engine mode, socket/context, container/Pod UID, image digest, node/kernel/runtime revision, timestamp, actor identity, policy/risk/exception ID, and **expected impact**. For CI, link repo/PR/runner ID, workflow, job role, registry events, and credential identity. Keep private keys/tokens out of logs; enforce retention and access controls per policy.

### 16.2. Detecting Rootful Fallbacks

A dangerous failure mode occurs when a CI script tries calling the rootless daemon, hits a connection error, and falls back to `docker` with no explicit context — hitting the rootful daemon. The pipeline stays green while every rootless assumption built on labels becomes false.

Design countermeasures:

- In trusted workflows, specify **explicit Docker context/socket** and verify mode at job start.
- Block untrusted runners from accessing the rootful socket at OS/permission level, not merely hiding `DOCKER_HOST`.
- When the rootless endpoint is unavailable, **fail closed** with an actionable error instead of switching silently to privileged/rootful.
- Alert whenever clients/jobs access off-inventory sockets or engine mode diverges from baseline.
- Intentionally stop the rootless service once **in the lab** and verify the pipeline halts cleanly without silently switching paths.

This is a classic **configuration drift** risk: rootless may look right in design docs yet fail at runtime execution.

### 16.3. Response Playbook When Rootless Workload Compromise Is Suspected

**Example:** Telemetry detects a rootless build job calling an out-of-workflow registry endpoint and probing another socket. It is unknown whether data was stolen. Response must separate **user privilege scope** from **signs of kernel/host compromise**.

| Phase | Action | Required Evidence and Outcome |
| --- | --- | --- |
| Confirm | Identify runner/user, process, image digest, engine socket, UID map, job/PR, and alert source | Confirm actor/foothold and real mode; avoid confusing rootful with rootless |
| Contain | Stop anomalous job/builder; isolate runner/network/credentials per playbook and authority | Stop repeat execution; preserve evidence before wiping environment where feasible |
| Preserve data | Gather CI logs, Docker/Podman events, host user service logs, runtime telemetry, network flows, registry audits, file owner/volume metadata | Establish timeline; store sensitive logs securely |
| Assess scope | Check which user home/secrets/sockets/caches/volumes the actor could reach; check process/kernel anomalies | Never declare "safe" just because daemon isn't root; never claim host-root compromise without evidence |
| Revoke | Revoke/rotate potentially exposed registry/cloud/SSH/CI credentials; disable abused users/sessions | Old credentials verified rejected via approved tests |
| Recover | Replace runner/daemon/image from trusted sources; restore volumes if integrity impacted; handle host/node separately if compromise suspected | Functionality and privileges re-verified |
| Re-validate | Re-run rootless identity, socket separation, resource/network/secret negative tests, and audits | Fresh evidence meets risk register criteria |
| Lessons learned | Update CI trust model, rootless controls, host policies, residual risks, and playbooks | Assigned owner, deadline, review triggers, and preventive actions |

If evidence shows kernel/host compromise, **restarting the rootless daemon or deleting containers is insufficient**; investigate the node, credentials, and co-located workloads per IR procedures and consider node reimaging. Conversely, a routine `EPERM` file error during migration is not automatically an attack; triage accurately.

## 17. Capstone Exercise: Deciding Whether to Adopt Rootless for CI and API

### 17.1. Hypothetical Context

A SaaS organization operates:

- **`build-a`**: Linux CI runner using a rootful Docker daemon to build images from internal and external contributor PRs; release jobs hold signing/push rights.
- **`payments-api`**: public API reading a database via workload identity, using Redis/cache and a report volume; currently non-root in containers on a rootful node runtime.
- **`node-observer`**: agent needing host kernel/network metrics via its own image/DaemonSet.

The platform team proposes switching **every workload** to rootless to reduce container escape risks. Yet preliminary surveys have yielded only these unverified statements, **not execution evidence**:

| Code | Initial Information | Unknowns |
| --- | --- | --- |
| `A1` | `build-a` ran rootless Docker setup on one test VM | Do production runners have compatible userns/LSM/subuid/subgid, storage, and cgroups? |
| `A2` | PR and release jobs share Linux user `ci-runner` | Do they share `HOME`, caches, sockets, registry tokens, and signing keys? |
| `A3` | `payments-api` sets `USER 10001` in image | What additional benefit would a rootless daemon bring on the actual deployment platform? |
| `A4` | API volume holds data and owners under current UID | Will new UID mapping break volume reads/writes/restores? |
| `A5` | CI nodes run cgroup v2 | Are user-level controllers delegated and have limit tests passed? |
| `A6` | Rootless networking worked on a developer laptop | Are backend, DNS, source IP, latency/egress compatible with production? |
| `A7` | `node-observer` requests host interface access | Does a narrower API/agent exist? Which functions does rootless support? |
| `A8` | Kubernetes cluster version supports some userns features | Have CSI/CRI/volumes, PSS, and SA/RBAC been tested on the real cluster? |
| `A9` | Security team operates image scanner, SBOM, and image signing | What is the state of kernel patching, runtime monitoring, secret scopes, and socket ACLs? |

**Your task is not to turn on rootless in production**, but to deliver **workload-by-workload architectural decisions**: `GO`, `CONDITIONAL_GO`, `NO_GO`, or `INCONCLUSIVE` with required evidence, owners, and remediation plans.

### 17.2. Required Deliverables

1. Identify assets and T0 actors for `build-a`, `payments-api`, and `node-observer`; draw trust boundaries across untrusted PRs, release, registry, app users, nodes, kernel, and cloud IAM.
2. Write at least **six threat scenarios**, covering rootful Docker socket, release key exposure, shared rootless user, host volume ACLs, cgroup DoS, kernel/userns, and Pod API tokens.
3. For each scenario, document **which controls rootless provides** and **which risks remain**, alongside C/I/A impacts, preconditions, and confidence levels.
4. Build a **conditional** pre/post `L×I` risk register; never fill in low residual scores without evidence.
5. Propose architectures for **all three workload types** — choosing rootless builders, separated releases, Pod user namespaces, non-root apps, narrow agents, or dedicated node pools/VMs as needed.
6. List needed controls: kernel patch/LSM/seccomp, user/subuid mapping, socket access, network controls, cgroup limits, storage/backups, image trust, RBAC/IAM, and runtime monitoring.
7. Design at least **six positive/negative tests**; each recording expected, observed (initially `NOT_RUN`), environment, owner, and evidence source.
8. Draft an exception if `node-observer` needs rootful privileges: node scope, image digest, minimal Linux/host mounts, approver, expiry, and retirement path.
9. Build a canary and rollback plan for `build-a`, ensuring signing keys stay protected and **no rootful fallback** triggers if the rootless service fails.
10. State which cases require immediate `NO_GO` and which stay `INCONCLUSIVE` pending evidence.

### 17.3. Example Assessments and Conditional Decisions

| Workload | Conclusion (**Not Yet Test Results**) | Expected Decision | Verification Needed Before Go |
| --- | --- | --- | --- |
| `build-a` untrusted PR | Rootless can lower builder host rights, yet sharing an account with release is high supply-chain risk | `NO_GO` for **shared runner model**; split runners/users and re-review risk | PR cannot read release creds or rootful socket; cgroups/storage/rootless identity pass |
| Trusted release job | Needs image trust and sign/push rights, not necessarily a rootful daemon | `INCONCLUSIVE` for new rootless release architecture | Signing identity separation, provenance/digest, audits, dependency compatibility |
| `payments-api` | Non-root app already limits some rights; rootless or Pod userns may further cut host UID risk | `INCONCLUSIVE` pending volume/CRI/CNI/functional tests | Volume owner/backup, network/DB, SA token, seccomp/LSM, SLO |
| `node-observer` | Some functions may legitimately need host APIs/devices | `NO_GO` for lift-and-shift if functions are incompatible | Split component, alternative API, per-need permissions, and exception |

**Clear distinction:** `NO_GO` on a **specific design** does not mean "never use rootless anywhere". Teams can reach `GO` after fixing trust boundaries and testing. Likewise, never assume the API must stay rootful simply because CSI/volume support is unverified; the right call there is **gather evidence first**.

### 17.4. Decision Worksheet

| Risk / Asset | Pre-Control `L×I` | Rootless Control | Additional Controls | Tests / Evidence | Residual & Confidence | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Host daemon in `build-a` | TBD | Rootless user/daemon | No rootful socket; kernel patching | `VER-MODE`, `VER-SOCKET` | UNKNOWN/LOW | Platform |
| CI signing/registry | TBD | Not directly addressed | Split PR/release identities, token scope | `VER-SECRET`, CI audits | UNKNOWN/LOW | DevOps |
| API volume owner | TBD | UID mapping | Volume ACL/backup/CSI checks | `VER-IDMAP`, `VER-STORAGE` | UNKNOWN/LOW | Storage |
| API credentials/IAM | TBD | Not directly addressed | Token scopes, RBAC, secret manager | SA/credential negative tests | UNKNOWN/LOW | AppSec |
| Cgroup availability | TBD | Not auto-enforced | Cgroup v2 delegation/quotas | `VER-CGROUP` | UNKNOWN/LOW | SRE |
| Kernel/userns | TBD | Cuts host rights; shared kernel stays | Patching, LSM/seccomp, node isolation | `VER-KERNEL` | UNKNOWN/LOW | Security |

Learners complete the table after authorized simulations or lab runs. **Never lower residual scores merely for proposing an undeployed control.**

### 17.5. Grading Rubric

| Criterion | Meets Expectations When |
| --- | --- |
| Focused on residual risk | Does not equate rootless with zero risk; identifies both reduced and remaining limits |
| Conditional threat model | Clear actors, T0, boundaries, assets, preconditions; never jumps from RCE straight to host compromise |
| Model differentiation | Separates rootless daemon, rootful `userns-remap`, non-root app, and K8s Pod userns |
| Risk register | Includes inherent/residual, confidence, owner, evidence, and decision thresholds |
| Layered controls | Covers kernel/userns, storage, cgroups, network, secrets/IAM, CI/supply chain, runtime logs |
| Validation | Both positive/negative tests, observed results, exact denial reasons; no fake PASS |
| Go/no-go and exceptions | Keeps untrusted PRs off release secrets; exceptions carry scope/expiry/remediation |
| Operations/IR | Covers canary, fail-closed, rollback, alert owners, triage, and clean recovery |

## 18. Misconceptions That Frequently Skew Rootless Decisions

| Incorrect Claim | Why Wrong or Incomplete | Accurate Assessment |
| --- | --- | --- |
| "Rootless prevents container escapes." | Shared kernel and userns surface remain; risk depends on bugs and rights | Review kernel/LSM/seccomp, applicable CVEs, runtime versions, and exact threat paths |
| "Rootless does nothing because it uses the host kernel." | Eliminating a rootful daemon removes a major privilege path | Compare daemon/process rights and real host impact without dismissing benefits |
| "Dockerfile `USER 10001` means rootless Docker." | App UID differs from daemon UID; daemon may stay root | Inspect daemon process, context/socket, `SecurityOptions`, and UID mapping |
| "`userns-remap` makes the Docker daemon run without root." | Rootful daemon still administers the host; only container processes remap | Assess daemon API/socket separately from app/container UIDs |
| "Pod `hostUsers: false` means full rootless Kubernetes." | Only a Pod user namespace when runtime-supported | Review kubelet/CRI/API/CSI and audit control-plane privileges separately |
| "Root in a container equals host root." | UID 0 in a user namespace can map to an unprivileged host UID | Inspect `uid_map`/`gid_map` and test host permissions in lab |
| "Rootless engine sockets aren't risky." | Authorized clients can manage all assets of the engine user | Separate users/trust domains; protect sockets/SSH/TLS and audit |
| "Using a rootless builder protects signing keys." | CI/runner keys/tokens may remain accessible | Split untrusted PRs from releases; run negative secret-access tests |
| "No host UID 0 means the app can't read secrets." | Secrets mounted/granted to the app remain readable via app rights | Scope secrets, workload identities, mounts, and authz properly |
| "A new kernel makes user namespaces completely safe." | Distro/LSM/userns policies and advisories vary per environment | Verify patch policy, runtime support, and threat model |
| "Having `/etc/subuid` means rootless is secure." | Still need `/etc/subgid`, helpers, real mapping, engine socket, and mounts | Check the whole chain: UID/GID, engine/processes, and filesystem ACLs |
| "Rootless Docker always enforces `--memory`/`--pids-limit`." | Cgroup v2/systemd delegation and controllers may be insufficient | Check cgroup info and run lab resource limit tests |
| "Rootless networking blocks egress automatically." | User-mode networking permits connections per active backend/routes | Enforce egress ACLs, firewalls, IAM, and network flow tests |
| "Using port 8080 instead of 80 means network security is done." | Unprivileged ports do not supply auth, TLS, or rate limits | Test reverse proxies/ingress and application security |
| "Rootless makes mounting `$HOME` safe." | Host users often store keys, tokens, and sensitive data there | Mount narrow scopes, use dedicated users, keep secrets out of app volumes |
| "Scanner PASSED, so rootless residual risk is low." | Image scans do not prove network/host rights/CI keys/cgroups | Map controls to exact risks and run negative tests |
| "Pod is Running, so UID mapping and volumes work." | Pod can run while data ownership/restore breaks | Test file ownership, persistence, and restore drills on real CSI |
| "No alerts means no incidents." | Sensor coverage and retention may lag while rootless abuse occurs | Verify audit pipelines, sensor coverage, and alert drills |
| "If rootless breaks, switch to rootful temporarily without reporting." | Drops safety boundaries precisely during failure conditions | Fail closed, require owner/approved exception, alert on fallbacks |
| "One low residual score proves all assets are safe." | Averages can mask leaked signing keys or host admin sockets | Track risks per asset/C-I-A; never average away blockers |
| "Turning on more tools always lowers the score." | Controls help only if targeting the right threat path and verified | Link every control to tests, outcomes, and confidence |

## 19. Checklist for Approving or Rejecting a Rootless Choice

### 19.1. Scope and Threat Model

- [ ] Defined workload, environment, assets, actors, T0, trust boundaries, and C/I/A impacts.
- [ ] Distinguished rootless daemons, rootful `userns-remap`, non-root containers, and Kubernetes Pod userns; avoided interchangeable jargon.
- [ ] Listed attack paths reduced by rootless and **remaining paths** per asset.
- [ ] Inventoried shared user/socket/cache/node environments, deploy privileges, and who can alter runtime modes.
- [ ] Separated inherent risk, residual risk, accepted risk, and unverified risk with a clear comparison baseline.

### 19.2. Host Kernel and Linux Privileges

- [ ] Kernel/distribution, unprivileged userns policy, LSM, and seccomp have support matrices and security updates.
- [ ] Subordinate UID/GIDs, helpers, and `uid_map`/`gid_map` mappings verified on actual engines/processes.
- [ ] Avoided `privileged`, host namespaces, `hostPath`, or overly broad capabilities to "fix" rootless without proven justification.
- [ ] Reviewed host user rights: `sudo`/`docker` group, SSH/cloud/registry credentials, home ACLs, and indirect privileges.
- [ ] Process exists to handle kernel/runtime advisories and retest when security policies change.

### 19.3. Sockets, Data, Storage, Networking, and Resource Controls

- [ ] Docker/Podman context/socket confirmed to hit the **right rootless engine**, with zero silent fallback to rootful.
- [ ] Avoided mounting rootful Docker/CRI sockets or secret-holding `$HOME` into workloads needlessly.
- [ ] Separated users/engines/runners by trust domain; never mixed untrusted PRs and trusted releases under one account/socket/credential.
- [ ] Storage driver, filesystem, ownership/ACLs, volume persistence, backups/restores, and quotas tested with dummy data.
- [ ] CPU/RAM/PIDs resource limits enforced via cgroup v2/delegation or evidenced alternative layer.
- [ ] Rootless networking, DNS/TLS, ingress/egress, host-local APIs, source IP, and SLOs tested on the real backend.
- [ ] User service lifecycles/logout/reboot, recovery, disk pressure, and rootless network helpers monitored.

### 19.4. CI, Kubernetes, Secrets, and Provenance

- [ ] Images digest-pinned with organizational scan/SBOM/provenance/signing trust checks.
- [ ] Untrusted CI jobs never receive release signing keys, production registry push tokens, cloud credentials, or privileged daemon sockets.
- [ ] Kubernetes Pod userns (if used) matches API/kubelet/CRI/kernel/CSI versions; Pod volume/owner tests pass.
- [ ] Audited ServiceAccounts/RBAC/cloud IAM/secret mounts, Pod Security Admission, and Linux rights independent of rootless.
- [ ] Network/admin APIs protected by proper authn/authz rather than treating UID mapping as API authorization.

### 19.5. Risk Decision, Validation, and Response

- [ ] Risk register documents assets, actors/T0, preconditions, inherent/residual scores, confidence, control owners, and evidence refs.
- [ ] Positive tests for function and negative tests for out-of-scope access capture `expected`, `observed`, denial reasons, and test scope.
- [ ] Critical blockers such as leaked release keys, rootful fallbacks, unsupported kernels, or unenforced limits trigger clear **no-go** for that scope.
- [ ] Decision recorded as `GO`, `CONDITIONAL_GO`, `NO_GO`, or `INCONCLUSIVE` with an approver aligned to risk appetite.
- [ ] Exceptions specify business justification, scope, expiry, compensating controls, owner, review triggers, and remediation plans.
- [ ] Canary/rollout/rollback designed to **avoid unintended privilege widening** and prevent data loss across UID mapping/volume shifts.
- [ ] Auditing covers engines/sockets/runners, registry/CI events, kernel/runtime telemetry, owner alerts, and incident response playbooks.
- [ ] Risk register is reassessed whenever images, kernels, runtimes, networking, storage, IAM, CI trust, or admission rules change.

## Conclusion

**Rootless is a highly valuable privilege-reduction measure under the right conditions, yet never an absolute security guarantee.** It can substantially shrink privileges held by daemons and container processes against the host, while the **shared kernel, user namespace attack surface, host user data, administrative sockets, secrets, CI/supply chains, networking, cgroups, storage, and operations** remain surfaces requiring control.

In `DEVSECOPS_CONTAINER_SECURITY`, choosing rootless must flow from **threat models and evidenced residual risk**, never solely from an engine name, config field, or startup check. The right workflow is **identify assets and T0 → compare privilege models → run technical tests and compensating controls → build a confidence-backed risk register → make owner-approved go/no-go calls → canary, audit, rollback, and reassess**. A sound decision does not force rootless on every workload: it selects **the privilege reduction best suited to the workload's function, data, kernel, infrastructure, and the level of risk the organization can genuinely control**.
