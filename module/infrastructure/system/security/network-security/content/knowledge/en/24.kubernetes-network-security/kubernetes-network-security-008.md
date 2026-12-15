# Kubelet, API Server, and Administrative Ports in Kubernetes Network Security

In Kubernetes, **`kube-apiserver`** is the administrative gateway that governs cluster state, while **`kubelet`** is the node agent managing Pod lifecycles and communicating with the control plane. These two components do not merely require network connectivity for the cluster to function: they sit on **the cluster's most critical trust boundaries**. If API server or Kubelet endpoints are overly exposed, misconfigured with wrong certificates, permit anonymous access, or grant excessive RBAC permissions, an attacker with reachability can inspect sensitive data, manipulate workloads, or gain control over infrastructure.

This lesson belongs to the **Kubernetes Network Security** chapter of module **SECURITY_NETWORK_SECURITY**, connecting **network segmentation, firewalls/NGFW, VPN/ZTNA, PKI/TLS, NAC, IDS/IPS, DNS protection, traffic telemetry, threat modeling, and cloud infrastructure**. It focuses on **Kubelet, API server, and administrative ports** rather than merely listing port numbers: learners must understand **who initiates each connection, who authenticates whom, who authorizes requests, which firewalls traffic crosses, and how to prove policies actually work**.

Port values cited in this lesson reflect **common defaults** across many upstream/kubeadm distributions; live clusters may change ports, bind addresses, proxy behind load balancers, use managed services, or enforce release-specific restrictions. Never treat a port table as an allow-all firewall template. Examples use hypothetical assets; read-only commands and tests must be run only on clusters you are authorized to administer.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **API server, Kubelet, etcd, scheduler, controller manager, kube-proxy, metrics-server, and CNI** along with each component's scope.
2. Describe the flows **kubectl/CI → API server**, **Kubelet → API server**, **API server → Kubelet**, **API server ↔ etcd**, and flows to metrics/health endpoints.
3. Explain the purpose of common ports **TCP/6443, TCP/10250, TCP/10248, TCP/10255, TCP/2379–2380, TCP/10257, TCP/10259**, and related ports.
4. Identify why API server and Kubelet ports require **TLS, strong authentication, authorization, and source-restricted firewalls**.
5. Distinguish **client certificates, bearer tokens, OIDC identities, ServiceAccount tokens, Node identities, and RBAC**.
6. Explain **Kubelet authentication, webhook authorization, client/server certificate rotation**, and risks of the Kubelet read-only endpoint.
7. Design administrative access policies **from trusted networks**, allowing exact control-plane–node paths while preventing direct Internet exposure.
8. Explain the roles of **Node authorizer, NodeRestriction admission, `pods/exec`, `pods/attach`, `pods/portforward`, `pods/log`, and `nodes/proxy`** in access control.
9. Diagnose **TLS, certificate expiration, DNS, routing, firewall, webhook, RBAC, API availability, and kubelet connectivity** failures.
10. Build **audit logging, positive/negative tests, incident runbooks, and hardening checklists** for safe operations.

## 2. Separating Control Plane and Node Management

Kubernetes orchestrates **desired state** through the control plane. The API server receives requests to create, edit, or view resources; controllers and the scheduler plan reconciliation; kubelets on nodes execute their assigned workloads.

| Component | Primary Responsibility | Security Boundary |
| --- | --- | --- |
| **`kube-apiserver`** | Serves Kubernetes API; handles authn, authz, admission, and state persistence | High-privilege control gateway called by both humans and machines |
| **`kubelet`** | Starts/stops Pods via container runtime, reports node/Pod status, executes Pod operations | Node-level workload management point |
| **`etcd`** | Stores Kubernetes control-plane state | Highly sensitive cluster data; access must be tightly restricted |
| **`kube-controller-manager`** | Runs reconciliation control loops | Authorized to manage resources via the API server |
| **`kube-scheduler`** | Selects appropriate nodes for Pods | Controls workload placement via the API |
| **`kube-proxy` / Service dataplane** | Programs Service forwarding rules per implementation | Distinct from Kubelet API and admin APIs |
| **CNI plugin** | Provisions Pod networking, routing, and optional NetworkPolicy enforcement | Often holds deep host/dataplane privileges |
| **Metrics Server** | Scrapes resource metrics from Kubelets and serves Metrics API | Requires authenticated connections to nodes |

**Not every component running on a control-plane node needs Internet reachability.** Separating **management plane, control-plane internals, and data-plane traffic** is fundamental to firewall design.

### 2.1. What Makes Kubelet and API Server Sensitive?

- The API server can **create/modify Pods, read resources, alter RoleBindings, and grant or verify permissions via Kubernetes authorization**, depending on caller identity.
- Kubelet interacts deeply with **Pods, the container runtime, and node status**, so a misconfigured Kubelet endpoint can compromise the entire node.
- The control plane is generally trusted to **read status/credentials, issue commands to nodes, and administer the cluster**.
- A compromised node can abuse its **node identity** and local credentials; nodes must be restricted to acting only on resources assigned to them.

## 3. Administrative Connectivity Map

```mermaid
flowchart TD
    Admin["Admin / CI / GitOps\nIdentity + kubeconfig"]
    VPN["VPN / ZTNA / Approved Access\nNetwork filtering"]
    LB["API endpoint / Load Balancer\nTLS"]
    API["kube-apiserver\nTCP 6443 (typical)"]
    ETCD["etcd\nTCP 2379 client\nTCP 2380 peers"]
    CM["Controller Manager\nTCP 10257 (typical)"]
    SCH["Scheduler\nTCP 10259 (typical)"]
    K["kubelet on worker node\nTCP 10250 secure API"]
    RT["Container Runtime\nlocal socket"]
    POD["Pods / Workloads"]
    MET["Metrics Server\nscrapes Kubelet"]
    Admin --> VPN --> LB --> API
    API <-->|"Authorized requests"| ETCD
    CM -->|"Kubernetes API"| API
    SCH -->|"Kubernetes API"| API
    K -->|"Node auth + status/events"| API
    API -->|"Authorized operations\nand TLS client identity"| K
    MET -->|"TLS + RBAC"| K
    K --> RT --> POD
```

This is a **logical** diagram. In managed Kubernetes, the API endpoint may be exposed via a hostname on port **443** at the frontend, with control-plane internals hidden behind a provider-managed LB. Scheduler and controller manager may share a node and talk over loopback; Metrics Server may run on worker Pods; container runtimes typically use a local **Unix domain socket** rather than a TCP port.

### 3.1. Three Connection Directions That Must Never Be Confused

1. **Administrator / automation → API server:** administrative actions protected by IdP/kubeconfig, TLS, RBAC, admission, and network policies.
2. **Kubelet → API server:** the node **initiates outbound connections** to the API to register, update node/Pod status, and watch assigned work.
3. **API server → Kubelet:** the control plane calls certain Kubelet endpoints for Pod/node operations; this path must be **source-restricted and protected by TLS/authorization**.

**A working Direction 2 flow does not prove Direction 3 works.** Thus a cluster may receive Pod status updates cleanly while **`kubectl logs`/`exec`** fail because the control plane cannot reach Kubelets properly.

## 4. Kubernetes Ports Requiring Governance

| Component / Service | Common Port | Protocol / Traffic Direction | Recommended Policy |
| --- | --- | --- | --- |
| **Kubernetes API server** | **6443/TCP** (many installs) | Admins, automation, nodes, control-plane components → API | Only approved admin networks and required nodes; TLS/AuthN/AuthZ |
| **Kubelet secure API** | **10250/TCP** | Control plane, metrics collectors, and authorized admin sources → Kubelet | Never open to Internet; authenticated + Webhook AuthZ |
| **Kubelet read-only port** | **10255/TCP** (legacy) | Read-only Kubelet endpoint on older installs | **Disable (`readOnlyPort: 0`)**; never treat as a safe admin endpoint |
| **Kubelet healthz** | **10248/TCP** (typically loopback if enabled) | Local node health check | Bind to loopback or trusted monitoring scope; never public |
| **etcd client endpoint** | **2379/TCP** | API server or approved clients → etcd | Network-segmented, mTLS, no Internet |
| **etcd peer endpoint** | **2380/TCP** | etcd members ↔ etcd peers | Peers only, mTLS, and network isolation |
| **Controller Manager secure endpoint** | **10257/TCP** | Control-plane-local health/metrics if enabled | Never public; verify bind/authn per version |
| **Scheduler secure endpoint** | **10259/TCP** | Control-plane-local health/metrics if enabled | Never public; verify bind/authn per version |
| **kube-proxy health endpoint** | **10256/TCP** (typical) | kube-proxy health check, usually restricted bind | Per configuration; no Internet |
| **kube-proxy metrics** | **10249/TCP** (typical) | kube-proxy metrics, usually restricted | Trusted monitoring only |
| **Cluster DNS** | **53/UDP and TCP** | Pods/nodes → DNS resolver per topology | Restrict to approved resolvers; no open public DNS |
| **NodePort Services** | Typically **30000–32767/TCP/UDP** default | Client/LB → nodes per Service type | Expose only when designed; never treat as control-plane admin ports |
| **SSH / remote Linux node admin** | **22/TCP** on many Linux hosts | Operators via bastion/VPN/managed session | Prefer non-public; MFA/least privilege |
| **RDP Windows node** | **3389/TCP** if enabled | Windows host administration | Never public; controlled admin channel |

**This table is not a list of ports "you must open."** Many components do not run on every node, may use different ports, or are provider-managed. For instance, **legacy 10255** must be audited for data-exposure risk, **not opened for new operations**.

### 4.1. Can the API Server Listen on Port 443?

Yes. An **API frontend endpoint** behind a load balancer or managed cloud service can accept TLS on TCP/443 and forward to the API server on another port. To confirm the exact path, check the **endpoint hostname, LB listener, certificate, backend target, and firewall**. Never assume 6443 must be opened externally.

### 4.2. Never Group All `102xx` Ports into One Allowlist

Kubelet's 10250, Controller Manager's 10257, and Scheduler's 10259 serve **different purposes**. Permit only the exact sources needing each endpoint. A security group allowing **`0.0.0.0/0 → 10200–10300`** labeled "Kubernetes system ports" is a severe vulnerability.

## 5. `kube-apiserver` as the Central Control Gateway

The API server accepts Kubernetes API HTTP(S) requests, enforces API-layer security checks, and interacts with the state store and other components.

A request can pass through:

```mermaid
flowchart LR
    C["kubectl / Controller / Service"]
    TLS["TLS + endpoint identity"]
    AU["Authentication\nWho is caller?"]
    RBAC["Authorization\nMay caller do this?"]
    ADM["Admission\nValidation / Mutation"]
    OBJ["API processing\nResource state"]
    AUD["Audit trail"]
    C --> TLS --> AU --> RBAC --> ADM --> OBJ
    AU -. "event" .-> AUD
    RBAC -. "decision" .-> AUD
    ADM -. "policy" .-> AUD
```

This simplified sequence highlights key boundaries, not every request handler or read/write exception inside Kubernetes.

### 5.1. TLS Verifies Only the Endpoint, Not API Permissions

Clients must verify the API server's **certificate chain and hostname**. Even after a successful TLS handshake, the caller still undergoes **authentication and authorization**. Never treat "can reach TCP/6443" as proof an account has permissions.

### 5.2. Authentication Is Separate from Authorization

- **Authentication:** caller identity is established via client certificates, bearer tokens, OIDC/federation, or configured mechanisms.
- **Authorization:** specific permissions are evaluated by **verb, resource/subresource, namespace, name, API group**, or non-resource URL.
- **Admission:** enforces policy checks on resource creation/modification along the admission chain.

When a caller holds a valid token yet lacks permission to **`create pods/exec`**, the API denies via authorization; opening firewalls will not fix missing permissions.

## 6. API Server Client Authentication Mechanisms

Kubernetes supports multiple authentication methods depending on deployment:

- **X.509 client certificates** signed by a CA trusted by the API server; identities map from certificate fields per profile.
- **Bearer tokens**, including **bound ServiceAccount tokens** issued by Kubernetes and external tokens per integration.
- **OIDC or authentication configuration** backed by an Identity Provider, enabling lifecycle-managed admin identities with MFA at the IdP.
- **Authentication webhooks/proxies** where configured, introducing trust boundaries that require dedicated hardening.

### 6.1. Never Use a Shared Admin Kubeconfig

A kubeconfig file can hold **client cert/key paths, tokens, or sensitive auth material**. Copying an admin kubeconfig across engineers or CI jobs prevents individual revocation and expands blast radius.

Instead:

1. Issue **distinct identities** for humans, CI workloads, and automation.
2. Assign scoped RBAC roles with clear expiration and group membership.
3. Prefer **SSO/OIDC + MFA** for human admins where supported.
4. Never commit **credential-bearing kubeconfigs** to repositories.
5. Manage **certificate/token rotation** and revoke access promptly when staff or workloads change roles.
6. Maintain approved **break-glass** access that is logged, audited, and restricted strictly to emergencies.

### 6.2. Certificate Authentication Does Not Constrain Permissions by Itself

Any valid client certificate signed by a trusted CA maps to an identity/group per its subject fields. If that group is bound to **`cluster-admin`** via RBAC, the risk resides in **issuer policy and role bindings**, not merely networking. Restrict who can issue certificates trusted by the API server.

### 6.3. Anonymous Access

Never grant **anonymous users** permissions to read sensitive administrative data by default. Certain health/discovery endpoints may carry intentional exceptions; audit live RBAC, API authentication flags, frontends, and how health probes authenticate.

**Never enable broad `anonymous-auth` access across the API just to make health checks easier.**

## 7. RBAC: Which Permissions Affect Administrative Paths?

**Role/ClusterRole** defines permitted verbs and resources; **RoleBinding/ClusterRoleBinding** attaches those permissions to principals. Examine **subresources** closely, not just top-level resources.

| Permission or Subresource | Potential Impact | Assessment |
| --- | --- | --- |
| **`get`/`list`/`watch pods`** | Reads Pod metadata and specs within scope | Can reveal workload details |
| **`get pods/log`** | Reads container logs | Logs may contain sensitive data |
| **`create pods/exec`** | Runs commands inside containers via API | High privilege; can access runtime secrets |
| **`create pods/attach`** | Attaches to running container stdio | Can influence running apps |
| **`create pods/portforward`** | Forwards connections to Pod ports via API | Reaches non-public Pod ports |
| **`get nodes/proxy`** | Accesses proxy path to node/Kubelet via API | Especially sensitive; never grant broadly |
| **`get nodes/stats`, `nodes/metrics`** | Collects node telemetry as needed | Restrict to monitoring/collectors |
| **`get`/`list secrets`** | Reads Kubernetes Secrets | Highly sensitive; lock down tightly |
| **`create`/`update roles`, `rolebindings`** | Modifies permissions within scope | Prevent self-escalation via RBAC/admission |
| **`create`/`update pods`, workloads** | Launches containers/volumes/service accounts within policy | Potential path to credential access and lateral movement |
| **`create certificatesigningrequests` / `approve`** | Governs CSR/certificate issuance per policy | Restrict cert-issuing and approval roles |
| **`create serviceaccounts/token`** | Mints tokens for permitted ServiceAccounts | Never grant indiscriminately |

**Subresource verbs must be checked against live API behavior.** Streaming operations can require specific HTTP methods/verbs depending on client and Kubernetes version; verify with **`kubectl auth can-i`** and audit logs rather than granting broad wildcards "just to make it work."

### 7.1. Why `nodes/proxy` Is Dangerous

A proxy path to Kubelet can grant interaction with node-level APIs. Granting broad **`nodes/proxy`** permissions goes far beyond what monitoring or developers need. Review all bound roles rather than assuming a permission is "read-only stats" when it grants broader control.

### 7.2. `cluster-admin` Is an Exception, Never a Default

A dev team deploying apps in its own namespace does not need **`cluster-admin`**. Likewise, monitoring does not need permission to edit every workload just to scrape metrics. Aim for **least privilege by resource, namespace, service account, and duration**.

## 8. Node Authorizer and NodeRestriction Admission

Kubelets require an identity to talk to the API server. In standard setups, each node uses a **client certificate with an identity like `system:node:<node-name>`** belonging to the corresponding node group.

**Node authorizer** is an authorizer designed to limit a node's API permissions to resources tied to Pods scheduled on that node and specific node operations. The **`NodeRestriction` admission plugin** adds constraints on which node objects and fields a Kubelet can modify.

### 8.1. What Risk Do They Mitigate?

If a node is compromised, an attacker can access its **node credential**. A worker node's credential must **not be able to read every Secret or alter every Pod across the cluster**.

Node authorizer and `NodeRestriction` curb default node trust, yet **do not protect Pods already running on the compromised node** or the node's own kernel/runtime.

### 8.2. Deployment Conditions

- Node client certificates are issued with accurate per-node identities.
- The API server configures appropriate **authorization modes** (commonly `Node` and `RBAC` in matching deployments).
- `NodeRestriction` admission is enabled where applicable.
- No overly broad extra RBAC is granted to node identities.
- **Security-sensitive node labels** are protected from unauthorized self-modification by nodes.
- Monitor CSR issuance, node replacements, and node bootstrapping.
- On managed control planes, verify the provider's equivalent safeguards.

**Node authorizer does not replace `NodeRestriction`**: one enforces authorization decisions, while the other enforces admission constraints.

## 9. Why Does Kubelet Have Its Own API?

Kubelet runs on every worker/control-plane node hosting Pods. It drives the container runtime, reports status, and exposes endpoints supporting operational and monitoring features.

Operations commonly routed through protected Kubelet APIs include:

- Retrieving Pod/node details needed for administration.
- Serving **container logs** and supporting interactive operations via the API server.
- Exposing **node/container metrics or stats** per implementation.
- Executing authorized node-level workload management actions.

### 9.1. Kubelet Is Not an Ordinary Public Web Server

The Kubelet API sits **much closer to workloads and the node** than a business HTTP service. Treat it as a **sensitive management interface**:

- Open network reachability to the secure port strictly to needed sources.
- Authenticate clients; disable arbitrary anonymous access.
- Authorize every request through appropriate mechanisms.
- Use **valid peer server certificates** and proper client certificates/tokens.
- Enforce logging, host firewalls, node hardening, and security patching.
- Never expose it directly to the Internet just for metrics or debugging.

## 10. TCP/10250: Kubelet Secure API

**TCP/10250** is commonly the **Kubelet HTTPS server** port. It is a critical administrative interface, not merely a metrics reader.

### 10.1. Typical Flow

```mermaid
sequenceDiagram
    participant A as kubectl / User
    participant S as kube-apiserver
    participant K as kubelet on Node
    participant R as Container Runtime
    A->>S: Authenticated request (e.g. logs/exec)
    S->>S: RBAC + admission/context checks
    S->>K: TLS client-authenticated request on 10250 (typical)
    K->>K: Authenticate + authorize request
    K->>R: Runtime/container operation
    R-->>K: Result / stream
    K-->>S: Response / stream
    S-->>A: Authorized result
```

This diagram omits streaming protocol details and distribution-specific routing/credential variations. **Users should never need direct network access to the Kubelet port** to run **`kubectl logs`/`exec`**.

### 10.2. When Should Kubelet Be Reachable Over the Network?

Only from explicitly identified sources such as:

- Authorized API server / control-plane addresses.
- Approved metrics collectors, if actually scraping Kubelet.
- Approved node-management agents with valid authentication.

**Never open 10250 from every worker node to every other worker node** just because it is "internal Kubernetes," unless an explicit architectural requirement and verified policy exist.

### 10.3. Why Firewalls Alone Are Insufficient

If an attacker reaches 10250 over the network while Kubelet **authenticates and authorizes properly**, a strong defense layer still holds. Conversely, if Kubelet permits **anonymous** access or uses **`AlwaysAllow`**, exposing the port becomes critical. Combine **network allowlists + Kubelet AuthN/AuthZ + TLS trust**.

## 11. TCP/10255: Legacy Kubelet Read-Only Endpoint

**10255/TCP** historically served the **Kubelet read-only HTTP endpoint** in older environments. It lacks the full authentication/authorization guarantees of the secure API; modern distributions generally **disable it by default** or omit it.

### 11.1. Primary Risks

- Pod, container, and node details can leak if the read-only endpoint is exposed.
- Topology, process, and metrics data aid reconnaissance.
- Firewall rules assuming "it's read-only so it's safe" are mistaken.
- Unmanaged legacy configurations or upgrades may leave the endpoint active.

### 11.2. Recommended Policy

- Set **`readOnlyPort: 0`** or disable via the platform's configuration mechanism.
- Keep **TCP/10255** blocked on node security groups and host firewalls.
- Use the **Kubelet secure API**, Metrics API, or authenticated collectors for legitimate monitoring.
- Audit host bind addresses, daemon flags, and managed distribution settings.
- Verify reachability strictly from **approved test sources**, never via public scans.

**Never re-enable 10255 just to keep a legacy exporter working.** Upgrade the exporter and its authentication model instead.

## 12. TCP/10248: Kubelet Healthz and Bind Address

**10248/TCP** is commonly used for the **Kubelet health check endpoint**. It is not an administrative endpoint for Internet users.

### 12.1. Why Restrict to Loopback?

A health endpoint may skip user authentication if intended strictly for **local node checks** or controlled node monitoring. Binding it across all interfaces creates unnecessary information disclosure or unintended exposure.

Set **`healthzBindAddress: 127.0.0.1`** or a trusted monitoring interface per version/product, and restrict network access.

### 12.2. Never Substitute Healthz for API Authentication

An **OK** response from healthz does not prove:

- The API server is secured.
- Kubelet secure API 10250 authenticates properly.
- The node is registered and `Ready` in the cluster.
- Pods are running normally.
- The container runtime or CNI is error-free.

Healthz verifies only the **specific health condition** of that local endpoint.

## 13. Kubelet Authentication: Who Can Call the Node API?

Typical mechanisms include:

- **X.509 client certificate authentication** via a trusted client CA.
- **Bearer token webhook authentication**: Kubelet validates bearer tokens against the API server via **`TokenReview`** when configured.
- **Anonymous authentication**: must be strictly restricted or disabled on the secure endpoint unless explicitly justified and verified.

### 13.1. Authentication Webhook Dependency

When Kubelet uses **`TokenReview` webhooks**, it must contact the **API server** to verify tokens. If Kubelet cannot reach the API server or the API fails, webhook-based authentication fails; never "fix" this by enabling anonymous access.

### 13.2. X.509 Client Certs vs. Kubelet Server Certs

- **Kubelet client cert:** used by Kubelet to **authenticate to the API server** for node requests.
- **Kubelet serving/server cert:** used by Kubelet to **prove its server identity** to callers connecting to 10250.
- **API server Kubelet client cert:** used by the API server when **calling Kubelet**, if configured for client certs.

Each can have a **different CA, SAN, validity period, and key lifecycle**. Seeing one unexpired certificate does not guarantee every TLS hop is healthy.

## 14. Kubelet Authorization: Webhook vs. `AlwaysAllow`

After authentication, Kubelet determines whether the caller is permitted to execute the requested operation.

**Kubelet Webhook authorization** queries the API server via **`SubjectAccessReview`** using request attributes derived by Kubelet.

### 14.1. Why Is `AlwaysAllow` Dangerous?

Kubelet **`AlwaysAllow`** grants any authenticated caller unrestricted access to the Kubelet API. Combined with anonymous auth or network exposure, risk escalates rapidly.

Prefer **`authorization.mode: Webhook`** paired with least-privilege RBAC and strong client auth. Audit exact permissions granted to users/agents rather than granting `cluster-admin` to silence monitoring errors.

### 14.2. Least Privilege by Principal

| Principal | Legitimate Need | Avoid |
| --- | --- | --- |
| API server Kubelet client | Kubelet operations serving Kubernetes API | Reusing as a generic admin cert elsewhere |
| Metrics Server / collector | Read metrics/summary per exact role | Broad `nodes/proxy` when only metrics are needed |
| Node operations agent | Required health/telemetry | Blanket `exec` rights across all containers |
| Developer | Read logs in own namespace via API server | Direct Kubelet admin access |
| CI/CD deployer | Create/update approved workloads | Node proxy or host admin privileges |
| Break-glass SRE | Approved emergency admin access | Shared credentials without expiry or auditing |

### 14.3. Caution When Mapping RBAC for Kubelet

Kubelet endpoints do not always map 1:1 to top-level resources/subresources familiar from `kubectl`. Verify how your running Kubernetes version maps **Kubelet authorization attributes** and grant permissions accordingly. Never enable **`nodes/proxy`** from generic advice when only metrics scraping is needed.

## 15. API Server TLS Certificates

The API server serves HTTPS so clients can verify **server identity** and protect payloads and kubeconfig tokens in transit.

### 15.1. Attributes to Verify

- Valid **CA chain** or approved trust anchor.
- **Subject Alternative Name (SAN)** matching the exact hostname/IP clients connect to.
- **`NotBefore`/`NotAfter`** validity and clock synchronization.
- Appropriate **Key Usage / Extended Key Usage** per profile.
- Secure private-key storage, strict file permissions, and rotation/revocation policy.
- Clear understanding of **LB TLS termination vs. TCP passthrough**.
- If the API server exposes multiple endpoints, certificates must cover every active hostname/IP.

### 15.2. Never Disable Certificate Verification Just to Make `kubectl` Work

Flags such as **`insecure-skip-tls-verify`** disable server authentication. When seeing **`x509: certificate signed by unknown authority`**, fix the trust bundle/CA or target endpoint rather than turning a temporary workaround into permanent config.

### 15.3. A Public API Endpoint Is Not Automatically "Insecure"

A public API endpoint can be hardened with proper **TLS, AuthN/AuthZ, admission, and network controls**, yet it widens attack surface and exposure to scanning and DoS. When business needs allow, prefer **private endpoints or authorized networks / VPN / ZTNA** per cloud model.

## 16. Kubelet Certificates: Client, Serving, and Rotation

Kubelets typically hold a **client credential** for calling the API server and a **serving certificate** for port 10250. Both lifecycles require independent monitoring.

### 16.1. Client Certificate Rotation

Kubernetes supports rotating Kubelet client certificates via bootstrapping/CSR workflows and controllers. Ensure:

- Accurate cluster CA and issuer/trust policy.
- Node bootstrap identities carry narrowly scoped privileges.
- CSRs are validated for node identity and purpose.
- Renewals run well ahead of expiry with failure alerts.
- Retired node identities lose ongoing access.

### 16.2. Serving Certificate Rotation

Some setups enable **`serverTLSBootstrap`** so Kubelets request serving certificates via CSRs. However, **serving CSR approval is not always automated like client CSRs**; clusters often require a dedicated approver validating SANs and identity.

Never auto-approve arbitrary CSRs without checking **signer, usages, node identity, SAN, and ownership**, which could allow spoofing another node's certificate.

### 16.3. Avoid Unverified Self-Signed Serving Certificates

If Kubelet's serving certificate lacks client trust or matching SANs, Metrics Server and the API server log TLS verification failures. Never configure clients to **skip certificate verification** permanently. Implement proper trust chains and serving CSR workflows matched to the cluster design.

## 17. API Server → Kubelet: Trusted Path That Must Stay Restricted

When users run **`logs`, `exec`, `attach`, or `port-forward`** through the API server, the control plane must reach the target node/Kubelet. Network policy must permit this path when those features are required.

### 17.1. Three Control Layers

1. **The API server authenticates and authorizes the user/ServiceAccount** initiating the operation.
2. **Kubelet authenticates the API server or authorized caller** on its connection and enforces authorization.
3. **Firewalls permit only approved control-plane/collector sources to 10250**, never the Internet or arbitrary Pod CIDRs.

### 17.2. Related API Server Settings

Depending on deployment, check:

- Certificate/key used as **Kubelet client identity**.
- CA used to **verify Kubelet serving certificates**.
- Preferred Kubelet address types (`InternalIP`, `Hostname`, `ExternalIP`) for routing.
- TLS settings, timeouts, and network proxies/tunnels in managed or private clusters.

**Never add Kubelet `ExternalIP`s to an Internet allowlist** simply because the API server fails to reach `InternalIP`. Fix routing, VPC firewalls, VPNs, or connectors to keep the path private where appropriate.

## 18. Metrics Server and Kubelet Monitoring

Metrics Server collects **resource utilization metrics** from Kubelets to power the **Metrics API**, autoscaling, and operational views.

### 18.1. Valid Metrics Flow

```mermaid
flowchart LR
    M["Metrics Server\nServiceAccount + TLS client"]
    K["Kubelet secure endpoint\nTCP 10250"]
    API["Kubernetes API\nAggregated Metrics API"]
    HPA["HPA / kubectl top"]
    M -->|"Verified Kubelet TLS\nAuthorized request"| K
    M -->|"Serve metrics via aggregation"| API
    HPA -->|"Read API with RBAC"| API
```

### 18.2. Common Failure Scenarios

- Metrics Server cannot reach Kubelet 10250 due to **firewalls/routes**.
- Kubelet serving certificate is untrusted or its SAN mismatches.
- Collector lacks **`nodes/metrics`, `nodes/stats`**, or required permissions.
- API aggregation layer or `metrics-server` deployment is unhealthy.
- Node clock skew, unhealthy Kubelet, or expired certificates.

### 18.3. Never Use TLS-Verification-Skip Flags in Production

Some lab guides configure `metrics-server` to **ignore Kubelet serving certs** for quick testing. That is a risky shortcut unsuitable for production. Proper engineering uses **valid serving certs + trusted CA + matching hostnames/IPs + least privilege**.

## 19. etcd: Ports That Must Stay Inside the Control-Plane Boundary

**etcd** stores Kubernetes state, including resource metadata and potentially sensitive data. Common ports:

- **2379/TCP:** etcd client endpoint.
- **2380/TCP:** peer communication among etcd members.

### 19.1. Security Principles

- **Never expose directly to the Internet.**
- Allow only the API server / approved clients to reach the client endpoint.
- Allow only trusted etcd peers to reach the peer endpoint.
- Enforce **mTLS** with distinct server/client identities, CAs, and rotation.
- Enable **encryption at rest for Kubernetes Secrets** per policy when required.
- Protect snapshots, backups, filesystems, and operator permissions.
- Monitor membership changes, certificate expiry, and backup restoration.

### 19.2. Why Pod NetworkPolicy Is Insufficient

In kubeadm-style clusters, etcd often runs as a **`hostNetwork` static Pod on control-plane nodes**. Pod-to-Pod NetworkPolicy does not automatically block all host-network paths. Enforce **host firewalls, cloud SGs, and control-plane segmentation** aligned with topology.

### 19.3. Never Connect Directly for Ad-Hoc Debugging

Reading or mutating etcd directly with client tools threatens consistency and security. Operational tasks must follow **approved procedures, backups, and credentials**; this lesson never teaches extracting Secrets via etcd or mutating state outside the Kubernetes API.

## 20. Scheduler, Controller Manager, and Internal Ports

In standard distributions:

- **`kube-controller-manager` secure endpoint:** commonly TCP/10257.
- **`kube-scheduler` secure endpoint:** commonly TCP/10259.

These typically serve **health/metrics** or control-plane telemetry and often bind solely to loopback. Legacy insecure ports in older versions must remain disabled.

### 20.1. Scheduler/Controller Initiate Outbound Calls to the API Server

You do not need to open public inbound access to the scheduler or controller manager just so they can talk to the API server. Network rules normally focus on:

- **Control-plane component → API server** using dedicated TLS/credentials.
- **Trusted monitoring → metrics endpoints** if enabled and configured.
- Leader election and state updates flowing via the API server rather than turning metrics ports into public admin interfaces.

### 20.2. Never Share One Broad Security Group Across the Entire Control Plane

Components may share a host or be managed. When opening 10257/10259 to monitoring, allow only exact monitoring sources with authentication. Never create **`allow-all TCP 10200–10300`**.

## 21. kube-proxy, DNS, and NodePort Are Not the Kubelet API

**`kube-proxy`** or an equivalent dataplane handles Service forwarding; it does not authenticate `kubectl`/Kubelet requests. kube-proxy health/metrics ports (typically 10256/10249 when enabled) are distinct from Kubelet's secure API.

**`NodePort`** defaults to **30000–32767** unless customized. A NodePort Service binds across node addresses; opening that port range widely on firewalls can **expose application backends outside the ingress gateway**.

### 21.1. Never Confuse Admin Ports with Application Services

- API server **6443** controls Kubernetes.
- Kubelet **10250** is the node management API.
- NodePort **30000–32767** exposes **workload services** when designed.
- DNS **53** serves name resolution.
- CNI overlay ports vary by plugin and do not fit a single fixed port table.

Each category needs its **own owner and policy**.

### 21.2. Risk of Bypassing WAF/Ingress

An API fronted by a WAF can still be exposed via a NodePort or secondary LoadBalancer. Audit direct backend paths, node firewalls, and policies to prevent L7 bypasses.

## 22. Firewall Matrix: Who Needs Access to Which Port?

Below is an **intent matrix**, not an automated firewall allowlist.

| Source | Destination | Common Port / Protocol | Conditions |
| --- | --- | --- | --- |
| Approved admin VPN/ZTNA/CI | Kubernetes API endpoint | HTTPS 443 or TCP/6443 per frontend | TLS, user/workload AuthN, RBAC, audit |
| Kubelet (workers) | API server | Configured HTTPS endpoint | Client/node identity, Node authorizer / `NodeRestriction` |
| Controller / Scheduler | API server | HTTPS endpoint | Service credentials, RBAC, TLS |
| API server / control plane | Kubelets | **10250/TCP** if needed | Kubelet client auth + Webhook AuthZ, private route |
| Metrics Server / approved collector | Kubelets | **10250/TCP** if used | Verify Kubelet serving TLS, metrics permissions |
| API server | etcd clients | **2379/TCP** when self-managed internally | mTLS, private access |
| etcd peer | etcd peer | **2380/TCP** | Approved peers only, mTLS |
| Trusted monitor | Scheduler/Controller metrics | **10259/10257** if enabled | Admin addresses only, authn per product |
| Pod workload | Cluster DNS | UDP/TCP 53 | Approved resolvers only and app policy |
| Cloud LB / ingress | App nodes/backends | Product-specific ports | Never piggyback Kubelet/API ports via wildcards |
| SRE via managed session | Node host | Approved remote admin method | Avoid public SSH/RDP when managed alternatives exist |

### 22.1. Conditions to Verify

- Node subnets reach the API endpoint via **private DNS/routes**.
- The API server reaches the **intended node `InternalIP`/`Hostname`**.
- Stateless ACLs do not unintentionally drop return traffic.
- Managed cluster public/private API endpoints match policy.
- Ingress LBs and Kubelet ports never share wildcard rules.
- Never open ports merely because they appear in Kubernetes documentation.
- With VPNs/overlays between control plane and nodes, verify routing/identity **inside the tunnel**.

## 23. Managed Kubernetes: EKS, AKS, GKE, and Control-Plane Access

In managed Kubernetes, the provider operates the **API server/control plane** and exposes product-specific endpoint, network-policy, and access settings. Control over worker-node Kubelet configuration still varies by node type and managed mode.

### 23.1. Common Architectural Choices

- **Public API endpoint with source network restrictions:** clients connect over the Internet to a TLS endpoint protected by AuthN/AuthZ and authorized networks.
- **Private API endpoint:** clients require private connectivity such as VPC/VNet, VPN, private interconnect, peering, or provider-supported access tools.
- **Hybrid endpoint:** both public and private paths enabled intentionally by design.
- **Managed nodes or autopilot/serverless modes:** providers may restrict editing kubelet config, host firewalls, or node OS settings.

### 23.2. Never Guess Port Rules from Service Names

A managed API endpoint might listen on **443**, using private connectivity or a control-plane proxy. Never blindly open 6443 on every node thinking "EKS/GKE/AKS requires it." Consult the **effective cluster endpoint configuration and node-to-control-plane requirements** of your exact service.

### 23.3. Control Questions to Ask

1. Is the current endpoint **public, private, or hybrid**?
2. Who can reach the public endpoint, via which **source CIDRs** and AuthN?
3. Which **private route/NAT/proxy** do cluster nodes use to reach the endpoint?
4. How does the API server reach Kubelet 10250, and who manages those SGs?
5. Which route/SG does Metrics Server use to reach nodes?
6. Who holds IAM permissions to **modify public endpoint / access CIDRs**?
7. Are both Cloud IAM and Kubernetes audit logs enabled for the endpoint?
8. Does the managed service permit customizing `KubeletConfiguration`, and how?

## 24. NetworkPolicy: Limits on Host Administrative Ports

Standard Kubernetes **NetworkPolicy** filters **Pod traffic** via the CNI. Kubelet and many control-plane components often run with **`hostNetwork`** or directly on hosts outside the Pod dataplane. Therefore:

- NetworkPolicy does not replace **host firewalls or cloud SGs/NSGs** protecting 10250 on nodes.
- Default-deny Pod egress can reduce Pod → API server paths, provided you understand **Service IPs/NAT/`hostNetwork`**.
- Never rely solely on Pod selectors to protect etcd ports on control-plane hosts.
- CNIs offering **host endpoint policies / eBPF host firewalls** add coverage, though those are vendor-specific features.
- Privileged Pods or `hostNetwork` workloads can bypass standard Pod-level assumptions.

### 24.1. Defense in Depth at Every Boundary

```mermaid
flowchart LR
    Pod["Application Pod"]
    NP["CNI NetworkPolicy"]
    FW["Host / Cloud Firewall"]
    K["Kubelet 10250"]
    API["API server 6443 or frontend"]
    RBAC["Kubernetes AuthN/RBAC"]
    Pod --> NP --> FW --> K
    Pod --> NP --> API --> RBAC
```

This diagram shows **layers that may exist**. Traffic to API/Kubelet does not always traverse those nodes in exact linear order on every CNI; inspect your dataplane.

### 24.2. Why Protect the Pod → API Server Path?

Kubernetes workloads hold ServiceAccount tokens or granted API permissions. A compromised Pod can attempt to call the API server. **RBAC, bound token audiences, Pod admission, and network segmentation** work together to limit damage. Do not blindly block TCP/6443 from every Pod if apps or platform controllers legitimately call the API; follow the **dependency graph**.

## 25. Threat Model: Abused Paths

| Boundary | Threat | Defense |
| --- | --- | --- |
| **Public API endpoint** | Scanning, credential stuffing, DoS | Endpoint restrictions, TLS/IdP, provider rate/DDoS controls, audit |
| **Kubeconfig and admin credentials** | Leaked or shared tokens/client keys | SSO/MFA, short-lived credentials, secret lifecycle, RBAC |
| **Kubelet 10250** | Exposed to Internet or anonymous/`AlwaysAllow` | Host SG/firewall + AuthN / Webhook AuthZ |
| **Kubelet 10255** | Legacy read-only API leaks topology | Disable `readOnlyPort`, block on network |
| **Kubelet 10248** | Health endpoint unexpectedly public | Loopback-only or scoped monitoring |
| **Node credentials** | Compromised node identity accesses data beyond node | Node authorizer / `NodeRestriction`, cert rotation, node hardening |
| **API/Kubelet certs** | Expiry, wrong CA, MITM when verification skipped | SAN/chain validation, rotation, alerts |
| **`nodes/proxy` RBAC** | Overly broad node proxy access | Deny-by-default RBAC, review privileged subresources |
| **`pods/exec`/`portforward`** | Abuse of interactive workload access | RBAC, auditing, approval/session controls |
| **etcd 2379/2380** | Unauthorized state read/write or quorum disruption | mTLS, dedicated network, backups, zero Internet |
| **Scheduler/Controller metrics** | Metrics/health leak or legacy endpoints | Bind/address restrictions and authentication |
| **NodePort/LB** | Bypassing ingress/WAF | Public endpoint inventory, cloud firewalls, service hardening |
| **Kubelet webhook dependency** | API outage breaks auth; dangerous workarounds | HA design, failure policy, alerts |
| **`hostNetwork`/privileged Pod** | Bypasses Pod-level policies, reaches host | Admission, Pod Security, RBAC, host policies |
| **Control-plane IAM** | Out-of-process endpoint/SG/permission edits | Least-privilege IAM, IaC guardrails, audit |

### 25.1. What Can Compromising One Pod Achieve?

Impact depends on the Pod's service account, network reachability, mounted credentials, node privileges, runtime hardening, and app vulnerabilities. An ordinary Pod cannot automatically control Kubelet just by having a network route—yet weak credentials, excessive permissions, or lax Kubelet hardening can turn it into a privilege-escalation path.

### 25.2. What Can Compromising One Node Achieve?

A node is a **stronger trust boundary than a Pod** because it controls the kernel/runtime and sees resources/credentials of Pods scheduled on it. Pod network isolation and RBAC cannot replace securing **the node host, container runtime socket, kubelet credentials, disk encryption, and node replacement/IR**.

## 26. Pseudoconfiguration: Securing `kube-apiserver`

This is an **intent model**, not a deployable manifest or universal flag set across all distributions. Especially in managed clouds, providers manage the API server and disallow direct flag edits.

```yaml
security_intent: kubernetes-api-server
endpoint:
  prefer_private_or_approved_network_access: true
  public_endpoint_if_needed:
    allowed_source_cidrs: reviewed_and_minimal
    require_verified_tls: true
authentication:
  admin_users: federated_identity_with_mfa
  service_accounts: bounded_tokens_and_issuers
  client_certificates: controlled_ca_and_expiry
  forbid_shared_admin_kubeconfig: true
authorization:
  mode: least_privilege_rbac
  node_authorizer: enabled_where_supported
  audit_nodes_proxy_and_pods_exec: true
admission:
  node_restriction: enabled_where_supported
  enforce_pod_security_and_sensitive_policies: true
transport:
  tls_certificate_identity: validate_hostname_and_ca
  disable_legacy_insecure_api_listener: true
  protect_kubelet_client_credentials: true
  validate_kubelet_serving_certificate: true
operations:
  audit_log_integrity_and_retention: reviewed
  authn_authz_failure_alerts: enabled
  cert_expiration_rotation: monitored
  control_plane_failover: tested
```

### 26.1. Never Mistake a Few Flags for Complete Hardening

An API server enforcing RBAC yet **binding `cluster-admin` to CI/CD** remains over-privileged. A private API endpoint with a **leaked kubeconfig inside a Pod** remains dangerous. Security combines **network + identity + authorization + admission + audit + key lifecycle**.

### 26.2. Legacy Insecure HTTP API Server Port

Very old Kubernetes versions offered an **insecure API server port 8080**. In modern versions this legacy feature must never be used; if an audit of an older cluster uncovers an unprotected HTTP API, treat it as a remediation priority via **upgrade/migration planning**, never re-enabling it for convenience.

## 27. Illustrative `KubeletConfiguration`

The snippet below shows **common `KubeletConfiguration` fields** to illustrate relationships among the secure API, Kubelet authn/authz, and ports. Never apply blindly to production nodes; adapt to **version, distribution, bootstrap/CSR workflow, and managed node lifecycle**.

```yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration

# Keep legacy read-only endpoint disabled.
readOnlyPort: 0

# Secure Kubelet HTTPS endpoint, per product config.
port: 10250

# Local health check when needed.
healthzBindAddress: 127.0.0.1
healthzPort: 10248

authentication:
  anonymous:
    enabled: false
  webhook:
    enabled: true
  x509:
    clientCAFile: /etc/kubernetes/pki/ca.crt

authorization:
  mode: Webhook

# Kubelet client cert rotation (when bootstrap/CSR is properly managed).
rotateCertificates: true

# Serving CSR/rotation requires proper trust and approver.
serverTLSBootstrap: true
```

### 27.1. Mandatory Pre-Deployment Checks

- Does **`clientCAFile`** point to the right CA for Kubelet client authentication?
- Which **Kubelet client cert** or token does the API server present when calling 10250?
- Does Kubelet have routing, DNS, and permissions to reach the API server for **`TokenReview`/`SubjectAccessReview`**?
- Does the **CSR approval** policy validate node identity, SANs, and key usages?
- Do the API server and Metrics Server **trust Kubelet's serving certificate and validate hostname/IP**?
- How are Kubelet settings supplied (static config, flags, kubeadm, managed node), and what is the precedence?
- Do any monitoring exporters/agents still depend on 10255 or anonymous endpoints?
- Will altering Kubelet auth break `logs`, `exec`, `metrics`, or rollouts?

### 27.2. YAML Alone Cannot Validate Security

With the exact same `KubeletConfiguration`, a firewall might still **open 10250 to the Internet**, CLI flags on a node might override config, or an invalid serving cert might force clients to skip verification. Verify **effective listeners + TLS + AuthN/AuthZ + network reachability + tests**.

## 28. Firewall Pseudopolicy for Control Plane and Worker Nodes

```yaml
security_intent: kube-control-plane-network
environment: production
policies:
  - name: admin-to-api
    source: approved-vpn-ztna-or-ci-networks
    destination: kube-api-endpoint
    protocol: tcp
    port: actual-api-frontend-port
    require_identity_and_rbac: true

  - name: nodes-to-api
    source: registered-kubelet-node-interfaces
    destination: kube-api-endpoint
    protocol: tcp
    port: actual-api-frontend-port
    require_node_identity: true

  - name: api-to-kubelets
    source: approved-control-plane-or-proxy-endpoints
    destination: registered-node-internal-addresses
    protocol: tcp
    port: 10250
    require_kubelet_authentication_authorization: true

  - name: monitoring-to-kubelets
    source: approved-metrics-server-identities
    destination: registered-node-internal-addresses
    protocol: tcp
    port: 10250
    require_verified_serving_tls: true

  - name: etcd-client
    source: approved-api-server-identities
    destination: etcd-client-endpoints
    protocol: tcp
    port: 2379
    require_mtls: true

  - name: etcd-peers
    source: registered-etcd-peers
    destination: registered-etcd-peers
    protocol: tcp
    port: 2380
    require_mtls: true

deny:
  internet_to_kubelet_10250: true
  internet_to_kubelet_10255: true
  internet_to_kubelet_10248: true
  internet_to_etcd: true
  internet_to_scheduler_controller_metrics: true
  unrestricted_ssh_rdp_to_nodes: true
```

This is a **pseudopolicy**, not portable syntax for AWS SGs, Azure NSGs, Google Cloud Firewalls, or NetworkPolicy. Derive source/destination ranges from **live topology**, and restrict traffic by **port, protocol, and identity**. Never open all worker-to-worker ports just to pass one workload's traffic.

## 29. Safe Read-Only Kubernetes Status Commands

The following commands query the **API server** using an authorized identity. Never run against clusters you do not own, and sanitize sensitive output before sharing.

### 29.1. Inspect Cluster/API Endpoint

```bash
# View cluster details from active kubeconfig.
kubectl cluster-info

# Inspect NodeReady status and node IPs reported by the API.
kubectl get nodes -o wide

# Check API health endpoints if authorized.
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'
```

**`livez` and `readyz` may be restricted by access/endpoint policy.** Managed clusters or RBAC may deny them; never attempt auth bypasses on 401/403. Even if `Ready` passes, check logs, dependencies, etcd, and the cloud control plane.

### 29.2. Check Kubernetes API Permissions Without Mutating State

```bash
# Can current account read nodes?
kubectl auth can-i get nodes

# Does it have node proxy access? Very sensitive.
kubectl auth can-i get nodes/proxy

# Can it open exec into Pods in namespace orders?
kubectl auth can-i create pods/exec -n orders

# Can it port-forward?
kubectl auth can-i create pods/portforward -n orders

# Check Pod log read access.
kubectl auth can-i get pods/log -n orders
```

**`kubectl auth can-i`** queries authorization without running `exec` or `proxy`. Still, **`yes`** does not mean the caller *should* have that right; review business need. Streaming verbs can vary by client version, so verify against audit logs.

### 29.3. Inspect Policies and Service Endpoints

```bash
kubectl get clusterroles
kubectl get clusterrolebindings

# Scope to a specific namespace to see who holds privileges there.
kubectl -n orders get roles
kubectl -n orders get rolebindings

# Inventory Kubernetes Services that may open NodePort/LB paths.
kubectl get services --all-namespaces -o wide

# NetworkPolicy does not replace host firewalls, yet helps map Pod flows.
kubectl get networkpolicies --all-namespaces
```

Outputs can be long; filter by owner/service during investigations. Never print raw **Secrets, tokens, or `kubeconfig --raw`** into logs or chats while auditing permissions.

## 30. OS-Level Commands to Inspect Listeners and Certificates

Run **only on node/control-plane hosts you are authorized to administer**, or through provider diagnostic interfaces. Managed control planes generally disallow direct node shells.

### 30.1. Linux: Local Listeners and Routes

```bash
# TCP listening sockets; read-only.
ss -lnt

# Node interfaces and addresses.
ip -br addr

# Current IPv4/IPv6 routes.
ip -4 route show
ip -6 route show
```

Seeing **`127.0.0.1:10248`** reflects loopback healthz per topology; seeing **`0.0.0.0:10250`** does not prove Internet exposure, though it indicates the socket accepts connections on multiple interfaces unless firewalls/routes block them. Check **effective cloud SGs and host firewalls**.

### 30.2. Inspect TLS Certificates from an Authorized Source

```bash
# Inspect TLS server certificate of an authorized API endpoint.
openssl s_client -connect api.corp.example.net:6443 \
  -servername api.corp.example.net \
  -verify_hostname api.corp.example.net \
  -verify_return_error

# Inspect public certificate metadata—NEVER private keys.
openssl x509 -in kubelet-serving.crt -noout \
  -subject -issuer -dates -ext subjectAltName
```

The domain and cert paths above are illustrative. For `s_client` to perform meaningful **trust-chain validation**, configure the right **trusted CA bundle** (e.g., via `-CAfile`); if internal CAs fail trust checks, fix client trust policy rather than disabling verification.

### 30.3. Never Run Reckless Port Scans

To prove 10250/10255 are blocked from outside trusted networks, use an **approved test source** with tightly bounded scope and network telemetry. Never scan node IP ranges or the Internet without authorization, and never run exploits or attempt to bypass Kubelet authentication.

## 31. Logging and Auditing: Observing Both Requests and Changes

Control-plane network incidents typically require two categories of evidence:

1. **API-level audit:** who called which resource/subresource, with which verb, whether allowed/denied, and the outcome.
2. **Network/TLS/node telemetry:** which IP/port was reached, TLS identity, firewall verdicts, and Kubelet logs/health.

### 31.1. Fields to Correlate

| Field | What It Answers |
| --- | --- |
| **timestamp / timezone / clock skew** | When did failures begin; could cert expiry be involved? |
| **cluster / node / component** | Which path failed: API, Kubelet, etcd, metrics? |
| **source IP / identity / trusted proxy chain** | Who initiated the request? |
| **destination IP/port / protocol** | Did it hit the right endpoint and TLS transport? |
| **API user / groups / ServiceAccount** | Which principal was authenticated? |
| **verb / resource / subresource / namespace** | What permission was requested? |
| **authorization decision** | Did RBAC, Node authorizer, or Webhook allow or deny? |
| **TLS certificate issuer / SAN / expiry** | Did the receiver verify the right peer? |
| **policy version / change ID** | Did errors start after a specific deploy or rotation? |
| **HTTP status / transport error** | Distinguishes 401/403 from TLS handshake failures or timeouts |
| **Kubelet/node status and events** | Is the node Ready, or are runtime/network failing? |
| **request/audit ID** | Correlates a request across API server, proxies, and Kubelet |

### 31.2. Audit Logs and Secrets

Audit events can capture **request/response bodies** at deep logging levels; some objects carry secrets or credentials. Enforce an **audit policy** that scopes detail, minimizes sensitive payload capture, enforces RBAC on logs, and governs retention.

### 31.3. Key Metrics

- API server request errors/latency and authentication/authorization failures.
- Kubelet availability, secure-endpoint TLS errors, and webhook TokenReview/SAR failures.
- Certificate expiry/rotation status and CSR approval backlogs.
- Node readiness, Pod lifecycle, and runtime errors.
- etcd leader/quorum health, latency, and backup status.
- Network flow allow/deny counts on administrative ports.
- Cloud control-plane changes to public/private API endpoints and SGs/NSGs.
- Failure rates for **`kubectl logs`/`exec`**, metrics scraping, and HPA metrics availability.

**Watching only Pod `Ready` dashboards is insufficient to claim the API/Kubelet management plane is healthy or secure.**

## 32. Separating Network, TLS, Authentication, and Authorization Failures

| Symptom | Possible Cause | Appropriate Check |
| --- | --- | --- |
| **`kubectl` timeout / cannot connect** | DNS, routing, VPN, LB, firewall, or API outage | Endpoint, TLS handshake, network logs |
| **`x509` unknown authority** | Wrong CA bundle or trust config | Check chain, kubeconfig CA, identity |
| **`x509` hostname mismatch** | SAN mismatches endpoint/IP | Compare cert SAN against live endpoint |
| **TLS client certificate required** | Missing/wrong client cert at hop | Check API→Kubelet client identity |
| **HTTP 401** | Missing, expired, or invalid token/credential | API/Kubelet authn logs, issuer/expiry |
| **HTTP 403 Forbidden** | Missing AuthZ, Node/Webhook/RBAC policy | `can-i`, RoleBindings, audit decisions |
| **`kubectl get pods` OK, `logs`/`exec` fail** | API→Kubelet connectivity/TLS/RBAC/streaming | API logs, Kubelet 10250, node address |
| **`kubectl top` fails** | Metrics Server / Kubelet TLS / aggregation | Metrics Server logs, cert SAN/CA, RBAC |
| **Only new nodes stay `NotReady`** | Kubelet bootstrap/CSR, node route/API access | CSR state, node cert, kubelet logs |
| **Fails only after cert rotation** | Trust bundle/CA mismatch or unapproved CSRs | Issuer, Kubelet serving/client certs, timing |
| **etcd unavailable** | Quorum, storage, 2379/2380 reachability, TLS | etcd health metrics, peers, snapshots |
| **Healthz OK, workloads failing** | Health scope narrower than app/runtime | Node conditions, Pod events, app dependencies |
| **Port 10255 closed** | Legacy read-only properly disabled | Do not treat as an outage to reopen |
| **NodePort unexpectedly reachable** | Service/LB/firewall bypass | Services, NodePort config, cloud ingress |

### 32.1. Boundary-Ordered Diagnostic Flowchart

```mermaid
flowchart TD
    R["Admin / workload reports management failure"]
    E{"Right API endpoint,\nDNS, and route?"}
    T{"TLS server cert\nand client trust valid?"}
    A{"AuthN valid?"}
    Z{"RBAC / Node / Webhook\nAuthZ permits?"}
    K{"Operation needs\nAPI -> Kubelet?"}
    N["Check 10250 firewall,\nnode address, Kubelet TLS"]
    D["Check etcd/control-plane\navailability and app/runtime"]
    V["Verify allow/deny tests\nand audit"]
    R --> E
    E -- No --> V
    E -- Yes --> T
    T -- No --> V
    T -- Yes --> A
    A -- No --> V
    A -- Yes --> Z
    Z -- No --> V
    Z -- Yes --> K
    K -- Yes --> N --> D --> V
    K -- No --> D --> V
```

The "No" branches mean **investigate at that layer**, never skip preserving evidence. Never open firewalls to **`0.0.0.0/0`** to stop timeouts before pinpointing root cause.

## 33. Scenario A — API Server Exposed Beyond Approved Scope

**Context:** a Kubernetes cluster uses a public API endpoint with an overly broad source CIDR list. Admins use kubeconfigs and OIDC, yet the cluster sees heavy unwanted traffic.

**Assessment:** public reachability does not prove compromise, yet it increases exposure and reliance on AuthN and DoS defenses.

**Investigation:**

1. Verify public/private endpoint settings and effective permitted CIDRs.
2. Check cloud audit logs for who modified endpoint settings.
3. Audit TLS, OAuth/OIDC/MFA, RBAC, anonymous bindings, and audit logs.
4. Inspect traffic patterns, failed auth spikes, and rate/DoS signals.
5. Map which paths nodes, CI, and GitOps workloads must use to connect.

**Remediation:** narrow source networks or adopt private endpoints/VPN/ZTNA per architecture while keeping Node/API paths intact; enforce least privilege, auditing, short-lived CI credentials, and test admin access before and after changes.

## 34. Scenario B — Kubelet 10250 Exposed to the Internet

**Context:** a node SG permits TCP/10250 from **`0.0.0.0/0`** due to a misapplied "Kubernetes management" rule.

**Risk:** a sensitive management API is Internet-reachable; severity depends on Kubelet AuthN/AuthZ, certificates, version, and exposed credentials/roles.

**Investigation:** inspect SG rules, resource attachments, public node IPs, Kubelet listeners, `anonymousAuth`/authorization mode, cert chains, and Kubelet/flow audit logs. Never attempt arbitrary commands against Kubelet.

**Remediation:** restrict 10250 strictly to required control-plane and collector sources; verify API logs/exec and metrics still work; enforce Kubelet authentication and Webhook authorization; monitor anomalous calls and investigate credential exposure if any.

**Never pivot from the API server to direct public Kubelet administration** to bypass RBAC restrictions.

## 35. Scenario C — `kubectl logs`/`exec` Fail While `get pods` Works

**Context:** an authorized admin runs **`kubectl get pods`** cleanly, yet **`kubectl logs`** or **`kubectl exec`** times out on one group of nodes.

**Analysis:** Direction 1 (client → API server) works; the API server either cannot reach **Kubelet 10250** or does not trust Kubelet's TLS identity.

**Investigation:**

- User RBAC for `pods/log` or `pods/exec`.
- API server Kubelet client cert and serving CA/SAN.
- Node `InternalIP`/`Hostname` selected by the API server.
- Firewalls/routes/TLS between control plane and Kubelets.
- Kubelet health, node events, runtime state, and streaming protocol support.

**Remediation:** fix the **private route/firewall or certificate trust**, never opening 10250 to the Internet, granting `cluster-admin`, or disabling TLS verification.

## 36. Scenario D — Metrics Server Fails Due to Kubelet Certificates

**Context:** workloads run normally, yet **`kubectl top`** returns no data; Metrics Server logs Kubelet certificate verification errors.

**Operational risk:** HPA relying on the Metrics API can stall when metrics disappear.

**Investigation:** certificate SAN/issuer, node address types, serving cert CSRs, trust bundles, Metrics Server flags, Kubelet 10250, and metrics authorization.

**Remediation:** manage **Kubelet serving cert issuance/approval, trust, and rotation** properly instead of relying permanently on insecure TLS verification flags. Verify metrics and rollover behavior afterward.

## 37. Scenario E — Kubelet Read-Only Port Still Active

**Context:** legacy nodes still listen on TCP/10255 after an incomplete upgrade.

**Risk:** the legacy endpoint leaks node/Pod metadata when reachable, and an old monitoring exporter may depend on it.

**Investigation:** check Kubelet version/effective config, `readOnlyPort`, host bindings, firewall rules, and exporter dependencies.

**Remediation:** migrate exporters to secure metrics collection, disable the read-only port, and verify 10255 is unreachable from admin and user networks outside scope. Never "temporarily allow all sources" to avoid breaking monitoring.

## 38. Scenario F — Node Bootstrap/CSR Fails After CA Change

**Context:** new nodes fail to join after rotating a CA or changing certificate issuance.

**Possibilities:** bootstrap token/CSR RBAC, node identity, CA chain, signer, or unapproved CSRs. Existing nodes keep working using older certificates.

**Investigation:** check Node/CSR status in the authorized API, authn failure logs, kubelet startup logs, client cert expiry, and issuer trust. Verify no anomalous CSR impersonates another node.

**Remediation:** update trust and CSR approvers per policy and rotate credentials systematically; **never auto-approve all CSRs** or share one admin certificate to onboard nodes.

## 39. Scenario G — Overly Broad `nodes/proxy` Role Granted

**Context:** a monitoring role holds cluster-wide **`get nodes/proxy`** because an older exporter lacked permissions.

**Risk:** node proxy rights exceed metrics-reading needs and open unintended operations depending on authorization mapping.

**Investigation:** trace Role/ClusterRoleBindings, bound identities, audit events for `nodes/proxy`, and actual collector requirements.

**Remediation:** scope down to **`nodes/metrics`, `nodes/stats`**, or minimal implementation-specific rights; isolate collectors and upgrade exporters; test that metrics succeed while other node actions are denied.

## 40. Scenario H — Control Plane Loses etcd Quorum

**Context:** the API server returns intermittent errors; a firewall change blocked TCP/2380 between etcd members, disrupting quorum and replication.

**Investigation:** routes/SGs/host ACLs between peers, etcd leader/quorum health, mTLS peer certificates, host/storage metrics, and change timestamps.

**Remediation:** restore **exact peer connectivity** among valid etcd members while preserving TLS identity; follow maintenance/incident rollback plans. Never open 2379/2380 to the Internet or manually hack state directly.

## 41. Changing Administrative Configurations Without Causing Outages

A firewall or Kubelet authorization change can affect the entire cluster. Standardize the workflow:

1. **Baseline:** inventory ports/listeners, identities, routes, RBAC, cert validity, and health metrics.
2. **Threat model:** identify overly broad boundaries and the blast radius of misconfigured denials.
3. **Design:** build a source–destination–port–identity matrix covering metrics, CA, and etcd.
4. **Change review:** secure approvals from app owners, platform, security, and SRE.
5. **Staging/canary:** test on a single cluster, node, or zone first where supported.
6. **Positive tests:** `kubectl` API, node join, `logs`/`exec`, metrics, and etcd health.
7. **Negative tests:** Internet blocked from Kubelet/read-only/etcd; unprivileged users blocked from `exec`/`nodes/proxy`.
8. **Phased rollout:** roll out by node pool/AZ/region while monitoring SLOs.
9. **Rollback:** maintain a fallback **that does not open allow-all**.
10. **Post-change verification:** review audits, flow logs, certificate checks, and update runbooks.

### 41.1. Maintenance in Managed Clouds

Managed control planes often restrict editing API server settings. Never alter static Pod manifests you do not own; use **supported cluster settings, node configuration workflows, IaC, and provider change controls**.

## 42. Positive and Negative Test Matrix

| ID | Approved Lab / Test Condition | Expected Outcome |
| --- | --- | --- |
| **T01** | Authenticated admin connects over VPN/ZTNA to API endpoint | Valid TLS/AuthN/RBAC; API works |
| **T02** | Public source outside allowlist hits API | Blocked by network restrictions as designed |
| **T03** | TLS client distrusts API CA or mismatches hostname | Handshake/verification fails safely |
| **T04** | Expired token/kubeconfig credential | API rejects authentication |
| **T05** | Account lacking `get nodes` | Authorization denies |
| **T06** | Namespace dev reads Pod logs only in own namespace | Succeeds in scope; denied in other namespaces |
| **T07** | Dev lacking `create pods/exec` | `exec` denied without breaking `get pods` |
| **T08** | Dev lacking `nodes/proxy` | Node proxy path blocked |
| **T09** | Valid node presents proper client cert to API | Registers `Ready` and updates status |
| **T10** | Wrong node identity or expired cert | API rejects per policy |
| **T11** | Node CSR with spoofed identity/SAN in lab | Rejected / unapproved per policy |
| **T12** | API server connects to valid Kubelet 10250 | `logs`/`exec` work within permissions |
| **T13** | Internet test source hits Kubelet 10250 directly | Blocked by network layer |
| **T14** | Anonymous caller hits Kubelet secure API | Receives no administrative privileges |
| **T15** | Kubelet with Webhook AuthZ | Only approved principals access endpoints |
| **T16** | Legacy Kubelet TCP/10255 | Disabled and unreachable |
| **T17** | Kubelet 10248 healthz | Local or trusted health access only |
| **T18** | Metrics Server scrapes Kubelet | Verified serving TLS and scoped rights; metrics live |
| **T19** | Kubelet serving cert with wrong CA/SAN in lab | Metrics/API clients reject without insecure skip |
| **T20** | Kubelet serving/client cert rotation | Valid requests preserve SLO; old certs handled per plan |
| **T21** | Kubelet `TokenReview`/SAR loses API reachability in fault test | Auth failures caught; anonymous stays off |
| **T22** | API→Kubelet path blocked in isolation | Diagnosed accurately without confusing with user→API |
| **T23** | Unlisted etcd clients | Blocked from TCP/2379 |
| **T24** | Valid etcd peers | mTLS on 2380; stable quorum |
| **T25** | External source probes 10257/10259 | No public management exposure |
| **T26** | Out-of-policy NodePort workload | Cannot bypass ingress/WAF |
| **T27** | Standard Pod tries reaching node management | Blocked by network/RBAC/admission |
| **T28** | `hostNetwork`/privileged Pod policy | Admission/host firewalls constrain exceptions |
| **T29** | Shared admin kubeconfig pushed in CI policy test | Pipeline/secret scanning blocks or alerts |
| **T30** | API public/private endpoint toggled in lab | Node/CI/admin paths work; deny paths hold |
| **T31** | Kubelet flags/config updated via canary | Listeners, AuthN/AuthZ, and metrics verified |
| **T32** | Audit events for `pods/exec` and `nodes/proxy` | Accurate principal, resource, timestamp, decision |
| **T33** | Control-plane recovery from simulated etcd backend error | Runbook preserves quorum, TLS, and access controls |
| **T34** | Worker node replacement/retirement | Old node cert/identity invalidated per policy |
| **T35** | Anomalous traffic hits public API in lab | Alerts and rate/DoS controls respond per capability |
| **T36** | Control-plane firewall rollback | API/node/etcd recover without opening management to Internet |

**Execute negative tests strictly with authorized identities and endpoints at low volume**; never attempt to exploit Kubelet, abuse APIs, extract Secrets, or alter etcd state out of process.

## 43. Common Misconceptions

| Misconception | Why Wrong | Accurate Understanding |
| --- | --- | --- |
| "Kubelet and the API server are the same." | One is the cluster API, the other a node agent | Separate flows, permissions, and ports |
| "Opening 6443 is all Kubernetes needs." | API→Kubelet, etcd, and node control paths still matter | Build a topology-driven matrix |
| "Kubelet 10250 is just for metrics." | Secure Kubelet API controls node/workload operations | Treat as a sensitive management interface |
| "10255 is read-only, so leaving it open is safe." | Legacy endpoint leaks data without AuthN/AuthZ | Disable/deny 10255 |
| "10248 is a standard admin API." | Usually local healthz | Loopback or trusted monitoring only |
| "All `102xx` ports should be opened." | Distinct endpoints with different risks | Least privilege per port |
| "`kube-apiserver` is always on public 6443." | Managed LBs often use 443/private | Verify actual endpoint |
| "If Kubelet reaches the API, `logs` will work." | `logs`/`exec` typically require API→Kubelet | Test both directions |
| "TLS succeeding means you can create Pods." | AuthN and RBAC are separate layers | Validate identity + permissions |
| "Anyone with a `kubectl` config is full admin." | Kubeconfig credentials map to scoped identities | Check RBAC |
| "A ServiceAccount token is a user token." | Workload identity differs from human identity | Separate principals |
| "Nodes can read all Secrets." | Node authorizer scopes access to scheduled workloads | Node auth + restrictions |
| "`NodeRestriction` replaces Node authorizer." | Admission differs from authorization | Use both layers properly |
| "Enabling `AlwaysAllow` on Kubelet is harmless convenience." | Opens excessive node API access | Enforce Webhook authorization |
| "Kubelet's API client cert proves its serving cert is valid." | Two distinct certificates/keys and roles | Verify each hop |
| "Every node CSR can be auto-approved blindly." | Identities/SANs can be spoofed | Validate in CSR approvers |
| "Skipping TLS verification is the right fix for metrics." | Disables server identity authentication | Fix serving cert trust/CA |
| "RBAC `nodes/proxy` only reads metrics." | Node proxy is highly privileged | Grant exact needed permissions |
| "Pod NetworkPolicy blocks every Kubelet host port." | Host network / CNI enforcement differs | Host firewalls/SGs and admission |
| "No public node IP means zero management exposure." | VPN/peering/LBs or secondary routes may exist | Check all paths |
| "A public API endpoint has no authentication." | It enforces TLS/AuthN/AuthZ yet widens exposure | Add network restrictions |
| "Pod `Ready` proves Kubelet secure API is healthy." | Readiness has narrow scope | Check node/API/metrics |
| "etcd runs on nodes, so open 2379 to all nodes." | Client endpoints are highly sensitive | API/approved peers only |
| "NodePort is a Kubelet port." | NodePort serves app workloads | Separate management vs. app ingress |
| "403 always comes from a firewall." | 403 normally reflects authorization | Check audit/RBAC |
| "No local listener means no managed API exists." | Cloud providers host managed control planes | Inventory cloud endpoints |
| "One good security group secures the cluster." | Credentials, RBAC, and runtime can still fail | Defense in depth |
| "Policy YAML equals active enforcement." | Routes, CNIs, SGs, and proxies can diverge | Test flows, TLS, and audits |

## 44. Kubernetes Management Hardening Checklist

- [ ] Documented **actual API endpoint**, DNS/CA, public/private mode, source allowlists, and owner.
- [ ] Admin/CI/GitOps identities hold **least-privilege RBAC**; no shared `cluster-admin` kubeconfigs.
- [ ] Human admins use IdP/MFA with credential lifecycles and access logs.
- [ ] API server TLS certificate validated for SAN/CA/expiry; `insecure-skip-tls-verify` forbidden.
- [ ] API server anonymous permissions audited; no sensitive resources exposed.
- [ ] Node authorizer and `NodeRestriction` enabled where supported by cluster architecture.
- [ ] Node identities issued/approved by policy with certificate rotation and offboarding.
- [ ] Never grant `cluster-admin` or broad `nodes/proxy` to monitoring or deployers.
- [ ] RBAC for `pods/log`, `pods/exec`, `pods/attach`, and `pods/portforward` reviewed explicitly.
- [ ] Kubelet secure API **TCP/10250** reachable only from approved control plane and collectors.
- [ ] Kubelet authentication properly enabled with **anonymous disabled** per security baseline.
- [ ] Kubelet authorization uses **Webhook**, never `AlwaysAllow` in security-sensitive clusters.
- [ ] Kubelet **`readOnlyPort: 0`**; TCP/10255 disabled and blocked.
- [ ] Kubelet healthz TCP/10248 bound to loopback or trusted monitoring scope if enabled.
- [ ] Kubelet serving certificates carry valid CA/SANs; Metrics Server verifies peer TLS.
- [ ] Kubelet client and serving certificate lifecycles managed independently.
- [ ] CSR approvers validate node identity, signer, key usages, and SANs rather than auto-approving blindly.
- [ ] Kubelet `TokenReview`/SAR webhooks have working API server connectivity and error monitoring.
- [ ] API→Kubelet flows tested independently of Kubelet→API flows.
- [ ] etcd 2379/2380 network-isolated, mTLS-protected, with zero public ingress.
- [ ] etcd backups/snapshots and encryption-at-rest designed for sensitive data.
- [ ] Controller Manager/Scheduler 10257/10259 never exposed to the Internet.
- [ ] kube-proxy metrics/health 10249/10256 restricted strictly to need.
- [ ] NodePort/LoadBalancer Services do not open direct workload bypasses outside approved ingress.
- [ ] Cloud SGs/NSGs/host firewalls govern `hostNetwork` and control-plane management ports.
- [ ] Pod NetworkPolicy is never treated as a replacement for Kubelet/node firewalls.
- [ ] Required Pod→API/metadata paths mapped; service accounts scoped minimally.
- [ ] `hostNetwork`, privileged Pods, `hostPath`, and runtime socket access restricted.
- [ ] Node/underlay/VPN/peering networks segmented and logged.
- [ ] Auditing covers API access, `nodes/proxy`, `pods/exec`, and RoleBinding changes.
- [ ] Audit exports and tickets never contain plaintext secrets, tokens, or private keys.
- [ ] Cert expiry, CSR queues, API errors, Kubelet health, and webhook failures monitored.
- [ ] Metrics Server and HPA operate with Kubelet TLS verification enabled.
- [ ] Canary/rollback plans exist for node config, firewall, IAM, or API endpoint edits.
- [ ] Positive/negative tests cover Internet→10250/10255/etcd, admin→API, and API→Kubelet.
- [ ] Runbooks cover 401/403, TLS mismatches, node `NotReady`, `logs`/`exec` failures, and etcd quorum.
- [ ] Managed Kubernetes boundaries respected without modifying provider-owned flags or OS files.
- [ ] Exceptions record owner, scope, expiry, compensating controls, and revocation evidence.
- [ ] Testing stays strictly within authorized clusters/assets without disruptive load.

## 45. Summary

**`kube-apiserver`** is the cluster control gateway; **`kubelet`** is the node agent with its own administrative API. Common ports **6443** and **10250** sit on distinct trust boundaries, while **10255** is a legacy read-only endpoint to disable, **10248** is typically local healthz, **2379/2380** serve etcd, and **10257/10259** belong to control-plane components. Never use a port table to justify broad network openings: define **exact sources, destinations, protocols, endpoints, and authorized principals**.

Secure architecture combines **accurate TLS/PKI, client/node authentication, RBAC / Node authorizer / `NodeRestriction`, Kubelet Webhook authorization, firewalls/SGs/NSGs, private or restricted public API endpoints, etcd protection, and audit logging**. For `logs`, `exec`, and `metrics`, distinguish **user→API**, **Kubelet→API**, and **API/collector→Kubelet**; one working direction never proves the others are secure or reachable.

Within **SECURITY_NETWORK_SECURITY**, protecting administrative ports is an exercise in **defense in depth and empirical verification**. The desired state is that **authorized users, nodes, and services reach only exact required APIs/ports; unauthorized administrative paths are denied; certificates and permissions are governed throughout their lifecycle; and every critical connection and change leaves auditable evidence**.
