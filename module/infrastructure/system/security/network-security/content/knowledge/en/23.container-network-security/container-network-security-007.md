# Protecting the Docker Socket and Control Plane in Container Networking

An enterprise runs its applications in containers and deploys an infrastructure observability tool by mounting `/var/run/docker.sock` into a monitoring container. The tool only needs to read the container list, yet shortly afterward a vulnerability in the monitoring dashboard allows an outsider to control the process inside. Can that attacker affect other containers, the Docker host, or even the orchestration system? The answer depends on **the privileges the socket actually grants to the process**, not solely on whether the container runs as a non-root user or whether the mount is marked `:ro`.

The Docker socket and container management interfaces form the **control plane**. They allow creating, deleting, modifying, and inspecting resources running containers; consequently, their potential impact is far greater than that of an ordinary application HTTP port. Protecting them requires combining **host permissions, connection surface restrictions, administrative authentication, workload controls, auditing, and incident response**.

This lesson belongs to the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module. Its concepts connect to network segmentation, firewalls, TLS, VPN/ZTNA, NAC, threat modeling, IDS/IPS, cloud IAM, DNS, east–west flow control, and building secure network architectures.

**Core principle:** anyone who can issue commands to a container daemon or orchestrator can usually exert deep impact on workloads and the host. **Never treat the Docker socket as "a log file to read"**, nor treat hiding the API server from the Internet as sufficient protection for the control plane.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain the control path from **Docker CLI → Docker Engine API → daemon → container/runtime**, and distinguish it from the application data plane.
2. Analyze why access to `/var/run/docker.sock` or membership in the `docker` group on a rootful Linux Docker Engine installation is typically **equivalent to very powerful host administrative privilege**.
3. Distinguish among **Unix socket, remote TCP API, TLS/mTLS, SSH context, rootless daemon, and user namespace remapping**; and understand the limitations of each measure.
4. Identify the risks of mounting the Docker socket into containers, CI/CD tools, dashboards, or a Docker socket proxy.
5. Explain the components **Kubernetes API server, etcd, admission, RBAC, controller, scheduler, kubelet, and CRI runtime socket**; and avoid conflating them with the Docker socket.
6. Design network and permission boundaries for a Docker host / Kubernetes control plane, and protect certificates, service accounts, secrets, and logs.
7. Perform configuration checks using **read-only** commands, build a defensive testing matrix, and establish a rollout process with rollback.

## 2. Distinguishing the Data Plane from the Control Plane

The **data plane** carries application requests/responses and traffic between workloads. The **control plane** receives management decisions, scheduling, state updates, configuration distribution, and resource orchestration.

| Component | Example Responsibilities | Impact if Abused |
|---|---|---|
| Application/container data plane | APIs, database clients, message brokers, internal traffic | Data exposure or abuse of application permissions |
| Docker Engine API / daemon | Create/run/stop containers, manage volumes, networks, images | Can affect multiple containers, data, and the host |
| Container runtime / CRI | Manage container/pod lifecycle per orchestrator requests | Can alter or access workloads on the node |
| Kubernetes API server | Receive/process API object changes, authenticate and authorize | Can modify workloads, secrets, RBAC, and the entire cluster depending on permissions |
| Controller manager / scheduler | Reconcile desired state, schedule workloads | Incorrect orchestration decisions and resource allocation |
| Kubelet on worker node | Manage local pods/node via API server/runtime | Can affect workloads on the node |
| etcd | Store cluster state and sensitive data | Disclosure or tampering with cluster control state |
| CI/CD, GitOps controller | Automatically deploy, update images/manifests | Deployment privileges can spread broadly without least privilege |

### 2.1. Docker Engine and Kubernetes Do Not Share the Same Control Plane

A Docker host has the **Docker daemon** and Docker Engine API. Kubernetes has the **Kubernetes API server and its own control components**; kubelet typically communicates with the runtime through the **Container Runtime Interface (CRI)**. Many modern clusters use `containerd` or `CRI-O` instead of Docker Engine directly.

Do not assume that "a node runs containers" means `/var/run/docker.sock` is always present, or that "blocking the Docker socket" protects all of Kubernetes. If the runtime is containerd, a socket such as `/run/containerd/containerd.sock` is also a privileged interface that must be governed according to the threat model and runtime mechanisms.

### 2.2. Control Boundary Diagram

~~~mermaid
flowchart TD
    subgraph CLIENT["Boundary 1: Identity / management access"]
      OP["Operator / automation"]
      CICD["CI/CD / GitOps"]
    end
    subgraph DOCKER["Standalone Docker host"]
      API["Docker Engine API: Unix socket or remote endpoint"]
      DAEMON["Docker daemon"]
      CONT["Containers / volumes / networks"]
    end
    subgraph K8S["Kubernetes cluster"]
      KAPI["Kubernetes API server"]
      ADMISSION["AuthN, AuthZ, admission"]
      STORE[("etcd")]
      CTRL["Controllers / scheduler"]
      KUBELET["Kubelet on node"]
      CRI["CRI runtime: containerd / CRI-O"]
      POD["Pods / network / volumes"]
    end
    OP --> API
    API --> DAEMON --> CONT
    OP --> KAPI
    CICD --> KAPI
    KAPI --> ADMISSION
    KAPI --> STORE
    KAPI --> CTRL
    KAPI --> KUBELET --> CRI --> POD
~~~

This diagram is a **logical model** and does not depict the exact protocols and internal flows of every product. In particular, Kubernetes does not need a Docker daemon on a node when CRI uses another runtime.

## 3. What Is the Docker Socket and Why Is It Sensitive?

On many rootful Linux Docker Engine installations, the Docker daemon listens on the Unix domain socket `/var/run/docker.sock`. The Docker CLI uses that socket to send **Docker Engine API** requests; the daemon then executes operations with the privileges it holds.

~~~text
Docker CLI / SDK / automation
        |
        |  HTTP API over Unix domain socket
        v
/var/run/docker.sock
        |
        v
Docker daemon (dockerd)
        |
        +-- Manage containers
        +-- Manage volumes / bind mounts
        +-- Manage images and networks
        +-- Interact with host/runtime
~~~

The socket does not merely return status lists. The API also includes **mutating** operations such as creating containers with sensitive configurations, mounting host paths, managing volumes/networks, and controlling workload lifecycles. When the daemon runs with strong host privileges, anyone controlling the API may gain capabilities beyond the scope of an ordinary application container.

### 3.1. Why Is the `docker` Group Considered High Privilege?

On rootful Linux Docker Engine, socket permissions are usually assigned to `root` and the `docker` group (or a configured group). Anyone permitted to connect to the socket can ask the daemon to perform many administrative actions.

**Consequence:** under common rootful configurations, **adding a user to the `docker` group is nearly equivalent to granting root privileges from a host-control standpoint**. Running Docker CLI commands from a non-root user account **does not** make daemon operations safe.

Do not:

- Automatically add every developer, CI agent, or service account to the `docker` group.
- Set socket permissions to `0666` as a quick fix for `permission denied` errors.
- Place the socket in a shared folder accessible to multiple untrusted applications.
- Use socket access as evidence that "only read-only Docker monitoring was granted."

### 3.2. A Unix Socket Is Not a Public API, Yet It Remains an Entry Point

A Unix socket does not inherently have an IP address for clients on the Internet to call directly. However:

- A container with a **bind-mounted socket** can send API requests to the daemon.
- A compromised local process can use the socket if OS permissions/ACLs allow it.
- A TCP proxy or gateway service placed in front of the socket can **turn local administrative capability into network-accessible control**.
- Filesystem permissions, mount namespaces, SELinux/AppArmor/LSM, and host hardening can affect access; actual effectiveness must be verified.

**Whether the socket is mounted into a container** usually matters more than "what path" the socket resides at.

## 4. Misconception: Mounting the Docker Socket with `:ro` Is Enough

Example of an **insecure** configuration:

~~~yaml
# ANTI-PATTERN — READ ONLY, DO NOT DEPLOY.
services:
  dashboard:
    image: registry.example.test/monitoring/dashboard:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

**Reason:** the `:ro` suffix mainly governs how the filesystem mount behaves inside the container. The socket is an **IPC endpoint**; if the process is still allowed to open a connection and send Docker Engine API requests, it can invoke **write/mutating** operations through the API. It **does not turn the daemon into a read-only API**.

Therefore, claiming "the dashboard only needs to read, so we mounted the Docker socket `:ro`" is a common misconception about security boundaries.

### 4.1. When a Container Is Compromised, How Large Can the Blast Radius Be?

~~~mermaid
flowchart TD
    A["Dashboard / agent has a vulnerability"] --> B["Attacker controls process inside container"]
    B --> C{"Can container see Docker socket and connect?"}
    C -->|"No"| D["Blast radius still depends on workload, network, and volume permissions"]
    C -->|"Yes"| E["Can instruct Docker daemon to run API-permitted operations"]
    E --> F["Risk of impacting other containers, volumes, networks, and the host"]
    F --> G["Impact to data, credentials, and service availability"]
~~~

This is a **conceptual risk chain**, not an exploitation guide. It illustrates how a component with administrative API privileges can escalate an application bug into an **infrastructure incident**.

### 4.2. Is It True That "Only Root Inside the Container Is Dangerous"?

No. A non-root process inside a container **can still** access the socket if OS permissions, group IDs/ACLs, or mount mechanisms allow it. The Docker daemon's privileges can differ drastically from the calling process's UID.

Setting `USER non-root` helps harden a workload, but it **does not replace** cutting off access to the Docker Engine API.

## 5. Managing a Local Docker Daemon: Foundational Principles

| Measure | What It Mitigates | Limitations |
|---|---|---|
| Do not mount Docker socket into applications | Cuts daemon access path from workloads | Applications may still have other privileged channels |
| Restrict root and the group allowed to use the socket | Reduces principals permitted to control Docker | Allowed group still holds extensive privileges |
| Host hardening, SSH, OS patches | Reduces direct host compromise paths | Does not replace Engine API controls |
| Rootless Docker where appropriate | Reduces system privileges of daemon and runtime under a dedicated user | Compromising that user still causes major impact; has feature limitations |
| User namespace remapping | Maps container UID/GID to different host UID/GID | Does not eliminate strong privileges of a rootful daemon or socket |
| Avoid `--privileged` / host namespaces unless needed | Narrows container capabilities | A full-privilege socket remains a separate issue |
| SELinux/AppArmor/seccomp/capabilities | Reduces workload privileges in many scenarios | Does not guarantee blocking authorized Docker API management calls |
| Host firewall / management segmentation | Reduces network reachability to remote daemon | Does not protect a local socket if mounted |

### 5.1. Rootful, Rootless, and User Namespace Remapping

**Rootful Docker Engine**: the daemon usually holds high system privileges, so its API must be treated as a host administration interface.

**Rootless mode**: the daemon and container runtime run under an unprivileged user account using supporting namespace mechanisms. It can reduce **impact on host root**, yet it does not make a rootless socket safe for untrusted applications. Anyone controlling the rootless daemon can still affect containers, images, volumes, and data owned by that account.

**`userns-remap`**: maps users inside containers to different UIDs/GIDs on the host. It mitigates certain container-to-host risks, but **differs from a rootless daemon**: the Docker daemon itself can still be rootful.

During assessment, determine which mode is **actually** enabled, along with exceptions, volume permissions, network driver support, and application compatibility risks.

### 5.2. Docker Desktop Differs from Linux Server Docker Engine

On macOS/Windows, Docker Desktop typically uses a VM/dedicated integration layer to provide Docker Engine and connect to the host. Socket paths and blast radius can differ from native Linux Docker Engine.

Do not mechanically apply the Linux `/var/run/docker.sock` model to every platform, while still treating **Engine API control** as a high privilege in each environment.

## 6. Remote Docker API: Protecting the Management Channel

Docker Engine can be configured to listen over the network rather than only on a Unix socket. TCP ports **2375/2376** appear frequently in documentation and deployments (2375 is commonly associated with non-TLS endpoints, 2376 with TLS), yet **a port number alone does not prove encryption or authentication**.

### 6.1. Risks of an Unauthenticated TCP API

If the Docker Engine API listens on a network address without proper authentication/authorization, any principal with reachability can control the daemon within the API's scope. This is a **critical risk**, even if the port is open only inside a VPC/VPN; a compromised internal workload can still reach it.

Do not:

- Expose the Docker Engine API on `0.0.0.0` or the Internet like an ordinary management endpoint.
- Treat "being behind a VPN" as a substitute for Engine API authentication.
- Enable unencrypted remote TCP just to make dashboards or CI/CD easier to connect.
- Embed certificate private keys, bearer tokens, or access credentials in URLs, container images, or logs.

### 6.2. SSH Context or TLS/mTLS

Remote management options can include:

- **Docker context over SSH**, leveraging SSH authentication, host key management, user administration, and host-level access restrictions.
- **Docker daemon over TLS with client certificate authentication** when properly configured, along with server certificate verification, CA/certificate lifecycle management, and firewalls.
- **Management gateway/bastion** with MFA, session approval, audit logging, and restricted network paths.

However, **peer verification via TLS/mTLS does not automatically provide fine-grained RBAC per Docker Engine API action**. If every valid client certificate can invoke the entire API, mTLS only identifies who holds broad power; you still need few principals, endpoint controls, and clear ownership.

### 6.3. Trust Boundary for Remote Management

~~~mermaid
flowchart LR
    DEV["Authorized operator"] -->|"MFA / device compliance"| BASTION["Bastion / management zone"]
    BASTION -->|"Managed SSH or mTLS"| DAEMON["Docker Engine API"]
    DAEMON --> WORK["Containers / volumes / networks"]
    APP["Public/guest application"] -.->|"DENY to Engine API"| DAEMON
    AUDIT["Identity + host audit"] -.-> BASTION
    AUDIT -.-> DAEMON
~~~

The goal is to **reduce paths to the daemon**, identify real principals, avoid exposed ports, and retain evidence of administrative actions. If a proxy is placed in front of the socket, the proxy itself becomes a sensitive component that must be independently hardened and audited.

## 7. Docker Socket Proxy and What "Read-Only" Really Means

Some systems deploy a **Docker socket proxy** so an agent calls an allowed subset of APIs rather than accessing the entire daemon. This approach **can reduce privilege** if carefully designed, but it must never be judged by product name or a checkbox.

Things to verify:

1. Does the proxy enforce a specific **endpoint + HTTP method allowlist**, or only naive prefix blocking?
2. Are GET-only endpoints genuinely **non-state-changing** and free of sensitive data exposure in your deployment context?
3. Does the proxy parse URL/method, encoding, and HTTP semantics consistently? Is there any bypass path directly to the underlying socket?
4. Can the agent/proxy view **container environment variables, commands, mount paths, network topology, logs, or image metadata** containing sensitive details?
5. Is the proxy placed in a dedicated network policy, authenticated, audited, and updated as a critical component?
6. Are there **revocation and deny-by-default** controls when the proxy or backend fails?

**A read-only API does not mean non-sensitive**: metadata about hosts, containers, environment variables, image registries, mount paths, or application logs can expose secrets or network architecture. If part of that data is confidential, you must restrict **what can be read**, not merely block POST/DELETE.

### 7.1. Alternatives to Mounting the Socket into Workloads

- Use a **managed telemetry exporter/agent** that collects only the required metrics and writes to a low-privilege observability API or metrics sink.
- Use **operator-controlled host-level monitoring** instead of passing the Docker API socket into a public dashboard.
- Use an orchestration API with **real RBAC and auditing**, rather than creating an unauthenticated Docker API proxy.
- Use build systems separated from production hosts/daemons, with short-lived credentials and network restrictions.
- Whenever a socket is strictly unavoidable, document the exception decision, owner, threat model, blast radius, hardening, and deprecation plan.

Do not require every application to know Docker daemon internals just to monitor other containers when metrics can come from a supported observability layer.

## 8. CI/CD, Docker-in-Docker, and Build Containers

Pipelines may need to build/push images, yet they **do not necessarily need the socket of a production Docker daemon**.

| Model | Common Risks | Risk Mitigation |
|---|---|---|
| CI agent mounting host Docker socket | Pipeline can control the host daemon | Separate build runners, avoid production daemons, restrict allowed repos/jobs |
| Docker-in-Docker (DinD) | May require broad privileges/network/volumes depending on setup | Evaluate rootless/isolated runners, short lifecycle, quotas, and network controls |
| Remote builder | Clients send builds to another builder | mTLS/SSH, identity, network policy, registry controls |
| Daemonless/rootless build tooling | Reduces reliance on rootful Docker socket in some environments | Still must protect runner filesystem, registry credentials, and supply chain |
| Shared multi-tenant runner | Jobs from multiple teams share the same host/daemon | Hard isolation, forbid shared tenant socket access, ephemeral runners |

**Build scripts from untrusted repositories** can execute with the CI agent's privileges. If the agent has access to the host Docker daemon, "merely building an image" can become control over many workloads. Always review **pull requests from forks, token scopes, secret injection, shared caches/volumes, and registry pushes**.

An image release pipeline should not automatically hold `cluster-admin` or permission to create privileged Pods if its job is only to push images and submit approved deployment requests.

## 9. Kubernetes Control Plane: What Else Exists Beyond the Docker Socket?

In Kubernetes, the central component is **kube-apiserver**. API requests typically pass through:

1. **Authentication:** who is the principal (client cert, token, OIDC, or other mechanism)?
2. **Authorization:** does the principal have permission for that verb/resource/namespace (e.g., RBAC, webhook, node authorization per configuration)?
3. **Admission:** validating/mutating policies applied after authorization along the appropriate API flow.
4. **Persistence:** desired state is stored in etcd, and controllers/nodes carry it out per Kubernetes architecture.

~~~mermaid
sequenceDiagram
    participant O as Operator / workload client
    participant API as kube-apiserver
    participant AU as Authentication / Authorization
    participant AD as Admission controls
    participant DB as etcd
    participant NODE as Kubelet / runtime
    O->>API: Kubernetes API request
    API->>AU: Authenticate and authorize
    AU-->>API: Allow or Deny
    opt Request allowed and admission applies
        API->>AD: Mutating/validating admission per rules
        AD-->>API: Allowed/Denied/modified object
    end
    API->>DB: Store/read state per operation
    DB-->>API: Result
    API-->>O: API response
    Note over NODE: Controllers and kubelet observe desired state and reconcile later
~~~

This diagram is simplified; not every request invokes admission webhooks, and reconciliation is not a direct client-to-node RPC. **Kubernetes RBAC only governs actions through the API server**; it does not by itself block someone with direct access to a host or runtime socket.

### 9.1. The Kubernetes API Server Is a Privileged Endpoint

- Restrict network reachability to the API server to administrative environments (private endpoints, authorized networks, VPN/ZTNA, or appropriate firewalls).
- Authenticate client identity and use MFA/conditional access via IdP/bastion where architecture supports it.
- Avoid sharing a single admin account/credential across all automation.
- Maintain an audit policy, store access/policy logs securely, and monitor sensitive operations.
- Manage certificates, OIDC/JWKS, encryption, and rotation for control components.
- Separate **operator management** paths from **workload-to-API** paths per the threat model; never give a public web container access to an admin endpoint.

An API server reachable only inside a VPC can still be abused from an internal pod/VM holding a valid stolen credential. **A private control-plane endpoint is a network boundary layer, not a replacement for authentication/authorization**.

## 10. RBAC: A Small Permission Can Carry Large Impact

RBAC binds **subjects** (users, groups, ServiceAccounts) to **Roles/ClusterRoles** and **verbs** on resources. Namespace scoping is important, yet it does not guarantee low privilege if the resource/verb enables escalation.

| Permission / Case | Impact to Assess | Risk Mitigation |
|---|---|---|
| `get/list/watch secrets` | Can read sensitive authentication material | Grant only to required components, scope to namespace |
| `create/update pods` | Can run workloads in namespace, using allowed SA and capabilities | Pod Security Admission/policy, SA controls, quotas, and RBAC |
| `pods/exec` and `pods/attach` | Can interact with running container sessions | Grant very narrowly, audit sessions and require approval |
| `create serviceaccounts/token` | Can request tokens for service accounts within permission scope | Treat as sensitive privilege, review TokenRequest usage |
| `bind`, `escalate`, or edit RBAC | Can escalate privileges if uncontrolled | Restrict permissions and audit role bindings |
| `impersonate` | Can perform actions under another identity if granted | Restrict to trusted automation and audit closely |
| Edit admission webhooks/policies | Can weaken workload creation controls | Very narrow control-plane permission, two-person review |
| `cluster-admin` | Extremely broad cluster-wide privileges | Never grant by default to developers or CI |

A principal allowed to **create Pods** in a namespace containing a high-privilege ServiceAccount, or allowed to create Pods with host access in a cluster lacking proper admission controls, can indirectly expand operational reach. **RBAC must be evaluated alongside Pod Security Admission, ServiceAccount permissions, and runtime conditions**, not merely by Role name.

### 10.1. Namespaces Are Not Complete Security Boundaries by Themselves

Namespaces help group resources and apply RBAC, quotas, and policies; however:

- A broad `ClusterRoleBinding` can cross namespace boundaries.
- Host-level containers, volumes, or sockets can bypass isolation if policies allow them.
- CNI/NetworkPolicy does not by default isolate all traffic between namespaces.
- Cluster-scoped objects still affect multiple namespaces.
- Tenant data still requires **separate application-level authorization**.

In multi-tenant environments with untrusted adversaries, a single cluster with separate namespaces is **not automatically equivalent** to completely isolated clusters or hosts.

## 11. Admission Controls and Pod Security Admission

Kubernetes provides **Pod Security Admission (PSA)** to apply policy levels such as **Privileged, Baseline, and Restricted** at the namespace scope, using **enforce, audit, and warn** modes. Actual protection depends on cluster version, exemptions, and how the organization enables configuration.

Configurations to evaluate when blocking risky workloads:

- `privileged: true` and `allowPrivilegeEscalation`.
- `hostNetwork`, `hostPID`, `hostIPC`, and other host namespaces.
- `hostPath` mounts, especially runtime/socket paths.
- Linux capabilities, seccomp profiles, and running as root.
- Specialized device needs, CSI/storage drivers, DaemonSets, or system workloads requiring managed exemptions.

**Restricted** is often the baseline target for low-privilege workloads, yet it cannot be applied blindly across every system if it would break CNI/CSI, node agents, or legacy apps. Start with **audit/warn**, classify exemptions, then transition to enforce with canary rollouts.

### 11.1. Admission Does Not Replace Host Controls

If an attacker already has access to a Docker/containerd runtime socket **directly on a node**, requests can **bypass kube-apiserver** and therefore **avoid API server RBAC and admission controls**. That is why protecting runtime sockets and node access must be treated as an independent layer.

Conversely, protecting node sockets does not mitigate Kubernetes API permissions such as `create clusterrolebindings`, `update validatingwebhookconfigurations`, or reading secrets.

### 11.2. Admission Webhooks Are Also Control-Plane Dependencies

Mutating/validating admission webhooks must be protected:

- Services/endpoints must be authenticated and served with proper TLS/CA bundles.
- Webhook RBAC and config owners must have least privilege.
- `failurePolicy`, timeouts, and HA must match risk and availability requirements.
- Avoid webhooks that can halt the entire cluster when unavailable, or fail-open configurations on sensitive resources outside policy.
- Monitor deployments modifying webhook configs, selectors, namespaces, and certificates.

Admission policies add defense, yet they are not a guarantee against bypass paths in other components.

## 12. Etcd: The Database of the Control Plane

**etcd** stores Kubernetes cluster state, including configuration and sensitive data. It must never be treated as a key-value store directly reachable by arbitrary nodes or namespaces.

### 12.1. Protecting etcd Network Paths and Identity

- Restrict etcd access strictly to authorized control-plane principals and peers per topology.
- Use **mutual TLS / client certificate authentication** with managed CA/certificates, SAN/peer identity checks, and rotation.
- Restrict access to hosts running etcd and to backup/snapshot paths.
- Avoid exposing etcd ports (commonly 2379 for clients and 2380 for peers depending on setup) to the Internet or general workload networks.
- Monitor membership changes, access errors, latency, and disk pressure.

### 12.2. Encryption at Rest Differs from Transport Encryption

TLS protects client ↔ etcd traffic in transit when properly enabled, yet **it does not encrypt data written to disk**.

Kubernetes can be configured for **encryption at rest** on API resources such as `Secrets` using an encryption provider/KMS according to architecture. Key lifecycle, encryption provider configuration, and key-rotation migration/re-encryption must be managed.

Additionally, etcd backups/snapshots, log files, and storage volumes can hold sensitive data; encrypt them, restrict access, test restores, and govern retention. **Base64 encoding in a Secret manifest is not encryption**.

## 13. Kubelet, Nodes, and the CRI Socket

In Kubernetes, kubelet drives the node runtime toward desired state. The runtime endpoint is typically a Unix socket of **containerd** or **CRI-O**, not necessarily Docker Engine.

| Management Point | Controls Needed | Risks |
|---|---|---|
| Kubelet API | AuthN/AuthZ, allowed source networks, TLS | Reading/manipulating node/pod state within permissions |
| CRI runtime socket | Host-local IPC access, UID/GID/ACL | Controlling containers/pods on the node |
| Host filesystem/volumes | Root, mount points, device access | Reading/writing node data and credentials |
| Node credentials | Node identity, kubelet client certificates/tokens | Impersonation or abuse of node privileges |
| Container images/registry | Signed artifacts, provenance, pull secrets | Supply-chain compromise, credential leaks |
| CNI plugin | Network namespaces, routing, policies | Ineffective network isolation if plugin/policy fails |

### 13.1. Kubelet Authorization and Node Authorizer

Depending on cluster deployment, kubelet exposes a management HTTPS endpoint (commonly on 10250) that must be protected with authentication/authorization and network access controls. Never enable anonymous/unauthorized modes for diagnostic convenience. Legacy read-only interfaces (such as 10255 in older setups) should be **disabled or strictly controlled by policy**, and should not be assumed absent across versions.

Kubernetes **Node authorizer** and **NodeRestriction admission** limit what node identities can do within supported models. They **cannot rescue a node/host whose root account is already compromised**, nor do they replace network segmentation.

### 13.2. Why Must CRI Sockets Be Treated Similarly to the Docker Socket?

A host-local runtime socket can permit powerful node operations if a principal is granted access. Even though the API/protocol and permissions differ from Docker Engine, the core rule remains:

**Do not mount a host runtime socket into a pod merely to "read status" without a threat model, strict privilege limits, and review of alternatives.**

If a system DaemonSet genuinely requires host/runtime access, isolate it in a dedicated namespace/node pool, pin verified images, restrict egress, review privileges, maintain patching, audit actions, and enforce approval workflows.

## 14. Control-Plane Network Security

### 14.1. NetworkPolicy Does Not Automatically Protect All Host/Control-Plane Traffic

Kubernetes `NetworkPolicy` depends on the **CNI / network policy implementation**. It primarily applies to Pod traffic under supported conditions, not as a comprehensive host firewall.

Be especially cautious about:

- Host-network Pods and traffic involving the host/kubelet may behave differently from standard Pod networking.
- The API server/etcd may run outside the pod network or on dedicated host/control-plane nodes.
- Traffic after NAT, service VIPs, egress gateways, and node-local endpoints may require practical testing.
- Default-deny Pod policies can accidentally cut DNS, service discovery, metrics, or controller connectivity.

**Never state "we have Kubernetes NetworkPolicy so the Docker socket/etcd/kubelet is safe."** Those interfaces require appropriate **OS file permissions, host/network firewalls, management subnets, and IAM/certificates**.

### 14.2. Minimum Connectivity Matrix

| Source → Destination | Purpose | Logical Rule |
|---|---|---|
| Operator bastion → kube-apiserver | Authenticated administration | ALLOW exact source/port, audit, and MFA at identity layer |
| Workload requiring Kubernetes API → kube-apiserver | Approved API operations only | Controlled ALLOW; least-privilege RBAC |
| Ordinary app → Docker/CRI socket | No business need | **Do not mount / do not grant access** |
| Public/guest network → Docker remote API / kubelet / etcd | No business need | DENY |
| Kube-apiserver → etcd | Store/read cluster state | ALLOW verified TLS identities and approved paths |
| Control-plane components ↔ kube-apiserver | Reconcile/scheduling | ALLOW per specific deployment |
| Kube-apiserver → kubelet | Node management tasks per architecture | ALLOW verified source, TLS/authZ |
| CI runner → image registry | Scoped artifact push/pull | ALLOW using short-lived identity |
| CI runner → cluster API | Deploy to approved namespace | Narrow ALLOW, never default `cluster-admin` |
| Workload → application/data service | Business traffic | ALLOW by service identity, network policy, and AuthZ |

Port/IP values, flow directions, and components differ across self-managed clusters, managed control planes, and CNI implementations. This matrix expresses **policy requirements**, not copy-paste firewall rules.

### 14.3. Control Plane in Cloud Managed Services

In provider-managed Kubernetes, some control-plane components are operated by the cloud provider; customers cannot access those hosts or etcd directly. Even so, you must still:

1. Select **public/private API endpoints** and authorized source networks per product capabilities.
2. Integrate cloud IAM/OIDC/SSO with Kubernetes RBAC and verify effective bindings.
3. Audit node identity, workload identity, service accounts, admission, and audit logs.
4. Restrict permissions to modify cluster-level networking, logging, and security policies.
5. Account for shared responsibility: the provider secures the infrastructure it manages, while **the customer remains responsible for configurations, identities, and workloads**.

"Managed" does not mean the provider automatically enforces least privilege on every ServiceAccount or blocks privileged Pods.

## 15. Protecting ServiceAccount Tokens and Control-Plane Secrets

### 15.1. Tokens Can Be Keys to the Kubernetes API

A Pod holding a service account token can use it to authenticate to kube-apiserver within that token's scope and RBAC permissions. Token protection requires:

- Assigning a **dedicated ServiceAccount per workload** when API access is needed, instead of sharing one broad account.
- Avoiding automatic API token provisioning for apps that **do not need** the Kubernetes API; set `automountServiceAccountToken: false` where appropriate.
- Preferring **bound/projected, short-lived tokens** issued via supported mechanisms, reviewing audience, expiration, and rotation.
- Never storing admin kubeconfigs, static service-account tokens, or private keys in images, ConfigMaps, or logs.
- Monitoring ServiceAccount/RBAC modifications, Secret reads, TokenRequests, and anomalous API usage.

### 15.2. Reading Secrets Means Reading Sensitive Data

Kubernetes Secrets can contain registry credentials, DB passwords, TLS keys, or tokens. Only workloads/controllers that genuinely require them should have read access. In production:

- Consider managed secret managers / KMS / CSI integrations with workload-identity access control.
- Enable encryption at rest at the API server/etcd per supported configuration.
- Keep Secret values out of pipeline logs, shared `kubectl` output, and Git repositories.
- Maintain rotate/revoke procedures and test workload impact.

**RBAC `get secrets`** can directly compromise services outside Kubernetes. Never dismiss it as a harmless read just because the verb is GET.

## 16. Illustrative Configuration: A Container Without a Socket

The Docker Compose sample below only illustrates the **principle of granting zero daemon privileges** to an internal report-processing job:

~~~yaml
# Illustrative architecture example; requires valid image and input directory.
services:
  report-reader:
    image: registry.example.test/monitoring/report-reader:1.0.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - ./reports:/reports:ro
    networks:
      - isolated-reports

networks:
  isolated-reports:
    internal: true
~~~

**Points to note:**

1. **No** mount of `/var/run/docker.sock` or any runtime socket.
2. Runs as non-root UID/GID with a read-only root filesystem, narrowing the modification surface.
3. Data directory is mounted read-only; the entire host filesystem is not exposed.
4. The `internal` network merely illustrates a workload needing no egress; real deployments must define DNS, metrics sinks, and proxies as required.
5. Hardening flags still **do not replace image vulnerability scanning, supply-chain checks, credential protection, or workload authorization**.

**Do not deploy prototypes without testing application compatibility.** Image names and paths are placeholders; Compose will not automatically generate files or reports.

### 16.1. A Defensive Specification for Socket Monitoring

If an agent genuinely requires host observability:

~~~yaml
# Architectural pseudo-policy, NOT a Docker/Compose schema.
daemonObservability:
  requiredCapabilities:
    - container-health-metrics
    - lifecycle-events-with-redaction
  forbiddenCapabilities:
    - create-or-run-containers
    - exec-into-workloads
    - manage-volumes-or-host-mounts
    - read-container-env-secrets
  accessModel:
    preference: dedicated-observability-agent-with-least-privilege
    directDockerSocketMount: forbidden-by-default
    socketProxyException:
      requiresThreatModel: true
      endpointAndMethodAllowlist: true
      dataRedactionAndAuth: true
      independentSecurityReview: true
  network:
    egress: approved-metrics-collector-only
    managementPlane: isolated
  operations:
    owner: platform-security
    auditAccess: true
    rotateCredentials: true
~~~

**Takeaway:** before granting a socket, ask what **specific data** the agent needs, whether a lower-privilege metrics/logging API can supply it, and who owns the risk if privileges are too broad. No hypothetical YAML magically turns the Docker API read-only.

## 17. Kubernetes Examples: Least-Privilege ServiceAccount and Role

### 17.1. Workload Not Requiring an API Token

~~~yaml
# Example Pod spec; requires valid image and namespace in a lab.
apiVersion: v1
kind: Pod
metadata:
  name: report-viewer
  namespace: observability
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: viewer
      image: registry.example.test/security/report-viewer:1.0.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: reports
          mountPath: /reports
          readOnly: true
  volumes:
    - name: reports
      emptyDir: {}
~~~

**Purpose:** demonstrates omitting Docker/CRI socket mounts, disabling automatic ServiceAccount token mounting, dropping Linux privileges, and protecting the filesystem. Because `emptyDir` is mounted read-only in the container, this sample **contains no report data on its own**; an actual system needs a dedicated data source or sidecar populating the volume.

Pod creation also depends on admission policies, image permissions, quotas, and runtime; this is **not a complete production manifest**. Never claim "Restricted is enabled" solely because a few `securityContext` fields appear in a manifest.

### 17.2. Read-Only Role for One Resource Type When API Access Is Genuinely Needed

~~~yaml
# Example RBAC: read-only access to Deployments in namespace observability.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deployment-inspector
  namespace: observability
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-readonly
  namespace: observability
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-deployment-inspector
  namespace: observability
subjects:
  - kind: ServiceAccount
    name: deployment-inspector
    namespace: observability
roleRef:
  kind: Role
  name: deployment-readonly
  apiGroup: rbac.authorization.k8s.io
~~~

This snippet **does not grant `get secrets`, `create pods`, or `cluster-admin`**. It only illustrates RBAC for a principal reading Deployment metadata within a single namespace. If an actual Pod needs to call the API, configure its ServiceAccount/token via Kubernetes mechanisms **unlike the `automountServiceAccountToken: false` Pod above**; never bake an admin kubeconfig into an image as a shortcut.

Even `get/list/watch deployments` can expose sensitive metadata or operational details. Grant it only when required, and record identity, scope, and expiration.

### 17.3. Pod Security Admission Labels Are Policy, Not Certification

Within a namespace, operators can apply Pod Security Admission `enforce`/`audit`/`warn` levels such as `restricted` when supported and appropriate:

~~~yaml
# Example namespace metadata for REVIEW; DO NOT apply blindly to production.
apiVersion: v1
kind: Namespace
metadata:
  name: observability
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Applying these labels to an existing namespace **can cause new or updated Pods to be rejected** and requires managing exemptions for system agents. Before production rollout, verify policy version, exemptions, and admission configuration, and run `audit`/`warn`/canary stages. Namespace labels do not replace kubelet or host runtime hardening.

## 18. Read-Only Observation: Docker Host

The commands below are strictly for **hosts you administer or are authorized to inspect**. Do not add users to the `docker` group, modify socket permissions, enable TCP APIs, or start new containers during observation.

### 18.1. Inspecting the Unix Socket and Current Permissions

~~~bash
# Check owner/group and mode of the Docker socket if the path exists.
ls -l /var/run/docker.sock
stat -c '%a %U %G %n' /var/run/docker.sock

# Check UID/GID/groups of the current user.
id

# Read-only check of the docker group if configured on the host.
getent group docker
~~~

**Interpretation:** if the socket belongs to the `docker` group and a user can connect to it, treat that as **privileged access**. On rootless Docker, the Unix socket may live elsewhere, such as under `/run/user/<uid>/docker.sock`. If the file does not exist, do not assume "the host runs no containers": it may use containerd/CRI-O, Docker Desktop, or another runtime.

### 18.2. Reading Docker Contexts and Daemon Security Options

~~~bash
# Read-only view of CLI contexts; output may reveal administrative endpoints.
docker context ls
docker context show

# Run only if the account already has authorized daemon access.
docker version
docker info --format '{{json .SecurityOptions}}'

# List visible containers (without printing environment/secrets).
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
~~~

**Do not request root or `docker` group access merely to run these commands** if your account lacks permission. Some daemon details can be sensitive; never post output containing hostnames, internal image repositories, or admin endpoints publicly.

The output of `docker context ls` can indicate whether a remote endpoint uses SSH/TCP/Unix, yet it **does not by itself verify that TLS client certificates are properly enforced, that firewalls block all other ports, or that the daemon has no secondary listening socket**.

### 18.3. Observing Listening TCP Ports

~~~bash
# Observe listening sockets on an authorized host without modifying configuration.
ss -lnt

# If permitted to view process metadata, inspect in more detail.
ss -lntp
~~~

When you spot a Docker/Kubernetes/runtime management port, verify **bind address, firewall rules, routing/VPN, and TLS/authN** against inventory. Port `2376` does not prove TLS is validated properly; port `2375` must never be exposed to the Internet for operational convenience.

## 19. Read-Only Observation: Kubernetes Control Plane

These commands also require an **authorized kubeconfig/context** and may return partial results depending on RBAC.

~~~bash
# Do not switch context; only display which cluster you are targeting.
kubectl config current-context

# Check permissions of the current identity in a namespace.
kubectl auth can-i --list -n observability
kubectl auth can-i get secrets -n observability
kubectl auth can-i create pods -n observability
kubectl auth can-i create clusterrolebindings

# List namespaces and Pod Security Admission labels.
kubectl get namespaces --show-labels

# Read visible role bindings.
kubectl get rolebindings -A
kubectl get clusterrolebindings

# List pods to check ownership; do not dump Secret values.
kubectl get pods -A -o wide
~~~

**Note:** `kubectl auth can-i` only evaluates authorization of the current identity in context; it does not execute the action itself. However, the permission list only reflects **a portion of API-server permissions**, not direct host/CRI socket access, admission policies, or external IAM paths.

Output of `get pods -o wide` can contain node names, pod IPs, namespaces, and infrastructure metadata; **do not share raw output** outside authorized personnel.

### 19.1. Avoid Turning Verification into Risk

You do not need to run `kubectl get secrets -o yaml` or print an admin kubeconfig to check permissions. If the task is to verify whether "a Role can read Secrets," use **`kubectl auth can-i get secrets`**, inspect RBAC bindings, and check audit logs without reading actual Secret data.

Never alter `kubelet` flags, socket permissions, RBAC, or admission rules directly in production just to "test theory." Implementation belongs under separate change management.

## 20. Threat Modeling: 20 Risk Scenarios

| ID | Risk | Challenged Boundary | Controls and Evidence |
|---|---|---|---|
| D01 | **Docker socket mounted into web container** | App → Engine API | Do not mount; inventory volumes; review daemon access |
| D02 | **Socket mount `:ro` misunderstood** | Filesystem mount → IPC API | Verify daemon API permissions; never treat `:ro` as read-only API |
| D03 | **User casually added to `docker` group** | OS user → rootful daemon | Privileged access review, group membership audit |
| D04 | **Docker TCP API exposed without TLS** | Untrusted network → daemon | Firewall, disable endpoint, SSH/mTLS and authN |
| D05 | **TLS client key leaked** | Identity → remote daemon | Rotation/revocation, secret manager, network allowlist |
| D06 | **Socket proxy allowlist overly broad** | Agent → privileged API | Method/resource allowlist, data redaction, security review |
| D07 | **CI runner uses production Docker socket** | Build code → host | Ephemeral isolated builders, never use production daemon |
| D08 | **Over-privileged Kubernetes ServiceAccount** | Pod → API server | Namespace RBAC, token controls, least privilege |
| D09 | **Widespread `get secrets` grants** | API → confidential data | Binding review, secret access audit, KMS |
| D10 | **Pod mounts `hostPath`/runtime socket** | Pod isolation → host | PSA/admission, node isolation, host permissions |
| D11 | **Uncontrolled `privileged`/`hostNetwork` Pod** | Pod → host/control plane | Restricted policies, owner-tracked exceptions |
| D12 | **Public API server without source limits** | Internet → Kubernetes control plane | Authorized networks / private endpoint, strong auth |
| D13 | **Missing Kubelet API authorization** | Network → node | AuthN/AuthZ, TLS, host firewall, patching |
| D14 | **Etcd lacks network isolation/TLS** | Pod/VM → cluster state | Etcd peer/client mTLS, isolated network |
| D15 | **Unprotected Secrets at rest or in backups** | Storage → identity material | Encryption at rest, encrypted backups, retention |
| D16 | **Unintended fail-open admission webhook** | API write → workload policy | FailurePolicy review, availability, regression testing |
| D17 | **Namespace assumed to be a hard tenant boundary** | Tenant A → cluster resources / tenant B | RBAC, PSA, CNI, cluster isolation when required |
| D18 | **NetworkPolicy does not block host services** | Pod network → host runtime/kubelet | Host firewall/ACL, node policy, CNI-specific tests |
| D19 | **Missing audit or secrets leaked in logs** | Incident response → evidence/PII | Structured audit, redaction, access control |
| D20 | **Control-plane policy drift/compromise** | CI/IAM → cluster role/admission | IaC, approvals, immutable audit, alerts, and rollback |

### 20.1. Prioritizing Risks

A rootful host with its socket mounted into an unmonitored Internet-facing app is **high risk** because the privilege level is immense and the boundary sits right at the Internet edge. A private API server granting `cluster-admin` to hundreds of service accounts is also high risk because credentials from any of those workloads can be abused.

**Risk severity cannot be deduced from technology names alone**; assess compromise likelihood, privilege level, asset value, detection capability, blast radius, and recovery path.

## 21. Observational Evidence and Monitoring

| Source | Data to Observe | Limitations |
|---|---|---|
| Docker host / service manager | Daemon listening endpoints, service config changes, process identity | Does not automatically show every API action without auditing |
| Host audit / eBPF / EDR where supported | Unix socket access, process ancestry, file permissions, network egress | Requires collector accuracy testing and privacy policy |
| Docker daemon / API gateway logs | AuthN, request metadata, principal, decision per deployment | Engine API does not include full per-user RBAC/audit by default |
| CI/CD logs | Pipeline identity, branch/source, builder, artifact digest, approvals | Can leak credentials if logging hygiene is poor |
| Kubernetes audit | Principal, verb, resource, namespace, response code, source IP | Audit policy/level affects storage volume and PII |
| API server metrics | AuthN/AuthZ failures, admission denials, latency, errors | Must distinguish user errors from control-plane outages |
| Admission policy logs | Pod Security warnings/audit violations, webhook rejections | Host-level bypasses do not all pass through admission |
| Kubelet / runtime / OS logs | Runtime failures, service restarts, privileged actions | Contains sensitive node and workload data |
| etcd metrics/audit | Health, TLS errors, peer changes, backup events | Does not replace application/control-plane audit |
| Cloud IAM / control-plane audit | Cluster endpoint changes, IAM role bindings, node pool changes | Shared responsibility; distinct from Kubernetes RBAC |
| Network flows | Source/destination/port, allow/deny, traffic to management zones | Does not verify whether an API call was authorized |

### 21.1. Signals Worth Alerting On

- New container or Pod created with a Docker/CRI socket mount, sensitive `hostPath`, or `privileged` mode.
- Principal added to `docker` group, socket permissions altered, or new daemon TCP listener opened.
- Anomalous RoleBindings/ClusterRoleBindings granting broad permissions, `cluster-admin`, or sensitive verbs.
- Spike above baseline in `pods/exec`, Secret reads, impersonation, or ServiceAccount TokenRequests.
- API server/kubelet/etcd reached from networks outside the allowlist.
- Changes to admission webhook failure policies, exemptions, namespace PSA labels, or disabled auditing.
- Loss of node audit/EDR telemetry coinciding with an update to a privileged agent.

Do not assume **every privileged change** is an attack: CNI, CSI, monitoring, or cluster upgrades sometimes require elevated rights. Alerts must correlate **change ticket, principal, image digest, owner, timing, and test results**.

### 21.2. Protecting Audit Data

Kubernetes audit logs can hold identity metadata, API resource names, and—at deeper audit levels—request/response bodies containing sensitive data. Design the audit policy at the appropriate detail level so you **never accidentally write Secret values, tokens, or private keys** into the logging pipeline. Enforce retention, encryption, RBAC, and access auditing on logs.

## 22. Test Matrix for Docker Socket and Control-Plane Protection

Execute only **in environments authorized for testing**; administrative privilege scenarios should be simulated with lab accounts/components, without exploiting live endpoints or running unauthorized host changes.

| ID | Test Case | Expected Result | Evidence |
|---|---|---|---|
| P01 | Operator in authorized group checks Docker host | Can view required daemon info | Host identity and read-only command output |
| N01 | Regular unprivileged user accesses rootful Docker socket | Access denied | OS permissions and access decision |
| N02 | Web container needing no Docker API | No Docker/CRI socket mount or equivalent proxy path | Deployment manifest / volume inventory |
| N03 | Proposal treats `:ro` socket mount as read-only API | Review confirms **insufficient**; rejected | Design review and policy exception record |
| N04 | App/guest network reaches Docker TCP API | Blocked by firewall, not exposed | Network policy / source-specific check |
| P02 | Operator connects via SSH/mTLS management path | AuthN and routing succeed, audited | Host/identity/gateway logs |
| N05 | Invalid TLS peer/client cert | Remote management rejects connection | TLS/auth failure log |
| N06 | CI runner has no production daemon permission | Cannot control production host | Identity/runner isolation evidence |
| P03 | Authorized CI builder pushes artifact | Build/push succeeds in isolated environment | Artifact digest, pipeline logs |
| N07 | ServiceAccount needing no API access | No automatic token mount | Pod spec and runtime verification |
| P04 | ServiceAccount granted Deployment read access | Can only get/list/watch within scope | `kubectl auth can-i` and RoleBinding |
| N08 | ServiceAccount attempts ungranted `get secrets` | Authorization denied | RBAC policy test, API audit |
| N09 | ServiceAccount tries creating out-of-policy privileged Pod | Admission denied in enforced namespace | PSA/admission logs |
| N10 | Pod requests `hostPath` Docker/CRI socket | Blocked per designed security policy | Admission policy and test object |
| N11 | Principal without `cluster-admin` tries binding privilege | Cannot create privileged ClusterRoleBinding | `kubectl auth can-i` and audit |
| P05 | Kubelet/etcd accepts connections only from management/control plane | TLS and allowlist pass per topology | Network/PKI/config audit |
| N12 | Source outside allowlist targets API/kubelet/etcd | Network deny or AuthN/AuthZ deny as designed | Firewall/TLS/API logs |
| P06 | API server/admission components healthy | Valid workload deploys successfully | API response, events, workload health |
| N13 | Admission webhook unavailable in lab | Failure behavior matches design without unexpected bypass | Webhook `failurePolicy` and API logs |
| P07 | Audit pipeline operating | Captures identity/verb/decision without leaking secrets | Sanitized audit sample |
| N14 | Pod in tenant A namespace routes toward tenant B | Application/network authZ denies per policy | CNI firewall + service AuthZ |
| P08 | Canary policy change | Permitted workloads keep running; denied traffic blocked | Admission events, SLO, config diff |
| N15 | Unauthorized control-plane route disabled | No alternate bypass path to host-level sockets | Host firewall/connectivity tests |

**Negative tests require controls.** A timeout against a stopped API server does not prove the firewall blocked it; a Pod failing due to a missing image does not prove Pod Security Admission enforced the restriction.

## 23. Troubleshooting by Trust Boundary

| Symptom | Hypothesis | Safe Inspection |
|---|---|---|
| Docker CLI reports permission denied | User unauthorized for socket, mode/group/ACL | `id`, `stat`, owner/permission review |
| CLI cannot reach daemon | Docker service stopped, wrong context, different socket path | `docker context ls`, service health and host logs |
| Docker API port found exposed | Daemon listening beyond intended scope | `ss -lnt`, firewall, service configuration review |
| Agent needs socket but policy forbids it | Monitoring design depends on overly broad daemon API | Evaluate least-privilege telemetry API / metrics agent |
| CI build passes but deploy fails | Different registry/IAM/namespace RBAC | Pipeline identity, Role/RoleBinding, admission events |
| Pod rejected by Pod Security Admission | `hostPath`, privilege, capabilities, seccomp, or policy version | Admission message, manifest review |
| Pod starts but fails API calls | Token unmounted, RBAC deny, DNS/TLS/network | `kubectl auth can-i`, API error, CNI/route logs |
| Kubelet unreachable | Firewall, cert, authZ, or node/network fault | Control-plane/node logs, approved connectivity checks |
| etcd slow or unhealthy | TLS, quorum, disk, network, or capacity | Etcd/cluster metrics; do not read raw data unauthorized |
| Secret exists yet service returns 403 | RBAC/API access differs from app credential validity | Application identity and permissions |
| NetworkPolicy applied yet host reachable | HostNetwork/CNI/policy coverage mismatch | CNI docs/config and source-specific tests |
| Missing audit events | Audit level/sink, host socket bypass, log pipeline | API/audit/EDR correlation |
| Managed cluster API is public | Private endpoint/authorized networks misconfigured | Cloud control-plane config and network allowlist |

**Never fix `permission denied` with `chmod 666 /var/run/docker.sock` or by adding every developer to the `docker` group.** A permission error may mean a policy is doing its job. Clarify the requirement and pick the least-privilege path.

## 24. Controlled Hardening and Rollout Process

### Step 1 — Inventory Surfaces and Identities

Catalog Docker hosts, rootful/rootless modes, socket paths, TCP listeners, client contexts, CI runners, kube-apiserver, kubelet/CRI sockets, etcd, admission webhooks, namespace/cluster roles, and cloud management endpoints. Assign owners, sensitivity levels, and authorized principals.

### Step 2 — Remove Unnecessary Socket Access

Identify workloads/agents mounting Docker/CRI sockets or holding remote API access. Evaluate each need; replace with low-privilege metrics/logging APIs wherever possible. Never remove a socket from a live system without compatibility testing and a rollback plan.

### Step 3 — Isolate Management Networks

Restrict access from management subnets/bastions to the daemon, kube-apiserver/kubelet/etcd using host/cloud firewalls, proper endpoint policies, TLS/SSH, and IAM. Separate application/guest traffic from container administration. Check IPv6, transit routes, node-private IPs, and VPN paths as well.

### Step 4 — Reduce User, ServiceAccount, and Workload Privileges

Review `docker` group membership, admin SSH, Kubernetes RoleBindings, ServiceAccount tokens, CI secrets, `cluster-admin`, `pods/exec`, and `get secrets`. Enforce least privilege, prefer short-lived identities, and enable auditing. Harden containers with security contexts, dropped capabilities, seccomp, and read-only root filesystems where appropriate.

### Step 5 — Protect APIs, Admission, and etcd

Enable proper authentication/authorization, reduce admin permissions, and audit actions; roll out Pod Security Admission per namespace using warn/audit/enforce stages; protect etcd with mTLS, encryption at rest, and encrypted backups. Manage certificates and keys through explicit lifecycles.

### Step 6 — Canary and Negative Testing

Apply changes first in a lab or a canary node pool/namespace. Run tests covering socket access, remote APIs, ServiceAccount RBAC, admission, kubelet/etcd networking, CI isolation, tokens, and auditing. Verify that system agents such as CNI/CSI/monitoring are not broken.

### Step 7 — Rollout and Monitoring

Version IaC, admission, RBAC, and network policies with tickets and approvals. Monitor denials, Pod scheduling, agent health, rollout errors, API latency, and security alerts. Prepare a rollback path that **does not re-grant excessive privileges**.

### Step 8 — Periodic Review and Incident Readiness

Re-review whenever adding CI runners, monitoring agents, Docker hosts, runtime versions, Kubernetes add-ons, tenant namespaces, or cloud control-plane endpoints. If compromise is suspected, prioritize **host/credential isolation, controlled evidence collection, credential rotation/revocation, and recovery from trusted artifacts**, rather than merely restarting containers.

## 25. Practical Scenario: An Observability Dashboard Triggers an Infrastructure Incident

**Hypothetical scenario:** A company operates three Docker hosts and one Kubernetes cluster. Operations deploys a dashboard inside a Docker container to display container names and statuses. The dashboard sits behind a reverse proxy, and its Compose file mounts `/var/run/docker.sock:/var/run/docker.sock:ro`. Separately, a CI runner is added to the `docker` group on a production host for build convenience. In Kubernetes, a monitoring agent's ServiceAccount holds `get/list secrets` and `create pods` across multiple namespaces.

During an exercise, the security team flags:

| Observation | Question to Ask |
|---|---|
| Dashboard container runs as UID 10001 with `:ro` socket mount | Do these settings restrict allowed **Docker Engine API actions**? |
| Web reverse proxy allows only HTTPS to the dashboard | Does HTTPS terminating in front of the dashboard replace socket authorization? |
| CI runner builds from untrusted PR code | Does the pipeline currently possess privileges on a production host? |
| Kubernetes agent holds `get secrets` across namespaces | What data/accounts could be exposed if the agent is compromised? |
| Namespace already has a default-deny NetworkPolicy | Are the Docker socket and kubelet/CRI covered by that enforcement? |
| Managed cluster API server is VPC-only | Do IAM/RBAC/admission still require independent verification? |

### 25.1. Questions

1. Identify at least **six trust boundaries** across both the Docker and Kubernetes architectures.
2. Why are `:ro` and a non-root UID **insufficient** to conclude the dashboard only has status-viewing privileges?
3. Propose an observability design that **does not grant Docker daemon control** to the dashboard.
4. Propose how to move build jobs off the production host and separate registry vs. deployment permissions.
5. Sketch a least-privilege permission matrix for a Kubernetes agent that needs Deployment status **but not Secrets**.
6. List at least four negative tests covering sockets, RBAC, admission, and networking.
7. Once socket abuse is detected, how should isolation, evidence preservation, rotation, and recovery be prioritized?

### 25.2. Reference Guidance

- **Docker:** Internet/browser → dashboard, dashboard → Unix socket, socket → daemon, daemon → host/containers/volumes, CI code → runner/daemon, operator → SSH/management.
- **Kubernetes:** Pod identity → ServiceAccount token, token → API server authentication, RBAC → admission, API → etcd/controllers, kubelet → CRI runtime, node host → network/data.
- `:ro` does not block state-changing requests over a Unix socket; a non-root UID does not prevent access if the process can open the socket. Replace with an independent metrics agent, managed exporter/metrics service, or narrow authenticated/audited observability endpoint.
- CI runners should use isolated/ephemeral builders; never execute untrusted PR code on a production daemon. Artifact push and cluster deploy permissions must be separate scopes requiring approval.
- A Kubernetes Role reading only `deployments` in the target namespace without `get secrets`, `create pods`, or `cluster-admin`. Pods not needing the API should disable automatic token mounting; those needing it should receive audience- and lifetime-scoped tokens.
- Negative tests: unauthorized user denied socket access; app container lacks runtime socket mount; SA denied Secret reads; privileged Pod rejected by admission; non-allowlisted source blocked from kubelet/etcd.
- Upon compromise, treat the host/cluster as **potentially altered**, isolate management paths, preserve evidence per procedure, rotate credentials/secrets, consider rebuilding from trusted images/hosts/cluster state, and inspect for persistence or rogue automation.

## 26. Checklist for Protecting the Docker Socket and Control Plane

- [ ] Distinguished application data plane, Docker Engine API, Kubernetes API server, and CRI runtime sockets.
- [ ] Understood that a rootful Docker Engine socket typically equates to high host admin privilege; the `docker` group is not a harmless read group.
- [ ] Never use `chmod 666` or unauthenticated remote Docker APIs to resolve permission errors.
- [ ] Do not mount `/var/run/docker.sock` or CRI sockets into apps/agents without an approved need.
- [ ] Understood that a `:ro` socket bind mount **does not make the Engine API read-only**.
- [ ] Evaluated UID/GID/ACL/SELinux/AppArmor permissions, rootless mode, and `userns-remap` based on actual behavior.
- [ ] Remote Docker management uses SSH or mTLS with proper verification and network allowlists; port numbers are never treated as proof of TLS.
- [ ] Any Docker socket proxy is reviewed for API method/path/data exposure and verified free of direct bypass paths.
- [ ] CI builds/pushes run on isolated builders; untrusted code never uses a production daemon.
- [ ] Kubernetes API access enforces least-privilege AuthN/AuthZ/RBAC; automation does not default to `cluster-admin`.
- [ ] ServiceAccounts receive API tokens only when required, preferring audience- and lifetime-bound tokens.
- [ ] Permissions for `get/list/watch secrets`, `pods/exec`, `create pods`, `impersonate`, and `bind/escalate` are reviewed.
- [ ] Pod Security Admission or equivalent admission controls govern `hostPath`, `privileged`, host namespaces, and security contexts.
- [ ] PSA/admission exemptions for system agents have owners, scopes, audits, and review expirations.
- [ ] Kubelet/CRI and etcd have appropriate network isolation, authentication, TLS, and host permissions.
- [ ] Etcd secrets at rest, backups/snapshots, and KMS/PKI keys are protected per policy.
- [ ] `NetworkPolicy` is not treated as a firewall for all `hostNetwork` flows, runtime sockets, or managed control planes.
- [ ] Allow/deny matrices cover operators, workloads, CI, kube-apiserver, kubelet, and etcd.
- [ ] Managed cluster public/private API endpoints and cloud IAM are audited alongside Kubernetes RBAC.
- [ ] Auditing captures Pod creation, RBAC/admission changes, Secret reads, and daemon socket/network modifications.
- [ ] Logs exclude unnecessary credentials, Secret values, private keys, or tokens; retention and log access auditing exist.
- [ ] Positive/negative tests exist for sockets, remote APIs, ServiceAccounts, RBAC, admission, and networking.
- [ ] Canary rollouts, change reviews, rollback paths, and host/cluster compromise recovery procedures are in place.
- [ ] Never declare "non-root container, `:ro` Docker socket, private API server" safe without verifying effective privileges.

**Key takeaway:** **The Docker socket is a control port into the Docker daemon, not merely an observation file**. In Kubernetes, **the API server, etcd, kubelet, and runtime sockets** are distinct privilege boundaries. Effective security requires **minimizing API and socket access at the root, removing unnecessary management paths, verifying identity and RBAC, enforcing admission/node controls, protecting secrets, and auditing end-to-end**. No single control—`:ro`, non-root, `NetworkPolicy`, VPN, or a "private control plane"—can substitute for all the others.
