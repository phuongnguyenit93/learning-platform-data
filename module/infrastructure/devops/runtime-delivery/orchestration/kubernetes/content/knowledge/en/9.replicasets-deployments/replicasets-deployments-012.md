# Distinguishing Pod Configuration Rollback from Data or External Dependency Recovery

> **Chapter: ReplicaSets and Deployments.** This lesson belongs to `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: understanding how Kubernetes orchestrates Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling; and practicing deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and safe operational principles. The focus here is recognizing the boundary of **Deployment rollback**: reverting a Pod template is **not equivalent** to restoring databases, application state, configuration in other objects, or external dependencies.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `kubectl rollout undo` acts on a Deployment's **Pod template** and why it should not be viewed as a whole-system restore.
2. Read `rollout history`, revisions, ReplicaSets, and recognize the limits of rollback history.
3. Distinguish fields reverted by Deployment rollback from resources **not undone**, such as ConfigMap/Secret contents, Services, PVCs/PVs, databases, and external APIs.
4. Analyze the risks of rolling back an application version after a **database schema migration**, data mutation, or external side effect.
5. Build a runbook to choose among **app rollback**, **forward-fix**, **data restore**, **failover**, and **business compensation**, grounded in compatibility, RPO/RTO, and blast radius.
6. Practice in a lab: create a new revision, inspect history, roll back the Deployment, and compare Pod state against an unchanged ConfigMap update.

## 1. Rollback in Kubernetes Has a Specific Scope

When a release causes errors, the common reflex is "roll back to the stable version." Yet a live system spans **multiple layers of state**:

| State layer | Examples | Automatically reverted by `kubectl rollout undo deployment/...`? |
|---|---|---|
| **Pod template** managed by Deployment | Image, `command/args`, inline env values, ConfigMap/Secret references, probes, resources, volumes defined in template. | **May** revert to a saved revision's template, if that revision remains available. |
| **Deployment scale and other config** | `spec.replicas`, rollout strategy, metadata outside `spec.template`. | **Should not be expected** to revert solely from Pod template revision rollback. |
| **Separate Kubernetes resources** | ConfigMaps, Secrets, Services, Ingress/Gateways, RBAC, HPAs, NetworkPolicies, PVCs. | **No**; does not revert to prior contents/versions. |
| **Persistent data** | PostgreSQL tables, files on PVC volumes, objects in object storage. | **No**. Requires dedicated backup, restore, or data migration mechanisms. |
| **External systems** | Payment APIs, message brokers, cloud queues, email, DNS/CDN, IAM, shared caches. | **No**. Requires independent restoration, reconfiguration, or compensation. |
| **Completed side effects** | Recorded orders, processed payments, sent emails, consumed messages. | **Cannot "turn back time"** simply by starting old Pods. |

**Principle:** workload rollback is an **operation changing the controller's desired configuration**, not a synchronized restore of every system state at release time. Before invoking rollback, identify *exactly which layer needs recovery and under what conditions the old version can safely run*.

```mermaid
flowchart LR
    G["Git / CI / CD"] --> D["Deployment<br/>Pod template revisions"]
    D --> RS["Old/new ReplicaSet revisions"]
    RS --> P["Pod / app process"]
    P --> DB[("Database / schema / records")]
    P --> PV[("PersistentVolume / files")]
    P --> EXT["External API / queue / cache"]
    CM["ConfigMap / Secret"] --> P
    SV["Service / Ingress / policy"] --> P
    U["kubectl rollout undo"] -->|"Reverts Pod template to saved revision"| D
```

In this diagram, **only the rollback arrow pointing to Deployment** is directly affected by `kubectl rollout undo`. The database, volume, external config, and external system blocks maintain independent state. New Pods created after rollback may even **read the latest state** from those dependencies.

## 2. How Deployment Stores Revisions and Executes Rollback

Deployment manages ReplicaSets to roll out Pod template versions. When `Deployment.spec.template` changes, Deployment typically creates a new ReplicaSet/revision or reuses an existing ReplicaSet matching that template, then shifts Pods across ReplicaSets per rollout strategy.

Example sequence:

1. **Revision 7:** image `registry.example.com/shop/api@sha256:<digest-A>`, env `FEATURE_MODE=safe`, readiness path `/health/ready`.
2. **Revision 8:** new image, env `FEATURE_MODE=fast`, and a new probe path.
3. After rolling out revision 8, error rates spike. Operators confirm revision 7 remains in history and is compatible with current data.
4. Run `kubectl rollout undo deployment/shop-api --to-revision=7` to revert Deployment's **Pod template** to revision 7.
5. The Deployment controller reconciles ReplicaSets/Pods, scaling up replicas of the old template and scaling down the broken template; this transition is **not instantaneous**.

> The two image digests above are **illustrative placeholders**, not deployable addresses. In production, use immutable digest-pinned images and retain artifacts so rollbacks stay reproducible.

### 2.1 Which Changes Create a Revision?

In a Deployment, rollout history centers on the **Pod template**:

- Editing `spec.template.spec.containers[].image`, env, args, probes, resource requests/limits, or labels/annotations **inside the Pod template** can create a new revision.
- Editing `spec.replicas` alone **does not create a new Pod template revision**.
- Editing data inside a **separate ConfigMap/Secret** still referenced by the same name **does not create a Deployment revision**.
- Editing Services, NetworkPolicies, or RBAC objects **does not create a Deployment revision**.
- `kubectl rollout restart deployment/...` adds/updates an annotation in `spec.template.metadata`, replacing Pods and creating a new revision; this **does not** restore old ConfigMap/Secret versions.

Do not mistake "Revision 8" for a snapshot of the entire namespace or cluster. It describes the **template Deployment used to spawn Pods** at a point in time.

### 2.2 History Is Bounded

Deployments have `spec.revisionHistoryLimit`, typically defaulting to `10` if omitted. The controller prunes eligible old ReplicaSets after rollouts finish. Therefore:

- Very old revisions are not guaranteed to exist for `rollout undo`.
- `kubectl rollout history` is not a backup system and does not replace Git, registries with explicit retention, or release configuration stores.
- Manually deleting old ReplicaSets, changing controller/cleanup settings, or editing resources directly can alter available rollback history.
- Setting `revisionHistoryLimit: 0` can leave zero old ReplicaSets to roll back to after cleanup.

Moreover, **mutable image tags can be overwritten** in registries. Reverting to `image: team/api:stable` does not guarantee pulling the exact old bytes if the tag changed. For reproducibility, pin digests and enforce registry/artifact retention.

### 2.3 Appropriate Inspection Commands

```bash
# Read-only; substitute real namespace and Deployment names.
kubectl config current-context
kubectl get deployment shop-api -n shop-prod -o yaml
kubectl rollout history deployment/shop-api -n shop-prod
kubectl get replicasets -n shop-prod -o wide
kubectl describe deployment shop-api -n shop-prod
kubectl get pods -n shop-prod -l app=shop-api -o wide
```

Inspect a specific revision **if it still exists**:

```bash
kubectl rollout history deployment/shop-api -n shop-prod --revision=7
```

Sometimes history shows sparse details if `change-cause` annotations were not set or revisions were pruned; never rely on revision labels alone. Compare actual `spec.template`, Git/release manifests, and image digests to verify exactly what will deploy.

## 3. Comparison Table: What Reverts vs. What Does Not?

| Change in the release | Does Deployment rollback alone revert it? | Explanation and extra steps needed |
|---|---|---|
| Container image changed from A to B in Pod template | **Yes**, if old template remains available. | Still depends on whether old image pulls and is compatible with current data and config. |
| Probes, `command`, `args`, inline env changed in template | **Yes**, at the Pod template level. | New Pods must execute and pass Ready; does not guarantee business correctness. |
| Changed `configMapKeyRef.name: config-v1` to `config-v2` in template | **Can** revert the reference name to `config-v1`. | However, ConfigMap `config-v1` must **still exist with the right data**. |
| Edited `data` of a ConfigMap/Secret referenced under the same name | **No**. | Version config data and manage restore/rotation workflows separately. |
| Directly changed `Deployment.spec.replicas` or HPA target | **No**, not via Pod template rollback. | Check HPA and replica ownership; adjust via appropriate tooling. |
| Changed `Service.spec.selector/ports`, Ingress routing, Gateway | **No**. | Roll back networking resource manifests separately if they caused the fault. |
| Changed `RoleBinding`, `NetworkPolicy`, `ServiceAccount` | **No**. | Restore appropriate policies per authorization/security verification. |
| Ran Job updating DB schema, adding/dropping columns | **No**. | Requires compatible migration strategies or controlled schema/data recovery. |
| Application inserted/updated/deleted DB records | **No**. | Requires backups, PITR, audit logs, or business compensating actions. |
| Application wrote files to a PVC | **No**. | Volume data lives outside Pod templates; restore per storage consistency rules. |
| Sent payments/emails, pushed messages to queues | **No**. | External side effects already occurred; needs idempotency, reconciliation, and business workflows. |
| Changed external service endpoint via inline env in template | **Inline env value reverts**. | Yet external APIs, data, and permissions do **not** revert automatically. |

The most important operational question is not "Did the rollback command succeed?" but **"After rolling back, is the old version safe against the current state of the system?"**

## 4. Hands-On Example: Image Rollback Does Not Roll Back a ConfigMap

This lab demonstrates an easily overlooked effect: the Deployment reverts to the old image, yet new Pods still receive the **modified ConfigMap data**.

### 4.1 Prepare the manifest

Assume a lab namespace `rollback-lab`. Save `rollback-demo.yaml` with three objects:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-flags
  namespace: rollback-lab
data:
  FEATURE_MESSAGE: "before"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rollback-lab
  labels:
    app: rollback-web
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: rollback-web
  template:
    metadata:
      labels:
        app: rollback-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          env:
            - name: FEATURE_MESSAGE
              valueFrom:
                configMapKeyRef:
                  name: web-flags
                  key: FEATURE_MESSAGE
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rollback-lab
spec:
  type: ClusterIP
  selector:
    app: rollback-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

**Limitation of the example:** default Nginx **does not use `FEATURE_MESSAGE` to alter HTTP responses**. The variable serves purely as a **trace** showing which config was loaded at container startup, not an active Nginx feature flag. For real apps, verify whether they read env/config and act on them per request.

### 4.2 Verify before writing

```bash
kubectl config current-context
kubectl get namespace rollback-lab
```

If the namespace does not exist yet, **create it only in an authorized lab**:

```bash
kubectl create namespace rollback-lab
```

Once the namespace exists:

```bash
kubectl apply --dry-run=server -f rollback-demo.yaml
kubectl diff -f rollback-demo.yaml

# Apply only after confirming context, permissions, and lab cluster.
kubectl apply -f rollback-demo.yaml
kubectl rollout status deployment/web -n rollback-lab --timeout=180s
kubectl rollout history deployment/web -n rollback-lab
kubectl get replicasets -n rollback-lab
```

`kubectl diff` may exit `1` when expected differences exist; `--dry-run=server` still requires RBAC, compatible admission, and an existing namespace. `apply` is the step that mutates live state.

### 4.3 Create a new image revision and observe

On the **lab** cluster, assuming `nginx:1.28` is pullable:

```bash
# Write: edits Pod template; never test blindly in production.
kubectl set image deployment/web nginx=nginx:1.28 -n rollback-lab

# Read-only:
kubectl rollout status deployment/web -n rollback-lab --timeout=180s
kubectl rollout history deployment/web -n rollback-lab
kubectl get replicasets -n rollback-lab -o wide
kubectl get deployment web -n rollback-lab -o jsonpath='{.spec.template.spec.containers[0].image}'
```

If the image fails to pull or Pods fail readiness, **that itself is a diagnostic signal**, not something to brush aside. You do not need to deploy unapproved images just to create a revision: modifying a harmless literal env value in the lab Pod template works just as well.

### 4.4 Modify the ConfigMap without changing the Pod template

In `rollback-demo.yaml`, change only one value:

```diff
 data:
-  FEATURE_MESSAGE: "before"
+  FEATURE_MESSAGE: "after"
```

Apply only the ConfigMap portion, or use a separate file containing just the ConfigMap to **avoid accidentally reapplying the old image from the original Deployment manifest**:

```yaml
# Save separately as web-flags-after.yaml to strictly scope the change.
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-flags
  namespace: rollback-lab
data:
  FEATURE_MESSAGE: "after"
```

```bash
# Write: updates ConfigMap only without touching Deployment template.
kubectl apply -f web-flags-after.yaml

# Read-only:
kubectl get configmap web-flags -n rollback-lab -o yaml
kubectl rollout history deployment/web -n rollback-lab
```

**Key point:** this updates the **ConfigMap object** without changing `Deployment.spec.template`, so it **creates no new Deployment revision**. Running Pods reading env vars from a ConfigMap generally **keep the env values injected at startup**; `after` is read only when new containers start. For ConfigMaps mounted as volumes, kubelet updates mounted contents asynchronously, whereas `subPath` mounts do not auto-update that way. Never assume all ConfigMap consumption patterns behave identically.

### 4.5 Roll back the Deployment and observe the mismatch

Check history and roll back **in the lab**:

```bash
kubectl rollout history deployment/web -n rollback-lab

# Write: reverts Pod template to prior revision, if retained.
kubectl rollout undo deployment/web -n rollback-lab
kubectl rollout status deployment/web -n rollback-lab --timeout=180s

# Inspect image and ConfigMap after rollback.
kubectl get deployment web -n rollback-lab -o jsonpath='{.spec.template.spec.containers[0].image}'
kubectl get configmap web-flags -n rollback-lab -o jsonpath='{.data.FEATURE_MESSAGE}'
kubectl get pods -n rollback-lab -l app=rollback-web
```

When `rollout undo` finishes and applies the initial revision's template, the Deployment returns to image `nginx:1.27`, **yet the ConfigMap still contains `FEATURE_MESSAGE: "after"`**. New containers spawned from the old template read `after` from the ConfigMap **when they start**.

To inspect the environment variable inside a new lab Pod:

```bash
# Pick a Running Pod from the Deployment; replace <ten-pod> with its actual name.
kubectl exec -n rollback-lab <ten-pod> -c nginx -- printenv FEATURE_MESSAGE
```

Do not assume every container includes `printenv`; for minimal images, use authorized inspection tools. If `rollout undo` fails to replace Pods because history expired or revisions are missing, read error messages and inspect history first.

**Lesson learned:** "The app runs the old image again" and "the app returned to its exact pre-release state" are **two different statements**. Likewise, rolling back a template referencing an old Secret that was overwritten or deleted can cause new Pods to fail startup or run with rotated credentials.

## 5. Data, Schemas, and Transactions: Boundaries Deployment Does Not Manage

### 5.1 Incompatible migration scenario

Suppose `shop-api` has two versions:

- **App V1** reads/writes column `orders.customer_name`.
- **App V2** replaces it with `customers.display_name`, and a migration **dropped column `orders.customer_name`**.
- V2 rolls out; the migration executes and writes new data.
- V2 hits a severe bug. Operators try running `kubectl rollout undo` back to V1.

Merely rolling back the image brings V1 back up only to fail SQL queries because **the column it needs no longer exists**. A shallow readiness probe may still return 200 while business endpoints return HTTP 500 on data access. Kubernetes **does not restore DB schemas**.

```mermaid
sequenceDiagram
    participant O as Operator
    participant K as Kubernetes Deployment
    participant A as App V2/V1
    participant DB as Database
    O->>K: Rollout V2
    K->>A: Run V2 Pods
    A->>DB: Migration alters schema and writes data
    O->>K: rollout undo to V1
    K->>A: Create V1 Pods
    A->>DB: Query using V1 schema
    DB-->>A: Error because schema changed
```

In this scenario, "rolling back" can **worsen the incident** without backward compatibility.

### 5.2 Designing Migrations with Expand → Migrate → Contract

One way to mitigate risk is executing schema changes across **multiple compatible releases**:

1. **Expand:** add new columns/tables in a backward-compatible way while V1 keeps working.
2. **Migrate:** backfill data or run planned dual-read/dual-write; validate data integrity, load, and consistency.
3. **Switch:** switch the app to read/write the new structure, monitoring errors, metrics, and completeness.
4. **Contract:** drop old columns/compatibility paths only after **the rollback window** for versions needing them has closed.

Each step carries constraints on locks, transactions, DB load, concurrency, and consistency; adding a column alone is rarely enough. **Never assume migrations are reversible**: destructive drops or lossy transforms often have no reliable `down migration`.

### 5.3 Where Can Migrations Run?

Migrations may run via standalone Jobs, CI/CD or Helm hooks, init containers, or on app startup. Placement shapes rollback risk:

| Execution point | Rollback risk |
|---|---|
| Pre-rollout Job | Job already altered schema/data; `rollout undo` does not undo Jobs. |
| Init container in Pod template | When V1 Pods recreate, the old init container may rerun and clash with the newer DB state. |
| App self-migrates on startup | Old and new replicas may run competing or conflicting migrations. |
| Helm hook | `helm rollback` may reapply managed resources without reversing hook side effects or DB mutations. |

For production databases, establish a clear **migration owner**, proper locking/coordination, compatibility tests between app versions and schemas, and rehearsed recovery procedures.

## 6. PVCs, PVs, Storage Snapshots, and Backups Are Not Pod Rollback

A Deployment/Pod template can reference a PVC:

```yaml
# Illustrative PodSpec excerpt.
volumes:
  - name: uploads
    persistentVolumeClaim:
      claimName: uploads-data
```

Rolling back the template may change or revert the referenced PVC name, yet **files stored inside the volume do not rewind with Deployment revisions**. If the new release deleted files, corrupted encryption, or wrote bad data, launching the old container image will not recreate prior bytes.

Distinguish clearly:

| Mechanism | What does it restore? | Limitations |
|---|---|---|
| Deployment `rollout undo` | Pod template. | Does not restore data bytes on PVCs. |
| VolumeSnapshot via CSI (if driver supports it) | Volume snapshot per storage/CSI capabilities. | Not guaranteed **application/transaction-consistent** by default. |
| Database backup / PITR | DB data to a consistent point/transaction per DBMS. | Must verify logs/WAL/binlog, backups, encryption keys, restore duration, and integrity. |
| Manifest / GitOps state backup | Versioned configurations. | Excludes runtime state and database bytes by default. |
| etcd snapshot/backup | Kubernetes API objects stored in etcd, where architecture supports it. | Does not replace PV content backups, external systems, or app consistency. |

**A storage snapshot does not automatically guarantee clean data**: if the app is actively writing files or a DB is mid-transaction, snapshots may need quiesce/freeze hooks, consistent snapshot logic, or specialized DB backup tools. Before restoring, assess blast radius, data scope, permissions, and loss of newer valid writes.

For PVCs/PVs, inspect `StorageClass`, `persistentVolumeReclaimPolicy`, access modes, topology, binding, and supported snapshot/backup tools. Never delete a PVC or alter PV reclaim policies during an outage simply because Deployment rollback didn't fix data corruption.

### 6.1 RPO and RTO Guide Recovery Choices

- **RPO (Recovery Point Objective):** maximum acceptable data loss, e.g., up to 5 minutes of transactions.
- **RTO (Recovery Time Objective):** maximum acceptable service recovery time, e.g., 30 minutes.

For example, suppose a full backup ran at 00:00 and a bug is discovered at 14:00. Restoring the full midnight backup would wipe out 14 hours of valid writes, violating RPO even though it looks simple. Instead, evaluate PITR, selective restoration, business-log reconciliation, or forward-fix. Conversely, losing an entire cluster control plane calls for cluster disaster recovery, not `rollout undo`.

**Do not equate "we have backups" with "we can recover within RTO/RPO"** unless you have rehearsed restores on realistic data sizes, DB versions, and access paths.

## 7. External Dependencies and Business Side Effects

Applications interact with components Deployment does not own:

- **External managed databases:** migrations, schemas, and rows persist after image rollback.
- **Message brokers and queues:** V2 events may use schemas V1 consumers cannot parse; offsets/acks have advanced.
- **Payments/emails/notifications:** external API calls already dispatched cannot be "unsent" via `rollout undo`.
- **Caches and sessions:** V2 may write new entry formats V1 misreads; version cache keys or plan invalidation.
- **Identity/credentials:** cluster Secrets may rotate; IAM policies, federated service accounts, or external tokens stay at their new state.
- **Gateways, DNS, feature services:** routing/flags/configs live outside Deployment manifests.

### 7.1 Example: Duplicate Payments on Rollback

V2 accepts a checkout request, calls a payment provider, and fails to record internal state completely due to a bug. After rolling back to V1, the client retries and V1 processes the order again. Without **idempotency keys** or transaction reconciliation, the customer gets double-charged. You must inspect provider logs/receipts, DB rows, message offsets, and retry policies—and, where appropriate, issue **compensating actions** through authorized, audited workflows.

`rollout undo` does not refund payments or unsend emails. External side effects require **business-level design** and dedicated remediation flows.

### 7.2 Minimum Checklist Before Rolling Back to an Old Version

Before rolling back, answer:

1. Can the old version read the **current schema and data**?
2. Are current Secrets/ConfigMaps, feature flags, external endpoints, and RBAC compatible?
3. Can messages/queues/caches/sessions produced by the new version be handled safely by the old version?
4. Can the old Pod template pull its image, mount PVCs, and run with current permissions?
5. Might rolling back re-trigger **migrations, init Jobs, events, or duplicate requests**?
6. Can you measure health/errors after rollback, and do you have a fallback if rollback fails?

If you lack answers, **do not treat rollback as an automatic reflex** for releases involving persistent data or significant side effects.

## 8. Choosing the Right Recovery Strategy

| Scenario | Primary option to evaluate | Why |
|---|---|---|
| New code has a bug while data/schema remain V1-compatible | **Rollback Deployment** to an eligible old template. | Fast and matches the scope of change. |
| ConfigMap/Secret edited wrongly while image stayed unchanged | **Restore config content** from source, then restart/roll Pods if needed. | `rollout undo` does not restore ConfigMaps/Secrets. |
| Wrong Service selector, Ingress, or NetworkPolicy | **Roll back networking config** via approved manifests/releases. | Changing Pod images will not fix routing. |
| Migration broke schema and V1 is incompatible | **Forward-fix**, restore schema compatibility, or execute **planned data restore**. | Old Pods may crash or fail queries. |
| Files on PVC corrupted | **Restore data from backup/snapshot** after checking consistency and blast radius. | Pod templates do not hold old volume bytes. |
| External provider outage | **Failover, circuit breaker, graceful degradation**, or fix integration. | Fault is outside Deployment revisions. |
| Wrong payments/emails already sent | **Reconciliation, compensation, notification, audit** per business rules. | External side effects already happened; Pod rollback cannot undo them. |
| GitOps keeps reapplying broken release | **Fix Git/release source** and sync per workflow. | Direct cluster edits get overwritten by the controller. |

### 8.1 Is "Helm Rollback" Different from "`kubectl rollout undo`"?

Yes. `kubectl rollout undo deployment/...` primarily reverts a **Deployment's Pod template revision**. `helm rollback <release> <revision>` operates at the **Helm release** level, reapplying manifests for Helm-managed resources like Deployments, Services, and ConfigMaps—yet it still **does not** automatically undo external effects of hooks, migration Jobs, database changes, PV bytes, or external API calls. Other controllers (Argo CD, Flux, Operators, progressive-delivery controllers) each have their own sync and revision models.

Never conclude "the entire system rolled back" merely because a CLI tool returned exit code 0. Understand **the exact scope managed by each tool** and verify end state.

## 9. Post-Rollout Incident Runbook

Follow an ordered procedure to avoid hasty changes during an outage.

### Step 1 — Establish incident scope and severity

Record namespace, context, release version, fault start time, 5xx rates, latency, Ready Pod counts, and database/queue/dependency status. In multi-cluster/multi-env setups, confirm where the error occurs before running any mutating command.

```bash
# Read-only: replace example names with real environment values.
kubectl config current-context
kubectl get deployment shop-api -n shop-prod -o wide
kubectl rollout history deployment/shop-api -n shop-prod
kubectl get replicasets -n shop-prod
kubectl get pods -n shop-prod -l app=shop-api -o wide
kubectl get events -n shop-prod --sort-by=.metadata.creationTimestamp
```

### Step 2 — Isolate the failing layer

Using change logs, separate:

- Pod/image/probes/resources/commands/inline env inside `spec.template`?
- **Independent** ConfigMap/Secret/Service/Ingress/HPA/RBAC/NetworkPolicy?
- Database schema/data/PVC or external systems?
- Cluster issues (nodes, CNI/CSI, DNS, quotas, admission) unrelated to revisions?

If the root cause is CNI failure or an overloaded database, rolling back the image will **not help** and may increase load by respawning Pods.

### Step 3 — Assess rollback compatibility

Compare old vs. new releases, schema versions, data migrations, event schemas, configs/secrets, permissions, volumes, and external partners. Confirm the old image artifact remains pullable and rollback time fits RTO.

**Safety gate:** if destructive migrations or financial side effects occurred, coordinate with data/business owners before triggering rollback.

### Step 4 — Choose the smallest effective change scope

- Fault strictly in Pod template, data-compatible: roll back Deployment.
- Fault in ConfigMap/Service: restore that specific resource.
- Data corruption: execute controlled restore, evaluating PITR or selective recovery.
- External system fault: failover, shed load, trip circuit breakers, or compensate.
- Small fast fix possible while rollback is unsafe: consider **forward-fix**.

### Step 5 — Inspect target revision before mutating

```bash
# Read-only:
kubectl rollout history deployment/shop-api -n shop-prod
kubectl rollout history deployment/shop-api -n shop-prod --revision=7
```

`7` is illustrative; pull an **actual revision** from existing history. With GitOps/Helm, update the release source rather than applying manual cluster edits that drift.

### Step 6 — Roll back once approved and verified compatible

The following commands **mutate live workloads**. Run only after verifying environment, revision, permissions, and org change procedure:

```bash
kubectl rollout undo deployment/shop-api -n shop-prod --to-revision=7
kubectl rollout status deployment/shop-api -n shop-prod --timeout=180s
```

To revert to the immediately preceding revision, omit `--to-revision`. Never run this in production just to "try it out." `rollout status` reports Deployment controller status; it **does not** prove databases, external dependencies, or traffic paths are healthy.

### Step 7 — Verify recovery across multiple signal layers

- **Controller:** `kubectl get deployment/replicasets/pods`, `readyReplicas`, `availableReplicas`, `conditions`, rollout state.
- **Service:** Service selector, EndpointSlices, Ingress/Gateway, real client requests.
- **Application:** latency, error rates, business transactions, logs, traces.
- **Data:** migration state, schema version, data consistency/reconciliation checks.
- **External dependencies:** queue backlogs, payment status, credentials, DNS, caches.
- **Source of truth:** Git/Helm/GitOps synced so broken releases are not reapplied.

If data is corrupted, do not lump data recovery into app rollback; execute a **separate DB/storage recovery runbook**, choose the restore point, and audit valid writes at risk of loss.

### Step 8 — Document and prevent recurrence

Record before/after revisions and image digests, approvers, timeline, symptoms, commands executed, backup status, any data-loss window, config changes, and post-recovery checks. Add compatibility tests between release V(n) and current schemas, rollback docs, and alert thresholds so future releases are safer.

## 10. Common Mistakes

| Claim / Symptom | Reality to remember |
|---|---|
| "`rollout undo` is a full cluster snapshot." | It only reverts the Deployment's Pod template using retained history. |
| "If the old ReplicaSet exists, old data still exists too." | ReplicaSets store Pod templates, not databases or PVC bytes. |
| "Editing a ConfigMap and rolling back the Deployment reverts the ConfigMap." | ConfigMaps are independent objects; their data is outside Deployment revision history. |
| "Reverting `image` to an old tag brings back exact old code." | Tags can be mutable or deleted; rely on digests and artifact retention. |
| "`Ready=True` and rollout success mean the DB is safe." | Readiness may not test schemas or business data; verify independently. |
| "Every migration can be undone." | Dropped or lossy data transforms may have no reversible path. |
| "With VolumeSnapshots, DB restore loses zero data." | Must check consistency, snapshot timestamps, transaction logs, and RPO. |
| "Rolling back to V1 after V2 published messages is always safe." | V1 may fail on new event formats; use schema versioning, idempotency, and compatibility tests. |
| "Helm rollback undoes sent payments or emails." | Hooks and external API side effects are not automatically reversed. |
| "Manual rollback on a GitOps cluster finishes the job." | The external source may re-deploy the broken release; sync source state. |
| "Deleting a PVC tries resetting corrupted data." | Risks permanent data loss depending on PV reclaim policy; follow backup and storage runbooks. |

## 11. Practice Scenarios

### Scenario A — Bad image with compatible DB

Deployment `api` uses image V2, which crashes reading config. No migrations ran, ConfigMaps/Secrets remain V1-compatible, and revision V1 exists. Which option do you pick, and what do you verify before and after?

**Hint:** roll back the Pod template to V1; verify image/digest, revision, permissions, readiness/Service, and business metrics. Sync GitOps release state to avoid drift.

### Scenario B — ConfigMap changed, Deployment unchanged

An engineer updates `ConfigMap.data.FEATURE_MODE`, Pods remain Running, and business logic misbehaves. An operator runs `kubectl rollout undo deployment/api`, yet no matching new revision exists.

**Hint:** revert or fix the **ConfigMap** via source manifests; trigger appropriate config reload matching how the app reads it (env requires Pod restart; volume mounts have sync delays and caveats). Never expect `rollout undo` to edit other objects.

### Scenario C — Migration dropped a DB column

V2 dropped a column V1 relies on. Is rolling straight back to V1 safe? What are your alternatives?

**Hint:** unsafe if V1 breaks on the new schema. Consider forward-fixing V2, restoring schema compatibility, DB/PITR restore evaluated against RPO/RTO, or deploying a compatible intermediate release. Never equate image rollback with DB rollback.

### Scenario D — Duplicate notifications already sent to customers

A V2 bug sent duplicate emails to customers before the image was rolled back to V1. Does rollback completely resolve the problem?

**Hint:** rollback prevents new occurrences, yet sent emails cannot be unsent; handle reconciliation, customer communication, idempotency, and duplicate-prevention safeguards.

### Scenario E — Volume restore takes hours

The app corrupted files on a PVC. Last week's backup is intact, yet RPO allows at most 15 minutes of data loss.

**Hint:** do not blindly restore last week's backup; look for recent snapshots/backups, WAL/PITR, or selective file recovery; verify consistency and get approval for any data-loss window against RPO/RTO.

## 12. Knowledge Check Questions

1. What data does `kubectl rollout undo deployment/shop-api` draw from, and what does it ignore?
2. Does scaling `spec.replicas` from 3 to 5 create a Deployment Pod template revision?
3. Does editing `ConfigMap.data` without changing `Deployment.spec.template` create a revision?
4. Why might new Pods after a rollback still read **new Secret/ConfigMap values** even after reverting the image?
5. How do `revisionHistoryLimit` and container registry retention affect rollback capability?
6. What risks arise when rolling back to image V1 after a migration dropped a column V1 needs?
7. Why don't `PVC` and `PV` contents automatically revert after `rollout undo`?
8. What is the difference among backup/snapshot, data restore, forward-fix, and compensation?
9. Does `helm rollback` automatically undo DB migrations executed by a Helm hook?
10. Why can HPA, GitOps, and external controllers make `kubectl rollout undo` behave unexpectedly?
11. How do RPO and RTO shape data recovery decisions?
12. Once `kubectl rollout status` reports success, what additional checks must still be run?

**Brief answers:** (1) Deployment's Pod template history, not a full-system snapshot. (2) No. (3) No. (4) Pods resolve external references from current live objects, especially at container startup. (5) Expired revisions or deleted image bytes may prevent recovery. (6) V1 may fail SQL queries, causing outages or data errors. (7) Volume data lives independently outside the template. (8) Backups/snapshots capture point-in-time data; restore reconstructs data per plan; forward-fix patches the current release; compensation offsets completed business side effects. (9) No. (10) Other control sources can reapply configurations or scale counts. (11) They define maximum acceptable recovery duration and data loss. (12) Readiness, Service/EndpointSlices, real requests, DB/schemas, dependencies, business metrics, and source-of-truth config.

## Official References

- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — revisions, ReplicaSets, rollbacks, RollingUpdate strategy.
- [Kubernetes: Updating a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment) — when Pod templates change and trigger rollouts.
- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — configuration references, update behavior, and caveats.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — managing sensitive data outside Pod templates.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC lifecycles and reclaim policies.
- [Kubernetes: Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — CSI snapshot prerequisites and mechanics.
- [Helm: Helm Rollback](https://helm.sh/docs/helm/helm_rollback/) — rolling back a Helm release (distinct from Deployment `rollout undo`).

## Conclusion

**Deployment rollback reverts a Pod template version, not full application state.** It can restore images, probes, and inline configurations **within the template** to a prior revision, but it does not automatically undo ConfigMap/Secret data, Service edits, RBAC, databases, PVCs, or side effects on external services. During an incident, isolate the root-cause layer, check **backward compatibility of the app against current state**, and then execute a controlled rollback, forward-fix, restore, or compensation. Measure success via **readiness, real traffic, data consistency, and dependency health**—not merely the output of `kubectl rollout status`.
