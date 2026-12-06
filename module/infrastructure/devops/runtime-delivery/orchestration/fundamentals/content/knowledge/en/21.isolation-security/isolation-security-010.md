# Determining Blast Radius When a Workload or Node Is Compromised

When a container is compromised, the first question is not merely which process was affected. You must determine which identities an attacker can assume, what data they can read, which services they can call, how they can access node resources, and whether they can pivot to other workloads or clusters. Blast radius is the set of resources, data, identities, and services that can be impacted from a single point of compromise.

In Kubernetes, a workload runs inside a Pod yet still shares underlying infrastructure with other workloads: the node's kernel, container runtime, kubelet, cluster network, storage, ServiceAccount identities, and sometimes cloud access permissions. If privileges are overly broad or isolation boundaries are weak, an incident in one Pod can spread across multiple systems.

Determining blast radius must rely on evidence of actual permissions and reachable paths. Never assume every Pod in the same namespace is compromised, nor assume a namespace inherently provides an absolute security boundary. This guide covers asset mapping, evaluating workload and node access, incident containment, evidence preservation, and cluster recovery.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this topic connects scheduling, workload identity, networking, storage, RBAC, Pod security, and incident operations. Learners will understand how to determine what a compromised workload or node can reach and how to shrink that blast radius with appropriate controls.

## 1. What Is Blast Radius?

Blast radius is the scope of resources that can be accessed, altered, disrupted, or destroyed when a component is compromised. This scope does not necessarily align with namespace, node, or application boundaries.

For example, a compromised web Pod might:

- Read environment variables, configuration files, and Secrets mounted into the container.
- Use its ServiceAccount token if automatically mounted.
- Call Kubernetes APIs permitted to its ServiceAccount via RBAC.
- Connect to databases, caches, queues, or internal APIs permitted by `NetworkPolicy`.
- Use cloud workload identities or credentials present in the environment.
- Access files or sockets mounted into the Pod.
- Probe other services across the cluster network or egress to the Internet.

If the attacker also exploits a kernel/container runtime vulnerability or leverages a `privileged` configuration, the scope can expand from the container to the node. With root on a node, an attacker can impact multiple Pods running on that node and resources accessible via the node identity.

~~~mermaid
flowchart TD
    A["Compromised workload"] --> B["Container data and process"]
    A --> C["Pod identity and mounted credentials"]
    A --> D["Allowed network paths"]
    A --> E["Pod volumes and shared containers"]
    B --> F["Container escape / host access"]
    C --> G["Kubernetes API or cloud API"]
    D --> H["Database, queue, internal services"]
    E --> I["Persistent data and shared files"]
    F --> J["Node and co-located workloads"]
    G --> K["Cluster or cloud resources"]
    H --> L["Application data and downstream services"]
~~~

The diagram illustrates possible escalation paths. A compromised workload does not automatically hold all of these capabilities; actual configurations and access evidence must be inspected.

### Three Questions to Guide Investigation

1. **Attacker can access:** which identities, data, APIs, and network connections can the compromised component read or use?
2. **Attacker can change:** which resources can it create, modify, delete, or control?
3. **Attacker can reach next:** from those resources, what paths lead onward to other workloads, nodes, the control plane, cloud accounts, or external systems?

Distinguishing read, write, and execution rights is critical. Reading a Secret can expose credentials; creating privileged Pods can escalate to nodes; merely connecting to a database does not prove permission to read all schemas or modify all tables.

## 2. Mapping Trust Boundaries

Before assessing an incident, map the boundaries a workload crosses.

| Boundary | Resources to Inspect | Key Question |
|---|---|---|
| Container | Processes, filesystem, environment, Linux capabilities | What OS privileges does the process hold? |
| Pod | ServiceAccount, network namespace, volumes, co-located containers | Do containers share networks or volumes? |
| Namespace | RBAC, quotas, NetworkPolicy, Pod Security Admission | What privileges do workloads in the same namespace have? |
| Node | Kernel, kubelet, runtime, local disk, node identity | Which Pods and credentials can node root access? |
| Cluster control plane | API server, etcd, admission, controllers, scheduler | Are cluster admin or workload modification rights present? |
| Cloud account | IAM roles, metadata endpoints, managed identities | Which cloud APIs can the node or Pod call? |
| External services | Databases, registries, CI/CD, identity providers, SaaS | Which systems do exposed credentials unlock? |

A useful dependency map records both data flows and permission flows. For example, an API Pod might call a database using a password from a Secret and call the Kubernetes API using a ServiceAccount token. These are two independent identities; evaluate both.

### Namespaces Are Not Absolute Security Boundaries

Namespaces group resource names and scope RBAC, quotas, NetworkPolicy, and Pod Security Admission. However:

- A ServiceAccount can be granted permissions across multiple namespaces or cluster-wide.
- A `ClusterRoleBinding` can grant broad permissions to an identity living in a specific namespace.
- `NetworkPolicy` is effective only if supported by the CNI and properly enforced.
- Pods with host access or `privileged` settings can break out of expected boundaries.
- Multiple namespaces still share kernels and nodes.

For multi-tenant environments requiring strong isolation, consider dedicated node pools, separate clusters, or separate cloud accounts/projects rather than relying solely on namespaces.

## 3. Scoping a Compromised Workload

When a container is compromised, start with the privileges processes inside the container can actually exercise.

### Inspecting Pod and Container Configurations

High-impact attributes:

- `privileged: true` grants extremely broad access to the host kernel.
- `hostPID`, `hostIPC`, and `hostNetwork` share host namespaces to varying degrees.
- `hostPath` can mount node files or directories into the container.
- Linux capabilities such as `SYS_ADMIN`, `SYS_PTRACE`, and `NET_ADMIN` expand process powers.
- `allowPrivilegeEscalation: true` allows processes to gain privileges through certain OS mechanisms.
- `runAsUser: 0` runs the process as root within the container/user namespace per runtime config.
- Container runtime or kubelet sockets mounted into a Pod can allow controlling other workloads or the node.
- `readOnlyRootFilesystem: false` permits writing to the container's filesystem, though this does not automatically mean writing to the host.

A container running as root inside a standard namespace is not automatically root on the host. Risk escalates sharply when combined with privileged mode, `hostPath`, host namespaces, dangerous capabilities, runtime sockets, or escape vulnerabilities.

### Inspecting ServiceAccount Identity

Every Pod runs under a ServiceAccount. If unspecified, Pods typically use the namespace's `default` ServiceAccount. Tokens are automatically mounted unless disabled on the Pod or ServiceAccount.

Inspect:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get serviceaccount <service-account> -n <namespace> -o yaml
kubectl get rolebindings -n <namespace> -o wide
kubectl get clusterrolebindings -o wide
~~~

Look for:

- `spec.serviceAccountName`.
- `automountServiceAccountToken`.
- Volumes and mounts containing tokens or credentials.
- `RoleBinding` and `ClusterRoleBinding` objects bound to the ServiceAccount.
- `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `bind`, `escalate`, `impersonate`, or `use` verbs on sensitive resources.

You can use `kubectl auth can-i` to check effective permissions for a subject:

~~~bash
kubectl auth can-i list secrets -n payments --as=system:serviceaccount:shop:orders-api
kubectl auth can-i create pods -n payments --as=system:serviceaccount:shop:orders-api
kubectl auth can-i --list --as=system:serviceaccount:shop:orders-api -n shop
~~~

The `--as` flag requires the caller to hold impersonation permissions for that subject. `can-i` evaluates runtime authorization; it does not prove whether a token was used or capture external non-Kubernetes access paths.

### Dangerous RBAC Permissions

Several permissions can expand blast radius:

| Permission | Risk |
|---|---|
| `get/list/watch secrets` | Reads credentials within the permitted resource scope |
| `create pods` | Creates Pods to access data, identities, or nodes per allowed configurations |
| `create/update/patch deployments` | Alters workload images, commands, or configurations |
| `pods/exec`, `pods/attach` | Executes commands or interacts with other containers |
| `create rolebindings` or `bind` | Grants roles where permissions and constraints allow |
| `escalate` | Creates/updates roles exceeding current privileges under RBAC-permitted conditions |
| `impersonate` | Calls the API as another identity |
| `nodes/proxy` | Accesses node proxy APIs; requires careful review as it can exceed expected scope |
| `create clusterrolebindings` | Can grant cluster-wide privileges unless blocked by escalation prevention rules |

Do not inspect only namespace `RoleBinding` objects. A `ClusterRoleBinding` can grant permissions to a ServiceAccount in another namespace. Trace groups, users, ServiceAccounts, and permissions inherited from `ClusterRole` objects.

### Tokens and Credentials Available in the Container

Credentials can reside in:

- Environment variables.
- Secret volumes or projected volumes.
- Application configuration files.
- Image layers or accidentally packaged build artifacts.
- Sidecars or shared volumes.
- Workload identity agents or sockets.
- SDK credential caches.

Once a process is compromised, treat any credential it could read or use as potentially exposed. Disable token auto-mounting for Pods that do not call the Kubernetes API:

Containers within the same Pod share the Pod's network namespace and IP address. They share filesystems or volumes only when explicitly mounted together, yet one compromised container can still call ports listened on by another container in the Pod. Inspect sidecars, init containers, and volume mounts when scoping impact.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: public-web
spec:
  automountServiceAccountToken: false
  containers:
    - name: web
      image: registry.example.com/web:3.2.0
~~~

If an application needs to call the Kubernetes API, create a dedicated ServiceAccount with minimal permissions for its role. Do not share one administrative ServiceAccount across multiple Deployments.

## 4. Assessing Network Reachability and Lateral Paths

Attackers frequently use compromised workloads to probe other services. Inventory both outbound connections a Pod can initiate and inbound sources able to reach it.

### NetworkPolicy

`NetworkPolicy` can restrict Pod ingress and egress if enforced by the network plugin. A default-deny policy for both directions is a strong baseline, opening only required flows afterward.

Example policy blocking ingress and egress by default in a namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy also blocks DNS egress unless a DNS allow rule exists. Add policies for DNS, ingress controllers, databases, and approved dependencies. Do not enable default-deny in production before mapping legitimate flows, or applications may break.

Example allowing `app: orders-api` Pods to reach DNS and the corresponding database in the same cluster:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Selectors and labels above must be adapted to your actual cluster. Standard `NetworkPolicy` lacks universal FQDN filtering or full Internet egress governance; those needs may require advanced CNI policies, egress gateways, or infrastructure firewalls.

### Targets to Examine During Investigation

- Kubernetes API server.
- DNS and service discovery.
- Databases, caches, queues, and object storage.
- Cloud provider metadata endpoints.
- Registries, CI/CD runners, and artifact stores.
- Identity providers, secret managers, and certificate authorities.
- Other internal services in the same cluster or peered networks.
- The Internet and permitted egress destinations.

Never assume a Pod can connect only to Services inside its own namespace. Cluster networking typically permits cross-namespace Pod communication unless blocked by policy or the CNI.

### Limitations of NetworkPolicy

Standard `NetworkPolicy` does not apply uniformly to all traffic types:

- Only traffic from or to selected Pods is governed by CNI policy semantics.
- `hostNetwork` traffic depends on CNI implementation and may not receive the same protection as standard Pod networking.
- `NetworkPolicy` does not replace node firewalls, cloud security groups, or egress gateway controls.
- `NetworkPolicy` does not enforce application-layer permissions inside databases or APIs.

When assessing blast radius, combine policy YAML review with flow logs or live network telemetry.

## 5. When Can a Workload Affect the Node?

Pods typically share a kernel with the node. A kernel or container runtime vulnerability can enable container escape. Additionally, Pod configurations can provide direct access paths to the host.

### Configurations Increasing Host Access Risk

| Configuration | Potential Impact |
|---|---|
| `privileged: true` | Removes many container restrictions, increasing device/kernel access |
| `hostPath` to `/`, `/etc`, `/var/lib/kubelet` | Reads or writes host data depending on mount permissions |
| Mounting `/var/run/containerd/containerd.sock` or Docker socket | Can control the runtime and containers on the node |
| `hostPID: true` | Observes the host process namespace; paired with other rights, can affect host processes |
| `hostNetwork: true` | Uses the host network namespace, expanding traffic visibility and transmission |
| `hostIPC: true` | Shares the host IPC namespace |
| Capability `SYS_ADMIN` | Broad privilege that can assist dangerous mount or namespace operations |
| Capability `SYS_PTRACE` | Can access other processes if OS conditions permit |
| Device mounts | Host device access can create sandbox escape paths |

A single setting does not always guarantee host compromise. Evaluate user IDs, capabilities, seccomp, AppArmor/SELinux, mount modes, runtime, and kernel version. Still, treat these settings as high-risk signals requiring clear operational justification.

### Data on the Node

If an attacker obtains root on a node, assess:

- All Pods and containers that ran on the node.
- Mounted Pod volumes and local ephemeral data.
- Secret volumes materialized on the node by kubelet for Pods.
- Container logs, writable layers, and runtime metadata.
- Kubelet client credentials and node identity.
- Cloud credentials attached to the node role/instance profile.
- Runtime, kubelet, and management agent sockets.

A node compromise does not automatically prove every node in the cluster is breached. However, the node may hold credentials or network paths reaching the control plane, registries, cloud APIs, or management systems. Verify each path individually.

### Distinguishing ServiceAccount and Node Identity

A ServiceAccount is a workload identity for calling the Kubernetes API. Node identity is kubelet/the node's identity when interacting with the control plane. Cloud workload identity or instance roles represent identities for cloud APIs. Each can hold distinct permissions and must be audited separately.

The Kubernetes Node authorizer restricts which objects kubelet can access based on node-Pod bindings, and the `NodeRestriction` admission plugin limits certain modifications kubelet can make to `Node` and `Pod` objects. These controls narrow kubelet permissions but do not replace protecting the node OS against root compromise.

## 6. Assessing Access to Shared Data and Services

Blast radius extends beyond Kubernetes objects. A Pod may have access to business systems far more valuable than the cluster itself.

| Resource | Credentials or Paths to Inspect | Scope to Determine |
|---|---|---|
| Database | Username/password, client certificates, IAM auth | Schemas, tables, rows, read/write, DDL |
| Object storage | Access keys, workload identities, signed URLs | Buckets, prefixes, read/write/delete, versioning |
| Message broker | SASL credentials, client certificates, tokens | Topics, consumer groups, publish/consume/admin |
| Cache | Passwords, ACL users, network access | Keyspaces, commands, flush/admin |
| Secret manager | Workload identities, API tokens | Secret paths, namespaces/projects, read/write |
| Container registry | Pull/push credentials | Repositories, tags, artifact deletion |
| CI/CD | Runner tokens, deploy credentials | Repositories, environments, cluster deployments |
| Cloud APIs | IAM roles, federated identities | Projects/accounts, resources, privilege escalation |

### Assessing Databases

Shared database credentials across multiple applications expand blast radius. If an `orders` Pod is compromised while holding credentials that read the entire database, an attacker can access data belonging to other services.

Best practices:

- Create separate database identities per service and environment.
- Grant permissions strictly on needed schemas/tables.
- Separate runtime privileges from migration/DDL privileges.
- Prefer short-lived credentials or workload identity where supported by the database.
- Monitor anomalous queries and audit logs.
- Rotate credentials upon evidence or suspicion of exposure.

### Assessing Object Storage and Volumes

Check which PVCs the Pod can read, whether volumes are mounted across multiple workloads, whether access modes fit, and whether object storage policies restrict prefixes. Access modes like `ReadWriteOnce` are not per-user authorization mechanisms; they govern how storage drivers attach/mount volumes.

For critical data, verify backups, snapshots, versioning, encryption keys, and snapshot deletion rights. An attacker permitted to delete both live data and backups can escalate damage from data loss to unrecoverable destruction.

### Credential Reuse

If the same password or token is reused across environments, exposing one workload can pivot into staging, production, or external systems. Investigations must locate everywhere that credential was issued, mounted, or cached. Do not rotate a Secret only in the current namespace if the underlying credential remains active elsewhere.

## 7. Assessing Escalation from Workload to Cluster

Certain Kubernetes permissions allow attackers to spin up additional workloads or alter configurations to widen impact.

For instance, permission to create Pods in a namespace can allow an attacker to:

- Create a Pod using a broadly privileged ServiceAccount if permitted to specify it.
- Reference Secrets in the Pod spec so kubelet mounts them into the container. Someone able to create Pods in a namespace can indirectly read Secrets they lack direct API `get` permission for, provided they know the Secret name and admission policies do not block that usage.
- Attach PVCs or ConfigMaps in the namespace within allowed limits.
- Request `hostPath` or `privileged` if Pod Security Admission/admission policies fail to block it.
- Launch workloads with different network paths than the original workload.

Actual capabilities depend on RBAC, admission, Pod Security Standards, quotas, policy engines, and resource access. Having `create pods` does not automatically permit every Pod configuration; admission and policies can reject them. Therefore, control workload creation rights alongside Secret read permissions, and use admission policies to restrict which Secrets/ServiceAccounts/volumes workloads can reference.

### Checking RBAC and Modifiable Resources

~~~bash
kubectl get rolebindings -A -o wide
kubectl get clusterrolebindings -o wide
kubectl get roles -A
kubectl get clusterroles
kubectl get serviceaccounts -A
kubectl get pods -A -o wide
kubectl get deployments,statefulsets,daemonsets -A
kubectl get jobs,cronjobs -A
~~~

Focus on finding:

- Roles or ClusterRoles containing `*` wildcards.
- Bindings targeting `system:authenticated`, broad groups, or shared ServiceAccounts.
- ServiceAccounts bound to `cluster-admin`.
- Permissions to create/modify workloads, RBAC, admission webhooks, or extension APIs.
- Pods with `privileged`, `hostPath`, host namespaces, or runtime sockets.
- DaemonSets running on all nodes with elevated host privileges.

Do not delete suspicious resources before capturing necessary information. A malicious DaemonSet can spawn Pods across many nodes; deleting it halts ongoing execution yet destroys part of the evidence. Coordinate containment with evidence collection.

### Control Plane and Admission

If an attacker gains rights to alter `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, CRDs, or controllers, they can manipulate how resources are created or processed. If the API server or etcd is compromised, blast radius can encompass the entire cluster.

Inspect:

- API server audit logs.
- Anomalous RBAC and binding modifications.
- Admission webhook endpoints, images, and certificates.
- Newly added or unexpected CRDs/controllers.
- Admin accounts, kubeconfigs, and CI/CD deploy identities.
- Secret encryption-at-rest and etcd/backup access controls.

With managed Kubernetes, providers manage portions of the control plane, yet customers remain responsible for protecting API access, IAM, nodes, workloads, audits, and cluster configuration.

## 8. Classifying Severity Based on Evidence

Not every alert signifies full cluster takeover. Classify severity according to verified access and evidence:

| Level | Indicators | Initial Assumed Scope |
|---|---|---|
| 1 - Workload limited | Anomalous process in container; no broad host, identity, or network privileges confirmed | Container, mounted data, and credentials readable by the process |
| 2 - Namespace exposure | ServiceAccount or network paths allow accessing multiple resources in the namespace | Workloads, Secrets, data, and services within permission scope |
| 3 - Cross-namespace / cloud exposure | Credentials or RBAC reach other namespaces, cloud APIs, or external services | Resources reachable via those identities/credentials |
| 4 - Node compromise | Evidence of host root, runtime socket abuse, or compromised node credentials | Pods on the node, node data, node identity, and onward reachable paths |
| 5 - Cluster/control-plane compromise | Cluster admin rights, API server/etcd access, or controller/admission persistence | Potentially entire cluster; verify every linked cluster/credential |

This is an initial triage framework, not an automated conclusion. Final severity must rest on logs, actual permissions, timestamps, accessed resources, and persistence evidence.

## 9. Preserving Evidence Before Altering the Scene

When compromise is suspected, immediately deleting Pods, restarting nodes, or rotating credentials can destroy evidence. Conversely, delaying containment too long lets the attacker keep operating. Coordinate across incident response, platform, and service owners to sequence actions properly.

### Evidence to Collect

- Pod YAML, owner references, labels, annotations, and image digest.
- Container status, restart counts, exit codes, and start/finish timestamps.
- Current logs and previous logs if retained.
- Kubernetes Events and audit logs.
- Node name, node conditions, and kubelet/runtime logs.
- Network flow logs, DNS logs, and firewall/egress logs.
- Cloud audit logs and identity activity.
- Database, broker, object storage, and secret manager audit logs.
- Image provenance, registry pull/push history, and CI/CD deployment history.
- Hashes of suspicious files or artifacts if safely collectible.

Example capturing Kubernetes state:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --all-containers
kubectl logs <pod-name> -n <namespace> --all-containers --previous
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
kubectl get node <node-name> -o yaml
~~~

`--previous` returns logs only for the prior container instance if still retained by the runtime. Audit logs, runtime logs, and flow logs typically must be retrieved from external logging/monitoring systems.

### Chain of Custody

Record who collected what, timestamps, sources, commands or tools used, hashes of exports, and evidence storage locations. Protect originals from modification; perform analysis on copies. Never paste tokens, passwords, or sensitive payloads into public tickets or chats.

### Balancing Evidence and Containment

If an attacker is actively exfiltrating data or destroying assets, cut off access immediately even if some volatile data is lost. Document the decision, timestamp, and impact. If forensic capability is available, snapshot volumes/nodes or capture memory/network per organizational runbooks before terminating.

## 10. Containing a Compromised Workload

Containment stops attackers from continuing data access or lateral movement. Exact steps depend on confidence, downtime tolerance, and workload type.

### Containment Actions to Apply

1. Block ingress traffic to the workload via gateway, load balancer, or policies.
2. Block egress to dependencies and the Internet via `NetworkPolicy`/CNI/firewalls.
3. Pause consumers or workers picking up new jobs.
4. Remove endpoints from Services by adjusting readiness/selectors under controlled procedures.
5. Isolate exposed credentials or identities.
6. Collect necessary evidence, then snapshot/terminate the Pod per plan.

`NetworkPolicy` can quarantine a Pod by label or selector, provided you verify CNI enforcement and avoid accidentally severing essential administrative paths. In severe incidents, infrastructure firewalls or security groups add an extra containment layer.

### Do Not Merely Delete the Pod

Deleting a Pod usually triggers its controller to spawn a replacement from the existing template. If the compromised image or configuration lives in the Deployment, the new Pod will be compromised too. Before restoring workloads, determine the root cause of compromise and update the image/configuration.

If preserving evidence is required, do not delete the Pod before exporting state and logs. If stopping the attacker immediately is paramount, rapid termination may be necessary; document that volatile evidence may be lost.

### Cordoning and Draining Nodes

`kubectl cordon` marks a node unschedulable for new Pods. It neither stops running Pods, isolates networking, nor removes an attacker holding node access.

`kubectl drain` evicts Pods cleanly, yet it can destroy volatile evidence or prompt controllers to reschedule Pods onto other nodes. Never rely on `drain` as the sole containment action for a suspected compromised node.

If a node is compromised:

- Collect metadata and evidence per procedure.
- Isolate the node at the network/cloud layer if ongoing attacker control is suspected.
- Cordon to block new scheduling.
- Decide on draining/terminating after weighing evidence, workload state, and recovery readiness.
- Typically prefer rebuilding the node from a trusted image rather than trying to "clean" a node whose integrity is lost.

## 11. Revoking Credentials and Identities

If an attacker could read a credential, assume it was copied outside the cluster.

### Kubernetes ServiceAccount Tokens

- Identify the ServiceAccount and every workload sharing it.
- Check whether tokens are projected, bound, and time-limited.
- Consider replacing the ServiceAccount or revoking the identity via cluster-supported mechanisms.
- Remove unnecessary `RoleBinding`/`ClusterRoleBinding` entries.
- Verify old tokens are no longer accepted or have expired per policy.

Deleting a Pod does not guarantee an exposed token is immediately invalidated everywhere. For time-bound projected tokens, expiration times and ServiceAccount status checks affect how the API server validates them. If tokens were exchanged for external non-Kubernetes credentials, revoke them in the issuing systems as well.

### Secrets and External Credentials

- Rotate database passwords, API keys, signing keys, and broker credentials.
- Revoke revocable certificates or tokens.
- Delete/reissue cloud access keys and IAM sessions.
- Revoke deploy tokens, registry push credentials, and CI/CD secrets if potentially exposed.
- Check everywhere credentials were reused, including staging, production, and partner systems.
- Verify new workloads receive rotated credentials and old credentials fail.

Order credential rotation carefully to avoid unplanned outages. For Secrets mounted into Pods or environment variables, updating the Secret does not automatically reload values into running processes; a workload rollout may be required once new credentials are ready.

## 12. Handling a Compromised Node

Node compromise is more severe than container compromise because attackers can impact co-located Pods, kubelet, the runtime, and local data.

### Node Investigation Scope

- Current and recently terminated Pods on the node.
- Volume mounts, `hostPath`, and local persistent volumes.
- Kubelet client certificates/configuration.
- Container runtime sockets, image caches, and writable layers.
- Node IAM roles or instance profiles.
- SSH/management access and administrative agents.
- Kernel, runtime, package, and boot image versions.
- Node labels/taints and whether workloads migrated to other nodes.

### Isolating and Replacing the Node

A standard workflow:

1. Flag the node for investigation and record its state.
2. Collect logs, process/network evidence, and snapshots per procedure.
3. Isolate the node from sensitive networks or cut off attacker management access.
4. Cordon the node to prevent new scheduling.
5. Identify which Pods could be affected and which credentials were materialized.
6. Drain or terminate workloads per the recovery plan.
7. Terminate the old node and provision a fresh node from a verified, patched image.
8. Verify the new node, runtime, kubelet identity, and policies before allowing workloads.

Do not trust a simple reboot to remove persistence. Attackers can modify systemd units, kubelet configs, binaries, startup scripts, image caches, or agents. Rebuilding from a trusted source restores integrity far more reliably.

### Local Storage and PersistentVolumes

Local PVs bind to specific nodes and become inaccessible when a node is destroyed. For critical data, assess snapshot/backup availability and recovery workflows. PVCs backed by off-node storage may survive, yet credentials or data on those volumes still require inspection.

## 13. Recovering Workloads and the Cluster

After containment, never restore service simply because new Pods report `Ready`. Verify image provenance, configurations, identities, and data integrity.

### Recovery Process

1. Confirm root cause and confirm the entry vector is closed.
2. Build or pull images from trusted pipelines/registries; verify digests and signatures if available.
3. Remove suspicious commands, init containers, sidecars, volume mounts, or admission changes.
4. Reissue ServiceAccounts and credentials with least privilege.
5. Restore data from clean backups if integrity was compromised.
6. Deploy the new workload into a verified environment.
7. Verify readiness, network policies, audits, and metrics.
8. Monitor for persistence or anomalous access post-recovery.

### Checking for Persistence

Search for resources or changes that could preserve attacker access:

- Unfamiliar Deployments, StatefulSets, DaemonSets, Jobs, and CronJobs.
- New Pods with unusual images, commands, or service accounts.
- New Roles, ClusterRoles, RoleBindings, and ClusterRoleBindings.
- New ServiceAccounts or Secrets.
- Unapproved Mutating/Validating admission webhooks.
- New CRDs/controllers/operators.
- Altered node labels, taints, authorized keys, or startup scripts.
- Modified CI/CD tokens, registry credentials, or cloud IAM policies.

Do not check only the initial namespace. If a compromised identity held cluster-wide rights, audit the entire cluster and all connected systems.

### Verifying Data Integrity

For databases, object storage, and queues:

- Compare checksums, versions, and record counts against trusted sources.
- Inspect audit logs for anomalous deletes/updates.
- Reconcile business transactions.
- Verify backups were taken prior to compromise and were not tampered with or deleted.
- Check encryption keys and backup access permissions.

## 14. Prevention: Reducing Privileges and Bounding Blast Radius

No single policy protects all layers. Combine identity, Pod security, networking, node isolation, image trust, and observability.

### Least Privilege for Workload Identity

- Give every application its own ServiceAccount.
- Disable `automountServiceAccountToken` when the Kubernetes API is unneeded.
- Grant namespace-scoped Roles/RoleBindings instead of broad ClusterRoleBindings.
- Avoid wildcard resources and verbs.
- Prevent runtime workloads from modifying RBAC, admission, or other workloads without justification.
- Separate deploy/migration permissions from request-handling permissions.
- Use cloud workload identities with narrow IAM scopes and short-lived credentials.

### Pod Security Standards and `securityContext`

Enforce Pod Security Admission at an appropriate level, preferring `restricted` for standard workloads. Reference container configuration:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
~~~

Applications needing file writes can mount `emptyDir` at exact temporary directories instead of leaving the root filesystem writable. If a specific capability is needed, add only that capability and document the reason.

Do not grant `privileged`, `hostPath`, `hostPID`, `hostIPC`, or `hostNetwork` to normal workloads. Use admission policies to block risky settings and review exceptions with owners, expiration dates, and defined scopes.

### Network Segmentation

- Default-deny ingress/egress by namespace or workload group.
- Allow connections only to needed dependencies.
- Use egress gateways/firewalls to govern Internet and metadata endpoint access.
- Separate management traffic from application traffic.
- Use TLS/mTLS where service-to-service authentication is needed.
- Monitor flow logs and anomalous DNS queries.

### Node Isolation

- Use dedicated node pools for sensitive workloads or tenants with differing trust levels.
- Use taints/tolerations and affinity to control placement.
- Prevent untrusted workloads from running on control-plane nodes or nodes holding admin credentials.
- Keep kernels, kubelet, and container runtimes patched.
- Enable disk encryption and protect node access.
- Restrict node cloud instance role permissions.

Taints and node affinity control scheduling; they do not replace network controls or stop an attacker who gains root on a node.

### Secrets and Data

- Enable encryption at rest for Kubernetes Secrets and etcd per cluster configuration.
- Restrict Secret read access; avoid granting `list/watch secrets` unnecessarily.
- Use external secret managers or short-lived credentials where appropriate.
- Never bake secrets into images or source repositories.
- Separate credentials by service, environment, and role.
- Isolate backups, snapshots, and encryption keys from runtime workload identities.

### Images and Runtime

- Permit only approved registries/repositories.
- Pin images by digest; verify signatures/provenance per policy.
- Scan vulnerabilities and update base images.
- Enable runtime detection for anomalous process, file, and network behavior.
- Restrict access to container runtime sockets.
- Write audit logs and centralize logs to a system nodes/workloads cannot tamper with.

## 15. Diagnostic Runbook When Workload or Node Compromise Is Suspected

### Step A: Identify Targets and Timelines

~~~bash
kubectl get pods -A -o wide
kubectl get nodes -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl describe pod <pod-name> -n <namespace>
~~~

Record Pod UID, node, image, ServiceAccount, owner, IP, start time, and anomalous indicators. Cross-check against deployment history and recent changes.

### Step B: Identify Identities and Permissions

~~~bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.serviceAccountName}'
kubectl get serviceaccount <service-account> -n <namespace> -o yaml
kubectl get rolebindings -n <namespace> -o yaml
kubectl get clusterrolebindings -o yaml
kubectl auth can-i --list --as=system:serviceaccount:<namespace>:<service-account> -n <namespace>
~~~

Locate Secrets/volume mounts, cloud identity annotations, token mounts, runtime sockets, and `hostPath`. Identify readable credentials and where those credentials are used.

### Step C: Identify Network Paths

~~~bash
kubectl get networkpolicies -A
kubectl get services,endpointslices -A
kubectl get pods -A -o wide
~~~

Combine CNI flow logs, DNS logs, cloud firewalls, and service mesh telemetry to trace actual connections. YAML policies state intent; flow logs confirm traffic occurred.

### Step D: Assess Node Exposure

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get node <node-name> -o yaml
kubectl describe node <node-name>
~~~

Inspect `privileged`, capabilities, host namespaces, `hostPath`, devices, runtime sockets, node roles, and co-located Pods on the node. If host compromise is indicated, expand the investigation to every workload that ran on that node during the relevant window.

### Step E: Containment and Recovery

Execute the incident response plan: preserve evidence where possible, cut off access paths, revoke credentials, isolate nodes if required, rebuild from clean sources, redeploy workloads, and monitor for persistence. Record who approved any action risking evidence loss or downtime.

## 16. Illustrative Scenario: Compromised API Pod

Suppose the `orders-api` Pod in the `shop` namespace is exploited through an application vulnerability.

Initial investigation findings:

- The Pod runs under ServiceAccount `orders-api`.
- The ServiceAccount has `get` on ConfigMaps in `shop`, and zero Kubernetes API permission to read Secrets.
- The Pod mounts a Secret containing database credentials.
- `NetworkPolicy` allows egress to database `data/orders-db:5432`, DNS, and a payment provider.
- The container runs non-root, unprivileged, with no `hostPath` and no runtime socket mounts.
- The Pod uses a cloud workload identity limited to writing objects under prefix `orders/`.

Analysis:

1. The attacker can read database credentials from the mount if the process has matching file permissions.
2. The attacker can connect to the database permitted by network policy; inspect database privileges to determine accessible schemas/tables and read/write rights.
3. The attacker can call the payment provider with the app's credentials; determine transaction permissions and idempotency.
4. The attacker can write objects under prefix `orders/`, yet cannot inherently read or delete other buckets.
5. ServiceAccount RBAC does not permit reading Secrets or editing Deployments via the Kubernetes API.
6. Pod configuration shows no obvious host access path; still check runtime/kernel and escape indicators if evidence warrants.

Containment:

- Block traffic to the Pod and halt new request processing.
- Collect Pod spec, logs, flow logs, and audit logs.
- Rotate database/payment credentials and cloud identity across their usage scope.
- Audit database activity, payment transactions, and object storage access.
- Replace the image from a clean pipeline and deploy new Pods with rotated credentials.
- Monitor for anomalous access after recovery.

The initial blast radius centers on the database, payment provider, and granted object prefix. There is no evidence suggesting cluster-wide compromise. Should evidence emerge of other tokens being read, node access, or RBAC creation, widen the investigation scope accordingly.

## 17. Self-Check

1. How does blast radius differ from the namespace of a compromised Pod?
2. Why must ServiceAccount tokens, RBAC, and cloud workload identities be evaluated as separate identities?
3. What extra risks can a Pod with `create pods` introduce? How do admission policies affect this?
4. Why is `kubectl cordon` insufficient to isolate a compromised node?
5. Which Pod settings can open a path from a container to the host?
6. Which essential DNS or operational traffic can default-deny `NetworkPolicy` inadvertently block?
7. When should evidence be collected before deleting a Pod, and when is immediate containment required?
8. Why does a node compromise require assessing all Pods that ran on that node?
9. If database credentials are exposed, which scopes must be determined before assessing impact?
10. Why is rebuilding a node from a trusted image generally safer than simply rebooting the node?

Determining blast radius is the process of tracing permissions, credentials, network paths, data, and infrastructure reachable by a workload or node. Through evidence-driven investigation, controlled containment, credential revocation, rebuilding compromised components, and testing security boundaries, clusters can recover without overlooking escalation paths or underestimating impact scope.
