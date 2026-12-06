# Feature Stability Stages, Feature Gates, and the Impact of Experimental APIs

> **Chapter: API and Objects.** In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, the goal is to understand Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and to practice deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and safe operational principles. This lesson helps evaluate feature/API stability before introducing manifests and operational workflows into a cluster.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **Alpha, Beta, and Stable/GA** stages and their implications for operational risk.
2. Distinguish **feature maturity**, **API version** (`v1alpha1`, `v1beta1`, `v1`), and **feature gates**.
3. Identify why the same manifest can be valid on one cluster yet unsupported on another.
4. Check which APIs are being served, look up corresponding schemas, and verify feature gate status by cluster type.
5. Plan testing, track deprecations, upgrade/migrate APIs, and recover when feature changes impact workloads.

## 1. "Supported by Kubernetes" Has Multiple Meanings

Kubernetes evolves continuously. A scheduling, networking, or autoscaling mechanism may be newly introduced yet lack enough real-world deployment experience to guarantee stable behavior across multiple releases. To avoid confusion, separate three questions:

- **How mature is the feature?** Alpha, Beta, or Stable/GA expresses commitment level and expectations around testing, support, and compatibility.
- **Which API version is served?** `apiVersion` in a manifest selects the group/version and schema for the API server to read or write the resource.
- **Is the required mechanism enabled?** Some features are controlled by a **feature gate** on one or more Kubernetes components; some APIs are also enabled/disabled via dedicated API serving configurations.

These three questions are related yet **not identical**. For instance, a Beta feature might be enabled by default in a given release, yet not every managed cluster allows configuring it; a resource type using `apiVersion: v1` does not mean every newly added behavior on that resource is already GA.

```mermaid
flowchart TD
    A["Want to use a Kubernetes mechanism"] --> B{"Does this Kubernetes version implement the feature?"}
    B -->|No| X["Choose a compatible alternative or plan an upgrade"]
    B -->|Yes| C{"Is the API group/version served?"}
    C -->|No| X
    C -->|Yes| D{"Are there feature gates or platform prerequisites?"}
    D -->|Yes| E["Check gates, relevant components, provider, and configuration"]
    D -->|No| F["Check schema, RBAC, admission, and environment"]
    E --> F
    F --> G["Test functionality and failure scenarios"]
    G --> H["Then decide rollout scope"]
```

**Concrete example:** The API server may accept a `spec` field in a manifest, yet a controller may lack support or a required feature gate may be disabled, preventing the desired behavior from occurring. Conversely, `no matches for kind ... in version ...` typically happens **before** controller processing: the API group/version or `kind` is not provided in the cluster.

## 2. Feature Maturity Stages: Alpha, Beta, Stable/GA

| Stage | Purpose and Expectations | Typical Default | Risks and Usage |
|---|---|---|---|
| **Alpha** | Experimental mechanism; interface, behavior, and data may change or be removed between versions. | Alpha feature gates are **typically off by default** when gated. | Evaluate only in controlled lab/canary environments; do not rely on long-term compatibility contracts. |
| **Beta** | Feature has undergone broader testing, aims at real-world usage, and gathers feedback; limitations may remain. | Beta feature gates are **typically on by default** when gated, though must be verified per release. | Can be considered for deployment with testing, monitoring, rollback plans, and close review of release changes. |
| **Stable / GA** | Feature declared stable, with compatibility and support commitments per project policy. | Typically available; the corresponding gate may linger during a transition period or be removed from the gate list. | Suitable as a long-term foundation, though version, infrastructure dependencies, and API lifecycle must still be verified. |

**Important note:** "Alpha off, Beta on" is a **common** convention, not an absolute law for every feature or every Kubernetes release. Defaults can change as a feature advances through stages; certain gates have special constraints and may be locked to a specific state. The official feature gate table **for the exact version** and provider documentation are the authoritative sources.

### Maturity Does Not Equal "Bug-Free"

GA signifies a stronger support/compatibility commitment, **not** a guarantee that workloads are always available, downtime-free, or compliant with every system's security requirements. Even with GA APIs, you can still hit configuration errors, wrong RBAC, admission denials, insufficient scheduler capacity, CSI/CNI errors, or intentional behavior changes under deprecation policy.

Features typically go through proposal, review, and testing across Kubernetes releases (you can consult each feature's *KEP* enhancement proposal). Never conclude a feature is GA just by looking at a field name.

## 3. API Version Differs from Feature Gate State

### 3.1 How to Read `apiVersion`?

In a manifest, `apiVersion` specifies the API's **group/version**, while `kind` is the object type. Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  # Selector and template omitted to focus on apiVersion.
```

`apps/v1` is the **stable API** for the Deployment type used here. It does **not** tell you the cluster version, is not an application image tag, and does not by itself state which newer Deployment features are enabled.

API version suffixes generally mean:

| Notation | Common Meaning | Group/Version Example |
|---|---|---|
| `v1alpha1`, `v1alpha2` | Alpha API: schema/behavior may change incompatibly, even between two alpha versions. | `features.example.io/v1alpha1` *(hypothetical, not a built-in API)*. |
| `v1beta1`, `v1beta2` | Beta API: higher reliability and compatibility expectations than Alpha, yet version transition policies still need tracking. | `features.example.io/v1beta1` *(hypothetical)*. |
| `v1`, `v2` | GA API versions within their respective groups, e.g., `apps/v1`, `autoscaling/v2`. | `apps/v1`, `networking.k8s.io/v1`. |

`v2` does **not** mean Beta, and `v1beta1` does **not** mean the running Kubernetes 1.x version. Numbers and suffixes belong to a **specific API**; `v1` in one group differs from `v1` in another. Core APIs can be written simply as `v1` without a group prefix.

### 3.2 Must Alpha/Beta Features Use `v1alpha1`/`v1beta1` APIs?

**No.** A new feature can be added as a field or behavior inside a resource that already uses a GA API. Conversely, a third-party CRD can publish `v1beta1` regardless of which feature gates Kubernetes enables. Evaluate feature age, API status, and CRD/controller developer commitments **independently**.

The example below only illustrates the syntax of a **hypothetical custom resource**. It **does not exist** on standard Kubernetes clusters and must not be `apply`ed unless the matching CRD is installed:

```yaml
apiVersion: tasks.example.io/v1alpha1
kind: BatchPlan
metadata:
  name: sample-plan
spec:
  executionMode: experimental
```

Here, group `tasks.example.io`, version `v1alpha1`, and `kind: BatchPlan` are defined by the CRD author. The presence of `v1alpha1` does not implicitly enable any feature gate in core Kubernetes.

### 3.3 *Served* APIs and *Storage* Versions

The API server can serve **multiple versions of the same resource** during a transition period. Clients send/receive data in the requested version; the system may need to convert between access versions and storage versions.

- **Served version:** a version clients can call and write in `apiVersion`.
- **Storage version:** the version used to persist objects behind the API server. For CRDs, versions are declared under `spec.versions` and marked `served`/`storage`; CRDs may need a conversion webhook when schemas differ significantly.
- **Manifests still using a removed version:** the API server may reject old manifests even if stored objects in the cluster are converted and served at the new version. Hence you must manage **both clients/manifests and persisted data**.

Never assume changing the `apiVersion` string alone is enough: fields, defaults, validation rules, or semantics can differ between two versions.

## 4. What Is a Feature Gate, and Where Does It Operate?

A **feature gate** is a mechanism allowing a piece of functionality defined by the Kubernetes project to be toggled on/off while still under rollout or transition. A gate typically has a **name**, **default value**, and **maturity stage by Kubernetes release**. Configuration syntax examples:

```text
--feature-gates=GateName=true
--feature-gates=GateA=true,GateB=false
```

> `GateName`, `GateA`, `GateB` here are **placeholder names illustrating format**; they are not valid gates to copy and run. Actual gate names, supported components, defaults, and permissions to override values must be checked in documentation for the **exact version**.

### 4.1 Enabling a Gate Differs from Enabling an API Group/Version

At least two kinds of configuration conditions must be distinguished:

1. **Feature gate:** controls a capability/execution branch inside components such as the API server, controller manager, scheduler, kubelet, or kube-proxy depending on the feature.
2. **API serving configuration (API enablement):** determines whether an API group/version is served, e.g., via `--runtime-config` on the API server where applicable; for CRDs, group/version is controlled by the CRD and `served: true`.

An experimental API being served does not mean the related feature works end-to-end; enabling a feature gate also does not create a missing CRD. A feature may additionally require admission plugins, controllers, RBAC, CSI/CNI, kernel support, or provider integration.

### 4.2 Gates Can Span Multiple Components

For example, a scheduling-related feature may require the scheduler to understand a new behavior while the API server must accept the corresponding config field. Likewise, a container runtime feature may depend on support in both node **kubelet** and the API server. Enabling a gate on **one** component does not guarantee other components operate uniformly.

| Where to Configure/Inspect | What to Note |
|---|---|
| `kube-apiserver` | Can control whether the API recognizes/allows certain fields or mechanisms. |
| `kube-controller-manager` | Can control specific controller reconciliation loops or handlers. |
| `kube-scheduler` | Can control specific scheduling logic. |
| `kubelet` on each node | Can control node-side behavior; avoid inconsistent configs when features depend on kubelet. |
| External add-ons/drivers/controllers | May have **their own** feature-toggle mechanisms, not necessarily the core Kubernetes feature gate system. |

The same gate name does not mean you must configure it on **every** component: configure only where the feature's documentation specifies. In self-managed setups, changing startup flags may require editing static Pod manifests and restarting components; in managed Kubernetes, users typically **lack permission** to edit control-plane flags directly.

### 4.3 What Happens When a Gate Graduates to GA?

A feature declared GA may continue to be gated during a transition window, become locked on by default, or have its gate **removed** in later releases. Therefore:

- Do not assume a gate exists forever and can be set to `GateName=false` on every version.
- A startup command containing a **removed** gate name may cause config errors or be rejected; review release notes and the gate list of the target version.
- During upgrades, cross-check **changed default values**, removed/locked gates, and compatibility across components/nodes.

## 5. Prerequisites for Using an Experimental API Under Control

For an application to use an experimental API/feature safely, **multiple layers of conditions** must hold, not merely `kubectl apply` succeeding without error:

| Condition Layer | Verification Question | Risk If Skipped |
|---|---|---|
| **Cluster version** | Do the current Kubernetes version and planned upgrade version support this mechanism? | API or field disappears or changes meaning after upgrade. |
| **API discovery** | Are the group/version and `kind` actually served? | `no matches for kind ... in version ...` error. |
| **Feature gates** | Are required gates enabled on the right components? What is the default in this version? | Field rejected, ignored by downstream logic, or workload fails to achieve expected behavior. |
| **Validation and admission** | Do schemas, webhooks, org policies, quotas, and RBAC accept the object? | Request rejected or mutated. |
| **Execution controllers** | Have the controller, scheduler, kubelet, or add-on implemented the functionality? | Object is stored yet not acted on as expected. |
| **Infrastructure & data** | Do CNI/CSI, node kernel, cloud provider, and storage/backup satisfy requirements? | Runtime errors, stuck Pods, or availability/data loss. |
| **Operations** | Are monitoring, rollback procedures, backups, and testing permissions in place? | Late error detection; hard to revert to a safe config. |

For Alpha, every condition layer requires tighter verification since implementation behavior and APIs can change quickly. For Beta, review **published limitations**, environment support, and GA roadmap. Even for GA, review practical limits such as multi-AZ topology, storage, networking, and security policies.

## 6. Practical Impact of Choosing an Experimental API

### 6.1 Post-Upgrade Compatibility Risks

Scenario: an application team writes manifests for `v1alpha1` of a custom resource or experimental API. On the current version, the config is accepted and the controller runs. After upgrading:

- The old API version may **no longer be served**, leaving `kubectl apply`, CI/CD pipelines, or GitOps tools unable to read/write old manifests.
- Fields in `spec` may be renamed, restructured, or change meaning; version conversion (if any) must be tested.
- Gates may change defaults, become locked, shift maturity stage, or be removed in the new release.
- Clients, operators, webhooks, and automation calling the old API may break even while running Pods are not immediately affected.

Therefore, scan **everywhere the API is used**: Git manifests, Helm/Kustomize, Terraform/providers, operators, webhooks, scripts, client SDKs, and pipelines. Do not check only objects currently visible in the cluster.

### 6.2 Deprecation Differs from Removal

**Deprecated** means an API/feature is scheduled to be retired and should be migrated to a replacement, yet may still be served in the current version. **Removed** means the API version is no longer served in the referenced release; any new request using that version will fail.

```mermaid
flowchart LR
    A["API introduced"] --> B["API active and replacement version exists"]
    B --> C["Old API deprecated\nWarnings and migration window"]
    C --> D["Later Kubernetes version removes old API"]
    D --> E["Old manifests/clients fail\nServed version required"]
```

Compatibility policies and retention windows **differ across Alpha/Beta/GA**, and Kubernetes API deprecation documentation must be consulted. Alpha versions generally carry no compatibility commitments like GA APIs; experimental versions can be removed without an automatic upgrade path. For stable APIs, the project follows stricter compatibility/deprecation rules, though "GA" does not mean every old group/version is served forever.

### 6.3 Data and Recovery Risks

When testing a storage, controller, or custom resource mechanism, API changes can affect **persisted data**, finalizers, conversion versions, or resource reclamation. An application Deployment rollback **does not necessarily** restore schemas, etcd state, volumes, or external data. If using a multi-version CRD, clarify the storage version, conversion capability, and conversion webhook health before upgrading.

An etcd snapshot also does not replace backups of **application data** stored in PersistentVolumes or external databases; backup scope must match the service's RPO/RTO.

### 6.4 Multi-Team and Managed Kubernetes Risks

- A shared cluster may host workloads from multiple teams; toggling gates at control-plane/node level can affect more than the test application.
- Managed providers may apply upgrade schedules, feature gate policies, API limits, or add-ons differently from self-managed setups; do not assume identical configuration authority.
- Third-party CRDs/operators have **their own release cadence and compatibility policies**. A `v1` CRD version does not prove the operator supports every Kubernetes version or application behavior.
- Using experimental APIs in RBAC, admission, or networking requires assessing false-deny/allow risks since misconfiguration can disrupt deployments across an entire namespace.

## 7. Checking APIs and Feature Gate Signals with `kubectl`

The commands below are **read-only**; they do not enable features or modify the cluster. Verify context first:

```bash
kubectl config current-context
kubectl version
kubectl api-versions
kubectl api-resources
kubectl api-resources --api-group=apps -o wide
kubectl get --raw='/apis'
kubectl get --raw='/apis/apps/v1'
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec.strategy --api-version=apps/v1
```

| Check | What Can Be Concluded | What **Cannot** Be Concluded |
|---|---|---|
| `kubectl version` | Returns client and server versions as a basis to look up feature gates by release. | Whether a specific gate is enabled. |
| `kubectl api-versions` | Group/versions advertised as served by the API server. | End-to-end feature behavior, active controller, or enabled gates. |
| `kubectl api-resources -o wide` | Resources/kinds, API groups, namespaced scope, and advertised verbs. | Sufficient RBAC, admission, or quota to create resources. |
| `kubectl get --raw='/apis/...'` | Group/version discovery metadata published by the API server. | Actual stability or individual gate state. |
| `kubectl explain ...` | Schema/field info published for the queried API version. | Whether every component supports that field's behavior at runtime. |

**There is no single universal `kubectl` command across all clusters** that prints every active gate on all control-plane components and worker nodes. Verifying gates requires combining version info with actual configuration, provider documentation, and controlled testing.

### 7.1 On Self-Managed Clusters

Platform teams can inspect startup configuration of relevant components, such as control-plane static Pod manifests on nodes, kubelet flags, or cluster provisioning configs. **Do not** guess a gate is enabled simply because its name appears in docs or because a node is running.

If permitted to read the API server's mirror Pod in a `kubeadm`-configured cluster, the command below can show part of the startup command; it is **not guaranteed** to fit all architectures or show full config:

```bash
kubectl -n kube-system get pods -l component=kube-apiserver -o yaml
```

On other clusters, names/labels and declaration paths vary; on managed Kubernetes, control-plane Pods may **not be visible**. Beyond the API server, verify the exact components specified by the gate's docs. For gates enabled by default, **absence of a config flag does not mean disabled**.

### 7.2 On Managed Clusters

Read the provider's version matrix and supported feature table, configurable node-pool/control-plane settings, release notes, upgrade policy, and SLA. If you lack permission to change control-plane flags, choose features **officially supported** by the service or contact your administrator/provider. Do not deploy a workload assuming a gate is enabled merely from experience on a self-managed cluster.

### 7.3 Testing Schemas Without Persistent Writes

Once you have a **real manifest** and know the target namespace exists, you can run:

```bash
kubectl apply --dry-run=client -f experimental.yaml -o yaml
kubectl apply --dry-run=server -f experimental.yaml
kubectl diff -f experimental.yaml
```

These commands **require that you have a valid `experimental.yaml` file**, not a pre-created filename from this lesson. `--dry-run=client` is limited because it does not fully evaluate server admission/validation. `--dry-run=server` submits the request through the API without saving the object; it still depends on RBAC, namespace, and webhook dry-run support. `kubectl diff` compares against current state but can exit non-zero when differences exist and may invoke server-side dry-run depending on resource type. **A passing dry-run does not prove the feature works properly** when controllers, the scheduler, or kubelet execute it.

## 8. Process for Evaluating an Experimental Feature

Suppose a team wants to adopt a new scheduling feature marked **Beta** in the Kubernetes version they plan to upgrade to. Instead of enabling it straight in production, follow these steps:

1. **Identify exact name and scope:** record the feature name, KEP/official docs, gate if any, API group/version, and manifest fields; clarify whether it applies to scheduler, API server, kubelet, or add-ons.
2. **Lock the version matrix:** record current version, target version, default gate status in **each version**, served APIs, OS/node pool/CNI/CSI constraints, and configurability across managed/self-managed clusters.
3. **Define goals/metrics:** e.g., "Pods spread across three failure domains", "no increase beyond Pending time threshold", "no impact on existing workloads". Set clear acceptance and stop criteria.
4. **Build an isolated test environment:** use a lab or canary pool and representative workloads; back up required configs/data and document a safe rollback plan where supported.
5. **Verify API and config:** discovery, schema, per-component gates, permissions, admission, and provider limits; run server-side dry-run on real manifests.
6. **Test real operations:** apply under control; watch Pod scheduling, events, conditions, readiness, controller logs/metrics, and behavior during node changes or reduced capacity in permitted environments.
7. **Test upgrade beforehand:** run test suites on the target Kubernetes version; verify existing resources, GitOps/CI toolchains, operators, and drivers remain compatible.
8. **Decide production scope:** expand only with clear ownership, dashboards/alerts, runbooks, blast-radius limits, rollback or forward-fix procedures, and a migration path off the experimental API if removed later.

### Sample Test Matrix

| Scenario | Expectation | Signals to Observe |
|---|---|---|
| Create object with served API | API accepts/stores matching schema. | Dry-run output, API response, events. |
| Gate disabled in lab (if supported by docs) | Disabled behavior matches spec; no cascading failures. | Validation, scheduling/controller, logs. |
| Gate enabled on required components | New behavior meets acceptance criteria. | Object `status`, Pod conditions, metrics. |
| Switch test Kubernetes version | Manifests/clients/operators still use served API versions. | Discovery, smoke tests, deprecated API warnings. |
| Node or add-on lacks support | System surfaces clear errors and has a handling plan. | Pod events, node conditions, controller logs. |
| Revert to previous configuration | Functionality recovers without data loss exceeding RPO. | Drill outcome, data consistency. |

Never **intentionally disable gates or fail nodes** in production to test without proper procedures, approvals, and blast-radius isolation. In particular, downgrading to an older Kubernetes version is not always supported; recovery plans may require a **forward-fix**, API migration, workload reconfiguration, or restoring a new environment.

## 9. Preparing for Upgrades When APIs Are Deprecated

A safe upgrade process does not stop at checking that Deployments are Ready beforehand:

| Phase | Actions to Take |
|---|---|
| **Inventory** | Identify deprecated APIs from release notes and the API deprecation guide; scan manifests, Helm/Kustomize, GitOps, CRDs, operators, client SDKs, webhooks, scripts. |
| **Detect legacy usage** | Where the environment permits, check API server warnings, audit logs/metrics for deprecated API calls; avoid looking only at currently stored objects. |
| **Convert** | Switch to served group/versions; update fields, defaults, and semantics per target API docs; update dependent tools. |
| **Verify data** | For CRDs, inspect `served`, `storage`, conversion webhooks, and storage migration paths; verify backups/PVs separately. |
| **Test** | Run server-side dry-run, deploy to lab, simulate rollouts, recovery, permission checks, and integration tests. |
| **Execute** | Upgrade during an appropriate window; monitor API errors, admission errors, Pending Pods, rollouts, and service metrics. |
| **Clean up** | Remove manifests still targeting old APIs, retire removed gate configs, and update runbooks and automated policy checks. |

### Example Replacing an API in a Manifest

Suppose a resource in an older experimental version gains a new GA version. Do not perform a blind swap like:

```diff
-apiVersion: group.example.io/v1beta1
+apiVersion: group.example.io/v1
 kind: SampleResource
```

`group.example.io` and `SampleResource` here are **hypothetical names**. This illustrates only changing the top line: beyond `apiVersion`, read the migration guide because schemas, selectors, defaults, update constraints, and the corresponding controller may have changed. For CRDs, confirm the CRD declares the new version `served: true`, and if data conversion applies, verify conversion is properly configured.

## 10. Common Misconceptions and Errors

| Claim/Symptom | Why It Is Misleading | How to Handle |
|---|---|---|
| "`apps/v1` is GA so every new Deployment field is GA." | API version and individual feature maturity are not the same thing. | Check feature gates/KEPs and field docs per Kubernetes version. |
| "Beta is always enabled." | Gate defaults can change or vary by release and provider. | Check the gate table **for the exact version** and verify config. |
| "`kubectl api-versions` lists the group, so the feature works." | Discovery only proves the API is advertised as served. | Verify gates, controllers, dependencies, and test behavior. |
| "Enabling the gate on the API server is enough." | Some features require kubelet, scheduler, controller, or add-ons in sync. | Identify components per feature docs; verify the whole path. |
| "Dry-run passed means deployment is safe." | Dry-run does not run workloads or prove readiness or data compatibility. | Run lab/canary and test failure/recovery. |
| `no matches for kind ... in version ...` | API group/version not served, wrong `kind`, missing CRD. | Use discovery, compare versions, install right CRD if permitted. |
| `unknown field ...` or rejected by admission | Field absent in schema, wrong type, unmet gate/policy/validation. | Read error from API response, `kubectl explain`, events, and gate/version docs. |
| "Once deprecated, the API disappears immediately." | Deprecation and removal are distinct states. | Check the exact version where warnings begin and where removal occurs. |
| "Changing `apiVersion` finishes migration." | Schemas, semantics, defaults, storage, and operator requirements may change. | Follow migration guides and test on the target version. |
| "Having an etcd backup backs up all data." | Database/volume data may reside outside etcd. | Back up application data appropriately and test restores. |

## 11. Self-Check Questions

1. A cluster accepts a manifest with `apiVersion: apps/v1`. Can you conclude a new autoscaling feature related to Deployment is already GA? Why?
2. Looking at `kubectl api-versions`, you see the desired group/version. Which conditions still need verification before deploying?
3. How does a feature gate differ from the API server serving an API group/version?
4. Why might a gate need checking on kubelet and the scheduler, not only the API server?
5. A `v1beta1` API is deprecated yet still served. Can you keep using it indefinitely without updating pipelines?
6. If using a CRD with both `v1beta1` and `v1`, why inspect `served`, `storage`, and the conversion webhook?
7. What limitations might you face when trying to enable a Beta gate on a managed cluster?
8. List at least four risk-reduction steps before adopting an experimental API for production workloads.

**Answer Hints:** (1) No, `apps/v1` identifies Deployment's API; individual feature maturity must be checked via releases/KEPs. (2) Gates, controllers, RBAC, admission, nodes/add-ons, data, upgrade versions, and behavioral tests. (3) Gates control functionality inside components; group/version serving controls accessible API endpoints. (4) Some features span scheduling logic and node-level execution. (5) No, check removal timeline and migrate clients/manifests. (6) Clients and persisted data across versions may require conversion to avoid incompatibility. (7) Lack of control-plane configuration access; gates and upgrade schedules depend on the provider. (8) Inventory, lock version matrix, lab/canary, dry-run, runtime tests, backups/rollback, monitoring, and migration plan.

## Official References

- [Kubernetes Feature Gates](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/): list of gates, stages, default states, and associated Kubernetes releases.
- [Kubernetes API Deprecation Policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/): rules for API stability, deprecation, and removal.
- [Kubernetes Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/): guide for migrating APIs removed from service.
- [Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/): working with the API, discovery, and resource versions.

## Conclusion

When evaluating a Kubernetes feature, read **Alpha/Beta/GA maturity**, **the API group/version actually being served**, **feature gates across relevant components**, and **runtime dependencies** as four distinct pieces. For experimental APIs, a successful `apply` is only an initial condition: verify operational behavior, upgrade/migration paths, data safety, and recovery options before treating a feature as fit for your workload's availability requirements.
