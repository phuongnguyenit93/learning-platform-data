# Securing the Kubernetes Control Plane Endpoint: Controlling Access, Identity, and Administrative Privileges

Within the **Kubernetes Network Security** chapter of module **SECURITY_NETWORK_SECURITY**, the **control plane endpoint** is one of the cluster's most critical boundaries. It is typically the address administrators, automation systems, kubelets, and authorized components use to communicate with the **Kubernetes API server (`kube-apiserver`)**. The endpoint may be published via DNS and a load balancer, reside on a private network, or expose a public address protected by TLS, authentication, and strict access policies.

If an attacker obtains sufficient permissions to call the Kubernetes API, they can read Secrets, create or modify workloads, alter NetworkPolicies, create ClusterRoleBindings, inspect logs, or abuse features like **`exec`, `attach`, and `port-forward`** to expand access. Conversely, a cluster with a completely private API server can still be compromised if a kubeconfig or service account token leaks, RBAC is overly broad, or cloud administrative permissions are misconfigured.

Therefore, **securing the control plane endpoint does not mean simply closing port 6443**. You must simultaneously protect **network reachability, DNS/TLS trust, authentication, authorization, admission, workload/control-plane trust boundaries, auditing, resilience, and cloud provider accounts**.

After completing this lesson, you will be able to:

- Diagram connectivity paths to the **Kubernetes API server** and distinguish the endpoint from **etcd, kubelet, controller manager, and scheduler**.
- Evaluate **public endpoint, public endpoint with allowlists, private endpoint, and hybrid access** models.
- Design protections for **TLS certificates, CA trust, server names, kubeconfigs, user/OIDC identities, and service account credentials**.
- Apply **least-privilege RBAC**, admission controls, and separation between Kubernetes administrative privileges and cloud infrastructure privileges.
- Understand the limits of **Security Groups, NSGs, VPC firewalls, Kubernetes NetworkPolicy, private DNS, VPNs, bastions, and API gateways** regarding the endpoint.
- Build **audit trails, metrics, rate/concurrency controls, HA, and incident-response playbooks** for the control plane.
- Verify access paths using **read-only `kubectl`, cloud networking evidence, and positive/negative tests** without probing unauthorized systems.

## 1. What Is the Control Plane Endpoint Really?

In Kubernetes, the **API server** provides the HTTPS interface to the Kubernetes API. Operations such as creating Pods, listing Namespaces, updating Deployments, granting RBAC roles, or reading cluster resources mostly pass through the API server. Other control-plane components also use the API server to read and update desired cluster state.

~~~mermaid
flowchart TB
    H["Administrator / kubectl"] --> E["DNS + TLS endpoint / LB"]
    C["CI/CD + automation"] --> E
    W["Authorized kubelets / agents"] --> E
    E --> A["kube-apiserver"]
    A --> T["Authentication"]
    T --> Z["Authorization / RBAC / webhook"]
    Z --> M["Admission policies and validation"]
    M --> S["Kubernetes resources / etcd via API server"]
    A -. "Audit events / metrics" .-> O["SOC / SRE"]
    S -. "Desired state" .-> R["Controllers / workloads"]
~~~

This is a **logical flow**: authentication, authorization, and admission operate according to Kubernetes rules and request types; not every request passes through admission identically. In particular, read operations differ from create/update operations during admission.

### 1.1. The API Server Differs from Other Components

| Component | Role | Network Security Focus |
| --- | --- | --- |
| **`kube-apiserver`** | Cluster API gateway; handles requests, validates identity/permissions, interacts with cluster state | Endpoint TLS, network ingress, authn/authz, audit, availability |
| **`etcd`** | Cluster state store, potentially holding Secret data | Never public; client/peer TLS, IAM, backups, encryption at rest |
| **`kubelet`** | Node agent managing assigned Pods/containers | Separate Kubelet API and authn/authz; never expose to unknown sources |
| **`kube-controller-manager`** | Executes control loops | API access rights, leader election, credentials, configuration |
| **`kube-scheduler`** | Assigns Pods to nodes based on state and policies | API access rights, scheduling integrity |
| **Cloud controller / CSI / CNI agents** | Connects API to cloud/network/storage infrastructure | Service identity, RBAC, IAM, credential boundaries |
| **Admission webhooks** | Inspects or mutates resources at admission time | TLS, availability, policy scope, timeouts, webhook failure mode |

A cluster with a well-secured API server still faces severe risk if **etcd or kubelet endpoints are exposed**. However, those are **related surfaces**—never mistake every control-plane port for the API server endpoint.

### 1.2. Endpoint Address and Port

- On self-managed clusters, the Kubernetes API server commonly serves HTTPS on **TCP 6443** per common defaults and guides.
- On managed Kubernetes services, clients may connect to an **FQDN on TCP 443** or a provider-assigned port; the address behind it may be a provider-managed load balancer/infrastructure.
- **Never infer port numbers from component names.** Check the **kubeconfig server URL, provider cluster endpoint settings, and effective network policies**.
- Endpoints may be reachable via **IPv4, IPv6, private DNS, public DNS, VPNs, or private links** depending on provider and architecture.

A sample kubeconfig may declare:

~~~yaml
# Illustrative sample — fictional domain, not a live login kubeconfig.
apiVersion: v1
kind: Config
clusters:
  - name: learning-cluster
    cluster:
      server: https://k8s-api.example.test:6443
      certificate-authority-data: BASE64_CA_CERTIFICATE_PLACEHOLDER
contexts:
  - name: learning-context
    context:
      cluster: learning-cluster
      user: demo-identity
current-context: learning-context
users:
  - name: demo-identity
    user: {}
~~~

This is **not a valid credential**. Real environments require an approved authentication method under `user`. The **`server`** field merely tells the client where to send requests; it does not prove the endpoint is trusted or the user is authorized.

## 2. Threat Model: What Happens If the API Server Is Abused?

### 2.1. Assets to Protect

1. **Kubernetes API access**: read/write permissions across resources and subresources.
2. **Kubeconfigs, tokens, client certificates, and OIDC identities**: credentials granting API entry.
3. **RBAC objects**: Roles, ClusterRoles, RoleBindings, ClusterRoleBindings, and equivalent governance rights.
4. **Workload deployment integrity**: protecting Pods, Deployments, DaemonSets, Jobs, and admission configs from tampering.
5. **Secrets and service account tokens**: sensitive data and access to downstream systems.
6. **Control-plane availability**: ensuring the cluster continues scheduling workloads and recovering from faults.
7. **Audit evidence**: proving who changed what, under which identity, from where, and when.
8. **Cloud/IAM boundary**: permissions to create/modify cluster endpoints, control-plane network access, node roles, and keys.

### 2.2. Where Can an Attacker Start?

| Entry Point | Risk | Primary Controls |
| --- | --- | --- |
| **Internet-reachable endpoint** | TLS/HTTP scanning, credential stuffing, or exploiting API/proxy bugs | Patching, network allowlists/private access, authn/authz, rate/DoS protection |
| **Leaked kubeconfig** | Abusing leaked credentials/tokens/certs or wrong contexts to call API | File protection, short-lived auth, revoke/rotate, auditing |
| **Compromised CI runner** | Abusing pipeline service identity / `cluster-admin` | Workload identity, least-privilege RBAC/IAM, scoped tokens |
| **Compromised Pod** | Abusing mounted service account tokens or network routes to API server | Minimal RBAC, token projection, Pod hardening, enforced egress policy |
| **Over-privileged Cloud IAM role** | Altering endpoint access or obtaining cluster access via provider integration | Least-privilege cloud IAM, MFA/JIT, approvals, auditing |
| **Compromised Bastion/VPN** | Combines private API network path with admin credentials | PAM/MFA, device posture, session logging, segmentation |
| **Abused admission webhook** | Admitting non-compliant resources or breaking workload creation | Restrict webhook edits, policy review, TLS, HA |
| **Aggregated API/extension** | Additional API surface and service trust boundary | Audit APIServices/webhooks/backend identities and routing |

**A network allowlist is not authentication.** An allowed IP could belong to shared NAT, a compromised jump host, or a hijacked CI runner. Conversely, **RBAC does not replace network controls** when low-level floods exhaust the edge before identity evaluation.

### 2.3. Three States to Distinguish

- **Reachable**: client can complete TCP/TLS to the endpoint.
- **Authenticated**: API server verifies a caller identity via a configured mechanism.
- **Authorized**: that identity is permitted to execute the requested verb on the resource/subresource in scope.

A successful HTTPS connection **does not prove** permission to list Secrets; a **`401`** proves the request failed authentication in context while confirming the endpoint is reachable; a **`403`** usually shows the request reached authorization evaluation, subject to specific semantic cases visible in logs.

## 3. Paths to the Control Plane Endpoint

Before designing firewalls, identify **source types, DNS, IPs, ports, return paths, and which actors genuinely require the API**.

~~~mermaid
flowchart LR
    A["Admin device"] --> V["VPN / ZTNA / private access"]
    V --> D["Private DNS / network path"]
    D --> E["Kubernetes API endpoint"]
    C["CI runner"] -->|Authorized network + identity| E
    N["Node / kubelet"] -->|Managed/internal path| E
    P["Pod / service account"] -->|Cluster Service / endpoint path| E
    E --> S["API authentication + authorization"]
    E -. "Audit/telemetry" .-> O["SOC"]
~~~

**A single FQDN can resolve differently** from an external laptop, a bastion, a VPN client, and an in-cluster Pod. Document the live path for every source.

### 3.1. Essential Flow Matrix

| Source | Connectivity Need | Security Conditions |
| --- | --- | --- |
| **Admin laptop** | `kubectl` read/change per duties | Managed device, MFA/IdP, private/ZTNA path if chosen, least privilege |
| **Emergency / break-glass operator** | Recovery when IAM/IdP/network fails | Heavily guarded credentials, JIT/procedure, audited and tested periodically |
| **CI/CD runner** | Deploy approved resources | Dedicated runner identity, narrow RBAC, short-lived tokens, logs |
| **Node / kubelet** | Register and sync workloads | Node cert/credential, designed node-to-API path, Node authorizer |
| **System controllers / operators** | Watch/reconcile authorized state | Dedicated ServiceAccount, namespace/resource RBAC, avoid blanket `cluster-admin` |
| **Application Pod** | Only if genuinely calling Kubernetes API | Minimal ServiceAccount, automount only when needed, egress controls |
| **Partner / unmanaged host** | Normally no need to call control plane | Excluded from allowlists/network paths, zero credentials |

### 3.2. North–South vs. East–West for the API Server

In a cluster, admin traffic to the API may arrive externally into the control plane, while kubelet/Pod traffic reaches the API over internal/management networks. **Never assume a single firewall rule covers both.**

When locking down the control plane endpoint to a set of **admin public IPs**, verify whether **node/CI/control-plane internal paths** remain independent. In managed Kubernetes, internal traffic often uses separate provider-managed endpoints or mechanisms. Toggling public/private settings can impact node registration, operators, webhooks, and DNS.

## 4. Public Endpoint, Private Endpoint, and Hybrid Access

### 4.1. Deployment Models

| Model | Access Path | Benefits | Risks / Conditions |
| --- | --- | --- | --- |
| **Authenticated public endpoint** | Internet reaches TLS endpoint per network policy | Easy remote admin across networks; less VPN dependence | Wide reachable surface; demands patching, strong auth, rate/DoS controls |
| **Public endpoint + authorized source ranges** | Public IP/FQDN restricted to approved IP/CIDR ranges | Shrinks network surface | Shared NAT IPs, roaming admins, shifting CI egress, provider-specific coverage |
| **Private endpoint** | Private paths only via VPC/VNet, VPN, peering, transit, ZTNA, or bastion | Eliminates Internet reachability; aids segmentation | DNS/routing, private access, recovery paths, CI runner placement, HA dependencies |
| **Hybrid / dual access** | Separate public and private paths with distinct policies | Supports migrations or availability use cases | Easy to introduce bypasses or inconsistent IPs/policies |

**Private does not mean Zero Trust**: a compromised machine inside a private network holding an over-privileged token can still call the API. Conversely, a public endpoint does not equal compromise when strong authentication/authorization are enforced, though network exposure is higher.

### 4.2. Public Endpoint with Allowlists

When configuring allowlists, consider:

1. **Actual source IP at enforcement:** users behind VPNs, NAT, CGNAT, or corporate proxies may present unexpected egress IPs.
2. **CI/CD runners:** hosted runners often rotate IPs; never open `0.0.0.0/0` just to keep pipelines green.
3. **IPv4/IPv6:** if the endpoint is dual-stack, allowlists must cover both address families by design.
4. **Access from nodes or control-plane components:** verify how the provider routes internal connections before narrowing rules.
5. **Failover:** adding/removing admin IPs requires change management to avoid permanent holes.

Treat an IP allowlist as a **surface-reduction layer**, while identity, MFA, RBAC, and auditing remain mandatory.

### 4.3. Private Endpoints and DNS

A private endpoint requires **reachable private addressing, accurate DNS, valid routes, and permitted firewall flows**:

~~~text
Admin laptop
   |
   | Managed VPN / private network / ZTNA
   v
Private DNS resolves k8s-api.example.test -> private endpoint address
   |
   | Route over approved private link
   v
Control plane TLS endpoint
   |
   +-- Authn / Authz / Audit
~~~

Typical failures:

- **DNS resolves a public IP** after public access was disabled.
- Laptop connects to VPN yet **lacks routes** to the control-plane subnet/CIDR.
- Firewalls allow forward TCP 443 while **return traffic** routes asymmetrically.
- Corporate proxies attempt **TLS interception**, breaking trust chains and causing client rejections.
- Private DNS exists in the VPC/VNet, yet **on-prem resolvers** fail to forward properly.
- Network ACLs or cloud endpoint policies differ when failing over across regions/zones.

Never fix TLS errors by **skipping certificate verification**. Fix DNS, CA trust, network routes, or the official endpoint.

### 4.4. Bastion, VPN, and ZTNA

A bastion or management workstation centralizes administrative entry. However, bastions are **high-value targets** because they combine private network reachability with potential credentials.

Effective controls:

- **MFA/PAM/JIT access**, device posture checks, host hardening, and individual logins.
- **No shared `cluster-admin` kubeconfig** sitting on bastions for all users.
- **Session auditing** and restrictions on copying secrets.
- Strict segmentation of **bastion → Kubernetes API**, preventing bastions from reaching unrelated backends or databases.
- Tested **break-glass paths** for VPN/IdP/DNS outages.

## 5. TLS and Server Identity: The Endpoint Must Be Verified

The Kubernetes API server is normally accessed over **HTTPS/TLS**. Clients must validate the API server's certificate chain and **server identity** matching the target endpoint.

### 5.1. Role of CA and SAN in kubeconfig

A kubeconfig typically stores the **server URL** alongside trust data for the API server, such as **`certificate-authority-data`** or a path to an approved CA certificate. Some integrations inject equivalent trust stores.

**A validly signed certificate whose FQDN/IP mismatches the server URL** is still rejected. When placing endpoints behind new load balancers or private DNS, verify the **serving certificate SAN** covers every hostname/IP clients validate.

### 5.2. Why Never to Use `insecure-skip-tls-verify`

Disabling TLS verification:

- Prevents clients from verifying they are talking to the **intended API server**.
- Risks leaking tokens and client auth material to spoofed endpoints if traffic is redirected.
- Masks private DNS, cert chain, SAN, or CA-rotation issues.
- Leaves a silent vulnerability if the kubeconfig enters CI pipelines.

**The right fix** repairs trust anchors, certificates, endpoint names, or routing; never leave `insecure-skip-tls-verify` as a long-term "fix."

### 5.3. Client Certificates and Serving Certificates Have Distinct Roles

| Certificate | Presented By | Checked By | Purpose |
| --- | --- | --- | --- |
| **API serving certificate** | API server / LB TLS termination | `kubectl`, `kubelet`, automation clients | Authenticates the server being called |
| **Client certificate** (if configured) | User / agent / kubelet client | API server authn chain | Authenticates a client identity |
| **etcd client/peer certificates** | Authorized components calling etcd | etcd servers/peers | Secures state-store links; never replaces Kubernetes RBAC |
| **Webhook serving certificate** | Admission/authorization webhook server | API server | Secures webhook extension points |

Never reuse the API server certificate to sign leaf certificates. **Private keys** must remain tightly controlled; CA keys demand stricter lifecycles and permissions than workload keys.

### 5.4. Certificate Rotation

In self-managed clusters, inventory **API server serving certs, CA trust, client certs, kubelet PKI, and endpoint aliases**. Managed control planes typically automate provider cert issuance/renewal, yet operators remain responsible for kubeconfigs, identities, endpoint/network policies, and self-deployed certs.

Safe process:

1. Identify issuer/CA, SANs, validity, and client trust anchors.
2. Issue/rotate certs smoothly without breaking HA API server replicas.
3. Verify **kubeconfig clients, node registration, CI runners, and monitoring**.
4. Ensure proper **overlap/rollout** periods when rotating CAs or trust anchors.
5. Monitor certificate expiration and TLS error spikes.

## 6. Authentication: Who Is Calling the Kubernetes API?

Network reachability and TLS server validation merely deliver the request to the **right API server**. Next comes **client authentication** via cluster-configured mechanisms.

### 6.1. Common Mechanisms

| Mechanism | Identity Established | Typical Risks | Controls |
| --- | --- | --- | --- |
| **OIDC / external IdP** | Human or automation identity via trusted claims | Leaked sessions/tokens, wrong group mappings, slow offboarding | MFA at IdP, token TTL, claim policies, RBAC mapping |
| **Exec credential plugin** | `kubectl` runs a binary to fetch tokens per config | Malicious kubeconfig executes arbitrary code on user's machine | Trust only approved kubeconfigs/plugins, file permissions, integrity |
| **X.509 client certificate** | Identity/groups from cert per CA/authn policy | Long-lived certs, leaked private keys, hard revocation without strategy | Key custody, TTL/rotation, scoped trust, RBAC |
| **ServiceAccount token** | Namespace/service-account identity | Unneeded token mounts, broad RBAC, compromised Pods | Projected/short-lived tokens, audience/TTL, least privilege |
| **Webhook authentication** | Identity supplied by external authenticator | Authenticator lacks HA, trust/bypass errors | TLS, audit, HA, strict identity mapping |
| **Cloud IAM-integrated auth** | Cloud principal mapped to Kubernetes identity per provider | Overly broad cloud roles, wrong cluster access mappings | Least-privilege IAM + Kubernetes RBAC, conditional access |

Never mistake the **user name label in a kubeconfig** for the identity trusted by the API server. An arbitrarily named kubeconfig context can hold tokens or certs for a completely different account; verify the **actual credential and identity returned by authentication**.

### 6.2. MFA and Short-Lived Credentials

For human administrators, prefer **central IdP/MFA and managed access lifecycles** where supported:

- Departing or role-changing personnel lose **access promptly**.
- Never distribute **static admin tokens** via chat, repos, or tickets.
- Use **short-lived access**; protect refresh credentials under security policy.
- Maintain a **break-glass process** that does not depend solely on a downed IdP.
- Preserve **individual user attribution** on every action; avoid shared "admin" accounts.

Enabling MFA on the VPN alone does not ensure strong API auth: a **leaked CI token** can still call the API over permitted paths.

### 6.3. ServiceAccount Tokens in Pods

Pods access the Kubernetes API via **ServiceAccounts**. Modern clusters typically mount **projected, bounded tokens** with explicit audiences and expiration rather than legacy infinite Secret tokens.

Audit:

1. Does the Pod **genuinely need the Kubernetes API**?
2. Does its ServiceAccount hold **minimal RBAC**?
3. Should **`automountServiceAccountToken`** be disabled on the Pod or ServiceAccount when API access isn't needed?
4. Do tokens carry tight **audiences/expirations** and rotate per platform?
5. Can the Pod read another workload's token via volumes or host mounts?
6. When a Pod/namespace is deleted or compromised, what is the **credential revocation and session response** path?

**Disabling automount** reduces needless token exposure, yet **does not replace** controlling Pod creation, Secret reads, volume mounts, `exec`, or node credentials.

### 6.4. Anonymous Authentication

An API server can assign requests an **anonymous identity** depending on config; authorization still governs what that identity can do. Never bind **`system:anonymous` or `system:unauthenticated`** to roles capable of reading sensitive data or modifying resources.

Some health/discovery endpoints behave differently across versions and configs; **never toggle settings blindly** in ways that break cluster components. Instead, audit **effective policies** and guarantee zero sensitive privileges for anonymous identities.

## 7. RBAC: API Reachable Does Not Mean Request Allowed

**Role-Based Access Control (RBAC)** is Kubernetes' primary authorization mechanism. It evaluates permissions by **verbs, `apiGroups`, `resources`/subresources, `resourceNames`, and namespace/cluster scope**.

### 7.1. Namespace Roles vs. ClusterRoles

| Object | Role |
| --- | --- |
| **Role** | Permissions scoped within a single namespace |
| **RoleBinding** | Binds a Role or ClusterRole to subjects within a namespace |
| **ClusterRole** | Permissions for cluster-scoped resources, non-resource URLs, or reusable across namespaces |
| **ClusterRoleBinding** | Binds a ClusterRole to subjects cluster-wide |
| **Subject** | Authenticated User, Group, or ServiceAccount |

A ClusterRoleBinding granting **`cluster-admin`** to a CI ServiceAccount is dangerously broad. Even if the CI runner uses a private endpoint, compromising its credential grants cluster-wide control.

### 7.2. Example Read-Only Namespaced Role

~~~yaml
# Sample for lab namespace demo-observe; do not deploy out of scope.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-viewer
  namespace: demo-observe
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-deployment-viewer
  namespace: demo-observe
subjects:
  - kind: ServiceAccount
    name: readonly-observer
    namespace: demo-observe
roleRef:
  kind: Role
  name: deployment-viewer
  apiGroup: rbac.authorization.k8s.io
~~~

This example **creates no ServiceAccount**, grants no access to Secrets or Pods, and disallows editing Deployments. It is an illustrative policy. Real pipelines may require narrow rollout rights; list exact needed operations rather than using wildcards.

### 7.3. Dangerous Permissions Beyond `cluster-admin`

Inspect carefully:

- **`get`/`list`/`watch secrets`**: exposes namespace credentials.
- **`create`/`update` pods, deployments, jobs, daemonsets**: launches workloads and accesses service identities/mounts per cluster policy.
- **`pods/exec`, `pods/attach`, `pods/portforward`**: expands interactive access to workloads and network tunnels.
- **`create`/`update rolebindings`/`clusterrolebindings`** or `bind`/`escalate`: privilege escalation risks if unconstrained.
- **`impersonate`** users/groups/serviceaccounts: lets callers act under another identity within granted bounds.
- **`nodes/proxy` and proxy/aggregation subresources**: inspect impact on nodes and proxied backend services.
- **Creating tokens via `serviceaccounts/token`**: mints tokens for permitted ServiceAccounts per API/policy.
- **Authorization webhook configs, admission policies, CRDs/APIServices**: alters enforcement layers or introduces new API surfaces.

Not every one of these rights guarantees privilege escalation in every cluster, yet they create **high-impact paths** that must be assessed alongside Pod Security, admission, node rights, IAM, and trust boundaries.

### 7.4. Kubernetes NetworkPolicy Does Not Replace RBAC

NetworkPolicy restricts **Pod traffic** when enforced by the CNI. It **is not** a firewall automatically blocking public/private API server endpoints, and often does not govern **`hostNetwork`/control-plane endpoints** as people assume.

Conversely, RBAC can forbid **`delete secrets`**, yet cannot stop a compromised client from flooding the edge with TCP connections lacking network/load protections.

## 8. Admission: Control Layer After Authentication and Authorization

**Admission controllers** validate or mutate resource requests at the API server per Kubernetes rules and operation types. They help block unsafe deployments, yet **do not replace RBAC**.

### 8.1. Key Controls

| Control | Target | What to Understand |
| --- | --- | --- |
| **Pod Security Admission** | Pod Security Standards by namespace labels/policy | Restricts privileged mode, host namespaces, unsafe capabilities per policy/mode |
| **ValidatingAdmissionPolicy** | Validates resource conditions per version capability | Requires managing rules, params, `matchConditions`, and failure handling |
| **Validating/Mutating webhooks** | External services inspecting/mutating admission requests | TLS, authz, network reachability, timeouts, policy updates/HA |
| **ResourceQuota / LimitRange** | Namespace resource usage | Bounds workload size/count; does not replace API anti-DoS |
| **Image/supply-chain checks** | Deployed admission extensions/engines | Defines trusted registries, signatures, and exception reviews |

### 8.2. Fail-Open vs. Fail-Closed Is an Operational Risk Decision

If a webhook **times out**, depending on `failurePolicy`, admission requests are either **allowed through** or **rejected**. Each carries tradeoffs:

- **Fail-closed:** preserves policy enforcement when webhooks fail, yet can block deploys, scaling, and incident recovery.
- **Fail-open:** keeps deployments flowing, yet risks admitting unvalidated resources.

Classify **critical security checks**, webhook availability, namespace scopes, caches/fallbacks, and incident procedures rather than applying one uniform mode everywhere.

### 8.3. Webhook Network Dependency

The API server must reach configured webhook endpoints. In private managed control planes, webhooks running in Pods or external services require exact **routes, DNS, TLS certificates, and firewall/security group rules**.

A healthy public API endpoint **does not prove admission webhooks are healthy**. `kube-apiserver` may answer requests yet time out calling webhooks, breaking creates/updates. Verify two directions:

1. **Client/CI/node → Kubernetes API endpoint**.
2. **Kubernetes API server → admission/authentication/authorization webhooks** and their dependencies.

## 9. Sensitive Paths Inside the Kubernetes API

Not all API calls carry equal risk. Listing Deployments differs vastly from **`exec` into a Pod**, opening **`port-forward`**, altering a **`ClusterRoleBinding`**, or deploying a privileged container.

### 9.1. `exec`, `attach`, and `port-forward`

- **`pods/exec`** executes commands inside containers with process privileges.
- **`pods/attach`** attaches to interactive container stdio streams.
- **`pods/portforward`** tunnels to a Pod port through the Kubernetes API/kubelet path without requiring a direct client-to-Pod IP route.
- **`kubectl proxy`** opens a local HTTP proxy to the API server on an operator's machine; binding it broadly or without controls creates unintended API exposure.

These capabilities demand dedicated authorization and auditing. In particular, **`port-forward` can defeat assumptions like "laptops have no direct route to Pods"** because connections tunnel via the Kubernetes API.

### 9.2. API Aggregation and CRDs

Kubernetes extends via **CustomResourceDefinitions (CRDs)** and **API aggregation (`APIService`)**. These add resource types or backend APIs with their own authorization, TLS, availability, and code-security requirements.

Never grant permission to modify `APIService`, cluster-wide admission webhooks, or CRDs to application teams simply because they deploy apps in a namespace.

### 9.3. Kubelet API Differs from Kubernetes API Server

Kubelets expose node-level interfaces. Securing the API server **does not automatically block direct Kubelet endpoints** if node networks/firewalls are misconfigured. Independently secure the node management plane, Kubelet authn/authz, certificates, and cloud/host firewalls.

### 9.4. etcd and Encryption at Rest

**etcd** can store sensitive Kubernetes state, particularly when Secrets lack expected protections. Even a private API server endpoint fails to protect data if etcd client/peer interfaces are exposed to unauthorized actors.

Enforce **etcd mTLS, private network isolation, encrypted backups, strict host/RBAC access, and Kubernetes encryption at rest where required**. Encryption at rest never replaces securing network endpoints and credentials.

## 10. NetworkPolicy, Cloud Firewalls, and Segmentation

### 10.1. Which Control Enforces Where?

| Layer | Can Control | Does Not Guarantee |
| --- | --- | --- |
| **Cloud firewall/SG/NSG** | IP/CIDR/port traffic to network interfaces/endpoints within provider scope | Kubernetes verbs, RBAC, or API server identity |
| **Private endpoint / VPC/VNet routing** | Which networks can route to the API endpoint | What users on the private network are authorized to do |
| **VPN / ZTNA / bastion** | Which devices/identities have admin paths | Protection against leaked CI/Pod tokens or over-broad Pod RBAC |
| **Kubernetes NetworkPolicy** | Pod ingress/egress by labels/`ipBlock`/ports if CNI enforces | All `hostNetwork`/control-plane paths or workload identity |
| **API server authn/authz** | Which user/group/service account can call verbs/resources | Complete elimination of L3/L4 floods/DoS |
| **Admission / policy engine** | Whether resource creates/updates comply with policy | Preventing read-authorized users from leaking data via read APIs |
| **Pod egress firewall/policy** | Which endpoints a Pod can connect to within enforcement scope | Securing mounted tokens or DNS identity alone |

**NetworkPolicy behavior for Pod-to-API traffic** depends on the CNI, endpoint path, kube-proxy/service routing, `hostNetwork`, and enforcement scope. Never claim a single NetworkPolicy rule blocks all control-plane access across every cluster.

### 10.2. Pod-to-API Egress

Pods often call the Kubernetes API via **`kubernetes.default.svc`** (Service IP) or another configured endpoint. If a workload does not need the API:

- Minimize **RBAC and disable token automount**.
- Evaluate **egress policies** targeting the Kubernetes API Service IP/endpoint per deployed CNI.
- Check whether Pods can still hit **public/private API endpoints directly by alternate IP/DNS**.
- Avoid accidentally blocking **CoreDNS, CNI agents, monitoring, or CSI/controllers** that legitimately require the Kubernetes API.

**Pod NetworkPolicy is not the sole defense against token theft**; if an attacker extracts a token and calls the API from another reachable host, short-lived identities and revocation matter.

### 10.3. Egress from the API Server

The API server may initiate outbound calls to:

- Admission webhooks and aggregated API servers.
- Authn/authz webhooks or external integrations.
- etcd or provider-managed dependencies over separate networks.
- Metrics, tracing, or control-plane integration endpoints per platform.

Configurability of these paths varies by platform. Overly tight network rules can break **control-plane-to-workload** flows while protecting ingress. Build a bidirectional flow matrix.

## 11. Managed Kubernetes: EKS, AKS, and GKE

Cloud providers manage many control-plane components, yet **never relieve users of responsibility** for IAM, endpoint exposure, private connectivity, workload access, and logging. Exact capabilities vary by cluster mode, version, region, and provider policy; inspect live state before modifying settings.

### 11.1. Amazon EKS

In common EKS setups, endpoint access can be set to **public, private, or both**, with public CIDR restrictions and internal routing shaped by cluster/network settings.

Verify:

- Whether **public/private endpoint access** is enabled and which CIDRs are authorized.
- Whether admin/CI traffic uses **public DNS/egress or private VPC paths**.
- Which **AWS IAM principals** authenticate or map to cluster permissions via EKS access configuration.
- Whether **Kubernetes RBAC** combined with cloud IAM creates privilege escalation paths.
- Which **control-plane audit/API/authenticator logs** are enabled and exported to monitoring.
- Whether node groups, webhooks, DNS, and private access continue working after changes.

**Never assume disabling public access is zero-impact**: external runners or admins outside the VPC will lose connectivity without VPN/peering/transit/private DNS.

### 11.2. Azure Kubernetes Service (AKS)

AKS supports **API server public/private access** models and network-restriction features by version/tier, such as **authorized IP ranges, private clusters, and API server VNet integration** in matching configurations.

Verify:

- Whether the cluster exposes a public FQDN, private FQDN, or other variants in your setup.
- **Private DNS zones, VNet links, VPN/ExpressRoute, UDRs/NSGs/Azure Firewall** governing API traffic.
- **Microsoft Entra ID / integrated auth** and Kubernetes authorization modes.
- Whether runners, bastions, and VPN admins have matching **DNS + routes + TLS + identity**.
- Where **diagnostic settings, audits, and metrics** are exported.
- Whether control-plane-to-webhook/network paths stay open across firewall changes.

**Authorized IP ranges and private clusters** carry distinct scopes and behaviors; never treat them as direct drop-in equivalents without verification.

### 11.3. Google Kubernetes Engine (GKE)

GKE provides controls for endpoint access, authorized networks, private control-plane connectivity, and **DNS-based endpoint access** depending on cluster mode and enabled features.

Verify:

- Which endpoint types are available and actually enabled.
- Private/public access, **authorized networks, IAM/OIDC/Google identity**, Kubernetes RBAC, and related policies.
- Network paths among nodes/Pods, admins/CI, and the control plane, including **private connectivity and DNS**.
- Kubernetes audit logs, cloud control-plane audits, metrics, and retention.
- **VPC firewall rules, master/control-plane connectivity, and webhooks** on the running cluster.

Never apply **EKS subnet route tables + AWS SG** mental models blindly to GKE while ignoring GCP's distinct routing/firewall/endpoint model.

### 11.4. Compare Responsibilities Rather Than Menu Names

| Question | EKS / AKS / GKE Must All Answer |
| --- | --- |
| Is the endpoint publicly reachable? | Public path enabled/disabled, addresses/DNS, source restrictions |
| How do admins/CI reach the endpoint? | Public egress, private VPC/VNet, VPN/ZTNA/bastion |
| Who can authenticate? | Live IAM/IdP/credential integration |
| What rights follow authentication? | Kubernetes RBAC and active authorizers |
| How are resource mutations checked? | Admission webhooks/policies, Pod Security, governance |
| Where are control-plane logs stored? | Provider audit/log exports, retention, SOC |
| What happens if private DNS/VPN/provider APIs fail? | SLOs, runbooks, break-glass, HA |
| Is node/webhook/operator traffic secure? | Control-plane-to-node/workload paths, TLS, firewalls |

**Never evaluate security from a single checkbox `"Private cluster: true"`.** Audit the entire path, privilege model, and telemetry.

## 12. Self-Managed Kubernetes: Securing Listeners and HA API Servers

In self-managed clusters, operators directly manage **`kube-apiserver` processes, LBs/listeners, serving certs, etcd links, firewalls, audit policies, patches, and HA**.

### 12.1. HA Architecture

~~~mermaid
flowchart LR
    A["Admins / kubelets / controllers"] --> V["Approved private endpoint + TLS LB"]
    V --> S1["kube-apiserver A"]
    V --> S2["kube-apiserver B"]
    V --> S3["kube-apiserver C"]
    S1 --> E["Etcd cluster / protected network"]
    S2 --> E
    S3 --> E
    V -. "Health/connection metrics" .-> M["SRE/SOC"]
    S1 -. "Audit/security metrics" .-> M
    S2 -. "Audit/security metrics" .-> M
    S3 -. "Audit/security metrics" .-> M
~~~

**etcd quorum/member count is independent of API server replica count**; do not assume a diagram with three API servers mandates exactly three etcd nodes in every architecture.

### 12.2. Self-Managed Controls

1. **Bind/listen addresses** aligned with architecture; keep admin listeners off unapproved networks.
2. **TLS server certificates** with valid endpoint DNS/IP SANs and trusted CAs.
3. **Client authentication** avoiding broad anonymous access or shared static tokens.
4. **Authorization** via RBAC/Node/webhook policies, never permissive allow-all modes.
5. **Admission/security policies** governing resource mutations and workload integrity.
6. **Etcd endpoint isolation, mTLS, backup protection, and encryption at rest**.
7. **Audit policies, log forwarding, and metrics** supporting investigations.
8. **LB HA, health checks, rate/concurrency limits, and endpoint failover** per supported features.
9. **Patch/update strategy** for API server, OS, runtime, and extensions.
10. **Backup/restore and break-glass** tested in staging, not merely documented.

### 12.3. Do Not Place an Incompatible Proxy in Front of the Kubernetes API

Kubernetes clients rely on **HTTP request/response, watch streams, long-running connections, and connection upgrades** for certain APIs/subresources. If placing a reverse proxy or L7 WAF in front:

- Support Kubernetes API **HTTP streaming, connection upgrades, timeouts, and request/body sizes**.
- Preserve **TLS identity and client certificate authentication**, or carefully handle identity propagation if terminating TLS.
- Never log raw `Authorization` headers, kubeconfigs, or request bodies carrying Secrets.
- Avoid generic WAF rules that sever or false-positive on `watch`, `logs`, `exec`, or `port-forward`.
- Understand LB health checks relative to API server readiness.

**Adding a WAF does not replace** Kubernetes authn/authz; terminating TLS at a proxy shifts a critical trust boundary requiring rigorous engineering.

## 13. API Endpoint Availability and Resource Exhaustion

The control plane must preserve not only confidentiality and integrity, but also **availability**. API request floods, massive `list`/`watch` calls, expensive authorization/admission checks, webhook timeouts, or etcd degradation can stall the API server and disrupt cluster operations.

### 13.1. Load Sources

| Source | Potential Effect | Governance |
| --- | --- | --- |
| **Many GET/LIST/WATCH clients** | CPU/memory spikes, response encoding, watch-cache pressure | Client throttling, API Priority and Fairness, policy quotas |
| **Buggy retry loops in controllers** | Request storms when API/etcd slow down | Exponential backoff, sane client QPS/burst, fix controllers |
| **Slow admission webhooks** | Creates/updates hang or fail per `failurePolicy` | Webhook HA, timeouts, latency metrics, scoped matching |
| **Etcd latency / unhealthiness** | Slow API requests and consistency operations | Etcd HA, storage performance, backups, metrics |
| **Large API objects/requests** | Memory, parsing, admission, and storage pressure | Resource limits, API validation, request-size controls |
| **Unauthorized network floods** | TLS/connection/edge exhaustion prior to RBAC | Network ACLs, load/DoS controls, segmentation |
| **Node reconnect bursts** | Mass kubelet/client reconnects on control-plane recovery | HA/LB, network stability, restart/backoff policies |

### 13.2. API Priority and Fairness (APF)

Kubernetes provides **API Priority and Fairness** in supported versions to manage concurrency and queuing by request type and identity/classification, preventing **one class of requests from starving total capacity**.

However:

- APF **does not replace network ACLs or volumetric DDoS protection** in front of the apiserver.
- Protect critical requests such as **node/control-plane operations** against starvation.
- Misconfigured FlowSchemas or PriorityLevels can accidentally throttle essential workloads.
- Never tune thresholds arbitrarily to "boost throughput" when etcd or a webhook is the real bottleneck.

### 13.3. Watch Streams and Long-Running Requests

Kubernetes clients use **`watch`** to track resources over long-lived connections. Short total timeouts on proxies force controllers to reconnect continuously, amplifying load.

Conversely, lacking **connection/stream limits** allows long-lived connections to exhaust FDs and memory. Distinguish **idle timeouts, total deadlines, HTTP/2 streams, watch timeouts, and app cancellations** instead of applying one uniform timeout everywhere.

### 13.4. Availability Is Part of Security

An API server outage can prevent:

- Patching Deployments or rotating compromised Secrets on schedule.
- Operators pushing emergency remediation changes.
- New nodes registering, breaking autoscaling and rolling updates.
- Admission webhooks or controller loops functioning cleanly.

**Existing workloads may keep running temporarily**, yet never claim a cluster is healthy while the API server is down. Maintain recovery runbooks covering **quorum, backups, node operations, and kubelet behavior**.

## 14. Audit Logs: Knowing Who Called the API and What Happened

Kubernetes provides **auditing** to record API server activity per configured audit policies and backends. On managed clusters, enabling and exporting logs varies by provider.

### 14.1. High-Priority Events

| Event | Why It Matters |
| --- | --- |
| **Create/edit `ClusterRoleBinding`** | Changes cluster-wide permissions; can grant admin |
| **Alter `Role`/`RoleBinding`** | Expands namespace permissions |
| **Anomalous Secret reads/lists** | Signals credential access or misbehaving tooling |
| **`pods/exec`, `pods/attach`, `pods/portforward`** | Interactive workload access or tunneling to Pod ports |
| **Creating `privileged`/`hostNetwork` Pods** | Expands host/network attack surface |
| **Altering admission policies/webhooks** | Enables, disables, or weakens guardrails |
| **Updating admin ConfigMaps/Secrets** | Alters sensitive configurations |
| **Spikes in anonymous / 401 / 403 requests** | Misconfigured clients, scanning, or credential issues |
| **Cloud access-config changes** | Drift in public/private endpoints, authorized ranges, or IAM access |
| **Anomalous `APIService`/CRD changes** | Introduces new API surfaces or degrades API availability |

### 14.2. Audit Policies and Sensitive Data

Kubernetes audit rules support varying **detail levels**; capturing request/response bodies can record **Secrets or sensitive credentials**. Never log full bodies for all production requests without evaluating **data minimization, storage quotas, retention, and log RBAC**.

A balanced approach:

- Metadata-level events for broad activity monitoring.
- Higher detail for high-value administrative mutations, while **excluding sensitive payloads** appropriately.
- Forward logs to a backend enforcing **integrity, retention, and role-based access**.
- Also collect **cloud control-plane audit logs** for changes outside the Kubernetes API.

### 14.3. Correlate Across Layers

~~~text
Client IP / VPN session / CI runner
  -> Cloud firewall / LB / private endpoint flow
  -> Kubernetes API audit (user, groups, verb, resource, response)
  -> Admission webhook / policy outcome (if applicable)
  -> Controller / node / workload logs

Goal: link actor -> request -> authorization -> effect.
~~~

An audit entry showing **`system:serviceaccount:demo:deploy-bot`** does not identify which human triggered the CI job. Correlate **CI pipeline IDs, source commits, workflow approvers, and cloud IAM/session events**.

### 14.4. Sample Normalized Audit Event

~~~json
{
  "caseId": "K8S-CP-009",
  "timestamp": "2026-11-28T06:30:00Z",
  "cluster": "demo-cluster",
  "sourceCategory": "ci-runner",
  "user": "system:serviceaccount:demo:deploy-bot",
  "verb": "create",
  "resource": "deployments",
  "namespace": "demo",
  "responseCode": 201,
  "networkPath": "approved-private-access",
  "policyOutcome": "authorized-and-admitted",
  "requestCorrelationId": "req-demo-009",
  "secretMaterialRecorded": false
}
~~~

This is an **illustrative schema**, not native output generated automatically by Kubernetes. Fields like **`networkPath`, `policyOutcome`, and `secretMaterialRecorded`** require enrichment/correlation and are not emitted out of the box by every audit backend.

## 15. Threat Model: Typical Misconfigurations and Attack Paths

A hardened endpoint must defend against unauthorized access, post-authentication privilege abuse, availability degradation, and unapproved connectivity changes.

| Threat / Flaw | Impact Point | Potential Consequence | Controls and Evidence |
| --- | --- | --- | --- |
| **Unintended public API exposure** | Endpoint access / LB / firewall | Increases scanning, credential probes, or resource exhaustion | Endpoint inventory, authorized ranges, cloud audit, authorized external reachability checks |
| **Overly broad allowlist** | `0.0.0.0/0`, `::/0`, or shared NAT | Any routable source reaches the TLS endpoint | Strict source policies, IPv4/IPv6 tests, approvals, drift alerts |
| **Kubeconfig/token leaked in repo** | Dev laptop, CI artifact, backup | Anyone with network reachability calls API under leaked identity | Secret scanning, short TTL, revoke/rotate, auditing |
| **Malicious kubeconfig exec plugin** | Admin workstation | Executes arbitrary code when admin loads kubeconfig | Trusted origins, file reviews, signing/integrity, endpoint/credential controls |
| **`cluster-admin` granted to CI runner** | RBAC/IAM integration | Compromised CI controls entire cluster | Scoped Roles/Bindings, dedicated identities, pipeline approvals |
| **Unnecessary ServiceAccount token** | Pod filesystem/env | Compromised Pod gains an extra API credential | Disable automount when unused, minimal RBAC, projected tokens |
| **RBAC role escalation** | RoleBinding/ClusterRoleBinding or `bind`/`escalate` | Expands access beyond intended role | Least privilege, approvals, RBAC diffs, audit alerts |
| **Broad anonymous permissions** | API authn/authz | Reads/writes resources with zero credentials | Audit anonymous bindings, negative tests |
| **TLS validation disabled** | `kubectl`/SDK/kubeconfig | Accepts spoofed API endpoints and leaks credentials | CA/SAN verification, forbid insecure skip, PKI lifecycle |
| **Misconfigured private endpoint DNS** | Split DNS, VPN, resolvers | Hits wrong public endpoint or causes outage | DNS answers, route lookups, TLS identity, DNS change audits |
| **Misunderstood NetworkPolicy** | Pod-to-API egress / host networking | Pods reach API via alternate paths despite assumed block | CNI capability tests, enforce at right hop |
| **Admission webhook fail-open** | Resource create/update | Non-compliant workloads admitted silently | Failure-policy review, HA, policy logs, and tests |
| **Fail-closed webhook unavailable** | API write path | Cannot deploy, scale, or remediate | Webhook HA, timeouts, runbooks, controlled failover |
| **API server flood / watch churn** | APF/LB/etcd | Sluggish API, controller reconnect storms, recovery failure | APF metrics, rate/concurrency budgets, authorized load tests |
| **Expired API server certificate** | TLS ingress or LB | Clients fail endpoint validation | Expiry alerts, canary rotation, and rollback |
| **Exposed etcd/kubelet** | Adjacent control-plane surfaces | Compromises cluster state or nodes outside API policies | Private networks, TLS, host/cloud firewalls, access inventories |
| **Cloud IAM endpoint tampering** | EKS/AKS/GKE control-plane config | Toggles public/private access or bypasses admin path limits | Least-privilege IAM, config audits, IaC guardrails |
| **`port-forward`/`exec` abuse** | Kubernetes API subresources | Reaches Pods/services bypassing direct client routing | Subresource RBAC restrictions, audits, alerts |
| **Secret logging** | Audit policy, proxies, debugging | Leaks tokens, auth headers, or Secret bodies | Metadata-level logs, redaction, RBAC/retention |
| **Untested break-glass** | Recovery workflow | Locked out of cluster during IdP/DNS/VPN outages | Protected emergency credentials, drills, monitoring, approvals |

### 15.1. Distinguish Three Outcomes

- **Attack surface:** an endpoint is reachable or dangerous verbs are granted.
- **Policy violation:** a principal holds excessive rights, an allowlist opened improperly, or sensitive logs leaked.
- **Confirmed compromise:** evidence proves an authenticated/authorized actor performed unauthorized actions.

Never declare a cluster compromised merely because a public API completed a TLS handshake. Conversely, a leaked token—even without malicious audit events yet—demands **risk-proportionate investigation and rotation**.

## 16. Building a Layered Security Baseline

A security baseline divides into layered responsibilities:

~~~mermaid
flowchart TD
    P["1. Cloud IAM + Kubernetes administrators"] --> N["2. Public/private endpoint + DNS/route/firewall"]
    N --> T["3. TLS server validation + credential hygiene"]
    T --> A["4. Kubernetes authentication + RBAC"]
    A --> V["5. Admission/security policies + workload controls"]
    V --> D["6. API audit, cloud audit, network flow, monitoring"]
    D --> R["7. Rotation/incident response/HA/break-glass"]
~~~

| Layer | Minimum Requirements | Typical Owner |
| --- | --- | --- |
| **Cloud account / IAM** | Restrict endpoint edits, IAM access mappings, cluster config changes | Cloud platform / IAM |
| **Network ingress** | Only needed sources reach API; private paths where chosen; clear DNS/routes/IPv6 | Network platform / security |
| **TLS / PKI** | Server identity validation, CA trust, expiry monitoring | PKI / SRE |
| **Human / CI credentials** | MFA, short-lived access, JIT/conditional access, zero shared admin tokens | IAM / DevOps |
| **Kubernetes RBAC** | Least privilege by namespace/resource/verb; protect privileged subresources | Cluster security |
| **Admission / workload security** | Guardrails on elevated Pods, webhooks, image policies, and security standards | Platform / AppSec |
| **Audit / monitoring** | API request metadata, RBAC changes, cloud endpoint drift, error/latency metrics | SOC / SRE |
| **Recovery** | HA, backups, break-glass, runbooks, outage drills | SRE / Incident response |

### 16.1. Govern via Policy-as-Code

An illustrative policy document might look like:

~~~yaml
# Business control template, not an EKS/AKS/GKE or Kubernetes schema.
control_id: K8S-CONTROL-PLANE-009
cluster: "demo-cluster"
environment: "production"
endpoint:
  exposure: "private"
  approved_admin_paths:
    - "managed VPN / ZTNA"
    - "isolated CI runners in approved network"
  public_endpoint_allowed: false
  ipv4_and_ipv6_review_required: true
  dns_and_tls_validation_required: true
identity:
  human_admin: "federated IdP + MFA + JIT when supported"
  automation: "dedicated workload identity, short-lived credential"
  shared_admin_credentials: "not permitted"
authorization:
  default: "least privilege"
  cluster_admin: "break-glass or explicitly approved roles only"
  protect_sensitive_verbs:
    - "get/list/watch secrets"
    - "create/update rolebindings"
    - "pods/exec and pods/portforward"
admission:
  webhook_failure_mode: "review per policy severity"
  require_pod_security_baseline: true
observability:
  api_audit: "enabled and exported with data minimization"
  cloud_endpoint_changes: "alert"
  anonymous_or_denied_access_spikes: "alert"
  certificate_expiry: "alert"
recovery:
  private_access_outage: "documented and tested"
  break_glass: "limited, protected, audited"
owner: "Kubernetes Platform + Security"
~~~

Do not apply this snippet as a Kubernetes resource. **It is a checklist to translate into real policies** tailored to your provider, Kubernetes version, and IaC tooling.

### 16.2. Change Control

Require **security review and change control** for:

- Switching private endpoints to public or editing authorized IP/CIDR lists.
- Adding new admin hosts, CI runners, VPN routes, or trusted VPCs/VNets.
- Altering **`ClusterRole`, `ClusterRoleBinding`**, or high-privilege service accounts.
- Changing OIDC issuers, group claims, or cloud IAM cluster access entries/mappings.
- Adding/modifying **admission webhooks, `APIService`, or authorization webhooks**.
- Rotating **API server CA / serving certs** or changing endpoint DNS.
- Updating **control-plane audit policies**, log destinations, or retention.
- Tuning API Priority and Fairness, proxy timeouts/limits, or HA LBs.

**Successful Terraform/Helm/apply runs do not prove policies work properly.** Test the exact sources, identities, and verbs/endpoints being protected.

## 17. Inspecting the Kubernetes API Without Overwriting Configs

In operations, start with **read-only commands on authorized clusters**. You do not need privileged workloads, firewall edits, or auth-bypass attempts to assess endpoint posture.

### 17.1. Inspect Current Context and Endpoint

~~~bash
# Use only authorized kubeconfig/context.
kubectl config current-context

# View the server URL of the selected context.
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}'

# Check authentication/authorization for current identity.
kubectl auth can-i get deployments -n demo
kubectl auth can-i list secrets -n demo
kubectl auth can-i create clusterrolebindings

# Check API server reachability and status if authorized.
kubectl cluster-info
kubectl get --raw='/readyz'
~~~

**Never run `kubectl config view --raw` and paste output into tickets or chats**: raw output may contain **tokens, client keys, or auth secrets**. The commands above only verify the **active credential/context**, not that other users lack access.

### 17.2. Inspect RBAC Within Read Scope

~~~bash
# Read-only: requires list rights; never run on clusters you do not own.
kubectl get clusterroles
kubectl get clusterrolebindings
kubectl get roles -n demo
kubectl get rolebindings -n demo

# Check service account identities and policies in the namespace.
kubectl get serviceaccounts -n demo
kubectl get networkpolicies -n demo

# Inspect admission configs if authorized.
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
~~~

Seeing a ClusterRoleBinding named `admin` **does not tell you who actually holds privileges** without reading its `subjects` and `roleRef`. Never judge solely by object names.

### 17.3. Inspect API Extensions and Resource Pressure Signals

~~~bash
# Read resource lists only when authorized.
kubectl get apiservices
kubectl get customresourcedefinitions

# APF resources per Kubernetes version/capability.
kubectl get flowschemas
kubectl get prioritylevelconfigurations

# Node status; not full proof of API server HA.
kubectl get nodes -o wide
~~~

Commands returning **`Forbidden`** simply confirm RBAC is enforcing as designed, not a broken cluster. Never escalate a low-privilege account **just to run a read-only checklist**; ask an authorized operator to export **redacted metadata**.

### 17.4. Readiness Does Not Equal Complete Security

**`/readyz`** or `cluster-info` confirms serving readiness under specific checks, yet:

- Does not prove the endpoint is private or properly allowlisted.
- Does not audit RBAC across all principals.
- Does not verify audit logging is enabled or Secret-safe.
- Does not test routes for all nodes, CI, and webhooks.
- Does not test failover, cert expiry, or IdP outages.

Health checks are operational signals requiring **control-plane config + network paths + identity + auditing**.

## 18. Permitted TLS and Network Path Testing

### 18.1. Identify FQDN/Port and Verify Hostname

An authorized network probe can validate the TLS endpoint:

~~~bash
# Example using lab FQDN and CA; do not apply to other clusters.
# internal-k8s-ca.pem is an approved CA certificate file.
openssl s_client \
  -connect k8s-api.example.test:6443 \
  -servername k8s-api.example.test \
  -verify_hostname k8s-api.example.test \
  -verify_return_error \
  -CAfile internal-k8s-ca.pem
~~~

**`-servername`** sends SNI; **`-verify_hostname`** checks server identity; **`-CAfile`** supplies the expected trust anchor. If traffic traverses private DNS or proxies, run tests from that exact network zone. Never pass **`-k`/insecure** or disable server verification to "pass" a test.

### 18.2. Symptoms and Layers to Check

| Symptom | Possibilities to Examine | Evidence |
| --- | --- | --- |
| **DNS `NXDOMAIN` / unresolved** | Private zone, resolver forwarding, DNS link, bad record | DNS replies at admin/CI/node and DNS change logs |
| **TCP connect timeout** | Routes, SG/NSG/firewall, VPN, ACL, wrong endpoint IP | Effective routes, flow logs, approved source IP |
| **TLS unknown authority** | Wrong CA trust, kubeconfig for wrong cluster, TLS interception | Chain, issuer, fingerprint, kubeconfig CA metadata |
| **TLS hostname mismatch** | Wrong SAN/FQDN or client hitting different endpoint | Server URL, SAN, DNS, LB listener |
| **HTTP 401** | Missing or invalid credential | Authn logs, token expiry, IdP/session state |
| **HTTP 403** | Denied by authorizer/policy | User/group/verb/resource, RBAC/webhook logs |
| **API timeout after TCP/TLS succeeds** | Overloaded API server, slow etcd, failing admission webhook | Apiserver metrics, etcd, admission latency, APF |
| **`kubectl` fails only from laptop** | VPN/DNS/IdP/context/local kubeconfig | Laptop routes, VPN egress, local credential |
| **Nodes fail to register** | Node-to-API private path, cert/bootstrap, cloud ACL | Kubelet logs, node network path, API auth events |
| **CI fails post-private switch** | Runner outside private network, unresolved DNS, wrong token | CI source network, routes, endpoint flags, audit |

### 18.3. Network Paths Differ by Source

When testing a private endpoint, never test solely from one admin laptop on VPN. Test from:

1. **Managed admin devices over VPN/ZTNA**.
2. **Bastions/jump hosts in management subnets**.
3. **Real CI runners**, not an assumed co-located runner.
4. **Nodes/kubelets** if they rely on the modified endpoint.
5. **Control plane → webhook/service backends**, where provider observability allows.
6. **Backup regions / availability zones** and failover paths.

One source connecting cleanly does not prove the whole cluster survives a network change.

## 19. Case Study 1: Public Endpoint Opened Broadly After CI Change

### 19.1. Hypothetical Context

A production cluster uses a public Kubernetes API endpoint allowlisting only **VPN and CI runner public egress IPs**. After migrating CI to managed runners with rotating IPs, pipelines time out. An operator sets the endpoint CIDR to **`0.0.0.0/0`** to unblock deploys and forgets to revert it.

### 19.2. Evidence

| Signal | Observation | What to Determine |
| --- | --- | --- |
| **Cloud audit** | Actor changed authorized ranges from tight list to `0.0.0.0/0` | Was there a ticket/approval and effective timestamp? |
| **Endpoint config** | Public path reachable from anywhere | What is the current IPv4/IPv6 public exposure? |
| **CI logs** | Deploys succeeded after the change | Does not prove the change was safe |
| **API audit** | Uptick in `401`/`403` from unfamiliar sources | Scanning, misconfiguration, or suspicious probes? |
| **RBAC review** | CI identity holds broad cluster privileges | If CI token leaked, what is the blast radius? |
| **Flow/edge logs** | Higher request volume hitting API endpoint | Separate valid traffic from abuse |

Never assume **`0.0.0.0/0` alone means the cluster was compromised**; RBAC and identity checks may still have blocked every probe. Still, it is a **network surface expansion** requiring immediate policy remediation.

### 19.3. Recovery and Prevention

1. Record **change ticket, cloud principal, before/after endpoint settings, and timestamps**.
2. Determine **which egress IPs** CI runners actually use or whether **private runners / VPC connectivity** can be adopted.
3. Restore **restricted CIDRs or a private endpoint** per approved architecture without cutting emergency admin paths.
4. Audit **MFA/IdP, CI credential TTLs, and Kubernetes RBAC**; narrow CI permissions if overly broad.
5. Analyze API audit/flow logs across the exposure window for **unknown principals, unusual verbs, Secrets access, and RBAC edits**.
6. Add IaC/policy-as-code blocking **unapproved `0.0.0.0/0` and `::/0`** on public endpoints.
7. Run **positive tests** from runners/managed admins and **negative tests** from authorized out-of-allowlist sources.

**Lesson:** an availability fix for CI can silently break a security boundary. Build **stable private network access for automation**, never permanent public allow-alls.

## 20. Case Study 2: Leaked ServiceAccount Token Inside a Pod

### 20.1. Hypothetical Context

A web-data Pod needs no Kubernetes API access. Due to defaults, it mounts a service account token. The shared ServiceAccount holds broad namespace **`list Secrets` and `create Pods`** rights across Deployments. An attacker exploits an app flaw to read the container filesystem.

### 20.2. Why a Private Control Plane Alone Is Insufficient

From inside the cluster, the Pod can reach the API Service or private endpoint per configuration. If the token holds rights, **a private endpoint can be called from an untrusted in-cluster source even when Internet access is blocked**.

~~~mermaid
flowchart LR
    X["Compromised web Pod"] --> T["Mounted ServiceAccount token"]
    T --> P["Kubernetes API reachable in cluster"]
    P --> R["RBAC decisions"]
    R --> S["Resources within granted role scope"]
    T -. "Mitigate" .-> C["No token if unneeded + minimal RBAC + Pod hardening"]
~~~

### 20.3. Investigation and Remediation

| Phase | Action | Evidence |
| --- | --- | --- |
| **Identify** | Identify Pod, ServiceAccount, namespace, role bindings, and token exposure | Pod spec, SA metadata, RBAC diff |
| **Contain** | Isolate compromised workload per IR; stop using potentially leaked credentials | Network/Pod state, incident record |
| **Scope** | Query API audit events for that ServiceAccount, especially Secret reads, Pod creates, RBAC edits | User identity, `sourceIPs`, verb/resource, timestamps |
| **Recover** | Replace workload/image, tighten credential policy, and narrow RBAC; rotate/revoke tokens per system | Deployment revision, role changes, validation |
| **Prevent** | Disable token automount where unneeded; assign dedicated SA per workload plus egress policies | Admission/policy-as-code, positive/negative tests |

**Deleting the Pod or rotating one token is not always enough** if the attacker already extracted other Secrets, created persistence resources, or pivoted into cloud IAM via workload identity. Audit **persistence, lateral movement, and downstream credentials** based on evidence.

### 20.4. Lesson

**Network segmentation and Kubernetes RBAC must reinforce each other**: a private endpoint shrinks Internet exposure, while least privilege prevents a compromised Pod credential from escalating into cluster-wide control.

## 21. Case Study 3: Switching to a Private Endpoint Breaks CI and Nodes

### 21.1. Context

A cluster switches from an allowlisted public endpoint to **private-only API**. Admins verify `kubectl` works from an in-VPC bastion, yet external cloud pipelines fail to deploy. In another zone, newly scaled worker nodes fail to register.

### 21.2. Investigation Trace

~~~text
Expected:
  Admin bastion   -> private API endpoint: OK
  CI runner       -> approved private path: OK
  Worker nodes    -> provider-supported node/control plane path: OK

Observed:
  Bastion         -> OK
  CI runner       -> DNS resolves private address, no private route
  New nodes       -> bootstrap or network path fails in one subnet/zone
~~~

### 21.3. Steps

1. Confirm **endpoint configuration** and change timestamp in cloud audit logs.
2. Compare **DNS replies** at bastion, CI runner, node subnets, and on-prem.
3. Inspect **effective routes, VPN/transit, SGs/NSGs/firewalls, and return paths** for each source.
4. Check node **bootstrap credentials, TLS trust, and kubelet logs** before blaming routes for everything.
5. Verify **webhook / control-plane-to-workload paths** were not indirectly broken.
6. Apply the proper fix: **private CI runners or dedicated private connectivity**, fixing DNS/routes/firewalls in scope.
7. If temporary public rollback is required, enforce **tight CIDRs, approvals, TTL, auditing, and a re-closure plan**—never open all sources.
8. Test failover/multi-zone so one working bastion never masks failures in another subnet.

### 21.4. Lesson

**A control plane private against the Internet is not automatically reachable to every authorized client.** Node, CI, bastion, and webhook paths must be designed alongside DNS and routing.

## 22. Case Study 4: Admission Webhook Slows Down the Control Plane

### 22.1. Context

A cluster uses a **`ValidatingAdmissionWebhook`** to enforce container image and Pod Security policies. After modifying the webhook's service/network, Deployment creation requests hang or fail. The API server still handles `GET` and read requests fine, leading operators to assume client DNS/endpoint connectivity is completely healthy.

### 22.2. Separating Inbound and Outbound Paths

- **`kubectl` → API server:** TLS, connect, and auth still succeed.
- **API server → webhook:** DNS, routes, TLS, Service, or endpoints may fail.
- **Webhook → backend/policy service:** may be slow or down.
- **API admission decision:** depending on `failurePolicy` and timeouts, requests fail or slip through.

### 22.3. Evidence to Collect

| Evidence | Questions |
| --- | --- |
| **Admission webhook config** | Are Service/URL, match rules, `timeoutSeconds`, `failurePolicy`, and `caBundle` valid? |
| **API server metrics/events** | When did admission latency/errors/throttling spike? |
| **Webhook endpoint health** | Are Service endpoints/Pods ready and TLS valid? |
| **Network path** | Can the control plane reach the webhook Pod/service under provider network constraints? |
| **Change records** | Did namespaces, CAs, DNS, CNI/firewalls, or policies change? |
| **Audited requests** | Which requests were admitted/denied, and which resources were impacted? |

### 22.4. Remediation

1. Fix **webhook dependency health, routing, and TLS** first.
2. Configure **HA replicas, readiness probes, tight timeouts, and narrow match rules**.
3. Evaluate **fail-open/fail-closed** jointly with security and owners; never disable security webhooks cluster-wide arbitrarily.
4. Verify **compliant resources pass, violating resources fail**, and failure behavior matches policy.
5. Maintain recovery/fallback steps so you never lock yourself out of fixing an impaired cluster.

**Lesson:** protecting the endpoint includes **dependencies called by the API server**; overly restrictive firewalls can turn a security control into an outage trigger.

## 23. Case Study 5: `port-forward` Bypasses Typical Client-to-Pod Routing

### 23.1. Context

A data service has no public LoadBalancer, and laptops have no routes to the Pod CIDR. Security assumed no one outside the data subnet could open connections to the Pod's admin port. However, an operator group holds **`pods/portforward`** for debugging.

**`port-forward` via the Kubernetes API** tunnels connections through the control plane/node without needing a direct laptop-to-Pod IP route. It does not bypass RBAC—**RBAC itself is the security gate**.

### 23.2. Controls

- Grant **`pods/portforward`** strictly by role and namespace, never broadly to all developers.
- Protect **kubeconfigs/IdP/MFA** and restrict API access to approved sources.
- Log **`portforward` audit events** and correlate across observable logs.
- Require **authentication/authorization** inside apps/DBs rather than relying on "private Pod CIDR only."
- For highly sensitive data, consider **JIT operator access** or tightly audited debug gateways.

### 23.3. Scope Limit of Conclusions

Reachability via `port-forward` does not mean NetworkPolicy failed identically across CNIs; inspect the **Kubernetes API tunnel / control-plane path and real enforcement**. Most importantly, **threat models must never consider direct client-to-Pod routing alone**.

## 24. Incident Response Runbook: Suspected Abuse of the Control Plane Endpoint

### Phase 1 — Confirm and Triage

Collect:

- **Cluster/account/project/subscription ID**, endpoint type, FQDN, and UTC timestamps.
- **Observed source IP** and enforcement location (accounting for NAT/proxies).
- API audit **user/groups, verb, resource, namespace, response code**, and request URI/subresource.
- Cloud audit **principals modifying network/IAM/RBAC integrations** or endpoints.
- Anomalous requests: Secrets reads, RBAC edits, privileged Pod creates, `exec`/`portforward`, webhook edits.
- Health metrics: API 401/403/5xx, latency, APF, etcd, webhooks, and LBs/firewalls.

### Phase 2 — Containment at the Exact Control Point

| Scenario | Containment Priority | What to Avoid |
| --- | --- | --- |
| **Unintended public endpoint** | Narrow CIDRs or switch to private per runbook while preserving admin/node/CI paths | Cutting all admin paths and locking out recovery |
| **Leaked token / CI identity** | Disable credential, revoke/rotate, trim RBAC/IAM | Blocking only a source IP while leaked tokens stay valid |
| **RBAC escalation** | Review/revert bindings and actor; hunt persistence | Immediately deleting audit trails/objects before evidence capture |
| **Pod/SA credential compromise** | Isolate workload, replace tokens/SA policy, audit Secret reads | Assuming deleting the Pod invalidates extracted tokens |
| **API flood / DoS** | Edge/network protections, APF/client rate limits, fix retry storms | Disabling auth/admission to cut latency |
| **Webhook outage** | Restore service/TLS/network; assess failure mode | Disabling all policies out of process |
| **CA/certificate issue** | Verify trust/rotation via approved recovery path | Enabling `insecure-skip-tls-verify` on clients |

### Phase 3 — Scope and Investigate

1. Establish the **attack window** from the earliest reliable event, checking clocks/timezones.
2. Enumerate **involved actors/credentials** and anomalous mutations/reads in logs.
3. Inspect **cloud IAM, network changes, service accounts, and admission edits** for secondary backdoors.
4. For potentially read Secrets, plan **downstream credential rotation** by severity and dependencies.
5. Hunt **persistence** such as workloads, RBAC bindings, webhooks, cronjobs, or external identities created by the actor.
6. Restore **approved configurations** from verified IaC/manifests while preserving internal chain-of-custody evidence.
7. Run **positive/negative tests** and heightened post-incident monitoring.

### Phase 4 — Recovery and Post-Check

An incident is contained when:

- Endpoint network policies and DNS/route paths match **approved baseline**.
- Compromised identities/credentials are unusable per revocation goals.
- RBAC/admission/IAM drift is eliminated or covered by an approved exception.
- The API stably serves **admins, CI, nodes, controllers, and webhooks**.
- Audit/log retention suffices to verify actions and catch recurrence.
- **Owners, tickets, timelines, residual risks, and improvement deadlines** are documented.

## 25. Endpoint Protection Test Matrix

Test strictly against **authorized clusters, networks, and identities**; use **staging/canaries** and bounded probes without scanning or flooding third-party APIs. Test public reachability from an **owned/approved source outside the allowlist**, never probing foreign clusters.

| Test | Scope | Expected Result |
| --- | --- | --- |
| **P1 – Admin access** | Managed workstation + IdP/MFA + approved network path | `kubectl` calls API cleanly with scoped rights and audit |
| **N1 – Unapproved source** | Test host outside authorized CIDRs / private link | Blocked from API per network policy |
| **P2 – CI access** | Real approved CI runner/identity | Valid route/DNS/TLS; deploys only to assigned namespace |
| **N2 – CI over-privilege** | Attempt `ClusterRoleBinding` create or out-of-scope Secrets list | RBAC denies; zero mutations |
| **P3 – Node bootstrap** | New node in staging subnet/zone | Registers cleanly over approved path |
| **N3 – Anonymous access** | Benign unauthenticated request per policy | Denied reading/editing sensitive data |
| **N4 – Expired/revoked credential** | Expired/revoked lab token/cert | Authn rejects with evidence |
| **N5 – TLS trust mismatch** | Lab client with wrong CA/hostname | Client rejects connection without insecure skip |
| **P4 – Private DNS** | VPN/bastion/CI/node across zones | Exact FQDN, private IP, route, and SAN |
| **N6 – IPv6 alternate path** | Unauthorized IPv6 source when dual-stack enabled | IPv4 network policy not bypassed via IPv6 |
| **P5 – Minimal Pod SA role** | Pod calls permitted narrow `get`/`list` | 200/authorized on required verb only |
| **N7 – Pod without API role** | Pod needing no Kubernetes API/token | No usable credential or out-of-policy access |
| **P6 – Valid admission workload** | Valid lab Deployment | Admitted cleanly; webhook latency within SLO |
| **N8 – Admission deny** | Fixture violating Pod Security / admission policy | Rejected per policy with audit log |
| **F1 – Webhook unavailable** | Controlled staging outage | Matches `failurePolicy` with recovery path |
| **F2 – API replica/LB failure** | Staging HA failover | Clients reconnect cleanly; health/controller behavior valid |
| **O1 – RBAC alert** | Approved binding change test in lab | SOC receives event with actor/verb/resource |
| **O2 – Cloud endpoint drift** | Policy-as-code check or change preview | Unapproved public exposure flagged or blocked |
| **O3 – API overload telemetry** | Bounded staging test requests | APF/concurrency/error telemetry visible without DoS |
| **N9 – `port-forward` privilege** | Identity lacking `pods/portforward` | Authorization denies with evidence |

### 25.1. Positive and Negative Tests Must Pair Together

If an **unapproved source cannot connect**, that could reflect broken DNS or a downed endpoint rather than an active allowlist. Pair it with a simultaneous **positive control** from an authorized source to confirm the API is live.

While `kubectl auth can-i` returning **`no`** is helpful, it **does not replace end-to-end validation** of tokens, admission, aggregated APIs, or subresources when required. Never run dangerous mutating tests in production merely to prove denial.

### 25.2. Minimum Evidence Chain

~~~text
Test ID / change ID:
Cluster + namespace/environment:
Client identity + source network:
Kubeconfig context + endpoint hostname (no secret output):
DNS answer + IPv4/IPv6 + route:
TLS certificate verification:
Authentication result:
RBAC/authorization result:
Admission outcome (if request in scope):
Network/firewall and API audit event IDs:
Business or cluster operation result:
Rollback/cleanup and residual risk:
~~~

## 26. Ongoing Design and Operations Checklist

| Question | Evidence |
| --- | --- |
| Does cluster endpoint public/private mode match design? | Provider control-plane settings and approved network diagram |
| Does a public endpoint enforce tight authorized source ranges? | Effective IPv4/IPv6 allowlists, cloud audits |
| Does private access have working DNS, VPN/transit, routes, and return paths? | DNS/route/flow tests from admins, CI, and nodes |
| Are kubeconfig server URLs and CA trust accurate? | Sanitized contexts, TLS hostname/chain checks |
| Are kubeconfigs, client keys, and CI tokens protected? | Secure storage, token TTLs, secret scanning, offboarding |
| Do human operators use IdP/MFA and least-privilege roles? | IAM/IdP policies, access reviews, audits |
| Do ServiceAccounts hold minimal RBAC and mount tokens only when needed? | SA/Role/Binding reviews, automount checks |
| Are `cluster-admin`, `impersonate`, and `bind`/`escalate` audited? | RBAC privilege inventories, approvals |
| Are `pods/exec`, `pods/portforward`, and Secret reads monitored? | Kubernetes API audit events, alerts |
| Does NetworkPolicy enforce within CNI scope? | Provider/CNI behavior tests, egress/`hostNetwork` reviews |
| Do admission webhooks have valid TLS, HA, timeouts, and failure policies? | Configs + positive/negative/failure tests |
| Do etcd/kubelet management ports enforce private networks and auth? | Host/cloud firewalls, TLS/auth configs, inventories |
| Do API server logs capture investigations without leaking Secret bodies? | Audit policies, log exports, redaction/retention |
| Does cloud IAM governing endpoint edits follow least privilege? | Role assignments, approvals, cloud API events |
| Do APF, rate limits, and HA protect against exhaustion? | Metrics, SLOs, bounded tests, failover evidence |
| Are API serving cert / CA rotations monitored? | Expiry alerts, renewal and recovery runbooks |
| Are node/CI/webhook/backup-region paths re-tested after changes? | Flow matrix, test reports, canaries |
| Is break-glass drilled and stored securely? | JIT/PAM logs, drill records, approvals |

## 27. Common Mistakes

1. **"The control plane endpoint is etcd."** The Kubernetes API server exposes the API; etcd is the state store with separate network/security controls.
2. **"The Kubernetes API port is always 6443."** Self-managed clusters commonly use 6443; managed endpoints often differ.
3. **"A public endpoint is safe as long as it uses HTTPS."** Network exposure, authn/authz, RBAC, admission, auditing, and availability still matter.
4. **"A private endpoint means everyone in the VPC/VNet is trusted."** Every identity still requires authentication, authorization, and internal monitoring.
5. **"Authorized IP ranges replace MFA."** IP/network location never authenticates a human identity.
6. **"Disabling public access never impacts CI or nodes."** Verify private DNS, routes, firewalls, and source networks first.
7. **"If one bastion connects, all zones are healthy."** CI, node subnets, webhooks, and failover paths can differ.
8. **"A kubeconfig is just config text, safe to share."** It can hold tokens, client certs/keys, or exec credential plugins.
9. **"The context name in kubeconfig is the authenticated user."** Context labels are arbitrary; actual credentials determine identity.
10. **"`insecure-skip-tls-verify` safely fixes cert errors."** It disables server identity verification.
11. **"RBAC only needs to block `cluster-admin`."** Secret reads, `exec`, `portforward`, `bind`/`escalate`, and workload creation also require review.
12. **"Pods on private networks cannot reach the API."** Pods can reach the Kubernetes API Service or private endpoint per permitted paths.
13. **"Every Pod needs its default ServiceAccount token mounted."** Disable automount whenever the Pod does not call the Kubernetes API.
14. **"NetworkPolicy always blocks the control plane endpoint across all CNIs."** Enforcement varies by CNI, path, `hostNetwork`, and endpoint semantics.
15. **"No direct laptop-to-Pod route means `port-forward` is impossible."** `port-forward` tunnels via the Kubernetes API when RBAC allows it.
16. **"If the API server is reachable, users can read Secrets."** Reachability, authentication, and authorization are distinct steps.
17. **"HTTP 403 means a firewall dropped it."** 403 normally comes from authorization/apps; firewall drops do not generate Kubernetes HTTP 403s.
18. **"Security webhooks fail closed by default."** Check `failurePolicy` and real behavior rather than guessing from the name.
19. **"Fail-open webhooks are always better for availability."** They can admit workloads violating security policies.
20. **"API server `/readyz` proves the whole cluster is secure."** Readiness does not verify IAM drift, endpoint exposure, RBAC, or log hygiene.
21. **"A `watch` is a short request, so any proxy timeout works."** Watches are long-running streams requiring tailored timeouts.
22. **"APF replaces edge DDoS protection."** APF manages concurrency/priority inside the API server, not volumetric floods upstream.
23. **"Logging full request bodies in audit is always best."** It risks storing Secrets and creating data-exposure liability.
24. **"The same `kubectl` command behaves identically on EKS/AKS/GKE."** Cloud IAM, endpoints, DNS, firewalls, and audit integrations differ.
25. **"Private DNS resolving the name proves the private API path works."** Routing, firewalls, TLS, authn, and return paths also matter.
26. **"Rotating the API server cert never impacts kubelets or CI."** Verify CA trust, SANs, and dependent clients.
27. **"Deleting a compromised Pod neutralizes leaked tokens and Secrets."** Extracted tokens or created persistence may remain valid.
28. **"Least-privilege cloud IAM means Kubernetes RBAC is automatically right."** Cloud IAM and Kubernetes RBAC are two separate layers requiring joint review.
29. **"Zero firewall logs means zero API traffic."** Traffic may take another path, lack telemetry, be sampled, or cross provider-managed boundaries.
30. **"Hiding the API server FQDN is enough for security."** DNS obscurity never replaces authentication, authorization, or network controls.

## 28. Applied Exercises and Hints

### Exercise 1 — Is a Public Endpoint Secure Enough?

A cluster exposes a public HTTPS API endpoint with allowlist **`0.0.0.0/0`**, requiring OIDC login and Kubernetes RBAC. Can you conclude there is negligible risk because attackers lack accounts?

**Hint:** no. The endpoint has a wide network surface exposed to scanning, credential abuse, and resource exhaustion. Evaluate authorized networks/private access, MFA, patching, API audits, APF, and post-auth permissions.

### Exercise 2 — TLS Error After Switching to Private DNS

After switching a cluster to a private endpoint, `kubectl` connects over TCP yet reports **certificate hostname mismatch**. Should you enable `insecure-skip-tls-verify`?

**Hint:** no. Inspect kubeconfig server URL, DNS answer, serving certificate SAN, CA trust, and the approved load balancer/endpoint. Fix trust/identity and re-test the handshake.

### Exercise 3 — CI Runner Loses Route

A Git-based CI runner outside the VPC used an allowlisted public API. After switching to private-only, `kubectl` times out. The CI team asks to open the public endpoint to all IPs. Propose a safer design.

**Hint:** place runners in an approved private network or connect via VPN/transit/private access; fix private DNS and routes/firewalls while keeping scoped OIDC/workload identities. Any temporary exception needs tight CIDRs, approvals, TTL, logs, and rollback.

### Exercise 4 — Pod Token Exposure

A web Pod is compromised; its mounted token belongs to a ServiceAccount with **`list Secrets`** in the namespace. The endpoint is private-only. Why is data still at risk?

**Hint:** the Pod has an internal path to the API, and its token carries RBAC rights to Secrets. Check API audits, revoke/rotate credentials, shrink the role, disable automount where unused, and inspect downstream secrets/identities.

### Exercise 5 — `port-forward` and Firewalls

A database Pod has no public Service, and laptops lack routes to the Pod CIDR. An operator holds `pods/portforward`. Does the network topology prevent the operator from reaching the DB via the API?

**Hint:** do not rely solely on missing direct routes. `port-forward` creates a path through the Kubernetes API when permitted; lock down subresource RBAC, kubeconfigs, DB auth, and audit logging.

### Exercise 6 — Fail-Closed Webhook Outage

A fail-closed security webhook goes down, breaking Deployment creates/updates. App teams want to disable the webhook cluster-wide. Outline a safe response.

**Hint:** check webhook networking, TLS, HA, and timeouts first; assess blast radius; restore the service or apply a narrowly scoped security-approved exception; test both valid and violating mutations before closing the incident.

### Exercise 7 — Break-Glass During an IdP Outage

A private-only cluster requires all admins to sign in via SSO over VPN. The IdP goes down during an urgent cluster incident. What should the recovery design include?

**Hint:** protected backup access never shared for daily use; PAM/dual approval where appropriate, independent auditing, periodically tested private network paths, credential expiry/revocation, and post-event review.

### Exercise 8 — Threat → Control → Evidence

For a **managed Kubernetes production** setup with **application Pods, CI runners, admin VPN, private API endpoint, and admission webhooks**, build a matrix answering:

1. Which **IPs/identities** legitimately need API server connectivity?
2. How must **TLS server trust, client auth, RBAC, and admission** be separated?
3. Which verbs/subresources must be withheld from CI and regular developers?
4. Where are **Pod-to-API access** and token automount restricted?
5. How are webhook TLS, networking, and `failurePolicy` tested for both security and availability?
6. Which **API audits, cloud audits, flow logs, SLOs, and alerts** prove controls work?
7. When private DNS, VPN, or CI paths break, is there a **rollback plan that avoids opening the public API to the entire Internet**?

**Hint:** start from trust boundaries and a flow matrix, map every operation across **network enforcement → identity → authorization → admission → audit**, and design tests staying strictly within authorized scope.

## 29. Summary

**Securing the control plane endpoint** means protecting the **gateway that mutates Kubernetes state** and every dependency linked to it. A secure design explicitly defines **public/private endpoints, DNS/routing, firewall/source policies, TLS server trust, kubeconfig credentials, OIDC/ServiceAccount authentication, RBAC, admission, API auditing, and resilience**. In managed Kubernetes, cloud IAM and endpoint settings form a separate layer; in self-managed Kubernetes, operators also directly secure load balancers, serving certs, etcd, and HA API servers.

No single control suffices: **private endpoints do not replace RBAC**, **RBAC does not stop network DoS**, **NetworkPolicy does not automatically cover all host/control-plane paths**, and **admission webhooks are unsafe without TLS, HA, and policy review**. API subresources such as `exec` and `port-forward` must also be governed because they create access paths to workloads without direct client-to-Pod routing.

A control plane endpoint is truly protected only when **authorized identities reach the API over trusted paths with exact scoped rights**, **unauthorized sources and actions are denied at the right layer**, **the control plane keeps serving nodes, CI, and webhooks during disruptions**, and **network flow telemetry, TLS validation, Kubernetes/cloud audits, positive/negative tests, and recovery runbooks continuously verify it**.
