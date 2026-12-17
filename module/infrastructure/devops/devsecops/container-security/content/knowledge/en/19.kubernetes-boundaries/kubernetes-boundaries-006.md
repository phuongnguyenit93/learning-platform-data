# Kubelet Access, Management Endpoints, and Node Credentials

## 1. Why Are Kubelet and the Node Special Security Boundaries?

A Pod running in Kubernetes does not have administrative privileges over the node. Conversely, kubelet is the process on the node responsible for receiving PodSpecs, coordinating with the container runtime, attaching volumes, managing container lifecycles, and reporting status to the control plane. Kubelet therefore interacts with more sensitive information and operations than a typical application. If an attacker reaches the **kubelet API**, **runtime socket**, **node certificates**, or **host management endpoints**, the blast radius can extend beyond a single Pod or namespace.

For example, a web Pod with an SSRF vulnerability might try connecting to the node's IP. An API error code does not prove a vulnerability by itself; however, if the node exposes an unauthenticated management port, or the Pod holds permissions through the Kubernetes API to reach sensitive endpoints, an application incident can become an infrastructure incident. Another common mistake is mounting **/var/lib/kubelet** or the container runtime socket into a monitoring container “for easier debugging”; doing so brings authentication material and the node control interface into an exploitable zone.

The lesson **Kubelet Access, Management Endpoints, and Node Credentials** belongs to the **Kubernetes Boundaries** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Its content connects to controlling images, SBOMs, registries, secrets, Linux capabilities, Pod Security, NetworkPolicy, runtime observation, and incident response.

**Learning objectives:**

1. Map communication paths among Pods, the Kubernetes API server, kubelet, the container runtime, and the node management plane.
2. Distinguish the kubelet HTTPS API, the legacy read-only port, kubelet client credentials, HTTPS serving certificates, and Pod ServiceAccount tokens.
3. Explain kubelet authentication/authorization, **Node authorizer**, **NodeRestriction**, and the risks of overly broad permissions such as **nodes/proxy**.
4. Establish principles for protecting kubelet kubeconfig/certificate files, CRI sockets, SSH, metadata endpoints, and management ports.
5. Understand NetworkPolicy limitations regarding nodes/`hostNetwork`, requiring host firewalls and endpoint configuration alongside it.
6. Run an RBAC lab with negative/positive tests and simulate a management endpoint using NetworkPolicy without touching real kubelets.
7. Verify configuration, logs, and permissions using read-only procedures; recommend appropriate hardening and incident response.

**Safety limits:** node inspection commands in this lesson are strictly for test machines or managed nodes where auditing is authorized. Never mass-scan kubelet ports, never use node credentials to test out-of-scope permissions, and never access **/var/lib/kubelet/pods** or extract real tokens/keys for labs.

## 2. Architecture: How Do Control Plane, Node, and Workloads Communicate?

~~~mermaid
flowchart TD
    ADM["Authorized Admin / Automation"] -->|TLS + IAM / RBAC| API["Kubernetes API server"]
    POD["Application in Pod"] -->|ServiceAccount token if needed| API
    API -->|Authenticated coordination/streams| K["Kubelet API on node"]
    K -->|CRI over Unix socket| CRI["containerd/CRI-O or runtime"]
    CRI --> C["Containers / sandboxes"]
    K --> VOL["Volumes, Secret projections, and Pod lifecycle"]
    K -->|Kubelet client identity| API
    MET["Approved Metrics / Monitoring"] -->|TLS + required permissions| K
    HOST["Host firewall / node access / LSM"] --> K
    BAD["Untrusted Pod"] -. "Must be restricted" .-> K
    BAD -. "Must not mount" .-> CRI
    BAD -. "Must not read" .-> CERT["Kubelet kubeconfig / private key"]
~~~

**Distinct boundaries:**

| Boundary | What Crosses It | Controls to Enforce |
| --- | --- | --- |
| Users/CI → API server | Kubernetes API requests, auth tokens/certs | Authentication, RBAC/admission, auditing, and TLS |
| Kubelet → API server | Node status, receiving Pods, CSRs/client certificates | Kubelet identity, Node authorizer, NodeRestriction, certificate rotation |
| API server/monitoring → kubelet | HTTPS management/metrics/logs | Kubelet authentication, authorization, TLS, firewall |
| Kubelet → container runtime | CRI over host Unix domain socket | File permissions, node isolation, no socket mounts into Pods |
| Pod → internal Service | Application traffic | NetworkPolicy, TLS/mTLS, and app authorization |
| Pod → node/metadata/admin port | Traffic to host/node or link-local | Host firewall, CNI host policy, cloud metadata hardening, Pod admission |

**Core takeaway:** the Kubernetes API server is the shared control plane, yet kubelet still has its own API and credentials on the node. Securing one path does not mean the remaining paths are safe.

## 3. Kubelet Surface: Ports, APIs, and Information Types

### 3.1. HTTPS Kubelet API

Kubelet exposes an HTTPS port called the **secure port**, commonly **TCP 10250** in many clusters. Kubelet provides endpoints for operations and observation such as Pod info, metrics, logs, or container-related operations, with required permissions depending on version and authentication/authorization modes.

Commonly referenced path groups include:

- **/metrics**, **/metrics/cadvisor**, **/metrics/resource**: metrics groups depending on version and collector.
- **/stats/summary**: statistical summary data used by many tools/versions.
- APIs serving logs, Pod status, or privileged operations via the kubelet interface.

Do not treat endpoint names as a stable contract for third-party apps: paths, granular permissions, and how kubelet authorizes each request group change across versions. **Do not send requests to real management endpoints to attempt attacks.** Use approved observability systems or audit permissions with administrators.

### 3.2. Legacy Read-Only Port

In older Kubernetes setups, kubelet provided a **read-only port 10255**. This port does not provide protection equivalent to the secure port and is typically disabled in modern configurations. In security baselines, **`readOnlyPort: 0`** disables the read-only port; verify against node configuration and actual listening sockets.

**Never enable 10255 to fix broken monitoring.** If a tool needs kubelet metrics, use the secure API path with proper authentication/authorization and TLS certificates, or an appropriately configured metrics pipeline.

### 3.3. Authentication and Authorization Are Two Separate Steps

- **Authentication:** kubelet identifies who sent the request. Depending on configuration, it may accept client certificates signed by a trusted CA, bearer tokens verified via the TokenReview webhook, or anonymous requests if accidentally enabled.
- **Authorization:** kubelet decides whether the authenticated identity has permission to perform the requested operation. With **`authorization.mode: Webhook`**, kubelet queries the Kubernetes API server via SubjectAccessReview.
- **TLS:** protects transport and verifies the endpoint identity. Accepting an untrusted certificate by disabling TLS verification weakens the boundary even when an auth token is still used.

**Do not confuse:** a successful TLS handshake on port 10250 only proves a TLS endpoint is listening; it does not prove requests are authorized. Conversely, HTTP **401** usually indicates unauthenticated; **403** usually indicates evaluated but unauthorized (details depend on endpoint). When blocked by a firewall, you may simply see a timeout.

### 3.4. Distinguishing Impactful Paths

| Path | Legitimate Purpose | Risk if Overly Permissive |
| --- | --- | --- |
| **Kubelet HTTPS 10250** | API server and authorized metrics/ops | Exposure of node/Pod data, management actions if privileges are excessive |
| **Read-only 10255 (legacy)** | Should not be enabled for normal operations | Unauthenticated information disclosure |
| **Kubernetes API server 6443/LB** | Cluster control under RBAC | Resource access, proxy/exec/secrets when tokens or RBAC are overly broad |
| **CRI socket on host** | Kubelet talking to the runtime | Container management/reading mounts via runtime permissions |
| **SSH/remote management** | Node admin from a private network | Host login or administrative command execution |
| **Node-level monitoring/debug ports** | Collecting metrics and diagnostics | Topology/credential leaks, state mutation if powerful features are enabled |
| **Cloud metadata** | Providing cloud metadata/identity | Node credentials or metadata accessed by unauthorized workloads |

Ports and paths vary by distribution. Inventory actual node images, manifests, kubelet configuration, API endpoints, and firewalls; never assume every cluster shares the same IPs or network layout.

## 4. Two Types of Kubelet Certificates: Client and Serving

### 4.1. Kubelet Client Identity

Kubelet typically uses a **client certificate/kubeconfig** to authenticate to the Kubernetes API server. In clusters configured with the Node authorizer model, node identities look like:

~~~text
Username: system:node:<node-name>
Groups:   system:nodes
~~~

The **`<node-name>`** token in the example is a placeholder, not a literal string. Kubelet is permitted to access the subset of resources needed to run Pods scheduled onto its node. **Node authorizer** and **NodeRestriction admission** restrict what a node identity can read/modify via the API server. They **do not** turn a root-compromised node into an unconditionally trusted host.

Common paths on kubeadm-provisioned nodes:

- **/etc/kubernetes/kubelet.conf**: kubeconfig used by kubelet to connect to the API server; may reference certificate and private key files.
- **/var/lib/kubelet/pki/kubelet-client-current.pem**: often a symlink to the current client certificate/key depending on bootstrap and rotation.
- **/etc/kubernetes/bootstrap-kubelet.conf**: may appear during bootstrap depending on environment and holds sensitive bootstrap credentials.

**These paths are references only, not universal contracts across all distros.** Never open, screenshot, copy, or paste real private keys/kubeconfigs into logs, tickets, chat, or code repositories. Only inspect ownership, existence, and rotation policy through authorized operational workflows.

### 4.2. Kubelet Serving Certificate

This certificate presents kubelet's identity when clients (API server or authorized monitoring) connect to the secure port. Verify the trust chain, SAN matching node IP/DNS, certificate validity period, and issuance/rotation process.

**Client credentials and serving certificates serve different purposes.** Rotating the client certificate protects kubelet's identity when calling the API server; rotating the serving certificate lets clients verify the genuine kubelet endpoint. Never substitute one for the other or carelessly reuse a single CA for unrelated purposes.

In some environments, **`serverTLSBootstrap`** can request serving certificates via the Kubernetes CSR API. Approval workflows and signer policies must be designed carefully; never auto-approve every CSR just because “kubelet” appears in its name.

### 4.3. Credential Lifecycle

~~~mermaid
sequenceDiagram
    participant N as New Node
    participant CP as Kubernetes API/CSR
    participant A as Policy Approver
    participant K as Kubelet
    N->>CP: Bootstrap identity and CSR per cluster mechanism
    CP->>A: Pending authentication & certificate issuance policy
    A-->>CP: Approve only if identity/CSR is valid
    CP-->>K: Managed client certificate/kubeconfig
    K->>CP: Kubelet authenticates using node identity
    K->>CP: Rotation CSR before certificate expires
    CP->>A: Re-validate against signer and policy
    A-->>K: New certificate if eligible
~~~

**Objective:** limit credential lifetimes, issue identities strictly to valid nodes, and detect expiring certificates or anomalous CSRs. If kubelet credentials are compromised, do not merely rotate certificates: evaluate **node compromise**, the scope of Pod secrets potentially exposed, and API actions already performed.

## 5. Node Authorizer, NodeRestriction, and RBAC: What Does Each Block?

### 5.1. Node Authorizer

The **Node authorizer** is configured on the API server to evaluate node identity permissions. It limits kubelet to accessing information needed to manage Pods assigned to that node and related objects under Kubernetes policy. Kubelet should never hold **cluster-admin** just to run workloads.

For this model to work, node identities must follow the naming/group convention recognized by the authorizer; never place node client certificates into administrative groups. On some managed clusters, the provider operates this layer and users can only inspect documented/exposed settings.

### 5.2. NodeRestriction Admission

**NodeRestriction** is an admission plugin restricting modifications to certain Node/Pod objects by kubelet identities, working alongside the Node authorizer. It prevents a kubelet from arbitrarily modifying cluster objects or impersonating another node via standard API paths.

**Limitation:** if an attacker obtains root on a node, they can tamper with local workloads, networking, and host resources held by that node; NodeRestriction is not a hardware sandbox. For untrusted workloads or sensitive tenants, consider dedicated node pools, sandboxed runtimes, or stronger boundaries per your threat model.

### 5.3. RBAC for `nodes/proxy` and Subresources

The Kubernetes permission **`nodes/proxy`** is particularly sensitive because the API server can proxy requests to nodes/kubelets; broad grants can open access to kubelet functions over an authenticated API path. Across Kubernetes versions, separate subresources also govern granular access to node logs, metrics, stats, or Pods.

**Never grant `nodes/proxy` via wildcards** to app ServiceAccounts, CI jobs, dashboards, or metrics readers. Roles such as **`resources: ["nodes/*"]`** or **`resources: ["*"]`** in the core group can grant far more power than intended and shift behavior across versions.

Evaluation table before granting permissions:

| Need | Recommended Control | What Not to Do |
| --- | --- | --- |
| App calling Kubernetes API | Dedicated ServiceAccount, namespace-scoped Role/RoleBinding | ClusterRoleBinding `cluster-admin` for the app |
| Monitoring collecting node metrics | Dedicated metrics identity, minimal subresources, valid TLS | Granting `nodes/proxy` to every tool “just to make it work” |
| Operator investigating a node | Time-bound rights, approval/audit, admin workstation | Using an app Pod's token to query kubelet |
| CI deploying applications | Permissions to update Deployments/Services in target namespace | Allowed to create privileged Pods or read node credentials |
| Node join/rotation | Policy-backed CSR signer/approver, node identity check | Auto-approving all CSRs or keeping long-lived bootstrap tokens |

**Evidence:** inspect Roles/ClusterRoles/Bindings and use **`kubectl auth can-i`** to check effective identity permissions without calling the kubelet API.

## 6. Node Assets That Must Never Be Exposed to Application Pods

| Asset | Why Sensitive? | Defense |
| --- | --- | --- |
| **/etc/kubernetes/kubelet.conf** | References node identity/credentials | Host file permissions, no hostPath, node image hardening |
| **/var/lib/kubelet/pki** | Node certificates/private keys depending on setup | Root/kubelet/admin only, rotation, file permissions |
| **/var/lib/kubelet/pods** | Pod volume mounts and data, including Secret projections | Never mount into apps; protect host OS |
| **/run/containerd/containerd.sock** or other CRI sockets | Controls runtime per socket permissions | Never mount into apps; restrict group/root on host |
| **/var/run/docker.sock** where Docker is used | Controls Docker daemon | Never use as a casual monitoring/build mechanism |
| **/etc/kubernetes/manifests** where static Pods exist | Critical node/control-plane workload definitions | Host admin only, integrity monitoring |
| Cloud agent node credentials/IAM cache | Can grant cloud API privileges | Workload identity, narrow IAM, metadata endpoint protection |
| Host **/proc**, **/sys**, **/dev** | Exposes kernel/device visibility or control | Forbid broad host mounts, disallow privileged mode |

**Read-only `hostPath` can still leak private keys and Secrets.** Simply setting **`readOnly: true`** does not make a credential directory safe to mount into a container.

Do not “verify” by reading private keys; inspect file modes, owners, and runtime configs using administrator tooling. In audit logs, redact paths or metadata if they reveal sensitive organizational details.

## 7. Threat Model and Exploitable Paths

| Exploited Entry | Movement Path | Potential Impact | Primary Defenses |
| --- | --- | --- | --- |
| SSRF in web Pod | Pod → node IP:10250/metadata | Management access or identity leak if endpoint is misconfigured | Egress controls, host firewall, metadata hardening, URL validation |
| Pod granted **`nodes/proxy`** | Pod → API server → kubelet | Access node features via API proxy | Least-privilege RBAC, audit Node subresources |
| Container has runtime socket | Unix socket → daemon/runtime | Create/edit containers, mount host, or manipulate node | Forbid socket mounts, Pod Security/admission |
| HostPath to kubelet PKI | Read node cert/private key | Impersonate node when credentials are exposed | Forbid sensitive hostPath, file ACLs, incident rotation |
| Anonymous kubelet API | Unauthenticated → admin endpoint | Data leak or actions if authorization is also lax | Anonymous disabled, Webhook authz, firewall |
| Unverified kubelet serving cert | Monitoring client accepts spoofed endpoint | MITM, exposure of data/credentials in transit | CA/SAN validation, never use insecure TLS |
| Overly broad node bootstrap/CSR approval | Fake or misnamed node identity | API requests under invalid node permissions | Approver policy, CSR audit, Node authorizer/NodeRestriction |
| `hostNetwork` + `privileged` | Pod close to node network/privileges | Bypasses standard container isolation | Pod Security Restricted/Baseline, reviewed exceptions |
| Compromised node | Attacker controls host OS | Impacts co-resident Pods and local identities | Node pool isolation, reprovisioning, credential rotation |

**Important:** “potential” in these scenarios does not mean port 10250 always allows dangerous actions. Real impact depends on authentication, authorization, TLS, network reachability, Kubernetes permissions, and kubelet version. Defensive labs use simulations and permission checks, never exploiting real endpoints.

## 8. Baseline for Securing Kubelet on the Node

A secure-leaning kubelet configuration includes:

- Run HTTPS management only on the required secure port; **`readOnlyPort: 0`**.
- **`authentication.anonymous.enabled: false`**.
- **`authentication.webhook.enabled: true`** when validating bearer tokens via the API server.
- **`authorization.mode: Webhook`** to check permissions via SubjectAccessReview; verify version-specific behavior.
- Client/serving certificates with proper CA, SANs, rotation lifecycle, and governed approval.
- Allow only the control plane, metrics, and approved ops tools to reach the kubelet port.
- Never expose kubelet credentials or runtime sockets via `hostPath`/privileged containers.
- Audit and monitor config changes, certificate expiration, and unauthorized connection attempts.

### 8.1. Educational `KubeletConfiguration` Fragment

~~~yaml
# Illustrates security-relevant fields; NOT a complete configuration
# and MUST NOT overwrite kubelet files on production nodes.
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
readOnlyPort: 0
authentication:
  anonymous:
    enabled: false
  webhook:
    enabled: true
authorization:
  mode: Webhook
rotateCertificates: true
~~~

Remaining fields such as **`authentication.x509.clientCAFile`**, `clusterDNS`, cgroup driver, feature gates, eviction, kubelet serving TLS, and certificate paths may be managed by kubeadm/distributions/providers. **Never paste fragments directly into live node files:** preserve existing config, change management, and compatibility checks. **`rotateCertificates`** applies to the kubelet client certificate; serving certificates follow a separate issuance process and policy.

On kubeadm or managed Kubernetes systems, configuration may come from other resources, startup flags, or node images. Identify the **source of truth** before making changes.

### 8.2. Valid TLS Certificates Instead of Disabling Verification

If a metrics collector reports kubelet TLS verification errors, investigate:

1. Is it connecting to the right node IP/DNS?
2. Does the serving certificate include matching SANs?
3. Are the CA chain and expiration valid?
4. Was the kubelet serving CSR approved under policy?
5. Does the firewall permit the legitimate metrics source?

**Never use options like `--kubelet-insecure-tls` in production just to make monitoring green**, because it skips HTTPS endpoint identity verification and introduces MITM risk.

### 8.3. Kubelet AuthN and AuthZ Must Be Reviewed Independently

Strong authentication paired with overly broad authorization remains risky, and vice versa. Review with two separate checklists:

- **Who can authenticate?** Node/client certificate CA, bearer tokens via webhook, anonymous disabled.
- **What can that identity do?** `nodes/proxy`, metrics/stats/log/pod subresources, Node authorizer, RBAC, and version-specific request authorization behavior.

This is a **policy audit**, not probing sensitive APIs from an unauthorized Pod network.

## 9. Restricting Network Paths to Kubelet and Host Management

### 9.1. Pod-to-Pod NetworkPolicy Does Not Cover All Host Paths

Standard Kubernetes NetworkPolicy primarily describes L3/L4 Pod ingress/egress. Behavior for Pod ↔ node traffic, `hostNetwork`, node-local DNS, service DNAT, and host-originated flows can vary by CNI and topology.

**Never claim `default-deny` egress blocks kubelet** unless verified on the actual CNI/node. Traffic from a Pod to its hosting node or host endpoints may follow special rules or exceptions. NetworkPolicy also **does not** block a Unix socket already mounted into a Pod.

### 9.2. Multi-Layer Protection Model

~~~mermaid
flowchart LR
    WORK["Application Pod"] --> NP["CNI Pod egress policy"]
    NP --> FW["Node firewall / VPC security group / host endpoint policy"]
    FW --> K["Kubelet secure API"]
    K --> AUTH["TLS + authentication + authorization"]
    API["Kubernetes API server"] -->|allowed path| FW
    MON["Authorized metrics"] -->|allowed path| FW
    RUNTIME["CRI socket"] --> FS["Host filesystem permissions + no hostPath"]
~~~

Separate controls by layer:

- **Network:** only the API server and managed metrics collectors may reach kubelet HTTPS by source, port, and interface.
- **Identity:** callers are authenticated properly, certificate chains validated, and tokens verified.
- **Authorization:** only required endpoints/subresources are permitted.
- **Host:** file ACLs, LSM, node lifecycle, and socket permissions; never expose these paths to apps.
- **Workload:** Pod Security/admission blocks regular workloads from `hostNetwork`, `hostPID`, `privileged`, `hostPath`, and sensitive Linux capabilities.
- **Cloud:** IMDS/metadata hardening and workload identity; restrict tokens and node roles.

### 9.3. Node Management Network

A common design separates CIDRs/security groups for Kubernetes control plane, nodes, monitoring, and workload egress. Never expose kubelet HTTPS, metrics ports, or unauthenticated admin dashboards to the Internet. For self-managed nodes, update host firewalls via managed automation; for managed clusters, configure through cloud APIs/settings rather than out-of-band manual node edits.

**Never use `0.0.0.0/0:10250`** or open kubelet to the entire Pod CIDR by default. If a metrics collector needs access, allowlist sources by network identity and verify corresponding API permissions.

### 9.4. The Metadata Endpoint Is Not the Kubelet API

Many clouds provide an instance metadata endpoint (often reachable at **`169.254.169.254`**). Depending on cloud configuration, it can serve node identity data or credentials. Although it is not kubelet, it is a critical identity/management surface to protect from untrusted Pods.

- Prefer workload identity/Pod identity bound strictly to specific ServiceAccounts.
- Minimize the node IAM role; never grant read access to all buckets/secrets to the instance profile.
- Enable cloud metadata hardening such as token-required IMDS settings and hop-limit constraints where appropriate.
- Test Pod → metadata paths on your real CNI/test nodes; never assume a single `ipBlock` NetworkPolicy blocks every host-local path.
- Mitigate SSRF in apps: URL allowlists, redirect/IP validation, and blocking arbitrary requests to link-local/private IPs.

## 10. Pod Security and Node Credential Isolation

### 10.1. Standard Pods Need Zero Node Privileges

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-no-node-access-example
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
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
~~~

This is an educational Pod sample, not a complete production configuration. In production, pin scanned/signed image digests, apply NetworkPolicy, configure resources/cgroups, and avoid mounting ServiceAccount tokens unless the app needs the API.

**Note:** **`automountServiceAccountToken: false`** prevents automatic token mounting, yet is not a standalone control against calling the API or metadata; egress controls and RBAC are still required. If users permitted to create Pods can re-enable token mounting or add `hostPath`, admission policies and Pod creation limits are essential.

### 10.2. Pod Security Standards

**Baseline** and **Restricted** profiles block many ways to break node boundaries, such as privileged containers, host namespaces/`hostPath`, and disallowed capabilities. **Restricted** enforces stricter controls such as non-root execution, blocking privilege escalation, and appropriate seccomp profiles.

However, Pod Security Admission does not guarantee kubelet ports are firewalled or node tokens are safe. Combine:

1. Pod Security Admission labels/namespace policies.
2. Additional admission engines covering sensitive host paths, service accounts, images, and hostPorts.
3. RBAC limiting Pod creation/updates, exec/port-forward, Secret reads, and policy changes.
4. Node hardening and network segmentation via CNI/cloud.

For infrastructure/monitoring DaemonSets that genuinely require `hostPath` or `hostNetwork`, isolate them in dedicated namespaces/node pools with owners, auditing, and strict exception policies. Never switch an entire cluster to privileged mode to satisfy one monitoring requirement.

### 10.3. Node Trust Point

A node co-locating multiple standard Pods does not provide strong machine-level boundaries between them. Node root can access substantial local data and operations; therefore, for particularly sensitive multi-tenant workloads, consider dedicated node pools, sandboxed runtimes, VM-based isolation, and strict secret/identity policies.

## 11. Lab A — Verifying RBAC Permissions Without Calling the Kubelet API

**Objective:** create a test ServiceAccount permitted only to read Pods in its own namespace. Verify Pod reads succeed while Secret access, exec, and **`nodes/proxy`** are denied. This is an **API server authorization check**, not probing a live kubelet.

**Prerequisites:** a test cluster, permission to create namespaces/ServiceAccounts/Roles/RoleBindings, and permission to **`impersonate`** a ServiceAccount to use **`--as`**. If you lack impersonation permission, ask an admin to run the check through approved processes; never request broad privileges or extract ServiceAccount tokens as a workaround.

**Scope:** use namespace **`kubelet-boundary-lab-006`** only if not owned by anyone else. Cleanup deletes the entire namespace; never run it if unrelated resources exist there.

### 11.1. Prepare the Namespace and Minimal Account

~~~bash
kubectl create namespace kubelet-boundary-lab-006

kubectl -n kubelet-boundary-lab-006 create serviceaccount pod-reader-006

kubectl -n kubelet-boundary-lab-006 create role pod-read-local \
  --verb=get,list \
  --resource=pods

kubectl -n kubelet-boundary-lab-006 create rolebinding pod-read-local-binding \
  --role=pod-read-local \
  --serviceaccount=kubelet-boundary-lab-006:pod-reader-006
~~~

These commands create a namespaced **Role** granting only `get`/`list` on Pods in this namespace—no Secrets, nodes, or admin subresources. The **RoleBinding** binds the specific namespaced ServiceAccount.

Inspect the created objects:

~~~bash
kubectl -n kubelet-boundary-lab-006 get serviceaccount pod-reader-006
kubectl -n kubelet-boundary-lab-006 get role pod-read-local -o yaml
kubectl -n kubelet-boundary-lab-006 get rolebinding pod-read-local-binding -o yaml
~~~

### 11.2. Positive Test: In-Scope Permissions

~~~bash
kubectl auth can-i get pods \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

kubectl auth can-i list pods \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006
~~~

**Expected:** both commands return **`yes`**. This proves the intended Pod-read grant; it does not prove an app is running or calling the API from inside a Pod.

### 11.3. Negative Tests: Disallowed Secret, Exec, and Node Access

~~~bash
# Must not read Secrets in the lab namespace.
kubectl auth can-i get secrets \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

# Must not open exec sessions in Pods.
kubectl auth can-i create pods/exec \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

# Must not proxy through Kubernetes API to node/kubelet.
kubectl auth can-i get nodes/proxy \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

# Must not read Pods in another namespace.
kubectl auth can-i get pods \
  --namespace=default \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006
~~~

**Expected:** all return **`no`** under the Role/RoleBinding just created in a clean test cluster. If any returns **`yes`**, inspect ClusterRoleBindings or broad group grants adding unintended permissions.

**Important:** if `kubectl` returns **`Forbidden: cannot impersonate`** or another tool error, **do not** treat it as a “no” result. That error means the identity running the lab lacks impersonation permission and an authorized admin must verify. Never grant yourself `cluster-admin` or extract bearer tokens to bypass this requirement.

### 11.4. Expected Results Matrix

| Check | Expected | If Unexpected |
| --- | --- | --- |
| `get`/`list` pods in lab namespace | **`yes`** | Check RoleBinding, namespace, identity |
| `get` secrets in lab namespace | **`no`** | Audit additional Roles/ClusterRoleBindings |
| `create` pods/exec in lab namespace | **`no`** | Audit exec/attach grants and admission |
| `get` nodes/proxy | **`no`** | Investigate immediately: `nodes/proxy` is highly sensitive |
| `get` pods in `default` namespace | **`no`** | Check cluster-scoped grants beyond lab Role |

In real environments, run these checks under a documented audit principal with impersonation rights. Never alter production ServiceAccount permissions just to test.

### 11.5. Scoped Cleanup

~~~bash
# ONLY if this namespace was created by this lab and holds no other users' resources.
kubectl delete namespace kubelet-boundary-lab-006
~~~

This removes the ServiceAccount/Role/RoleBinding inside the lab namespace **without** touching kubelets, nodes, ClusterRoleBindings, or cluster certificates.

## 12. Lab B — Simulating a Management Endpoint to Test NetworkPolicy

**Objective:** verify that a Pod **simulating an admin endpoint** can have ingress restricted strictly to an approved Pod. This lab **never opens or calls kubelet's real port 10250**. It measures CNI Pod-to-Pod enforcement; its results cannot be used to claim host/node management traffic is blocked.

**Prerequisites:** a test cluster supporting and **enforcing NetworkPolicy ingress**, with permissions to create namespaces, Pods, Services, and NetworkPolicies. On some clusters, a CNI without policy support accepts the YAML without blocking traffic; the negative test will expose that.

### 12.1. Prepare Three Test Pods

Use a dedicated namespace **`node-access-netlab-006`**, verifying it contains no unrelated resources:

~~~bash
kubectl create namespace node-access-netlab-006
~~~

Save the YAML below as **`mock-endpoint-006.yaml`** in a lab directory outside the learning repository:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: fake-admin
  namespace: node-access-netlab-006
  labels:
    app: fake-admin
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /tmp/www
          printf 'mock-management-only\n' > /tmp/www/index.html
          exec httpd -f -p 8080 -h /tmp/www
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      ports:
        - name: http
          containerPort: 8080
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: fake-admin
  namespace: node-access-netlab-006
spec:
  type: ClusterIP
  selector:
    app: fake-admin
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Pod
metadata:
  name: ops-client
  namespace: node-access-netlab-006
  labels:
    role: ops
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: app-client
  namespace: node-access-netlab-006
  labels:
    role: application
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Practical note:** this example uses BusyBox's **`httpd`** applet present in many BusyBox builds. If your image lacks **`httpd`**, `fake-admin` may CrashLoop; check logs and swap in an approved HTTP test image—never enable `privileged` to fix it. In production, pin scanned/signed image digests and add resource limits and appropriate liveness/readiness probes.

~~~bash
kubectl apply -f mock-endpoint-006.yaml

kubectl -n node-access-netlab-006 wait --for=condition=Ready \
  pod/fake-admin --timeout=90s

kubectl -n node-access-netlab-006 wait --for=condition=Ready \
  pod/ops-client --timeout=90s

kubectl -n node-access-netlab-006 wait --for=condition=Ready \
  pod/app-client --timeout=90s

kubectl -n node-access-netlab-006 get pod,service -o wide
~~~

If baseline Pods are not Ready or the Service has no endpoints, fix that before evaluating NetworkPolicy.

### 12.2. Baseline: Without Policy, Both Clients Connect

~~~bash
kubectl -n node-access-netlab-006 exec ops-client -- \
  wget -q -T 3 -O - http://fake-admin:8080/

kubectl -n node-access-netlab-006 exec app-client -- \
  wget -q -T 3 -O - http://fake-admin:8080/
~~~

**Expected:** both print **`mock-management-only`**. Never target real kubelet ports, node IPs, or node credentials.

### 12.3. Allow Only `role=ops` to Connect

Save as **`allow-ops-only-006.yaml`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-ops-can-access-mock
  namespace: node-access-netlab-006
spec:
  podSelector:
    matchLabels:
      app: fake-admin
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: ops
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f allow-ops-only-006.yaml
kubectl -n node-access-netlab-006 describe \
  networkpolicy only-ops-can-access-mock

# Positive test.
kubectl -n node-access-netlab-006 exec ops-client -- \
  wget -q -T 3 -O - http://fake-admin:8080/

# Negative test: request from app-client must be blocked.
kubectl -n node-access-netlab-006 exec app-client -- \
  sh -ec '
    if wget -q -T 3 -O /dev/null http://fake-admin:8080/; then
      echo "FAIL: unapproved client can reach mock management endpoint"
      exit 1
    else
      echo "PASS: unapproved client denied"
    fi
  '
~~~

**Expected:** **`ops-client` PASS**, **`app-client` denied**. If both fail, check DNS/Service/HTTP process. If both succeed, investigate CNI enforcement, Pod labels, namespace policies, and the network dataplane; **`kubectl apply` succeeding does not prove the policy is active**.

### 12.4. Limits of This Test

This tests ingress policy for a **simulated Pod** on port **8080**, not kubelet on the node, not `hostNetwork`, and not the metadata endpoint. Protecting real kubelet requires host firewalls, identity, kubelet authn/authz, and verification on authorized test nodes. Never write a report claiming “kubelet is blocked” based solely on Lab B.

A Pod could still be created with label **`role=ops`** if users can freely choose labels in the namespace. Production must restrict Pod create/modify rights or use trusted admission/identity; truly sensitive APIs also need endpoint authentication and authorization.

### 12.5. Cleanup

~~~bash
# Only clean up the lab namespace you created, never someone else's namespace.
kubectl delete namespace node-access-netlab-006
~~~

Do not modify kubelet configuration, grant **`nodes/proxy`**, or alter host firewalls in this lab.

## 13. Read-Only Audit Checklist on Authorized Managed Nodes

This section is for platform/infra admins inventorying **test nodes or nodes they are authorized to manage**, never commands to run from untrusted Pods. Depending on distro and systemd, kubelet paths may vary.

### 13.1. Inventory Ports and Processes

~~~bash
# Only on authorized audit nodes; never scan other nodes.
sudo ss -lntp | grep -E ':(10250|10255)[[:space:]]' || true

# Observe service state if the node uses systemd.
sudo systemctl status kubelet --no-pager
~~~

If **10255** is listening, evaluate why the legacy read-only port is enabled. Never disable it straight on production without identifying dependent components and a rollback runbook. Port 10250 listening is not a flaw by itself if only valid sources can reach it and kubelet TLS/authn/authz are configured properly.

### 13.2. Check File Modes/Owners Without Printing Credentials

~~~bash
# Inspect file metadata only; DO NOT cat kubeconfig/private key files.
sudo stat -c '%a %U:%G %n' /etc/kubernetes/kubelet.conf

sudo stat -c '%a %U:%G %n' /var/lib/kubelet/pki

# Paths may not exist on some distributions.
# If absent, consult the platform's source of truth.
~~~

Never run **`cat`**, **`grep`**, or **`base64`** on private key files to paste into tickets. Audits should record **whether permissions are restricted**, path type, and approved owner—never credential values. PKI directories should typically be readable only by root/kubelet or authorized admin groups.

### 13.3. Cross-Check Kubelet Configuration

On self-managed nodes using a kubelet config file, platform teams can inspect the config path referenced by the service manager and verify fields:

| Setting | Security Expectation |
| --- | --- |
| `readOnlyPort` | **0** |
| `authentication.anonymous.enabled` | **`false`** |
| `authentication.webhook.enabled` | **`true`** if token webhook authentication is deployed |
| `authorization.mode` | **`Webhook`** per cluster baseline |
| TLS serving cert | Trusted root CA, matching SANs, unexpired |
| Kubelet client cert | Rotation active, Node identity matches node |
| Network access to 10250 | Control plane and approved metrics only |
| Host secret/socket mounts | Not mounted into regular workloads |
| Node OS / kubelet patches | Within patching policy, audited on change |

If the distribution supplies kubelet config via ConfigMaps, node images, or provider APIs, inspect the governed configuration and avoid editing files directly. Never treat a sample config as proof of live state.

### 13.4. Inspect CSR Events and RBAC from the API Server

~~~bash
# Read-only observation commands requiring corresponding cluster-scope rights.
kubectl get csr

# Describe only a specific CSR already identified by the admin.
kubectl describe csr CSR_NAME

# Evaluate permissions of a known audit principal or ServiceAccount.
kubectl auth can-i get nodes/proxy

# View Node status without pulling node secrets.
kubectl get nodes -o wide
~~~

**`CSR_NAME`** is a placeholder. For pending CSRs, verify `signerName`, requester, usages, node identity, and valid provisioning evidence before approving. Never wildcard-approve all CSRs. Reading CSRs may display certificate request data; restrict log access and keep sensitive output off public channels.

## 14. Monitoring and Detecting Node Boundary Violations

### 14.1. Key Data Sources

| Source | Signals to Watch | When to Investigate |
| --- | --- | --- |
| Kubernetes API audit | `nodes/proxy`, `pods/exec`, CSR create/approve, RBAC changes | Unapproved principal using node permissions |
| Kubelet logs | AuthN/AuthZ failures, client cert/serving TLS errors, restarts, anomalous requests | Spikes in 401/403, unexpected client source IPs |
| Node firewall/CNI flow logs | Pod/IP traffic to node 10250, SSH, admin ports | App workloads trying to reach node management |
| Kubelet certificate monitoring | Near expiration, rotation failures, anomalous CSRs | A node stops getting new certs or shows wrong identity |
| Container runtime logs | Operations not initiated by kubelet/platform | Mounted/abused sockets, unfamiliar containers |
| Pod admission logs | Denied `privileged`/`hostNetwork`/`hostPath` | Workloads attempting boundary bypass |
| Cloud audit/metadata logs (if available) | Anomalous identity use, requests via node role | Pods/runners abusing metadata credentials |
| Node integrity signals | `kubelet.conf`/PKI modified outside change windows | Tampered credentials or node compromise |

**Privacy note:** logs can contain URLs, hostnames, ServiceAccount identities, and sensitive metadata. Never enable debug logging that exposes raw bearer tokens, private keys, or Secret contents. Restrict log access and retention.

### 14.2. Example Alerts

- A normal app principal is unexpectedly granted **`nodes/proxy`**, **`nodes/log`**, or broad node subresource permissions.
- A new CSR arrives from an identity/node name outside the node provisioning inventory.
- Kubelet's read-only port is re-enabled after a rollout.
- A metrics collector switches to disabling TLS verification.
- An application Pod mounts **/etc/kubernetes**, **/var/lib/kubelet**, **/run/containerd**, or the Docker socket.
- Normal workload Pods begin connecting across many node IPs or the metadata endpoint.
- Node certificates change outside rotation schedules, or Node authorizer/NodeRestriction is disabled in a control-plane change.

Compare against baselines for system DaemonSets, autoscalers, CNI, CSI, and metrics agents to minimize false positives.

## 15. Troubleshooting: Never Enable `privileged` or Disable TLS to Fix Errors

| Symptom | Common Causes | Safe Investigation |
| --- | --- | --- |
| `metrics-server` cannot scrape kubelet metrics | Serving CA/SAN mismatch, network/firewall, permissions, or version | Check logs, TLS chain, node IP, RBAC, 10250 allowlist |
| Kubelet API returns 401 | Missing/invalid credentials or authn mode | Check authn config, TokenReview/webhook, certificate |
| Kubelet API returns 403 | Authenticated but unauthorized | Check SAR/RBAC/Node subresources; never grant wildcards |
| Connection to node 10250 times out | Firewall, routing, CNI, host endpoint policy, or kubelet not listening | Check from admin side/flow logs; never open `0.0.0.0/0` |
| Node `NotReady` after editing kubelet config | Kubelet failed to start, bad file/flags, lost API contact | `systemctl`/`journal` on managed node, planned rollback |
| Rotation CSR stuck `Pending` | Approver policy, signer, identity, or SAN mismatch | `kubectl get/describe csr`, node provisioning evidence |
| Pod blocked because Pod Security rejects `hostPath` | Workload requests privileges inappropriate for namespace | Redesign app, use official APIs, or seek reviewed exception |
| Lab B policy exists yet unapproved Pod connects | CNI does not enforce, wrong labels, another policy allows | Inspect packet path, CNI logs, re-test |
| SA in Lab A can read `nodes/proxy` | Another Role/ClusterRoleBinding grants it | Audit effective RBAC, remove excess grant via change process |
| `hostNetwork` disabled yet Pod reaches metadata | Node-local/cloud metadata path or other egress | Host firewall/IMDS policy and platform-specific tests |
| Port 10255 closed yet logs still leak | API path or overly broad `nodes/log`/`proxy` grants | RBAC, kubelet HTTPS authn/authz, audit access paths |

**Never treat “monitoring is green again” as justification** for disabling TLS verification, enabling anonymous auth, granting `cluster-admin`, or mounting the CRI socket into an agent.

## 16. Incident Response Runbook When Kubelet Credentials or Host Management May Be Exposed

**Scenario:** alerts indicate an app Pod attempted to reach a node admin endpoint; subsequently, requests appear using a node identity, or a kubelet credential file was exposed via `hostPath`.

1. **Confirm the alert source:** record Pod UID, namespace, node, ServiceAccount, image digest, source/destination IPs, port, timestamp, and related logs. Distinguish blocked requests from succeeded ones.
2. **Contain proportionally:** restrict traffic for the suspected workload and pause rollouts; if signs of node compromise appear, coordinate with platform to isolate or cordon/drain the node per IR runbook. Never destroy evidence by immediately wiping all Pods/volumes.
3. **Identify the path:** Kubelet HTTPS, Kubernetes API proxy, CRI socket, `hostPath`, kubeconfig, cloud metadata, or SSH? Each has a distinct revocation path.
4. **Assess credentials:** determine which certificates/tokens/roles may be exposed, their lifetimes, Node authorizer/RBAC scope, and anomalous usage. Never upload private keys/tokens when asking for analysis.
5. **Cut off access:** block endpoints at the firewall, remove excess RBAC (especially `nodes/proxy`), stop `hostPath`/socket mounts, and revoke tokens/certificates or reprovision the node per platform capability.
6. **Investigate the node:** if host root compromise is suspected, treat co-resident Pods/Secrets and the container runtime as potentially impacted; check integrity and avoid reusing an uncleaned node as-is.
7. **Recover:** reprovision the node via trusted provisioning, rotate node/client/serving credentials and potentially exposed Secrets, verify Node authorizer/NodeRestriction, and redeploy workloads from verified images.
8. **Verify:** re-run RBAC negative tests, verify firewall rules on 10250 and admin ports, confirm zero anomalous socket mounts, verify `metrics-server` uses valid TLS, and confirm node Ready/Pod health pass.
9. **Post-incident review:** preserve audit evidence, determine root cause, add detection rules, and assign owners to any exceptions.

**Never just rotate a certificate and declare the node clean if the node OS was compromised.** An attacker still on the node can steal the new credentials and keep affecting co-resident Pods. Safe remediation usually requires validating or replacing the node before trusting fresh credentials.

## 17. Exception Policy for System Agents

Some DaemonSets (CSI/CNI, monitoring, security agents) genuinely require `hostNetwork`, `hostPath`, `hostPID`, or elevated privileges. That necessity does not make exceptions automatically safe.

Every exception must define:

1. **Owner:** team responsible for maintenance, on-call, and audits.
2. **Technical justification:** why standard APIs, standard metrics endpoints, or a separate node agent cannot meet the need.
3. **Explicit scope:** namespace/ServiceAccount, node pool, exact `hostPath`, read-only paths wherever possible, and minimal capabilities.
4. **Strong identity:** scanned/signed image digest, allowed registry, workload identity, RBAC, and admission controls.
5. **Isolation:** dedicated nodes or network policies, separated from untrusted Pods.
6. **Expiration and review:** ticket, expiration date, and rollback conditions.
7. **Evidence:** staging tests, logs, monitoring, and an IR plan if the agent is compromised.

For instance, a tool needing only **node metrics** must never receive the **CRI socket**, all of **/var/lib/kubelet**, or **`nodes/proxy`** when a narrower metrics endpoint/role suffices. Verify the exact minimum permissions for your specific Kubernetes version and metrics collector.

## 18. Kubelet and Node Identity Control Checklist

### Kubelet Endpoint

- [ ] Read-only port **10255** disabled (**`readOnlyPort: 0`**) and verified on nodes.
- [ ] Kubelet HTTPS open only to required control plane/metrics/ops sources, never the Internet.
- [ ] Kubelet anonymous authentication disabled; token webhook/certificates controlled.
- [ ] Webhook authorization or platform-supported authz model enabled and verified.
- [ ] Clients validate serving certificate CA/SAN/expiry; TLS verification never disabled.
- [ ] Kubelet configuration has a managed source of truth, review, and rollback plan.

### Node Credentials and API Permissions

- [ ] `kubelet.conf`, client private keys, serving keys, and bootstrap configs have tight ACLs/ownership and are never exposed to Pods.
- [ ] Client credential rotation, serving certificate lifecycle, and CSR approvals have clear owners.
- [ ] Node authorizer/NodeRestriction configured properly per distribution.
- [ ] Roles/ClusterRoles/Bindings do not grant **`nodes/proxy`** or excess wildcards to apps/CI.
- [ ] Application ServiceAccounts hold strictly needed rights; token automount disabled when unused.
- [ ] API audit monitors CSRs, `nodes/proxy`, exec/portforward, and cluster RBAC changes.

### Host, Network, and Runtime

- [ ] Docker/containerd/CRI sockets and kubelet PKI are never mounted into apps.
- [ ] Admission/Pod Security blocks `privileged`, `hostNetwork`, `hostPath`, and `hostPID`/`hostIPC`.
- [ ] Host firewalls/VPC/CNI host endpoint controls protect node admin/SSH/metrics ports.
- [ ] Metadata endpoints are hardened and node IAM roles minimal; apps use workload identity.
- [ ] NetworkPolicy limits for Pod-to-node traffic verified on the real CNI; never assume `default-deny` suffices alone.
- [ ] Sensitive workloads considered for dedicated node pools or sandboxes.

### Drills and Operations

- [ ] Positive tests for valid access and negative tests for `nodes/proxy`/Secrets/exec are documented.
- [ ] Mock endpoint ingress policy verified enforced by CNI with flow evidence.
- [ ] Alerts configured for legacy ports, wildcard RBAC, socket `hostPath`, expiring certs, and unfamiliar node connections.
- [ ] Runbooks exist for node isolation, credential rotation/revocation, Secret review, reprovisioning, and rollout.
- [ ] Unverified items are explicitly marked **UNKNOWN/BLOCKED**, never marked PASS without evidence.

## 19. Capstone Exercise: Application SSRF and Node Exposure

**Context:** a cluster runs an API that fetches user-supplied URLs. An audit discovers the API Pod attempted connections to the node management port, the app ServiceAccount has a ClusterRoleBinding granting **`nodes/proxy`**, `metrics-server` disables TLS verification because the kubelet certificate has an invalid SAN, and a DaemonSet mounts all of **/var/lib/kubelet** via `hostPath` to read logs. The team requires keeping the system running while tightening escalation paths.

**Tasks:**

1. Trace Pod → node IP, Pod → API server → `nodes/proxy` → kubelet, and Pod/DaemonSet → `hostPath`; specify controls at each path.
2. Distinguish a blocked TCP connection error from 401 and 403 responses; never claim access succeeded without evidence.
3. Inventory RBAC and remove `nodes/proxy` from the app ServiceAccount under a reviewed change plan; re-verify with **`kubectl auth can-i`**.
4. Propose fixing the kubelet serving certificate and CA/SAN for `metrics-server` without insecure TLS.
5. Design log/metrics collection that avoids mounting all of kubelet PKI/pods or the runtime socket; if `hostPath` remains needed, apply controlled exceptions.
6. Propose appropriate host firewall and metadata hardening alongside negative tests on an authorized staging node.
7. Design an incident response plan if kubelet client credentials were actually copied: isolate, rotate, reprovision, review Pod secrets, and audit the API.
8. Prepare a sign-off checklist for service owners, platform, and security.

### Acceptance Rubric

| Criterion | Required Evidence |
| --- | --- |
| Boundary map | Separately identifies API server, kubelet, runtime socket, node, and metadata |
| Least privilege | App no longer holds `nodes/proxy`, Secret reads, or exec if unneeded |
| Valid TLS | Valid kubelet serving cert with verification kept enabled |
| Networking | Host/VPC firewall in place, CNI behavior verified, admin ports locked down |
| Node credentials | File ACL/rotation/CSR/Node authorizer intact, no sensitive `hostPath` |
| Positive tests | Legitimate app and monitoring continue functioning |
| Negative tests | App cannot use node privileges or reach unauthorized mock endpoints |
| Response readiness | IR runbook, audit evidence, rollback, and node replacement ready |

### Self-Check Questions

1. How do kubelet HTTPS port 10250 and read-only port 10255 differ in purpose and protection?
2. Why cannot kubelet **authentication** and **authorization** substitute for each other?
3. What risk does **`nodes/proxy`** introduce when granted to an app that only needs to read a ConfigMap?
4. Do **Node authorizer** and **NodeRestriction** completely protect a root-compromised node?
5. Is a read-only `hostPath` mount to **/var/lib/kubelet/pki** safe because it is read-only? Why or why not?
6. Why must kubelet client certificates be distinguished from kubelet serving certificates?
7. Why does a `default-deny` Pod egress NetworkPolicy not automatically prove kubelet/metadata are blocked?
8. Why should **`--kubelet-insecure-tls`** never be used just to silence `metrics-server` errors?
9. In Lab A, if **`cannot impersonate`** appears, does that prove the ServiceAccount lacks `nodes/proxy`?
10. After discovering exposed node credentials, why may replacing the node be necessary rather than merely rotating the certificate?

## 20. References and Key Takeaways

**Official documentation for version and configuration verification:**

- Kubernetes — Kubelet authentication/authorization: https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/
- Kubernetes — Kubelet Configuration API: https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/
- Kubernetes — Node authorization: https://kubernetes.io/docs/reference/access-authn-authz/node/
- Kubernetes — NodeRestriction admission: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction
- Kubernetes — RBAC authorization: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/

**Key takeaways:**

- **Kubelet is a node administration component, not an application API.** Its HTTPS port, node permissions, and runtime socket require defense in depth.
- **Node credentials can grant reach beyond a single Pod.** Never mount kubelet kubeconfigs/certificates, `/var/lib/kubelet`, or CRI sockets into normal workloads.
- **`nodes/proxy` is a sensitive permission.** Grant only the minimum required subresources and audit ServiceAccounts and ClusterRoleBindings.
- **Kubelet requires proper TLS, authentication, and authorization;** disable the read-only port and anonymous access, and never use insecure TLS to bypass certificate errors.
- **Pod NetworkPolicy does not replace host firewalls and node hardening.** Node endpoints, `hostNetwork`, metadata, and Unix sockets need dedicated protection.
- **Verify with repeatable tests:** RBAC positive/negative tests, policy-protected mock endpoints, read-only audits, and credential-exposure runbooks—never probe or exploit live kubelets.
