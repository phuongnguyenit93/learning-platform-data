# Security Roles of the API Server, Kubelet, Runtime, and Node

> **Chapter:** Kubernetes Boundaries  
> **Lesson:** Security Roles of the API Server, Kubelet, Runtime, and Node  
> **Module Scope:** `DEVSECOPS_CONTAINER_SECURITY` — securing containers from build, image scanning, SBOM, and registry to Pod/Kubernetes policy, secrets management, Linux privilege restriction, runtime monitoring, and incident response. This lesson explains **who protects what at each Kubernetes boundary**, how those boundaries connect, and how to verify them with concrete evidence.

## 1. Opening Scenario: Is a Created Pod Actually Safe?

A team deploys the `orders-api` application with the command:

```bash
kubectl apply -f orders-deployment.yaml
```

The API server responds `deployment.apps/orders-api created`. This **does not mean** the process has started securely or that the image has been verified. From the API request to a running container, there are multiple components with different responsibilities:

- **API server:** authenticates who is calling the API, checks authorization, applies admission policies, manages declarative state, and persists data through the control plane storage layer.
- **Controllers and scheduler:** reconcile desired state, select where to run the Pod, and configure related objects within the scope of their granted permissions.
- **Kubelet:** the agent on the node that receives Pods assigned to the node, prepares volumes/secrets, and instructs the container runtime to create, run, and stop containers.
- **Container runtime:** implements CRI, pulls images, manages container/pod sandboxes, and invokes the OCI runtime component to create processes.
- **Node (kernel, filesystem, network, OS):** the layer where real isolation mechanisms are enforced, such as namespaces, cgroups, seccomp, Linux capabilities, AppArmor/SELinux, and mount permissions.

If one component is misconfigured, protections in another component may not be enough. A Pod allowed by RBAC can still run an unverified image; a Pod with `runAsNonRoot` is still impacted if the node/kernel is compromised; a NetworkPolicy that exists as YAML but is not enforced by the CNI still does not isolate traffic.

**Lesson objective:** distinguish protections across the **control plane**, **node agent**, **container runtime**, and **host OS**, avoiding the claim that a single policy solves all of container security.

After this lesson, learners will be able to:

1. Describe the path of a Pod creation request and the security decision points at each component.
2. Distinguish authentication, authorization, admission, and kernel enforcement.
3. Understand node identity, the kubelet API, and the limits of the Node authorizer/NodeRestriction.
4. Identify the roles of CRI, OCI runtime, Linux namespaces, cgroups, capabilities, seccomp, and LSMs.
5. Explain why node compromise, a privileged container, hostPath, or a runtime socket can break the Pod boundary.
6. Perform labs to verify RBAC, Pod Security Admission, and securityContext; observe configuration from the API and actual process state.
7. Design hardening, monitoring, and response checklists when a boundary is breached.

**Prerequisites:** understanding of Pod, Deployment, namespace, ServiceAccount, Docker/OCI images, and the `kubectl` CLI. The lab requires a **test cluster** with Linux nodes and permissions to create namespaces/Pods/Roles; node-level read steps require separate operator privileges. Do not run privileged experiments on a production cluster.

## 2. Diagram of the Four Core Boundaries

```mermaid
flowchart TB
  U["Developer / CI / GitOps"] -->|"HTTPS + identity"| A["API server"]
  A --> G["Authentication → Authorization → Admission"]
  G -->|"API objects"| E["State store / etcd"]
  E --> CT["Controllers + Scheduler"]
  CT -->|"Pod assigned to node"| K["Kubelet on node"]
  K -->|"CRI gRPC"| C["Container runtime: containerd/CRI-O/..."]
  C -->|"OCI / runtime operations"| O["OCI runtime: runc/crun/..."]
  O --> L["Linux kernel: namespaces, cgroups, LSM, seccomp"]
  K --> VOL["Volumes, secrets, Pod lifecycle"]
  C --> IMG["Image pull + local image/content store"]
  N["Node OS, services, runtime sockets, disk, network"] --- K
  N --- C
  N --- L
```

**Key distinctions:**

- **The API server decides whether an operation via the Kubernetes API is valid.** It does not directly enforce every syscall made by the application.
- **Kubelet turns a PodSpec assigned to the node into concrete actions** and reports status. Kubelet does not replace API admission and is not a general-purpose policy engine for all application requirements.
- **The runtime creates and manages container/pod sandboxes** according to the configuration it receives; it does not verify SBOMs, image signatures, or evaluate supply-chain policies by default unless a dedicated mechanism is integrated.
- **The kernel/node enforces isolation on the actual machine.** The node has very high privilege over the containers running on it; a container is not a VM with an independent kernel.

This is a logical model. In a real cluster, the scheduler and controller manager talk to the API server over the API; they do not interact directly with etcd as a simplified diagram might mislead readers to believe. Kubelet also watches the API server and writes status through the API, while the control plane persists state via dedicated communication with etcd.

## 3. Classifying Security Questions by Component

| Question | Primary Component | Additional Verification Needed |
| --- | --- | --- |
| Who is allowed to call the API to create a Pod? | API server: authentication + RBAC | Identity provider, CI credentials |
| Is the Pod allowed to have `privileged: true`? | Admission, e.g., Pod Security Admission / policy engine | Kubelet/runtime executing the PodSpec |
| Does the image have valid signatures and provenance? | Supply-chain verifier/admission/promote gate | Registry/OCI artifact, build pipeline |
| Which Pods have permission to read Secret X via the API? | API server RBAC and API authorization | Node/kubelet permitted to access Secrets for assigned Pods |
| Which Pods/Secrets is kubelet allowed to read? | Node identity + Node authorizer and related admission | Node compromise, kubelet API hardening |
| Which containers are running on the node? | Kubelet + CRI runtime | Node OS/process inspection |
| Does the process have `CAP_SYS_ADMIN`? | Runtime → Linux kernel capability sets | Pod securityContext, privileged state |
| Does the container invoke syscalls blocked by seccomp? | Kernel seccomp enforcement | Runtime profile, node compatibility |
| Can Pod A send packets to Pod B? | CNI/NetworkPolicy dataplane if supported | Application/mesh mTLS/authz |
| Who can directly access the container runtime socket? | Node permissions/host hardening | hostPath/privileged Pod, daemon authentication |
| Does the Pod keep running if the API server temporarily disconnects? | Kubelet and runtime maintain existing processes | Cluster control, control plane recovery |
| How is Secret data protected at rest? | API server encryption at rest, etcd/storage controls | Secret projection, node OS, backups |

**How to read this table:** “Primary component” does not mean that component alone is sufficient to protect every other path. For example, RBAC forbidding a user from reading a Secret via the API does not guarantee the Secret cannot be read from a node running a Pod with that Secret mounted.

## 4. First Boundary — The API Server Protects the Kubernetes API

The API server is typically the gateway for interacting with Kubernetes objects: Pod, Deployment, Role, Secret, Node, PersistentVolumeClaim, CustomResource, and many others. `kubectl`, controllers, operators, the scheduler, and kubelet all communicate with the API server using their assigned identities and permissions.

### 4.1. Three Core Inspection Layers

```text
Request arrives at kube-apiserver
    |
    v
Authentication: who is sending the request?
    |
    v
Authorization: does that identity have permission for this verb/resource/scope?
    |
    v
Admission: does the object/request satisfy additional conditions?
    |
    v
API validation + persistence → controllers/kubelet continue processing
```

This is a conceptual representation, not an exact specification of every middleware or internal validation order. Depending on the API operation, specialized handling mechanisms apply based on request type.

**Authentication (AuthN)** can rely on X.509 client certificates, ServiceAccount bearer tokens, OIDC identities, or integrated authentication systems. A valid token proves the caller possesses qualifying credentials; it **does not grant permissions by itself**.

**Authorization (AuthZ)** applies authorizers such as RBAC, the Node authorizer, and other configured mechanisms. For workloads, use a ServiceAccount with least privilege; avoid sharing a cluster-admin token with CI build jobs.

**Admission** can mutate or validate an object after authentication/authorization. Examples:

- Pod Security Admission per namespace and Pod Security Standards (Privileged, Baseline, Restricted).
- ValidatingAdmissionPolicy or validating admission webhooks to enforce custom policies.
- Mutating admission to inject defaults/sidecars or adjust configuration according to workflow.

**Important:** admission policy does not guarantee that workloads already running before the policy was enabled are automatically remediated, and it is not a boundary that stops someone with root on a node from controlling processes outside the API.

### 4.2. The API Server Does Not Know Image Trust on Its Own

An image can be referenced by a mutable tag or a digest. By default, the API server is not a CVE scanner, SBOM inspector, or cosign signature verifier. Requiring trusted images requires supply-chain verification and policy mechanisms connected properly (CI release gate, admission verifier, or an equivalent model).

Ideal flow:

1. CI builds the image in an approved builder, generates SBOM/provenance, and scans for vulnerabilities.
2. The image is signed and stored in a registry with restricted access.
3. Deployment pins a **verified digest**, not just a mutable tag.
4. Admission checks source, policy, and required constraints.
5. Kubelet/runtime pulls the declared image; the node still requires hardening.

A valid signature does not replace source/builder policy, and an admitted Pod does not guarantee the application is free of RCE.

### 4.3. Auditing and Limiting API Permissions

API auditing helps determine who created or modified a Pod, Secret, RoleBinding, or workload configuration. However, logs must be **designed not to record Secrets/tokens in audit content**; verbose logging containing sensitive data should not be enabled without access controls and retention policies.

Key practices:

- Use TLS and verify the API server endpoint identity.
- Grant RBAC scoped to the required namespace/resource/verb.
- Restrict `impersonate`, `bind`, `escalate`, and permissions to modify Roles/RoleBindings.
- Protect creating `pods/exec`, `pods/attach`, and `pods/portforward` by role; these permissions can create direct access paths into workloads.
- Restrict permissions to create Pods with host mounts or privileged mode, even if the caller cannot read Secrets directly.
- Enforce Pod Security/validating policies and monitor policy failures or exemption changes.
- Restrict network access to the API server and monitor client auth failures, audit events, and API Priority and Fairness where appropriate.

### 4.4. Etcd Is a Sensitive Data Layer, Not a General Client Endpoint

Etcd stores Kubernetes state. Direct access to etcd can expose a very broad scope of data, including Secrets if encryption at rest is not properly configured.

- Do not expose etcd endpoints to user networks or regular workloads.
- Protect API server ↔ etcd communication and peer traffic with appropriate authentication and encryption.
- Enable **encryption at rest** for sensitive resources using Kubernetes mechanisms and manage KMS/key rotation.
- Protect snapshots/backups, restrict read permissions, and rehearse restores.
- Do not treat “Secrets using base64 in YAML” as encryption; base64 is only character encoding.

On managed Kubernetes, some of these details are managed by the provider; operators must still understand the **shared responsibility model** and the choices controlled by the tenant.

## 5. Second Boundary — Kubelet Is a Privileged Agent on the Node

Kubelet runs on each node and operates according to the PodSpecs assigned to that node by the API server. Kubelet coordinates with the runtime to:

- Synchronize Pod lifecycle, create/stop containers, and track status.
- Set up various volume types, Secret/ConfigMap projections, and Pod resources.
- Call CRI and required plugins/node services.
- Run health checks, update status, and handle restarts/eviction as configured.
- Contact the API server to read objects needed by assigned Pods and report node/Pod status.

**Common misconception:** Kubelet is not a “second API server” capable of granting itself arbitrary RBAC permissions. It typically has a node identity with specialized permissions; its exact privilege level is governed by the authz mode and related controllers/admission.

### 5.1. Node Identity, Bootstrap, and Certificates

In a typical configuration, kubelet has a node identity of the form:

```text
Username: system:node:<node-name>
Group: system:nodes
```

With TLS bootstrap and certificate rotation properly configured, the node certificate used to authenticate to the API server has a managed lifecycle instead of sharing a static admin token. **Node names/CSRs must be validated and issued properly**, preventing an unknown machine from registering with an existing node identity.

A node certificate must not be treated as equivalent to a cluster administrator account; it needs permissions scoped by the Node authorizer and related policies. A compromised node can still expose **credentials and data of Pods running on that node**.

### 5.2. Node Authorizer and NodeRestriction

For a properly configured cluster:

- **Node authorizer** restricts which objects a node can access via the API, typically tied to Pods scheduled on that node and their related Secrets/ConfigMaps/PVCs.
- **NodeRestriction admission plugin** restricts certain write operations on Node/Pod objects from kubelet identities, including restricting specific node labels reserved for isolation decisions.
- These two mechanisms **complement each other** and must be verified as actually enabled; they do not exist automatically just because Kubernetes has the feature.

Do not confuse “the node can only read Secrets of assigned Pods” with “that Secret is safe against a compromised node.” An attacker with root on the node can access the filesystem, runtime, memory, or mounted secrets of workloads on that node according to system capabilities; this is why workloads of different trust levels should not be co-located on the same node if the threat model requires strong isolation.

### 5.3. Securing the Kubelet API

Kubelet exposes an HTTPS API for certain operations/metrics/debugging depending on configuration; the common port is **10250**. Some older configurations used a read-only port **10255**. Operational principles:

- Disable anonymous access unless needed; use appropriate authentication/authorization modes, typically webhook via the API server, per version documentation.
- Do not expose the Kubelet API to the Internet or untrusted networks; restrict traffic to the control plane and approved components.
- Do not enable the read-only Kubelet port or insecure endpoints merely for metrics collection convenience.
- Manage kubelet serving/client certificates, CAs, and rotation; avoid disabling TLS verification when scraping metrics.
- Audit and monitor requests to kubelet, especially exec/log/port-forwarding or privileged paths.
- Separate monitoring accounts from workload-control permissions; use authenticated metrics endpoints or managed telemetry.

Flag names and settings can vary by version and distribution, so always inspect the **actual kubelet config**. Enabling `--authorization-mode=Webhook` will not save a node where root is exposed or a network setup that allows direct access to the runtime socket.

### 5.4. Static Pods: An Exception to API Admission Boundaries

Kubelet can manage **static Pods** from local manifest files according to node configuration. In that case, kubelet creates containers based on files on the host without going through the API server’s normal Pod creation flow; a mirror Pod may appear in the API to reflect status.

**Security implication:** API server admission policies do not filter static Pod files placed on the node by someone with write access there. Therefore, node filesystem permissions, automated config management, and restricting root access on control-plane/worker nodes are essential.

Do not use static Pods as a way to bypass policy. They exist for specific operational bootstrap needs, not as a convenient privilege-granting mechanism for application workloads.

## 6. Third Boundary — The Container Runtime Executes Container Creation

Kubelet communicates using the **Container Runtime Interface (CRI)**. Common implementations include containerd (with CRI) and CRI-O; CRI provides operations such as creating a Pod sandbox, pulling images, creating/starting/stopping containers, and retrieving status and logs.

A conceptual flow:

```text
PodSpec admitted by the API server
    ↓
Kubelet prepares the Pod, volumes, and runtime configuration
    ↓
CRI RunPodSandbox / CreateContainer / StartContainer
    ↓
Container runtime manages image/content/network sandbox
    ↓
OCI runtime creates Linux processes in namespaces/cgroups
    ↓
Kernel enforces syscalls/access controls for processes
```

**Note:** actual structure depends on runtime, sandbox, CNI, and kubelet version. Do not assume “Docker Engine” is kubelet’s direct runtime; the legacy dockershim integration was removed from upstream Kubernetes and is not the modern CRI model.

### 6.1. What Does the Runtime Do and What Does It Not Do Automatically?

| Runtime/CRI Role | Do Not Assume Automatically Included |
| --- | --- |
| Pull OCI images, store image layers/metadata | Full CVE scanning and SBOM/provenance policy |
| Create container sandboxes per kubelet config | Blocking all unsigned images without an integration |
| Apply security context via OCI runtime/kernel | Fixing application bugs or protecting against kernel compromise |
| Attach prepared mounts/volumes, namespaces/cgroups | Business-level authorization between microservices |
| Report container status to kubelet | Guaranteeing host/node is free of malware |
| Manage logs and runtime-level lifecycle | Backup/retention of application state on PVCs |

A registry may require image pull credentials; those credentials only authorize pulling per registry policy and do not make an image trustworthy by themselves. Signatures and attestations must be verified at a release gate/admission or an equivalent governed mechanism.

### 6.2. Controlling Access to the CRI Socket

The CRI socket is typically a host-local Unix socket. A process with permission to call the runtime via this socket can perform operations with strong impact on containers/pods on the node, depending on configuration.

- Do not mount `/run/containerd/containerd.sock`, CRI-O sockets, or `/var/run/docker.sock` into application Pods or untrusted build jobs.
- **A read-only bind mount of a Unix socket does not make the socket API read-only.** A process can still invoke API calls if it has permission to connect.
- Restrict read/write access to these sockets on the host using ownership, file mode, and MAC policies, granting access only to required system services.
- Do not grant arbitrary root/node debug access for users to run `crictl` in production.
- Monitor changes to socket permissions, hostPath workloads, and anomalous runtime activity.

### 6.3. Runtime Hardening Must Pair with the Node

The runtime must be kept patched and properly configured, yet syscalls, mounts, and capabilities are ultimately enforced by the kernel. An outdated kernel, a tampered host rootfs, or sensitive mounts can undermine this layer.

Do not pick `privileged: true` just to make an application run. Identify required syscalls, file permissions, ports, and volumes, and apply a minimal configuration.

## 7. Fourth Boundary — The Node and Kernel Are the Real Isolation Foundation

Containers on the same Linux node **share the kernel**. Namespaces create isolated resource views; cgroups manage and limit resources; seccomp filters syscalls; LSMs such as AppArmor/SELinux enforce access policies; Linux capabilities partition privileges.

```mermaid
flowchart TB
  P1["Pod A / Process"] --> NS1["Namespaces + UID/GID mapping"]
  P2["Pod B / Process"] --> NS2["Namespaces + UID/GID mapping"]
  NS1 --> K["Shared Linux kernel"]
  NS2 --> K
  CG["Cgroups: CPU, memory, pids..."] --> K
  SC["Seccomp: syscall policy"] --> K
  LSM["AppArmor / SELinux: MAC"] --> K
  CAP["Capabilities + no_new_privs"] --> K
  HOST["Node OS / kubelet / runtime sockets"] --> K
```

### 7.1. What Each Mechanism Protects

| Mechanism | Role | What It Does Not Guarantee |
| --- | --- | --- |
| PID/mount/network/user namespaces | Separates namespaces and certain visible resources/rights | Not a dedicated kernel per Pod |
| cgroups | Limits CPU, memory, pids, and other resources | Does not prevent reading Secrets if the process has access |
| Capabilities | Reduces kernel privileges of a process | Does not fix app bugs or overly broad API permissions |
| `no_new_privs` | Prevents gaining new privileges via exec under Linux rules | Does not remove capabilities already held |
| Seccomp | Reduces the syscall surface | Does not replace DAC/LSM or block every kernel zero-day |
| AppArmor/SELinux | MAC policy for process operations | Does not replace NetworkPolicy or API authz |
| Read-only root filesystem | Restricts modification of the base filesystem | Writable volumes can still be modified |
| User namespaces | Reduces equivalence between container UID 0 and host UID 0 when configured | Does not protect if a host socket or dangerous capability is granted |
| NetworkPolicy/CNI | Restricts traffic if enforced by CNI | Does not automatically encrypt or authorize at L7 |

**Critical boundary:** Anyone with high root privilege on a node typically has the ability to control kubelet/runtime and access resources of Pods on that node. Therefore, the node is usually considered a stronger trust boundary than namespaces/Pods when deciding whether to co-locate workloads of different trust levels.

### 7.2. What Node Hardening Should Include

- Minimal OS, with kernel/CRI/kubelet updated on a security patching schedule.
- Only necessary system services enabled; do not expose SSH/management ports broadly.
- Node certificates and tokens properly managed, audited, and rotated.
- Firewall restricting kubelet API, SSH, runtime endpoints, and control-plane ports.
- Host filesystem permissions, appropriate disk encryption at rest, and management of backup/kubelet directories.
- Default seccomp/LSM profiles enabled and tested; avoid broad `unconfined` for apps.
- Enforce Pod Security policies to restrict privileged mode, host namespaces, hostPath, and dangerous capabilities.
- Separate node pools by trust tier, workload isolation, and taints/tolerations/node selectors **paired with admission control**.
- Alert on creation of privileged Pods, host socket mounts, system service changes, anomalous processes, and kubelet/runtime errors.
- Maintain runbooks to cordon/drain, collect forensics, and rebuild/reprovision suspected compromised nodes.

A cluster that only enables `runAsNonRoot` without protecting the node or CRI socket still has major gaps.

## 8. Path of a Pod Creation Request: Step-by-Step Cross-Check

Suppose a developer has permission to create a Pod in the `shop` namespace:

1. Developer/CI sends the request over HTTPS to the API server.
2. The API server **authenticates** the caller and **authorizes** permission to create Pods in the namespace; if unauthorized, the request is rejected.
3. Admission applies policies: e.g., disallow `privileged`, require seccomp, drop capabilities, and check image digest/signature via installed integrations.
4. The valid Pod object is persisted; the scheduler sees the Pod has no node and selects a node matching resources/constraints.
5. The selected node’s kubelet observes the Pod via the API and prepares volumes, service account token projection if requested, and Pod resources.
6. Kubelet instructs the runtime to create the Pod sandbox and pull images; CNI sets up networking per plugin capabilities and policies.
7. The OCI runtime creates processes; the kernel applies UID/GID, namespaces, cgroups, capabilities, seccomp, and LSMs.
8. Kubelet reports container status/health to the API. Runtime security agents and monitoring can observe process behavior.

**Common misreading:** “Because the API server approved it, syscalls are definitely safe.” Incorrect: API validation/admission is the declarative and permission-control layer, whereas the kernel/runtime enforces at the node. You must inspect both the post-admission Pod spec and actual process state.

### 8.1. Does an API Server Outage Immediately Stop Existing Pods?

Not necessarily. Kubelet/runtime can continue keeping currently running processes alive on the node, depending on the situation. However, operations requiring the API server—such as deployment changes, status updates, fetching uncached objects, issuing/rotating tokens, and controllers—can be impacted. **Do not design a system assuming “if the control plane is down, all workloads remain safe or operate normally.”**

### 8.2. Controllers and the Scheduler Are Also Privileged Identities

The scheduler needs permission to bind Pods; controllers create/update Pods and related resources. A cluster with a CRD/operator granted overly broad `cluster-admin` permissions can become a bypass path around governance policies if the operator is exploited. Restrict controller/operator permissions, protect webhooks, and audit all permission changes.

## 9. Common Ways Boundaries Are Crossed

| Configuration / Incident | Weakened Boundary | Potential Impact |
| --- | --- | --- |
| `privileged: true` | Pod ↔ kernel/host | Broad access to host privileges and devices |
| `hostPID: true` or `hostNetwork: true` | PID/network isolation | Closer access to host processes/network |
| Binding `/var/run/docker.sock` or CRI socket | Pod ↔ runtime/node | Pod can control the runtime if socket API permits |
| hostPath to kubelet data or secrets | Pod ↔ node filesystem | Exposure of data/certs/tokens or modification of sensitive files |
| ServiceAccount token + overly broad RBAC | Workload ↔ API server | Read Secrets/modify Pods/Roles within granted scope |
| Kubelet API open anonymously or weak authz | Network ↔ node management | Access to endpoints with sensitive data/privileges |
| Node compromise | Node ↔ all Pods placed on node | Breaks Pod isolation or steals runtime data |
| Static Pod manifest modified | API admission ↔ node-local workload | Create/modify workloads outside normal API path |
| Unverified image | Supply chain ↔ runtime | Run malicious code or image not matching expected digest |
| NetworkPolicy not enforced by CNI | Pod network ↔ other services | Unintended lateral movement |
| Admission in `warn` mode only | Policy ↔ deployment | Dangerous Pods still get created without enforcement |

Not every configuration in this table leads to full node compromise in every system. Actual impact depends on user namespaces, runtime, kernel, host permissions, and other mitigations. However, these paths must be **high-priority review items**.

## 10. Kubernetes RBAC and ServiceAccounts: Identity on the API Side

### 10.1. A ServiceAccount Does Not Have Admin Rights by Default

A Pod uses a ServiceAccount (SA) as its identity when talking to the Kubernetes API using an appropriate token. **Having a named ServiceAccount does not imply permission to read Secrets.** Exact permissions are defined by Roles/ClusterRoles and RoleBindings/ClusterRoleBindings along with active authorizers.

Some installations grant basic discovery read permissions per cluster configuration. Neither assume every SA has zero permissions nor assume the default SA has write permissions. **Check effective permissions** with `kubectl auth can-i` or a SelfSubjectAccessReview.

### 10.2. Automatic Token Mounting and Lifecycle

- When an app does not need the Kubernetes API, set `automountServiceAccountToken: false` to avoid placing a token into the Pod unnecessarily.
- For workloads that genuinely need the API, prefer projected tokens with appropriate audience and TTL using modern Kubernetes mechanisms.
- Restrict permissions to read Secrets and create Pods; never place bearer tokens in images, ConfigMaps, or CI logs.
- Anyone with shell access in a Pod with a mounted token can read that token within file permission limits; thus `pods/exec` and debug container permissions are also sensitive.
- If a token/SA is compromised, revoke permissions, isolate the Pod, investigate API audit logs, and rotate credentials appropriately.

### 10.3. Frequently Underestimated RBAC Verbs/Permissions

Beyond `get/list/watch secrets`, pay special attention when reviewing:

- Permissions to create/update Pods and Pod templates, which can lead to mounting Secrets or using a different ServiceAccount depending on admission/policy.
- Permissions to create `pods/exec`, `pods/attach`, or debug workloads, which can grant access to processes and data.
- Permissions `create rolebindings`, `bind`, `escalate`, `impersonate`, which carry special privilege implications and must be restricted.
- Permissions to modify webhooks/admission policies or namespace labels `pod-security.kubernetes.io/*`, which can alter policy enforcement scope.
- Permissions to write node labels, taints/tolerations, and selectors, which can affect workload placement and trust zones.

Reduce API permissions **and** reduce runtime permissions, rather than choosing only one.

## 11. Admission Policies Are a Gate Before Execution, Not a Sandbox

Kubernetes provides **Pod Security Standards (PSS)** with these levels:

| Level | Role | When to Use |
| --- | --- | --- |
| Privileged | Minimal restrictions, for specialized system cases | Not used as an application baseline |
| Baseline | Blocks common privilege escalation configurations | Minimum level for many workloads |
| Restricted | Stricter limits: non-root, drop ALL, NNP, seccomp, host restrictions... | Target baseline for typical Linux applications |

**Pod Security Admission (PSA)** has three namespace label modes:

- `enforce`: rejects violating Pods on checked operations.
- `warn`: warns the user without blocking.
- `audit`: records violation metadata in the audit log as configured.

Exact requirements vary by Kubernetes version, Pod/OS type, and policy version; consult your cluster’s documentation. A namespace with only `warn=restricted` will not stop a privileged Pod unless enforcement or another policy is in place.

### 11.1. Admission Does Not Inspect Every Host Action

If someone with root on a node directly controls the runtime or edits a static Pod file, that operation does not pass through normal API admission. Admission also does not automatically retrofit all pre-existing Pods to new rules when policies are tightened.

Therefore, **drift detection**, running workload inventory, node hardening, and runtime/host privilege restrictions are necessary. Do not treat passing admission as forensic proof that a node remains intact.

## 12. Network Boundaries: API Server, CNI, and Pod-to-Pod Policy

Kubernetes networking involves multiple distinct paths that must be distinguished:

1. User/CI ↔ API server: TLS, identity, and RBAC.
2. Kubelet ↔ API server: node identity and authorization.
3. Kubelet/CRI ↔ registry: pulling images over the network with credentials and TLS server verification.
4. Pod ↔ Pod: CNI dataplane, NetworkPolicy, and optionally service mesh mTLS.
5. Pod ↔ metadata service/cloud API: network egress and workload identity.
6. Node ↔ node overlay: may be encrypted by an appropriate CNI, but is not automatically app-level mTLS.

**NetworkPolicy** only takes effect as expected when the CNI supports and enforces it; the Kubernetes object alone does not guarantee isolation. **mTLS** authenticates and protects transport confidentiality between endpoints within its deployment scope, but does not replace AuthorizationPolicy or business-level authorization. A Namespace is not a default network firewall.

### 12.1. A ClusterIP Service Is Not a Security Boundary

Service VIP/DNS provides discovery and load balancing. A Service named `payments.default.svc` does not stop Pods in another namespace from calling it. You need NetworkPolicy, service mesh or application identity, authz, and appropriate egress restrictions.

## 13. Reference Table for a “Defense-in-Depth” Pod

Example Linux app Pod serving only high-port HTTP and not needing the Kubernetes API:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: boundary-probe
  namespace: boundary-lab
  labels:
    app: boundary-probe
spec:
  serviceAccountName: boundary-viewer
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

**Meaning and limitations:**

- Non-root, NNP, drop ALL, seccomp, and read-only rootfs constrain the runtime.
- `automountServiceAccountToken: false` avoids injecting API credentials into a process that does not need them.
- No host namespaces, no hostPath, no runtime socket.
- Resources help limit resource pressure, though they do not prevent every type of DoS.
- The image tag is used **only for the lab**; production requires a verified digest and supply-chain policy.
- Pod YAML **does not by itself** confirm the node is clean, the runtime is secure, NetworkPolicy is enforced, or signature verification succeeded.
- The SA is declared for the RBAC lab, while the Pod does not mount its token; a RoleBinding does not mean the app Pod uses that credential in this example.

## 14. Lab A — Proving the API Server Boundary with RBAC and Pod Security

**Objective:** observe the difference between “having permission to create/read an object” and “being allowed to run a high-privilege container.” The lab uses an isolated namespace, a low-privilege ServiceAccount, a non-root Pod, and a negative test using **server-side dry-run only**.

**Prerequisites:** a test Kubernetes cluster with Linux nodes, `kubectl`, and the ability to pull BusyBox; the operator has permission to create namespaces, Roles/RoleBindings, ServiceAccounts, and Pods. The impersonation step requires `impersonate` permission; if unavailable, skip that step rather than requesting `cluster-admin` just for a demo.

### Step 1 — Create an Experimental Namespace and Enable Enforcement

```bash
# Only create a new namespace in a lab cluster. If it already exists and is
# managed by someone else, DO NOT modify that namespace's labels.
kubectl create namespace boundary-lab

kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace boundary-lab --show-labels
```

**Expected:** the labels confirm the namespace has `enforce=restricted`. To prove **actual enforcement**, the negative test in Step 5 is still required. If the cluster does not enable PSA or has admission exemptions, the labels may not trigger the expected rejection.

### Step 2 — Create a Restricted ServiceAccount and Role

Save the following manifest as `boundary-rbac.yaml` on the **learner's lab machine**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: boundary-viewer
  namespace: boundary-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pods-reader
  namespace: boundary-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: viewer-pods-reader
  namespace: boundary-lab
subjects:
  - kind: ServiceAccount
    name: boundary-viewer
    namespace: boundary-lab
roleRef:
  kind: Role
  name: pods-reader
  apiGroup: rbac.authorization.k8s.io
```

Apply it:

```bash
kubectl apply -f boundary-rbac.yaml
kubectl -n boundary-lab get serviceaccount,role,rolebinding
```

**Expected:** the Role only grants `get/list pods` in the lab namespace, without `get/list secrets`, `create pods`, or `create pods/exec`. Effective permissions can still be affected by other rolebindings in the cluster; run the lab in an isolated cluster and do not draw conclusions from a single Role YAML alone.

### Step 3 — Check API Permissions Using Conditional Impersonation

Only if the operator already has permission to impersonate the SA for lab purposes:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:boundary-lab:boundary-viewer \
  -n boundary-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:boundary-lab:boundary-viewer \
  -n boundary-lab

kubectl auth can-i create pods \
  --as=system:serviceaccount:boundary-lab:boundary-viewer \
  -n boundary-lab
```

**Expected in a lab cluster without other broad RoleBindings:** `yes`, `no`, `no`. If the command returns `Forbidden: cannot impersonate`, that indicates missing permission on the **tester**, not a `no` result for the SA; do not escalate privileges just to get the output. If effective permissions differ from expectations, inspect all applicable RoleBindings/ClusterRoleBindings and cluster authorizers.

**Note:** `kubectl auth can-i --list --as=...` can be used when permitted, but listed permissions may not fully reflect other authorizers in every cluster; targeted checks remain important.

### Step 4 — Create a Baseline Pod Satisfying Restricted

Save the Pod YAML from **Section 13** into `boundary-probe.yaml` and run:

```bash
kubectl apply --dry-run=server -f boundary-probe.yaml
kubectl apply -f boundary-probe.yaml

kubectl -n boundary-lab wait \
  --for=condition=Ready pod/boundary-probe --timeout=120s

kubectl -n boundary-lab get pod boundary-probe -o wide
```

**Expected:** the Pod is accepted by the API server and runs. No broad cluster role or `SYS_ADMIN` privilege is needed. If image pull fails, distinguish registry/DNS errors from admission or runtime issues.

### Step 5 — Negative Test: Privileged Pod Blocked Before Running

Save `boundary-denied.yaml` on the lab machine:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: boundary-denied
  namespace: boundary-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Ask admission to evaluate it **without creating the dangerous Pod**:

```bash
kubectl apply --dry-run=server -f boundary-denied.yaml
```

**Expected:** the API returns a rejection error for violating Pod Security Restricted, including `privileged: true`. If the command succeeds, investigate PSA, namespace labels, policy versions/exemptions, and admission configurations.

**Lab A conclusion:** RBAC answers “which identity may perform what action on an object via the API”; PSA/admission answers “does the PodSpec satisfy the security policy.” Both are control-plane policies enforced before kubelet/runtime execution.

## 15. Lab B — Cross-Checking API Configuration Against Node Process State

**Objective:** verify runtime enforcement instead of reading YAML alone. Use the `boundary-probe` Pod created in Lab A; no node root shell is required.

### Step 1 — Inspect the PodSpec Admitted by the API

```bash
kubectl -n boundary-lab get pod boundary-probe \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.containers[0].securityContext.capabilities.drop[0]}{"\n"}'
```

**Expected:** shows the node name, ServiceAccount `boundary-viewer`, `false`, `false`, and `ALL`. This is configuration evidence from the **API server**, not yet kernel state.

### Step 2 — Observe the Process via Authorized Exec

```bash
kubectl -n boundary-lab exec boundary-probe -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
'
```

**Expected on a supported Linux runtime:**

- Main process UID/GID is 10001.
- `NoNewPrivs: 1`.
- Capability sets are dropped accordingly; for example, `CapEff` and `CapBnd` are 0 in this Pod.
- The process still runs `sleep` without special kernel privileges.

The `kubectl exec` command itself requires `pods/exec` permission for the **tester**; that permission was not granted to the lab ServiceAccount that only has `get/list pods`. This demonstrates the difference between the operator's permissions and the permissions of the SA assigned to the Pod.

**If values differ:** check the post-admission PodSpec, CRI/kernel, OS, runtime defaults, privileged state, or misconfiguration. Do not try to “fix” it by turning on high privileges.

### Step 3 — Verify Read-Only Root Filesystem

```bash
kubectl -n boundary-lab exec boundary-probe -c app -- sh -ec '
  if (printf "test\n" > /tmp/must-not-write 2>/dev/null); then
    echo "FAIL: unexpected writable root filesystem"; exit 1
  fi
  echo "PASS: root filesystem write denied"
'
```

**Expected:** writing to rootfs fails. Real applications needing writable paths should use functionally scoped volumes rather than indiscriminately disabling `readOnlyRootFilesystem`.

### Step 4 — Check the Assigned Node and Observation Scope

```bash
kubectl -n boundary-lab get pod boundary-probe \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl get nodes -o wide
```

The `get nodes` command may be denied by RBAC for a namespace-only account; this is normal. Do not request cluster-admin just to run a check. Node-level verification permissions belong to infrastructure administration.

### Step 5 — What Has and Has Not Been Proven?

| Check | Evidence | Limitation |
| --- | --- | --- |
| Namespace enforces Restricted | Labels + negative test rejected | Does not prove pre-existing Pods were updated |
| Narrow ServiceAccount permissions | `can-i` or SelfSubjectAccessReview | Does not protect against a root-compromised node |
| Reduced-privilege PodSpec | Read from API server | Does not by itself prove CRI/kernel enforcement |
| UID/CapEff/NoNewPrivs | `/proc/1/status` inside container | Does not prove the kernel has no vulnerabilities |
| Read-only rootfs | Write test denied | Volumes/other mounts may still be writable |
| Assigned node | `spec.nodeName` | Does not verify host hardening/CRI socket |
| Trusted image | **Not proven by this lab** | Requires digest/signature/provenance verification |

**Lab B conclusion:** SecurityContext is a declarative requirement; Linux process state is an execution observation. Both sources of evidence must be cross-checked.

### Step 6 — Clean Up Resources in the Lab Namespace Only

```bash
kubectl -n boundary-lab delete pod boundary-probe \
  --ignore-not-found

kubectl -n boundary-lab delete rolebinding viewer-pods-reader \
  --ignore-not-found

kubectl -n boundary-lab delete role pods-reader \
  --ignore-not-found

kubectl -n boundary-lab delete serviceaccount boundary-viewer \
  --ignore-not-found

# Only delete the namespace if you created it yourself and are sure
# no other resources are using it:
# kubectl delete namespace boundary-lab
```

Do not delete shared namespaces, do not run cleanup commands in production, and do not create real privileged Pods.

## 16. Optional Lab C — Inspecting Kubelet and CRI on an Authorized Admin Node

**Objective:** clarify that a node/CRI layer exists outside the API server’s Pod creation decisions. This lab is **strictly for administrators on an authorized test node**, and is completely read-only. Do not SSH or run CRI tools on production nodes without an approved process.

### 16.1. Questions to Answer

1. Under what account/privileges does kubelet run on the node, and which config does it read?
2. Is the container runtime containerd, CRI-O, or another mechanism?
3. Where is the CRI socket located, what are its ownership/mode, and who has permission to call it?
4. Which seccomp/LSM mechanisms are enabled in the kernel?
5. Is the Kubelet API protected by authentication/authorization/TLS and network ACLs?
6. Is the node hosting Pods of differing trust levels that should be separated into distinct node pools?

### 16.2. Read-Only Commands — Do Not Run Indiscriminately on Production Hosts

With operator access on a **lab node**:

```bash
# Some distributions do not use systemd or use different service names.
sudo systemctl is-active kubelet

# crictl must be configured for the correct CRI endpoint.
sudo crictl info

# Inspect pod sandboxes and containers without modifying state.
sudo crictl pods
sudo crictl ps

# Check socket strictly by file mode/owner metadata.
# Replace <ACTUAL_CRI_SOCKET> with the administrator-confirmed path.
# stat -c '%U:%G %a %n' <ACTUAL_CRI_SOCKET>
```

**Do not paste full `crictl inspect` output, environment variables, mount paths, or runtime config into public tickets:** they may contain Secrets references, registry endpoints, host paths, or infrastructure details.

`crictl` flags and output vary by version/endpoint; do not probe and test-connect to arbitrary Unix sockets. If you lack node permissions, record `NOT_RUN (operator-only)` and continue the lesson — do not attempt privilege escalation.

### 16.3. Conclusion Criteria

You can record the runtime type, kubelet state, sandbox/container list, and socket protection mechanism. **Do not** declare a node secure simply because kubelet is `active`. Operational governance also requires a hardening checklist, patch state, authz config, network ACLs, OS audit, and security agent telemetry.

## 17. Pod Security, Kubelet, and Nodes Under Exploitation: Practical Scenarios

### Scenario A — User Has Permission to Create Pods but Cannot Read Secrets

A developer has `create pods` without `get secrets`. The developer attempts to create a Pod using a broadly privileged ServiceAccount or mounting a Secret they cannot read via the API.

**Analysis:** Pod creation permissions can open indirect access paths to data/identities through the workload, depending on admission, SA bindings, secret names, and cluster policy. Restrict Pod privileges, sensitive SA usage, Secret mounts, and namespace boundaries; do not rely on `get secrets: no` as a complete guarantee.

### Scenario B — A Pod with `privileged: true`

A Pod runs in a namespace with PSA `warn=restricted` but no enforcement; Pod creation can still succeed and the runtime grants broad privileges.

**Analysis:** warnings do not block operations. Enable appropriate enforcement, combine with policy controls on every container, detect drift, and restrict approved exceptions.

### Scenario C — Mounting the Runtime Socket Read-Only

A build job mounts `/var/run/docker.sock:ro` to “only list images.” The operator believes the host is protected because the mount is read-only.

**Analysis:** a Unix socket still allows API calls if the process can connect; remove the mount, use an isolated builder, or use a proxy with separate permission controls. Do not treat a read-only mount as an ACL over HTTP/CRI operations.

### Scenario D — Compromised Node with Minimal Pod RBAC

An attacker gains root on a node hosting multiple workloads. The `reporting` Pod's RBAC only permits `get pods`.

**Analysis:** node-level privileges and access paths are separate from SA RBAC; the attacker can observe or alter files, processes, memory, and runtime state of Pods on that node within host limits. Treat the node as suspected compromised, isolate it, rotate affected secrets, and reprovision the node per runbook. Narrow Pod RBAC cannot rescue a compromised node.

### Scenario E — Static Pod Outside Normal Admission

Someone with write access to node-local static Pod manifests places a dangerous configuration into a file on the host. PSA is enforced on regular namespaces.

**Analysis:** kubelet handles static Pods on the node without requiring a normal API Pod creation request. Protect host files/SSH/root access, audit changes, and restrict who administers nodes.

### Scenario F — NetworkPolicy YAML Applied, Yet Pods Can Still Reach Every Namespace

The cluster CNI does not support or enforce NetworkPolicy; the development team relied on the existence of the policy object.

**Analysis:** required evidence is **negative connectivity tests** and dataplane telemetry. The Kubernetes API merely stores the policy object; it does not turn it into a kernel firewall on its own.

### Scenario G — Admission Verifies Image, Then the Tag Is Retargeted

The system verifies `orders:prod` at time T0, the tag is later pointed to another digest, and kubelet pulls a different image at T1.

**Analysis:** pin verified digests, enforce tag immutability/registry controls, and ensure deployment uses the exact verified artifact. Passing admission cannot compensate for a mutable-tag race condition.

## 18. Checking Kubelet/Nodes and the Role of Other Control-Plane Components

### 18.1. Not Just the API Server

The control plane also includes the scheduler, controller manager, and etcd, plus potentially cloud-controller-manager or operators. Each component has distinct identities/credentials and permissions. Overly broad privileges granted to a controller can produce cluster-wide impact even when the API server and RBAC enforce their configured policies properly.

**Principle:** scope permissions, protect credentials, patch, and audit **every privileged controller/operator**, not only the API server.

### 18.2. Kubelet Serving Certificate vs. Node Client Certificate

- The kubelet **client certificate** is used when kubelet calls the API server under its node identity.
- The kubelet **serving certificate** allows clients to verify the kubelet HTTPS endpoint when TLS serving is used.

Do not confuse the two. When monitoring systems scrape the Kubelet API, validate the serving CA/cert/hostname properly; never work around certificate errors by disabling TLS verification.

### 18.3. Node Isolation and Scheduling

Taints/tolerations, node affinity, RuntimeClass, and node pools can place workloads for operational or trust-tier separation. However:

- A toleration is not proof of a trusted service; a user who can edit a PodSpec can add a toleration unless constrained by admission.
- Sensitive node labels must be protected so a node cannot self-label to attract workloads.
- RuntimeClass can select a different sandbox model as configured in the cluster, but you must verify the actual sandbox running.
- For untrusted multi-tenant workloads, consider dedicated node pools, stronger sandbox runtimes, or VM boundaries per your threat model.

Do not claim a namespace provides “VM-equivalent security isolation.”

## 19. Supply-Chain Controls from Registry to Node

Container supply-chain security spans multiple layers:

| Stage | Mechanism | Connection to Lesson Boundaries |
| --- | --- | --- |
| Source/build | Protected branches, reproducible builds, SLSA provenance | Prevents untrusted-origin images from being released |
| Registry | IAM, immutable tags, retention, TLS, image digest | Kubelet pulls from a controlled source |
| CI/gate | CVE/secret scans, SBOM, signature verification | Adds pre-deployment decision gates |
| Admission | Rejects unapproved digests, enforces Pod securityContext | API server enforces object policies |
| Kubelet/CRI | Pulls exact digest, builds sandbox per PodSpec | Connects control-plane intent to execution |
| Kernel/node | Namespaces/cgroups/seccomp/LSM/host security | Protects actual running processes |
| Runtime monitoring | Syscall telemetry, process/file/network events, audit | Detects drift and post-startup behavior |
| Incident response | Isolate Pod/node, revoke credentials, recover | Responds when a boundary has been breached |

**Do not equate** “the runtime successfully pulled the image” with “the image passed signature/provenance verification.” Some setups integrate verifiers via admission/registry/plugins, but that is a capability that **must be configured and verified**, not a default CRI guarantee.

## 20. Security Observability and Alert-Worthy Signals

| Layer | Evidence | Warning Signs |
| --- | --- | --- |
| API server | Audit logs, auth failures, denied RBAC/admission | Spikes in `create roles/rolebindings`, `impersonate`, or unusual `pods/exec` |
| Admission | PSA violations, webhook deny/errors | Policy bypasses, enforce downgraded to warn, unintended webhook fail-open |
| Kubelet | Node conditions, kubelet logs/metrics, cert expiry | Exposed Kubelet API, auth failures, certificate/rotation errors |
| Runtime | CRI events/containers, sandbox config, image digests | Containers missing from API inventory, anomalous socket access |
| Node OS | Kernel/audit/LSM/seccomp/EDR telemetry | Unfamiliar host processes, kubelet config edits, runtime binary changes |
| Network | CNI policy verdicts, flow logs, mTLS identity | Traffic bypassing default-deny or egress to metadata endpoint |
| Secrets | API access audit, projection/rotation, key inventory | Pods/nodes reading Secrets outside job scope |
| Storage | HostPath/volume mounts, snapshots, encryption status | Mounting host sockets, sensitive data written into logs/host files |

**Never log raw credentials or Secret values** into monitoring systems. Syscall/host sensors often require high privileges; restrict sensor permissions, secure collected telemetry, and do not deploy unvetted privileged agents.

### 20.1. Distinguishing Signals from Conclusions

- Pod status `Running`: runtime reports the process/container running; **does not prove** the image source is trusted.
- Pod Security label `restricted`: indicates policy intent/scope; **does not prove** policy blocked a bad request—a negative test is required.
- `CapEff=0`: the process currently holds no effective capabilities; **does not prove** the kernel is bug-free or that an SA token was not exposed.
- Kubelet service `active`: the agent is running; **does not prove** TLS/authz or node integrity.
- CNI NetworkPolicy object exists: desired policy; **does not prove** dataplane enforcement.

Every conclusion needs at least one test or observation at **its own layer**.

## 21. Response Workflow When Node or Kubelet Compromise Is Suspected

Unlike a single exploited Pod, a **suspected node compromise** can affect all workloads on that node.

1. **Scope:** record node name/UID, assigned Pods, image digests, timestamps, and security events; preserve evidence per policy.
2. **Stop scheduling new workloads:** consider `cordon` on the node per runbook, coordinating capacity/SLOs with operations.
3. **Isolate per threat model:** restrict network, management access, runtime sockets, and suspected exposed login paths. Do not indiscriminately drain before preserving required evidence.
4. **Investigate:** inspect node OS/kubelet/runtime logs, processes, host mounts, certificates, kubelet API access, and anomalous events.
5. **Contain blast radius:** revoke/rotate node credentials, ServiceAccount tokens/Secrets, and keys readable by Pods on the node, according to revocability and impact scope.
6. **Recover with a clean node:** prefer rebuilding/reprovisioning from a verified standard image rather than deleting one unfamiliar process and declaring the node safe.
7. **Re-verify:** confirm rescheduled workloads, image digests, network policies, certificate trust, admission, and runtime security contexts.
8. **Post-incident follow-up:** reduce hostPath/privileged usage, separate node pools, improve detection, testing, and least-privilege controls.

Actions like cordon/drain, credential rotation, or node deletion impact availability; they must be performed by authorized operators in appropriate environments, not practiced like a lab on production clusters.

## 22. Baseline Checklist for Protecting the Four Boundaries

### API Server and Control Plane

- [ ] API server reachable only via approved channels with verified TLS certificates.
- [ ] Authentication and RBAC/authorizers governed; `impersonate`/`bind`/`escalate` restricted.
- [ ] ServiceAccounts have least privilege; Pods not needing the API disable SA token automount.
- [ ] Pod Security Admission set to appropriate enforce level, not solely warn/audit.
- [ ] Admission verifier checks image digest/signature/provenance and PodSpec per product policy.
- [ ] Webhook fail-open/fail-closed behavior is an audited decision, never silently dropping production policy.
- [ ] API audit enabled, logs protected, and Secret contents excluded.
- [ ] Etcd/Secret encryption at rest, backups, and KMS/key rotation have clear owners.

### Kubelet and Node Identity

- [ ] TLS bootstrap/rotation, node identity, and CSR approval are controlled.
- [ ] Node authorizer and NodeRestriction verified enabled per cluster configuration.
- [ ] Kubelet HTTPS endpoint has authn/authz and network ACLs; dangerous anonymous/read-only APIs disabled.
- [ ] Kubelet certs, client credentials, and host management endpoints are never exposed to workloads.
- [ ] Static Pod manifests on nodes are protected, change-audited, and host access restricted.
- [ ] Node Ready/NotReady, kubelet errors, cert expiration, and access anomalies are monitored.

### Runtime and Container Process

- [ ] CRI/runtime is supported, patched, and has appropriate socket permissions.
- [ ] Docker/containerd/CRI-O sockets are never mounted into untrusted Pods/CI jobs.
- [ ] App containers run non-root with `allowPrivilegeEscalation: false` and `capabilities.drop: ["ALL"]`.
- [ ] Seccomp profiles and AppArmor/SELinux are configured and tested on real nodes.
- [ ] Root filesystem is read-only where compatible; only required writable paths are mounted.
- [ ] No privileged/hostPID/hostNetwork/hostPath outside approved exceptions.
- [ ] Images are pinned to verified digests; registry credentials/permissions are minimal.
- [ ] Runtime monitoring collects appropriate process/file/network events with a response plan.

### Node, Network, and Operations

- [ ] Node OS/kernel/kubelet/CRI are patched, hardened, and configuration-monitored.
- [ ] Node pools are separated by trust tier; labels/taints/tolerations do not allow self-selection onto sensitive hosts.
- [ ] NetworkPolicy is enforced by the CNI and tested from unauthorized workloads.
- [ ] Service-to-service traffic uses TLS/mTLS and authorization when required by the threat model.
- [ ] Nodes/Pods have requests/limits/quotas and monitoring for DoS, OOM, and disk pressure.
- [ ] Host files, kubelet dirs, backups, volume mounts, and credential stores have restricted access.
- [ ] Runbooks for node compromise, workload credential leak, and credential rotation are tested in labs.
- [ ] Policies cover Pods created by controllers/operators, init/sidecar containers, and ephemeral containers.

## 23. Short Scenario Self-Assessment

1. A user has `create pods` permission but not `get secrets`. Is it certain they cannot access any Secret in the namespace?
2. Why does Pod Security Admission not directly protect static Pods read by kubelet from local manifests?
3. What is the purpose of kubelet and the API server using separate credentials/identities?
4. Does CRI automatically verify all image signatures and SBOMs?
5. If a Pod has `runAsNonRoot` yet mounts the runtime socket, which boundary remains at risk of being broken?
6. Does having a NetworkPolicy YAML in a namespace mean network isolation is active?
7. Why might `kubectl auth can-i get secrets --as=...` return `Forbidden: cannot impersonate`, and how should that result be interpreted?
8. When the API server goes down, will a running Pod definitely stop immediately?
9. If a process shows `CapEff=0`, does that prove the node/kubelet is secure?
10. Why is a node compromise more severe than a single isolated RBAC flaw on one Pod?
11. When policy changes from `warn` to `enforce`, are previously running Pods automatically modified to comply?
12. Which three evidence sources must be combined to confirm a reduced-privilege Pod: declared YAML, post-admission API state, or Linux process state?

**Suggested answers:** (1) No, because creating a Pod can open indirect paths depending on policy; (2) they are managed by node-local kubelet outside normal API requests; (3) separating operator permissions from node permissions; (4) not by default; (5) Pod ↔ runtime/node; (6) no, the CNI must enforce it; (7) the tester lacks impersonate permission—it is not the SA's RBAC decision; (8) not necessarily; (9) no; (10) the node has broad access over Pods running on it; (11) not by default; (12) all three must be cross-checked, especially runtime process state.

## 24. Official References for Operations

Useful official sources when checking your running Kubernetes version:

- [Kubernetes: Components](https://kubernetes.io/docs/concepts/overview/components/) — control plane and node component architecture.
- [Kubernetes: Controlling Access to the Kubernetes API](https://kubernetes.io/docs/concepts/security/controlling-access/) — authentication, authorization, and admission.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, ClusterRole, and bindings.
- [Kubernetes: Using Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/) — node permission model.
- [Kubernetes: NodeRestriction Admission Plugin](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction) — restricting kubelet identity.
- [Kubernetes: Kubelet Authentication/Authorization](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/) — Kubelet API controls.
- [Kubernetes: Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — kubelet ↔ CRI communication.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) and [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Baseline/Restricted and enforce/warn/audit labels.
- [Kubernetes: Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID, capabilities, seccomp, and NNP.
- [Kubernetes: Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/) — kubelet management of static Pods.
- [Kubernetes: Encrypt Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — encrypting Secrets/objects in storage.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — enforcement depends on CNI.

Also refer to CRI/containerd/CRI-O, Linux kernel, and node hardening documentation **matching your exact running infrastructure version**. Do not use a single lab example as proof that every distribution shares the same default configuration.

## 25. Key Takeaways

**The API server guards entry to the Kubernetes API; kubelet is the privileged agent executing Pods on the node; CRI/container runtime turns PodSpecs into containers; the node and kernel enforce real isolation.** RBAC, admission, ServiceAccounts, image verification, Linux securityContext, CNI/network policies, and node hardening are **complementary boundaries, not interchangeable ones**. A baseline-compliant application requires correct declarative configuration, enforced policies, matching runtime state, and a trustworthy host/node. When a boundary is breached—especially a runtime socket or node root—expand the investigation to every Pod and credential reachable by that component rather than looking solely at prior API/RBAC checks.
