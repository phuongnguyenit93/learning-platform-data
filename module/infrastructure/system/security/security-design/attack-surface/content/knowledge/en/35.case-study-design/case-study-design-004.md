# Building a Kubernetes Inventory

## Lesson Objectives

After this lesson, learners can:

- Define the scope and data sources needed to inventory a Kubernetes cluster.
- List assets from the control plane, nodes, namespaces, workloads, services, ingress, identities, networking, storage, and extension components.
- Describe relationships among assets, data flows, trust boundaries, and access paths.
- Assess exposure levels based on permissions, reachability, data, and business impact.
- Build an inventory with owners, evidence, update timestamps, and a maintenance process.

## 1. Case Study Context

An enterprise runs an e-commerce platform on Kubernetes. The cluster has namespaces for public applications, payment processing, observability, and platform components. The security team is asked to build an inventory to see what exists, which services are reachable externally, which workloads hold sensitive privileges, and which components need prioritized hardening.

The current inventory lists only nodes and deployments. The team lacks a complete picture of Ingress, NodePort Services, ServiceAccount permissions, NetworkPolicies, PersistentVolumes, deployed images, add-ons, and links to cloud IAM. Consequently, the team cannot accurately answer which workload receives an external request, which identity a workload uses, where it reads data, and which other services it can call.

The goal of this case study is to build an inventory usable for attack surface review, control prioritization, and change tracking. The inventory must describe both assets and their relationships. A mere list of Pod names is insufficient to understand attack paths.

## 2. Inventory Principles

### 2.1. Defining Cluster and Environment Boundaries

Before collecting data, confirm the cluster, context, cloud account, deployment region, environment, and owning team. Distinguish production, staging, development, and shared clusters. Clearly determine whether management clusters, workload clusters, test clusters, node pools, registries, secret managers, and backup systems are included.

An organization may have multiple clusters with very similar names. Therefore, each record needs stable identifiers such as cluster ID, cloud account/project, region, and verified context. Do not rely solely on a local context name to conclude cluster identity.

### 2.2. Inventorying Assets and Relationships

Each asset must be tagged with owner, purpose, environment, sensitivity level, and lifecycle state. Simultaneously record relationships, for example:

- Ingress or Gateway receives requests from a load balancer and routes to a Service.
- Service selects Pods via selectors and forwards requests to the workload.
- Pod runs containers from images in a registry and uses a ServiceAccount.
- ServiceAccount receives permissions from RoleBindings or ClusterRoleBindings.
- Pod reads Secrets, ConfigMaps, volumes, or cloud services via workload identity.
- NetworkPolicy, CNI, service mesh, and firewalls affect communication paths.

Namespaces help organize resources and scope certain permissions, but do not by themselves establish a complete security boundary. You must jointly examine RBAC, NetworkPolicy, Pod Security, admission policies, node permissions, and cloud IAM.

### 2.3. Recording Evidence and Timestamps

Each record must specify the data source, collection timestamp, collector person or process, and confidence level. Clearly mark whether data comes from declarative configuration, live state from the API, or observation from logs. A manifest may differ from the running state; a Pod may be recreated with a different image or configuration.

Do not put Secret values, tokens, private keys, or customer data into the inventory. Only record necessary metadata such as Secret name, namespace, type, management location, referencing workloads, last rotation date, and owner.

## 3. Asset Scope to Include in the Inventory

| Asset Group | Information to Record | Security Questions |
|---|---|---|
| Cluster and control plane | Cluster ID, Kubernetes version, API endpoint, public/private access, provider, region, audit logs | Who can access the API server? Are strong authentication and full logging enabled? |
| Nodes and node pools | Node name/ID, pool, OS, kubelet version, zone, labels, taints, addresses, and exposure | Are nodes properly patched? Are management ports and metadata endpoints overly exposed? |
| Namespaces | Name, labels, owner, environment, data classification, quotas, and policies | Does the namespace have a clear purpose? Do workloads of differing trust levels share it? |
| Workloads | Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod, replicas, image, digest, security context | What privileges do containers run with? Are mutable images, privileged mode, hostPath, or hostNetwork used? |
| Services and entry paths | Service type, ports, selectors, external IPs, Ingress, Gateway, host/path, TLS, and load balancers | Which services are reachable from the Internet or internal networks? |
| Identities and RBAC | Users/groups, ServiceAccounts, Roles, ClusterRoles, RoleBindings, ClusterRoleBindings | Which identities hold broad privileges, cluster-wide rights, or impersonation rights? |
| Networking | CNI, NetworkPolicy, service mesh, ingress/egress, DNS, firewalls, and security groups | Which workloads can talk to one another or reach the Internet? |
| Secrets and configuration | Secret/ConfigMap name, namespace, type, storage location, referencing workloads, rotation process | Are Secrets centrally managed, encrypted, and scoped properly? |
| Storage | PVC, PV, StorageClass, CSI, access mode, encryption, snapshots, backups, and retention | Where is data stored? Who can mount or restore it? |
| Supply chain | Registry, image, tag/digest, signer, provenance, SBOM, imagePullSecret | Are images from trusted sources and verified before deployment? |
| Add-ons and extensions | CNI, CSI, ingress controller, metrics, dashboard, operators, CRDs, admission webhooks | Which components have high privileges or expose extra APIs and network ports? |
| Cloud integrations | Workload identity, IAM roles, cloud load balancers, KMS, metadata service, and cloud storage | What cloud permissions can Pods receive? Are permissions scoped per workload? |
| Operations and monitoring | Audit policy, logs, metrics, alerts, backups, restores, change records | Can changes be detected and a request traced to a workload? |

## 4. In-Cluster Relationship Model

The diagram below illustrates a request path entering from outside into a workload, then accessing identities and data. An actual inventory diagram must be expanded for the organization's architecture, namespaces, and cloud integrations.

```mermaid
flowchart TD
    U[External client or system] --> LB[Load balancer]
    LB --> I[Ingress or Gateway]
    I --> S[Service]
    S --> P[Pod / Workload]
    P --> SA[ServiceAccount]
    SA --> RB[RoleBinding / ClusterRoleBinding]
    P --> SEC[Secret or ConfigMap]
    P --> PVC[PVC / PV]
    P --> NET[NetworkPolicy / CNI]
    SA --> IAM[Cloud IAM / Workload identity]
    IAM --> CLOUD[Cloud services]
```

When building the diagram, mark boundaries between the Internet and load balancers, between namespaces, between the cluster and cloud accounts, between workloads and secret managers, and between nodes and the control plane. These boundaries help identify where authentication, authorization, network filtering, and logging are needed.

## 5. Inventory Workflow

### Step 1 — Lock Down Scope and Read Permissions

List the clusters and cloud accounts authorized for inventorying. Confirm the responsible person, snapshot timing, level of detail, and retention policy. Prefer minimal required read permissions; do not grant `cluster-admin` solely for collection convenience.

Verify context before running commands:

```bash
kubectl config current-context
kubectl cluster-info
kubectl version
```

If the context, cluster ID, or cloud account does not match scope, stop collection and verify with the owner.

### Step 2 — Document Cluster, Nodes, and Namespaces

Collect control plane details, version, endpoints, and access configuration from the Kubernetes API and cloud platform. Record nodes, node pools, kubelet versions, operating systems, zones, labels, taints, and network exposure.

```bash
kubectl get nodes -o wide
kubectl get namespaces --show-labels
kubectl get resourcequota,limitrange -A
```

For each namespace, identify owner, environment, purpose, data classification, quotas, Pod Security, and applied policies. Namespaces lacking an owner or having unclear environment labels must go into a verification list.

### Step 3 — Collect Workloads and Images

List Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, and Pods. Record image repositories, tags, digests if available, replica counts, node placement, ServiceAccounts, security contexts, volume mounts, and statuses.

```bash
kubectl get deployments,statefulsets,daemonsets,jobs,cronjobs -A
kubectl get pods -A -o wide
kubectl get pods -A -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,SERVICEACCOUNT:.spec.serviceAccountName,HOSTNET:.spec.hostNetwork,HOSTPID:.spec.hostPID'
```

Deeply inspect container configurations to identify:

- `privileged`, `allowPrivilegeEscalation`, Linux capabilities, and `runAsUser`.
- `runAsNonRoot`, seccomp profiles, and `readOnlyRootFilesystem`.
- `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, and mounted host devices.
- Images using mutable tags like `latest`, images from unknown registries, or missing digests.
- Containers running as root, containing unnecessary shell/debug tools, or using the default ServiceAccount.
- Secrets, ConfigMaps, volumes, and cloud endpoints referenced by workloads.

Do not conclude a workload is secure just from a `Running` status. That status reflects Pod lifecycle, not proof that the image, permissions, or data flows are appropriate.

### Step 4 — Inventory Services, Ingress, and Access Paths

Record all Services, including `ClusterIP`, `NodePort`, `LoadBalancer`, and `ExternalName`; capture ports, targetPorts, selectors, and external IPs. Collect Ingress or Gateway API resources, hostnames, paths, TLS secrets, ingress classes, controllers, and backend Services.

```bash
kubectl get services -A -o wide
kubectl get ingress -A
kubectl get endpointslices -A
```

If the cluster uses Gateway API, inspect `Gateway`, `HTTPRoute`, and corresponding route types when CRDs are installed. Trace paths from public addresses or internal networks to load balancers, Ingress/Gateway, Services, and Pods. Check whether NodePorts or backends are directly reachable via nodes; Service type alone is insufficient to conclude a service is Internet-reachable, as it also depends on firewalls, routes, and load balancers.

### Step 5 — Inventory Identities and Permissions

List ServiceAccounts per namespace, Roles/RoleBindings, and ClusterRoles/ClusterRoleBindings. Record subjects, assigned roles, namespace or cluster scope, permissions to read Secrets, create Pods, exec into Pods, modify workloads, impersonate, and manage RBAC.

```bash
kubectl get serviceaccounts -A
kubectl get roles,rolebindings -A
kubectl get clusterroles,clusterrolebindings
```

Flag bindings granting `cluster-admin`, broad permissions across all namespaces, bulk Secret read rights, or workload creation rights capable of attaching other ServiceAccounts. Verify the owner and purpose of each permission. Inspect human identities, groups from the identity provider, and workload identities alike.

For cloud workload identities, record which IAM role or principal each ServiceAccount binds to, how trust policies restrict by cluster/namespace/ServiceAccount, and what cloud permissions the principal receives. Kubernetes permissions and cloud permissions are two layers that must be cross-checked together.

### Step 6 — Inventory Networking and Communication Boundaries

Record the CNI, NetworkPolicies, service mesh, ingress/egress gateways, DNS, firewalls, and node/load balancer security groups. Determine which namespaces or Pods can accept connections from which sources and call which destinations.

```bash
kubectl get networkpolicies -A
kubectl get services -A -o wide
```

Verify whether the CNI actually enforces NetworkPolicies. If no policies exist or the plugin does not support enforcement, default allow-all Pod-to-Pod behavior may still be in effect. Do not infer network isolation merely because NetworkPolicy YAML exists; verify selectors, ingress/egress rules, and actual behavior.

Document critical communication paths: Internet to application, application to internal APIs, service to database, workload to metadata/cloud APIs, node to control plane, and cluster to registry/secret manager. Mark which flows are required, which lack an owner, and which pass through enforcement layers.

### Step 7 — Inventory Secrets, Configuration, and Storage

Record names, namespaces, types, and workloads referencing Secrets/ConfigMaps. Identify whether Secrets originate from native Kubernetes Secrets, external secrets operators, cloud secret managers, or other injection mechanisms. Document encryption at rest, read permissions, rotation mechanisms, audit logs, and owners.

```bash
kubectl get secrets -A
kubectl get configmaps -A
kubectl get persistentvolumeclaims -A
kubectl get persistentvolumes
kubectl get storageclasses
```

The listing commands above do not need to read Secret contents. Do not export `data` or `stringData` of Secrets into reports; base64 encoding is not a protection mechanism. For ConfigMaps, inspect contents only in authorized environments and scopes, as operations teams sometimes mistakenly store sensitive information in them.

For PVCs/PVs, record consuming workloads, StorageClass, access modes, reclaim policies, data location, encryption, snapshots, backups, and retention periods. Identify whether volumes are mounted across multiple Pods or namespaces and who can create Pods to read those volumes.

### Step 8 — Inventory Supply Chain, Add-ons, and Cloud Integrations

Record registries, repositories, image digests, build sources, signatures, provenance, SBOMs, and image pull secrets. Flag whether images come from public or private registries, whether they are pinned by digest, and pre-deployment verification processes.

List CNI, CSI, ingress controllers, DNS, metrics, dashboards, policy engines, service meshes, operators, CRDs, and admission webhooks. For each add-on, record version, namespace, ServiceAccount, RBAC permissions, open ports, image source, owner, and update schedule. Add-ons can hold cluster-wide privileges and must be treated as critical assets.

Cross-check with the cloud to record load balancers, public IPs, IAM roles, KMS keys, object storage, metadata services, security groups, and controller-provisioned resources. The inventory should indicate which controller manages each cloud resource to prevent omissions or manual drift.

### Step 9 — Normalize, Link, and Check Completeness

Standardize cluster IDs, namespaces, resource kinds, names, UIDs, owners, and timestamps. Link assets by relationship rather than name matching alone. Compare counts from the API against platform dashboards, registries, CMDB, cloud inventory, and deployment logs.

Find gaps such as workloads without owners, Services without endpoints, Ingress pointing to nonexistent Services, Pods using unclear ServiceAccounts, Secrets without consumers, PVCs without owners, or images of unknown origin. Gaps must be logged and assigned for verification.

### Step 10 — Classify and Prioritize

Prioritize based on reachability, permissions, data, exposure level, and attack paths. A public workload with permission to read Secrets or call cloud APIs typically takes higher priority than an internal workload holding no sensitive data behind clear network boundaries.

| Priority Level | Example Finding | Handling Approach |
|---|---|---|
| Critical | Public API leading to a workload with cluster-admin rights or evidence of out-of-scope data access | Restrict access paths, preserve evidence, assess incident, and narrow permissions immediately |
| High | Unintended NodePort/Service exposure; unjustified privileged or hostPath workloads; overly broad bindings | Verify owner, isolate access path, and plan controlled remediation |
| Medium | Mutable image tags, missing owners, unclear NetworkPolicies, or Secrets without rotation schedules | Add controls, standardize metadata, and set remediation deadlines |
| Low | Incomplete operational labels, descriptions, or metadata without observed sensitive access paths | Update inventory and track in the next review cycle |

Do not downgrade severity merely because logs are absent if the cluster lacks auditing or telemetry. Clearly document uncertainty and request additional data.

## 6. Recommended Inventory Record Structure

An inventory row should represent an independently trackable asset or relationship. Recommended fields:

| Field | Meaning |
|---|---|
| `asset_id` | Stable identifier within the inventory |
| `cluster_id` | Cluster and cloud account/project hosting the asset |
| `kind`, `namespace`, `name`, `uid` | Resource kind and identifiers from Kubernetes |
| `owner`, `business_purpose` | Technical team and business purpose |
| `environment`, `data_classification` | Environment and data sensitivity level |
| `exposure` | Public, internal, cluster-only, node-local, or undetermined |
| `identity`, `permissions` | Related ServiceAccount, RBAC, and cloud principal |
| `network_paths` | Ingress, Service, egress, and communication dependencies |
| `image_digest`, `provenance` | Image source and immutable identifier |
| `data_store`, `secret_refs` | PVC/PV, Secret references, and storage locations |
| `evidence_source`, `observed_at` | Collection source and timestamp |
| `risk`, `confidence`, `status` | Priority level, confidence, and remediation status |
| `review_due`, `change_ref` | Next review date and change reference |

Not every asset type requires every field. Use a schema with fields suited to the resource type, while retaining identification, owner, environment, evidence source, and timestamp fields for reconciliation.

## 7. Illustrative Case Study Results

Suppose the team collects an inventory for cluster `commerce-prod` and finds the following assets. Resource names and data below are illustrative examples only.

| Asset | Relationships and Evidence | Initial Assessment | Priority |
|---|---|---|---|
| Ingress `storefront` | Host `shop.example.test` routes to Service `web` in namespace `storefront` | Public entry path with confirmed owner and backend; need to verify TLS and rules | Medium |
| Service `metrics-debug` | NodePort type in namespace `observability`; node security group allows broader sources than designed | Potentially reachable outside intended network tier; need to verify actual path and restrict sources | High |
| ServiceAccount `automation` | ClusterRoleBinding grants broad administrative rights; used by a scheduled Job | Privileges exceed obvious task needs; requires owner verification and privilege reduction | High |
| Deployment `catalog` | Image uses `latest` tag, missing digest in records | Difficult to verify exact running image and release origin | Medium |
| Namespace `payments` | Missing owner in CMDB; contains PVCs and Secret references | Unclear who is accountable for sensitive data | High |
| NetworkPolicy `storefront` | Has ingress policy but lacks egress policy; need to confirm CNI enforcement | Egress paths are not yet fully documented | Medium |

The team does not conclude a NodePort is definitely public solely from `type: NodePort`. The team cross-checks node subnets, routes, firewalls, security groups, and access logs. Similarly, ClusterRoleBinding permissions are modified only after confirming which APIs the Job actually needs and preparing a rollback plan.

### 7.1. Ordered Remediation Plan

1. Verify and restrict access paths to `metrics-debug`; check logs for unexpected requests.
2. Analyze required permissions for the `automation` Job, create a narrower Role/RoleBinding if the task only needs a single namespace, then test functionality.
3. Identify the owner of namespace `payments`, confirm data in PVCs and Secret references, and add backup, rotation, and recovery responsibilities.
4. Pin the `catalog` image by verified digest, add registry/provenance metadata, and inspect the release pipeline.
5. Confirm CNI NetworkPolicy enforcement, identify required egress flows, and add policies per approved design.
6. Update the inventory, save before/after evidence, log change tickets, and schedule retesting.

### 7.2. Case Study Completion Criteria

The case study is considered complete only when:

- Clusters and namespaces in scope are inventoried or have explicitly documented exceptions.
- Critical assets have owners, purposes, environments, and data classifications.
- Entry paths, identity permissions, network flows, stored data, and cloud integrations are linked.
- Findings have evidence, priority levels, remediation owners, and deadlines.
- Changes are retested; residual risks are documented and accepted by authorized approvers.
- A schedule exists to update the inventory on deployments, configuration changes, namespace creation, or service retirement.

## 8. Maintaining the Inventory Over Time

The inventory is living data. It must be updated when new clusters are created, node pools change, namespaces are added, workloads change images, Services/Ingresses change, RBAC permissions are granted, Secrets move storage locations, PVCs are created, or add-ons are upgraded.

Combine:

- **Automated collection:** scheduled reads from Kubernetes API, cloud inventory, registries, DNS, and CMDB.
- **Change events:** ingesting deployments, admissions, audit events, and IaC changes for timely updates.
- **Periodic reconciliation:** comparing live state against IaC, baselines, and owner lists.
- **Owner attestation:** requiring owners to confirm purpose, data, permissions, and deadlines for critical assets.
- **Exception tracking:** every asset lacking an owner or sufficient evidence must have an assignee and exception expiration date.

Retain change history to know when an asset appeared, changed permissions, or disappeared. Do not overwrite old snapshots if the organization needs incident investigation and drift comparison capabilities.

## 9. Mistakes to Avoid

**Listing only Pods and Nodes.** This misses Services, Ingress, RBAC, NetworkPolicies, Secret references, storage, add-ons, and cloud identities. The inventory must model the relationships forming attack paths.

**Treating namespaces as complete security boundaries.** Namespaces are only one part of the isolation model. You must inspect RBAC, network enforcement, admission, node privileges, and cloud IAM.

**Reading full Secret values to build the inventory.** Secret values are unnecessary for an inventory and create risky copies. Record only metadata and references.

**Assuming `NodePort` or `LoadBalancer` is always public.** Actual reachability still depends on routes, firewalls, security groups, and load balancer configuration. Verify the path.

**Trusting only manifests or point-in-time API snapshots.** Declarative config, running state, and observed behavior can differ. Record sources and timestamps for each piece of evidence.

**Ignoring add-on and controller permissions.** CNI, CSI, ingress controllers, operators, and admission webhooks can hold broad rights or control numerous resources.

**Lacking owners and review dates.** The inventory quickly becomes stale without accountable owners and update triggers.

## 10. Inventory Checklist

- [ ] Cluster ID, context, cloud account, region, and read-permission scope are confirmed.
- [ ] Control plane version, endpoints, nodes, node pools, and namespaces are recorded.
- [ ] Workloads, images, digests, ServiceAccounts, and security contexts are listed.
- [ ] Services, Ingress/Gateway, LoadBalancers, NodePorts, and corresponding backends are recorded.
- [ ] ServiceAccounts are linked to Roles, ClusterRoles, and bindings.
- [ ] CNI, NetworkPolicies, service mesh, ingress/egress, and firewalls are inventoried.
- [ ] Secret/ConfigMap metadata and references are recorded; secret values are not copied.
- [ ] PVCs/PVs, StorageClasses, encryption, backups, and data owners are recorded.
- [ ] Registries, image provenance, SBOMs, add-ons, CRDs, and webhooks are inventoried.
- [ ] Workload identities are linked to IAM roles and cloud services.
- [ ] Evidence sources, timestamps, owners, risks, and confidence levels are recorded.
- [ ] Reconciled with IaC, CMDB, cloud inventory, and logs; gaps assigned for resolution.
- [ ] Update and retest schedule set after changes.

## 11. Self-Check

1. Why must a Kubernetes inventory record both assets and the relationships between them?
2. What data must be collected to determine whether a Service is reachable from the Internet?
3. Why is a namespace insufficient to prove workloads are isolated?
4. Which fields should be included in the inventory of a workload processing sensitive data?
5. Why should Secret values not be exported into the inventory?
6. When should the inventory be updated, and how is historical evidence preserved over time?

## Conclusion

A Kubernetes inventory is valuable when it captures clusters, workloads, entry paths, identities, networking, data, and cloud integrations in a single reconcilable model. Start with clear scope and evidence sources, link assets along request and permission paths, and prioritize high-privilege or sensitive-data access paths. Maintaining owners, timestamps, and change history ensures the inventory continues to reflect the cluster's actual attack surface.
