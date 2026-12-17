# Relationship Between Application, Container, Host, and Cluster Security

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security mindset spanning image design, builds, vulnerability scanning, SBOMs, registry distribution, deployment, and running workloads; alongside hands-on restriction of Linux privileges, secret management, Pod/Kubernetes policies, runtime observability, and incident response.  
> **Chapter:** Overview.  
> **Central question:** Which layers protect an application running in a container on Kubernetes, what does each layer control, and what happens when an attacker bypasses one layer?

## 1. Opening scenario: an application vulnerability can become a cluster incident

A company deploys an order API in containers. The build pipeline automatically scans images, pushes artifacts to an internal registry, and deploys them as Pods on Kubernetes. During a review, the team uncovers:

- The API has a bug allowing users to execute commands inside the application process.
- The container runs as root with write permissions to a volume containing shared data.
- The Pod automatically mounts a Kubernetes service account token; that account has permission to read Secrets beyond its needs.
- Networking across namespaces is not segmented by role.
- The node hosting the Pod lacks several critical kernel and runtime patches.
- Monitoring only collects HTTP logs, without tracking anomalous process/container behavior.

Asking "is the application secure?" is too narrow here. An attacker can start from an **application code flaw**, then exploit **container privileges**, **Pod identity and networking**, reach **host resources**, or invoke the **cluster management API**. Each step is an opportunity for defense to block or limit impact.

**Effective container security is the coordination of continuous control layers**, from code and dependencies to images, runtime, nodes, the Kubernetes control plane, and the services an application can reach. No single layer alone guarantees security for the entire system.

### After this lesson, you will be able to

1. Explain the four security layers **application → container → host/node → cluster** and their relationship to the image supply chain.
2. Identify assets, identities, data paths, and trust boundaries across these layers.
3. Distinguish flaws at the application, image, Pod config, kernel/node, and Kubernetes control plane layers, and choose where to remediate each.
4. Design controls following principles of **least privilege, attack-surface reduction, network segmentation, artifact verification, and defense in depth**.
5. Read an illustrative Kubernetes configuration and explain why each control reduces risk.
6. Analyze cross-layer attack paths and compile an evidence collection list when an incident is suspected.

## 2. System picture: four security layers and one supply chain

A containerized application on Kubernetes typically has two parallel flows to secure:

- **Software creation and distribution path:** source code → dependencies → CI/build → image → registry → verification policies → deployment.
- **Execution and data-access path:** client → API/application → container/Pod → node → network/other services; the Kubernetes control plane manages lifecycle and resource permissions.

Combined diagram:

```mermaid
flowchart TB
    SRC["Source code + dependencies"] --> CI["CI/CD build + test + scan + SBOM"]
    CI --> REG["Registry: image digest + provenance/signatures"]
    REG --> ADM["Pre-deployment admission / policy"]
    ADM --> POD

    USER["Users / clients"] --> EDGE["Ingress / Gateway / Load balancer"]
    EDGE --> APP

    subgraph CL["Kubernetes cluster"]
        CP["Control plane: API server, authn/authz, admission, etcd"]
        subgraph NODE["Worker node: kernel + kubelet + container runtime + CNI"]
            subgraph POD["Pod: identity, network namespace, volumes"]
                APP["API application"]
                CTR["Container process + filesystem + runtime policy"]
                APP --> CTR
            end
        end
        CP -. "Scheduling, object management" .-> NODE
    end
    POD --> DB[("Database service")]
    POD -. "If granted permissions and token" .-> CP
    OBS["Logs / metrics / runtime monitoring"] -. "Observes" .-> POD
    OBS -. "Observes" .-> NODE
    OBS -. "Audits" .-> CP
```

This diagram is a learning model and does not depict every Kubernetes component. What matters is seeing **the interfaces and permissions linking the layers**, because attacks commonly traverse those interfaces.

### 2.1. Are "application, container, host, cluster" four strictly isolated circles?

No. These are **four domains of security responsibility**, with overlapping mechanisms:

| Scope | What falls within scope | Key security question |
|---|---|---|
| **Application** | Endpoints, business logic, input handling, authentication/authorization, libraries, data access | What can untrusted users or inputs force the application to do? |
| **Container** | Image, processes, UID/GID, capabilities, filesystem/mounts, syscall policy, runtime environment | If the process is compromised, what else can it do inside and outside the container? |
| **Host / node** | Linux kernel, OS, kubelet, container runtime, CNI, storage, devices, node credentials | To what extent can a process impact shared node resources or co-located containers? |
| **Cluster** | Kubernetes API, RBAC, admission, scheduling, namespaces, policies, networking, secret management, control plane | Which identities can create/modify/delete which resources, and can an incident spread to other namespaces/nodes? |

The **software supply chain** cuts across all of these domains: a trojanized image built in CI can run in a container with validly granted permissions; an unprotected registry can undermine hardening results even if application code never changes.

### 2.2. Why is it called "defense in depth"?

Suppose an injection flaw lets an attacker execute commands. The system can still contain damage if, simultaneously:

1. The API does not run with elevated system privileges.
2. The container mounts no unnecessary secrets or host sockets.
3. Seccomp profiles and MAC mechanisms restrict behavior.
4. The service account lacks permissions to modify deployments or read Secrets.
5. Network policies block outbound connections to unrelated systems.
6. The node is patched and records anomalous process activity.

These layers **do not fix the injection bug itself**, yet they can prevent the incident from escalating further. Conversely, strict Pod configurations cannot replace proper API authentication: an authorized user could still abuse a logic flaw to read out-of-scope data.

## 3. Thinking in assets, identities, and trust boundaries

Before picking scanners or Kubernetes policies, identify **assets** (what needs protection), **subjects** (who performs operations), **permissions** (what is allowed), **interfaces** (through what path), and **consequences** (what happens if privileges are exceeded).

### 3.1. Typical assets

- **Data:** orders, payments, personal data, logs holding sensitive fields, backups.
- **Secrets:** API tokens, DB passwords, signing keys, registry credentials, cloud keys, TLS certificates.
- **Artifacts:** source code, lockfiles, SBOMs, images, digests, signatures, provenance records.
- **Infrastructure:** nodes, kernels, container runtimes, kubelet, overlay networks, persistent volumes.
- **Management plane:** Kubernetes API server, RBAC, admission controllers, etcd, CI/CD controllers.
- **Availability and integrity:** serving capacity, accurate data, and post-incident recovery capability.

### 3.2. Security subjects are not identical to processes

A single request may traverse several identities:

| Context | Example identity | Permissions to control |
|---|---|---|
| Client calling API | End user or calling service | Access to specific orders, methods, tenants |
| App accessing DB | DB user or workload identity | Only required tables, schemas, operations |
| Pod calling Kubernetes API | Kubernetes service account | RBAC over specific resources/verbs/namespaces |
| Node talking to control plane | Kubelet/node identity | Node permissions needed to operate Pods |
| CI building and releasing | Pipeline account, registry credentials | Reading source, building, pushing artifacts, controlled deployment |
| Cluster admin | Operators and admin accounts | High cluster privileges; requires strong auth, auditing, tight provisioning |

A very common mistake is reusing **one overly broad account across multiple purposes**. If an API only needs to read internal config yet the Pod token can list Secrets cluster-wide, an application bug becomes a control-plane data-theft opportunity.

### 3.3. Trust boundaries are where controls belong

Some examples:

- **Internet → API:** authentication, authorization, validation, rate limiting, TLS.
- **External code/dependencies → pipeline:** source verification, dependency checks, build-secret isolation.
- **Pipeline → registry:** least-privilege push, signing and provenance recording, auditing.
- **Registry → cluster:** image digests, admission, and trust policies.
- **Application → host kernel:** UID/GID, capabilities, seccomp, user namespaces, MAC mechanisms, and kernel patching.
- **Pod → Kubernetes API:** service account tokens, RBAC, auditing, and networking.
- **Pod → database:** DB identity, TLS, network policy, restricted SQL privileges.
- **Node → control plane:** node authentication, kubelet authorization limits, credential protection.

**Guiding rule:** A technical connection path is only secure when identity, permissions, data, and verification at the interface are appropriately controlled. Transport encryption does not replace authorization; NetworkPolicy does not replace authentication; image signatures do not replace vulnerability assessment.

## 4. Application layer: stopping untrusted input from becoming unauthorized actions

**Application security** protects the logic and data processed by the application. Flaws at this layer exist whether the program runs in a container or a VM.

### 4.1. Common flaw types and primary mitigations

| Issue | Example | Primary application-layer mitigation |
|---|---|---|
| **Broken authentication** | Session tokens insufficiently verified | Proper authentication, signature/expiry/audience validation, session management |
| **Broken authorization / IDOR** | User A reads User B's `/orders/42` | Enforce checks on **every object** and action; tenant isolation |
| **Injection** | Concatenating input into SQL or shell commands | Parameterized queries, avoid shells, context-aware input validation |
| **SSRF** | API fetches client-supplied URL hitting internal endpoints | Destination allowlists, strict URL parsing, network egress restrictions |
| **Insecure deserialization/parser** | Malformed files/payloads triggering unexpected execution | Safe parsers, updated libraries, structural validation, sandboxing if needed |
| **Secrets exposure** | Logs printing full Authorization headers | Redaction, log controls, credential scoping and rotation |
| **Business logic flaws** | Bypassing payment approval steps | Backend state validation, business-condition testing |
| **Application-layer DoS** | Sending resource-exhausting requests | Payload limits, timeouts, quotas, rate limits, appropriate caching |

Example of an authorization flaw: route `GET /orders/:id` authenticates the user, then executes `SELECT * FROM orders WHERE id = ?` without checking `owner_id`/tenant. Even if the image is signed, the Pod runs non-root, and the node has a fresh kernel, the application can still return another user's data. **The container layer cannot infer business authorization rules like "who owns this order."**

### 4.2. Applications should assume runtime resources may be restricted

To run cleanly in hardened container environments, applications should be designed from the start to:

- Listen on unprivileged ports where feasible, e.g., 8080 rather than needing root just to bind low ports.
- Avoid requiring write permissions to the root filesystem; use dedicated temporary write locations.
- Avoid assuming `bash`, `curl`, compilers, or package managers exist inside production images.
- Load secrets from designated delivery mechanisms rather than embedding defaults in source/images.
- Handle shutdown signals, timeouts, retries, and graceful shutdown so Pods can be replaced without data loss.
- Emit structured logs without leaking secrets, and provide health endpoints that do not expose sensitive data.
- Use dedicated identities when calling DBs/services; avoid admin credentials for routine tasks.

These design decisions make **container-layer controls practical**. An application insisting on root or writing to `/etc` creates pressure to relax cluster policies.

### 4.3. CI/CD security also starts with the application

Detect flaws in code and dependencies as early as possible:

- Design reviews and threat modeling for sensitive workflows.
- Testing authentication/authorization per object, tenant, and role.
- SAST where suitable; dependency/SCA scanning, lockfiles, and CVE alerting.
- Scanning for leaked secrets in source and commit history; revoking exposed credentials immediately.
- DAST and behavioral testing in controlled environments.
- Using supported library versions with a structured update workflow.

These are security inputs for the image, yet **a green CI pipeline alone cannot guarantee runtime safety**.

## 5. Image/container layer: constraining what is shipped and process privileges

At the container layer, two distinct scopes are frequently confused: **the built artifact** and **the actually running process with privileges granted by the orchestrator/runtime**.

### 5.1. What does an image contain and why inspect it?

An image typically contains a user-space filesystem, application, libraries, and metadata/entrypoint. It can harbor vulnerable packages, unnecessary tools, spoofed dependencies, or secrets accidentally added to layers.

Key controls:

1. Use base images with clear provenance and maintenance lifecycles.
2. Minimize final image contents (e.g., multi-stage builds, distroless where suitable).
3. Pin critical versions, manage dependencies, and update regularly.
4. Generate an **SBOM** to inventory software; scan for known vulnerabilities, misconfigurations, and secrets.
5. Record build provenance, sign, and verify artifacts per policy.
6. Scope registry push/pull permissions by role to prevent unauthorized tag overwrites.
7. Deploy by verified **digest** rather than relying solely on mutable tags.

**Distinction:** An SBOM tells you *what components exist*; a scanner detects *certain known issues*; signatures/provenance help evaluate *origin and integrity*; none of these **prove software code is bug-free**.

### 5.2. Runtime determines which privileges are actually granted

Even when an image specifies `USER 65532`, runtime configuration can alter environment, volumes, and privileges. Conversely, an image defaulting to root can be constrained by appropriate runtime policies, provided the application is compatible.

Key controls:

| Control | Purpose | Limitations to remember |
|---|---|---|
| `runAsNonRoot`, `runAsUser` | Run process under an unprivileged UID | Does not fix logic bugs or all kernel exploits |
| `allowPrivilegeEscalation: false` | Prevent common privilege-escalation avenues | Does not replace seccomp, capabilities, and host hardening |
| `capabilities.drop: ["ALL"]` | Strip extra capabilities | Re-add specific capabilities only with verified need |
| `seccompProfile: RuntimeDefault` | Restrict allowed syscalls per runtime profile | Allowed syscalls can still be abused; kernel must be patched |
| AppArmor/SELinux profiles | Mandatory access control | Requires active profiles compatible with the workload |
| `readOnlyRootFilesystem: true` | Reduce modifiable paths in rootfs | Writable volumes remain writable; must be scoped and audited |
| Avoid `privileged`, host namespaces, `hostPath` | Limit interaction with node resources | Specialized system workloads may require controlled exceptions |
| CPU/memory/PID limits | Mitigate resource-exhaustion risks | Not a defense against all DoS or container escapes |

**Note:** On Linux, containers typically share the host kernel. Namespaces isolate visibility and cgroups bound resources; they do not create a new kernel. Overly broad privileges, runtime socket mounts, or kernel vulnerabilities can allow a container incident to affect the node.

### 5.3. Common image packaging mistakes

**Mistake 1: Secret once lived in a Dockerfile layer.**  
Copying `.env` into an image and deleting it in a subsequent `RUN` step does not guarantee the secret vanished from earlier layers. Exclude secrets from the build context/image from the start, use proper build-secret mechanisms, and **revoke/rotate** if exposed.

**Mistake 2: "Clean CVE scan means privileged mode is fine."**  
Vulnerability scanning does not evaluate runtime privileges. Application bugs or zero-day attacks can still abuse granted privileges.

**Mistake 3: Controlling only the `prod` tag.**  
If a compromised account can overwrite tags, the same tag name can point to a different image. Digests pin content; signatures and policies verify origin.

## 6. Host/node layer: protecting the shared foundation

**Host** in the Linux container context means the Linux machine or VM running container processes and the kernel they share. In Kubernetes, the host is usually a **worker node**. A single node can host multiple Pods from multiple applications or even multiple teams.

### 6.1. Sensitive components on a node

| Component | Role | Risk if compromised |
|---|---|---|
| **Linux kernel** | Handles syscalls, processes, memory, networking, filesystem, namespaces/cgroups | Privilege escalation or container escape if an exploit path exists |
| **Container runtime / shim** | Creates and manages container lifecycles | Runtime abuse, modifying/controlling containers, accessing node resources |
| **Kubelet** | Receives desired Pod state, communicates with control plane and runtime | Impacts workloads on the node, exposes related data/identities |
| **CNI / network dataplane** | Connects Pods and enforces network policies if supported | Bypassing/breaking network segmentation, sniffing/redirecting traffic |
| **Filesystem / volumes / CSI** | Attaches storage for workloads | Unauthorized access or tampering outside granted scope |
| **Node credentials** | Authenticates node/kubelet and accesses resources | Can enable calling APIs or services per granted permissions |
| **OS utilities / daemons** | Administers and operates the host | Attack surface and host privileges requiring minimization |

### 6.2. Why node compromise has a wider scope than a single Pod

If an attacker truly gains administrative privileges on a node, they can broadly observe or manipulate workloads on the **same node**, access data/credentials available on the node, and seek avenues to pivot to the control plane via granted node identities.

Do not conflate:

- **RCE inside an app process:** application compromised; does not prove node access.
- **Container escape:** an intended boundary was bypassed; actual scope must be determined.
- **Node compromise:** host compromised significantly; all workloads and credentials on that node must be evaluated.
- **Cluster compromise:** privileges impacting broad cluster resources; does not automatically follow every time one Pod is compromised.

Accurate distinction keeps investigations properly scoped and prevents missed credential revocations.

### 6.3. Node security controls

- Run a minimal node OS, enabling only required services; restrict SSH/remote admin access.
- Patch **kernel, container runtime, kubelet, CNI/CSI**, and system components on a maintenance cadence.
- Minimize host administrative privileges; enforce strong authentication, auditing, and controlled changes.
- Restrict Pods from running privileged, mounting host paths, using `hostPID`/`hostNetwork`, or accessing runtime sockets.
- Manage node images and system workloads, verifying provenance where feasible.
- Separate node pools or runtime classes for workloads of different trust levels when required by the threat model.
- Monitor process, filesystem, and network events, kubelet/runtime changes, and baseline drift.
- Maintain node rotation/patching workflows and verify the actually running kernel after updates.

**Mindset warning:** A kernel update may be installed on disk while the running kernel has not switched to the new version if a reboot/replacement is required. Verify running kernel/runtime versions on live nodes.

## 7. Kubernetes cluster layer: protecting the control plane and workload bindings

A Kubernetes cluster consists of the **control plane** (managing state, policy, API) and **worker nodes** (running workloads). Cluster security relies on both groups and the identities connecting them.

### 7.1. What does the control plane control?

| Component/concept | Function | Security considerations |
|---|---|---|
| **API server** | Entry point for managing Kubernetes objects | Authentication, authorization, audit, admission, secure transport |
| **RBAC** | Grants verbs over specific resources/namespaces | Avoid wildcards, unneeded admin rights, overbroad RoleBindings |
| **Admission controllers/policies** | Inspect/mutate or reject objects on create/update | Block risky Pods, require image attributes/deployment policies |
| **etcd** | Persists cluster state and resources | Access control, encryption at rest when configured, backup/restore |
| **Scheduler** | Selects suitable nodes for Pods | Scheduling constraints, separating workloads by trust level |
| **Service account** | API identity bound to workloads | Limit tokens, RBAC, expiry/audience, and exposure risk |
| **Kubernetes namespace** | Logical grouping for API objects, RBAC/quotas/policies | Not a kernel boundary; does not isolate networking by default |

**Kubernetes namespaces** are not **Linux namespaces**. Two Pods in different Kubernetes namespaces can still land on the same node and share the same kernel. Network traffic between namespaces is also **not blocked by default simply by being in different namespaces**; explicit policies and CNI enforcement are required.

### 7.2. What do cluster policies actually cover?

- **Pod Security Standards** define `Privileged`, `Baseline`, and `Restricted` levels; **Pod Security Admission** is one mechanism enforcing those standards at admission.
- **RBAC** restricts actions against Kubernetes API resources; it does not replace application permissions against a DB.
- **NetworkPolicy** restricts Pod ingress/egress traffic depending on CNI implementation capabilities; typically operates on IP/port/selector and **does not encrypt or authenticate payloads on its own**.
- **ResourceQuota/LimitRange** manages namespace resource allocation; resource limits do not prove a workload is benign.
- **Image admission policies** can restrict allowed registries, require digests, or verify signatures/provenance when supported solutions are integrated.
- **Audit logging** records management operations; requires retention policies, log protection, and active alerting on notable events.

Never enable a single policy and assume the entire cluster is protected. Attackers can exploit application interfaces, DB credentials, permitted network paths, or systems outside that policy's scope.

### 7.3. When someone has permission to create Pods, what questions should you ask?

Workload creation permissions can open multiple impact paths if surrounding policies are weak. For instance, a user allowed to create Pods configured with `hostPath` mounts or `privileged` mode could access node resources. If allowed to specify an over-privileged service account or shared secrets, a new Pod could inherit inappropriate identities.

Therefore, when reviewing RBAC, do not stop at the `create pods` verb; evaluate **admission, security context, service accounts, mounts, networking, and node scheduling** together to understand the effective blast radius of that permission.

## 8. Intersections between the four layers: where risks travel

The table below links an interaction point to the relevant control layers.

| Intersection | What can go wrong | Defense in depth |
|---|---|---|
| Client → API | Authz bypass, injection, SSRF | Business logic checks, authentication, validation, rate limiting, egress policy |
| Code → CI build | Malicious dependency, leaked token | Reviews, dependency pinning, secret scanning, hardened runners and credentials |
| Build → registry | Tampered artifact or unauthorized push | Least privilege, digests, signing/provenance, auditing |
| Registry → deployment | Tag swapped after verification | Digest pinning, pre-deployment image verification policy |
| App → filesystem | Reading secrets/writing unintended paths | Non-root, read-only rootfs, scoped volumes, secret scoping |
| App → host kernel | Exploiting syscalls or dangerous privileges | Seccomp, drop capabilities, MAC, user namespaces, patching |
| Pod → Kubernetes API | Stolen/abused token | Disable automount if unused, least-privilege RBAC, auditing |
| Pod → other Pods | Lateral movement, service probing | NetworkPolicy, service mTLS/authentication, identity separation |
| Pod → DB/cloud API | Data or credential exposure | Workload identity, TLS, DB ACLs, networking, secret rotation |
| Node → control plane | Abusing node identity or exploiting management channels | Protect node credentials, update kubelet, RBAC, and auditing |

### 8.1. Relationship between "application permissions" and "infrastructure permissions"

Suppose `invoice-api` holds a DB credential limited to `SELECT` invoices within its schema. Even if an API user achieves RCE, they can only execute operations allowed by that credential, network, OS, and remaining controls. If a DB superuser account were used, the impact would be far larger.

Conversely, even when a Pod lacks Kubernetes API access, the application can still reach the DB over the network using its own credential. **Disabling the Kubernetes token does not block DB access.** Every identity must be restricted at the exact target system it calls.

### 8.2. Relationship between "secrets" and "secret delivery mechanisms"

A secret can reach a workload via volumes, environment variables, an external secret manager, or short-lived identity federation. These options carry distinct trade-offs, yet common rules apply:

- Grant secrets only to workloads that genuinely need them.
- Never embed secrets in images, source code, build history, or logs.
- Never grant secret-read permissions to unrelated service accounts or groups.
- Restrict who can create/read/modify Pods or mount secret volumes.
- Maintain rotation/revocation plans for suspected exposures.
- Protect the secret management system and the application's access permissions.

Environment variables are not inherently safer than mounted files; processes with sufficient privileges or debug dumps can expose them. Likewise, storing a Kubernetes Secret as an API object does not automatically mean encryption at rest is enabled: encryption at rest must be configured and managed at the platform level.

### 8.3. Relationship between "network policy" and "service identity"

A NetworkPolicy may allow `orders-api` to connect on TCP 5432 to a specific DB Pod, yet this neither verifies query authorization nor authenticates the destination service cryptographically. Pair it with appropriate TLS, service identities, and DB-level authorization for end-to-end control.

When using a service mesh, mTLS can authenticate and encrypt workload-to-workload communications as configured; mesh policies and NetworkPolicies have distinct scopes and must be governed together.

## 9. Three cross-layer attack paths and how to block them

### 9.1. Scenario A: SSRF/RCE in the API attempting to pivot to the Kubernetes API

```mermaid
flowchart LR
    A["Client sends malicious input"] --> B["API flaw: SSRF or RCE"]
    B --> C["Process inside container"]
    C --> D{"API token & RBAC permissions?"}
    D -->|"No"| E["API abuse path restricted"]
    D -->|"Yes"| F["Attempts Kubernetes API call"]
    F --> G{"What do RBAC/admission allow?"}
    G -->|"Narrow rights"| H["Operations constrained"]
    G -->|"Broad rights"| I["Can impact additional resources"]
```

**Correct analysis approach:**

1. **Application layer:** identify the specific SSRF or RCE bug; fix root cause, add input validation, and add regression tests.
2. **Container layer:** check which UID the app runs under, whether it can read tokens/secrets, whether a shell exists, or sensitive volumes are mounted.
3. **Cluster layer:** check whether `automountServiceAccountToken` is enabled, token audience/lifetime, and what verbs/resources RBAC permits.
4. **Network layer:** check whether the container can reach API endpoints or other internal targets; this affects exploitability but does not replace RBAC.
5. **Monitoring:** correlate API audit logs, process trees, DNS/network events, and request logs to reconstruct what happened.

If the token is not mounted, the attack path using **that specific token** is cut off; this does not prove all API paths are blocked, as other credentials or misconfigurations might exist elsewhere.

### 9.2. Scenario B: CI/registry compromised, malicious image released

```mermaid
flowchart LR
    CI["CI credential leaked"] --> PUSH["Unauthorized image push"]
    PUSH --> REG["Registry + production tag"]
    REG --> D{"Deployment verifies digest / provenance?"}
    D -->|"Yes and mismatch detected"| STOP["Reject untrusted artifact"]
    D -->|"No"| RUN["Pod pulls unintended image"]
    RUN --> IMPACT["Malicious code runs with Pod's granted privileges"]
```

An image pushed to production via an apparently valid route can bypass manual reviews if deployment pipelines trust mutable tags. Layered defenses must work together:

- Harden CI runners, release permissions, and registry credentials; use short-lived, narrow-scoped tokens where feasible.
- Generate/attach SBOMs, scan results, and provenance to the exact artifact.
- Sign images or attestations; verify against policy and trusted issuer identities.
- Pin digests in manifests rather than trusting mutable tags.
- Constrain runtime privileges so **even a malicious image** struggles to access unneeded resources.
- Monitor audit events for pushes, tag changes, deployments, and new runtime behavior.

**Digests verify the exact referenced content**; signatures/provenance provide evidence of "who/which workflow produced this content." Neither mechanism proves on its own that a program lacks backdoors.

### 9.3. Scenario C: container exploit affecting the node

A compromised application tries invoking syscalls or abusing capabilities/mounts to break out of the container boundary. If a kernel/runtime exploit path exists, blast radius can expand from Pod to node.

To limit impact:

- Avoid granting `privileged` or powerful capabilities unless genuinely required.
- Never mount Docker/container runtime sockets or sensitive host paths into application workloads.
- Enforce seccomp/MAC, non-root, and user namespaces/rootless mode where appropriate.
- Patch kernels/runtimes; isolate low-trust workloads on separate nodes or stronger sandboxes when the threat model demands it.
- Monitor process activity, sensitive file writes, node APIs, and network shifts.
- When node compromise is suspected, expand investigation to **co-located workloads**, credentials, and related control-plane interactions.

Do not equate "container RCE" with "node compromised." Identifying the **boundary crossing** and supporting evidence is critical during response.

## 10. Control matrix: who prevents, who detects, who remediates?

| Scenario | Preventive control | Detection / evidence | Primary remediation point |
|---|---|---|---|
| API leaks data via IDOR | Per-object/tenant authorization | API access logs, authz tests, business audits | Code and data access layer |
| User-space library has CVE | SCA, dependency updates, minimal base image | SBOM, image scan, CI results | Source/Dockerfile and image rebuild |
| Image replaced in registry | Registry permissions, digests, signing, admission | Push/deploy audits, digest mismatch, provenance | CI/registry and deploy policies |
| Secret exposed in image | Secret scanning, secure build secrets | Image scan, repo and build-history audits | Revoke secret, fix build, re-release |
| Unnecessary privileged Pod | Admission, appropriate PSS `Restricted`/`Baseline` | Manifest audits, policy reports | Manifest and cluster policies |
| Pod has broad Secret read access | Least-privilege RBAC, disable unused tokens | API audits, service account mappings | Role/RoleBinding and service account |
| Pod connects illegally to other services | NetworkPolicy and service authn/authz | Network flow logs, DNS, app logs | Network, workload identity, service permissions |
| Node kernel vulnerability | Kernel/runtime patching, syscall/privilege limits | Node inventory, vulnerability findings, EDR/runtime telemetry | Node OS/kernel/runtime |
| Kubelet/admin credential abused | IAM/RBAC, credential protection, auditing | API audits, node/control-plane logs | Node/control plane, credential rotation |
| Indicators of container escape | Runtime controls, node isolation | Process/syscall/file/network events; forensic evidence | Isolate node, investigate, rebuild/replace |

**Important perspective:** A single finding often has **multiple owners**. For instance, a Pod reading unneeded Secrets typically requires the app team to drop token dependencies, the platform team to tighten RBAC/admission, and the security team to update detections/monitoring.

## 11. Illustrative configuration sample: from application to Pod

Example of an `orders-api` that only handles HTTP on port 8080 and connects to a DB using dedicated credentials. The manifest illustrates closing multiple attack paths. This is a **learning sample**: namespace/registry/digest must be replaced with real values and tested with the application.

### 11.1. Service account isolated from the Kubernetes API

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-secure
automountServiceAccountToken: false
```

Do not bind Roles/RoleBindings if the application does not need the Kubernetes API. Setting `automountServiceAccountToken: false` on the service account establishes a safe default; Pod specs can also set it explicitly. The service account still exists as a workload identity, while disabling automatic token mounting limits token abuse risk.

### 11.2. Deployment using least privilege

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-secure
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Placeholder value; replace with an actual SHA-256 digest.
          image: registry.example.com/orders/api@sha256:<verified-digest>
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
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 64Mi
```

**Reading layer by layer:**

- **Application:** must support UID 65532, port 8080, a read-only rootfs, and a temporary write directory; otherwise adapt application design.
- **Container:** uses non-root, drops all extra capabilities, blocks privilege escalation, applies seccomp profile, and bounds writable storage.
- **Host:** kernel/runtime enforces these limits; they must be patched and monitored.
- **Cluster:** Deployment attaches a dedicated service account, disables token mounting, and sets requests/limits. Admission policies/RBAC govern who can create or modify the Deployment.

The YAML above **cannot be deployed directly** because `<verified-digest>` is a placeholder and namespace/registry are examples. In real deployments, create the namespace, verify the digest and image, and configure probes, TLS, secrets, topology, quotas, and matching policies.

### 11.3. NetworkPolicy: constraining one side of the access path

Default-deny ingress and egress for Pods in the namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: orders-secure
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

With this policy in place and enforced by the CNI, selected Pods require **explicit allow policies** to send/receive needed traffic. Never apply it blindly to a live environment before mapping API ingress, DNS, and DB paths, or you risk disrupting the application.

Example allowing Pods labeled `app: orders-api` to receive TCP/8080 connections from gateway Pods in the same namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-gateway-to-orders
  namespace: orders-secure
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

This is **one ingress example**, insufficient for a complete system. If the gateway lives in another namespace, add an appropriate namespaceSelector; if traffic enters via an ingress controller, determine how the CNI sees the traffic source. Egress to DNS/DB needs separate policies. Never infer from YAML alone that the CNI supports or enforces policies properly.

### 11.4. Table: "what controls are still missing?"

Even though the sample restricts container privileges, other layers remain essential:

| Remaining task | Why it is needed |
|---|---|
| Business authorization testing | The manifest does not know which user may read which order |
| Image scanning, SBOM, signatures/provenance | Security context does not prove the artifact is trustworthy |
| Secrets management and DB roles | Limits permissions against data outside the container |
| Cluster RBAC and admission | Restricts who can create/modify risky workloads |
| Complete NetworkPolicies, TLS/mTLS if appropriate | Reduces lateral movement, secures identity and data in transit |
| Patching kernel/runtime/kubelet/CNI | Fixes flaws in the shared foundation |
| Runtime monitoring and incident response | Detects incidents that bypass preventive controls |

## 12. Four-layer security review workflow for a workload

An effective review starts from **actual operational flows** rather than randomly checking individual settings.

### Step 1. Map data flows and identities

List components: client, gateway, Pod, database, Kubernetes API, registry, CI/CD, and node. For each connection, ask:

- Who initiates the connection? How is it authenticated?
- Which actions are allowed? Are permissions scoped by resource/tenant/namespace?
- Does sensitive data or any secret cross this path?
- If the upstream side is compromised, which downstream targets are exposed?

### Step 2. Verify the artifact to be executed

- Does the image specify an exact digest?
- Do the base image and dependencies have clear provenance?
- Are SBOMs, scan results, and vulnerability-handling policies in place?
- Is provenance/signature evidence present if required by the organization?
- Who can push, update tags, or delete images in the registry?

### Step 3. Verify runtime privileges and resources

- Does it run non-root, drop capabilities, enable seccomp, and block privilege escalation?
- Does it use `privileged`, host namespaces, `hostPath`, or runtime sockets?
- Which volumes are writable, and who can read their contents?
- Which service account does the Pod use, and is the token mounted?
- How is the container resource-bounded, and does it require special devices or syscalls?

### Step 4. Inspect networking, data, and segmentation

- Is ingress restricted to needed sources? Is egress restricted to needed targets?
- Does the CNI enforce NetworkPolicies?
- Is sensitive communication properly authenticated and encrypted?
- Does the DB user hold least privilege? Can secrets be rotated/revoked?
- Do workloads of differing trust levels share nodes? If so, has that risk been evaluated?

### Step 5. Verify nodes and cluster

- Are node/kernel/runtime within an active update lifecycle?
- Who holds admin rights, Pod creation rights, RoleBinding edit rights, or Secret read rights?
- Does the namespace have suitable Pod Security Admission? Are policies verified?
- Do API audit logs and runtime events provide enough visibility into what happened?
- Do Pod/node isolation and recovery procedures exist?

**Expected output** is a decision matrix listing risks, affected assets, existing controls, remaining gaps, owners, and verification evidence. A list of installed tools cannot substitute for this output.

## 13. Inspecting configuration using read-only operations

On a **test cluster**, with an account holding appropriate read permissions, inspect configurations:

```bash
# View Pods, nodes, namespaces, and assigned service accounts.
kubectl get pods -A -o wide
kubectl get nodes -o wide
kubectl get serviceaccounts -n orders-secure

# Inspect specific Deployment and NetworkPolicy manifests.
kubectl get deployment orders-api -n orders-secure -o yaml
kubectl get networkpolicy -n orders-secure
kubectl describe pod <pod-name> -n orders-secure

# View node details to assess versions and runtime.
kubectl describe node <node-name>
```

During an RBAC permission audit, with **appropriate permissions**:

```bash
kubectl get role,rolebinding -n orders-secure
kubectl get clusterrolebinding

# Check permissions of the currently logged-in identity.
kubectl auth can-i list secrets -n orders-secure

# Only when granted impersonation rights, use --as to
# check a specific service account per governance policy.
kubectl auth can-i get secrets -n orders-secure \
  --as=system:serviceaccount:orders-secure:orders-api
```

**Interpret carefully:**

- `kubectl auth can-i` with `--as` depends on the caller's impersonation rights; a denial caused by lacking impersonation permission does not prove the target service account lacks access.
- `kubectl get deployment -o yaml` shows desired configuration state; compare against actual Pods, image digests/container IDs, and admission policies when verifying deployments.
- `kubectl get networkpolicy` confirms policy objects exist, **not that the CNI is enforcing them**. Test traffic in a controlled manner and inspect the dataplane implementation.
- `kubectl describe node` reports node/kernel/container runtime metadata as reported; verifying patches and live kernels may require combining node-level inventory/observations where appropriate.
- Never run commands that alter or isolate production workloads just to complete a lab exercise.

### Result interpretation exercise

Suppose an inspection yields:

- The Deployment uses an image by digest.
- The Pod sets `runAsNonRoot: true` and `seccompProfile: RuntimeDefault`.
- The service account has a Role allowing only reading ConfigMaps in the namespace.
- The namespace has no NetworkPolicy yet, and the API service connects to a DB.

**What can you conclude?** Certain artifact/runtime/API restrictions are applied. **You cannot conclude** that the app is safe against IDOR, DB credentials are scoped, networking is segmented, nodes are patched, provenance is verified, or incident detection is complete. Prioritize checking the DB path and cross-namespace Pod access conditions while validating the environment and threat model.

## 14. Team roles: coordinated responsibility, no finger-pointing

| Team / role | Typical responsibilities | Coordination evidence |
|---|---|---|
| **Developer / application owner** | Authn/authz logic, dependencies, inputs, secret usage, logging, least-privilege needs | Security tests, threat models, dependency lists, requirement manifests |
| **Platform/SRE/Kubernetes owner** | Node/kernel/runtime, admission, RBAC framework, CNI, registry integration, infra monitoring | Node baselines, cluster policies, audits, rolling-update runbooks |
| **Security/AppSec/DevSecOps** | Standards, threat modeling, scanning/policy tools, risk triage, investigation support | Release criteria, policy-as-code, exception records, risk reports |
| **CI/CD / supply-chain owner** | Runner security, signing/provenance, build/push credentials, artifact records | Build logs, digests, SBOMs, attestations, origin checks |
| **Data/IAM owner** | DB roles, secrets, key management, cloud identities, rotation | Permission matrices and data-access audits |
| **Incident response/on-call** | Alert triage, impact scoping, evidence preservation, isolation, and recovery | Timelines, response decisions, evidence, postmortems |

Exact responsibilities vary by organization. On **managed Kubernetes**, the provider may operate portions of the control plane or nodes; customers remain responsible for workloads, identities, networking, data, and configurations within their management scope. Always read the shared responsibility model of the specific platform in use.

## 15. Incident response based on which layer was breached

When an alert fires, separate **what was observed** from **what is still only a hypothesis**.

### 15.1. From initial signal to investigation scope

| Initial indicator | Priority investigation scope | Evidence to collect |
|---|---|---|
| Anomalous login/API IDOR | Application, user accounts, accessed data | Access logs, business audits, request IDs, permission decisions |
| Unexpected shell inside container | Application, container/Pod, Pod secrets, and network connections | Process tree, runtime events, Pod metadata, image digest, network flows |
| Service account token abused | Origin Pod, RBAC, accessed API resources | Kubernetes audit logs, RoleBindings, token scope, usage timestamps |
| Unauthorized image push | CI, registry, credentials, deployments running that digest | Registry audits, CI logs, manifest/digest, signatures/provenance |
| Signs of container escape/node compromise | Node, co-located workloads, host credentials, related APIs | Kernel/runtime logs, node inventory, process/network telemetry, Pod placements |
| Unusual ClusterRoleBinding modification | Control plane/IAM, acting account, cluster-wide impact | API audit logs, RBAC diffs, identities, resource activity |

### 15.2. Controlled response workflow

1. **Confirm and triage:** record timestamps, signals, namespace, Pod, container ID, image digest, node, service account, and observed impact.
2. **Preserve evidence:** capture logs and telemetry, Kubernetes events, manifests, related RBAC, registry/CI audits, and network traces per retention policies. Protect evidence from tampering.
3. **Contain spread:** consider blocking network flows, disabling exposed accounts/credentials, pausing rollouts, and isolating Pods/nodes per playbook and availability requirements.
4. **Assess crossed boundaries:** App to container? Container to node? Token to Kubernetes API? Neither expand nor shrink scope based on guesswork.
5. **Remediate root cause:** patch app flaws, revoke/rotate secrets, rebuild images from clean sources, update kernel/runtime, replace nodes, or fix RBAC/admission/network policies.
6. **Recover and verify:** deploy trusted artifacts, verify version/digest, privileges, and behavior; keep monitoring for recurrence.
7. **Postmortem:** update tests, policies, detection rules, SBOM/inventories, and on-call workflows.

Do not treat **deleting a Pod** as complete remediation. Kubernetes can recreate another Pod from the same risky image/config, while stolen credentials and accessed data still require separate handling.

### 15.3. When to escalate scope from Pod to node or cluster?

Expand investigation scope when credible evidence or indicators show:

- Access to host mounts/sockets/devices beyond normal needs.
- Kernel/runtime exploitation or unknown processes on the node.
- Access to node/kubelet credentials, shared volumes, or neighboring workloads.
- Control-plane API calls inconsistent with the Pod's identity/intent.
- Alerts spanning multiple nodes, namespaces, or the control plane.

These are criteria defining **investigation scope**, not a foregone conclusion that the whole cluster is compromised.

## 16. How to prioritize security investments with limited resources

Controls should be ordered by actual workload risk, though a practical initial rollout sequence is:

| Phase | First actions | Why it helps |
|---|---|---|
| **1. Know what you are running** | Inventory workloads/nodes/image digests, assets, and data flows | You cannot fully protect components you do not know exist |
| **2. Close obviously excessive privileges** | Remove unneeded privileged/hostPath/sockets, tighten RBAC, disable unused tokens | Cuts blast radius when an app is exploited |
| **3. Secure artifacts and builds** | Lock down registry/CI, scanning, SBOM, digests, and provenance policies | Reduces risk of untrusted code entering production |
| **4. Harden nodes and cluster** | Patch kernel/runtime, admission, NetworkPolicy, OS baselines, account audits | Reduces lateral spread from Pods to infrastructure |
| **5. Measure and respond** | Runtime monitoring, API audits, on-call ownership, drills | Speeds detection and reduces incident duration/scope |
| **6. Continuously improve** | Threat modeling, policy QA, regression tests, exception reviews | Keeps controls aligned as architecture evolves |

Ordering does not mean critical app bugs can wait. Actively exploited flaws or leaked secrets demand immediate incident-level response.

## 17. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| "Containers isolate completely; an app bug cannot affect the node." | Linux containers share the node kernel; privileges, configs, and flaws govern escape feasibility. |
| "The app is protected by NetworkPolicy, so authorization isn't needed." | NetworkPolicy governs network flows; it does not know which user may read which business record. |
| "Creating a new Kubernetes namespace isolates tenants." | Namespaces scope API objects and policies; they do not create separate kernels or block traffic by default. |
| "An image with a clean CVE scan is secure." | Scanners have limits; they do not replace logic checks, runtime config, provenance, or node security. |
| "TLS encryption replaces authorization." | TLS protects transport and can authenticate endpoints; per-operation permissions must still be enforced. |
| "A signed image means no malware." | Signatures verify origin/integrity under a trust model, not harmlessness of contents. |
| "Non-root solves all container escape risks." | Must be paired with capabilities, seccomp, MAC, mounts, user namespaces, and patching. |
| "Disabling the service account token blocks DB access." | Databases use separate identities/credentials and network paths; two systems, two permission sets. |
| "One compromised Pod means the cluster is compromised." | Evidence is needed showing lateral movement from Pod to node/API/other resources. |
| "Updating the image patches the node kernel." | Images primarily hold user space; the running kernel belongs to the node environment. |
| "Having audit logs means we have incident response." | Requires alerts, responders, playbooks, evidence handling, and remediation verification. |

## 18. Practice exercises and guided answers

### Exercise 1. Choose the right remediation location

A scanner flags an image-processing library inside an image with a CVE. Meanwhile, inventory shows an outdated node Linux kernel and a Pod service account permitted to `get secrets` across all namespaces.

**Classify and propose three independent remediation tracks:**

1. **Image library:** update the dependency/base image if needed, rebuild, re-scan, release a new digest, and deploy.
2. **Node kernel:** assess impact by version and exploitability, patch the node/runtime, and verify the running kernel after rollout/reboot as needed.
3. **Kubernetes API permissions:** narrow the Role/ClusterRoleBinding and service account scope, disable token mounting if the app does not call the API, and review audit logs.

**Takeaway:** A single workload can carry simultaneous **application/image**, **node**, and **cluster** risks; each needs its own owner and remediation path.

### Exercise 2. Analyzing the blast radius of an RCE

An `upload-api` Pod suffers RCE. It runs non-root, drops capabilities, disables service account token mounting, and uses no `hostPath`. However, egress remains open and the workload connects to a DB using credentials able to read all customer records.

**Question:** Can we conclude there is "no serious risk"?

**Guided answer:** No. Container and Kubernetes API restrictions cut several pivot paths, yet **DB permissions and open egress** remain critical exposure paths. Scope the DB role to business needs, restrict networking, audit DB access, rotate exposed credentials, and patch the RCE. Analyzing potential container escape still relies on evidence, not just the RCE alert.

### Exercise 3. Comparing two configurations

| Attribute | Pod A | Pod B |
|---|---|---|
| Image | From trusted registry, pinned by digest | Has digest, unverified origin |
| UID | Non-root | Root |
| Capabilities | Drop ALL | Retains many privileges |
| Service account token | Not auto-mounted | Auto-mounted, broad rights |
| Network | Ingress/egress policies enforced | Wide open |
| Node | Kernel actively maintained | Node missing critical patches |

**Question:** Is Pod A strictly more secure in every respect than Pod B?

**Guided answer:** Pod A applies more helpful restrictions per the assumed table, yet "absolute" security cannot be declared. Code behavior, secrets, data permissions, exposure, vulnerabilities, and the threat model still matter. For Pod B, the obvious risk is multiple weak layers compounding so that if the app is breached, blast radius grows sharply.

### Exercise 4. Identifying post-incident evidence

An alert records the `billing-worker` container spawning an unusual shell and connecting to an unfamiliar IP address. An SRE wants to delete the Pod immediately to clean it up.

**Name four types of evidence to preserve and two long-term fixes.**

**Guidance:**

- Capture process/runtime events and timestamps.
- Save Pod spec, namespace, node, container ID, image digest, and identities/volumes.
- Preserve network/DNS telemetry, application logs, and relevant Kubernetes audit logs.
- Audit secrets/credentials, DB access paths, and related activity on the node.
- Long-term fixes: patch the initial entry point, revoke exposed secrets, release a verified image; update seccomp/RBAC/network policies and detection rules. Isolate per playbook while weighing evidence preservation before destructive actions.

### Self-check questions

**1. Why does a secure Container Registry still not guarantee runtime safety?**  
Because a registry protects artifact storage/distribution; container privileges, node security, networking, API access, and application logic are governed at other layers.

**2. What is the difference between Kubernetes RBAC and business authorization?**  
Kubernetes RBAC restricts actions on Kubernetes API resources. Business authorization determines who can perform actions on application data and functionality.

**3. Why shouldn't Kubernetes namespaces be treated as absolute multi-tenant boundaries?**  
Namespaces do not create separate kernels and do not isolate network traffic by default; API permissions, networking, workload isolation, and potentially dedicated nodes/VMs are needed based on trust.

**4. When a Pod is compromised, why check its service account and network?**  
Because those are the permitted paths for the process to interact with the Kubernetes API and external systems; they determine lateral-movement or data-exfiltration potential.

**5. Where does patch ownership sit if a vulnerability belongs to the node's Linux kernel rather than an image library?**  
With the corresponding OS/kernel/node update workflow coordinated by the platform/node owner; rebuilding images does not update the running kernel.

## 19. Key terms to remember

- **Defense in depth:** Layered defenses so a single flaw struggles to cause catastrophic impact.
- **Blast radius:** Potential impact scope if a component is compromised or fails.
- **Threat model:** Structured model of assets, actors, attack paths, trust assumptions, and mitigations.
- **Image / digest:** Packaged software artifact; digest uniquely identifies exact image content.
- **SBOM:** Software Bill of Materials used to track dependencies and aid vulnerability management.
- **Supply-chain security:** Protecting source, builds, testing, signing, distribution, and deployment of artifacts.
- **Least privilege:** Granting only the permissions genuinely required for specific operations.
- **Security context:** Privilege and security settings for processes/containers/Pods.
- **Linux namespace:** Kernel mechanism isolating views of OS resources.
- **Kubernetes namespace:** Logical scope for organizing API resources, policies, and certain authorization rules.
- **Service account:** Kubernetes identity attached to a workload to call the API per assigned permissions.
- **RBAC:** Role-based access control mechanism for the Kubernetes API.
- **Admission:** Step inspecting/validating objects against policy prior to persistence/deployment.
- **NetworkPolicy:** Object defining network rules for Pods; requires dataplane/CNI support for enforcement.
- **Container escape:** Breaking out of a container's intended isolation boundary to interact with out-of-scope resources.
- **Runtime monitoring:** Observing and detecting anomalous container/host behavior during execution.
- **Control plane / data plane:** State/management layer versus the execution layer handling traffic and workloads.

## 20. Unifying the layers into an operational principle

When designing or reviewing a DevSecOps container system, ask in sequence:

1. **How can the application be abused?** Which users, inputs, and logic flaws form entry points?
2. **If the app is compromised, what can the process do?** How are UID, filesystem, capabilities, seccomp, secrets, and networking constrained?
3. **If container isolation fails, is the node protected?** Are kernel/runtime patched, are dangerous mounts/host privileges absent, and what other workloads share the node?
4. **If identities or management resources are abused, what does the cluster limit?** How are RBAC, admission, network policies, service accounts, auditing, and trust partitioning configured?
5. **Is the running code verified and traceable?** SBOM, digests, registry permissions, provenance/signing, CI controls.
6. **If defenses are breached, who knows and who acts?** Runtime events, audit logs, owners, playbooks, isolation capability, and clean-source recovery.

**Application security** stops business-logic abuse and malicious inputs. **Container security** constrains what is packaged and what processes may do. **Host security** safeguards the shared kernel/runtime base. **Cluster security** governs orchestration rights, identities, networking, and cross-workload policies. These layers connect via source, images, credentials, syscalls, networks, and APIs; therefore they must be designed, verified, and observed as **one unified system** across the entire build → distribution → execution → response lifecycle.
