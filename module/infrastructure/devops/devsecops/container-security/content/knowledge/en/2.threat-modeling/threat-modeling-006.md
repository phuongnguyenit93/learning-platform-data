# Application Exploitation, Privilege Escalation, and Container Escape Scenarios

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Threat Modeling  
> **Focus:** analyzing attack chains from a compromised application to privilege expansion inside the container, crossing isolation boundaries, accessing host resources or the orchestration plane; identifying preconditions, monitoring signals, and defensive controls.
>
> Content uses hypothetical scenarios and **authorized read-only observation/verification commands in lab environments**. The objective is identifying, preventing, and investigating risks; it does not require deploying exploit code or testing unauthorized systems.

## 1. Learning Objectives and Links to Container Security

In DevSecOps, critical questions do not stop at *whether an image has vulnerabilities*. Keep asking: **if an application inside a container is compromised, how far can the attacker go?**

After completing this lesson, learners will be able to:

1. Distinguish **application exploitation**, **in-container privilege escalation**, **container escape**, **host compromise**, and **cluster lateral movement**.
2. Map attack chains across trust boundaries: Internet → application → container → kernel/host or Kubernetes API.
3. Identify enabling preconditions: application vulnerabilities, overly broad runtime privileges, sensitive mounts, over-privileged tokens, unpatched kernel/runtime.
4. Analyze at least three paths: via **OS privileges**, via **runtime/host management interfaces**, and via **workload identities and the control plane**.
5. Build a **preconditions – impact – evidence – controls – residual risk** table for each scenario.
6. Construct detection, containment, remediation, and post-fix verification steps.

Within this module, threat modeling ties directly to secure image construction, vulnerability scanning and SBOMs, registry protection, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. **No single control** can replace all remaining defensive layers.

## 2. Understanding Compromise Levels Accurately

### 2.1. Five Levels to Distinguish

| Level | What happened | Attacker's actual privileges | Equates to container escape? |
|---|---|---|---|
| **A. Application exploitation** | Input-handling, dependency, or config flaw permits unauthorized actions | May only read data, bypass auth, or run commands under app identity | **No** |
| **B. Container process control** | Can execute code inside the workload's namespaces/cgroups | App user rights, file mounts, network, provided credentials | **No** |
| **C. Internal escalation** | From unprivileged UID to UID 0 or extra capabilities inside container | Higher privileges **within the scope and mappings** granted to the container | **Not automatically** |
| **D. Crossing container–host boundary** | Impacting host resources via kernel/runtime or accidentally exposed host rights | May read/write host or control host processes/daemons | **May be container escape or equivalent impact; must state mechanism** |
| **E. Expanding impact to other systems** | Using tokens, network, or APIs to reach other workloads, namespaces, clusters, or cloud | Privileges matching captured identities and connections | **Not necessarily**; can pivot without escaping the container |

**Example:** an app running as UID 10001 in a Pod suffers remote code execution (RCE). The attacker holds only the **application process's** rights; if they read a service account token and call the Kubernetes API via overly broad RBAC, they can compromise the cluster **without ever running code on the host**. Conversely, a container running as UID 0 can still be constrained by capabilities, seccomp, Linux Security Modules (LSMs), user namespaces, and mount permissions.

### 2.2. Isolation Mechanisms and What They Do Not Guarantee

- **Namespaces** scope a process's view of PID, mount, network, IPC, UTS, and user resources. They are not virtual machines and do not provide separate kernels.
- **Cgroups** limit or track CPU, memory, and process counts. They mitigate resource exhaustion, not privilege escalation.
- **Linux capabilities** partition special privileges; powerful capabilities such as `CAP_SYS_ADMIN` require careful review.
- **Seccomp** filters system calls; default profiles vary by runtime and deployment environment.
- **AppArmor/SELinux** enforce mandatory access control depending on kernel, policies, and configuration.
- **User namespaces/rootless** change user mappings and engine execution rights, reducing some privilege consequences; they do not eliminate kernel, application, or secret risks.
- **Kubernetes RBAC/NetworkPolicy/Pod Security** protect distinct surfaces: API permissions, network flows, and workload configuration.

**Analytical rule:** to claim *container escape* is possible, specify **which boundary is crossed, via which capability, and what the actual host impact is**. Having a shell or running as root inside a container is insufficient evidence.

## 3. System Model and Trust Boundaries

Consider the hypothetical **ShopBox** system:

- Internet users access `checkout-api` through a gateway/Ingress.
- The application runs inside a Pod container in the `shop` namespace under an unprivileged user.
- The application accesses a database and calls `payment-api`.
- Workloads run on Linux worker nodes featuring kubelet, a container runtime, and a kernel.
- The Kubernetes API manages Pods, Secrets, Roles, ServiceAccounts, and nodes; a registry supplies built images.

### 3.1. Data Flow and Potential Attack Path Diagram

```mermaid
flowchart LR
    U["User / Internet"] -->|HTTPS: untrusted data| GW["Gateway / Ingress"]
    GW -->|Internal HTTP| APP["checkout-api in Pod"]
    APP -->|Allowed connection| DB[("Database")]
    APP -->|Internal API| PAY["payment-api"]
    APP -. "Mounted token if enabled" .-> KAPI["Kubernetes API"]
    KAPI --> NODE["Kubelet / container runtime"]
    REG["Image registry"] -->|"Image by tag/digest"| NODE
    NODE --> CT["Container process"]
    CT --> KERNEL["Kernel and host resources"]
    APP -. "Data / secrets" .-> SEC["Secret store"]
```

This diagram illustrates **logical flows**, not a requirement that the app must call the Kubernetes API or Secret store. Verify those connections against deployment configs.

### 3.2. Marking Trust Boundaries

| Boundary | Less-trusted side → side to protect | Threat modeling questions |
|---|---|---|
| **T1: External → app** | Requests, file uploads, headers, JSON → business logic | Is input validated? Authn/authz enforced? Exploitable dependencies? |
| **T2: App → OS process** | Application logic → process, files, shell, secrets | When an app bug occurs, what do process privileges allow? |
| **T3: Container → host** | Namespaces, mounts, capabilities → kernel, host filesystem, daemons | Are sensitive mounts/sockets/devices present? Host write ability or kernel/runtime flaws? |
| **T4: Workload → control plane** | Service account token → Kubernetes API | Is the token needed? What does RBAC grant? What Pods does admission allow? |
| **T5: Pod → internal services** | Network egress → DB, APIs, metadata service | Are network segmentation, TLS/mTLS, and service auth enforced? |
| **T6: Build/registry → node** | External artifacts → executed workload | Is image origin trusted? Where are digests, signatures, SBOMs, and policies checked? |

**Assets to protect** include customer data, payment credentials, application secrets, service account credentials, Kubernetes control rights, daemon/runtime sockets, node hosts, images, and pipeline integrity. Different assets and boundaries demand different choke points.

### 3.3. General Attack Chain

```mermaid
flowchart TD
    E["1. Entry point: API / dependency / image / credential"] --> F["2. Initial capability: read data or execute inside app"]
    F --> P{"3. Are privileges or resources exposed?"}
    P -->|"Process/file permissions"| I["Escalate inside container"]
    P -->|"Host mount / runtime socket"| H["Directly impact host or runtime"]
    P -->|"ServiceAccount / cloud credentials"| A["Access APIs and other resources"]
    P -->|"No expansion path"| B["Contain compromise scope"]
    I --> K{"Kernel/runtime bug or host access?"}
    K -->|"Yes, conditions met"| H
    K -->|"No"| B
    H --> D["Impact host or co-located workloads"]
    A --> C["Pivot in cluster / cloud per granted rights"]
    D --> R["Detect, isolate, respond"]
    C --> R
    B --> R
```

Arrows represent **conditional possibilities**, not guaranteed sequences. Verify every branch using configs, versions, effective permissions, and observed behavior.

## 4. Scenario 1 — From Application Vulnerability to Container Foothold

### 4.1. Context and Assumptions

`checkout-api` exposes endpoints for cart processing and promo codes. An input-parsing library has a flaw, or the app passes unvalidated input into a dangerous sink. Depending on the bug, an attacker may bypass auth, read sensitive data, perform SSRF, or execute code in the **application process context**.

**Preconditions:**

- The affected endpoint is actually reachable from the attacker's network vantage point.
- The deployed code/dependency version and execution path contain a reachable flaw.
- A mechanism delivers crafted input to the vulnerable sink and process privileges permit post-exploitation actions.

**What must not be inferred automatically:** a CVE in a scan report **does not prove** the app executes the vulnerable code path; RCE likewise **does not prove** root or host escape.

### 4.2. Assumption Chain and Blocking Points

| Stage | Attacker capability | Evidence to inspect | Controls to block or reduce impact |
|---|---|---|---|
| 1. Reach | Send requests to vulnerable endpoint | Ingress/access logs, API inventory, network map | Reduce exposure, authentication, input validation, WAF as an added layer |
| 2. Exploit app | Trigger unintended application actions | App errors, stack traces, anomalous processes, telemetry | Patch code/dependencies, security testing, update image |
| 3. Pod footprint | Act under application UID/GID | Process tree, `id`, `/proc`, runtime events | Non-root, `no-new-privileges`, seccomp, LSMs, minimal capabilities |
| 4. Local collection | Read files or env vars accessible to process | File access, audits, secret inventory, volume config | Minimize secrets, read-only filesystem, ACLs/permissions |
| 5. Outbound comms | Traffic to reachable endpoints | DNS queries, outbound connections, network flows | NetworkPolicy/egress control, proxy allowlists, exfiltration detection |
| 6. Expansion | Discover host misconfigs or credentials/APIs | Mounts, sockets, SA token, RBAC, API audits | Ban sensitive socket mounts, least-privilege RBAC, Pod policies |

### 4.3. What Changes Inside a Container

Even if an app runs non-root with a read-only root filesystem, an attacker can still:

- Read data the process is authorized to access, including mounted or environment-injected secrets.
- Open network connections if egress is unrestricted.
- Exercise business permissions or service credentials to reach other systems.
- Write to explicitly granted writable volumes or temp directories if the app requires them.

Thus, **container hardening bounds blast radius**, yet does not substitute for fixing application bugs, secrets hygiene, and service-to-service authentication.

**Remember:** in risk statements, write *"attacker holds checkout-api process privileges"* rather than vague claims like *"attacker has cluster privileges"*.

## 5. Scenario 2 — Escalating from App User to Higher Privileges Inside the Container

### 5.1. Scope of “Privilege Escalation”

Suppose the process starts at UID 10001. The attacker has a foothold but cannot read a file owned by UID 0. If the environment has improper SUID/file capabilities, policies permit privilege escalation, or system software has a flaw, the attacker **might** seek higher rights.

Typical conditions to check:

- Does the app default to UID 0? Do Dockerfile `USER` and Pod `runAsUser` align?
- Are SUID/SGID files, binaries, or helpers requiring elevated rights present? Are they actually needed in the runtime image?
- Does `allowPrivilegeEscalation` / Linux `no_new_privs` block gaining extra privileges across `execve`?
- Which `capabilities` are present, especially those involving mounts, networking, namespaces, and processes?
- Are `seccompProfile`, AppArmor/SELinux, and user namespaces properly enforced?
- Do writable mounts and file ownership permit altering scripts, binaries, startup files, or sensitive data?

### 5.2. Distinguishing Privileges Across Dimensions

| Setting or state | Reasonable effect | Limitations to note |
|---|---|---|
| `runAsNonRoot: true` | Requires container process not to run as UID 0 per kubelet/runtime check | Does not revoke capabilities, tokens, network rights, or file permissions |
| `runAsUser: 10001` | Enforces specific UID for running app | Requires matching file, volume, and writable directory ownership |
| `allowPrivilegeEscalation: false` | Uses `no_new_privs` to curb privilege gain during execution | Does not mean current process lacks dangerous rights; exceptions/system specifics still need review |
| `capabilities.drop: ["ALL"]` | Strips capabilities managed by container configuration | Does not remove file or secret access already permitted to the UID |
| `readOnlyRootFilesystem: true` | Blocks writes to container root filesystem per runtime setup | Separately mounted volumes or tmpfs remain writable |
| `seccompProfile: RuntimeDefault` | Applies runtime's default syscall filter profile | Protection depends on runtime version; not an absolute sandbox |
| Rootless/user namespace | Decouples container privileges from host root | Does not stop app RCE or data leaks permitted to the process |

**Note:** UID 0 **inside a container** does not always equal UID 0 **on the host**, especially when user namespaces or rootless mode are configured. Conversely, without user namespaces and with sensitive mounts present, container root can drastically heighten impact.

### 5.3. Impact Analysis

In-container escalation can let an attacker read additional container files or manipulate sibling processes in the same namespace. However, reaching **host compromise** usually still requires an extra path such as:

1. a writable host mount;
2. a runtime socket/API holding host control;
3. shared host resources or special device/namespace privileges;
4. an exploitable kernel/runtime vulnerability in the real environment.

Multiple conditions must combine for the attack path to succeed. In threat modeling, tie each condition to verifiable data rather than broad speculation.

## 6. Scenario 3 — Host Impact via Sensitive Mounts or Container Runtime APIs

### 6.1. Bind Mounts / `hostPath` Expand Accessible Files

Containers normally have isolated mount namespaces and filesystems, yet operators can attach host paths into a container via Docker bind mounts or Kubernetes `hostPath`.

**Hypothetical scenario:**

- A file-processing workload receives an overly broad bind mount/`hostPath`.
- Process permissions allow reading or writing part of that host path.
- The app is compromised, and the attacker exercises the granted mount permissions.
- Host resources are read/modified without exploiting any kernel bug.

This is a **data-boundary bypass caused by mount configuration**, which can yield impact equivalent to container escape. In terminology, state accurately *host access via granted mount* rather than defaulting to *kernel escape exploit*.

Paths demanding strict control include runtime sockets, filesystems holding private keys, kubelet configs, node credentials, and directories storing other workloads' data. Not every `hostPath` carries identical risk; check **path, read/write mode, user mapping, and reachable data**.

**Choke points:** avoid `hostPath` when unneeded; use managed/CSI volumes; mount read-only when appropriate; enforce admission policies restricting `hostPath`; use minimal UID/GID and isolate sensitive workloads.

### 6.2. A Runtime Socket Is Administrative Authority, Not an Ordinary File

Docker Engine typically exposes a Unix socket like `/var/run/docker.sock`. Any client permitted to talk to a privileged daemon can instruct the daemon to perform elevated host actions under daemon rights. Mounting this socket into a container undermines security boundaries **even if the container app runs non-root**, provided socket access remains permitted.

In containerd/CRI-O systems, sockets and management APIs have different names and permission models; do not assume all runtimes mirror Docker. The crux is: **a runtime control socket carries the authority of the service behind it**.

| Inspection question | Evidence | Defensive decision |
|---|---|---|
| Does the workload need to speak to the runtime API? | Architecture, agent purpose | Never mount sockets for business applications |
| Which socket is attached? | Pod spec `volumes`/`volumeMounts`, Docker inspect | Remove sensitive mounts; use constrained APIs if genuinely needed |
| Who can call the socket? | UID/GID, file mode, runtime policy | Restrict groups/users; enforce strong host permissions |
| Under what rights does the API/runtime run? | Daemon/rootless config, ownership | Reduce engine privileges; harden host and node management |
| Are anomalous runtime actions monitored? | Daemon logs, Kubernetes audit, runtime telemetry | Alert on unexpected container creation, expanded mounts/namespaces |

### 6.3. `privileged` and Host-Sharing Flags

`privileged` mode in Docker/Kubernetes relaxes most restrictions, grants broad capabilities, and exposes devices; it dramatically increases host impact potential. Settings like `hostPID`, `hostIPC`, `hostNetwork`, or sensitive capabilities weaken specific isolation boundaries.

Avoid extreme assumptions:

- `hostNetwork: true` shares the host network namespace; **it does not prove** host filesystem write access.
- `hostPID: true` exposes host processes, though control depends on process privileges and policy.
- Granting `CAP_SYS_ADMIN` widens privilege surface substantially, though impact still depends on other restrictions.
- `privileged` is a very high-risk indicator; verify runtime/host details to establish exact impact.

**Rule:** every host-sharing privilege needs explicit justification, owner sign-off, policy scoping, and corresponding verification. Standard business apps do not require these settings.

## 7. Scenario 4 — Container Escape via Kernel or Container Runtime Flaws

### 7.1. Why a Shared Kernel Becomes a Risk Point

Linux containers share the node kernel. If a vulnerability exists in the kernel, runtime, or mount/namespace/process management, an attacker **might** bridge from container process control to off-container impact.

However, a CVE on the system only establishes **risk potential**, not guaranteed exploitability. Verify:

1. **Actual versions:** host kernel, container runtime, OCI runtime, engine, and patch level.
2. **Reachability preconditions:** can the attacker invoke the vulnerable interface/syscall or operation?
3. **Privilege prerequisites:** are specific capabilities, namespaces, filesystems, or mounted devices required?
4. **Mitigations:** seccomp/LSMs, user namespaces, rootless mode, runtime settings, backported patches.
5. **Detection and impact:** are there runtime traces, kernel alerts, crashes, or host file/process modifications?

### 7.2. Distinguishing “Has a CVE” from “Viable Exploit Path”

| Observed data | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Scanner reports CVE in an image package | Image has a version/advisory needing evaluation | Bug can escape to the host |
| Kernel version is older than advisory number | Need to verify distro backports and configuration | Kernel is definitely unpatched |
| Container holds strong capabilities | Attack surface increased; review grant path | Immediate container breakout is possible |
| Code execution inside Pod | Attacker has Pod-level foothold | Host is compromised |
| Runtime/kubelet logs show anomalies | Phenomenon requires investigation | Definitely a successful attack |
| Host filesystem written via mount | Data boundary crossed via mount/permissions | Kernel was exploited |

**Priority defenses:** update kernels and runtimes on a controlled cadence; govern node images; eliminate unneeded privileged workloads; apply seccomp/LSMs; reduce host mounts; restrict host code execution; monitor runtime and plan clean node replacement when compromise is suspected.

### 7.3. Differences Among Escape, Misconfiguration, and Lateral Movement

Record these three distinct cases differently in incident reports:

- **True escape via isolation flaw:** container process impacts the host unlawfully via a kernel/runtime/isolation bug.
- **Host impact via granted config:** container was given a privileged socket or mount by an operator and abused.
- **API/network pivot:** attacker uses legitimate credentials or network paths to affect other resources without necessarily running code on the host.

Accurate classification drives proper remediation. If the root cause is an overly broad runtime socket permission, patching app libraries will not close that boundary. If a Kubernetes token was abused, fix RBAC, token lifecycles, and API audits rather than only tweaking Linux capabilities.

## 8. Scenario 5 — From Pod to Control Plane via Workload Identity

A Pod can hold a ServiceAccount to invoke the Kubernetes API. When its token is mounted, any process able to read the token can use its granted privileges. This matters whenever an app is compromised, even if the container runs non-root without special host rights.

### 8.1. Assumption Chain

1. Attacker gains execution or file-read capability under the app process's rights.
2. Pod mounts a ServiceAccount token/credential readable by the process.
3. ServiceAccount holds excessive RBAC rights, e.g., reading Secrets in other namespaces, creating workloads, or modifying admin objects.
4. Attacker has network reachability to the Kubernetes API or target services.
5. Unexpected actions execute under a **valid identity**, requiring audits and behavioral anomaly detection to spot.

**Conditions to verify:** is the token actually mounted? What is `automountServiceAccountToken` on the Pod and ServiceAccount? What are token audience, TTL, and RBAC? Does egress reach the API endpoint? Do policies block creating privileged Pods?

Do not assume every service account can read Secrets; RBAC may be tightly scoped. Similarly, disabling token auto-mount when unneeded closes one path, yet **does not protect** other credentials issued to the app.

### 8.2. Permissions Worth Reviewing

| Permission group | Risk if misprovisioned | Recommended controls |
|---|---|---|
| `get/list/watch secrets` | Exposes app or sibling service credentials | Grant strictly needed secrets and scope; prefer dedicated secret delivery |
| `create/update pods` | Can launch workloads with risky configs if admission permits | Narrow RBAC combined with Pod Security Admission / policy |
| `exec/attach` into Pods | Expands interaction into other containers | Restrict debug/exec subresources and audit usage |
| `impersonate` or managing RoleBindings | Can expand identities/privileges if misconfigured | Separate admin and workload roles; restrict escalate/bind/impersonate |
| Cloud permissions bound to workload identity | Read/write off-cluster cloud resources | Least-privilege IAM, per-workload identities, cloud audit |

### 8.3. Distinguishing Kubernetes Risk from Host Risk

A Pod might create another Pod via the API if permitted, yet succeeding **does not prove** the attacker directly escaped the original container. Conversely, if the API allows creating privileged workloads and nodes run them, consequences can reach the node/host layer. Evaluate **API permissions + admission settings + runtime privileges** as an integrated chain.

**Multi-layered defense:**

- Dedicated ServiceAccount per workload; never reuse admin accounts.
- Set `automountServiceAccountToken: false` if the app needs no Kubernetes API access.
- Least-privilege RBAC; review `pods/exec`, Secrets, and RBAC management permissions.
- Configure suitable Pod Security Standards (typically targeting **Restricted** for business apps) in enforce mode rather than audit/warn alone where feasible.
- Secure network egress, token lifetimes, and cloud IAM.
- Monitor Kubernetes audit logs for service accounts making rare API calls or anomalous mutations.

## 9. Scenario 6 — Image or Registry Tampering Before Execution

Not every intrusion begins with a request hitting the app. Attackers can target builds, dependencies, CI accounts, or registries to inject malicious code into deployed images.

**Hypothetical example:** a build pipeline pulls a hijacked dependency or an image tag is retargeted post-approval. The app starts with an unexpected binary. Workload privileges, network egress, and secrets still dictate the resulting damage.

| Stage | Assets to protect | Controls |
|---|---|---|
| Source/dependencies | Code, packages, lockfiles | Reviews, SCA, dependency pinning, provenance |
| Build | Runners, build secrets, Dockerfiles | Runner isolation, proper secret mounts, Dockerfile checks |
| Image | OS packages, app packages, metadata | Vulnerability scanning, SBOMs, artifact inspection |
| Registry | Repositories, tags, push/pull rights | RBAC, MFA for human accounts, audits, tag/digest protections |
| Deployment | Approved images | Deploy by digest, verify signatures/attestations per policy |
| Runtime | Process rights, secrets, network | Least privilege, segmentation, telemetry, incident response |

**Distinction:** an SBOM lists components; vulnerability scanning checks known-vulnerability feeds; a digest pins exact artifact bytes; signatures/attestations verify origin and workflow. None of these **prove the app has zero logic bugs** or replace runtime behavioral monitoring.

## 10. Conditional Risk Assessment Along Chains

Instead of writing terse notes like *“Pod can escape: Critical”*, express the chain **entry point → existing privileges → boundary to cross → missing preconditions → affected assets**.

### 10.1. Threat Scenario Template

| Field | What to record |
|---|---|
| ID/Name | E.g., `TM-ESC-03: App RCE + hostPath write` |
| Assets and owners | Host node, credentials, workloads, data |
| Entry point | Public endpoint, image, CI, registry, or credential |
| Initial capability | Read-only, SSRF, code execution at specific UID |
| Crossed boundaries | T2/T3/T4/T5/T6 in the DFD |
| Mandatory preconditions | Mount rights, socket access, RBAC, vulnerable versions, egress |
| Current evidence | Pod spec, Docker inspect, scanners, audits, kernel/runtime versions |
| Impact | Data read, service disruption, host/cluster impact |
| Preventive controls | Code fixes, updates, least privilege, admission |
| Monitoring/detection | App/process logs, K8s audits, network flows |
| Residual risk | Which conditions remain outside control? |
| Assignee and verification | Responsible team, deadline, post-fix test |

### 10.2. Prioritization Scoring Example

A preliminary **likelihood (1–5) × impact (1–5)** scale can guide workshops. It is an internal discussion aid, **not** formal CVSS, and should not serve as a rigid conclusion when data is missing.

| Illustrative scenario | Likelihood (L) | Impact (I) | Score L × I | Prioritization rationale |
|---|---:|---:|---:|---|
| Public RCE + accessible privileged daemon socket | 4 | 5 | 20 | Direct path from public endpoint to runtime/host control in the hypothetical setup |
| Public RCE + token holding only namespace `get pods` | 4 | 2 | 8 | Foothold exists, but API scope is constrained |
| Image has package CVE, vulnerable code path unused | 2 | 3 | 6 | Needs exploitability verification; do not mark “exploited” |
| Privileged workload limited to isolated lab node | 2 | 4 | 8 | Dangerous privileges; exposure and real assets are lower than production |

Values **only illustrate scoring logic**. In real systems, weigh exposure, exploit preconditions, data sensitivity, monitoring, confidence, and pivot potential; avoid letting a numeric product replace qualitative analysis.

### 10.3. STRIDE Applied to Containers

| STRIDE Category | Example in container systems | Defensive questions |
|---|---|---|
| **S — Spoofing** | Using a leaked ServiceAccount token to call APIs as a valid workload | Who issues identity, how long do tokens live, are audience/rights bounded? |
| **T — Tampering** | Swapping image artifacts/tags or editing files on writable host mounts | Are digests, signatures, permissions, and change audits enforced? |
| **R — Repudiation** | Inability to trace who launched a privileged Pod or changed a registry tag | Are K8s audits, registry audits, and CI logs complete and tamper-protected? |
| **I — Information disclosure** | Reading secrets from env vars, mounted files, or over-privileged APIs | Which data can the process read, and are secret lifecycles managed? |
| **D — Denial of service** | Workload exhausting CPU/RAM/PIDs and destabilizing the node | Are limits/requests, quotas, isolation, and alerts configured? |
| **E — Elevation of privilege** | From app foothold to internal root, runtime API, or cluster-admin | Are least-privilege boundaries and admission actually enforced? |

STRIDE simply ensures coverage across threat types. A complete attack path often spans multiple categories; do not force a scenario into a single box.

## 11. Building Defensive Controls at Transition Points

### 11.1. From Compromised Application to Minimal Damage

| Boundary | Preventive controls | Detection / verification |
|---|---|---|
| Entry point → app | AuthN/AuthZ, input validation, patching/SCA, testing, rate limiting | API logs, dependency inventory, SAST/DAST |
| App → filesystem/secrets | Non-root, proper permissions, minimal secret scope, read-only rootfs | Inspect users/mounts, anomalous file access |
| App → kernel/syscalls | Drop capabilities, seccomp, `no-new-privileges`, LSMs | Runtime policy state, syscall/process alerts |
| Container → host | Ban default host sockets/mounts/privileged, patch host/kernel | Pod spec admission, runtime/host telemetry |
| Workload → Kubernetes API | Minimal SA, RBAC, enforced admission, deliberate token mounts | Scoped `kubectl auth can-i`, K8s audit |
| Pod → internal network | NetworkPolicy + enforcing CNI, egress allowlists, service auth | Flow logs, bidirectional connectivity tests |
| Image → production | SBOM/scanning, provenance, digests, registry-to-deploy policies | Pipeline admission/logs, attestations |
| Node → incident response | Logging, image/host baselines, node lifecycle and rotation | Alerts, timelines, rebuild from trusted images |

### 11.2. Example Pod Using Privilege-Restricted Configuration

The snippet below uses a public image solely to **illustrate `securityContext` structure** in a lab; it is not a complete production manifest and omits digest pinning:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-example
  namespace: lab
  labels:
    app: hardened-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "id; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

**Explanation of each setting:**

- `automountServiceAccountToken: false` removes automatic token mounting when the app needs no Kubernetes API access.
- `runAsNonRoot`, `runAsUser`, `runAsGroup` enforce an unprivileged identity.
- `RuntimeDefault` applies the runtime's default seccomp profile.
- `allowPrivilegeEscalation: false` blocks privilege gain across execution.
- `capabilities.drop: ["ALL"]` minimizes kernel privileges inside the container.
- `readOnlyRootFilesystem: true` blocks writes to the root filesystem; real apps may need volumes/tmpfs for scratch data.
- `requests` and `limits` bound resource consumption, not access privileges.
- No `hostPath`, host namespaces, `privileged`, or runtime sockets.

A strong manifest **does not prove** controls are active: verify admission, live Pod state, network policies, IAM/RBAC, image provenance, and runtime behavior. Furthermore, Kubernetes **Pod Security Standards Restricted** does not require every setting in this manifest; items like read-only root filesystems are additional hardening practices.

### 11.3. Exceptions Require a Dedicated Process

Certain system agents—such as network plugins, storage drivers, host monitors, or kernel security agents—may require elevated host or capability access. Never grant `privileged` broadly to business apps for convenience.

For legitimate exceptions:

1. Document the **business need and exact kernel/host operations requiring privileges**.
2. Grant minimal scope: specific capabilities, mount paths, namespaces, node selectors/tolerations.
3. Isolate system workloads from business apps and restrict who can deploy them.
4. Establish a policy exception with owner, rationale, expiration date, and periodic review.
5. Monitor telemetry and reconcile observed behavior against declared needs.

## 12. Safe Observation and Verification with Tools

The commands below are **read-only configuration checks or restricted lab containers**. Run only on systems you are authorized to administer. You do not need to spawn malicious shells, grant `--privileged`, or run exploits to understand threat models.

### 12.1. Docker — Inspecting Granted Container Privileges

```bash
# Run on a lab host with Docker Engine and BusyBox image.
docker run -d --rm --name tm-observe \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 sleep 300

# Inspect user, capabilities, and no-new-privileges status.
docker exec tm-observe sh -c 'id; grep -E "^(CapEff|NoNewPrivs):" /proc/self/status'

# Inspect runtime configuration from the host.
docker inspect tm-observe --format \
  'Privileged={{.HostConfig.Privileged}} User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
docker inspect tm-observe --format '{{json .Mounts}}'

# Clean up lab container.
docker stop tm-observe
```

**Record in your learning log:** UID/GID, dropped capabilities, read-only rootfs, mount list. If a **different** container holds a host mount or runtime socket, do not jump to “it is being exploited”; document the exposure surface and verify why that privilege exists.

### 12.2. Kubernetes — Observing Pods and Policies

Example **read-only** commands for an authorized lab cluster:

```bash
kubectl get pods -n lab
kubectl get pod hardened-example -n lab -o yaml
kubectl describe pod hardened-example -n lab
kubectl get serviceaccounts -n lab
kubectl get roles,rolebindings -n lab
kubectl get networkpolicies -n lab
```

In real environments, also inspect ClusterRoles/ClusterRoleBindings, admission policies, cloud IAM, and CNI. `kubectl auth can-i` evaluates specific privileges for authorized identities; **evaluating via impersonation** requires appropriate `impersonate` rights and you should not infer permissions from `Forbidden` errors.

Review checklist table:

| Observed field | Where to check | Appropriate conclusion |
|---|---|---|
| `hostPID`, `hostNetwork`, `hostIPC` | Pod `spec` | Verify why host namespaces are shared |
| `privileged`, `allowPrivilegeEscalation` | `containers[].securityContext` | Assess process privilege scope |
| `hostPath` and `volumeMounts` | `spec.volumes`, container volume mounts | Inspect exposed host resources and mount mode |
| `runAsUser`, `runAsNonRoot` | Pod/container `securityContext` | Inspect declared UID; verify actual runtime UID |
| `serviceAccountName`, `automountServiceAccountToken` | Pod, SA config | Inspect API identity and token presence in Pod |
| Role/RoleBinding | RBAC scope | Inspect API verbs/resources and namespace bounds |
| `NetworkPolicy` | Policy + CNI + traffic tests | Verify blocked vs. allowed network paths |
| Image tag/digest | Pod image, `imageID`, registry | Verify actual artifact executed |

If a field is omitted from Pod YAML, never assume safe defaults. Effective defaults and enforced policies depend on admission, runtime, Kubernetes version, and deployment controllers.

### 12.3. Inspecting Process Privilege Evidence

Inside a Linux container, you can read:

```bash
id
cat /proc/self/status | grep -E '^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):'
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
```

`CapEff` shows the effective capability bitmask, `NoNewPrivs` indicates whether privilege gain is blocked, and `Seccomp` shows the process's seccomp mode. This is a **point-in-time snapshot**, not proof that the entire app is safe. Compare these values against desired policy and inspect host/runtime configurations too.

## 13. Detecting Post-Exploitation Signals at Runtime

To spot an attack chain, logs/telemetry must correlate events from the app to processes, networking, and APIs. The indicators below are **signals needing investigation**, not standalone proof of compromise.

| Stage | Potential indicators | Data sources |
|---|---|---|
| App exploitation | Unusual spikes in 4xx/5xx, malformed requests, rare endpoints | Ingress/WAF/access logs, app logs |
| Foothold/process | Web server spawning unexpected children, shells/interpreters, odd execs | eBPF/runtime events, process telemetry |
| Sensitive data access | Process reading tokens/credentials outside normal patterns | File access audits, secret access logs |
| Escalation attempts | Syscalls blocked by seccomp/LSM, anomalous process identity shifts | seccomp/LSM audits, runtime policies |
| Host interaction | Touching host mounts/sockets, altering host files, odd runtime API calls | Host audits, daemon logs, node monitoring |
| Control plane pivot | ServiceAccount calling rarely used resources/verbs | Kubernetes audit, RBAC reviews |
| Exfiltration | DNS and egress to non-baseline endpoints, sudden traffic spikes | DNS logs, network flows, proxy logs |
| Defense evasion | Logs abruptly cut off, agents disconnected, config tampered | Monitoring health, immutable audit storage |

### 13.1. Evidence-Based Investigation Flow

```mermaid
flowchart TD
    A["Anomaly alert"] --> B["Verify timestamp, Pod UID, node, image digest"]
    B --> C["Correlate requests / processes / network / API audit"]
    C --> D{"Strong signs of actual compromise?"}
    D -->|"Insufficient"| E["Retain evidence, widen observation, tune false positives"]
    D -->|"Yes / high suspicion"| F["Isolate per runbook, preserve evidence"]
    F --> G["Determine abused privileges and crossed boundaries"]
    G --> H["Revoke credentials, fix root cause, redeploy clean"]
    H --> I["Verify attack path closed and update detections"]
```

**Example:** a `checkout-api` process suddenly connects to the Kubernetes API. This could stem from a valid feature change, yet if the app by design **never needs** the Kubernetes API, investigate. Correlate process, DNS/network, and Kubernetes audit logs by timestamp, Pod UID, and ServiceAccount; a single network flow does not prove attacker control.

### 13.2. Common Limitations

- Containers are ephemeral: logs and temporary files can vanish once a Pod is replaced.
- Many workloads lack shells or diagnostic tools: do not enable elevated rights or rebuild production images just to debug.
- Runtime alerts require baselines: compilers, sidecars, health agents, or ops jobs can mimic suspicious activity.
- App logs and node/cluster logs carry different trust levels: if a process is compromised, its self-reported logs may be incomplete.
- Observing egress traffic does not tell you **what data** was sent; investigate further under data protection procedures.

## 14. Responding to Suspected Privilege Escalation or Container Escape

Response must match **actual blast radius**, preserving evidence while halting escalation. Suspected host/kernel compromise demands stricter procedures than an app bug contained within a Pod.

### 14.1. Phased Response Procedure

| Step | Priority actions | Rationale |
|---|---|---|
| **1. Confirm and triage** | Record affected Pod UID, namespace, node, image digest, timestamp, identity | Avoid confusing recreated containers; establish baseline reference |
| **2. Capture volatile evidence** | Collect app/runtime/audit logs, process/network metadata, mount state, configs | Ephemeral workloads disappear quickly; maintain chain of custody per policy |
| **3. Contain** | Restrict ingress/egress or isolate workload/node per runbook; tighten IAM/RBAC | Limit spread while weighing service availability |
| **4. Revoke exposed rights** | Rotate related tokens, secrets, keys, CI/registry credentials; disable excess rights | Attackers can retain access via stolen credentials even after Pod deletion |
| **5. Find root cause** | Inspect app flaws, `hostPath`/sockets, `privileged`, kernel/runtime, admission | Avoid fixing only symptoms while leaving entry paths open |
| **6. Recover from trusted sources** | Rebuild/redeploy verified images; if host compromise is suspected, consider replacing the node cleanly | Never trust a potentially compromised host or workload |
| **7. Verify and follow up** | Re-check permissions, connectivity, audits, versions, policies; add tests/detections | Ensure reduced recurrence risk |

**Operational note:** deleting a Pod immediately can destroy in-memory/process evidence. Balance collection and isolation order against severity, spread speed, and organizational runbooks. When a node may be compromised, do not rely solely on telemetry or binaries running on that node to declare it clean.

### 14.2. Investigation Scope by Path

- **App-only flaw inside Pod:** inspect accessed data/secrets, volumes, outbound traffic, image, logs, and workload RBAC.
- **Suspected runtime socket or host mount abuse:** expand investigation to the node, co-located containers, daemon activity, filesystem, and host credentials.
- **Suspected Kubernetes ServiceAccount abuse:** trace all API calls and resources within granted scope; check ability to spawn workloads or read other Secrets.
- **Suspected kernel/runtime flaw:** preserve node evidence, cross-check advisories/patches, inspect all potentially affected workloads, consider rebuilding trusted nodes.

A thorough report clearly distinguishes **observed facts**, **unconfirmed hypotheses**, **missing evidence**, and **applied mitigations**.

## 15. Scenario-Based Threat Modeling Exercises

### 15.1. Exercise A — Draw Attack Chains and State Preconditions

**Prompt:** a public web API runs in Pod `api`, UID 10001. A scanner reports a CVE in a data-parsing library; the Pod mounts no `hostPath` or runtime socket; no service account token is mounted; network egress is permitted solely to an internal DB.

**Tasks:**

1. Identify entry point, assets, and trust boundaries.
2. State preconditions required before concluding the CVE is exploitable.
3. Assuming RCE inside the app process, what are the direct impacts and limits?
4. Name three impact-reducing controls and how to verify them.

**Answer hint:** the scanner flags a component for evaluation, not proof of RCE. If exploitability holds, the attacker gains app process privileges and can touch DB data per granted credentials. There is no evidence of host breakout or Kubernetes API pivot. Patch the library, restrict DB credentials/permissions, keep non-root/minimal capabilities, and restrict egress. Verify via deployment manifests, runtime state, DB IAM, and telemetry.

### 15.2. Exercise B — Spotting Weak Boundaries in a Pod Spec

**Prompt:** an internal Pod is deployed with the simplified configuration below. This is an **anti-pattern for paper review only**, never deploy directly to a cluster:

```yaml
# REVIEW ONLY: high-risk configuration
spec:
  hostPID: true
  containers:
    - name: importer
      image: registry.example.invalid/importer:latest
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-data
          mountPath: /host-data
  volumes:
    - name: host-data
      hostPath:
        path: /var
```

**Tasks:** identify at least five verifiable issues:

- `hostPID` shares the host PID namespace: is it justified?
- `privileged` substantially relaxes isolation and privileges: can it be removed?
- `hostPath: /var` is overly broad and may expose sensitive node data: can an appropriate volume replace it?
- Missing `readOnly: true` on host mount: is host write access actually needed?
- `latest` tag does not guarantee a pinned artifact: is digest pinning / image verification needed?
- Missing identity/permission/egress/audit context: inspect full Pod, policies, and runtime versions.

**Follow-up task:** draft a *risk → real preconditions → control → verification test* table; avoid concluding *“container escaped”* without evidence.

### 15.3. Exercise C — Log Investigation and Branching Hypotheses

**Prompt:** at `09:20`, Ingress logs anomalous requests to `checkout-api`. At `09:21`, a runtime alert flags the app process spawning an unfamiliar child process. At `09:22`, Kubernetes audit records ServiceAccount `shop/checkout` reading objects it does not normally access.

**Tasks:**

1. List three testable hypotheses.
2. Name five evidence sources to collect.
3. Determine the maximum privilege scope supported solely by the initial facts.
4. Propose containment and credential response actions.

**Hint:** possibilities include app exploitation + token misuse, a legitimate change, or unrelated events. Gather request logs, process trees, Pod spec/UID/image digest, kube audits, RBAC, and network telemetry. There is no evidence yet of host escape. If compromise is confirmed, isolate per runbook, capture volatile evidence, rotate relevant credentials, and patch the root cause.

### 15.4. Exercise D — Verifying a Hardened Configuration in Lab

Use the `hardened-example` Pod from section 11.2 in a pre-created authorized lab namespace.

1. Read the manifest and locate `automountServiceAccountToken`, Pod/container `securityContext`, and resource limits.
2. In the test environment, confirm applied config with `kubectl get pod -o yaml` and `kubectl describe pod`.
3. Inspect `id` and `/proc/self/status` via authorized observation methods; compare runtime values against declarations.
4. Explain why this Pod still needs image patching, registry protection, network segmentation, and runtime monitoring.
5. Record verification results, observed discrepancies, and fixes without altering production cluster policies.

**Pass criteria:** evidence of applied config, accurate description of protected boundaries, and at least two residual risk categories even after Pod hardening.

## 16. Common Misconceptions in Escalation and Escape Analysis

| Incorrect or incomplete statement | More accurate interpretation |
|---|---|
| “App RCE means host root.” | Initial RCE runs with the affected process's identity/capabilities; expanding privileges requires additional conditions. |
| “Root in a container means container escape.” | UID 0 inside a container must be assessed alongside namespace mappings, capabilities, mounts, and policies. |
| “Every CVE in an image leads to escape.” | Must verify component, code path, exploit preconditions, environment, and patches. |
| “No published ports means unattackable.” | Internal traffic, egress, image supply chain, and credential/API attack paths remain. |
| “A read-only root filesystem is enough.” | Volumes, memory, networking, secrets, and over-privileged processes remain. |
| “Having a NetworkPolicy YAML means traffic is blocked.” | Depends on CNI enforcement, policy selectors, and live path tests. |
| “No Docker socket mount guarantees no host access.” | Host mounts, host namespaces, devices, and kernel/runtime bugs remain. |
| “Green image scan means safe workload.” | Scanners cannot substitute for runtime privilege, RBAC, ingress/egress, and identity checks. |
| “Any anomaly means definite intrusion.” | Alerts must be checked against baselines, timestamps, actors, and correlated evidence. |
| “Deleting the Pod ends the incident.” | Credentials, nodes, registry artifacts, and other workloads may remain impacted. |

## 17. Checklist for Reviewing a Container Attack Scenario

Before concluding a risk level or moving to deeper lessons, check each item backed by **evidence**:

- [ ] Assets, owners, and application data flows are identified.
- [ ] **Foothold**, **internal escalation**, **host impact**, and **cluster/cloud pivot** are clearly separated.
- [ ] Crossed trust boundaries and **mandatory preconditions** are listed for every step.
- [ ] Relevant image, dependency, digest, and runtime/kernel versions are verified.
- [ ] User, capabilities, seccomp, LSMs, rootfs, namespaces, and mounts are verified.
- [ ] `privileged`, `hostPath`, runtime sockets, host namespaces, and special workloads are audited.
- [ ] ServiceAccount tokens, RBAC, IAM, and network egress are inspected.
- [ ] Choke points across build security, admission, runtime hardening, and network policies are identified.
- [ ] Telemetry covers every stage: app, process, file, network, API, and node.
- [ ] Runbooks exist for evidence collection, isolation, credential rotation, and clean recovery.
- [ ] Residual risks and remediation verification methods are documented.
- [ ] Observed facts are distinguished from unproven hypotheses.

### Self-Check Questions

1. **Does RCE inside a UID 10001 Pod equate to escape?** No. The foothold holds UID 10001 process rights; verify escalation preconditions and host/cluster boundaries.
2. **Why is mounting a runtime socket a major risk?** Because the API behind the socket can wield runtime/host control far exceeding the app user.
3. **How does kernel container escape differ from `hostPath` access?** One exploits a bug bypassing isolation; the other uses host resources exposed by configuration. Impacts can match, while root causes and fixes differ.
4. **Why are Kubernetes API rights a separate pivot path?** Valid credentials can read data or launch new workloads per RBAC without touching the host kernel.
5. **If a scanner flags a critical CVE, what needs verification?** Version/patch status, code path, reachable attack surface, effective privileges, preconditions, and mitigations.
6. **When node compromise is suspected, why is restarting Pods insufficient?** Host, credentials, runtime state, and co-located workloads may be affected; investigate and rebuild a trusted node.
7. **What proves a Pod enforces the intended `securityContext`?** Config admitted and actively running, observed process/runtime state, active policies, and corresponding test evidence.

## 18. References

These sources help double-check concepts and version-specific guidance:

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container risks and protective practices.
- [MITRE ATT&CK — Escape to Host (T1611)](https://attack.mitre.org/techniques/T1611/): classification of behaviors crossing the host boundary.
- [Docker Engine — Docker security](https://docs.docker.com/engine/security/): daemon, namespaces, capabilities, and defense layers.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): lowering privileges of daemon and containers.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): privilege settings and runtime mechanisms.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, and Restricted profiles.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress control and network plugin requirements.
- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): scoping API operations.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): evidence source for Kubernetes API actions.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) and [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): kernel foundations and process privileges.

**Transition point:** a high-risk scenario must be substantiated by a **complete path, real preconditions, and technical evidence**. Once you determine where an attacker starts, which rights are required to cross each boundary, and which layers block or detect them, you have the foundation to design secure images, restrict Linux privileges, protect secrets/registries, enforce Kubernetes policies, and build monitoring and incident response workflows in `DEVSECOPS_CONTAINER_SECURITY`.
