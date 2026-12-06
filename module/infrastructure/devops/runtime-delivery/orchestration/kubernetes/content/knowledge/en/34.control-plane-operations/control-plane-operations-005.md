# Protecting the API Endpoint, etcd Connections, and Administrative Accounts

## 1. Why protect all three layers simultaneously?

The Kubernetes control plane coordinates the cluster's **desired state**. If the API server endpoint is accessed without authorization, the API server–etcd channel is disrupted, or an administrative account is abused, the consequence goes far beyond losing `kubectl`: a highly privileged party could modify workloads, read Secrets, alter network policies, create new accounts, or corrupt orchestration state consistency.

Three directly interconnected layers:

1. **The API server endpoint** is the entry point for operators, controllers, kubelets, and integrations. Network paths, TLS, authentication, authorization, and audit must be controlled.
2. **etcd** stores cluster state behind the API server. Mutual TLS, internal networking, quorum availability, disks, certificates, and backups must be protected.
3. **Administrative accounts** are the source of operational privileges. Dedicated identities, least-privilege permissions, strong authentication, credential lifecycles, access monitoring, and emergency procedures are required.

**Lesson objectives:** trace the administrative request path, identify points needing protection, practice safe diagnostic commands, and establish handling procedures when the API server, etcd, or administrative credentials encounter issues.

**Illustrative context:** Kubernetes with an HTTPS API server, possibly using kubeadm/static Pods to manage the control plane. Managed Kubernetes clusters provided by cloud vendors may hide etcd, API server configurations, and control plane host access; in those environments, operate through the provider's control plane, IAM, audit, and official operational interfaces rather than editing files on hosts.

## 2. Access path architecture and trust boundaries

~~~mermaid
flowchart LR
    U["Administrators / CI-CD"] -->|"TLS, authentication"| LB["DNS / VIP / Load Balancer"]
    N["Kubelet / controller / scheduler"] -->|"TLS, distinct identity"| LB
    LB -->|"HTTPS API, typically 6443"| API["kube-apiserver"]
    API -->|"Authorization, Admission, Audit"| R["Operations on cluster state"]
    API -->|"mTLS client, typically 2379"| ETCD["etcd cluster"]
    ETCD <-->|"mTLS peer, typically 2380"| PEERS["etcd members"]
~~~

In practice, controller-manager/scheduler may connect via an internal API address rather than traversing the exact same VIP path as external clients. The diagram depicts logical roles and does not imply every connection passes through one load balancer.

| Connection | Common port | What needs protection? |
| --- | --- | --- |
| Client/kubelet/controller → kube-apiserver | TCP **6443** (common, customizable) | Controlled reachability, server certificate, authentication, authorization, rate/flow control, audit. |
| kube-apiserver → etcd client API | TCP **2379** (common) | mTLS, restricted to required components, valid endpoint names/addresses, quorum, and latency. |
| etcd member ↔ etcd member | TCP **2380** (common) | Peer mTLS, accurate membership, stable connectivity, reliable network. |
| API server → kubelet | TCP **10250** (common) | Network and kubelet authentication/authorization; relates to `kubectl logs`/`exec` depending on path. |

Ports in this table are **conventions, not immutable defaults**. Always verify actual startup configurations, distribution documentation, and environment firewall rules.

**Trust boundary principle:** users and automation should only touch the API endpoint as needed. Direct access to etcd must be restricted to authorized etcd management components and API servers. **Never expose etcd ports 2379/2380 to the Internet** or to general user networks just for convenient diagnostics.

## 3. Protecting the Kubernetes API server endpoint

### 3.1. Limiting network exposure and ensuring availability

An API endpoint may be a private address inside a VPC, a public endpoint with an allowed CIDR list, or an endpoint reached via private access mechanisms like a VPN/bastion. The choice depends on nodes, CI/CD runners, monitoring systems, and operator locations.

Controls to consider:

- **Allow only legitimate sources:** protect with firewalls/security groups/ACLs/endpoint access policies. Inventory all access paths for kubelets, control-plane components, operators, CI/CD, and integrations before tightening network rules.
- **Maintain end-to-end TLS:** the server endpoint has a valid certificate, trusted CA, and SANs matching the DNS/VIP clients call. Never enable `insecure-skip-tls-verify` as a "quick fix" for certificate errors.
- **Implement endpoint HA properly:** multiple API servers behind a VIP/load balancer, appropriate health checks, consistent DNS and certificate SANs; verify network/LB redundancy.
- **Protect against overload:** watch for `429 Too Many Requests`, API Priority and Fairness, request latency, and connection counts. Do not assume "adding more API servers" is sufficient if etcd or underlying infrastructure is bottlenecked.
- **Isolate environments:** separate production endpoints and credentials from practice environments; clearly check context before acting.

For `hostNetwork` Pods of kube-apiserver or static Pods on control-plane nodes, **ordinary Pod NetworkPolicies may not apply as intended**. Node-level network firewalls/ACLs or provider endpoint policies are usually required; verify on the real network.

### 3.2. Checking context, TLS, and endpoint health

From an administrative workstation with valid kubeconfig and permissions:

~~~bash
kubectl config current-context
kubectl config view --minify
kubectl cluster-info
kubectl get --raw='/livez'
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
~~~

- `/livez` signals API server liveness; **it does not replace** readiness or testing real API operations.
- `/readyz?verbose` surfaces readiness checks; it can reveal etcd communication or initialization issues. Health endpoint permissions depend on cluster configuration.
- `kubectl config view --minify` identifies the active endpoint and context; **do not include `--raw` when sharing output** since it may expose credentials.
- If kubeconfig points to the wrong cluster or context, stop immediately to avoid acting on an unintended environment.

You can observe the server certificate from a machine able to reach the endpoint:

~~~bash
openssl s_client -connect api.example.internal:6443 -servername api.example.internal -showcerts </dev/null
~~~

This command prints the certificate chain and TLS details for diagnostics; **it does not by itself guarantee CA validation and endpoint hostname verification succeed**. Use `kubectl` with a trusted CA or a TLS tool configured with proper verification to confirm a valid secure connection. Replace `api.example.internal` with the real endpoint; never expose private keys or tokens from kubeconfig.

### 3.3. Control stages at the API server

A request passes through **authentication → authorization → admission** before resource changes are persisted to etcd:

| Layer | Role | Inspection points |
| --- | --- | --- |
| Authentication | Identifies the caller: X.509, ServiceAccount token, OIDC, or other methods. | Issuer/CA, user groups, token/cert expiration, revocation/lifecycle, IdP system. |
| Authorization | Decides whether the identity may perform the verb on the resource. | RBAC, Node authorization, `impersonate` privileges, overly broad bindings. |
| Admission | Validates/mutates objects before persisting state. | Admission controllers/webhooks, Pod policies, timeout/failure policies. |
| Audit | Records requests, actor, source, outcome, and timestamp. | Audit policy, storage, read permissions, retention, and alerting. |

On kubeadm clusters, kube-apiserver typically runs as a static Pod with its manifest at `/etc/kubernetes/manifests/kube-apiserver.yaml`. Common flags may include `--client-ca-file`, `--authorization-mode`, `--enable-admission-plugins`, `--etcd-servers`, `--etcd-cafile`, `--etcd-certfile`, and `--etcd-keyfile`. **Observe and verify only during diagnostics**: editing a static Pod manifest causes kubelet to recreate the Pod and can disrupt the API server. Paths/flags may be inaccessible in managed clusters.

## 4. Protecting the API server–etcd path

etcd is the consistent key-value store persisting Kubernetes orchestration data. In **stacked etcd**, etcd members share machines with the control plane; in **external etcd**, members run on dedicated hosts. In both topologies, the API server connects to **etcd client endpoints** over TLS, usually with **client certificates** for mutual authentication.

### 4.1. Certificates and connection roles

| Certificate | Used by | Verified by |
| --- | --- | --- |
| **etcd server certificate** | etcd serving HTTPS client connections. | API server/etcdctl must trust CA and verify matching names/SANs. |
| **API server etcd client certificate** | kube-apiserver when connecting to etcd. | etcd verifies client identity when client certificate auth is enabled. |
| **etcd peer certificate** | etcd members talking to peers over the peer network. | Other etcd members verify mTLS and the peer CA. |
| **CA certificate/private CA key** | System signing/verifying certificates. | CA key must be protected separately; never copy into diagnostic tools or tickets. |

If logs report `x509: certificate has expired`, determine whether the failure is on **API server → etcd**, **etcd peer → peer**, or **client → API server**; do not randomly renew all certificates. Wrong SANs after IP/DNS changes can also break connections even when certificates are unexpired.

In kubeadm, common example paths are `/etc/kubernetes/pki/etcd/` and `/etc/kubernetes/pki/apiserver-etcd-client.crt`; managed clusters follow different models. Inspect only public certificate metadata; never print private key contents:

~~~bash
sudo openssl x509 -in /etc/kubernetes/pki/apiserver-etcd-client.crt -noout -subject -issuer -dates
sudo openssl x509 -in /etc/kubernetes/pki/etcd/server.crt -noout -subject -issuer -dates -ext subjectAltName
sudo openssl x509 -in /etc/kubernetes/pki/etcd/peer.crt -noout -subject -issuer -dates -ext subjectAltName
timedatectl status
~~~

Clock skew can cause certificates to be treated as not yet valid or expired. Rotation of etcd/API server certificates must follow distribution tooling and policy; changing a CA may require dual-trust planning and multi-component coordination.

### 4.2. Quorum and availability conditions

etcd uses **Raft quorum**: a majority of voting members must be reachable to process writes with desired consistency. With **3 voting members**, at least **2** are needed; with **5**, at least **3**. Adding members unreasonably or placing all members in a single failure domain can reduce availability.

An API server can keep listening on TCP 6443 yet return errors when etcd loses quorum, latency spikes, or TLS connections fail. Read readiness alongside etcd metrics/logs; a successful TCP connect is not enough to prove the control plane is healthy.

Key indicators to observe:

- Whether members have a leader/quorum, endpoint health, Raft term, and online members.
- Disk fsync/WAL latency, free disk space, inodes, inter-peer network latency/packet loss.
- Errors like `context deadline exceeded`, `etcdserver: request timed out`, `leader changed`, `database space exceeded`, TLS handshake failures.
- API server request rate, storage latency, and resource update error rate.

**Never arbitrarily remove members, change `--initial-cluster`, delete data directories, or restore from snapshots on a live cluster** merely because an endpoint health check fails. Altering membership or restoring can cause quorum loss, data loss, or split/inconsistent clusters.

### 4.3. Controlled etcd inspection commands

In a **kubeadm stacked etcd** environment, with administrative access on a control plane machine, `etcdctl` can use the provisioned certificates:

~~~bash
# Example on a node running kubeadm stacked etcd
sudo etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key endpoint health

sudo etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key endpoint status --write-out=table

sudo etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key member list --write-out=table
~~~

These commands are **examples**, valid only if endpoints, the `etcdctl` binary, version, and certificates are properly configured. Not every node has `etcdctl`; `127.0.0.1` checks only the local instance and **does not verify all members**. With external etcd, use the corresponding authorized endpoints, CA, and client identity. Avoid exposing private keys in terminal logs/shared output.

While the API server still responds:

~~~bash
kubectl get --raw='/readyz?verbose'
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get events --sort-by=.lastTimestamp
~~~

With kubeadm, etcd may run as a static Pod and appear as a mirror Pod in `kube-system`. If the API server is completely unreachable, diagnose on control plane nodes via system logs, `crictl`, and supported etcd tools; `kubectl` will not provide fresh data.

### 4.4. Protecting etcd data and backups

etcd holds cluster state, which can include **Secrets**, credentials, and other sensitive data. TLS protects data **in transit**; Kubernetes **encryption at rest** is an additional mechanism configured at the API server for selected resources. It does not replace read-permission controls on data/snapshot files, disk encryption, IAM, or backups.

etcd snapshots must be treated as sensitive data:

- Back up periodically via formal procedures using valid client certificates, storing backups in an encrypted, tightly access-controlled location.
- Manage lifecycle, storage location, key management, and test **restores in an isolated environment**.
- Coordinate backup/restore plans with resources outside etcd (PVs, storage, cloud services, external secrets). An etcd snapshot **does not** back up application volume data automatically.
- During disaster recovery, follow the runbook for the exact version/topology; distinguish **taking a snapshot** from **the restore procedure** and member consistency.

`etcdctl snapshot save` writes a file containing cluster data; run it only per approved backup procedures into a secure location. Never upload snapshots, certificate private keys, or key-value dumps to public shares.

## 5. Identity governance: one scope of permissions per subject

**Authentication** answers "who is calling?". **Authorization** answers "what is that subject allowed to do?". The two steps are independent: a valid certificate does not imply cluster-administrator privileges.

| Identity type | Common issuance | Operational rules |
| --- | --- | --- |
| **Human operators** | OIDC/IdP or policy-controlled client certificates. | Individual identities, MFA via IdP when supported, RBAC groups aligned with roles. |
| **CI/CD pipelines** | Short-lived credentials, identity federation, or scoped ServiceAccounts. | Separate by namespace/environment; grant permissions only on required resources. |
| **Workloads/Controllers** | ServiceAccounts with managed projected tokens. | Separate ServiceAccounts per workload; restrict verbs/resources; do not mount tokens when API access is unnecessary. |
| **Kubelet** | Node-identity certificates with Node authorizer/NodeRestriction when configured. | Never use kubelet certificates as human administrator credentials. |
| **Emergency accounts (break-glass)** | Out-of-band privileged credentials controlled by runbook. | Store securely, use with justification/logging, rotate and audit after every use. |

**Never share a `cluster-admin` kubeconfig** across a team or embed it in pipelines/Pods. Kubeconfig is a configuration file that can carry client keys, tokens, or auth plugin commands; protect it like a credential. Never print `kubectl config view --raw` in build logs or send kubeconfig files over insecure chat.

### 5.1. Auditing existing permissions

From the right context, verify identity and permissions before acting:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i get pods -n team-a
kubectl auth can-i create deployments.apps -n team-a
kubectl auth can-i get secrets -n team-a
kubectl auth can-i --list -n team-a
kubectl get rolebindings -n team-a
kubectl get clusterrolebindings
~~~

`kubectl auth whoami` depends on client/cluster support for SelfSubjectReview. `kubectl auth can-i --list` gives a contextual RBAC overview and has limitations with complex rules; testing a specific **resource + verb + namespace** provides stronger diagnostic evidence. Viewing RoleBindings/ClusterRoleBindings requires corresponding read permissions.

Testing with **impersonation** (`--as`, `--as-group`) requires the `impersonate` permission, which is highly sensitive because it lets a caller act as a more privileged subject. Do not grant broad impersonation rights merely for convenient testing.

### 5.2. Namespace-scoped RBAC example

Application operations group `platform-operators` only needs to read Deployments in namespace `team-a`. Below is a **Role and RoleBinding** example, assuming namespace `team-a` exists and the auth provider maps users into group `platform-operators`.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-deployments
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: platform-read-deployments
  namespace: team-a
subjects:
  - kind: Group
    name: platform-operators
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: read-deployments
  apiGroup: rbac.authorization.k8s.io
~~~

This Role does not grant permission to edit Deployments, read Secrets, view Pod logs, or act in other namespaces. If another binding or ClusterRoleBinding grants broader privileges to the same identity, effective permissions are the **union of all granted rights**; Kubernetes RBAC has no deny rules to subtract granted permissions.

Permissions requiring special scrutiny:

- `cluster-admin`, wildcard verbs/resources, `bind`, `escalate`, `impersonate`.
- `create` Pods or editing Pod templates, which may allow running workloads with a privileged ServiceAccount and accessing node/volume resources if other policies do not block it.
- `get/list/watch` Secrets; `create` `serviceaccounts/token`; permissions to manage RoleBindings/ClusterRoleBindings.
- Access to `pods/exec`, `pods/attach`, `pods/portforward`, or resources providing indirect access to sensitive data.

Because RBAC only enforces API server authorization, combine it with admission policies, Pod Security Admission, and appropriate workload/network controls to limit privilege escalation paths.

### 5.3. Credential lifecycle

A mature process includes:

1. **Provisioning:** approve specific scope, individual identity, expiration, and environment.
2. **Usage:** access from trusted devices/runners, MFA/IdP where applicable, avoiding logging tokens/keys.
3. **Review:** periodically audit group memberships, RoleBindings, ClusterRoleBindings, service accounts, and unused permissions.
4. **Revocation:** remove group/binding rights, disable credentials at the IdP/issuer, and replace exposed secrets.
5. **Emergency:** break-glass credentials have an accountable owner, documented purpose, audit review, and post-use rotation.

In particular, X.509 client certificates trusted by the API server can be difficult to revoke immediately the way tokens/IdP sessions can; short lifetimes and CA/credential rotation procedures must be built into the design. **Deleting a RoleBinding does not invalidate the credential itself**, it only removes authorization rights; handle both layers when a credential is leaked.

## 6. Auditing and detecting anomalous behavior

Kubernetes audit can log request metadata, identity, verb, resource, outcome, and timestamp; exact logging depends on audit policy and backend. Avoid logging request/response bodies for all resources because sensitive data—especially Secrets—can be exposed.

An **illustrative audit policy** using `Metadata` level for all requests, focusing on permissions and actions without logging request/response bodies:

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
~~~

Enabling a policy also requires configuring `kube-apiserver` with the audit policy file, backend/log sink, disk sizing, rotation, retention, and access permissions; this is a control plane change that must be rolled out under change control. Even `Metadata` level can generate substantial log volume. Do not copy this snippet into production without estimating cost and designing retention.

High-priority events to alert on: privileged actions outside operational windows, creating ClusterRoleBindings to `cluster-admin`, unusual token creation or export, creating privileged Pods, changing security policies, bulk resource deletions, spikes in `401/403` errors, and certificate or endpoint modifications.

Depending on the deployment model, correlate **API audit**, **IdP sign-in logs**, **cloud IAM logs**, **network flow logs**, **etcd/control-plane metrics**, and centralized SIEM. Auditing is only effective if logs are protected from modification or deletion by the monitored actors.

## 7. Diagnostic workflow when the control plane has issues

### 7.1. Decision flowchart

~~~mermaid
flowchart TD
    A["kubectl fails / API slow"] --> B{"Can reach endpoint via TCP/TLS?"}
    B -->|"No"| C["DNS, VIP/LB, routes, ACLs, TLS SAN/CA, API process"]
    B -->|"Yes"| D{"Any 401/403?"}
    D -->|"Yes"| E["Authentication, token/cert, RBAC, and identity groups"]
    D -->|"No"| F{"Are readyz and read operations healthy?"}
    F -->|"No"| G["API logs, etcd TLS/quorum, latency/storage"]
    F -->|"Yes"| H["Admission webhooks, request throttling, specific resources"]
~~~

This diagram shows an order for **narrowing hypotheses**, not a replacement for logs. `403` errors can originate from multiple layers, and a failing webhook may affect only certain create/update operations.

### 7.2. Symptoms, evidence, and prioritized remediation

| Symptom | Evidence to collect | Priority action |
| --- | --- | --- |
| `i/o timeout`, `connection refused` to API | DNS, VIP/LB backends, firewalls, ports, API server status. | Restore network/endpoint path per topology; verify if HA backends were lost. |
| `x509: certificate signed by unknown authority` | Kubeconfig CA, server cert, endpoint SANs, recent CA changes. | Restore valid trust chain; never disable TLS verification. |
| `x509: certificate has expired or is not yet valid` | Certificate type, issuer, `notBefore/notAfter`, NTP. | Renew/rotate the affected credential via official management tools. |
| `Unauthorized` (401) | Identity/token, expiration, issuer, audience, IdP. | Fix authentication or issue proper credentials. |
| `Forbidden` (403) | `kubectl auth can-i`, bindings, groups, verb/resource/namespace. | Adjust permissions to least privilege; avoid temporary `cluster-admin`. |
| API alive yet `readyz` fails on etcd | API logs, etcd endpoint health, TLS, quorum, and latency. | Diagnose connectivity/certs/quorum/disk; never delete etcd data. |
| API 429, high latency | API Priority and Fairness, metrics, which clients spike requests, etcd latency. | Reduce load from the right client, tune config based on measurements. |
| Resource writes fail while reads work | Admission webhooks, quotas, policies, timeouts, etcd writes. | Inspect webhooks and exact API error responses. |

### 7.3. Cross-layer verification commands

~~~bash
# From an authorized administrative host
kubectl config current-context
kubectl get --raw='/livez'
kubectl get --raw='/readyz?verbose'
kubectl auth whoami
kubectl auth can-i get nodes
kubectl get nodes
kubectl get events -A --sort-by=.lastTimestamp

# On a kubeadm/static-Pod control plane host
sudo ls -l /etc/kubernetes/manifests/
sudo crictl ps -a
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
~~~

In kubeadm, the API server may be a static Pod managed by kubelet; when the API stops responding, `crictl` and kubelet logs on control-plane nodes are primary observation channels. Verify `crictl` points to the right CRI socket (`containerd`/`CRI-O`) per node configuration. Never record kubeconfigs/tokens/private keys into logging systems or tickets.

## 8. Controlled change runbooks

### Case A — Restricting an overly exposed API endpoint

1. Record the endpoint, currently permitted CIDRs, and real clients (nodes, control plane, automation, operators, monitoring).
2. Identify the network/provider policy to change, verify fallback cluster access paths, and confirm update order across LB/firewall/clients.
3. Test the change in a verification environment; roll out within a maintenance window while watching `/readyz`, connection errors, kubelet health, and pipelines.
4. Confirm legitimate clients still connect, out-of-scope sources are denied, and neither quorum nor redundant endpoints were lost.
5. Document the active configuration, rollback steps, and test evidence.

**Caution:** accidentally blocking kubelet/control-plane → API paths can drive nodes to `Unknown`, prevent controllers from reconciling, or stall rollouts even while the API server remains running.

### Case B — API cannot connect to etcd

1. Capture API server logs, health/readiness output, and TLS/timeout errors. Identify configured etcd endpoints.
2. Check TLS certificates for API server etcd client and etcd server, node clocks, and network connectivity to port 2379.
3. Inspect each member/quorum via authorized etcd tools; distinguish losing one member from losing quorum majority.
4. Check disk/latency, `database space exceeded` errors, peer networking, and recent configuration changes.
5. Perform certificate rotation, member replacement, or restore strictly according to topology runbooks; protect snapshots and sensitive data.
6. Verify API `/readyz`, permitted read/write operations, latency metrics, and workload reconciliation return to normal.

### Case C — Suspected administrative credential exposure

1. Identify the **identity, credential type, permission scope**, suspected exposure window, and systems using the credential.
2. Reduce privileges and invalidate the credential per IdP/issuer/PKI capabilities; act from an **independent verified** administrative identity.
3. Rotate affected secrets/tokens/keys/certificates via supported mechanisms; check dependent automation and services to prevent unintended outages.
4. Audit logs for changes to RBAC, ServiceAccounts, Secrets, privileged Pods, webhooks/policies, and other actions by that identity.
5. Restore necessary rights under least privilege, monitor post-incident, and record the response report. For severe incidents, follow the formal incident response process and preserve evidence.

**Never share new credentials in tickets/chat**, even for a "quick check." For privileged accounts, favor short-lived credentials issued through formal identity workflows.

## 9. Scenario exercise

**Context:** after updating firewall rules for the control plane, several deployment runners report `kubectl: i/o timeout`. Internal operators can still run `kubectl get nodes`, yet `/readyz` intermittently fails on the etcd check. The team also recently created a RoleBinding in the `payments` namespace.

**Task:** separate the signals into distinct diagnostic branches instead of attributing everything to RBAC.

| Observation | Priority hypothesis | Evidence to confirm |
| --- | --- | --- |
| External runners time out before getting an API response | Source CIDR, DNS, routing, or firewall/LB. | Runner network path, allowlists, LB/firewall logs. |
| Internal operators run `get nodes` successfully | API remains reachable for certain clients and requests. | TLS connection, identity, `readyz`, and error rate over time. |
| `readyz` intermittently reports etcd unhealthy | etcd communication, quorum, TLS, disk, or latency. | API logs, endpoint health/status, metrics, and inter-peer networking. |
| New RoleBinding granted group rights in `payments` | Affects authorization inside the namespace; does not directly explain TCP timeouts. | `kubectl auth can-i`, RoleBindings/ClusterRoleBindings for the identity. |

**Expected solution:** identify at least two independent issues if evidence shows runner networking is blocked and etcd is unstable; evaluate RBAC separately via `401/403` and effective permissions. Do not grant `cluster-admin` to fix a `timeout` error; do not restart or restore etcd solely because of a single `readyz` failure.

**Completion criteria:** state exact endpoints, clients, error types, and timestamps; propose one scoped change per verified root cause; describe how to confirm the API is healthy, etcd has quorum, permissions are accurate, and workloads continue reconciling after the changes.

## 10. Periodic control plane verification checklist

| Question | Required evidence or action |
| --- | --- |
| Does the API endpoint restrict access sources properly? | Endpoint/firewall policy, valid client map, verified in-scope/out-of-scope access. |
| Is API server TLS valid? | CA trust, endpoint SANs, certificate expiration, rotation plan. |
| Is the API genuinely ready to process requests? | `/livez`, `/readyz`, request latency/errors, HA backends. |
| Is etcd isolated and protected by mTLS? | Restricted 2379/2380 access, cert issuers/SANs, endpoint config. |
| Does etcd retain quorum and storage health? | Member health/status, leader, disk, fsync, inter-peer network. |
| Are backups recoverable? | Secured snapshots, retention, isolated restore tests, topology-consistent runbooks. |
| Who holds high privileges? | IdP groups, ClusterRoleBindings, RoleBindings, `escalate/bind/impersonate` rights. |
| Do credentials have clear lifecycles? | MFA/IdP, token/cert lifetimes, revocation, secret handling, break-glass. |
| Is auditing sufficient for investigations? | Policy, backend, retention, monitoring of permission changes and anomalies. |
| Is there a safe operations plan? | Current backups, blast radius, monitoring, rollback/recovery plan. |

**Remember:** **protecting the control plane** means simultaneously protecting the API entry point, state inside etcd, and caller permissions. Technical checks must answer three questions: *who is allowed to connect and act*, *is the API–etcd path secure and in quorum*, and *does incident recovery preserve desired workload state*. During failures, verify evidence layer by layer and make controlled changes, avoiding actions that destroy cluster state.
