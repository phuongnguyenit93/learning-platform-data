# Managing Auto-Generated Configurations and Changing Resource Identities

In Kubernetes, manifests describe more than **Pods, Deployments, and Services** or how they are scheduled. Manifests also describe the **configuration** applications consume: ConfigMaps, Secrets, environment variables, mounted files, and references to other objects. When configuration changes, a reliable deployment system must answer three questions:

1. **Was the new configuration content generated accurately and traceably?**
2. **Which workloads actually receive the new configuration, and when?**
3. **Did the resource's identity change, and if so, who is responsible for updating references, transitioning traffic, and cleaning up old resources?**

For instance, Kustomize can generate a ConfigMap named `api-settings-<hash>`. When configuration inputs change, it generates a **new name** and updates recognized Kubernetes references within the same build. That updates the Deployment's Pod template and triggers a rollout toward the desired state. Yet if a CRD or external system holds the old ConfigMap name string, if a Secret leaks in the pipeline, or if old resources are pruned too early, the application can still suffer outages.

This lesson belongs to the **Manifest Management** chapter of the Kubernetes module, bridging Deployments, Services, RBAC, scheduling, and safe operations. The focus is on **Kustomize generators, object identity, reference updates, controlled rollouts, and the lifecycle of generated resources**. We also contrast equivalent mechanisms in Helm and GitOps so a content change is never confused with an identity change.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **configuration source files**, **rendered manifests**, **stored Kubernetes objects**, and **actual data used by running processes**.
2. Create ConfigMaps/Secrets with Kustomize `configMapGenerator` and `secretGenerator`, understanding content-based hash suffixes.
3. Explain when Kustomize updates `configMapRef`, `configMapKeyRef`, `secretKeyRef`, and `volumes[].configMap` within the same build, and when custom references need extra configuration.
4. Distinguish identity by **group/kind/namespace/name**, UID, `resourceVersion`, and `generation`; recognize when a name change creates a brand-new resource.
5. Decide when ConfigMap/Secret names should rotate via hashes versus remain stable with rollouts driven by checksum/Pod-template annotations.
6. Analyze how configuration updates affect **env vars**, projected/mounted volumes, `subPath`, rollouts, rollbacks, and application availability.
7. Apply overlays, `behavior: merge/replace`, labels, namespaces, GitOps pruning, and secure Secret handling.
8. Perform preflight checks, diffs, applies, verification, cleanup, and recovery when configuration or resource identity changes unexpectedly.

## 2. Distinguishing Four States of Configuration

An `app.env` file in Git does not automatically become values inside a running process. It passes through multiple layers:

```mermaid
flowchart TD
    Source["Declarative source<br/>Git / app.env / values / Secret source"] --> Render["Kustomize / Helm<br/>render manifests"]
    Render --> Objects["Kubernetes API<br/>ConfigMap / Secret / Deployment"]
    Objects --> Pod["Pod template and references<br/>envFrom / volume / env"]
    Pod --> Runtime["Running process<br/>env / files / in-app cache"]
    Objects --> Reconciler["Controller/GitOps<br/>compares desired vs actual"]
    Reconciler --> Pod
```

| Layer | Examples | Questions to Answer |
|---|---|---|
| **Source** | `app.env`, Git commit, Helm values, encrypted Secret source | Who changed it? Are review, versioning, and access controls in place? |
| **Render** | `kubectl kustomize ./overlays/prod`, `helm template` | Were names and references generated properly? Is output reproducible? |
| **API object** | `ConfigMap/api-settings-<hash>` and `Deployment/api-demo` | Which objects exist; what are their metadata, namespace, and UID? |
| **Runtime** | New Pods have `APP_MODE=production`, old Pods still hold prior values | Were Pods recreated? Does the app reload files when contents change? |

If a pipeline only checks that `kubectl apply` returned exit code 0, that confirms only part of the chain. You must verify **rendered objects**, **updated Pod templates**, and **impact on the application/Service**.

## 3. What Does "Resource Identity" Mean in Kubernetes?

A Kubernetes object is identified by its API resource, scope, and name. For typical namespaced resources, consider **API group/resource**, **namespace**, and **`metadata.name`**. For cluster-scoped resources, namespace does not apply. When discussing manifests, people often shorthand this as **group/version/kind + namespace/name**, though the API version used to access an object is not necessarily a separate logical identity when the API supports version conversion.

| Field / Concept | Meaning | When Changed |
|---|---|---|
| `apiVersion`, `kind` | Identifies the object's API type | Changing resource kind creates a different object; changing served CRD version requires checking conversion semantics |
| `metadata.namespace` | Naming scope for namespaced resources | Moving to a new namespace typically **creates a different object**, not an in-place "move" |
| `metadata.name` | Name used to access the resource within its scope | Renaming typically **creates a new object and leaves the old one**, not an in-place rename patch |
| `metadata.uid` | Unique identity of an object's **existence instance**, assigned by API Server | Deleting and recreating with the same name yields a new UID; `ownerReference` depends on UID |
| `metadata.resourceVersion` | State version token for concurrency/watch | Increments on object updates; not an application version number |
| `metadata.generation` | Tracks desired-state generation when relevant spec fields change | Controllers use it alongside `status.observedGeneration` to track reconciliation progress |
| `metadata.labels` and `annotations` | Metadata for selection, tracking, rollouts, or tooling | Usually updated in place, though controllers relying on labels/selectors may shift traffic |

**A Kustomize hash suffix is not a UID.** It is part of the **rendered name** computed from generator inputs so new builds can create distinctly named objects. Each ConfigMap/Secret's UID is still assigned by the Kubernetes API Server upon creation.

For example, one build creates `ConfigMap/api-settings-k9h2g6m7t8` and the Deployment references it. After editing `app.env`, the next build may create `ConfigMap/api-settings-m5bt7c9k4g`. These are **two distinct object names**; the old object does not transform into the new one via a patch just because they share the base name `api-settings`. The hash strings in these examples are **illustrative only**, not actual computed hashes from the lesson files.

### Name Change vs. Data Change

- Updating a `ConfigMap` with the **same name**: **object identity stays the same**, content changes.
- Updating a `ConfigMap` whose **hash suffix changes**: **resource name changes**; Kubernetes may create a new object alongside the old one.
- Keeping a `Deployment` name while updating `spec.template`: **same Deployment object**, controller creates a new ReplicaSet/Pods.
- Changing a `Deployment` name or `namespace`: **creates a separate Deployment**, which may coexist and receive traffic if selectors match.
- Deleting and recreating a `Service` with the same name: UID changes and may affect ClusterIP, endpoints, or routing depending on configuration; do not treat this as a harmless update.

## 4. Kustomize Generators: From Source Config to ConfigMap

Kustomize manages manifest variations without copying full YAML per environment. `configMapGenerator` and `secretGenerator` read data from **literals, env files, or files** to generate the corresponding objects. Kustomize is built into `kubectl` via `kubectl kustomize` and `kubectl apply -k`; standalone CLIs also exist with potentially different capabilities/versions.

### 4.1. Minimal Lab Structure

```text
demo-config/
├── kustomization.yaml
├── deployment.yaml
└── app.env
```

Contents of `app.env` (non-sensitive configuration only):

```dotenv
APP_MODE=normal
REQUEST_TIMEOUT_SECONDS=5
```

File `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: demo
resources:
  - deployment.yaml
configMapGenerator:
  - name: api-settings
    envs:
      - app.env
generatorOptions:
  labels:
    app.kubernetes.io/part-of: api-demo
```

File `deployment.yaml` references the **base name** `api-settings`, without a hash:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-demo
  template:
    metadata:
      labels:
        app: api-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
          envFrom:
            - configMapRef:
                name: api-settings
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
```

Here `APP_MODE` and `REQUEST_TIMEOUT_SECONDS` are merely sample environment variables; the `nginx:1.27` image does not alter its behavior based on them. The lab uses Nginx to demonstrate **manifest generation and rollouts**; to test an application reading values, use an image/app with logic consuming those variables.

### 4.2. Render Before Applying

```bash
# Run from the parent directory containing demo-config/; no cluster needed to render.
kubectl kustomize ./demo-config

# After reviewing and once the demo namespace exists in the lab cluster:
kubectl apply -k ./demo-config
```

Conceptual rendered output:

```yaml
# ILLUSTRATIVE EXCERPT: actual hash is computed by your Kustomize version.
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings-<generated-hash>
  namespace: demo
data:
  APP_MODE: normal
  REQUEST_TIMEOUT_SECONDS: "5"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-demo
  namespace: demo
spec:
  template:
    spec:
      containers:
        - name: web
          envFrom:
            - configMapRef:
                name: api-settings-<generated-hash>
```

This excerpt **is not a complete manifest to apply**, as Deployment fields like `spec.selector` were omitted. What matters is that **both places reference the same generated name**: ConfigMap metadata and `Deployment.spec.template.spec.containers[].envFrom[].configMapRef.name`.

### 4.3. What Happens When `app.env` Changes?

Change `REQUEST_TIMEOUT_SECONDS=5` to `REQUEST_TIMEOUT_SECONDS=8` and re-render:

1. Output ConfigMap data changes.
2. The generator computes the name with the corresponding hash suffix and **may produce a new name**.
3. Kustomize updates `configMapRef.name` inside the built Deployment.
4. The Deployment's `spec.template` changes because the referenced ConfigMap name changed.
5. The Deployment controller creates a new ReplicaSet/Pods from the updated Pod template and rolls out per strategy, readiness, and actual resources/scheduling.
6. New Pods receive env vars from the new ConfigMap; old Pods retain old values until replaced.

```mermaid
flowchart LR
    Before["app.env v1<br/>timeout=5"] --> CM1["ConfigMap<br/>api-settings-H1"]
    CM1 --> Pod1["ReplicaSet v1<br/>Pod: env timeout=5"]
    After["app.env v2<br/>timeout=8"] --> CM2["ConfigMap<br/>api-settings-H2"]
    CM2 --> Pod2["ReplicaSet v2<br/>Pod: env timeout=8"]
    CM1 -.->|"May remain<br/>for rollback"| CM2
```

**Note:** The suffix is derived from generator inputs per Kustomize's behavior—it is not a security key, not `metadata.resourceVersion`, and not guaranteed to yield identical names across all tools/versions if inputs or build logic change. For reproducible deployments, pin tool versions, manifest sources, and relevant artifacts.

## 5. How Far Does Kustomize Automatically Rewrite References?

Kustomize includes **name reference transformation** for Kubernetes resource reference fields it recognizes. Common fields include:

| Reference Location | Example | When ConfigMap/Secret Is Generated in Same Build |
|---|---|---|
| `envFrom[].configMapRef.name` | Load multiple keys from a ConfigMap | Typically updated to hashed name |
| `env[].valueFrom.configMapKeyRef.name` | Read a single ConfigMap key | Typically updated to hashed name |
| `volumes[].configMap.name` | Mount ConfigMap as a volume | Typically updated to hashed name |
| `envFrom[].secretRef.name` | Load keys from a Secret | Typically updated to generated Secret name |
| `env[].valueFrom.secretKeyRef.name` | Read a Secret key | Typically updated to generated Secret name |
| `volumes[].secret.secretName` | Mount Secret as a volume | Typically updated to generated Secret name |
| A **custom resource** field | E.g., `Widget.spec.templateConfigRef` | **Not guaranteed by default**; needs extra config/transformers |
| Strings inside ConfigMap files | E.g., URL or resource name inside `app.properties` | Does not guess semantics to replace arbitrary strings |
| References in out-of-cluster systems | CI jobs, dashboards, database configs | Not updated automatically by Kustomize |

The word "typically" matters: exact behavior depends on field paths, resource kinds, how bases/overlays are composed, and Kustomize version. **Do not treat name reference transformation as a blind string find-and-replace across all YAML files.** Inspect `kubectl kustomize` output to verify every reference path.

### What If a Custom Resource Also References the ConfigMap?

Suppose an operator uses:

```yaml
apiVersion: widgets.training.example.com/v1
kind: Widget
metadata:
  name: inventory
spec:
  configMapName: api-settings
```

`spec.configMapName` is a **custom path**, not necessarily known to Kustomize. You can use **Kustomize `replacements`** or configure a `NameReference` transformer compatible with your tool version to copy the generated ConfigMap name into that field. Test the actual build rather than manually typing `<hash>` into manifests.

In some systems, it makes more sense to keep a **stable reference name** for custom resources and implement a separate rollout/checksum mechanism. Choose based on the operator's semantics: does it watch the ConfigMap, restart Pods when data changes, and tolerate config renames?

## 6. Auto-Generated Configs and the Pod Lifecycle

A ConfigMap change does not always make an application adopt new values immediately. Outcome depends on how configuration is consumed:

| How Pod Consumes Config | When **Same-Named** ConfigMap/Secret Updates | When Generator Creates **New Name** and Pod Template Updates |
|---|---|---|
| **Environment variables** via `env` or `envFrom` | Values in running processes **do not auto-update** | New Pods receive new values; rollout triggered by Pod template change |
| **ConfigMap/Secret volume** standard mount | Kubelet may update volume files **after a delay**; app must reload | New Pods mount new object; old Pods keep old reference |
| Single-key mount via **`subPath`** | Does not receive automatic updates via standard volume refresh | Recreated Pods receive updated file |
| App reads once and caches | File on disk may change while app ignores it | Requires reload logic or app restart |
| Config external to Pod via API/client | Depends on external system | Not guaranteed by Kustomize without Pod template changes |

Therefore, seeing a new ConfigMap object **is not enough** to prove all Pods received the configuration. Inspect Deployment `spec.template`, generation/rollout status, ReplicaSets, old vs. new Pods, readiness, and application checks.

### Visualizing Change and Rollout

```mermaid
sequenceDiagram
    participant Dev as Git / Operator
    participant Build as Kustomize
    participant API as kube-apiserver
    participant Dep as Deployment controller
    participant Pods as New Pods
    Dev->>Build: Edit config input
    Build-->>Dev: ConfigMap-H2 + Deployment ref H2
    Dev->>API: Apply rendered manifest
    API-->>Dep: Pod template changed
    Dep->>Pods: Create new ReplicaSet / Pods
    Pods->>API: Resolve configMapRef H2
    Pods-->>Dev: Ready once probes and workload pass
```

During rollout, if ConfigMap H2 does not yet exist or was blocked by admission/RBAC/policy, new Pods can report `CreateContainerConfigError` with Events stating the ConfigMap/Secret was not found. **Apply order and actual object existence** must be verified, not just rendered names.

## 7. `secretGenerator`: Same Reference Rules, Different Security Risks

Kustomize supports generating Secrets via `secretGenerator`:

```yaml
# kustomization.yaml snippet: illustrates structure only, no real secrets.
secretGenerator:
  - name: api-credentials
    files:
      - credentials.txt
```

By default, Kustomize appends a suffix to generated Secret names and updates supported references such as `envFrom.secretRef.name`, `env.valueFrom.secretKeyRef.name`, or `volumes[].secret.secretName`.

**However, `secretGenerator` does not encrypt input secrets.** If `credentials.txt` is committed to Git in plaintext, its contents are exposed in source control. Rendered Kubernetes Secret YAML also holds `data` in **base64**, which is not secure encryption. Beyond Git, secrets risk exposure via terminals, CI artifacts/logs, build caches, or tickets.

Essential practices:

1. Store real secrets in a controlled store (secret manager, KMS, encrypted Git workflows like SOPS, or another org-approved mechanism).
2. Restrict who/what can read, decrypt, or render Secrets; only authorized build agents should have access.
3. Never run `kubectl kustomize` with real Secrets and dump full output into logs or chat.
4. Pin the source and version/identity of deployed secrets; track rotation.
5. Separate **access-permission changes** from **secret-value rotation** and verify the app reloads or restarts appropriately.
6. Never assume the app adopted a new credential simply because the Secret object changed; check env vars, volume mounts, controllers, and existing sessions/tokens.

If Secrets are created by **External Secrets Operator** or a similar controller, Kustomize may not generate the final Secret object directly. In that setup, naming, hashing, and rollouts depend on the secret source and controller; design a dedicated sync/rollout workflow instead of expecting Kustomize suffixes to apply automatically.

## 8. `generatorOptions`, Hash Suffixes, and Trade-Offs

Generators normally append a hash suffix so names change whenever inputs change. This can be disabled in Kustomize:

```yaml
generatorOptions:
  disableNameSuffixHash: true
```

This is a `kustomization.yaml`-level option affecting generated ConfigMap/Secret names within that build scope; check actual impact if multiple generators exist. With hashing disabled, `api-settings` remains a stable name and editing `data` updates the **same-named** object rather than creating a new name.

| Criterion | **With Hash Suffix (Default)** | **Hash Suffix Disabled** |
|---|---|---|
| ConfigMap/Secret name | Usually changes when generator inputs change | Remains stable |
| Reference in Pod template | Updates to new name when recognized by transformer | Reference name stays unchanged on data-only edits |
| Triggers Deployment rollout | Usually yes, because Pod template reference changes | Not automatically on ConfigMap/Secret data-only changes |
| Rollback to prior config | Can reuse old object if retained and referenced | Must restore data or use separate versioning/checksums |
| Object lifecycle | Can accumulate multiple versions requiring cleanup | Fewer concurrent versions |
| Out-of-build references | Needs name propagation or separate lookup layer | Easier to keep stable references |
| Best suited for | Configs requiring **rollout on content change** | Configs needing fixed names, reload-capable apps, or external rollout triggers |

**Do not flip hashing on/off arbitrarily in the same change:** switching from `api-settings-<hash>` to `api-settings` is a **resource rename**. Check all references, old objects, permissions, and cleanup. Treat this as a migration, not a harmless formatting toggle.

### "Immutable by Name" Differs from `immutable: true`

A hash-suffixed ConfigMap acts **like a configuration version** because its name ties to rendered data. Yet if someone edits the live object directly in the cluster, the suffix does not cryptographically protect or enforce immutability.

Kubernetes also supports `immutable: true` on ConfigMaps/Secrets under supported API versions. Once set, data cannot be modified in place; updating requires creating a new object and switching references. Both mechanisms complement each other but **are not identical**. With immutable objects, plan cleanup carefully so active older Pods never reference a deleted object.

## 9. Overlays and `behavior: merge/replace`

An application can share a base while differing across `dev`, `staging`, and `prod`. Never copy entire Deployments into each folder merely to change one variable.

Example layout:

```text
app/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── app.env
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
```

If the base defines `configMapGenerator` named `api-settings` as in Section 4, the prod overlay can add or override specific keys:

```yaml
# app/overlays/prod/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
configMapGenerator:
  - name: api-settings
    behavior: merge
    literals:
      - APP_MODE=production
```

When the base already defines a generator with the same identity and `behavior: merge` is used properly, `APP_MODE` is overridden in the final config while other keys from the base are preserved. `behavior: replace` replaces the entire generated ConfigMap definition with the new data, which can **drop old keys** the app still needs. Never define two generators with the same identity lacking `behavior` and expect Kustomize to guess precedence; the build can fail with a duplicate ID error.

Inspect both builds:

```bash
kubectl kustomize ./app/base
kubectl kustomize ./app/overlays/prod
```

Compare:

- Final ConfigMap data, especially overridden or omitted keys.
- Hashed names and references inside the Deployment.
- Namespace, `namePrefix`, `nameSuffix`, labels, selectors, and annotations applied by transformers.
- Config source order and loaded files/envs; ensure zero reliance on timestamps or randomness during rendering.

**An overlay may change namespace or prefix**, giving resources a different identity from the base. That is intentional when environments are isolated; however, accidentally applying an overlay to an existing production namespace can create **a duplicate set of objects** instead of updating existing ones.

## 10. Changing `namePrefix`, `nameSuffix`, or Namespace

Kustomize provides transformers such as `namePrefix`, `nameSuffix`, and `namespace` to separate environments or tenants. For example:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namePrefix: team-a-
namespace: team-a-demo
resources:
  - deployment.yaml
configMapGenerator:
  - name: api-settings
    literals:
      - APP_MODE=normal
```

`Deployment/api-demo` becomes `Deployment/team-a-api-demo` in namespace `team-a-demo`. The ConfigMap also receives the prefix/suffix during build and its references are rewritten. This is not cosmetic: **the old and new Deployments are two distinct objects** if applied to the same cluster.

### Commonly Missed Places During a Rename

| Resource / Dependency | Risk When Renaming or Changing Namespace |
|---|---|
| **Deployment / ReplicaSet** | Creates a new set of Pods; Service selectors might match both sets or neither |
| **Service** | DNS `<name>.<namespace>.svc` changes; Ingress and clients may still call the old name |
| **Ingress / Gateway** | Backend Service references must change; not every CRD field is updated by Kustomize |
| **HPA** | `scaleTargetRef` points to the old Deployment; autoscaling stops affecting the new workload |
| **PDB** | Label-based selectors; if labels change simultaneously, disruption protection scope shifts |
| **RoleBinding / ServiceAccount** | Different namespace or name breaks subject/principal bindings |
| **NetworkPolicy** | Changed namespace/pod selectors can unintentionally open or block traffic |
| **PVC / StatefulSet** | StatefulSet names govern Pod ordinals and PVCs; renaming can create fresh volumes or orphan existing data |
| **OwnerReference** | Links via UID; a newly created object with the same name does not automatically own old child objects |
| **GitOps inventory/pruning** | Old resources may be deleted once absent from desired manifests, even if still referenced |

Certain fields like `Deployment.spec.selector` are **immutable** after creation. If you intend to change selectors or identity, do not attempt to hack/patch immutable fields to "keep the same Deployment." Design a proper migration: create the new resources, test traffic flows, update dependencies, and retire old resources against defined criteria.

### Never Rename a StatefulSet/PVC to Work Around a Config Error

StatefulSets create Pods and PersistentVolumeClaims tied to the StatefulSet's name and ordinal. Simply changing `namePrefix` gives the StatefulSet a new name with no guarantee old PVC data moves over. Inspect volume binding, storage topology, reclaim policy, access permissions, and backup/restore plans. **Never delete PVCs/PVs to clean up old names** before data is safely protected.

## 11. Helm: Stable ConfigMap Names Still Require Pod Rollout Awareness

Kustomize is not the only rendering tool. Helm templates often use a release-stable ConfigMap name while contents vary via `values.yaml`. If a Deployment references a stable name without changing the Pod template, Pods consuming environment variables **will not roll out**.

A common pattern adds a checksum of the config template into **Pod template annotations**:

```yaml
# Excerpt inside a Helm chart's templates/deployment.yaml.
spec:
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
    spec:
      containers:
        - name: api
          image: example.invalid/api:1.0
```

This is a **Helm template snippet**, not raw YAML you can pass directly to `kubectl apply`. When rendered `configmap.yaml` content changes, the checksum changes, modifying `spec.template.metadata.annotations` and triggering a Deployment rollout. For **library charts**, including helpers/templates may differ from the `$.Template.BasePath` pattern.

Notes:

- The annotation must live under **`spec.template.metadata.annotations`**, not merely `Deployment.metadata.annotations`. Updating Deployment-level metadata alone does not change the Pod template.
- The checksum must cover every config source requiring an app restart, not just a single partial file.
- If a ConfigMap is created/updated by a controller outside Helm, the chart's rendered checksum **will not reflect** actual runtime values.
- Helm upgrades and Kubernetes rollouts are related but distinct lifecycles; inspect rendered manifests, `helm diff` if the plugin is installed, and Deployment rollout/status.
- Never place plaintext Secret values into metadata annotations. Hashing does not hide low-entropy secrets securely; it can leak change correlations, and rendered artifacts/CI logs still require protection.

Do not conflate **Kustomize hash suffixes** and **Helm checksum annotations** into a single mechanism. Both cause Pod template changes when configs change, yet object naming, cleanup, and rollback behave differently.

## 12. Why `kubectl rollout restart` Alone Is Not a Configuration Strategy

`kubectl rollout restart deployment/api-demo -n demo` forces new Pods by updating a Pod template annotation. It is useful when ConfigMaps/Secrets keep fixed names, but has three limitations:

1. It **does not** restore source-of-truth traceability: if config was edited manually without a Git record, it is unclear which version new Pods received.
2. It **does not** fix broken references: if Pods point to a deleted ConfigMap or wrong namespace, restarting still fails.
3. If GitOps or Helm manages the Deployment, manual annotations may be reconciled away or overwritten depending on ownership settings, creating drift.

A sound operational workflow ensures rendered manifests **explicitly reflect the config Pods must run**, making CI/GitOps rollouts predictable and recoverable. When a manual restart is necessary during an incident, log the timestamp, reason, actual config version, and plan for bringing changes back to Git.

## 13. Safe Application: Build → Diff → Apply → Verify

### Step 1 — Verify Context and Inputs

```bash
kubectl config current-context
kubectl version --client

# Build locally before talking to the API Server.
kubectl kustomize ./demo-config
```

In your cluster environment, the Kustomize version embedded in `kubectl` may differ from the standalone Kustomize CLI. Pin tool versions in pipelines for deterministic builds; avoid local renders diverging from CI renders.

### Step 2 — Preview Changes Before Applying

```bash
# Namespace demo must exist, and your account must have appropriate permissions.
kubectl diff -k ./demo-config
```

`kubectl diff` typically returns **exit code 0 if unchanged, 1 if differences exist**, and >1 on errors; CI scripts must not treat every non-zero exit code as a deployment failure blindly. `diff` sends requests to the API Server and exercises applicable admission logic, so do not treat it as purely "offline." Mask and restrict any output containing Secrets.

Inspect the diff to answer:

- What is the new ConfigMap hash, and did the Deployment reference update accordingly?
- Did Deployment **`metadata.name`** remain stable, or did it change unintentionally via prefix/namespace?
- Do selectors, labels, Services, and HPAs still target the intended workload?
- Are any PVCs, CRDs, ServiceAccounts, or Secrets created/deleted unexpectedly?
- Do rollout strategy, PDBs, capacity/scheduling, and readiness allow a safe rollout?

### Step 3 — Apply in an Authorized Lab Environment

```bash
kubectl apply -k ./demo-config

kubectl -n demo get configmaps
kubectl -n demo get deployment api-demo -o yaml
kubectl -n demo rollout status deployment/api-demo --timeout=180s
kubectl -n demo get replicasets,pods -l app=api-demo -o wide
```

In this lab, namespace `demo` must be created beforehand; `namespace: demo` in Kustomization **does not create namespaces automatically**. `rollout status` verifies controller rollout criteria only—it does not replace testing the actual app, data, and Service routing.

### Step 4 — Verify Which Reference Pods Actually Use

```bash
kubectl -n demo get deployment api-demo \
  -o jsonpath='{.spec.template.spec.containers[0].envFrom[0].configMapRef.name}{"\n"}'

kubectl -n demo get pods -l app=api-demo -o wide
kubectl -n demo describe deployment api-demo
```

If there are multiple containers, `envFrom` entries, or other config sources, the JSONPath above checks only the **first element**. Inspect full YAML when needed. For Secrets, never print values to logs just to verify Pods loaded them: verify references, rollout, and health instead.

### Step 5 — Verify Application Impact

Observe Pod Ready states, old/new ReplicaSets, non-secret logs, Service endpoints, and HTTP error rates/latency or test transactions. With multiple replicas, confirm new Pods actually replaced old ones per strategy; do not stop verifying just because a new ReplicaSet was created before becoming Ready.

## 14. Cleaning Up Hash-Generated ConfigMaps/Secrets: The Overlooked Problem

After several iterations, a cluster may hold multiple ConfigMaps:

```text
api-settings-H1     # Used by Pods of an older ReplicaSet
api-settings-H2     # Previously stable version, possibly needed for rollback
api-settings-H3     # Newly rolling out version
```

**`kubectl apply -k` does not automatically delete old generated ConfigMaps/Secrets merely because their names disappeared from the latest output.** Exact behavior depends on tooling and workflow: plain `kubectl apply`, client-side/server-side apply, ApplySet, Argo CD, Flux, or GitOps controllers each have distinct inventory/prune semantics.

Deleting H1/H2 too early causes problems:

- Running old Pods with env vars may not fail immediately, yet upon restart/recreation they may fail to resolve the missing old ConfigMap.
- Pods mounting ConfigMap/Secret volumes can fail if kubelet needs to re-establish mounts; never assume a resource is unused just because a new ReplicaSet exists.
- `kubectl rollout undo` or Helm/GitOps rollbacks can revert the Pod template to H1/H2 names **that no longer exist**.
- External controllers, CRDs, or out-of-cluster processes may still reference the old object.

### Controlled Cleanup Workflow

1. Identify the **owner** of generated objects and their lifecycle system (GitOps inventory, release, CI job). Do not rely on matching names alone.
2. Inspect remaining ReplicaSets/Pods and actual references to old ConfigMaps/Secrets.
3. Confirm the new rollout is stable, SLOs are met, and the **rollback window** has elapsed—or that rollback can recreate the old object.
4. Select only objects carrying trusted management labels/conventions that are unshared and have zero dependent Pods/controllers.
5. Review the candidate list and approve before deleting; maintain environment-appropriate retention.
6. After cleanup, monitor Pod restarts, `CreateContainerConfigError`, `not found` Events, backups, and recoverability.

**Never run indiscriminate commands** like `kubectl delete configmaps --all`, delete by guessed prefixes, or enable namespace-wide pruning without proven inventory/ownership. For Secrets, one wrong deletion can wipe out credentials needed for workloads to restart.

### GitOps Pruning Is an Operational Decision

Some GitOps controllers automatically delete objects absent from desired manifests when `prune` is enabled; others retain them. When a hash suffix changes, the old object becomes a prune candidate and must be weighed against rollout and rollback retention.

Designs may include:

- Syncing the new ConfigMap and updated Deployment reference **before** deleting the old version.
- Configuring dependencies, sync waves, or health gates depending on tooling so pruning never precedes workload stability.
- Retaining older config versions per policy or guaranteeing exact reconstruction from pinned artifacts/Git.
- Preventing multiple controllers from managing or deleting the same generated object.

No single prune configuration suits every organization; check the exact version and semantics of your GitOps controller.

## 15. Managing Reproducible Builds

In a GitOps workflow, **declarative sources** drive desired state. Kustomize render output must be stable enough to reveal intentional changes instead of triggering spurious rollouts.

Causes of unintended build changes:

| Unstable Source | Consequence | Mitigation |
|---|---|---|
| Files/envs generated from current timestamps or random tokens | Hash changes on every render, causing constant rollouts | Avoid non-deterministic data in generators unless rotating intentionally |
| Config inputs with differing paths/formatting in CI vs. local | Output differs, hard to reproduce | Pin scripts, standardize inputs, encoding, and line endings |
| Different Kustomize/Helm versions | Transformer/schema/Helm template behavior may shift | Pin tool versions and test outputs |
| Secrets decrypted with varying values across environments | Same commit yields different Secrets | Track secret source versions and keys; avoid plaintext logging |
| Overlays with conflicting `namePrefix`, namespaces, or patches | Accidental renames or mismatched references | Build/diff all overlays before merging |
| Config edited with `kubectl edit` outside Git | Drift and difficult rollbacks | Reconcile intentional changes back into source-of-truth |
| Multiple pipelines applying the same object | Ownership conflicts, oscillation, or accidental pruning | Establish a single owner, emergency procedures, and field management |

Do not rely solely on "pinning an image tag" when exact recovery is required: tags can be overwritten in some registries. Record image digests, chart versions, Git commits, config source versions, and key/secret metadata per organizational standards.

## 16. Server-Side Apply, Field Managers, and Drift

Kubernetes Server-Side Apply (SSA) tracks **field ownership** through `managedFields`. If GitOps manages a Deployment field while an operator edits the same field directly, the next apply may overwrite it or fail with a conflict depending on apply settings/managers.

Example:

- Pipeline A manages `spec.template.spec.containers[0].envFrom` via Kustomize.
- An operator manually edits the ref to point to another ConfigMap.
- The next apply either resets the ref to the rendered value or raises a conflict depending on method/field manager.

Permission to edit cluster objects is not authority to **bypass source-of-truth**. During incidents, document the impact of manual edits and how Git will be reconciled, preventing two controllers from continuously "fighting" over the same field.

**Key distinctions:**

- `metadata.resourceVersion` is an API concurrency token, not an indicator of which Git commit rendered the ConfigMap.
- `metadata.generation` tracks the desired state observed by controllers, not proof that the app actually consumes a given variable.
- `managedFields` records per-field ownership on an object, not a historical version store for config rollbacks.
- Hash suffixes reflect generator inputs, not a replacement for audit/change logs and backups.

## 17. When Should You Use Fixed-Name ConfigMaps/Secrets?

Hash suffixes are especially useful when Pods must be **recreated** to pick up config changes. However, fixed names are sometimes better:

1. An operator or external system supports only **fixed references** without name transformers.
2. The application actively **watches files/configs** and reloads dynamically without restarting, backed by explicit testing.
3. A secret management system creates objects under stable names, paired with a controller/operator handling rollouts.
4. You need to limit accumulation of generated objects, accepting the trade-off of managing version history/rollbacks separately.
5. Resources require stable identities for client DNS or integration contracts, such as Service names or stateful workloads.

In those cases, use an **alternative change-detection mechanism**: Pod template checksum annotations, an approved reloader controller, or an active watching controller triggering rollouts. Measure when Pods/apps actually receive the new config rather than checking API objects alone.

Do not decide based solely on the count of generated ConfigMaps. **Which configs must be version-immutable, which can reload in place, and acceptable downtime boundaries** should drive the design.

## 18. Diagnosing Common Errors

| Symptom | Possible Cause | How to Inspect |
|---|---|---|
| New hashed ConfigMap exists, Pods still use old values | Pod template/ref unchanged, rollout incomplete, or app caching | Check render output, Deployment template, ReplicaSet, Pod Ready, app reload |
| Deployment rolls out, Pods stuck in `CreateContainerConfigError` | Referenced ConfigMap/Secret missing, wrong namespace, or missing key | `kubectl describe pod`, Events, render output, live objects |
| Kustomize build reports duplicate resource ID | Same-named generator lacking `behavior: merge/replace`, or duplicate resources | Inspect bases/overlays, names, scopes, generators |
| Hash changes on every CI run though Git is unchanged | Non-deterministic render inputs, rotating secrets, differing tool versions | Compare input bytes, tool versions, and build artifacts |
| Pod ConfigMap ref updated, yet CRD ref stayed stale | Custom field lacks name reference/replacement | Inspect output; add version-appropriate transformer/`replacements` |
| Disabled `disableNameSuffixHash`, app ignores new values | Fixed name leaves Pod template unchanged; env vars immutable in running Pods | Use template checksums or controlled rollout/restart |
| Volume config changed in API, file inside Pod unchanged | Kubelet sync delay, app cache, or `subPath` blocking auto-update | Check mount type, config generation, reload mechanism |
| HPA or Ingress points to old resource after rename | Reference or custom field not updated | Inspect `scaleTargetRef`, backend refs, rendered manifests |
| After prune, rollback fails due to missing ConfigMap | Old config version was cleaned up | Check retention; recreate from pinned artifacts before rollback |
| ConfigMap exists, yet Pod in another namespace cannot use it | ConfigMap/Secret refs in Pods are namespace-scoped | Check Pod and ConfigMap namespaces; do not assume identical names share scope |
| Secret leaked in pipeline logs | Plaintext/base64 rendered to stdout or artifacts | Restrict permissions, encrypt sources, mask logs, follow secret-exposure IR |
| Apply succeeds, yet Service loses endpoints | Selector/label/prefix change misaligned Service and Pods | Check Service selector, Pod labels, EndpointSlices, readiness |
| Resource deleted unexpectedly after GitOps sync | Prune ownership/inventory mismatch or changed ID in overlay | Review diff/prune plan, GitOps logs, namespace, and owner |

### Distinguishing Kubernetes Causes from Application Causes

When Pods have the right environment variables yet the app behaves per old config, the issue is likely **application caching**. When a new hashed ConfigMap rendered cleanly yet `kubectl apply` failed, look at **RBAC/admission/validation**. When new Pods are `Pending`, inspect **scheduling/requests/affinity/PVCs** rather than blindly changing generators.

## 19. Lab: Proving Configuration Changes Drive Rollouts

Perform this lab strictly in a **dedicated learning namespace/cluster**, never altering production workloads. Begin by creating `demo-config/kustomization.yaml`, `deployment.yaml`, and `app.env` as shown in Section 4, and verify read/write permissions in the `demo` namespace.

### Phase A — Initial Build

```bash
kubectl config current-context
kubectl kustomize ./demo-config

# Execute only after lab cluster/namespace and permissions are ready.
kubectl apply -k ./demo-config
kubectl -n demo rollout status deployment/api-demo --timeout=180s
kubectl -n demo get configmaps
```

Record:

- The generated ConfigMap name with its suffix and `REQUEST_TIMEOUT_SECONDS` data.
- Rendered Deployment name: is it still `api-demo`, or prefixed?
- `envFrom.configMapRef.name` inside `spec.template`.
- Deployment Ready Pod count and ReplicaSet.

### Phase B — Change One Value

Edit `app.env` from `REQUEST_TIMEOUT_SECONDS=5` to `REQUEST_TIMEOUT_SECONDS=8`. Then run:

```bash
kubectl kustomize ./demo-config
kubectl diff -k ./demo-config

# After reviewing and accepting the diff in the lab:
kubectl apply -k ./demo-config
kubectl -n demo rollout status deployment/api-demo --timeout=180s
kubectl -n demo get replicasets,pods -l app=api-demo -o wide
```

Observe the new ConfigMap name and updated reference in the Deployment, the ReplicaSet transition, and new Pods becoming Ready. This demonstrates **ref → Pod template → rollout**. Do not cite env var values to claim Nginx changed behavior; it ignores these two lab variables operationally.

### Phase C — Evaluating the Cleanup Question

List related ConfigMaps, inspect older ReplicaSets/Pods, and evaluate whether any still reference the older ConfigMap version. **You do not need to delete the old object** to finish the lab; write a short proposal specifying how many versions to retain for rollback and cleanup preconditions.

### Phase D — Testing Suffix Removal in an Isolated Environment

Back up your lab state and add `generatorOptions.disableNameSuffixHash: true` to `kustomization.yaml` in a separate lab copy. Build to compare:

- Does the ConfigMap switch to the fixed name `api-settings`?
- Does `envFrom.configMapRef.name` in the Deployment rename once due to the mechanism change?
- Do subsequent edits to **data** still alter the Pod template?

Without another checksum or template annotation, subsequent data edits generally **do not** trigger rollouts. Recognize this before choosing stable names for production.

### Phase E — Lab Cleanup

Delete only resources created for your **personal lab** once verified nobody else shares the namespace. If the namespace was dedicated and holds nothing else, remove it per lab policy; if shared, delete only objects/manifests you own. For old hashed ConfigMaps, inspect exact object names before cleanup; never use `--all` out of habit.

## 20. Runbook When a Manifest Change Causes Disruption

Suppose after merging a prod overlay, all `api-demo` Pods begin restarting or showing `CreateContainerConfigError`. Suggested procedure:

### Step 1 — Assess Impact

Check user error rates/latency, Service/EndpointSlices, Available replicas, and Pod Events. Pinpoint incident start time, Git commit/Helm release, and the new configuration version. If old Pods are still serving traffic, avoid deleting old Pods or ConfigMaps unnecessarily.

```bash
kubectl -n demo get deployment api-demo
kubectl -n demo get replicasets,pods -l app=api-demo -o wide
kubectl -n demo describe deployment api-demo
kubectl -n demo get events --sort-by=.lastTimestamp
```

### Step 2 — Compare Desired vs. Actual

- Render the **exact commit and overlay** applied. Compare ConfigMap/Secret names and references in the Pod template.
- Check whether the newly hashed object exists in the **same namespace**.
- If keys are missing, inspect generator inputs, `behavior: merge/replace`, `envFrom`, `configMapKeyRef`, and validation.
- If Deployment/Service names changed, inspect `namePrefix`, `nameSuffix`, `namespace`, selectors, Ingress/HPA, and prune history.
- If the app runs yet ignores config, check env vars vs. volumes, `subPath`, reload logic, and readiness.

### Step 3 — Choose the Smallest Safe Fix

- If rendering had an error, **fix the generator/overlay** and redeploy through the same GitOps mechanism; do not manually patch scores of generated objects.
- If an old ConfigMap was pruned yet rollback needs it, re-render from the **pinned source revision** in an authorized environment to restore the ConfigMap before rolling back the workload.
- If rollout stalls on capacity/scheduling, address Nodes/requests/PDBs/topology properly; never delete a ConfigMap just because Pods are Pending.
- If a Secret leaked, invoke security/rotation incident procedures; never merely scrub logs or change the hash suffix.
- If an external controller requires a stable name, design transformers/`replacements` or a mapping layer instead of assuming hashed names propagate automatically.

### Step 4 — Verify

1. `kubectl kustomize` and diff match intent with no unintended renames.
2. Referenced ConfigMaps/Secrets exist and hold valid keys.
3. Deployment rollout stabilizes; new Pods are Ready with no `CreateContainerConfigError`.
4. Service has healthy endpoints and business requests/SLOs recover.
5. No older resources were pruned prematurely; rollback paths remain intact.
6. Git commit/source-of-truth, live state, and incident records agree.

## 21. Pre-Merge PR Checklist for Manifest Management

- [ ] **Context and scope:** target cluster, namespace, and overlay are explicitly known.
- [ ] **Configuration source:** inputs are versioned, reviewed, and free of plaintext secrets in Git/logs.
- [ ] **Deterministic build:** tool versions are controlled; identical inputs yield identical outputs across runs.
- [ ] **Object identity:** resources keeping names versus being renamed/namespace-moved are listed.
- [ ] **Reference integrity:** `configMapRef`, `secretRef`, volumes, HPA, Ingress, CRDs, and external refs are cross-checked.
- [ ] **Rollout semantics:** env var vs. file? Does Pod template change? Can the app reload?
- [ ] **Availability:** Deployment strategy, PDB, capacity, and readiness support Pod replacement within SLO.
- [ ] **Storage:** changes do not accidentally rename StatefulSets/PVCs or break storage topology.
- [ ] **Security:** RBAC, Secret encryption/rotation, rendered output, and CI artifacts are controlled.
- [ ] **Pruning and rollback:** old generated resources have retention and are not deleted while old Pods depend on them.
- [ ] **GitOps ownership:** controller responsible for apply/prune is known; no drift wars with manual edits.
- [ ] **Validation:** build, diff, dry-run where appropriate, staging tests, and post-rollout metrics completed.
- [ ] **Recovery:** previous commit/artifact is identified along with required ConfigMaps/Secrets and abort criteria.

This checklist does not replace automated admission/CI guardrails, yet it turns a seemingly minor `app.env` edit into a predictable, recoverable rollout.

## 22. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Updating a ConfigMap automatically gives Pods new env vars." | Environment variables do not refresh inside running processes; new Pods are generally needed. |
| "The hashed name is the ConfigMap's UID/resourceVersion." | The hash suffix is part of the generator-rendered name; UID/resourceVersion are separate Kubernetes metadata. |
| "Kustomize automatically replaces every resource name string in all manifests." | Transformers only update supported reference paths; custom fields need explicit handling. |
| "Changing `metadata.name` is just changing a display label." | It usually creates a new object and leaves the old one to be managed separately. |
| "Disabling hashing does not affect rollouts." | When ref names stay fixed, editing ConfigMap data alone leaves Pod templates unchanged. |
| "`immutable: true` is the same as using hash suffixes." | One is API-enforced immutability; the other is a rendered naming convention. |
| "`kubectl apply -k` always cleans up old hashed objects." | Cleanup depends on inventory/prune/tooling; plain apply generally leaves old versions intact. |
| "Pruning as soon as the new ConfigMap is created is safe." | Older Pods/ReplicaSets or rollback paths may still depend on the old version. |
| "`helm upgrade` always restarts Pods when values change." | The Pod template must actually change; a fixed ConfigMap name with changed data may not roll out Pods. |
| "`kubectl rollout restart` is a configuration source of truth." | Manual restarts do not replace Git/manifests and configuration history. |
| "Base64 in Secrets means encryption." | Base64 is encoding, not cryptographic security. |
| "Overlays only override one variable, so they cannot alter resource identity." | Prefixes, suffixes, namespaces, or patches can alter identities and selectors alike. |
| "Pod Ready proves the app loaded the right config." | Readiness reflects probe results; verify actual configuration and business behavior. |

## 23. Self-Check Questions

**1.** Kustomize generates `ConfigMap/api-settings-H1`. After editing `app.env`, output has `ConfigMap/api-settings-H2` and the Deployment references H2. Which object keeps its identity?  
**Answer:** The Deployment remains the same object if its name/namespace/kind did not change. ConfigMap H2 is a new object; updating the Pod template triggers the Deployment to create new ReplicaSets/Pods.

**2.** An operator updates `ConfigMap/api-settings` in place with the same name, yet Pods using `envFrom` keep old values. Is this definitely a Kustomize bug?  
**Answer:** No. Environment variables in running Pods never auto-refresh; a restart/rollout or an app designed to fetch dynamic configs differently is required.

**3.** When is `disableNameSuffixHash: true` appropriate?  
**Answer:** When a stable name is needed alongside another reload/rollout mechanism, or when external references cannot handle renaming. You must accept trade-offs around rollouts, rollbacks, and history.

**4.** CRD `Widget` has field `spec.configMapName: api-settings`. Why might Kustomize not rewrite it to the hashed name?  
**Answer:** It is a custom field not guaranteed to be known by the built-in name reference transformer. Render to verify, and use `replacements`/NameReference config or a stable-ref design.

**5.** An app mounts a ConfigMap using `subPath`. Values in the same-named ConfigMap change; should you expect the file inside the Pod to auto-update?  
**Answer:** No. `subPath` mounts do not receive automatic volume updates from ConfigMap changes; a Pod recreation/reload strategy is required.

**6.** Why is deleting all old suffixed ConfigMaps immediately after apply risky?  
**Answer:** Older Pods and rollback paths may still need them; other controllers might also reference them. Check ownership, dependencies, and retention first.

**7.** A Helm chart uses a fixed ConfigMap name. Does adding `checksum/config` to `Deployment.metadata.annotations` guarantee Pods roll out?  
**Answer:** No. The annotation must be placed under `spec.template.metadata.annotations` to alter the Pod template and trigger a Deployment rollout.

**8.** After changing `namePrefix`, Ingress loses its backend and HPA stops scaling. How do you investigate?  
**Answer:** Compare rendered manifests against actual identities, Service/Ingress backends, HPA `scaleTargetRef`, and Deployment/Pod labels and selectors to find un-updated references.

**9.** Why can `managedFields` not replace Git history when restoring an earlier configuration?  
**Answer:** It tracks per-field manager ownership on live Kubernetes objects, not full historical contents of past renders or source revisions.

**10.** During Secret rotation, the pipeline logged the full rendered YAML. Is generating a new Secret name enough to resolve the incident?  
**Answer:** No. Investigate the exposure, restrict access, revoke/rotate compromised credentials per policy, secure logs/artifacts, and fix the build pipeline.

## 24. Operational Takeaways

- **Source → render → object → Pod → application** is the chain that must be verified. Success at one step does not prove downstream steps received the right configuration.
- **Kustomize generators** build ConfigMaps/Secrets from declarative inputs; hash suffixes can rotate object names and propagate to recognized references in the same build.
- **Object names are part of identity.** Renaming or changing namespaces generally creates distinct objects; UID, `resourceVersion`, and `generation` serve specific purposes and never replace Git history.
- **Rollouts require an explicit trigger:** a changed hash ref, a Pod-template checksum change, or a designed reload mechanism. Editing a same-named ConfigMap does not update env vars automatically.
- **Pruning is a design decision**, not unconditional garbage collection. Retain older versions long enough to keep existing Pods and rollback paths safe.
- **Secrets require protection at every layer:** source, render, API, logs, artifacts, read permissions, rotation, and application consumption.
- **Durable configs must be reproducible and observable:** build/diff before applying, verify identities/refs, readiness, Services, and SLOs before closing any change.

### Official References

- [Kubernetes — Declarative Management of Kubernetes Objects Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — Organizing Cluster Access Using kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Helm — Chart Development Tips and Tricks](https://helm.sh/docs/howto/charts_tips_and_tricks/)
