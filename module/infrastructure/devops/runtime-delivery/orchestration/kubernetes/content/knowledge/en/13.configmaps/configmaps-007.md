# Immutable ConfigMaps and Managing Configuration Versions

A Kubernetes application typically receives configuration from a `ConfigMap` instead of baking all values into the container image. This approach is convenient, yet raises an operational problem: **if a ConfigMap changes while multiple Pods are running, are they actually using the same configuration version?** Environment variables do not auto-update, volume contents sync via a separate mechanism, and some applications only read files at startup. Editing the same-named ConfigMap in place can leave replicas running with inconsistent state.

Kubernetes supports **immutable ConfigMaps** via the `immutable: true` field. Once immutability is enabled, the object's data cannot be edited directly. Combined with **naming ConfigMaps by version or content hash**, you can release new configuration by **creating a new object**, updating the reference in the Pod template, and rolling out the Deployment in a traceable, rollbackable way.

In the **ConfigMap** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this knowledge connects to Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, monitoring, and troubleshooting workloads under the principles of **desired state, reproducible deployments, and safe operations**.

After this lesson, you will be able to:

- Understand **which fields** `immutable: true` protects, what can still be modified, and the limits of immutability.
- Distinguish **mutable** ConfigMaps from **immutable** ConfigMaps, as well as the differences between configuration via `env`, `envFrom`, and volumes.
- Build a workflow: **create new version → update Pod template reference → roll out → verify → roll back → clean up old versions**.
- Use version- or hash-based names, understanding the role of Kustomize/GitOps and checksum annotations.
- Practice with two immutable ConfigMaps and one Deployment, observing errors when attempting to edit old data and performing controlled configuration updates.
- Troubleshoot cases where Pods still use stale config, mounts fail, rollbacks fail, or historical ConfigMaps were deleted.

## 1. Recap: How Does ConfigMap Store Application Configuration?

`ConfigMap` is a **namespaced** Kubernetes API object storing **non-secret** configuration key-value pairs. Two data fields are commonly used:

- `data`: maps key names to **UTF-8 string** values, suited for small parameters or text file contents.
- `binaryData`: maps key names to binary data represented in base64 in the API/manifest.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-settings
  namespace: payments-dev
data:
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
  application.yaml: |
    client:
      timeoutMillis: 2000
    features:
      receiptEmail: true
```

Keys are typically injected into containers via:

| Usage Form | Pod Configuration | Where Does Data Appear? |
| --- | --- | --- |
| Read one key as env var | `env[].valueFrom.configMapKeyRef` | Process environment |
| Read multiple keys as env vars | `envFrom[].configMapRef` | Environment, optional `prefix` |
| Mount keys as files | `volumes[].configMap` + `volumeMounts[]` | Files in a directory inside the container |
| Use ConfigMap as tool config parameter | Referenced via corresponding API | Depends on tool/controller |

The ConfigMap and any Pod referencing it via standard environment or volume mechanisms must be in the **same namespace**. ConfigMap does not encrypt or protect content with confidentiality: **never use it to store passwords, tokens, or private keys**. For sensitive data, use Secrets or an organization-approved secrets management solution, along with appropriate RBAC, encryption at rest, and audit policies.

A ConfigMap has a total data size limit of about **1 MiB**; it should not be used as a store for large files, build artifacts, or databases. If configuration is large or must be accessed independently of the Kubernetes API, consider object storage, volumes, or a dedicated configuration system.

## 2. What Does `immutable: true` Mean Exactly?

Kubernetes lets you set the **`immutable` field at the root level of a ConfigMap**, alongside `metadata` and `data`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-settings-v1
data:
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
immutable: true
```

If this field is omitted or set to `false`, the ConfigMap is **mutable** by default. When `immutable: true` is set:

1. **`data` and `binaryData` cannot be modified** once the object is saved as immutable.
2. **You cannot revert `immutable` from `true` back to `false`** on the same object.
3. Metadata changes such as certain labels or annotations may still be accepted by the API; **immutability does not lock every field of the object**.
4. To use different content, you must **create a new ConfigMap**; typically choose a **different versioned name** rather than deleting and recreating with the same name.

| Operation | With `immutable: true` ConfigMap | Notes |
| --- | --- | --- |
| Read via `kubectl get` | Allowed if permitted | Unchanged |
| Mount into Pod or use as env var | Allowed if resource/key exists | Namespace and ref must match |
| Change `data.LOG_LEVEL` from `info` to `debug` | **Rejected** | Cannot modify object payload |
| Add/remove keys in `data`/`binaryData` | **Rejected** | Also a payload modification |
| Set `immutable: false` again | **Rejected** | Cannot undo immutability |
| Add metadata annotation not touching data | May be allowed | Depends on RBAC/admission policy |
| Delete ConfigMap | Allowed if permissions and policy permit | Immutability does **not** prevent deletion |
| Create new ConfigMap named `payment-settings-v2` | Allowed if permitted | Recommended way to release new configuration |

### 2.1. Purpose and Benefits

- **Prevents accidental data edits:** mistakenly running `kubectl edit`/`patch` against a production config payload will be rejected by the API.
- **Increases determinism:** a versioned name can represent a fixed dataset, making it easy to reconcile manifests with deployed state.
- **Supports rollback:** keeping historical ConfigMaps allows older Pod templates to reference exact prior data when rolling back.
- **Reduces kubelet watch load:** for ConfigMaps marked immutable, kubelet does not need to maintain watches for data updates the way it does for mutable ConfigMaps; this can help when very large numbers of Pods reference the same source.

Operational gains depend on scale and usage. Never claim immutability always makes applications faster; it primarily provides an **unchanging data contract** and can reduce node-level watch overhead.

### 2.2. What Immutability Does NOT Guarantee

`immutable: true` does **not**:

- Automatically update Pods/Deployments when you create another ConfigMap.
- Prove configuration contents are **business-valid**, safe, or compatible with the image.
- Prevent authorized users from deleting the ConfigMap or creating new objects with arbitrary content.
- Prevent the application from writing state to a database or another volume.
- Encrypt data or replace RBAC/GitOps review.
- Force existing replicas to adopt new values while they still reference the old ConfigMap.

**Immutability is a property of a data object, not a complete release system.** It must be paired with name/version management, Pod templates, controllers, and rollout verification procedures.

## 3. Why Should You Not Delete and Recreate an Immutable ConfigMap with the Same Name?

At the API level, an authorized principal can **delete** an immutable ConfigMap and create **another object with the same name**. However, that is not a safe update strategy for existing Pods.

A ConfigMap mounted as a volume is not like a file on shared storage where all containers automatically reopen it after the object is recreated:

- Kubelet already aware of an immutable ConfigMap may **stop watching** it for changes.
- Running Pods may retain mounts tied to the deleted old object rather than immediately seeing data from the newly created same-named object.
- New Pods created during the window when the object does not exist will fail reference resolution.
- Containers using `env` already resolved their values at startup and do not auto-update even if the ConfigMap is recreated.

Therefore, even when same-name delete/recreate succeeds, **there is no guarantee all Pods synchronize config as expected**. Release a **new name** and recreate Pods via controller, keeping the old source until the transition completes.

```text
DO NOT: delete app-config-v1 → create app-config-v1 with new data

RECOMMENDED:
  app-config-v1 (immutable, kept intact)
       │
       └── Deployment template v1 ──> Pod v1

  create app-config-v2 (immutable)
       │
       └── Deployment template v2 ──> Pod v2

  verify Pod v2 Ready → only after rollback window consider cleaning v1
```

## 4. How Pods Receive Configuration: How Do Environment and Volume Differ?

ConfigMap immutability must be considered alongside **configuration update behavior inside containers**.

| Mechanism | When Mutable ConfigMap Changes Payload | With Immutable ConfigMap | When Switching to New Version Name |
| --- | --- | --- | --- |
| `env` from `configMapKeyRef` | Running container's environment **does not change** | Payload cannot be edited | Must edit Pod template/ref and create new container |
| `envFrom` from `configMapRef` | Loaded variables **do not auto-change** | Payload cannot be edited | Must edit ref in Pod template and create new Pod |
| Full-directory ConfigMap volume | File content **can be updated by kubelet after delay**; app must re-read | No data changes to sync | Swap ref to new ConfigMap, roll out Pods |
| Volume using `subPath` to one key | **Does not receive automatic updates** from mutable ConfigMap like directory mounts | No changes | Must create new Pod with appropriate ref/mount |

### 4.1. Environment Variables Are Locked at Startup

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: app-config-v1
        key: LOG_LEVEL
```

Suppose the container received `LOG_LEVEL=info`. While it is running, creating `app-config-v2` with `LOG_LEVEL=debug` **does not turn env in the running process into debug**. You must update the name in the template and execute a rollout or create new Pods.

### 4.2. Volumes Refresh, Yet Applications Must Cooperate

```yaml
volumes:
  - name: config-files
    configMap:
      name: app-config-v1
containers:
  - name: app
    image: registry.example.com/team/app:1.0.0
    volumeMounts:
      - name: config-files
        mountPath: /etc/myapp
        readOnly: true
```

This YAML snippet shows **a partial Pod spec**; the image address is illustrative. With a mutable ConfigMap mounted via a standard volume, kubelet syncs updates via watch/cache/poll and sync periods, introducing latency. **The application does not auto-reload** merely because the file changed: if it reads config only once at startup, values in memory remain stale.

For immutable ConfigMaps, payload edits are forbidden; hence there are no in-place changes for kubelet to sync. You must switch to a new object and new Pods when releasing a new version.

## 5. Two Naming Strategies for Configuration Versions

### 5.1. Human-Managed Versioned Names

Example:

```text
checkout-config-v001
checkout-config-v002
checkout-config-v003
```

Or named with an explicit release identifier:

```text
checkout-config-release-20261129
```

Advantages: easy to read in logs, commands, and runbooks. Drawback: the name **does not prove** the payload changed—operators may forget to increment the number or accidentally create `v002` with bad data. With immutable ConfigMaps, a bad release must be fixed with a new object like `v003`, never by editing `v002`'s payload.

Attach traceability metadata without exposing secrets:

```yaml
metadata:
  name: checkout-config-v002
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    config.example.com/version: "v002"
  annotations:
    config.example.com/source-commit: "examplecommit123"
```

`examplecommit123` is an illustrative value; real pipelines populate a valid commit or release ID. Metadata like `source-commit` aids traceability and **does not replace** config content validation.

### 5.2. Content-Hashed Names

A build system can name objects from a deterministic hash of configuration contents:

```text
checkout-config-6f58cbd5
checkout-config-8c29d7ea
```

The advantage is that when normalized contents change, a distinct name is generated automatically, helping prevent forgotten version bumps. Ensure:

1. **Stable algorithm and data normalization:** identical inputs must yield the same name.
2. Hash length suffices for collision risk and resource naming rules.
3. If configuration spans multiple sources, the hash reflects **all impactful files/keys**.
4. The Pod template references the exact **final generated name** of the ConfigMap so the controller detects template changes.
5. Cleanup processes do not delete hashed names still used by workloads or needed for rollbacks.

**A hashed name does not mean Kubernetes marks the object immutable.** To have the API block payload edits, you still must set `immutable: true` via appropriate manifests/templates/pipelines.

### 5.3. Kustomize `configMapGenerator`

Kustomize can generate ConfigMaps from files/literals and append a content-based suffix. Example Kustomization:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
configMapGenerator:
  - name: checkout-config
    literals:
      - APP_MODE=staging
    files:
      - settings.yaml
```

With `deployment.yaml` and `settings.yaml` present in the practitioner's working directory, preview the generated manifests:

```bash
kubectl kustomize .

# Once reviewed and authorized to write to target namespace:
kubectl apply -k .
```

Kustomize typically generates a ConfigMap name with a hash suffix and **updates ConfigMap references inside recognized native resources**, such as a Deployment's Pod template. When inputs change, the generated name changes; the Pod template changes too, triggering a Deployment rollout.

**Limitations:** references pointing to ConfigMaps from CRDs or custom strings may need additional transformers or Kustomize configuration. `configMapGenerator` **does not mean the ConfigMap gets `immutable: true` by default**; if API-server immutability is desired, add compatible options/patches/templating for your tool and version. Inspect the **final rendered YAML** via `kubectl kustomize .` before applying.

## 6. Releasing Configuration Alongside Deployments

A safe release strategy can treat immutable ConfigMaps as **read-only artifacts** with their own lifecycle:

```mermaid
flowchart TD
    G["Git/CI: reviewed v2 configuration"] --> V["Validate content, schema, policy"]
    V --> C["Create immutable ConfigMap v2"]
    C --> R["Update Pod template to reference v2"]
    R --> D["Deployment rolling update"]
    D --> P["New Pods read env/files from v2"]
    P --> Q{"Ready + quality checks pass?"}
    Q -- "Yes" --> K["Promote: retain v1 for rollback window"]
    Q -- "No" --> B["Roll back Pod template to reference v1"]
    K --> GC["Clean up old version once no references/rollback needs remain"]
```

### 6.1. Order Matters

1. **Review v2 config:** check application YAML/JSON, environment settings, image compatibility, and policies.
2. **Create ConfigMap v2 first:** ensure the resource exists in the namespace Pods will use.
3. **Update references in `Deployment.spec.template`:** including **all** `env`, `envFrom`, `volumes`, or other sources using the old config; avoid partial updates.
4. **Deploy and observe:** the Deployment controller creates a new ReplicaSet/Pods, kubelet mounts/injects env into containers, and readiness controls serving endpoints.
5. **Verify business behavior:** check actual version values, logs, metrics, dependency connectivity, and post-reload behavior.
6. **Keep v1:** at least until the rollback window ends and no workloads still reference it.
7. **Controlled cleanup:** confirm zero remaining references before deleting historical objects.

### 6.2. Why Does Changing the ConfigMap Name in the Pod Template Trigger a Rollout?

Suppose:

```yaml
# Template v1
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: checkout-config-v1
        key: APP_MODE
```

Changed to:

```yaml
# Template v2
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: checkout-config-v2
        key: APP_MODE
```

When `Deployment.spec.template` actually changes, the Deployment controller creates or reuses a matching ReplicaSet and rolls out new Pods per the Deployment strategy. **Creating ConfigMap v2 without updating references will not trigger a rollout.**

### 6.3. Checksum Annotations and Mutable Configs

If an organization must keep the same ConfigMap name for compatibility reasons, you can **update a checksum annotation in the Pod template** at the same time as updating ConfigMap data to intentionally restart Pods:

```yaml
spec:
  template:
    metadata:
      annotations:
        config.example.com/checksum: "sha256-example-placeholder"
```

When the checksum changes, the Pod template changes and the Deployment rolls out. This helps in Helm/GitOps, yet **does not guarantee concurrently initialized Pods read the same snapshot if a mutable ConfigMap is edited in place**. For strict version reproducibility, **immutable + new versioned names** are usually clearer.

The checksum must be computed by the pipeline from **final rendered contents**; the placeholder string above is not a valid hash. Never put Secret/credential values directly into annotations because metadata often has broader visibility than Secret data.

## 7. Lab: Two Immutable ConfigMaps and One Deployment

This lab creates:

- `app-config-v1` with `MODE=v1` and version-one `settings.yaml`.
- `Deployment/config-reader` running a container reading **both environment and volume file** from v1.
- `app-config-v2` with different data, also `immutable: true`.
- One Pod template reference swap from v1 to v2 to observe rollout, followed by rollback to v1.

**Prerequisites:** a learning cluster with `kubectl`, permission to create namespaces/ConfigMaps/Deployments and read Pods/logs; worker nodes able to pull `busybox:1.36`. Commands modify the lab namespace; do not run on shared namespaces without permission.

### 7.1. Create a Dedicated Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace cm-version-lab
kubectl auth can-i create configmaps -n cm-version-lab
kubectl auth can-i create deployments.apps -n cm-version-lab
kubectl auth can-i get pods/log -n cm-version-lab
```

If `cm-version-lab` already exists and has an owner, choose a different test namespace and update it consistently in commands. Do not delete or overwrite resources named after other teams' work.

### 7.2. Save Manifest `cm-v1-and-deployment.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-v1
  labels:
    app: config-reader
    config-version: v1
immutable: true
data:
  MODE: "v1"
  settings.yaml: |
    logLevel: info
    featureBanner: "blue"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-reader
  labels:
    app: config-reader
spec:
  replicas: 1
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: config-reader
  template:
    metadata:
      labels:
        app: config-reader
      annotations:
        lab.example.com/config-version: "v1"
    spec:
      automountServiceAccountToken: false
      containers:
        - name: reader
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "ENV_MODE=$APP_MODE"
                echo "Mounted configuration:"
                cat /etc/app/settings.yaml
                sleep 20
              done
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: app-config-v1
                  key: MODE
          volumeMounts:
            - name: app-config
              mountPath: /etc/app
              readOnly: true
          resources:
            requests:
              cpu: 20m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-config
          configMap:
            name: app-config-v1
```

Choices to understand:

1. `immutable: true` locks v1's payload; `metadata.labels.config-version` is for observability only.
2. Container receives `APP_MODE` via `env.valueFrom.configMapKeyRef` and reads `/etc/app/settings.yaml` from a volume using the same v1 ConfigMap.
3. `lab.example.com/config-version` lives in a **Pod template annotation**, aiding version tracking; it is not the `immutable` field.
4. No Kubernetes API token is needed in the container since the program only reads env and volume.
5. `readOnlyRootFilesystem: true` does not block reading the read-only ConfigMap volume; the script only prints logs and sleeps.
6. Deployment `replicas: 1` can still create an extra Pod during rollout under `maxSurge: 1`; sufficient capacity is required for the new Pod to become ready before replacing the old Pod.

### 7.3. Validate and Create Version v1

```bash
kubectl -n cm-version-lab apply --dry-run=server -f cm-v1-and-deployment.yaml
kubectl -n cm-version-lab apply -f cm-v1-and-deployment.yaml

kubectl -n cm-version-lab rollout status deployment/config-reader --timeout=180s
kubectl -n cm-version-lab get configmaps,deployments,pods
kubectl -n cm-version-lab get configmap app-config-v1 \
  -o jsonpath='{.immutable}{"\n"}'

kubectl -n cm-version-lab logs deployment/config-reader --tail=12
```

Expected output once the container runs successfully:

```text
ENV_MODE=v1
Mounted configuration:
logLevel: info
featureBanner: "blue"
```

This is **illustrative output**, not logs from your live cluster. If the Pod is `Pending` or the container fails to start, inspect `describe` and Events first.

### 7.4. Verify Immutability

Attempt to update the **data** of `app-config-v1` in the lab namespace:

```bash
kubectl -n cm-version-lab patch configmap app-config-v1 \
  --type=merge -p '{"data":{"MODE":"changed-in-place"}}'
```

Expected: the API server **rejects changing `data`** because the ConfigMap is immutable. The command returns a validation error mentioning immutability; exact wording varies by Kubernetes version.

Read back to confirm the payload did not change:

```bash
kubectl -n cm-version-lab get configmap app-config-v1 \
  -o jsonpath='{.data.MODE}{" immutable="}{.immutable}{"\n"}'
```

Values must still be `v1` and `immutable=true` unless another policy or action replaced the object. This is an **intentional error** in the lab; never run the same test against a production ConfigMap.

### 7.5. Create ConfigMap Version v2

Save as `cm-v2.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-v2
  labels:
    app: config-reader
    config-version: v2
immutable: true
data:
  MODE: "v2"
  settings.yaml: |
    logLevel: debug
    featureBanner: "green"
```

Create ConfigMap v2 **before changing the Pod template**:

```bash
kubectl -n cm-version-lab apply --dry-run=server -f cm-v2.yaml
kubectl -n cm-version-lab apply -f cm-v2.yaml

kubectl -n cm-version-lab get configmap \
  -l app=config-reader
```

At this moment, the Deployment still references `app-config-v1`, so **the running Pod has no reason to switch to v2 automatically**. That is the key point to confirm: creating a new ConfigMap does not trigger a Deployment rollout.

### 7.6. Swap Reference from v1 to v2 and Roll Out

In GitOps/CI systems, the best practice is editing the **Git-managed Deployment manifest** to swap **both** `env` and `volume` to `app-config-v2`, updating the version annotation, and letting the pipeline apply it.

In this lab specifically, you can apply a JSON Patch to the existing Deployment to observe immediately. This patch assumes exact container/volume/env array positions **matching the sample manifest**—do not apply verbatim to other Deployments:

```bash
kubectl -n cm-version-lab patch deployment config-reader --type=json -p='[
  {
    "op": "replace",
    "path": "/spec/template/spec/containers/0/env/0/valueFrom/configMapKeyRef/name",
    "value": "app-config-v2"
  },
  {
    "op": "replace",
    "path": "/spec/template/spec/volumes/0/configMap/name",
    "value": "app-config-v2"
  },
  {
    "op": "replace",
    "path": "/spec/template/metadata/annotations/lab.example.com~1config-version",
    "value": "v2"
  }
]'
```

The JSON Patch path uses `~1` to encode `/` in the **annotation name** `lab.example.com/config-version`. The patch updates **three key references** together consistently. Across different shells, quoting rules may vary; examples here use Bash-style syntax.

Observe:

```bash
kubectl -n cm-version-lab rollout status deployment/config-reader --timeout=180s
kubectl -n cm-version-lab rollout history deployment/config-reader
kubectl -n cm-version-lab get replicasets -l app=config-reader -o wide
kubectl -n cm-version-lab get pods -l app=config-reader -o wide
kubectl -n cm-version-lab logs deployment/config-reader --tail=12
```

Expected new Pod output:

```text
ENV_MODE=v2
Mounted configuration:
logLevel: debug
featureBanner: "green"
```

While rollout is in progress, v1 Pods or mixed logs can exist transiently. To verify each Pod's exact version, check the Pod template or pick the new Pod name from its ReplicaSet:

```bash
kubectl -n cm-version-lab get deployment config-reader \
  -o jsonpath='{.spec.template.spec.containers[0].env[0].valueFrom.configMapKeyRef.name}{"\n"}{.spec.template.spec.volumes[0].configMap.name}{"\n"}'

kubectl -n cm-version-lab describe deployment config-reader
```

Both names must be `app-config-v2`. If one source stayed on v1, Pods would run with **v2 environment and v1 files** or vice versa, causing hard-to-spot bugs.

### 7.7. Roll Back to Configuration v1

When v2 causes issues and ConfigMap v1 still exists:

```bash
kubectl -n cm-version-lab rollout history deployment/config-reader
kubectl -n cm-version-lab rollout undo deployment/config-reader
kubectl -n cm-version-lab rollout status deployment/config-reader --timeout=180s

kubectl -n cm-version-lab get deployment config-reader \
  -o jsonpath='{.spec.template.spec.containers[0].env[0].valueFrom.configMapKeyRef.name}{"\n"}'
kubectl -n cm-version-lab logs deployment/config-reader --tail=12
```

If the historical revision is still retained by the Deployment, rollback restores the Pod template referencing `app-config-v1`; new Pods once again receive v1 values. **This is the primary benefit of retaining immutable ConfigMaps by versioned name.**

Rollback via `rollout undo` does **not** automatically restore a deleted old ConfigMap, revert database data, or alter resources outside the saved Pod template. If `revisionHistoryLimit` pruned history or the workload uses another release flow, restore the proper manifest from your source of truth.

### 7.8. Lab Cleanup

```bash
# Delete workload first, then delete the lab-only configuration sources
kubectl -n cm-version-lab delete deployment config-reader
kubectl -n cm-version-lab delete configmap app-config-v1 app-config-v2
```

Delete the namespace only when **you created that namespace yourself** and confirmed it holds no other users' resources/data:

```bash
kubectl delete namespace cm-version-lab
```

Never practice deleting ConfigMaps referenced by production Pods; deleting the resource makes new Pods fail to start, while running Pods using mounts/env will not behave synchronously as expected.

## 8. Managing Versioned ConfigMap Lifecycles with GitOps or CI/CD

### 8.1. Configuration Is Part of a Release

An application release should be traceable:

| Component | What to Record |
| --- | --- |
| Application source code | Built commit/tag |
| Image | Verified image name **and digest** |
| ConfigMap | Version name, hash, or content from reviewed manifest |
| Secret | **Reference/version**, never plaintext in metadata or changelogs |
| Deployment | Pod template referencing exact image and config |
| Rollout | Timestamp, approver/system, readiness, resulting metrics |
| Rollback | Old revision/template, surviving config/secret objects, and data plan |

To avoid "Git says v1 while cluster runs v2," use **one single source of truth** for production manifests, standardize change permissions, and check for drift regularly. With GitOps, patching a Deployment directly without updating Git allows the GitOps controller to **revert the template back to the repository state** on the next reconcile.

### 8.2. Ordering and Asynchronous Updates

The Kubernetes API accepts multiple independent objects yet **does not combine ConfigMap creation + Deployment update + application verification into a single atomic transaction**. A pipeline should have gates:

```text
Validate v2
    ↓
Create ConfigMap v2 (immutable) ──> verify object exists
    ↓
Apply Deployment template referencing v2
    ↓
Wait rollout + readiness + log/metric/functional checks
    ├── PASS: confirm release, retain v1 for rollback
    └── FAIL: roll back template to v1, verify serving health
    ↓
After retention period: clean up v1 once confirmed unneeded
```

If using Helm, Kustomize, Flux, Argo CD, or similar systems, understand the tool's exact **apply ordering, pruning, hooks, health checks, and ownership**. Never assume a controller waits for ConfigMap creation before creating Pods unless the workflow or dependencies are explicitly designed/verified.

### 8.3. Avoid Pruning Old Versions Too Early

Deleting `app-config-v1` immediately after v2 Pods become Ready can break rollback if v1 is still needed by:

- Historical ReplicaSets referenced for Pod recovery.
- Another Deployment, CronJob, Job, or manual Pod.
- Pods undergoing graceful shutdown or waiting to restart on an unhealthy node.
- DR/restore systems or audit workflows needing to recreate old state.

Cleanup policies should be based on **actual active references + retention window + audit/DR requirements**, not merely object count or age. Cleaning up old ConfigMaps does not mitigate security exposure if sensitive data was placed in them; the fix is never putting sensitive data in ConfigMaps in the first place.

## 9. Security and Governance of Immutable Configuration

**ConfigMap holds non-secret data**, yet can still expose internal details such as service addresses, feature flags, hostnames, and topology. Restrict view/edit/delete permissions appropriately.

### 9.1. RBAC and Action Permissions

| Permission / Action | Risk | Mitigation |
| --- | --- | --- |
| `get/list/watch configmaps` | Exposes config, hostnames, or system topology | Grant scoped to exact namespace/role |
| `create configmaps` | Unreviewed configuration creation | GitOps review/admission policy |
| `update/patch configmaps` | Modifying mutable configs, metadata, or unintended edits | Least-privilege permissions |
| `delete configmaps` | Deleting an actively used configuration source | Restrict permissions, prune/retention workflow |
| `patch deployments` | Pointing to wrong config/image despite immutable ConfigMaps | Pod template review, deployment guardrails |

`immutable: true` does not make a ConfigMap "indestructible" and does not replace `delete` permissions or admission policies. If only CI/CD should create new versions, enforce via RBAC, policies, and operation auditing.

### 9.2. Do Not Mix Secrets into ConfigMaps to "Simplify Versioning"

Example of what **not to do**:

```yaml
data:
  DATABASE_PASSWORD: "real-password-here"
immutable: true
```

Immutability **does not make this plaintext secret**. Use Secrets and proper credential management tools instead; design Secret versioning/rotation separately because read permissions, encryption, lifetimes, and logging differ from ConfigMaps. Never compute checksums in ways that accidentally leak Secrets or raw values into annotations/logs.

### 9.3. Valid ConfigMap Syntax Does Not Mean the Application Works

The API server validates that `data` holds valid strings, yet **does not understand your application's internal schema**, such as a typo in an `application.yaml` field. To prevent failures:

1. Lint/validate configuration against the app's schema/tests in CI.
2. Verify config-to-image compatibility in staging/test environments.
3. Use appropriate startup/readiness probes; avoid liveness probes killing an app waiting on dependencies.
4. Watch error rates, latency, and business metrics after rollout.
5. Maintain a tested rollback or roll-forward path.

## 10. Common Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| `kubectl patch configmap` fails to edit payload | ConfigMap has `immutable: true` | Check `.immutable`; create a newly named versioned ConfigMap |
| Cannot set `immutable: false` again | Immutability already enabled | Cannot revert on same object; use a new object |
| Deployment apply succeeded yet app uses old config | Pod template unchanged or env loaded only at startup | Compare ref name in template, revision, Pod logs |
| Mutable ConfigMap file changed yet app didn't pick it up | Kubelet sync latency or app doesn't reload files | Check mount, kubelet sync, and reload mechanism |
| File using `subPath` stays unchanged | `subPath` mounts do not receive automatic ConfigMap updates | Create a new Pod or redesign mount |
| Pod `CreateContainerConfigError` | Missing ConfigMap/key for `env`, wrong namespace | `kubectl describe pod` and verify source/key |
| Pod stuck mounting/`FailedMount` | Volume ConfigMap missing or kubelet cannot fetch it | Read Events, name/namespace, node, and API |
| v2 rollout not Ready | Bad config schema, image/volume/path/probe/resource error | Inspect Deployment conditions, Pod Events, and logs |
| `rollout undo` still fails to run | v1 ConfigMap deleted, revision pruned, or DB changed | Restore right config/manifest source and verify data |
| Kustomize generates unexpected new hash every run | Inputs or generator options changed | Compare `kubectl kustomize` output and rendered data |
| New ConfigMap deleted by GitOps | Prune/ownership mismatch with release lifecycle | Check ownership, sync policy, retain rollback versions |
| Both v1 and v2 Pods running simultaneously | RollingUpdate in transition phase | Inspect ReplicaSets, readiness, and convergence time |
| Deleted and recreated same name yet Pods miss new data | Kubelet immutable cache/watch and stale volume mount | Create new version, update Pod template, recreate Pods safely |
| `Forbidden` when getting/patching/deleting ConfigMap | RBAC/admission policy | Check permissions, namespace, request owner grant appropriate access |

### 10.1. Layered Investigation Workflow

```bash
# 1. Right cluster and namespace?
kubectl config current-context
kubectl -n cm-version-lab get configmaps

# 2. Is ConfigMap actually immutable and carrying expected data?
kubectl -n cm-version-lab get configmap app-config-v2 \
  -o jsonpath='{.metadata.name}{" immutable="}{.immutable}{"\n"}'

# 3. Which config does Deployment reference?
kubectl -n cm-version-lab get deployment config-reader -o yaml
kubectl -n cm-version-lab rollout history deployment/config-reader
kubectl -n cm-version-lab get replicasets -l app=config-reader

# 4. Are new Pods created and ready?
kubectl -n cm-version-lab get pods -l app=config-reader -o wide
kubectl -n cm-version-lab describe deployment config-reader
kubectl -n cm-version-lab get events \
  --sort-by=.metadata.creationTimestamp

# 5. If container runs, check non-sensitive application logs
kubectl -n cm-version-lab logs deployment/config-reader --tail=30
```

`get deployment -o yaml` can reveal config references and internal metadata; review before sharing outside the organization. If you lack permission to view ConfigMaps, distinguish `Forbidden` from `NotFound` and ask the responsible owner to verify rather than guessing the resource disappeared.

### 10.2. Three Scenarios to Analyze

**Scenario A — Team A edits `LOG_LEVEL` inside an immutable ConfigMap and the API rejects it.** This is expected behavior: v1's payload is locked. Create v2, update all references, roll out the Deployment, and keep v1 for rollback.

**Scenario B — A mutable ConfigMap mounted at `/etc/app/config.yaml` changed yet the app still logs at the old level.** Either kubelet hasn't synced yet or the app only reads the file at startup; if `subPath` is used, the mount never receives updates. Verify mount type and reload mechanics before deciding to restart.

**Scenario C — Deployment rolled back to v1 yet Pods report ConfigMap not found.** The pipeline pruned/deleted `app-config-v1`. Old Pod templates do not store ConfigMap payloads, so rollback only reverts the reference without restoring the data source. Restore the exact v1 object from a trusted release artifact or roll forward, then fix retention policy.

## 11. Production Immutable ConfigMap Design Checklist

1. **Clearly separate non-sensitive config from Secrets:** never put credentials into ConfigMaps or annotations.
2. **Decide on a naming strategy:** managed version or reproducible content hash; avoid overwriting old names.
3. **Create ConfigMaps immutable from the start:** `immutable: true` at root level; verify via API after apply.
4. **Synchronize every reference:** env, envFrom, volumes, init containers, and other workloads must all point to the intended version.
5. **Use manifests/Git as source of truth:** review, lint, policy-check, and validate before deploy; avoid manual production patches.
6. **Create source before workload:** confirm v2 resource exists, then update the Pod template and monitor rollout.
7. **Verify meaningfully:** Pod Ready, actual loaded version, logs, metrics, and business behavior.
8. **Plan for concurrent replicas:** RollingUpdate can temporarily run v1 and v2 side by side; both configs must remain compatible during transition.
9. **Retain history for rollback:** do not prune v1 ConfigMap while old ReplicaSets/releases still need it; define clear retention.
10. **Separate app rollback from data rollback:** changing a Pod template does not undo DB migrations or external side effects.
11. **Restrict RBAC and control deletion:** immutability protects payload, not deletion/recreation.
12. **Monitor drift and operational cost:** count of versioned ConfigMaps, active references, API storage, cleanup jobs, and rollout health.

## 12. Self-Check Questions

1. Where is `immutable: true` placed in a ConfigMap structure? If omitted, is the object immutable by default?
2. Once a ConfigMap is immutable, can users edit `data`, switch `immutable` back to false, or change metadata annotations?
3. Why is deleting and recreating an immutable ConfigMap with the same name not a safe update strategy for existing Pods?
4. Do environment variables sourced from a mutable ConfigMap auto-update when `data` changes? How do full-directory ConfigMap volumes differ?
5. With a ConfigMap mounted via `subPath`, does changing mutable data update automatically?
6. Does creating `app-config-v2` automatically make a Deployment referencing `app-config-v1` roll out? What must change?
7. Why might a Pod read env from v2 while reading files from v1 after an inconsistent change?
8. How does Kustomize `configMapGenerator` help manage content-based naming? Does it mark ConfigMaps immutable in the API by default?
9. How does a checksum annotation in the Pod template help with mutable ConfigMaps? Does it completely replace versioning?
10. Does rolling back a Deployment to an earlier revision restore the payload of a deleted ConfigMap?
11. If `rollout status` succeeds yet the application misbehaves due to an incompatible `application.yaml` schema, what did Kubernetes check and what did it miss?
12. When can an old ConfigMap version be deleted, and what references/conditions should be checked first?

**Suggested answers:** (1) At root level; mutable by default. (2) Cannot edit `data`/`binaryData` or turn off immutability; suitable metadata can change per permissions/policy. (3) Old Pods may keep old data/mounts and kubelet does not watch immutable objects like mutable ones; create a new name and new Pods. (4) Env does not change in running containers; mutable volumes can sync files with delay and the app must re-read. (5) No. (6) No; must update refs in `spec.template` and roll out. (7) Only one of the env/volume refs was updated. (8) Generates hash-suffixed names and rewrites recognized refs; does not add `immutable: true` by default. (9) Triggers rollout when checksum changes; still carries mutable snapshot risks. (10) No. (11) Only schema/admission/configured Pod health, not full business config schema. (12) When no Pods/workloads reference it, past the rollback/DR window, and after checking retention/ownership.

**Key takeaway:** **An immutable ConfigMap locks a version's payload, while a Deployment rollout determines which version Pods use.** The safe workflow is **create a new ConfigMap with version/hash name → update all references in the Pod template → roll out and verify → keep old version for rollback → clean up under control**. Immutability reaches full effectiveness only when combined with versioning, access control, and reproducible release workflows.
