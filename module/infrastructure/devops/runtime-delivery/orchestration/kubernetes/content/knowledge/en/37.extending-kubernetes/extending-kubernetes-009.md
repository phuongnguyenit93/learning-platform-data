# Evaluating Third-Party Operators by Permissions, Upgradeability, and Dependencies

## Objectives

In the **Extending Kubernetes** chapter, an Operator packages operational expertise into an automated controller. A third-party Operator can watch **Custom Resources (CRs)**, create or modify Deployments, StatefulSets, Services, PVCs, and other resources, continuously trying to drive the system toward **desired state**. It helps install, scale, upgrade, and recover complex software—yet also introduces a new privileged, versioned, and dependency-bearing component inside the cluster.

When evaluating an Operator, the question is not just "does it install?" but:

1. **What permissions does it hold, over which resources, and at what scope?**
2. **When Kubernetes or the Operator itself is upgraded, will CRDs, CR data, controllers, and webhooks remain compatible?**
3. **If one of the Operator's dependencies goes down, is the blast radius contained to its managed apps or does it spill onto the Kubernetes API and other workloads?**

After this lesson, you will be able to:

- Distinguish CRDs, Custom Resources, controller/Operator, operands, and accompanying installation components.
- Inspect RBAC, ServiceAccounts, cluster-scoped privileges, Pod Security, and admission/conversion webhook paths.
- Assess the Kubernetes–Operator–CRD–operand compatibility matrix, upgrade strategies, and rollback limits.
- Map a dependency graph covering registries, certs, webhooks, storage, API server, CNI, DNS, cloud APIs, and external resources.
- Design a testing, piloting, rollout, and monitoring process with stop/recovery gates.
- Reach an evidence-backed **GO / CONDITIONAL GO / NO-GO** decision rather than relying on vendor marketing.

This lesson connects directly to safe Kubernetes operations: RBAC, deployments, storage, networking, autoscaling, observability, and reconciliation-based troubleshooting.

## 1. Understanding What a "Third-Party Operator" Actually Installs

An Operator typically includes a **controller running as a Pod** and one or more CRDs. Depending on the product, the installation bundle may also deploy ServiceAccounts, Roles/ClusterRoles, RoleBindings/ClusterRoleBindings, admission webhooks, conversion webhooks, Services, Secrets/certificates, PodDisruptionBudgets, APIServices, Jobs, and more.

The **Operand** is the software or service the Operator actually manages—for instance, a database cluster or message broker. The Operator and operand may carry different **versions, permissions, SLOs, and lifecycles**.

```mermaid
flowchart TD
    U["GitOps / human operator"] --> CR["Custom Resource<br/>spec: desired state"]
    CRD["CRD<br/>schema, versions, conversion"] --> API["kube-apiserver"]
    CR --> API
    API <-->|"watch / get / patch"| OP["Operator Controller<br/>ServiceAccount + RBAC"]
    OP --> O["Operand<br/>StatefulSet, Deployment, PVC ..."]
    OP --> ST["CR status, conditions, events"]
    WH["Admission / conversion webhook<br/>if present"] <-->|"API calls"| API
    DEP["DNS / CNI / CSI / registry / certs<br/>cloud API / storage"] --> OP
    DEP --> O
```

A healthy Operator does not guarantee a healthy operand. Conversely, if the Operator pauses temporarily, running operand Pods **may keep serving**, though self-healing, certificate rotation, or config changes can stall. If the Operator also ships admission or conversion webhooks, webhook failures **can directly break API requests** even when the operand has not changed.

### Boundaries to Inventory

| Boundary | Example | Why It Matters |
| --- | --- | --- |
| API | CRD group/version, custom resources, webhooks | Cluster-wide changes or impacts on API request paths |
| Permissions | ServiceAccount and RBAC bindings | Governs ability to read secrets, edit workloads, and escalate privileges |
| Runtime | Controller Pod, securityContext, image, Node placement | Affects exploitability, availability, and cost |
| Operand | Database, cache, gateway, broker | Holds live data and serves production traffic |
| Infrastructure | PV/CSI, CNI, DNS, cloud IAM/API | An external outage can block reconciliation |
| Lifecycle | Operator version, CRD storage version, schemas, data migration | Upgrades/rollbacks may be irreversible |

**Principle:** evaluate **every installed manifest and post-install behavior**, not only the controller Deployment.

## 2. Threat Model: An Operator Is a Privileged Automated Actor

An Operator receives events, reads resources, and writes changes via the API server. A logic bug or compromised image can execute any action permitted by its RBAC.

For example, a database Operator in namespace `data-system` might need permission to create StatefulSets, Services, PVCs, and update `DatabaseCluster/status`. That **does not automatically justify** cluster-wide `cluster-admin`.

### 2.1. Permission Sources to Inspect

- **Which ServiceAccount** does the controller Pod use (`spec.serviceAccountName`)?
- Which **RoleBindings** and **ClusterRoleBindings** connect that ServiceAccount to Roles/ClusterRoles?
- Which **verbs** are granted: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `deletecollection`?
- To which **API groups/resources/subresources**, in which namespaces or cluster-wide, do permissions apply?
- Does the Operator manage **CRDs**, webhook configurations, RBAC, Nodes, Pods, Secrets, or APIServices?
- Does the controller Pod mount a ServiceAccount token and actually need it?
- Are there **off-Kubernetes permissions** via cloud workload identity, kubeconfigs, secrets, cloud APIs, or node-level access?

An Operator installed in its own dedicated namespace can still hold a **ClusterRoleBinding** granting read/write across every namespace. **The installation namespace does not create a hard permission boundary.**

### 2.2. Recognizing High-Impact Permissions

| Permission or Behavior | Why It Needs Close Review |
| --- | --- |
| `cluster-admin` or `apiGroups/resources/verbs: ["*"]` | Can act across an immense scope, including unrelated resources |
| `get/list/watch secrets` across multiple namespaces | Risks reading credentials and keys belonging to other workloads |
| `create pods`, editing Deployments/DaemonSets | Can execute arbitrary code inside containers under other ServiceAccounts, volumes, or security contexts |
| `create/update clusterrolebindings`, RBAC `bind` or `escalate` | Can alter or expand access privileges |
| `impersonate` | Can issue requests under other identities within allowed bounds |
| Editing `validatingwebhookconfigurations` or `mutatingwebhookconfigurations` | Can alter admission policies affecting other resources |
| Editing CRDs/APIServices | Can alter cluster-wide API contracts or routing |
| Editing Nodes, DaemonSets, Namespaces, or NetworkPolicies | Can affect multiple workloads and network boundaries |
| `privileged`, `hostPath`, `hostNetwork`, `hostPID` | Can expand compromise reach from Pod onto Node or host OS |
| Broad cloud IAM roles | Can manipulate off-cluster resources: storage, DNS, secrets, VMs |

Not every privilege above is a vulnerability if the Operator truly requires it. However, **powerful permissions need justification, blast-radius containment, and compensating controls**. Distinguish controller permissions, operand permissions, and install/upgrade-time permissions.

### 2.3. Namespace-Scoped RBAC Whenever Possible

Illustrative example for an Operator managing resources solely inside `demo-ops`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sample-operator
  namespace: demo-ops
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sample-operator
  namespace: demo-ops
rules:
  - apiGroups: ["sample.example.com"]
    resources: ["samples"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["sample.example.com"]
    resources: ["samples/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sample-operator
  namespace: demo-ops
subjects:
  - kind: ServiceAccount
    name: sample-operator
    namespace: demo-ops
roleRef:
  kind: Role
  name: sample-operator
  apiGroup: rbac.authorization.k8s.io
```

This is only a **permission-boundary sample**, not a deployable real Operator manifest. Actual controllers may require `delete`, Events, finalizers, or additional resources. The goal is to **prove need before expanding permissions**, while keeping `/status` write access separated from `spec` modification rights.

A ClusterRole can also be bound via a **RoleBinding within a single namespace** if the resource scope fits. When cluster-wide watching is required, weigh the fact that ClusterRoleBindings significantly enlarge blast radius.

### 2.4. Effective Privileges Include Pod Security and Networking

Even with narrow RBAC, an Operator image can:

- Run as root, retain unnecessary Linux capabilities, or use an unrestricted writable filesystem.
- Mount `hostPath` or access the container runtime socket on the Node.
- Leverage mounted projected ServiceAccount tokens or Secret-injected credentials.
- Connect out to the Internet, cloud metadata services, cloud APIs, or other namespaces if NetworkPolicies are absent.

Inspect `securityContext`, `automountServiceAccountToken`, `volumes`, `hostNetwork`, `hostPID`, `tolerations`, and NetworkPolicies. Never assume a non-root Pod is safe if it still holds cluster-wide write RBAC.

## 3. Auditing Permissions with Read-Only Commands

Assume an Operator named `sample-operator` is installed in namespace `demo-ops`. Substitute actual names and **read only in authorized clusters**.

### 3.1. Finding the Controller and ServiceAccount

```bash
kubectl config current-context
kubectl get deployments -n demo-ops
kubectl get pods -n demo-ops -o wide

kubectl get deployment sample-operator -n demo-ops -o yaml

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl get serviceaccounts -n demo-ops
```

If `serviceAccountName` is empty, the Pod typically uses the namespace's `default` ServiceAccount. Inspect the actual running Pod spec as well, since admission/mutation can alter the original template.

Never dump raw Secret values, ServiceAccount tokens, or credential-bearing environment variables into reports.

### 3.2. Tracing Bindings Back to Effective Rules

```bash
# List bindings, then pick relevant names to describe in detail
kubectl get rolebindings -n demo-ops
kubectl get clusterrolebindings

kubectl describe rolebinding <rolebinding-name> -n demo-ops
kubectl describe clusterrolebinding <clusterrolebinding-name>

kubectl describe role <role-name> -n demo-ops
kubectl describe clusterrole <clusterrole-name>
```

A single ServiceAccount can be linked via **multiple bindings across many namespaces**; checking only `rolebindings -n demo-ops` is incomplete. If RBAC permits, inspect bindings across namespaces the Operator touches:

```bash
kubectl get rolebindings -A
```

For the identified operator, build an audit table:

| Identity | Binding | Role/ClusterRole | Verbs | API Resource & Scope | Justified? |
| --- | --- | --- | --- | --- | --- |
| `system:serviceaccount:demo-ops:sample-operator` | RoleBinding in `demo-ops` | `sample-operator` | `get/list/watch/patch` | CR + Deployment in `demo-ops` | Yes |
| Same ServiceAccount | Any ClusterRoleBinding | Broad ClusterRole | `*` | All namespaces/cluster | **No** |

The table above is an evaluation example, **not output from a live cluster**.

A command like `kubectl auth can-i --as=system:serviceaccount:...` helps verify effective rights under the target identity **only when the human operator holds impersonation permissions**. If `Forbidden` occurs, that is a valid privilege boundary; never escalate your own privileges to complete the review.

### 3.3. Checking Pod Configurations Affecting Nodes and Secrets

```bash
kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{" SA\n"}{.spec.template.spec.hostNetwork}{" hostNetwork\n"}{.spec.template.spec.hostPID}{" hostPID\n"}'

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" image="}{.image}{"\n"}{end}'
```

Read the Pod template manifest to evaluate `securityContext`, `volumes`, `envFrom`, `imagePullPolicy`, probes, and resources. If tooling prints sensitive env values, redact them before saving/sharing.

**Never assume** a ServiceAccount lacks tokens merely because no `kubernetes.io/service-account-token` Secret exists. Modern clusters use **projected, time-bound ServiceAccount tokens**, which do not appear as static Secret tokens.

## 4. CRDs, Webhooks, and Cluster-Wide API Impact

An Operator deployed in its own namespace can still install **cluster-scoped** CRDs. CRDs govern which CR data types can be stored, schema validation, defaulting, conversion, and `/status` or `/scale` subresources.

### 4.1. CRD Questions Before Installing

- Does the CRD name `plural.group` collide with already-installed resources?
- Which group and versions are `served`, and which is `storage`?
- Is the schema strict, or does it preserve unknown fields arbitrarily?
- Can CR data hold Secrets or sensitive information?
- Do CRs use `finalizers` and external dependencies?
- Does the Operator modify CRDs without explicit approval during self-updates?
- If the Operator is removed, do CRs and CRDs remain or vanish? Who owns cleanup?

```bash
kubectl get crds
kubectl get crd <crd-name> -o yaml

kubectl get crd <crd-name> \
  -o jsonpath='{.spec.group}{"\n"}{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'

kubectl get crd <crd-name> \
  -o jsonpath='{.status.storedVersions}{"\n"}'
```

**Deleting a CRD can delete every CR of that type** once deletion completes. Consequently, Operator rollbacks or uninstalls must never include `kubectl delete crd` by default.

### 4.2. Admission Webhooks: Failure Points on the API Write Path

An Operator may install a **ValidatingWebhookConfiguration** or **MutatingWebhookConfiguration**. When a webhook matches an API request, kube-apiserver calls the webhook's Service or URL before accepting the request.

```mermaid
flowchart LR
    C["kubectl / controller request"] --> A["kube-apiserver"]
    A --> M{"Webhook matches<br/>resource / operation?"}
    M -- "Yes" --> W["Webhook Service<br/>DNS / TLS / Endpoints / Pod"]
    W --> R{"Responds in time and validly?"}
    R -- "Yes" --> S["Continue admission<br/>and process request"]
    R -- "No" --> P["failurePolicy and timeout<br/>determine outcome"]
    M -- "No" --> S
```

Inspect:

| Field | What to Understand |
| --- | --- |
| `rules` | Which resources, operations, and API groups/versions are matched |
| `namespaceSelector` / `objectSelector` | Whether the webhook hits all namespaces/objects or a narrow subset |
| `failurePolicy` | `Fail` can block requests when the webhook breaks; `Ignore` lets requests pass while bypassing that check |
| `timeoutSeconds` | Max wait per webhook invocation; adds directly to API latency |
| `clientConfig.service` or `url` | Webhook target, TLS, DNS, and endpoint dependencies |
| `sideEffects` | Behavioral contract and dry-run compatibility |
| `matchPolicy` / `matchConditions` (if used) | How requests match across APIs/versions and conditions |

A webhook with `failurePolicy: Fail` becomes a **critical failure point disrupting matching API requests** if its Service loses Ready endpoints, its TLS certificate expires, or control-plane-to-webhook networking breaks. `Ignore` improves availability during outages at the cost of skipping validation/mutation enforcement; assess the policy tradeoff intentionally rather than switching to Ignore blindly.

```bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations

kubectl describe validatingwebhookconfiguration <name>
kubectl describe mutatingwebhookconfiguration <name>
```

Verify which webhooks truly belong to the Operator, their Service/namespace, and backing Deployment/Pod/PDB. Never assume a similarly named webhook belongs to the Operator without checking owners/install manifests.

### 4.3. Conversion Webhooks and CRD Lifecycle

A multi-version CRD may rely on a conversion webhook to translate data shapes when clients read/write a version different from the storage version. A conversion webhook outage can cause **GET/LIST/WATCH/UPDATE on related CRs to fail**, even if the Operator's controller has long been stopped.

Check:

```bash
kubectl get crd <crd-name> \
  -o jsonpath='{.spec.conversion.strategy}{"\n"}'

kubectl get crd <crd-name> -o yaml
```

If `spec.conversion.strategy: Webhook`, map dependencies on the webhook Service, certs, CA bundle, DNS, readiness, and version compatibility. **Never remove the conversion webhook Service or controller before confirming the API no longer depends on it.**

### 4.4. APIService and API Aggregation

Some extension packages register an `APIService` to serve an aggregated API. This differs from CRDs and carries its own backend Service and `Available` condition:

```bash
kubectl get apiservices
kubectl describe apiservice <apiservice-name>
```

Evaluate `APIService` only if the Operator bundle actually deploys one; not all Operators use API aggregation. Failures in an aggregated API backend affect resources served by that APIService and must be distinguished from CRD errors.

## 5. Inventorying Dependencies: What Breaks When Each Link Fails?

Operators behave like miniature distributed systems: controllers, webhooks, APIs, volumes, registries, and external services interact continuously.

| Dependency | What to Verify | Failure Mode |
| --- | --- | --- |
| Kubernetes API server, watch, RBAC | QPS, 429/403 errors, retry/backoff, watch relists | Reconcile stalls or amplifies API load |
| CRD and schema/conversion | Versions, storage, conversion endpoint | Clients cannot read/write CRs |
| Admission webhook | HA, readiness, timeouts, failurePolicy, TLS | API mutate/create/update blocked or validation bypassed |
| DNS/Service/EndpointSlice/CNI | Can API server reach webhook? Can Pods reach cloud APIs? | Timeouts, TLS failures, failed API requests |
| Certificate management/CA | Issuer, rotation, expiration, bootstrap | Webhook/manager TLS expires, outage |
| Image registry and provenance | Mirrors, digests, pull availability, credentials | Operator/operand fails to start on Pod replacement |
| CSI/PV/StorageClass | Zones, attach/detach, topology, snapshots | Stateful operand stuck Pending or loses quorum |
| Cloud API/IAM | Permissions, quotas, rate limits, regional outages | Cannot provision LBs, volumes, DNS, nodes, or backups |
| Secret/KMS/credential rotation | Issuer, TTL, read permissions, revocation | Cannot connect to dependencies or secret leaks |
| Other certs/controllers/Operators | Install order, API versions | Upgrading Operator A can break Operator B |
| Metrics/logging/tracing | Are error and queue metrics available? | Reconcile failures or lag go undetected |
| HPA/node provisioning | CPU/RAM headroom, Pod slots, topology | Operator or operand cannot reschedule |

### 5.1. Mapping the "Critical Dependency" Graph

```mermaid
flowchart TD
    K["kube-apiserver"] --> AW["Admission webhook<br/>Fail / timeout"]
    K --> CW["CRD conversion webhook"]
    AW --> S["Webhook Service/EndpointSlice"]
    CW --> S
    S --> P["Controller / webhook Pod"]
    P --> CERT["Certificates / CA rotation"]
    P --> REG["Registry / image pull"]
    P --> DNS["DNS / CNI / NetworkPolicy"]
    P --> IAM["Cloud IAM / API"]
    P --> ST["Operand storage / CSI"]
```

For every arrow, ask: **if the target goes down for 30 minutes, which Kubernetes operations stop working?** Losing a monitoring dashboard is nothing like losing a conversion webhook on the API path. Losing the controller might halt scaling/healing without killing existing Pods; losing a `Fail` admission webhook can immediately block Pod or Deployment creation across its match scope.

### 5.2. Dangerous Circular Dependencies

Hypothetical example:

- Operator A manages TLS certificates for Operator B's webhooks.
- Operator B manages workloads needed for Operator A to boot, or controls networking required by Operator A's webhook.
- During an upgrade of B, A's webhook loses endpoints and blocks the Pod CREATE needed to recover B.

This is a **bootstrap/deadlock dependency**. Isolate foundational components, provide independent recovery paths, and verify startup/restore sequences. HA design is not just counting replicas; it requires checking **the dependency chain when everything restarts together**.

## 6. Supply Chain and Trust Evaluation

A third-party Operator runs code inside your cluster, often with broad API credentials. Never rely solely on project popularity or a single clean `helm install`.

### Evidence to Collect

| Category | Verification Questions |
| --- | --- |
| Release provenance | Does the project/vendor publish via official channels with maintenance history and support policy? |
| Container images | Are images pinned by digest, with signatures/attestations verified per org policy? |
| SBOM and CVEs | Are software bills of materials, CVE handling SLAs, and patch timelines clear? |
| Deployment artifacts | Are Helm charts/manifests/operator bundles from trusted sources and version-pinned? |
| License & compliance | Do code licenses, dependencies, and usage terms fit org requirements? |
| Telemetry & egress | Does it phone home or export metadata outside the cluster? What diagnostic data is collected? |
| Security disclosure | Is there a vulnerability reporting process, signed releases, and permission-change notices? |
| Incident response | If the Operator misbehaves or is compromised, can it be disabled and its credentials revoked cleanly? |

**Image tags are not immutable identifiers.** A tag can be overwritten; pin digests/source artifacts and enforce verification so staging and production run identical builds.

A signed image alone does not guarantee safety. Check the publisher identity, signing policy, artifact contents, security patch cadence, and runtime RBAC.

### Diffing Permission Changes Between Releases

When upgrading an Operator, diff old vs. new manifests for:

- Added ClusterRoles/ClusterRoleBindings or expanded verbs/resources.
- New webhooks or broadened `rules` / `namespaceSelector`.
- Changed images, registries, entrypoints, `securityContext`, or volume mounts.
- Added CRD groups/versions, conversion webhooks, and `storedVersions`.
- Expanded cloud IAM permissions or Secret access.
- Altered finalizers, cleanup logic, ownership, or backup policies.

**"Minor" release notes do not prove permissions and data contracts stayed unchanged.** RBAC or webhook match-scope changes require security review regardless of version bump size.

## 7. Compatibility: More Than Just Bumping the Operator Image Tag

An Operator spans multiple versioned layers:

| Layer | Examples of Changing Variables | Impact |
| --- | --- | --- |
| Kubernetes cluster | API removals, validation, admission, CSI/CNI behavior | Controller/client may call removed APIs or encounter altered semantics |
| Operator/controller | Reconcile logic, flags, dependencies | Changes how operands are created or reconciled |
| CRD/API version | `served`, `storage`, OpenAPI schema, conversion | Legacy clients and old CRs may break |
| Custom Resource spec | Fields, defaults, required/enums, semantics | Existing GitOps manifests may be rejected or interpreted differently |
| Operand software | Database engine, broker, CRD-backed service | Data formats or quorum may require migration |
| Webhooks/certificates | API versions, TLS, backend endpoints | Admission/conversion can fail across versions |
| Helm/OLM/GitOps tooling | How CRDs, subscriptions, plans, and ownership are managed | Install/upgrade/uninstall behavior varies |

Read the **vendor's official support matrix** for **Kubernetes × Operator × operand**, rather than assuming "latest Operator supports every Kubernetes version". If your running version is end-of-life, map out a multi-hop upgrade path rather than jumping blindly.

### 7.1. CRD Versions and Data Migration

A CRD can serve multiple versions while storing only one **storage version** at a time. When switching storage versions, previously persisted CRs are not immediately rewritten. `status.storedVersions` shows which versions may still exist in storage.

Risks:

1. The new controller only understands the new schema while old CRs still carry legacy fields/semantics.
2. The old conversion webhook is removed too early, rendering stored CRs unreadable.
3. The new schema marks a field required that older objects lack.
4. Changed defaults alter behavior for CRs that omitted explicit values.
5. Migrations upgrade operand data formats in ways that cannot be rolled back via an image change.

**Never manually edit `status.storedVersions` or disable a conversion webhook just to "force an upgrade through".** Plan data conversion, re-reads, and backups per version release docs.

### 7.2. Helm, OLM, and GitOps Behave Differently

- With **Helm**, CRDs inside the `crds/` directory follow special lifecycle rules: installed if missing, yet Helm does not automatically upgrade or delete them like standard templates. Inspect the actual chart and follow vendor CRD upgrade instructions.
- With **Operator Lifecycle Manager (OLM)**, bundles may use CatalogSource, Subscription, InstallPlan, or ClusterServiceVersion depending on the environment. Review upgrade channels, approval policies, dependency resolution, and version transitions; **never assume** every Operator uses OLM.
- With **GitOps**, ordering CRD → CR → controller/webhook must match real compatibility and dependencies. If a new CRD introduces a conversion webhook, you may need the compatible webhook backend running **before** applying the CRD pointing to it.

No single fixed apply order fits every Operator. Acceptable sequencing must follow **vendor-tested upgrade paths**, covering both API objects and operand data.

## 8. Phased Safe Upgrades

```mermaid
flowchart TD
    A["1. Inventory + risk review"] --> B["2. Backup / export CRs and data"]
    B --> C["3. Rehearse upgrade in staging<br/>with representative objects/data"]
    C --> D{"Meets compatibility,<br/>reconcile, and SLOs?"}
    D -- "No" --> H["Stop / resolve blockers"]
    D -- "Yes" --> E["4. Freeze conflicting changes<br/>and prepare rollback"]
    E --> F["5. Upgrade in vendor order<br/>webhook / CRD / controller / operand"]
    F --> G["6. Check API, status, logs,<br/>workloads, storage, and traffic"]
    G --> I{"Passes criteria?"}
    I -- "No" --> J["Pause, evaluate restore/<br/>rollback per data constraints"]
    I -- "Yes" --> K["7. Expand rollout and monitor"]
```

### 8.1. Phase 1 — Capture Current Baseline

Record:

- Kubernetes cluster version, Node/pool architecture, admission/Pod Security policies.
- Controller image **digest**, chart/bundle version, flags, replicas, resources, PDB, ServiceAccount.
- CRD names/groups, `served/storage` versions, `storedVersions`, CR counts, and sensitivity of stored data.
- RBAC, webhook configurations, Service endpoints, and certificate lifecycles.
- Operand versions and actual application/data health.
- Dependency map, baseline error rates, and reconcile durations.

Never run `kubectl get secrets -o yaml` to paste raw credentials into baseline notes.

### 8.2. Phase 2 — Tested Backup and Restore Plan

Backing up **CRs and manifests** alone is rarely sufficient for stateful systems:

- Snapshot/back up operand data (databases/PVs) with application-consistent mechanisms.
- Export versioned CRD/CR manifests and policies from config management; protect sensitive fields.
- Save webhook/conversion configs and certs if required during restoration.
- Prove backups can actually **restore into a test environment** on compatible versions—do not stop at file creation.
- Define RPO/RTO and who holds authority to halt or trigger recovery.

Etcd snapshots are high-privilege control-plane operations; never treat them as routine application backups for users. On managed clusters, rely on platform/provider-supported backup tooling.

### 8.3. Phase 3 — Staging and Canary

In a test environment:

1. Install exact digest-pinned artifacts matching the production plan.
2. Populate CRs representing every schema/version active in production, including edge cases.
3. Exercise spec updates, scaling, deletions, cert rotations, and controlled dependency failures.
4. Confirm idempotent reconciliation and zero unintended data deletion.
5. Test migrations/rollbacks if applicable; restore backups in staging.
6. Verify PDBs, topology spread, resource headroom, and security policies.

Because CRDs are cluster-scoped, a "canary inside a production namespace" can still affect **the entire cluster**. True isolation usually requires a **separate staging cluster**, or a vendor-supported version/feature gate that avoids altering shared APIs unexpectedly.

### 8.4. Phase 4 — Gate-by-Gate Upgrade and Verification

| Gate | Required Evidence |
| --- | --- |
| Pre-upgrade | Normal SLOs, healthy quorum/data, verified backups |
| Post webhook/cert prep | Backends Ready, valid TLS/CA, webhook-matched API calls succeed |
| Post CRD/schema update | CRD `Established=True`, API discovery intact, legacy CRs readable, conversion works |
| Post controller update | Pods Ready, stable leader election, no sustained spike in reconcile errors/queues |
| Post operand migration | Quorum/replication, PVCs, data checks, backups, and traffic pass criteria |
| Before widening rollout | No abnormal API 5xx/429s, webhook latency and workload readiness meet SLOs |

Never advance simply because an install Job reported `Succeeded`. Verify actual **API and application behavior**.

### 8.5. Rollback Is Not Always `helm rollback`

Controller image rollbacks can be relatively straightforward, whereas the following **may not reverse automatically**:

- Modified CRD schemas or switched storage versions.
- New conversion webhooks persisting data unreadable by old controllers.
- Upgraded database/operand on-disk data formats.
- Deleted or recreated PVCs/PVs or off-cluster resources.
- Changed finalizers/owner references and rotated credentials.
- Altered webhook failurePolicies/rules or RBAC.

Plans must separate: **code rollback**, **CRD/API contract rollback**, **data rollback**, and **service recovery**. If data cannot be downgraded, recovery may mean restoring from backup or rolling forward to a patch release per runbook.

## 9. Operator Availability and Workload Impact

### 9.1. Is a Single Controller Replica Enough?

There is no universal answer. A single-replica Operator may suffice for low-churn workloads, though Pod restarts create reconciliation gaps. For multi-replica controllers, ensure proper leader election/concurrency and idempotency. **Increasing replicas without leader election support** risks duplicate writes and contention.

Verify:

- Do readiness/liveness/startup probes reflect controller processing capability?
- Are PDBs, topology spread, requests/limits, and spare capacity configured?
- Are leader election and graceful shutdown implemented for handoffs?
- Are workqueue backlog/latency, reconcile retries/errors, and restart recovery time tracked?
- When the controller stops, do operands keep serving? Who handles maintenance failures, backups, or cert rotation?

### 9.2. When Webhooks Share the Controller Pod

Many Operators bundle controllers and webhooks in the same Pod. During upgrades or Node drains, webhooks can lose Ready endpoints. If a webhook matches critical requests with `failurePolicy: Fail`, upgrading the Operator can break unrelated workloads' API calls.

Consider:

- Webhook replica counts and Node/zone distribution.
- PDBs and `maxUnavailable`/`maxSurge` settings on the Operator/webhook itself.
- Readiness endpoints on the webhook Service and certificate validity/rotation.
- Real APIServer-to-webhook networking, not merely Pod-to-Pod.
- Timeouts and failurePolicy matched to required protection levels.

Two webhook Pods scheduled onto the same Node or zone still share a failure domain. Node rotation plans must account for Operator, webhook, and operand Pods together.

### 9.3. Minimum Observability SLIs

| SLI | Meaning |
| --- | --- |
| Controller `Ready` and restart count | Is the process alive and free of crash loops? |
| Reconcile success/error rate | Are CR syncs failing repeatedly? |
| Workqueue depth, wait time, and retries | Is a backlog building up? |
| `observedGeneration` vs. `metadata.generation` | Has CR status caught up to new specs? |
| CR conditions `Ready/Progressing/Degraded` | Is the operand reporting healthy? |
| Admission/conversion webhook errors/latency | Is the API path slowed or blocked? |
| Controller-driven API rate/errors/429s | Is the Operator overloading kube-apiserver? |
| Backup/restore, cert expiry, PV/DB health | Are critical dependencies healthy? |
| Client-facing errors/latency | Are end users actually being served? |

Not all Operators expose complete metrics or status conditions. Missing telemetry does not prove a bug, but it raises operational risk and should weigh into the evaluation score.

## 10. Risk Matrix for Decision-Making

Never stamp "security reviewed" without supporting evidence. Score each dimension by **residual risk**:

| Score | Interpretation |
| ---: | --- |
| 0 | Low risk; documented evidence and tested controls |
| 1 | Acceptable risk; minor limitations with clear owner |
| 2 | High risk; requires mitigations prior to production |
| 3 | Unverified or severe hazard; cannot approve by default |

Illustrative internal review weighting table (**suggested baseline**; calibrate per organization):

| Evaluation Dimension | Weight | Minimum Evidence |
| --- | ---: | --- |
| RBAC, runtime security, supply chain | 30% | Roles/Bindings, SecurityContext, image provenance |
| Upgrades, versioning, rollback/data migration | 25% | Compatibility matrix, upgrade/restore tests |
| Dependencies and API blast radius | 20% | CRDs, webhooks, TLS, dependency graph |
| HA/availability, headroom, observability | 15% | PDBs, readiness, SLIs, failure tests |
| Maintenance, support, operational policy | 10% | Release cadence, support windows, incident runbooks |

Suppose a candidate scores `2, 3, 2, 1, 1` across the dimensions above. Sample weighted total:

```text
0.30 × 2 + 0.25 × 3 + 0.20 × 2 + 0.15 × 1 + 0.10 × 1
= 2.00 / 3.00
```

Scores **must never obscure critical blockers**. Define mandatory **NO-GO criteria** upfront:

- Unjustified `cluster-admin` or cluster-wide Secret read access.
- Broad-scope `failurePolicy: Fail` webhook lacking HA or API path recovery plan.
- No supported upgrade path across current Kubernetes/Operator/CRD/operand versions.
- Irreversible data migrations without verified backup/restore procedures.
- Unverified image/artifact provenance or vendor lacking vulnerability response practices.
- Overly broad, un-scopable, unapproved cloud IAM permissions.
- No designated on-call/operational owner for incident response.

### GO, CONDITIONAL GO, and NO-GO

| Decision | Criteria |
| --- | --- |
| **GO** | Zero blockers, complete evidence, residual risk within approved bounds, runbooks and monitoring ready |
| **CONDITIONAL GO** | Pilot only in staging/isolated cluster or bounded scope, with a remediation deadline and assigned owner |
| **NO-GO** | Unmitigated security, compatibility, data, or dependency blocker |

**A risk score is a decision aid, not technical proof by itself.** Reports must preserve evidence links for every score and name who accepted any remaining risk.

## 11. Read-Only Hands-On Lab: Auditing an Installed Operator

This lab **never installs, upgrades, deletes CRDs, or alters webhooks/RBAC**. Pick an existing Operator in a training cluster or one you are authorized to inspect. In illustrative commands, substitute actual names for `demo-ops`, `sample-operator`, and `<...>`. If cluster-scoped resources are restricted, document the evidence gap and stop checks requiring elevated permissions; never attempt privilege escalation.

### 11.1. Identify the Installation and ServiceAccount

```bash
kubectl config current-context

kubectl get deployments -n demo-ops
kubectl get pods -n demo-ops -o wide

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{.spec.replicas}{" replicas; serviceAccount="}{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

kubectl describe deployment sample-operator -n demo-ops
```

Record: namespace, image tag/digest (prefer digest), ServiceAccount, replica count, and securityContext/probes/resources. **Never paste full Pod env/logs** into reports if Secrets or credentials may be present.

### 11.2. Audit Permissions

```bash
kubectl get rolebindings -n demo-ops
kubectl get clusterrolebindings
kubectl get rolebindings -A

# For bindings confirmed to reference the ServiceAccount
kubectl describe rolebinding <rolebinding-name> -n <namespace>
kubectl describe clusterrolebinding <clusterrolebinding-name>

# For Roles/ClusterRoles referenced by those bindings
kubectl describe role <role-name> -n <namespace>
kubectl describe clusterrole <clusterrole-name>
```

Fill in the table:

| Resource/Verb | Scope | Truly Needed? | Vendor Evidence | Scope-Reduction Option |
| --- | --- | --- | --- | --- |
| `get/list/watch` CR | Namespaced/all namespaces | Needs verification | Controller watch scope | Limit watch to specific namespaces |
| `create/patch` StatefulSet | Operand namespace | Yes if managing DB | Reconcile contract | Namespace-scoped Role |
| `get secrets` | Namespace or cluster-wide | High risk | TLS/credential function | Narrow to specific namespaces/secret refs |
| `*` on `*` | Cluster | **Unacceptable** | Requires justification | Explicit RBAC + testing |

Never conclude "having a ClusterRole is automatically dangerous"; read **rules + bindings + subjects + scope**. However, ClusterRoleBindings and high-privilege verbs always require justification.

### 11.3. Inventory CRDs and Webhooks

```bash
kubectl get crds

# Inspect only CRDs confirmed to belong to the Operator
kubectl describe crd <crd-name>
kubectl get crd <crd-name> -o yaml

kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get apiservices
```

For webhooks confirmed to belong to the Operator:

```bash
kubectl describe validatingwebhookconfiguration <webhook-config-name>

# Or for MutatingWebhookConfiguration if applicable
kubectl describe mutatingwebhookconfiguration <webhook-config-name>
```

Identify matched resources/operations, `failurePolicy`, `timeoutSeconds`, destination Service, cert/CA, backend Pods, and tolerance to losing a Node. When viewing full YAML, avoid pasting `caBundle` or unnecessary sensitive fields into reports; `caBundle` itself is usually a public CA cert, yet reports only need to describe configuration and validity.

### 11.4. Check Availability and Dependencies

```bash
kubectl get deployments -n demo-ops
kubectl get pods -n demo-ops -o wide
kubectl get services -n demo-ops
kubectl get endpointslices -n demo-ops
kubectl get pdb -n demo-ops

kubectl get events -n demo-ops \
  --sort-by=.metadata.creationTimestamp
```

If the Operator manages StatefulSets/PVCs, inspect workloads and storage in operand namespaces (when authorized) rather than only controller Pods. Document backup workflows, certificates, registries, and cloud IAM from accessible docs/metadata—**never attempt to extract secret keys**.

### 11.5. Evaluate Upgrades on Paper (Do Not Run Upgrade)

Using the vendor's official support matrix and release notes, complete:

| Component | Current Version | Target Version | Tested Compatible? | Notes |
| --- | --- | --- | --- | --- |
| Kubernetes | Fill actual | Cluster plan | Yes/no/unknown | API deprecations |
| Operator controller | Current image/chart/bundle | Planned release | Yes/no/unknown | RBAC/webhook diff |
| CRD storage | `storage` + `storedVersions` | Target schema | Yes/no/unknown | Conversion/migration |
| Operand | Engine/app version | Target release | Yes/no/unknown | Data format/quorum |
| Dependencies | certs/CSI/cloud API | Target versions | Yes/no/unknown | Ownership and fallbacks |

Without a clear support matrix, **never conclude "it runs today so it will upgrade cleanly"**.

### 11.6. Make Decisions for Three Hypothetical Scenarios

**Scenario A:** An Operator requests `cluster-admin`, runs `privileged` Pods, and mounts `hostPath` to the Node filesystem; the vendor offers no justification. Even with a Ready controller, the right call is **NO-GO for production** until justified/scoped down, security reviewed, and tested properly.

**Scenario B:** An Operator uses a namespace-scoped Role, digest-pinned images, and stable CRDs; however, its conversion webhook (`failurePolicy` per design) needs a TLS backend and runs only one Pod with no PDB or node spread. Issue **CONDITIONAL GO** for staging, prioritizing backend-loss testing, adding HA, and writing runbooks before production.

**Scenario C:** An Operator has sound permissions, HA webhooks, and tested backups; however, the new operand version performs an irreversible migration and restore has never been tested. Issue **NO-GO for the upgrade** until DR testing meets RPO/RTO, even though the current installation is healthy.

### 11.7. Sample Evaluation Report Template

| Item | Required Findings |
| --- | --- |
| Identification | Operator, publisher, artifact digest, environment |
| Scope/Purpose | Managed CRD/operand types, business value |
| RBAC | ServiceAccount, Bindings, sensitive rules, scope, and justifications |
| Pod Security / Supply Chain | Privileged/hostPath, image provenance, SBOM/CVE, IAM |
| API Blast Radius | CRDs, webhook matches, failurePolicy, conversion, APIService |
| Dependency Graph | DNS/CNI/CSI, certs, cloud APIs, registry, external services |
| Upgrade Path | Kubernetes/Operator/CRD/operand matrix, data and migrations |
| Backup & Rollback | Restore tests, RPO/RTO, rollback limitations |
| HA & Observability | Replicas, PDB/spread, readiness, error/latency/reconcile metrics |
| Blockers & Owner | Evidence, mitigation plan, accountable owner |
| Decision | GO / CONDITIONAL GO / NO-GO and applicability scope |

Sensitive data such as tokens, credentials, private keys, Secret contents, and customer data must be protected; include only the minimum facts needed in the assessment report.

## 12. Troubleshooting After Installing an Operator

| Symptom | Hypothesis | Inspection Steps |
| --- | --- | --- |
| CR created yet `status.observedGeneration` never updates | Controller not watching, RBAC error, queue/reconcile failing | Deployment/Pod logs, Role, events, CR status |
| Operator `CrashLoopBackOff` | Missing config/cert/secret, runtime error, bad image | `kubectl describe pod`, logs `--previous` |
| CRD `Established=False` | Schema/group name collision or invalid manifest | CRD conditions, validation errors |
| API create/update times out on specific resources | `Fail` admission webhook missing endpoints, TLS, or network path | Webhook rules, Service/EndpointSlice, API logs |
| CR GET/LIST fails after upgrade | Conversion webhook or stored version incompatibility | CRD conversion, webhook readiness, version matrix |
| Operator Ready yet operand NotReady | Scheduling/PVC/CNI/image/quorum/application issue | Operand Pods, Events, StatefulSet status, storage |
| Operator processes only one namespace | Watch scope/flags or RBAC excludes other namespaces | Operator flags, bindings, controller logs |
| Workqueue/retries climbing | API throttling, dependency failure, non-idempotent reconcile | Metrics, logs, API 429s, credential expiry |
| Uninstall stuck | Finalizer/cleanup unfinished | CR finalizers, controller health, external resources |
| Upgrade completed yet data cannot roll back | Operand format/CRD storage migration | Backups, restore runbook, compatibility matrix |

Sample read-only diagnostic commands (**non-mutating**):

```bash
kubectl describe deployment sample-operator -n demo-ops

kubectl get pods -n demo-ops -o wide
kubectl get events -n demo-ops \
  --sort-by=.metadata.creationTimestamp

# Choose actual Pod/container; logs may contain sensitive data
kubectl logs <operator-pod> -n demo-ops \
  -c <container-name> --tail=100 --timestamps=true

kubectl get crd <crd-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{"\n"}{end}'
```

If controller logs expose credentials or customer data, never share raw logs. For CRs with finalizers, never strip finalizers to "unblock" without inspecting cleanup—especially when the Operator manages storage or external cloud resources.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "An Operator runs in its own namespace so its powers are confined there." | ClusterRoleBindings, CRDs, webhooks, and cloud IAM can impact the entire cluster |
| "RBAC `get secrets` is read-only so it's harmless." | Reading secrets enables credential theft, data access, and lateral privilege escalation |
| "CRDs are just schemas; edit or delete freely." | CRDs are API contracts holding cluster CR data; deletion can wipe CRs |
| "Controller Ready means all operands are healthy." | Check CR conditions, Pods, PVs, Services, and application behavior |
| "A PDB guarantees the webhook will never go down." | PDBs mainly govern voluntary disruptions, not Node/zone losses or crashes |
| "Webhook `Ignore` is always safer than `Fail`." | Ignore bypasses critical validation and protection policies |
| "Latest Operator automatically supports current Kubernetes." | Always check the per-version support matrix |
| "Rolling back the image rolls back CRDs and data." | Migrations, schemas, storage, and operand data formats may be irreversible |
| "Helm automatically upgrades/deletes all CRDs with the chart." | CRDs in `crds/` follow special lifecycle rules; verify chart and docs |
| "Multiple controller replicas equals HA." | Requires safe leader election/concurrency, Node spread, and webhook HA |
| "One webhook Pod is fine if auto-restart exists." | During recovery, API requests matching the webhook can still fail |
| "No metrics means the Operator has no errors." | Lack of observability increases risk; rely on logs, conditions, and thorough testing |
| "Deleting the finalizer fixes uninstall." | Can abort cleanup, leak cloud resources, or corrupt data consistency |
| "Switching to `cluster-admin` fixes all RBAC errors." | Enlarges blast radius and hides exact missing rules; fix with least privilege |

## 14. Pre-Production Approval Checklist

| Question | PASS When |
| --- | --- |
| Is the publisher trustworthy? | Artifacts have provenance, security policy, CVE SLA, and clear owner |
| Which RBAC rules are needed? | ServiceAccount, rules, bindings, scope justified; no unapproved excess rules |
| What host/secret/cloud access does the Pod have? | SecurityContext/IAM/NetworkPolicy restricted and tested |
| Are there CRDs/webhooks/APIServices? | Cluster-wide impact, TLS, and failure modes mapped |
| Are versions compatible? | Kubernetes–Operator–CRD–operand matrix and dependencies clear |
| Did upgrade pass in staging? | Migrations, reconciliation, webhooks, and operands verified |
| Do backup and restore actually work? | Restore test meets RPO/RTO; rollback limits documented |
| Is HA and headroom sufficient? | Operator/webhook/operand readiness, PDBs, topology, and capacity verified |
| Were dependency failures tested? | Webhook outage, cert expiry, API 429s, Node loss, and registry outages evaluated |
| Is it observable and supportable? | Metrics/logs/status/events, runbooks, alerts, on-call owner ready |
| Is there a stop and uninstall plan? | No accidental CRD/CR/volume loss; cleanup/finalizers understood |

**Summary:** Evaluating a third-party Operator means evaluating an **autonomous privileged actor adjusting your cluster**, not merely a YAML bundle. You must jointly evaluate **RBAC and runtime security**, **API/data upgradeability**, **dependencies capable of breaking the API path**, and **availability and recovery**. Only once these conditions are backed by manifests, testing, and telemetry should an Operator enter production Kubernetes operations.

### References

- [Operator pattern — Kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [CustomResourceDefinition versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/)
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
- [Helm Custom Resource Definitions best practices](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)
