# Managing Add-on Configuration, Versions, and Recoverability

Kubernetes provides the API server, scheduler, controller manager, and the declarative desired-state engine. To actually run applications on a cluster, **add-ons** are usually required—such as DNS, Pod networking, proxy/dataplane, CSI storage, metrics systems, Ingress/Gateway, certificate issuance, and extension controllers. A misconfigured add-on can disrupt hundreds of workloads even while the API server remains `Ready`; an incompatible upgrade can break Pod networking, prevent PVC mounting, starve HPA of metrics, or cause admission webhooks to block resource creation.

This lesson belongs to the **Control Plane Operations** chapter of the Kubernetes module and focuses on the question: **How do we manage add-on configuration, versions, and recovery in a verifiable, accountable, and reversible way?** Learners will build inventories, identify authoritative configuration sources, evaluate compatibility, prepare backups, sequence changes by dependencies, monitor impact, and handle incidents. Scope covers both self-managed and managed Kubernetes; actual operations must follow granted permissions and each platform's official management mechanisms.

> **Principle:** add-ons are part of cluster operational capability, not ordinary application Deployments. Never change or roll back an add-on solely because its Pods are `Running`. Verify that the capability it provides still works—such as DNS resolution, Pod communication, PV attach/mount, API admission, and custom controller reconciliation.

## 1. Distinguishing core control plane, add-ons, and external components

### 1.1. Dependency model

```mermaid
flowchart TD
    CP["Core control plane: API server, scheduler, controller manager, etcd"] --> API["Kubernetes API: objects, desired state, watch"]
    API --> OP["Add-on controllers / operators"]
    API --> NET["CNI, DNS, service dataplane"]
    API --> ST["CSI, storage controllers"]
    API --> OBS["Metrics, logging, monitoring"]
    API --> EDGE["Ingress / Gateway / certificates"]
    NET --> POD["Application Pods and Services"]
    ST --> POD
    EDGE --> POD
    OP --> POD
    OBS -.-> HPA["HPA and observability"]
    HPA -.-> POD
    EXT["IAM, cloud API, LB, registry, volume backend, external DNS"] -.-> NET
    EXT -.-> ST
    EXT -.-> EDGE
```

Each arrow illustrates a common functional relationship, not a claim that every cluster uses the same implementation. For instance, a CNI may **replace kube-proxy with an eBPF dataplane**, a cluster may run node-local DNS caching, and a managed cluster may hide certain control plane components.

| Category | Common examples | Potential consequences if unhealthy |
| --- | --- | --- |
| **Internal DNS** | CoreDNS, NodeLocal DNSCache if used | Pods cannot resolve Service/host names; apps report timeouts to dependencies |
| **Networking & Service dataplane** | CNI plugin, kube-proxy or replacement | New Pods fail sandbox creation, Pods lose connectivity, Services misroute |
| **Storage** | CSI controller/node plugins, snapshot controller if deployed | PVCs stuck Pending, `FailedAttachVolume`, `FailedMount`, snapshot/restore failures |
| **Metrics & autoscaling** | Metrics Server, custom/external metrics adapters | `kubectl top` or metric-driven HPA stops working properly |
| **Ingress/Gateway** | Ingress controller, Gateway controller, LB integrations | External traffic cannot reach apps, broken TLS/routing |
| **Certificates & policy** | cert-manager, admission webhooks, policy engines | Certificates fail to issue/renew; object creates/updates are rejected or slowed |
| **Extension controllers** | Operators managing CRDs/CRs, cloud controller integrations | Custom resources stop reconciling, external resources drift out of sync |

**Add-ons and CRDs have distinct lifecycles.** An operator Deployment can roll out quickly, whereas CRD schemas, custom resources (CRs), and external system state managed by the operator may require dedicated migration steps. Backing up a Helm release does not automatically back up every CR, Secret, PV, or add-on database.

### 1.2. Who is authorized to manage which components?

Before making any change, identify whether the add-on is managed by:

- **Managed service provider control-plane/node add-ons:** installed/versioned through the provider's node pool/add-on APIs with dedicated upgrade rules and customization limits. Never edit internal resources if the platform will reconcile and overwrite them.
- **Kubeadm or self-managed system manifests:** managed via bootstrap automation, addon managers, platform team scripts/IaC, or static manifests. Review the process used to build the cluster.
- **Helm releases:** chart version, app version, values, and release history must all be cross-checked.
- **GitOps:** desired state lives in Git/OCI artifacts and is reconciled by Argo CD, Flux, or another controller; `kubectl edit` changes may be reverted.
- **Operators:** CRDs/CRs serve as the configuration API; the controller deploys child resources. Editing an operator-owned Deployment may be overwritten during reconciliation.
- **Out-of-cluster management:** part of the setup ties into cloud networks, firewalls, IAM, external LBs, storage backends, or DNS providers.

A single add-on can span **multiple management layers**—for example, GitOps deploys a Helm chart, Helm installs CRDs, and the operator creates Deployments/Secrets. Document **who owns each layer** so two controllers never fight over the same field.

## 2. Building an inventory before changing anything

### 2.1. Gathering cluster footprint

Example read-only commands:

```bash
kubectl config current-context
kubectl cluster-info
kubectl version
kubectl get nodes -o wide

# System workloads and components often live in kube-system,
# though add-ons may reside in dedicated namespaces or be provider-managed.
kubectl -n kube-system get deployments,daemonsets,statefulsets
kubectl -n kube-system get pods -o wide
kubectl get namespaces
kubectl get apiservices
kubectl get customresourcedefinitions
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Cluster-scoped commands may be denied by RBAC; record permission boundaries rather than assuming an add-on does not exist. When many CRDs exist, filter by name/API group and save output within approved scope.

If Helm CLI and release read access are available:

```bash
helm list -A
helm history coredns -n kube-system
helm status coredns -n kube-system
helm get values coredns -n kube-system --all
```

`coredns` is merely an **illustrative release name**, not a guaranteed name on every cluster. `helm get values --all` reveals effective values including chart defaults for that release; cross-check the chart version and IaC/GitOps sources rather than treating one values dump as the sole config source.

### 2.2. Inventory fields to maintain

| Attribute | Meaning / verification source |
| --- | --- |
| Name & function | Whether the add-on provides DNS, CNI, CSI, metrics, admission, routing, or an operator |
| Installation source | Managed add-on API, Helm, GitOps, operator, manifests/kubeadm |
| Owner & scope | Platform/security/network/storage team; cluster, namespace, and cluster-wide resources |
| Versions | Chart version, app/driver version, image digest, CRD/API version, and corresponding Kubernetes minor version |
| Desired configuration | Git commit, chart version/OCI digest, values overlays, CR specs, provider add-on config |
| Secret sources | Secret/ExternalSecret or provider store, key owner, and access scope |
| Dependencies | API server, webhooks, CNI, DNS, CSI, IAM, cloud APIs, registries, StorageClasses, LBs |
| Data to protect | CRs/CRDs, configs, keys/certificates, external resources, PVs, databases, leader state |
| Health & SLOs | Pod readiness, APIService availability, DNS success, network packet loss, mount latency, reconciliation backlog |
| Recovery plan | Rollback method, downgrade limits, backup/restore, authorized operators, and RTO/RPO |

Never write raw passwords, bootstrap tokens, or private keys into inventory tables. For Secrets, record **reference names, storage locations, permission scope, and approved recovery steps**.

### 2.3. Proving which version is actually running

Do not rely blindly on the `latest` image tag or chart version alone:

```bash
kubectl -n kube-system get deployment coredns -o yaml
kubectl -n kube-system get daemonset kube-proxy -o yaml
kubectl -n kube-system get pods -o wide
```

Run these only if those objects exist; many clusters use different names or architectures. From Pods/Deployments, compare `spec.template.spec.containers[].image`, `status.containerStatuses[].imageID`, rollout history, and management labels. `imageID` helps confirm the actual image digest running in the runtime, whereas tags can be mutated without fixed content.

**Chart**, **controller image**, **sidecar images**, **CRD schemas**, and **backend versions** do not always match. A CSI release may include multiple sidecars (provisioner, attacher, resizer, snapshotter); upgrading only the main controller while sidecars remain incompatible can break storage workflows.

## 3. Source-of-truth configuration management and reproducibility

### 3.1. Versioned desired-state configuration

Every add-on should have a reproducible configuration package:

- Chart version or manifests **pinned** by appropriate tag/commit or digest from a trusted source.
- Reviewed values/configs separating defaults from environment-specific overrides.
- Required namespaces, RBAC, service accounts, CRDs/CRs, and policies.
- Secret references (never committing plaintext credentials).
- Required external objects/infrastructure: IAM roles, LBs, DNS zones, object storage, volume backends.
- Installation/recovery sequence ordered by dependencies plus post-deploy checks.

**Illustrative** desired-state config for a DNS release in a GitOps repository:

```yaml
# Example desired-state metadata only, not a schema applicable directly
# to every CoreDNS chart.
addon:
  name: cluster-dns
  owner: platform
  source: helm
  chart: dns-chart
  chartVersion: "1.2.3"
  appVersionExpected: "1.11.x"
  valuesFile: environments/prod/dns-values.yaml
  approvalRequired: true
  smokeTests:
    - dns-service-resolution
    - dns-external-resolution
```

The `addon` field is an operator convention, not a Kubernetes API resource. Version numbers only illustrate inventory structure, **not a recommendation to install any specific CoreDNS/chart release**. In practice, pull charts and versions from verified add-on or vendor release channels.

### 3.2. Preventing drift and unintended live edits

If an add-on Deployment is managed by Helm/GitOps, `kubectl edit deployment ...` alters **live state directly**. Reconciling controllers may overwrite it, or the next upgrade may wipe out forgotten edits. Normal workflow:

```mermaid
flowchart LR
    PR["Config/chart version PR"] --> REV["Review: compatibility, security, rollback"]
    REV --> CI["Schema validation + render/diff"]
    CI --> CD["GitOps/Helm/provider apply per change"]
    CD --> CL["Live cluster"]
    CL --> MON["Health, metrics, and smoke tests"]
    MON -.->|Drift / failure| PR
```

If an emergency live edit is required to restore service, record the timestamp, modified resources/fields, and reason, then backport the change to the **authoritative config source** to prevent drift or reversion. Some managed add-ons **disallow** direct edits or permit tuning only through supported fields.

### 3.3. ConfigMaps, Secrets, and runtime settings

- **ConfigMaps:** unsuitable for credentials; updating a ConfigMap does not mean running processes reloaded the config. Environment variables are usually read only at container startup; projected volumes update asynchronously, yet the app must support reloading.
- **Secrets:** protect with RBAC, encryption, and least-privilege access; protect keys and rotation paths in backups.
- **Helm values/CR specs:** chart upgrades or operator reconciles can touch many objects. Inspect diffs and field ownership.
- **Admission webhooks:** certificates, `caBundle`, Service endpoints, and `failurePolicy` govern whether API requests get blocked when a webhook is unavailable.
- **Node add-ons:** updating CNI/CSI DaemonSets can affect every Node, especially when rolling multiple Pods concurrently; throttle rollout speed and verify Node OS/kernel compatibility.

An API server accepting a configuration **does not prove** the add-on loaded and operates with it. Check rollout status and execute functional tests.

## 4. Version management and compatibility matrices

### 4.1. Never upgrade just because a new image exists

Before changing an add-on version, verify:

| Compatibility pair | What to verify |
| --- | --- |
| Kubernetes API ↔ add-on | Does the add-on support both current and target Kubernetes minor versions? |
| Chart ↔ image/controller | Which app/sidecar/CRD versions does the chart deploy, and did values structure change? |
| CRD schema ↔ custom resources | Were fields added/removed, served/storage versions shifted, conversion webhooks or data migrations required? |
| CSI ↔ kubelet/Node/backend | Are CSI node plugins, external sidecars, OS/kernel, filesystems, and cloud/storage drivers compatible? |
| CNI ↔ kernel/kube-proxy/dataplane | eBPF/kernel features, IPAM, routing, NetworkPolicy, and kube-proxy replacement mode |
| DNS ↔ Services/networking | DNS Service IP, cluster domain, upstream resolvers, caching, and network policies |
| Metrics API ↔ HPA | Is `metrics.k8s.io`/adapter available, are metrics accurate, and does scaling continue working? |
| Webhook/API aggregation ↔ TLS | CA trust, certificates, Service DNS, APIService availability, and timeouts |
| Add-on ↔ IaC/provider | Does the managed add-on mechanism support overrides and a specific upgrade path? |

Kubernetes defines a **version skew** policy for core components, but do not assume every add-on must match `kube-apiserver`'s minor version. Each add-on vendor maintains its own **compatibility matrix**. A chart version also rarely equals the underlying application version.

### 4.2. Sequence changes by dependency order

While no universal order fits every cluster, practical rules apply:

1. Verify current add-ons support the **target control plane version** before upgrading the control plane; if the vendor requires add-ons to be prepared first, follow that matrix.
2. After upgrading the control plane, update remaining add-ons **in vendor- and dependency-validated order**, preserving compatibility for kubelets/Nodes still at mixed versions during rolling upgrades.
3. For CNI and CSI, check versions of both controllers and node plugins, rollout order, concurrent Node count, and impact on running Pods.
4. For CRDs/operators, verify **served versions**, **storage version**, conversion webhooks, and migration tools before removing older APIs.
5. For admission webhooks or APIServices, keep endpoints/certificates ready during updates because failures can block the very resource edits needed to recover.
6. Test critical behaviors after each layer; avoid bundling multiple interdependent add-on upgrades into one big change without matching rollback plans.

### 4.3. CRDs and conversion webhooks

When modifying a CRD, distinguish:

- `spec.versions[].served`: API versions still enabled for client use.
- `spec.versions[].storage`: the version used to persist new objects.
- `status.storedVersions`: versions historically persisted in storage; dropping an older version may require a verified **storage migration**.
- `spec.conversion` and its webhook: if the webhook is unavailable or has invalid certs, reading/writing CRs can fail.

**Never delete old CRD versions or an entire CRD just because a new chart stopped declaring it.** Deleting a CRD can cascade-delete all corresponding custom resources, wiping configuration/control state irreversibly. `helm rollback` also **does not automatically revert** CRD migrations or restore deleted CRs.

Example read commands:

```bash
kubectl get crds
kubectl get crd <crd-name> -o yaml
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
```

Replace `<crd-name>` with a real CRD. Only after identifying the CRD's group/resource can you inventory custom resources by namespace/cluster scope and retention rules.

### 4.4. Artifact integrity and supply chain

For high-privilege add-ons (CNI, CSI, admission, certificate controllers):

- Use approved chart/image sources and verify checksums/signatures/SBOMs if required by policy.
- Pin artifact versions/digests so identical contents can be redeployed.
- Review changes to `securityContext`, capabilities, host mounts, RBAC, and cloud identities between versions.
- Avoid installing charts from arbitrary repos during incidents.
- Explicitly include RBAC, cluster-scoped CRD, and cloud IAM changes in change reviews.

The strictness of security checks depends on organizational policy, yet at minimum you must know **which version is running, where it came from, and with what configuration**.

## 5. Controlled add-on change workflow

### 5.1. Before changing: establish a recovery path

A change plan should specify:

1. **Scope:** add-on, cluster/namespaces, potentially affected workloads; is suitable canary/staging available?
2. **Current/target versions:** chart/app/sidecar/CRD API versions, release source, and support matrix.
3. **Config delta:** values, CRD/schemas, RBAC, ServiceAccounts, DaemonSet strategy, NetworkPolicies, Secrets/certs.
4. **Recovery points:** Git revision, release history, backups of required CRs/Secrets, persistent data snapshots, and infra configs.
5. **Impact & window:** Pod/Node headroom, PDBs, deadlines, and abort criteria.
6. **Verification:** observation commands, functional smoke tests, error budgets, and detection time goals.
7. **Rollback/roll-forward:** criteria for each option, especially around CRD/data migrations.
8. **Accountable owners:** platform, network, security, storage, service on-call, and execution authority.

If an upgrade does not support schema downgrades, "rollback" may require **restoring data from backup or rolling forward with a fix**. Never promise an instant downgrade merely because `helm rollback` exists.

### 5.2. Render and review changes before deployment

In Helm environments, **illustrative** example:

```bash
# Read-only or client-side render: substitute real release/chart/version values.
helm list -A
helm history <release-name> -n <namespace>
helm get values <release-name> -n <namespace> --all

helm template <release-name> <chart-ref> \
  --namespace <namespace> \
  --version <target-chart-version> \
  -f <reviewed-values.yaml>
```

`helm template` renders manifests locally; that output **does not guarantee** API admission, CRDs, or backends will accept them upon deploy. Combine schema validation, diff tools, RBAC/cluster-scoped checks, supported dry-runs, and environment testing.

Never run `helm upgrade` directly on a release managed by GitOps/provider when control belongs elsewhere. For managed add-ons, use provider-supported CLI/API/console workflows and track status in both the provider and Kubernetes.

### 5.3. Roll out in small steps and verify functionality

A typical workflow:

```mermaid
flowchart TD
    A["Inventory + compatibility + owner"] --> B["Verifiable backup/restore point"]
    B --> C["Review config and render/diff"]
    C --> D["Test in staging or supported canary"]
    D --> E{"Tests and approvals pass?"}
    E -->|No| F["Revise plan; keep current version"]
    E -->|Yes| G["Apply via authoritative management source"]
    G --> H["Monitor rollout + API + functionality"]
    H --> I{"SLOs/health pass?"}
    I -->|Yes| J["Record actual version/config and close change"]
    I -->|No| K["Halt change; roll back or roll forward per matrix"]
    K --> L["Re-verify data, CRDs, workloads, and dependencies"]
```

For DaemonSet add-ons (CNI, CSI), pay close attention to `updateStrategy`, `maxUnavailable`, relevant PodDisruptionBudgets, and Node impact. For DNS, multiple replicas and PodDisruptionBudgets help, yet check multi-Node placement. For admission webhooks, errors can disrupt API requests even when the Deployment appears healthy.

**Never treat `kubectl rollout status` as the sole completion check.** A finished Deployment rollout does not confirm DNS resolution, HPA metrics, volume attach/mount, or custom controller reconciliation.

## 6. Backup and recovery: define "what must be restored"

### 6.1. Four layers of data to protect

| Layer | What does it hold? | Recovery mechanism |
| --- | --- | --- |
| **Configuration source** | GitOps manifests, Helm charts/values, provider add-on settings, CR specs, IAM/IaC | Pin revisions/artifacts and re-apply from authoritative sources |
| **Kubernetes API state** | Deployments, CRDs/CRs, ConfigMaps, Secrets, Roles/Bindings, webhook configs, APIServices, release metadata | Supported backups/snapshots; export and restore in proper order/ownership |
| **Persistent data & keys** | PVCs/PVs, snapshots, databases, TLS private keys, CAs, external secret stores | Independent encrypted backups, key management, restore tests, filesystem/driver constraints |
| **Out-of-cluster state** | Cloud IAM, LBs, DNS, networks/security groups, volume backends, registries, cloud add-on config | IaC/provider backups and platform recovery procedures |

**Etcd backups do not replace all layers above.** An etcd snapshot protects most Kubernetes API state in self-managed clusters when captured properly with key protection; it does not contain volume backends, application databases, artifact registries, or out-of-cluster cloud resources.

On managed clusters, operators typically **lack direct access to etcd or etcd snapshots**, so they must rely on supported Kubernetes backup tools, GitOps/IaC, data volume snapshots, and provider recovery SLAs. Never attempt kubeadm etcd restore procedures on a provider-managed control plane.

### 6.2. Restoring an add-on differs from reinstalling a chart

Consider reinstalling an operator while forgetting its CRDs/CRs:

- The operator Deployment may show `Available=True`.
- Yet custom resources declaring workloads are gone, leaving the controller nothing to reconcile.
- Or CRs exist, yet an old schema/storage version is incompatible with the new controller.
- Or Secrets holding CA keys changed, breaking webhook or certificate chain trust.
- Or PV/backend lacks required data even though the PVC is `Bound`.

Therefore, a **recovery point** must include matching objects, keys, and **a version capable of reading them**. Know which controllers regenerate child resources from CRs/desired state and which resources hold irreplaceable data.

### 6.3. Safe backup practices

When designing backups, specify:

- **RPO** (Recovery Point Objective): maximum acceptable data/config loss.
- **RTO** (Recovery Time Objective): maximum acceptable time to restore add-on capability.
- Scope: clusters, namespaces, resource kinds, labels/owners, and related CRDs/CRs.
- Schedule, storage location, retention, encryption, read controls, and survivability if the source cluster dies.
- Consistency between volume snapshots and databases; application backups may require quiesced/transaction-aware snapshots.
- Encryption keys and certificates must have independent recovery paths, never stored unprotected alongside backups.
- Verify backups **actually restore** in an isolated environment. A backup file existing on disk does not prove successful restoration.

A backup inventory plan might look like:

```yaml
# Example operational metadata only, not a Kubernetes resource
recoveryPlan:
  addon: certificate-controller
  owners:
    - platform
    - security
  restoreInputs:
    - git-revision
    - helm-chart-and-values
    - crd-and-custom-resource-backup
    - encrypted-secret-and-ca-key-backup
  externalDependencies:
    - dns-provider-credentials
    - outbound-access-to-issuer
  verification:
    - api-webhook-available
    - existing-certificates-readable
    - test-certificate-renewal
  rpo: defined-by-service-owner
  rto: defined-by-service-owner
```

This is an illustrative governance schema; real RPO/RTO values must be measurable figures accepted by service owners, not placeholder strings.

### 6.4. Restoring etcd or Kubernetes backups

In self-managed clusters, etcd snapshot/restore is a **high-privilege control plane operation**. It requires a version-specific runbook, understanding of multi-member topology, certificates, endpoints, cluster data, and isolation/restart plans. Never run an etcd restore on a live cluster just to repair an ordinary add-on.

With Kubernetes backup tools such as Velero or equivalents, evaluate:

- Does the tool support all needed resource kinds, CRDs, cluster-scoped objects, and volume snapshots/file backups?
- In what order must CRDs and controllers be restored to avoid validation/conversion webhook errors?
- Are provider-managed resources allowed to be manually restored?
- Must Secrets, ServiceAccount tokens, cloud identities, and LBs be reprovisioned on the target cluster?
- Should objects with specific UIDs/`resourceVersion`/`status` be restored verbatim or recreated by controllers?
- Are StorageClasses/CSI drivers and volume snapshots compatible with the target zone/cluster?

A `kubectl get -o yaml` export captured for reading **is not automatically** an apply-ready manifest: server-managed metadata, `status`, and infrastructure references may need stripping or conversion by backup/restore tooling. Never blindly re-apply all internal control plane objects when recovering a new cluster.

## 7. Designing realistic rollback and roll-forward plans

### 7.1. What can roll back, and what cannot?

| Change | Reversibility | Limitations |
| --- | --- | --- |
| Deployment image/ConfigMap managed via manifests | Usually reversible by restoring Git revision and rolling out | Old image must still read new data/config formats |
| Helm chart/release | May have Helm history for `helm rollback` | CRD migrations, side effects, off-cluster data, and cloud configs do not auto-revert |
| New CSI/CNI version | Only if vendor supports downgrade | Node runtime/kernel/driver state and attached volume data may be incompatible |
| CRD schema/storage version | May require separate migration/restore | Downgrading API versions can lose data or make CRs unreadable |
| CAs/certificates and Secrets | Requires backup or rotation plan | Replacing root keys can break webhook/client trust |
| Out-of-cluster resources (LBs, volumes, IAM) | Per IaC/provider recovery procedure | Certain deletions/data moves cannot be directly undone |

**`helm rollback` is only one step** in a recovery strategy. It does not replace database backups, PV snapshots, CR states, or key handling. If a chart places CRDs inside `crds/`, CRD lifecycle handling also differs from regular templates; verify how the chart manages them.

### 7.2. Shape of a Helm rollback (for recognition only)

```bash
# Inspect release history:
helm history <release-name> -n <namespace>

# State-changing operation; run only when plan allows downgrade
# and CRD/data migrations have been cross-checked:
helm rollback <release-name> <known-good-revision> \
  -n <namespace> \
  --wait \
  --timeout 10m
```

Never run `helm rollback` if the release is reconciled by GitOps without also updating desired state there: the controller may push the broken version back. For managed add-ons, use provider-supported rollback/version pinning; downgrades might not be supported.

### 7.3. When downgrade is impossible

Choose a **roll-forward fix** when schemas/data migrated incompatibly or the provider only supports moving forward. While fixing:

1. Limit blast radius if safe isolation exists (for example, pausing rollout to remaining Nodes).
2. Restore critical functionality with a patched version compatible with current data state.
3. Keep backups and an audit trail of CRD/Secret/IAM edits.
4. Check whether resources created while the add-on was broken need reconciliation.
5. Verify functional metrics, not just the new Deployment becoming `Ready`.

Sometimes the safest option is **restoring the entire environment from a consistent backup** or standing up a fresh cluster per DR runbooks. Data and control plane owners must participate in that decision.

## 8. Observing and diagnosing add-on incidents

### 8.1. Basic read workflow

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl -n kube-system get deployments,daemonsets,statefulsets
kubectl -n kube-system get pods -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Once exact add-on name and namespace are confirmed:
kubectl -n kube-system describe deployment coredns
kubectl -n kube-system rollout status deployment/coredns --timeout=90s
kubectl -n kube-system logs deployment/coredns --all-containers --tail=200 --timestamps
```

The `coredns` commands apply only if the cluster has a Deployment by that name in `kube-system`. For CNI/CSI DaemonSets or other namespaces, substitute real objects and namespaces; to inspect logs accurately, specify the Pod and `-c`. Multi-replica Deployments often require checking logs of **individual Pods** rather than relying on one aggregated output.

Add-on Pods being present does not confirm the capability works. Inspect all layers:

| Layer | Reliable signals |
| --- | --- |
| Kubernetes object | `metadata.generation`, `status.observedGeneration`, rollout status, desired/available replicas, conditions |
| API registration | CRD `Established`, APIService `Available`, webhook Service/EndpointSlice/certificates |
| Pod & Node | `Ready`, restart counts, Events, CPU/memory, liveness/startup, topology/taints |
| Dependencies | Cloud APIs/IAM, storage backends, registries, external DNS/LB, webhook CA |
| Actual function | DNS resolution, Pod sandbox creation, PVC attach/mount, metrics reads, CR reconciliation, cert issuance |
| Workload impact | Pending/ContainerCreating Pods, 5xx, timeouts, HPA not scaling, queue backlogs, incidents |

### 8.2. CoreDNS: Pod DNS stops resolving

**Symptoms:** apps receive `no such host` or timeouts calling Service names; CoreDNS Pods may still show `Running`.

Inspect:

```bash
kubectl -n kube-system get service
kubectl -n kube-system get endpointslices
kubectl -n kube-system get deployment coredns -o wide
kubectl -n kube-system logs deployment/coredns --tail=100
```

Filter to the real DNS Service and Pods. In a test cluster, use an **authorized test Pod** with appropriate DNS tools to test resolving cluster Service names and external hostnames. Correlate NetworkPolicies, CNI, upstream resolvers, `Corefile`, cluster domain config, caching, and CoreDNS endpoints.

CoreDNS unavailability does not mean the API server is dead; commands talking directly to the API IP still run while apps fail DNS lookups. Never edit `Corefile` or delete DNS Pods before saving current config and identifying the add-on owner.

### 8.3. CNI: Pods fail sandbox creation or lose connectivity

**Symptoms:** `FailedCreatePodSandBox`, CNI plugin timeouts, IPAM IP exhaustion, broken routes/NetworkPolicies; some Nodes may be hit harder than others.

Inspect `kubectl describe pod` on failing Pods, their assigned/target Nodes, the CNI DaemonSet, logs from the right container/node, kernel/network compatibility, and cluster IP capacity. CNI manipulates Node networking; **mass CNI rollouts** can sever connectivity across the entire cluster, including the path needed to roll back. Use staging/canary, batch limits, and out-of-band infrastructure access if cluster networking breaks.

Do not automatically equate Service connectivity loss with CNI failure: `kube-proxy`/dataplane, NetworkPolicies, DNS, and Ingress can also cause it.

### 8.4. CSI: PVCs/Pods fail provisioning, attach, or mount

**Symptoms:** PVC `Pending` with `ProvisioningFailed`, Pod `ContainerCreating` with `FailedAttachVolume`/`FailedMount`, multi-attach when a StatefulSet Pod moves Nodes.

Read PVCs/PVs/StorageClasses, Pod Events, CSI controller/node DaemonSets, and VolumeAttachments **if the driver uses attach**:

```bash
kubectl -n app get pvc
kubectl -n app describe pvc <claim-name>
kubectl -n app describe pod <pod-name>
kubectl get storageclasses
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments.storage.k8s.io
```

Not every CSI driver uses `VolumeAttachment`. Failures may stem from backend quotas, IAM, topology, driver mismatch, filesystems, `mountOptions`, node plugins, or a lingering previous writer. **Never delete PVCs/PVs/VolumeAttachments or force-detach** merely to clear red alerts; verify data safety and fencing first.

### 8.5. Metrics Server and HPA

`kubectl top` failing or HPA reporting missing CPU/memory metrics points to the metrics pipeline:

```bash
kubectl top nodes
kubectl top pods -n app
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
kubectl -n app describe hpa <hpa-name>
```

That APIService name is common for the Metrics API, though actual components and versions must be verified in the cluster. Check Metrics Server logs, kubelet scraping TLS/certificates, networking, and APIService `Available` status. HPA may retain current replicas or skip calculation depending on metric failure mode and scaling logic; do not assume every HPA immediately scales to a fixed count when metrics drop.

### 8.6. Admission webhooks or API aggregation blocking operations

**Symptoms:** creating/updating Deployments, Pods, or CRs fails with `failed calling webhook`, x509 errors, timeouts, or `no endpoints available`; this can block remediation actions too.

```bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get apiservices
kubectl get endpointslices -A
```

Inspect `clientConfig`, `caBundle`, `timeoutSeconds`, `failurePolicy`, selectors, and webhook Services; check controller Pods/Services/EndpointSlices, certificate expiry, and networking. **Never flip `failurePolicy: Ignore` or delete webhooks in production just to "unblock" the API** without assessing policy/security risk and getting owner approval. For CRD conversion webhooks, failures can render CRs unreadable; careless workarounds can be riskier than the initial failure.

## 9. Typical operational scenarios

### Scenario A: after DNS chart upgrade, new Pods fail Service resolution

**Evidence:** DNS rollout finished, yet smoke tests from Pods return NXDOMAIN/timeouts and apps show rising DNS errors. The chart change altered Corefile/upstream settings or Service `targetPort`.

**Assessment:** Pod `Ready` does not reflect DNS functionality across all paths; compare actual diffs against baseline, CoreDNS logs, CNI/NetworkPolicies, and Service endpoints.

**Action:** halt further changes, restore compatible config or release via the owning tool, verify DNS across multiple Nodes and namespaces, and monitor traffic post-recovery. If CRD/data changes occurred, do not assume `helm rollback` suffices.

### Scenario B: after CSI driver upgrade, Pods with PVCs hit FailedMount

**Evidence:** the new CSI controller runs cleanly, yet CSI node DaemonSets on other Nodes haven't updated or backend credentials are invalid; Pods stay `ContainerCreating` with mount timeout Events.

**Assessment:** inspect controller, sidecars, node plugins, backend versions, Node topology, and VolumeAttachments if applicable; a Ready controller Deployment does not prove Node plugins work.

**Action:** pause rollout on remaining Nodes, protect volumes, check the supported version matrix and logs, restore a supported version per runbook, and verify apps read/write safely with no double writers.

### Scenario C: HPA stops scaling after Metrics Server upgrade

**Evidence:** Metrics Server Pods are Running, yet `kubectl top` errors, APIService shows `Available=False`, or HPA reports `FailedGetResourceMetric`.

**Assessment:** the metrics pipeline may have discovery, TLS, or kubelet communication failures. Missing metrics break autoscaling even while existing app replicas keep serving.

**Action:** check APIService, Metrics Server logs, and TLS/Node connectivity; restore compatible version/config and confirm HPA resumes scaling decisions. Temporary approved capacity buffers may be needed.

### Scenario D: webhook certificate expires, breaking API requests

**Evidence:** the webhook Deployment/cert controller is Running, yet `kubectl apply` returns x509 errors or `failed calling webhook` due to invalid Service endpoints/trust.

**Assessment:** certificate trust and webhook reachability are part of API functionality—not an app scheduler or image bug.

**Action:** renew/restore the certificate via the add-on's mechanism, ensure `caBundle` stays synchronized, and verify test requests. If fail-closed is an intentional policy requirement, never switch to fail-open casually just to push changes through.

### Scenario E: operator upgrade breaks CRD conversion

**Evidence:** the new operator is Ready, yet `kubectl get <custom-resource>` fails on conversion webhook or unserved version errors; existing CRs hold data needing migration.

**Assessment:** CRD/storage-version/conversion compatibility issue; rolling back the image might not even read already-converted CRs.

**Action:** pause automated reconciliation/migrations per runbook, take appropriate backups, follow the vendor-supported migration path, and verify CRs/CRDs/schemas, object states, and dependent resources after recovery.

### Scenario F: direct ConfigMap edit gets reverted by GitOps

**Evidence:** an operator was patched via `kubectl edit` for temporary relief, and minutes later the ConfigMap/Deployment reverted to the prior broken version.

**Assessment:** another authoritative desired-state controller is reconciling. Locate the owning GitOps release/application and commit.

**Action:** update configuration in the authoritative source, review/deploy the tested version, and confirm drift stops returning. Avoid disabling the GitOps controller just to preserve an unreviewed live edit.

## 10. Practicing in a test environment

### 10.1. Observation and inventory lab

On a lab cluster or authorized environment, pick **one low-impact, recoverable add-on**. Do not choose CNI, production CSI, or security-enforcing admission webhooks for your first experiment.

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n kube-system get deployments,daemonsets
kubectl get apiservices
kubectl get crds
helm list -A
```

From the output, draft an inventory entry for one add-on: owner, current version, images, chart/CRDs, Git revision, ServiceAccount/RBAC, dependencies, smoke tests, and restore inputs. `helm list` is helpful only when Helm installed and tracks the release.

### 10.2. Preparing a reversible change

In the lab, use a **non-essential** release you own, e.g., `demo-addon` in namespace `lab-addons`. Prepare known chart/values, backups of relevant manifests/CRs/Secrets, and steps to return to pre-test state. Replace every placeholder below with real values.

```bash
# Read-only or client render:
helm status demo-addon -n lab-addons
helm history demo-addon -n lab-addons
helm get values demo-addon -n lab-addons --all

# Render for review:
helm template demo-addon <chart-ref> \
  -n lab-addons \
  --version <target-chart-version> \
  -f <reviewed-values.yaml>
```

Never store raw Secrets in lab repos or public outputs. Helm release history tracks revisions, yet separate backups remain necessary for resources outside Helm's scope.

### 10.3. Test upgrade and observe

The command below **modifies the cluster**; run it only in a lab after verifying chart, namespace, permissions, and rollback readiness:

```bash
helm upgrade demo-addon <chart-ref> \
  -n lab-addons \
  --version <target-chart-version> \
  -f <reviewed-values.yaml> \
  --wait \
  --timeout 10m
```

`--wait` waits for Helm's readiness checks; it **does not** replace functional smoke tests or API/CRD checks. If an upgrade fails, do not blindly run rollback on every release: first check whether schema/data migrations or external side effects occurred.

Then inspect:

```bash
helm status demo-addon -n lab-addons
helm history demo-addon -n lab-addons
kubectl -n lab-addons get deployments,daemonsets,statefulsets,pods
kubectl -n lab-addons get events --sort-by=.metadata.creationTimestamp
```

Run the lab release's functional smoke test and monitor metrics/error rates. Record before/after versions and config diffs. If practicing recovery, revert strictly to a verified compatible revision and lab backups.

### 10.4. Add-on outage and restore verification drill

In an **isolated authorized environment**, simulate a non-functional add-on (for instance misconfiguring a test endpoint) and restore via the prior Git/Helm revision. Never delete CRDs or PVCs holding real data just to simulate disaster.

A drill succeeds when:

1. Exact pre-failure config and version are known.
2. Failure is detected by a **functional smoke test**, not merely Pod Ready status.
3. Recovery runs through the source of truth and resources/Secrets/CRs remain consistent.
4. No drift recurs; controllers do not push the broken config back.
5. Real RTO/RPO are measured and lessons added to runbooks.

## 11. Release, recovery checklists, and common traps

### 11.1. Pre-update checklist for add-ons

- **Ownership:** who manages the release and has change authority? Managed service, Helm, GitOps, or operator?
- **Compatibility:** verified against Kubernetes API, kubelet/Nodes, CRD/API versions, sidecars, kernel, and CSI/CNI/backends?
- **Config source:** pinned versions/charts/image digests, values, CR specs, external IAM, and Secret references stored, reviewed, and versioned?
- **Dependencies:** what impact on DNS, Pod networking, Services, storage, admission, and HPA during change?
- **Blast radius:** can it be tested in staging/canary or rolled out incrementally? Can you still reach the cluster if networking/add-on breaks?
- **Data safety:** are CRDs/CRs, Secrets/keys, PVs/databases, and off-cluster resources backed up, encrypted, and restore-tested?
- **Rollback:** can chart/app downgrade? What is the rollback path for CRD/data migrations? When must you roll forward?
- **Availability:** do PDBs, replicas, zone placement, capacity, and maintenance windows suffice?
- **Verification:** are functional smoke tests, APIService/webhook checks, metrics, error rates, and abort thresholds clear?
- **Audit:** are owner, change ID, timestamp, manifest diff, and final version recorded?

### 11.2. Dangerous misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "An add-on is just Pods, so Ready rollout equals success." | Run functional smoke tests for DNS, networking, CSI, APIs, metrics, or reconciliation |
| "Chart version equals Kubernetes version." | Charts, apps, sidecars, CRDs, and Kubernetes each have separate compatibility timelines |
| "`helm rollback` undoes CRDs and databases too." | Helm does not automatically revert CRD migrations, external side effects, or persistent data |
| "Etcd backups include PVs and cloud load balancers." | API state snapshots do not replace storage backend and external resource backups |
| "Managed clusters let you edit any add-on with kubectl." | Providers may restrict or overwrite edits; use supported APIs/mechanisms |
| "Live ConfigMap edits are the source of truth." | GitOps/Helm/operators may overwrite them; changes belong in authoritative config sources |
| "Metrics Server failing means the app is definitely down." | Apps may still serve; autoscaling/observability are what degrade |
| "No `VolumeAttachment` means CSI is broken." | Some CSI drivers do not require a controller attach step |
| "If a webhook fails, just set `failurePolicy: Ignore`." | Can disable admission/security enforcement; requires explicit risk review and approval |
| "Delete the CRD and reinstall to clear an operator bug." | Deleting a CRD can wipe out all corresponding CRs and control data |
| "A broken CNI can always be rolled back with kubectl." | Losing the dataplane or Node API access requires out-of-cluster recovery paths |
| "Having a backup file is enough." | Restore capability must be verified with matching versions, keys, and dependencies |

## 12. Self-check questions

1. Distinguish a **core control plane component** from an **add-on**. Name three add-ons and what capabilities users lose when they fail.
2. Why must you know whether CoreDNS/CSI is managed by Helm, GitOps, or a managed provider before changing versions?
3. A Helm chart upgrade succeeded, yet custom resources cannot be read due to a conversion webhook error. Is rolling back the chart enough? Why or why not?
4. Which data categories are **not** protected by an etcd snapshot alone?
5. Metrics Server Pods are Running, yet HPA cannot fetch metrics. Which API/application signals should you inspect?
6. When rolling out a CNI DaemonSet, why verify Node/kernel compatibility, rollout limits, and out-of-band infrastructure access?
7. When an expired webhook certificate blocks Pod creation, why can switching `failurePolicy: Ignore` be risky?
8. A team live-patched an add-on Deployment, and Argo CD reverted it. What workflow fixes the root issue?
9. Compare rolling back a stateless Deployment against recovering an operator with CRDs/CRs, Secrets, and cloud resources.
10. Beyond `kubectl get pods`, which measurements prove RTO/RPO and true recovery for a DNS or storage add-on?

**Expected outcome:** learners manage add-ons as part of control plane operations—establishing clear ownership and config sources, keeping inventories and compatibility matrices current, sequencing updates by dependencies and blast radius, backing up all data layers, designing realistic rollback/roll-forward plans, and verifying health through the actual capabilities each add-on delivers. Kubernetes continuously reconciles desired state, yet **recoverability is trustworthy only when configuration, software, data, and external infrastructure all have verified reproduction paths**.
