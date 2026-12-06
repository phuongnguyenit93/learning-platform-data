# Using kubectl apply, diff, patch, edit, and delete Purposefully

## Learning Objectives

In Kubernetes, a `kubectl` operation may merely **preview a change**, **write desired state**, **modify part of an object immediately**, or **request resource deletion**. Choosing the right command enables controlled deployment and updates of Pods, Deployments, and Services; choosing the wrong one can cause out-of-process workload changes, competing control ownership, or lost workloads.

After this lesson, you will be able to:

1. Distinguish the purpose and impact of `kubectl apply`, `diff`, `patch`, `edit`, and `delete`.
2. Verify `kubeconfig`, context, namespace, and RBAC permissions before writing to the Kubernetes API.
3. Write and apply Deployment/Service manifests; preview changes, verify rollout, and inspect observed state.
4. Use appropriate patch types, and understand field management, server-side apply, and actors such as GitOps/HPA.
5. Practice modifying and cleaning up lab resources with verification steps to avoid unintended side effects outside the target scope.

**Context:** This lesson belongs to the **kubectl and kubeconfig** section, supporting the Kubernetes learning path built on desired state—from workload deployment to monitoring, RBAC, networking, storage, and safe operations. These commands can modify live objects; run them only on a **confirmed and authorized lab cluster/namespace**.

## 1. Choosing a command based on intent

| Command | Best used when | Characteristics | Things to watch out for |
|---|---|---|---|
| `kubectl apply -f` | Maintaining declarative config from files, Kustomize, or pipelines | Creates or updates objects to apply managed fields from a manifest | Can conflict or interact with changes made by users, HPA, operators, or GitOps. |
| `kubectl diff -f` | Previewing the impact of an upcoming apply | Compares the current object against the expected post-apply object | Writes no changes to the cluster; may require API permissions and return non-zero exit code when differences exist. |
| `kubectl patch` | Adjusting a small, well-scoped set of fields | Sends JSON merge, strategic merge, or JSON patch to the API | Does not update source/Git files; requires understanding field merge rules. |
| `kubectl edit` | Manually editing a live object for controlled intervention | Opens live YAML in an editor and submits changes on save | Easily creates drift from Git; concurrent edits can cause conflicts. |
| `kubectl delete` | Removing resources as planned, cleaning a lab, or replacing objects | Requests API deletion of one or more objects | Dependents may be removed via garbage collection; some data may be unrecoverable. |

A quick decision guide:

~~~mermaid
flowchart TD
    A["What do you need to do?"]
    B{"Only want to preview?"}
    C["kubectl diff -f"]
    D{"Have a manifest as source of truth?"}
    E["kubectl apply -f"]
    F{"Need to delete resources?"}
    G["kubectl delete"]
    H{"Change a few specific fields?"}
    I["kubectl patch"]
    J["kubectl edit<br/>for interactive edits"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"Yes"| G
    F -->|"No"| H
    H -->|"Yes"| I
    H -->|"Need interactive edit"| J
~~~

This is an initial decision flow, not an absolute rule. A team using GitOps should **edit manifests in the source of truth** and let the controller sync, rather than routinely running `patch` or `edit` on the cluster. HPA/operators may be the actual owners of specific fields in `spec`.

## 2. Checking kubeconfig, context, namespace, and permissions before changes

`kubectl` sends requests to **kube-apiserver** based on `kubeconfig`. Kubeconfig holds cluster info, user/credentials, and contexts binding them; a context can also declare a default namespace. With multiple clusters configured, the exact same command can affect very different environments when the context changes.

~~~bash
# Identify where commands will send requests
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl cluster-info

# Existing resources and namespaces
kubectl get namespaces
kubectl get deployments -A
~~~

**Caution:** `kubectl config view --raw` can print sensitive data from kubeconfig. Never paste tokens, certificates, or private keys into tickets, public logs, or study notes. `kubectl config view --minify` can still contain environment details, so share output only after reviewing and redacting sensitive information.

When targeting an exact environment explicitly:

~~~bash
kubectl --context=CONTEXT_NAME --namespace=NAMESPACE_NAME get deployments
~~~

Replace `CONTEXT_NAME` and `NAMESPACE_NAME` with verified values. `--context` and `--namespace` apply only to the running command; they reduce mistakes from default context/namespace settings.

Verify RBAC before write operations:

~~~bash
kubectl auth can-i create deployments.apps --namespace=NAMESPACE_NAME
kubectl auth can-i patch deployments.apps --namespace=NAMESPACE_NAME
kubectl auth can-i update deployments.apps --namespace=NAMESPACE_NAME
kubectl auth can-i delete deployments.apps --namespace=NAMESPACE_NAME
kubectl auth can-i create services --namespace=NAMESPACE_NAME
~~~

`can-i` evaluates permissions for the described request in the current context; it does not guarantee success if admission policies, quotas, schemas, or infrastructure constraints reject it.

### Namespace as a command scope boundary

- For objects like Deployment, Pod, and Service, pass `-n` to operate within the intended namespace.
- Some resources such as Node, Namespace, and ClusterRole are **cluster-scoped**; namespace flags do not make them namespaced.
- `-A` or `--all-namespaces` is useful for broad read overviews, yet it also widens scope. Never combine it carelessly with write/delete actions.
- `--all` on `delete` has wide impact; confirm the exact resource type, namespace, and consequences.

## 3. Shared example environment: Deployment and Service

To observe the differences among the five commands, use **a dedicated namespace** named `kubectl-ops-lab`. Before starting, confirm your context points to the practice cluster and you have permission to create namespaces.

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace kubectl-ops-lab
~~~

If you lack permission to create namespaces, use an admin-assigned lab namespace and update the name across all commands and manifests below. Never use a namespace serving live user applications.

Create `web.yaml` in your local practice directory with:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kubectl-ops-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: kubectl-ops-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

The manifest defines two Nginx Pods managed by a Deployment and a ClusterIP Service targeting Pods labeled `app: web`. `replicas: 2` is the **desired state**. Right when the API resource is created, the two Pods may not yet be running or Ready. A Service having an IP does not mean backends are ready. The `nginx:stable` tag is illustrative; environments requiring reproducibility should use controlled versions or digests.

## 4. `kubectl diff`: previewing changes before writing

This is typically the first step when manifest files or Kustomize configs change:

~~~bash
# Validate request and admission on API server without saving resources
kubectl apply --dry-run=server -f web.yaml

# Preview expected differences between apply and live objects
kubectl diff -f web.yaml
~~~

In a fresh lab, `diff` shows the new resources to be created. After applying the manifest, edit `spec.replicas` in the file from `2` to `3` and re-run `diff` to see the changed field.

**How to interpret results:**

| Exit code of `kubectl diff` | Typical meaning |
|---:|---|
| 0 | No differences detected per the command's comparison mode. |
| 1 | Expected differences exist; this is not automatically an error. |
| Greater than 1 | Error performing comparison; read stderr to find the cause. |

In shells or CI/CD pipelines, do not conflate exit code 1 with system failure. Also, `diff` returning 0 **does not prove live Pods are healthy**; it is a configuration change preview tool.

`kubectl diff` uses the API server to simulate declarative apply; it requires read permissions and dry-run permissions. An admission webhook that does not properly support dry-run can also cause the command to fail.

**Important limitation:** `kubectl diff -f` shows **what the object would look like if applied under the current field management mode**. It is not always a plain text diff between the YAML file and full live state. Particularly with **three-way client-side apply**, if a field is unchanged from the last-applied config yet modified out-of-band by another actor, `apply` may not overwrite that field; `diff` may likewise not show an intuitive "manifest differs from live" diff. Inspect `kubectl get ... -o yaml`, field ownership, and config processes whenever drift is suspected.

## 5. `kubectl apply`: creating or updating desired state

Once previewed and scope-verified:

~~~bash
kubectl apply -f web.yaml
kubectl -n kubectl-ops-lab get deployment,service
kubectl -n kubectl-ops-lab rollout status deployment/web --timeout=180s
kubectl -n kubectl-ops-lab get pods -l app=web -o wide
kubectl -n kubectl-ops-lab get endpointslices -l kubernetes.io/service-name=web
~~~

`apply` sends the manifest to the API server. Responses like `created`, `configured`, or `unchanged` report how the declarative request was processed, **not that the desired Pods are Ready**. `rollout status` gives stronger confirmation for Deployments, though production operations still require health checks, metrics, and application testing.

### Iterative declarative updates

Common model:

1. Edit files in the source of truth (Git or config system).
2. Validate YAML/schema and permissions, then run `diff` to preview impact.
3. Run `apply` through a controlled pipeline.
4. Observe rollout, conditions, Events, and logs; confirm operational criteria.
5. Commit and sync changes per your GitOps workflow if used.

Do not use `apply` as a "cure-all". If an image fails to pull, Pods stay Pending, or readiness probes fail, investigate the root cause. Re-submitting the exact same manifest rarely fixes runtime failures.

### Client-side apply vs. server-side apply

Both apply declarative configurations, yet differ in how fields are managed:

| Mode | Example | Key mechanism |
|---|---|---|
| **Client-side apply** (traditional `kubectl apply -f`) | `kubectl apply -f web.yaml` | Computes a three-way patch using last-applied config, live state, and the new file. Usually uses annotation `kubectl.kubernetes.io/last-applied-configuration`. |
| **Server-side apply** | `kubectl apply --server-side --field-manager=lab-manager -f web.yaml` | API server tracks field ownership via `metadata.managedFields`; can report conflicts when a field managed by another manager has changed. |

Example server-side apply command for a **dedicated management workflow**:

~~~bash
kubectl apply --server-side --field-manager=lab-manager -f web.yaml
~~~

Do not switch back and forth casually between modes on shared resources without understanding **field ownership migration**, as conflicts or ownership shifts can occur. `--force-conflicts` in server-side apply takes field ownership from another manager; use it only after checking impacts and active owners.

When HPA manages `spec.replicas` or an operator owns fields it generates, avoid continuously setting a static value from another manifest. Two controllers may fight over the field and cause replica counts to oscillate.

### Why apply does not always "restore every field"

Suppose client-side apply previously wrote `replicas: 2`, and later someone used `patch` to set live `replicas: 3`. The YAML file still says `replicas: 2`, and the last-applied config also says `2`. Under three-way merge, because that field **did not change in the file** relative to last-applied, re-running `kubectl apply -f web.yaml` **does not necessarily** revert live state to 2. This is why you must not equate `apply` with "compare full YAML and force every field to match".

To actually change replicas, identify the authoritative source, update it or send an intentional operation, and check whether another actor will overwrite that field afterward.

## 6. `kubectl patch`: surgically updating part of an object

`patch` fits small, explicit operations: temporarily adjusting replicas in a lab, updating an annotation, or changing a single config value. It patches an existing live object and **does not update YAML files in Git**.

### 6.1. JSON Merge Patch: modifying object fields

This example changes `spec.replicas` from 2 to 3:

~~~bash
# Example assuming Bash/zsh on a lab machine
kubectl -n kubectl-ops-lab patch deployment web \
  --type=merge \
  -p '{"spec":{"replicas":3}}'

kubectl -n kubectl-ops-lab get deployment web -o yaml
~~~

JSON Merge Patch is handy for simple object fields, yet **arrays are usually replaced whole** rather than merged by item key. Therefore, do not use it carelessly to update a single container inside a Pod template's `containers` list.

### 6.2. Strategic Merge Patch: understanding merge keys of built-in resources

Example updating resource requests of container `nginx` in a Deployment:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=strategic \
  -p '{"spec":{"template":{"spec":{"containers":[{"name":"nginx","resources":{"requests":{"cpu":"150m","memory":"64Mi"}}}]}}}}'
~~~

For built-in Kubernetes resource types with matching schemas, strategic merge can merge list items like `containers` using the `name` key. It does not support CustomResourceDefinitions (CRDs) by default; available patch types and merge behavior depend on the resource type and schema.

Modifying `spec.template` can cause the Deployment to create a new ReplicaSet and roll out Pods; watch `rollout status` afterward.

### 6.3. JSON Patch: path-based operations

JSON Patch specifies a list of `add`, `remove`, `replace`, `move`, `copy`, and `test` operations over JSON Pointer paths:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=json \
  -p='[{"op":"replace","path":"/spec/replicas","value":4}]'
~~~

You can combine `test` to modify only when the current value matches expectations:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=json \
  -p='[
    {"op":"test","path":"/spec/replicas","value":4},
    {"op":"replace","path":"/spec/replicas","value":2}
  ]'
~~~

If `test` fails, the entire patch request is rejected, preventing accidental overwrites of unexpected state. This does not replace proper field synchronization and ownership design with other controllers.

The quoting patterns above are for **Bash/zsh**. PowerShell/CMD handle quotes and JSON differently; on Windows, prefer patch files and `--patch-file` (if supported by your `kubectl` version) to avoid escaping errors. Never copy single-quoted Bash commands verbatim into another shell assuming identical parsing.

### What risks does patch carry?

- Live patches modify state outside the managed source manifest; if GitOps re-syncs, changes may be overwritten.
- Controllers, HPA, operators, and teammates may modify the same field; verify who manages it.
- Patching Pods/Deployments can trigger rollouts, affecting resource requests/limits, runtime env, or network access.
- RBAC `patch` permission is separate from `update`; `kubectl edit` requires appropriate modify permissions.
- Patches targeting nonexistent fields or invalid structures can fail schema validation or yield surprising array/map results.

After patching, verify **both `spec` and `status`**; a successful write request does not prove the workload is running with the new settings.

## 7. `kubectl edit`: interactively editing a live object

When you need to view the full current config and make a small edit in an authorized environment:

~~~bash
kubectl -n kubectl-ops-lab edit deployment web
~~~

`kubectl` fetches the live object, opens it in the editor configured by `KUBE_EDITOR` or `EDITOR`, and submits changes when you save and exit. On shared clusters, another actor may modify the object while your editor is open; the API can reject the update with a conflict, requiring you to inspect the latest state before retrying.

**Lab step:** add an annotation on the Deployment's top-level metadata:

~~~yaml
metadata:
  annotations:
    training.example/edited-by: kubectl-lab
~~~

Changing an annotation in the **Deployment's own `metadata.annotations`** differs from changing `spec.template.metadata.annotations`: updating the Pod template triggers a new Pod rollout, whereas a top-level metadata annotation does not create a new ReplicaSet.

Rules when using `edit`:

1. Edit only intended fields; do not modify name, UID, resourceVersion, or status.
2. Save and inspect `kubectl get deployment web -o yaml`.
3. If the resource is GitOps-managed, reflect intentional changes back into the config source rather than leaving drift outside Git.
4. On conflict or validation errors, read the message and refetch the latest object; never force writes without understanding the cause.

`kubectl edit` suits controlled troubleshooting; for routine changes requiring auditability and review, manifest files and `apply` remain far more reproducible.

## 8. `kubectl delete`: removing resources under control

Unlike the previous four commands, `delete` **removes objects from the API**. Controllers and the garbage collector may continue performing actions after the API accepts the deletion request. Deleting a Deployment usually deletes its owned ReplicaSets and Pods via cascading deletion; deleting a Service removes access through that Service; deleting a PVC depends on the volume reclaim policy and storage backend.

### Deleting specific objects

~~~bash
# Delete only the Deployment named web in the lab namespace
kubectl -n kubectl-ops-lab delete deployment web

# Or delete all objects defined in web.yaml
kubectl delete -f web.yaml
~~~

These are **two alternatives**—do not run both to clean up the same Deployment. The first deletes only the Deployment, leaving Service `web` intact; the second requests deletion of both the Deployment and Service listed in the manifest. If using the first option, delete the Service separately when finishing the lab.

Inspect target objects **before** deleting:

~~~bash
kubectl -n kubectl-ops-lab get deployment web -o wide
kubectl -n kubectl-ops-lab get service web -o wide
kubectl -n kubectl-ops-lab get pods -l app=web
~~~

When deleting via file, `kubectl delete -f web.yaml` deletes objects **listed in the file at execution time**, not every object that file ever created. If a resource was previously removed from the file, deleting by the current file will not find it. Conversely, if the file's name/namespace changed, verify exact targets before executing.

### Deletion is not always instantaneous

- The API can set `deletionTimestamp` upon accepting deletion; the object persists during its grace period or while finalizers remain.
- Owner references and propagation policies govern deletion of dependent objects. Do not assume every related resource vanishes immediately.
- Finalizers ensure cleanup steps complete before an object disappears. **Do not manually strip finalizers to "unstick Terminating"** without understanding consequences for external resources.
- Avoid routinely using `--force --grace-period=0`. For Pods, forced deletion can remove the API object before confirming the actual process has stopped, risking corruption for stateful workloads or mounted storage.

### Caution with storage resources and namespaces

Deleting a PVC or namespace can cause loss of access or data depending on `persistentVolumeReclaimPolicy`, the CSI driver, storage backend, and how the app uses volumes. Some PersistentVolumes are preserved under `Retain`; others are deleted under `Delete`. There is no guarantee that "delete and recreate will restore data."

Deleting a namespace puts **all namespaced resources inside it** through deletion; only use it when the namespace belongs solely to your lab and contains no workloads belonging to others.

## 9. Integrated lab: diff → apply → patch → edit → delete

**Preparation:** run only on a lab cluster with `web.yaml` from section 3 and your self-created `kubectl-ops-lab` namespace. Examples use Bash/zsh. Each step verifies a specific behavior.

### Step 1 — Verify context and check manifest

~~~bash
kubectl config current-context
kubectl get namespace kubectl-ops-lab
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
~~~

**Observation:** before the first apply, `diff` shows two new resources. Do not assume `diff` failed just because exit code is 1.

### Step 2 — Apply and inspect status

~~~bash
kubectl apply -f web.yaml
kubectl -n kubectl-ops-lab get deployment web -o wide
kubectl -n kubectl-ops-lab get service web -o wide
kubectl -n kubectl-ops-lab rollout status deployment/web --timeout=180s
kubectl -n kubectl-ops-lab get pods -l app=web
~~~

Check: Is `spec.replicas` equal to 2? Is `status.readyReplicas` equal to 2? If not, which conditions/Events explain the difference?

### Step 3 — Targeted patch

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=merge -p '{"spec":{"replicas":3}}'
kubectl -n kubectl-ops-lab get deployment web -o yaml
kubectl -n kubectl-ops-lab rollout status deployment/web --timeout=180s
~~~

Compare `spec.replicas` with `status.readyReplicas`. To restore replicas to 2 explicitly, use the JSON Patch with `test` below:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=json \
  -p='[{"op":"test","path":"/spec/replicas","value":3},{"op":"replace","path":"/spec/replicas","value":2}]'
~~~

If another actor changed replicas while you worked, `test` causes the request to fail. That is a signal to re-inspect, not a reason to force a write. If HPA is configured in your lab environment, stop the replica-patching step and inspect ownership first.

### Step 4 — Edit to understand interactive changes

~~~bash
kubectl -n kubectl-ops-lab edit deployment web
kubectl -n kubectl-ops-lab get deployment web -o yaml
~~~

In the editor, add only the annotation under the Deployment's `metadata.annotations` as in section 7. Verify the annotation appears after saving. Observe whether `spec.template` and Pod rollouts changed; without modifying the Pod template, do not expect a new rollout from a top-level annotation alone.

### Step 5 — Scoped delete and lab cleanup

~~~bash
kubectl -n kubectl-ops-lab get deployment,service,pods
kubectl delete -f web.yaml
kubectl -n kubectl-ops-lab get deployment,service,pods
~~~

If Pods are still `Terminating`, observe them rather than force-deleting. After confirming namespace `kubectl-ops-lab` was created solely by you and holds no other objects to keep:

~~~bash
kubectl delete namespace kubectl-ops-lab
~~~

**Points to record:** Which command only previews? Which writes `spec` without guaranteeing Ready Pods? Which modifies only one field? Which can trigger deletion of dependent Pods? Why is checking context/namespace and management source necessary before each write command?

## 10. Command-by-command troubleshooting

| Symptom | Likely causes | Verification/resolution |
|---|---|---|
| `kubectl` reports connection refused/timeout | Kubeconfig/context, network, API server, proxy | Check `current-context`, `cluster-info`, network path, and certificates. |
| `Forbidden` on apply/patch/delete | RBAC denies verb/resource/namespace | Run `kubectl auth can-i` for the exact object and operation. |
| `BadRequest`, `Invalid`, or unknown field | Invalid YAML/schema, immutable field, or invalid value | Check API version/kind, schema, indentation, and reported field. |
| `diff` exits with code 1 | Expected differences exist | Read the diff; treat only exit codes > 1 as diff errors per tool convention. |
| `apply` succeeds yet Pod is Pending | Scheduler cannot place Pod, insufficient resources/volumes | `describe pod`, Events, requests/taints/PVC. |
| `apply --server-side` reports conflict | Field is owned by another manager with conflicting value | Inspect `managedFields`, align ownership; avoid careless `--force-conflicts`. |
| `patch` changes more than expected | Misunderstood patch type or array merge behavior | Inspect changes, schema; use strategic/JSON patch appropriately. |
| `edit` reports conflict on save | Resource was modified concurrently | Fetch latest version, compare, and reapply intentionally. |
| `delete` hangs in Terminating | Grace period, finalizers, volume/controller cleanup | Check `describe`, metadata finalizers, and related controllers. |
| Field "snaps back" after a few seconds | GitOps, HPA, operator, or another controller reconciling | Identify config source, ownership, and update history. |

Common observation commands:

~~~bash
kubectl -n kubectl-ops-lab describe deployment web
kubectl -n kubectl-ops-lab get pods -l app=web -o wide
kubectl -n kubectl-ops-lab get events --sort-by=.lastTimestamp
kubectl -n kubectl-ops-lab get deployment web -o yaml
~~~

If the fault lies in the application, inspect container logs, readiness probes, Service/EndpointSlices, DNS, and NetworkPolicies. These connect `spec` changes to observed `status`, rather than guessing from a `configured` message.

## 11. Safe operation principles to remember

1. **Know where you are:** verify context, namespace, resource name, and permissions before every write.
2. **Preview before applying:** for manifests, re-read YAML, use server-side dry-run when appropriate, and run `kubectl diff`.
3. **Choose the command by scope:** use `apply` for declarative configs, `patch` for small targeted updates, `edit` for authorized interactive edits, and `delete` for planned removal/cleanup.
4. **Sync the source of truth:** in GitOps or CI/CD systems, edit Git/config source to avoid reconciliation overwrites and keep review/audit trails.
5. **Respect field ownership:** do not seize ownership of fields managed by HPA, operators, or other controllers without understanding the impact.
6. **Separate acceptance from readiness:** API write success does not mean Deployments, Services, volumes, or apps are working properly.
7. **Respect hard-to-reverse actions:** deleting namespaces/PVCs or force-deleting Pods can cause outages, data loss, or loss of accurate observability.

### Self-check

1. You need to preview the impact of a YAML file heading into a pipeline. Which command do you choose, and how should exit code 1 be interpreted?
2. A Deployment has `spec.replicas: 3` after apply, yet `status.readyReplicas: 1`. Did `apply` succeed, and what else must be checked?
3. You need to adjust an annotation on a shared Deployment. When should you edit the manifest in Git, and when might `patch` or `edit` be acceptable?
4. Why can JSON Merge Patch produce surprises when editing the `containers` list? Which patch type targets a single element structurally?
5. Two actors repeatedly write different values to `spec.replicas`. Why does re-running `kubectl apply -f` not necessarily fix the root problem?
6. You want to delete the Deployment while keeping the Service. How does deleting by name differ from deleting by `web.yaml`?
7. When an object is stuck in `Terminating`, why should you avoid stripping finalizers or running `--force --grace-period=0` immediately?
8. Which details in kubeconfig must never be copied into public logs or documentation?

**Summary:** `diff` previews changes, `apply` applies declarations, `patch` modifies partially, `edit` edits directly, and `delete` requests resource removal. Using each for its intended purpose—while always verifying context, ownership, and post-change state—keeps Kubernetes deployment, updates, and troubleshooting under control.
