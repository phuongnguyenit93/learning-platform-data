# Managing Manifests, Secrets, and Configuration Needed to Rebuild a Cluster

## 1. Objective: Rebuild the Service, Not Just the Nodes

In Kubernetes, the API server and controllers continuously drive resources toward a **desired state**. However, if the entire control plane is lost or a new cluster must be built after an outage, Kubernetes cannot automatically know which Deployments, Services, RBAC, StorageClasses, CRDs, and external integration configs had been applied unless a trustworthy source remains.

To **rebuild a cluster and restore workloads safely**, three asset groups must be preserved and verified:

1. **Desired-state declarations:** YAML manifests, Helm charts and values, Kustomize overlays, GitOps configurations, policies, and component versions.
2. **Secrets and trust material:** Secret sources, registry/cloud access credentials, encryption/decryption keys, required CAs and certificates, mechanisms to recreate or re-issue credentials.
3. **Data and foundational configurations:** etcd snapshots if choosing to restore old state; volume/database data backups; IaC and network, DNS, IAM, storage, and load balancer configurations so the new cluster can serve traffic.

This lesson belongs to the **Backup and Recovery** topic in Kubernetes operations: focusing on **managing manifests, secrets, and configuration needed to rebuild a cluster**, from inventory and storage through recovery drills. Examples use Git, Kustomize, and self-managed Linux clusters; the same principles apply to Helm, GitOps controllers, and managed Kubernetes services when adapted to provider tools.

**Running scenario:** a cluster runs the `orders-api` API, Ingress, HPA, a ServiceAccount with restricted RBAC permissions, a database-connection Secret, and a PVC. After an infrastructure outage, the team must build a replacement cluster in another region. Having only the Deployment file is insufficient: the app also needs cluster networking, image registry, ingress DNS, restored database, valid Secrets, and matching storage.

## 2. Clarify Recovery Goals Before Backing Up

There are two major paths, which can complement one another:

| Recovery Approach | Primary Data Source | Strengths | Key Limitations |
| --- | --- | --- | --- |
| **Restore cluster state from etcd snapshot** | Consistent etcd snapshot, control plane/PKI config, compatible runbook. | Restores many API resources to snapshot time; useful for control plane incidents. | Does not automatically contain PV data or external cloud resources; depends on topology, versions, cluster identity, encryption keys, and safe restore procedures. |
| **Build new cluster and apply declarative state** | IaC + manifests/Helm/GitOps + Secret sources + application data backups. | Auditable, suited for infrastructure replacement, tested from scratch, avoids total reliance on stale etcd state. | May miss dynamic state/objects created outside Git; requires managing dependency order and stateful data. |

**RPO (Recovery Point Objective)** is the acceptable data loss measured in time, while **RTO (Recovery Time Objective)** is the target time to restore the service. For example, a 15-minute RPO and 2-hour RTO mean backup schedules and recovery procedures must prove both thresholds, including databases/volumes, not just API resources.

Distinguish further:

- **Manifest backups** preserve desired descriptions, not database data or volume filesystem contents.
- **etcd snapshots** preserve API data at capture time, potentially including Secrets if stored in etcd, but **do not back up PV data bytes**.
- **VolumeSnapshots/database backups** preserve application data at tool-supported levels; consistency, replication, logs, and cross-storage restores must be accounted for.
- **Cloud/provider backups** may include infrastructure, yet may lack GitOps versions, secret keys, or workload re-attachment capability.

For critical services, recovery choices must align with **consistency among API state, application data, and external configuration**. Successfully rebuilding a Deployment while the Secret pointing to the database is lost is not a successful service recovery.

## 3. Inventorying What to Keep: Manifests, Sources, and Owners

Every asset type must have a **source of truth**, version, backup location, emergency access permissions, recreation steps, and verification method.

| Asset Group | Examples to Manage | Source to Keep | Recovery Notes |
| --- | --- | --- | --- |
| **Cluster infrastructure** | Node pools, VMs, subnets, routes, firewalls, IPs, load balancers, IAM, DNS, region/zone. | IaC, provider configs, module versions, topology docs. | Do not rely on random IPs or unrecorded manual edits. |
| **Control plane configuration** | Kubernetes version, API endpoint, service/pod CIDRs, DNS domain, admission/audit, encryption provider, etcd topology. | Protected provisioning configs, release docs, runbooks. | Some attributes are hard or impossible to change after cluster creation. |
| **Platform components** | CNI, CoreDNS, CSI, ingress/gateway controller, metrics-server, certificate manager, secret controller, GitOps controller. | Charts/releases/digests, values, operator configs, compatibility matrix. | Many workloads will not start or receive traffic before add-ons are ready. |
| **API extensions** | CRDs, conversion webhooks, APIServices, operators. | Helm/chart/operator manifests, CRD versions, conversion configs. | Compatible CRDs and controllers must exist before applying matching CRs. |
| **Workload declarations** | Namespace, ConfigMap, Deployment, StatefulSet, DaemonSet, Service, Ingress/Gateway, Job/CronJob. | Manifests, Kustomize overlays, Helm values, image digests/versions. | Do not copy runtime state like `Pod.status` as declarative sources. |
| **Policies and identity** | RBAC, ServiceAccount, NetworkPolicy, Pod security, quotas, PDBs, webhooks. | Reviewed Git, permission lists, IdP/IAM configs. | Identities and external IAM bindings must be recreated before workloads use them. |
| **Sensitive information** | App Secrets, registry tokens, signing keys, TLS certs, DNS/cloud credentials. | Secret manager, encrypted Git, or separate encrypted backup store. | Need a way to fetch/decrypt and rotate without exposing plaintext. |
| **Persistent data** | Databases, PV/PVCs, object storage, snapshots/backups, recovery logs. | Data backup tools, CSI-compatible snapshots, database PITR. | PV names, zones, StorageClasses, or CSI drivers may differ on recovery. |
| **External integrations** | Public DNS, third-party webhooks, external databases, message brokers, OAuth redirect URLs, registries. | IaC, secret manager, runbook, owner documentation. | A new cluster may require new hostnames, credentials, callbacks, and allowlists. |
| **Observability and ops** | Alert rules, dashboards, SLOs, audit sinks, backup schedules, runbooks, contacts/escalation. | Versioned Git/configs and protected ops repositories. | Post-recovery must verify service health, not just Pod Running status. |

**Rule:** backups require **both data and the ability to read/apply that data**. For instance, intact encrypted files without keys/KMS policies, charts in a deleted registry, or a Git repo sitting inside the failing infrastructure all drastically inflate recovery time.

## 4. Managing Manifests as the Source of Desired State

### 4.1. Choosing Declarative Structure and Separating Responsibilities

GitOps/IaC records versions, enables review, recreates configuration, and diffs changes. A reference structure:

~~~text
recovery-source/
├── infrastructure/
│   ├── networking/              # VPC/subnet/firewall/DNS/LB via IaC
│   ├── cluster/                 # Kubernetes version, node pools, IAM
│   └── dependencies/            # Registry, external data services
├── platform/
│   ├── bootstrap/               # CNI, DNS, and paths enabling GitOps
│   ├── operators/               # CSI, ingress, cert manager, metrics...
│   ├── crds/                    # Versioned API extensions
│   └── policies/                # RBAC, NetworkPolicy, admission, quotas
├── apps/
│   └── orders-api/
│       ├── base/                # Shared workloads, zero plaintext Secrets
│       └── overlays/
│           ├── staging/
│           └── production/
├── clusters/
│   └── production/
│       └── kustomization.yaml   # Components to apply to production cluster
├── versions.lock                # Locked versions/image digests/charts
└── runbooks/
    └── cluster-rebuild.md       # Execution order, conditions, and checks
~~~

This is an organizational example, not the only standard. You can use Helm charts, Terraform, Kustomize, or GitOps controllers; what matters is that **the canonical configuration home is clear**, without multiple sources overwriting the same resource without precedence rules.

Practical rules:

- **Pin versions** for Kubernetes, IaC providers, modules, Helm charts, operators, CRDs, and container images; for critical images, pin digests to avoid mutable tags.
- **Separate base from environment overlays**: replica counts, storage classes, domains, regions, policies, and endpoints can differ between staging and production.
- **Use reviews and CI** for schema, policy, syntax, and dependencies. Ensure Git repositories are backed up to another failure domain and accessible if the primary IdP fails.
- **Keep live changes synced with Git**: if hotfixing with `kubectl patch`, reconcile and promote accepted changes back into declarative sources; avoid prolonged drift.
- **Keep version locks and provenance**: know the exact chart/operator/image used when recovery is required, even if registries/chart repos change.

### 4.2. Do Not Treat Raw `kubectl get -o yaml` as Recovery Manifests

Live objects contain many system-generated fields: `metadata.uid`, `resourceVersion`, `generation`, `managedFields`, controller annotations, `status`, owner references, and allocated address info. Copying them verbatim into Git and applying to another cluster can fail or restore unintended semantics.

For example, `Service.spec.clusterIP`, `metadata.uid`, `PersistentVolume.spec.claimRef`, old `ServiceAccount` tokens, and `Pod.status` must be evaluated when migrating clusters; they should not be treated as reusable default configuration.

**Declarative sources** should describe operator-controlled parts: intentional specs/labels/annotations, secret references, selectors, policies, and versions, allowing new controllers and the API server to rebuild runtime state. When forced to export YAML from a cluster because sources are missing, inspect each resource kind, strip system fields, and verify no sensitive data leaks before using it as a temporary source.

## 5. Secrets: Must Be Recoverable Without Storing Plaintext in Git

Kubernetes `Secret` holds sensitive data inside `data` as **base64 encoding for YAML representation**, **not security encryption**. Anyone authorized to read Secrets via the API can decode original values. Secrets can be encrypted when stored in etcd if the cluster configures encryption at rest, yet that **does not automatically protect** exported YAML files, backups, or logs.

Management models to choose from:

| Model | Source to Back Up | Conditions Needed to Recover | Risks to Control |
| --- | --- | --- | --- |
| **External secret manager** (Vault/cloud secret manager) | Reference metadata, IAM/policies, secret versions or names; secret manager's own data source and DR plan. | Bootstrap identity/credentials, network, secret controller, existing secret versions. | If the secret manager sits in the failed region or IAM isn't built yet, workloads fail to fetch secrets. |
| **Encrypted Secrets in Git** (e.g., SOPS) | Ciphertext, policies/recipients, decryption workflow, change history. | Independently recoverable decryption keys or KMS plus access permissions. | Losing keys renders backups useless; exposing both keys and ciphertext leaks secrets. |
| **Controllers generating Secrets from external sources** (External Secrets, cert-manager, operators) | CRD/config/controller versions, Store, issuers, original secret sources. | Controllers + CRDs bootstrapped in proper order; external sources ready. | Creating custom resources before controllers and identity exist causes prolonged Pending states. |
| **Direct backup of Secret objects** | Encrypted backup copies, access controls, checksums, keys. | Compatible restore tooling; handling tokens/keys/certs post-restore. | Contains sensitive data in snapshots; may include expired or needing-rotation credentials. |

No single model fits every workload. What matters is **clearly designating a single source of truth per secret**, preventing multiple controllers or manual edits from overwriting values simultaneously.

### 5.1. Example Secret Reference in a Deployment

Suppose `orders-db-credentials` is provisioned by the chosen secret mechanism and exists in the same namespace before the Deployment serves traffic:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

**The digest in the example is a placeholder**; replace it with a valid SHA-256. The manifest contains no password. Merely referencing a Secret is still insufficient for recoverability: procedures must specify **where the Secret comes from, who can fetch it, how the right version is verified, and when rotation is required**. Re-issued Secrets may require restarting or rolling out the application to update if consumed via environment variables.

### 5.2. Decryption Keys, Certificates, and Bootstrap Permissions

Prepare before an incident occurs:

1. **KMS/decryption keys:** if using SOPS or encryption at rest, store keys per policy, separate access permissions, and test unlocking in the DR environment. KMS permissions may depend on the old cluster's IAM; have an emergency identity issuance plan.
2. **CAs and certificates:** identify which ones need restoring with old identity (so clients keep trusting them) and which should be reissued; keep certificate chains, metadata, and rotation runbooks. Protect private keys in separate stores, never public repos.
3. **Bootstrap credentials:** how to install the secret controller/GitOps controller when no controller exists yet to fetch secrets for itself. Avoid circular dependencies.
4. **Registry pull credentials:** ensure images/charts remain pullable from the recovery region; maintain registry mirrors or source-switching plans if the primary registry is unreachable.
5. **Syncing rotations:** backing up ciphertext or snapshots after secret changes must stay synchronized with the lifecycle of the secret manager, application, and database.

**Encrypting Secret data in etcd:** if using `EncryptionConfiguration` on the API server or a KMS provider, protect the **configuration, key material, and KMS path** under compatible workflows. If only an etcd snapshot containing ciphertext remains without decryption capability, some resources may be unreadable/unrecoverable as expected. Rotation/re-encryption must follow guidance for the running version.

**Never place** raw kubeconfigs, ServiceAccount tokens, private keys, `Secret.data`, `stringData` values, or unencrypted `etcd.db` files into Git, CI logs, tickets, or learning materials. Even backups in private stores need expirations, access audits, and revocation/destruction procedures.

## 6. Configurations to Remember for New Cluster Compatibility

### 6.1. Infrastructure Identification and Configuration

Parameters typically locked down in runbooks:

- **Kubernetes distribution and version**, install/upgrade methods, control plane topology, and version-skew constraints.
- **Service CIDR, Pod CIDR, cluster DNS domain**, DNS resolvers, API endpoint/VIP addresses, certificate SANs, and network overlay/routing.
- **CNI, kube-proxy or replacement**, network policies, IPAM, egress NAT, proxies, and paths to registries/secret managers.
- **CSI drivers, StorageClasses, snapshot classes, topology zones**, volume encryption, access modes, and reclaim policies.
- **Ingress/Gateway, load balancers, TLS issuers, ExternalDNS**, hostnames, DNS TTLs, cloud public IPs, and traffic-shift procedures.
- **OIDC/IdP, cloud IAM, workload identity, ServiceAccounts, and RBAC**, admission/audit policies, Pod Security Admission, NetworkPolicies, and quotas.
- **Cluster Autoscaler/HPA/metrics**, node pool sizing, taints/tolerations, topology spread, and standby zones.
- **Monitoring, logs, audit sinks, tracing, backup agents**, storage addresses, and on-call support access paths.

Some values may be set by the provider and immutable after cluster creation. Know which are **mandatory to recreate**, which can change if clients/integrations sync, and which are provider-managed.

### 6.2. PKI and Cluster Identity

If choosing to build a **new cluster** instead of restoring the same control plane identity, you may need **new CAs, issuers, ServiceAccount token issuers/keys, kubeconfigs, and endpoints**. Clients, webhooks, agents, and integrated systems must re-establish trust per procedure. Do not copy old ServiceAccount tokens or client certificates assuming the new cluster will accept them.

If choosing to **restore an etcd snapshot** under a verified procedure, compatibility across the snapshot, encryption keys, CA/certs, kube-apiserver flags, topology, and versions is a prerequisite. You cannot take just a snapshot file, ignore PKI/control-plane config, and assume all connections will work.

### 6.3. Configurations Outside Kubernetes

A new cluster may run full Pod replicas yet still get no traffic because:

- Public DNS still points to the old load balancer, or source IPs are missing from partner allowlists.
- OAuth callback URLs, webhook callbacks, or OIDC trusts still use old hostnames/issuers.
- Cloud IAM roles, trust policies, or workload identity bindings are not yet linked to the new cluster's identity.
- Database/private network endpoints are unreachable, or Secrets are valid yet expired or lack user privileges.
- Cloud quotas (IPs, volume attachments, LBs) and placement zones cannot satisfy demand.

**Off-cluster configurations** need owners, IaC/versioning, and verification steps just like in-cluster manifests.

## 7. Stateful Workloads: Manifests Are Not Data

Deployments/StatefulSets/PVCs describe how the application runs, while **real data** resides in PVs, databases, object stores, message brokers, or cloud services. These assets need separate backup plans.

| Data | Must Preserve Beyond Manifests | Rebuild Traps |
| --- | --- | --- |
| **Database** | Snapshots, WAL/binlog/PITR, schema migrations, credentials, and consistency points. | A fresh empty database is created, or the app connects to the wrong old database. |
| **PV/PVC** | Volume backups or VolumeSnapshots, drivers, StorageClasses, zones, encryption, and restore policies. | `PVC Bound` does not prove old data attached; old PVs may fail to attach to the new cluster. |
| **Object storage** | Bucket policies, versioning, lifecycles, replication/backups, and access keys. | Bucket exists but objects are missing, or differing IAM causes requests to fail. |
| **Queue/stream** | Topic/queue definitions, offsets/checkpoints, retention, replication, producer/consumer contracts. | Messages lost/re-read; requires idempotency design and recovery point confirmation. |
| **Auto-issued Certificates/PKI** | Issuers, CA trust, policies, and DNS/HTTP validation sources. | Issuer starts up yet fails to issue certs due to missing DNS permissions or quotas. |

`VolumeSnapshot` is an API depending on installed **CSI drivers and snapshot controllers/CRDs**, and portability across clusters/zones depends on the provider. It is not automatically an independent cross-region backup. For databases, use backup mechanisms with appropriate **consistency** and test restores rather than assuming hot filesystem snapshots always yield valid application data.

During recovery, define the **data vs. workload restore sequence**: sometimes replicas should stay at 0 until databases/volumes are ready; with operator-managed databases, follow the operator's restore procedure rather than applying an old StatefulSet manually.

## 8. Dependency Chain for Rebuilding a Cluster

You cannot `kubectl apply -f` every manifest in random order. Many resources need API extensions, controllers, or Secrets before reconciliation can finish.

~~~mermaid
flowchart TD
    A["IaC: networking, IAM, storage, registry access"] --> B["Create cluster/control plane and nodes"]
    B --> C["CNI, DNS, CSI, foundational network"]
    C --> D["CRDs and platform controllers"]
    D --> E["Secret sources / KMS / workload identity"]
    E --> F["Namespaces, RBAC, policies, configs"]
    F --> G["Restore database / PV data"]
    G --> H["Workloads: Deployments, StatefulSets, Services"]
    H --> I["Ingress/Gateway, TLS, DNS, and traffic cutover"]
    I --> J["Observe SLOs, verify, and hand over"]
~~~

This is an **illustrative dependency graph**, not a rigid sequence for every cluster. For instance, a Secret to start a controller may need provisioning **before** that controller; a database operator may need to run before restoring data. What decides is **identifying exact dependencies and avoiding bootstrap loops**.

A pragmatic runbook should break down into phased gates with exit criteria:

| Phase | Tasks | Criteria to Advance |
| --- | --- | --- |
| **0. Confirm DR scope** | Choose snapshot restore or cluster rebuild; lock RPO/RTO, Git sources, backups, and permissions. | Docs, backup data, and decryption means accessible. |
| **1. Provision base infra** | Create networking/IAM/cluster/node pools, API endpoint. | API reachable using granted identity; nodes have network paths. |
| **2. Bootstrap platform** | CNI/DNS/CSI, ingress/controllers, CRDs/operators per dependencies. | Controllers Ready, API resources serving, webhooks/CSI operational. |
| **3. Restore identity/config** | Namespaces, RBAC, Secret sources, issuers, ConfigMaps, policies. | Secrets fetched at right versions, permissions valid, workload identity works. |
| **4. Restore data** | Databases, volumes, and external dependencies per checkpoints. | Data consistent; test apps can connect from the new network. |
| **5. Restore applications** | Apply GitOps/Helm/Kustomize, wait for probes/rollouts. | Pods Ready, Deployments available, Jobs/CronJobs behave properly, zero reconciliation errors. |
| **6. Shift traffic** | DNS/LB/routes, TLS, ingress, allowlists. | Canaries and health checks via real user paths meet SLOs; rollback path ready. |
| **7. Verify and protect** | Compare configs/counts, new backups, monitoring/audits, update runbook. | RPO/RTO evidence gathered, owner sign-off, backups running again. |

## 9. Minimal Kustomize Pattern for Declarative Recovery

Suppose the `orders` namespace is created, CNI/DNS are installed, and a controller/source provides `orders-db-credentials`. The declarative directory may contain:

~~~text
apps/orders-api/base/
├── kustomization.yaml
├── configmap.yaml
├── deployment.yaml
└── service.yaml
~~~

Example `kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: orders
resources:
  - configmap.yaml
  - deployment.yaml
  - service.yaml
~~~

Example `configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
data:
  LOG_LEVEL: "info"
  DB_HOST: "orders-db.internal.example"
~~~

Example addition to Deployment to read ConfigMap declaratively:

~~~yaml
envFrom:
  - configMapRef:
      name: orders-config
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: password
~~~

The `envFrom`/`env` snippets above are **container configuration fragments** to place under `spec.template.spec.containers[]` of the Deployment; they are not standalone Kubernetes manifests. The example assumes the ConfigMap holds **non-secret** info, while the password is fetched via a separately managed Secret.

On a workstation with source files:

~~~bash
# Render manifests without altering the cluster
kubectl kustomize apps/orders-api/base

# Once namespace/CRD/controller/Secret are ready and authorized, validate server-side
kubectl apply --dry-run=server -k apps/orders-api/base

# Execute only in an authorized recovery environment
kubectl apply -k apps/orders-api/base
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get deployment,service,pods -o wide
~~~

`apply` makes real cluster changes; check the context first. `dry-run=server` checks most relevant API/admission requests, not proving images, DBs, Secrets, or PVCs work. If using a GitOps controller, let the controller sync from the locked revision and watch status, avoiding two actors managing one resource.

## 10. Gathering Inventory While the Cluster Is Still Healthy

The following **metadata-reading** commands help spot dependencies missing from Git. Run on clusters with proper permissions; avoid leaking results containing internal details to public places.

~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get namespaces
kubectl get crds
kubectl get apiservices
kubectl get storageclasses
kubectl get persistentvolumes
kubectl get persistentvolumeclaims -A
kubectl get clusterroles,clusterrolebindings
kubectl get roles,rolebindings -A
kubectl get networkpolicies -A
kubectl get ingressclasses
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get deployments,statefulsets,daemonsets,services,ingresses -A
kubectl get secrets -A -o custom-columns=NAMESPACE:.metadata.namespace,NAME:.metadata.name,TYPE:.type
~~~

Depending on the cluster, also inspect add-on APIs such as Gateway API or VolumeSnapshot API, and Helm if used:

~~~bash
# Only use if Helm is installed and is a real deployment source
helm list -A

# If the cluster has snapshot APIs
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get volumesnapshots.snapshot.storage.k8s.io -A
~~~

This list only aids **inventory**; it is not a full backup and does not replace source documentation. `kubectl get secrets -A` with the selected custom columns only prints namespace/name/type, **without printing Secret data**, though even resource names can be sensitive. Never use `kubectl get secrets -A -o yaml` to build Git docs because `data` exposes base64 credentials.

If objects exist in the cluster yet are absent from Git/IaC, classify them:

- **Controller-created automatically:** may only need to keep the controller's config and root resource, not temporary child objects.
- **Operator-created manually:** verify intent, owner, and promote suitable configuration into declarative sources.
- **State/ID-bound:** requires a dedicated recovery runbook, e.g., PV bindings, identities, or DNS/LBs.
- **Obsolete:** do not back up blindly; delete/fix only via review in a separate step.

## 11. Backups and Protecting Recoverability

### 11.1. Creating Copies in Another Failure Domain

Primary Git repos, container registries, secret managers, and backup object stores may share the same cloud account/region. If these systems fail together, runbooks exist only on paper. DR design must specify:

- **Off-region/off-account copies** for source configurations and data backups, as permitted by policy.
- **Encryption at rest and in transit**, access controls, versioning/immutability where suitable, and auditing of read/delete operations.
- **Emergency access permissions** to retrieve snapshots/manifests/keys without total reliance on a broken IdP or cluster API.
- **Integrity checks** (checksums/signatures, object versions, decryption tests), backup schedules, and alerts for failed backups.
- **Retention periods and restore tests** aligned with RPO/RTO, legal obligations, and application needs.

**Avoid circular dependencies:** if a Secret manager runs **inside the lost cluster**, yet the GitOps controller needs Secrets from it to boot, an off-cluster bootstrap path or separate backup/restore for the secret manager is required.

### 11.2. Per-Asset Backup Profile Template

A profile can be maintained alongside runbooks (record metadata and locations only, **never fill in secret keys**):

| Field | Example |
| --- | --- |
| Asset | `orders-api` |
| Declarative source | Repo `platform-config`, release-tagged commit |
| Secret source | Secret manager, governed named path |
| Data to restore | Database backup with checkpoints/transaction logs |
| Infrastructure dependencies | Namespace, CNI, ingress, CSI, IAM, network path to DB |
| Accountable owners | Platform team and application team |
| Target RPO/RTO | Approved targets for the application |
| Verification | API readiness, smoke tests, record counts/data consistency, SLOs |
| Last drill | Date, outcome, unresolved findings |

Information like paths, account IDs, or internal hostnames in profiles can also be sensitive; assign appropriate read permissions.

## 12. Cluster Rebuild Drills in an Isolated Environment

A backup is only trustworthy once it can be **restored and used**. Periodic drills on new clusters or isolated environments uncover hidden dependencies that Git files do not show.

### 12.1. Drill Scenario

**Assumption:** loss of the production cluster in region A. The team is given data backups in region B, a pinned Git commit, the secret store, and permissions to build standby infrastructure. No access to the old control plane.

Execution:

1. **Lock scope/recovery point:** finalize RPO/RTO and versions for source, images, and app backups; record start time.
2. **Provision isolated infra:** build networking, IAM, cluster version, and node pools via IaC; verify API server and CNI work.
3. **Initialize platform controllers:** CRDs, CSI, ingress, secret manager integration, GitOps. Resolve bootstrap ordering and webhook readiness.
4. **Retrieve Secrets safely:** verify KMS permissions, identities, and secret versions; never print plaintext to logs.
5. **Restore data:** use database/PV-appropriate tools; verify consistency and schema/version, prepare traffic switch point.
6. **Sync workloads:** apply pinned GitOps/Helm/Kustomize revision; check scheduler, HPA, RBAC, NetworkPolicy, readiness, and Service endpoints.
7. **Run smoke tests and app tests:** access via internal/canary path; check APIs, test write paths, jobs, events, and external dependencies.
8. **Test controlled traffic cutover:** verify DNS/LB/TLS and rollback paths, ensuring real customers never hit the drill environment.
9. **Measure outcomes:** timestamps per milestone, missing data, secret/PKI errors, undeclared configs, and RPO/RTO variance.

### 12.2. Acceptance Criteria

| Component | Passing Evidence |
| --- | --- |
| **API/control plane** | API reachable with new or restored identity, `/readyz` healthy, nodes `Ready`. |
| **Platform** | CNI/CSI/DNS/controllers operational; CRDs and webhooks do not break needed API calls. |
| **RBAC/identity** | Least-privilege accounts do only intended tasks; workload identity, registry auth, and secret controllers succeed. |
| **Data** | Checksums/consistency or business verification pass; checkpoints meet accepted RPO. |
| **Workloads** | Deployments/StatefulSets reach desired state, readiness and real requests are healthy. |
| **Traffic** | Ingress/TLS/DNS/LB operate along expected client paths; monitor errors, latency, timeouts. |
| **Post-recovery backups** | Backup schedules, monitoring, auditing, and restore tests can resume on the new cluster. |
| **Duration** | Service recovery time falls within target RTO, or root causes for misses are analyzed. |

**Short exercise:** given a repository containing only Deployment, Service, and ConfigMap for `orders-api` plus an encrypted database snapshot. Ask learners to list at minimum: missing info on CNI/CSI, Secret source and decryption keys, registry, IAM, DNS hostnames, storage, RBAC policies, CRD/operator versions; then draw the recovery order, verification gates, and evidence data sources.

A strong answer must distinguish **declarative source gaps**, **keys and credentials to read sources**, and **stateful data to restore**; merely rerunning `kubectl apply` is insufficient.

## 13. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Saving only YAML from `kubectl get -o yaml` | Contains runtime fields, may expose Secrets; hard to apply to a new cluster. | Use declarative Git/IaC and classify dynamic data. |
| Holding ciphertext but losing key/KMS access | Unable to decrypt Secrets or backups. | Test key recovery via independent DR paths and manage emergency permissions. |
| Only snapshotting etcd, not PV/database | Cluster API returns, but app data is lost. | Take separate application-consistent backups, test cross-cluster/region. |
| Not pinning image/chart/operator versions | Rebuilds pull different versions, behavior changes or images vanish. | Lock versions, digests, and required artifact copies. |
| Depending on a secret service inside the lost cluster | Cannot bootstrap controllers that need those Secrets. | Build a separate bootstrap path and back up the secret manager independently. |
| Wrong CRD/operator ordering | CRs unrecognized or webhooks block admission. | Phase deployments, check CRD/ready endpoints before applying CRs. |
| Treating PVC Bound as data restored | Creates empty volumes, causing business failures/data loss. | Verify data restore and consistency before opening traffic. |
| Forgetting DNS, IAM, and external allowlists | Pods Ready, yet users or partners cannot connect. | Manage external configs with IaC and run end-to-end tests. |
| Never running recovery drills | Actual RTO far exceeds target; missing permissions discovered too late. | Periodically build isolated clusters and log timings/evidence. |

## 14. Operations Team Checklist

Before finalizing a backup and recovery plan, confirm:

- [ ] Every critical cluster component has an owner and a versioned configuration source.
- [ ] Copies of Git/IaC, charts/images, and deployment docs live outside the failure domain being protected against.
- [ ] Clear choice between etcd snapshot restore vs. new cluster rebuild; separate runbook for each.
- [ ] Version locks and compatibility matrix exist for Kubernetes, CNI, CSI, ingress, CRDs/operators.
- [ ] Secret sources are identified; can fetch/decrypt/rotate using DR permissions without plaintext leaks.
- [ ] PKI/CA, KMS, workload identity, registry credentials, and bootstrap dependencies are accounted for.
- [ ] Databases/PVs/object storage have separate backups with RPO, consistency, and restore testing.
- [ ] Networking, DNS, IAM, LB, storage, and external dependencies have clear IaC or recreation procedures.
- [ ] Recovery order for CRDs, controllers, Secrets, data, and workloads is verified phase by phase.
- [ ] Smoke tests, SLOs, alerts, and RTO/RPO measurements are captured during drills.
- [ ] Drilled in an isolated environment and runbooks updated for discovered errors.

**Remember:** **cluster rebuildability** depends on all three factors: **describing desired state**, **securely accessing secret/key sources**, and **restoring data plus external Kubernetes dependencies**. A verifiable runbook moving from infrastructure → platform → Secrets/data → workloads → traffic is the foundation for Kubernetes to resume safe orchestration after an outage.
