# Tracking Changes with watch, wait, and Condition Statuses

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, we study Kubernetes orchestration from Pods, Deployments, and Services through networking, storage, scheduling, RBAC, and autoscaling; while practicing deploying, updating, monitoring, and troubleshooting workloads by **desired state** and safe operational principles. This lesson in the **kubectl and kubeconfig** chapter focuses on observing how Kubernetes transitions resources from current state to desired state.

You will be able to answer four questions:

1. How do you observe Kubernetes resource changes **in real time** using `kubectl get --watch`?
2. How do you **wait for a specific condition** before continuing an operation or pipeline using `kubectl wait`?
3. How do `phase`, `condition`, the `STATUS`/`READY` columns, and controller rollout statuses differ?
4. When a condition is not met before its deadline, what data do you read to isolate failures in the scheduler, kubelet, controller, networking, or storage?

> **Context:** Examples use `kubectl` syntax in a Bash-style shell against a lab cluster with a valid kubeconfig. JSONPath quoting may require adjustments in PowerShell or Command Prompt. Values such as Pod names, event timestamps, and replica counts in outputs are illustrative.

## 1. Why are watch and wait needed in Kubernetes?

Kubernetes operates via **reconciliation**: users declare desired state through the API; controllers, the scheduler, and kubelet observe it and take actions to move toward that state. A resource creation command succeeding **does not mean** containers are running, endpoints are ready, or a rollout has finished.

For example, when you run:

```bash
kubectl apply -f deployment.yaml
```

The API server may accept the Deployment immediately while creating ReplicaSets, creating Pods, scheduling, pulling images, setting up networking, running readiness probes, and updating status are still underway.

There are multiple ways to observe progress:

| Observation method | Typical command | Question answered |
| --- | --- | --- |
| **Snapshot** | `kubectl get pods` | What state are the resources in **at the moment of the query**? |
| **Watch** | `kubectl get pods --watch` | Which **changes have been reported by the API** after observation started? |
| **Wait** | `kubectl wait --for=condition=Ready pod/...` | Was a specified condition satisfied **before the timeout**? |
| **Rollout status** | `kubectl rollout status deployment/...` | Has the controller completed the workload's **rollout**? |

`kubectl get --watch` fits **human observers or tools streaming updates**; `kubectl wait` fits **synchronous gates with clear pass/fail outcomes**; and `kubectl rollout status` understands rollout semantics for supported controller types.

```mermaid
flowchart TD
    A["kubectl apply: write desired state"] --> B["API server stores object"]
    B --> C["Controller creates/updates related resources"]
    C --> D["Scheduler assigns node; kubelet starts Pod"]
    D --> E["Kubelet and controller update status/conditions"]
    B -. "Single GET" .-> F["kubectl get: snapshot"]
    E -. "API WATCH" .-> G["kubectl get -w: stream changes"]
    E -. "Evaluate predicate" .-> H["kubectl wait: condition met / timeout"]
    E -. "Rollout progress" .-> I["kubectl rollout status"]
```

The diagram shows the logical flow; in reality updates can happen multiple times, be delayed, or temporarily fail. A single "Running" line at one point in time is not proof that the app will stay healthy afterward.

## 2. Starting with kubeconfig, context, and access permissions

`kubectl` gets connection details and identity from **kubeconfig** (usually `~/.kube/config` or a path specified via `KUBECONFIG`/`--kubeconfig`). A **context** pairs a cluster, user/credentials, and optionally a default namespace.

Before watching or waiting on resources, confirm you are targeting the right cluster:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
```

Across multiple clusters, pass `--context` explicitly on sensitive commands or re-verify the context before acting. `-n`/`--namespace` scopes namespaced resources, while `-A`/`--all-namespaces` lists across multiple namespaces if RBAC allows. Neither changes kubeconfig context settings unless you run config-modifying commands.

Operations require appropriate API permissions. Notably, **one-time reads** and **watches** can require different permissions (`get`, `list`, `watch`):

```bash
kubectl auth can-i get pods -n default
kubectl auth can-i list pods -n default
kubectl auth can-i watch pods -n default
kubectl auth can-i get deployments.apps -n default
```

If `kubectl get pods` works yet `kubectl get pods --watch` returns `Forbidden`, check the `watch` verb in RBAC and its namespace scope. Never use an admin kubeconfig as a shortcut around authorization errors in routine operations.

## 3. Reading state: spec, status, phase, and condition

Kubernetes typically separates:

- **`spec`:** desired state, such as Deployment replica count, image, resources, and readiness probes.
- **`status`:** observed state, usually updated by controllers/kubelet.
- **`status.conditions`:** list of named status assertions and values published by control components.
- **`STATUS` column in `kubectl get`:** a human-oriented summary display; it does not always match a single `status.phase` field.

### 3.1. What is a Condition?

A condition typically has a structure like:

```yaml
status:
  conditions:
    - type: Ready
      status: "True"
      reason: ContainersReady
      message: "All containers are ready"
      lastTransitionTime: "2026-01-01T10:00:00Z"
```

This is a **shortened example** to illustrate fields, not mandatory output of every Pod:

| Field | Meaning |
| --- | --- |
| `type` | Condition name, e.g., `Ready`, `Available`, `Complete` |
| `status` | String value `"True"`, `"False"`, or `"Unknown"` |
| `reason` | Short reason code helping classify the state |
| `message` | Detailed description written by the component updating the condition |
| `lastTransitionTime` | Last time the **condition's status value** transitioned, if provided |
| `observedGeneration` | Present on **some** resources/conditions to record which generation the controller observed; not universal across all conditions |

**Absence of a condition** differs from **a condition present with `status: "False"`**. Condition names and update behavior depend on resource type, controller, and API version. Never assume every resource has a `Ready` condition.

### 3.2. Pod phase vs. Pod Ready

A Pod normally has `status.phase` with values such as `Pending`, `Running`, `Succeeded`, `Failed`, or `Unknown`. However:

- `Running` only indicates the Pod is bound to a node and its containers have been created; a container may still be running, starting up, or restarting.
- `Ready=True` means the Pod meets readiness criteria across its containers and any configured readiness gates; this is the key signal for adding the Pod to Service endpoints.
- `CrashLoopBackOff` is usually a **reason** shown in the `STATUS` column of `kubectl get pods`, **not** an official `Pod phase`.
- A `Pending` Pod may not have a node assigned by the scheduler yet; or it may already have a node and be waiting on images, volumes, or sandbox setup.

Inspect a specific Pod:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
```

To print only conditions, use JSONPath (Bash example):

```bash
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{"\n"}{end}'
```

A Pod can have conditions like `PodScheduled`, `Initialized`, `ContainersReady`, `Ready`, and others depending on features/configuration. Read **`reason`/`message`, Events, and `containerStatuses`** whenever you need to know *why* a condition is unmet.

### 3.3. Conditions of Deployment, Node, and Job

| Resource | Common condition | What it tells you | What cannot be inferred |
| --- | --- | --- | --- |
| Pod | `Ready=True` | Pod meets declared readiness at observation time | App is bug-free or will always meet SLOs |
| Deployment | `Available=True` | Enough Pods are available per current `minReadySeconds`/`maxUnavailable` | Latest update finished rolling out to every replica |
| Deployment | `Progressing=True/False` | Controller is making progress or recorded progress failure per policy | All containers are ready at observation time |
| Node | `Ready=True` | Kubelet/node reports healthy operational status | Every Pod on the node is healthy or node has capacity for new Pods |
| Job | `Complete=True` | Job met completion condition per controller | Related Deployment or Service workloads are ready |
| Job | `Failed=True` | Controller marked Job as failed | Issue can be resolved by waiting indefinitely |

For example, a Deployment mid-rollout can still retain `Available=True` because old Pods keep serving, even though replicas with the new image are not ready yet. Therefore, **do not use `wait --for=condition=Available` to claim a new version's rollout is complete**.

### 3.4. Generation and observedGeneration

Many controllers track `spec` changes via `metadata.generation` and update `status.observedGeneration` once they observe that generation. Compare both values:

```bash
kubectl get deployment DEPLOYMENT_NAME -n NAMESPACE \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\n"}'
```

If `observedGeneration` is still lower than `generation`, `status` may still reflect an **older spec**. Even once the controller observes the new generation, that **does not guarantee** the new replicas are available yet. Assessing a rollout requires combining controller progress, replica counts, and Pod status.

## 4. Watching changes with kubectl get --watch

### 4.1. Watching a resource type

```bash
# Display initial list, then keep printing updates as they occur
kubectl get pods -n default --watch

# Short form
kubectl get pods -n default -w -o wide

# Watch Pods matching label app=catalog
kubectl get pods -n default -l app=catalog --watch

# Watch a single Deployment
kubectl get deployment/catalog-api -n default --watch

# Stream Events as they appear/update
kubectl get events -n default --watch
```

Normally `kubectl get -w` shows the initial state and continues printing updates until you press **Ctrl+C** or the connection ends. If you only want updates **after watch starts**, consider `--watch-only`:

```bash
kubectl get pods -n default --watch-only
```

Note that `--watch-only` omits the initial snapshot that `--watch` displays. If objects receive no new updates, no lines appear even though objects exist.

An abbreviated output example when a Pod starts:

```text
NAME              READY   STATUS              RESTARTS   AGE
catalog-demo      0/1     Pending             0          0s
catalog-demo      0/1     ContainerCreating   0          3s
catalog-demo      1/1     Running             0          7s
```

Displayed lines are **state snapshots** during observation, not an exhaustive history guaranteed to capture every internal transition. For example, a container can start and crash quickly; to see why, check `containerStatuses`, Events, and logs.

### 4.2. How does Watch work at the Kubernetes API level?

The Kubernetes API supports **LIST** and **WATCH** operations:

1. The client fetches an initial list/snapshot of objects matching scope and selectors.
2. Watch receives object change events such as `ADDED`, `MODIFIED`, or `DELETED` tied to API updates.
3. `resourceVersion` lets the client track change progression consistently per API protocol; standard client libraries handle reconnecting and re-listing when needed.

Limitations to remember:

- Watch is an **API state observation stream**, not a durable message queue storing events forever.
- Connections can drop, watches time out, or an old `resourceVersion` may no longer be served by the server. For example, `410 Gone` requires the client to re-establish watch via proper re-listing.
- Do not treat line order or resolution in watch output as an exact measurement of container startup timing or every controller transition.
- For long-term historical investigation, use dedicated logging/audit/metrics/event collection; Kubernetes Events also have finite lifetimes and can be aggregated/expired.

In scripts, **watch only prints progress** and lacks a built-in exit condition. When you need to know "is it Ready yet?", `kubectl wait` or `kubectl rollout status` is usually more appropriate.

### 4.3. Watch selectors are not ownership links

For example, `kubectl get pods -l app=catalog -w` watches Pods matching label `app=catalog` in the selected namespace. Those Pods might belong to multiple ReplicaSets/Jobs, or no Deployment at all.

Conversely, if a Pod's labels change so it no longer matches the selector, it can vanish from the watch output—yet that **does not mean** the Pod was deleted from the cluster. Distinguish no longer matching a selector from an actual object deletion event.

## 5. Waiting for conditions with kubectl wait

`kubectl wait` checks a condition on one or more resources and exits when the condition is met or when `--timeout` expires. It returns **exit code 0** on success; missing resources, API errors, insufficient permissions, or timeouts typically return **a non-zero exit code**.

### 5.1. Common syntax patterns

```bash
# Wait for an existing Pod to reach Ready=True
kubectl wait --for=condition=Ready pod/catalog-demo \
  -n default --timeout=120s

# Wait for all Pods ALREADY matching selector at command start to reach Ready
kubectl wait --for=condition=Ready pod \
  -l app=catalog -n default --timeout=120s

# Wait for a Deployment to reach condition Available=True
kubectl wait --for=condition=Available deployment/catalog-api \
  -n default --timeout=180s

# Wait for a Job to be marked Complete=True
kubectl wait --for=condition=Complete job/report-once \
  -n default --timeout=300s

# Wait for an object to be created
kubectl wait --for=create pod/catalog-demo \
  -n default --timeout=60s

# Wait for an object to be removed from the API
kubectl wait --for=delete pod/catalog-demo \
  -n default --timeout=60s
```

Resource names and namespaces in these examples are **samples**; replace them with existing resources matching the condition you want to wait for. `--for=create`/`--for=delete` wait for object **existence/deletion**; `--for=condition=...` inspects `status.conditions`; `--for=jsonpath=...` checks an arbitrary field value returned by the API.

### 5.2. Waiting on a field without a corresponding condition

Not every state lives in `status.conditions`. For example, to wait for a specific Pod to enter `phase=Running` (reflecting only phase, **not** readiness):

```bash
kubectl wait pod/catalog-demo -n default \
  --for=jsonpath='{.status.phase}'=Running --timeout=120s
```

Similarly, a PVC normally has `status.phase=Bound` rather than a standard `Bound` condition:

```bash
kubectl wait pvc/data-demo -n default \
  --for=jsonpath='{.status.phase}'=Bound --timeout=180s
```

Note the differences:

- `--for=condition=Ready` checks for a condition with `type=Ready` and `status=True`.
- `--for=jsonpath='{.status.phase}'=Running` compares a field against an expected value; use only when you know the API updates that field and it reflects your goal.
- A field matching **briefly** can change right after the command exits. `wait` provides no future-state guarantee.
- If multiple independent conditions are needed (e.g., PVC Bound *and* Pod Ready), run separate `wait` steps and handle results rather than collapsing arbitrary fields into one assumption.

### 5.3. Two pitfalls with label selectors

**First pitfall: no matching objects exist yet.** This command:

```bash
kubectl wait --for=condition=Ready pods \
  -l app=catalog -n default --timeout=120s
```

does not mean "wait until a Pod with label `app=catalog` is created." If the initial list finds no matching Pods, the command can fail with **no matching resources found**. Wait for the parent resource to be created or use `--for=create` on a known object name before checking conditions.

**Second pitfall: pre-selected objects do not cover future rollout Pods.** A selector-based `wait` evaluates the set of resources found when the command runs; it does **not** become "every Pod created throughout the rollout is Ready." If old Pods are already Ready while new Pods have not been created yet, selector-based `wait` can succeed prematurely relative to rollout completion.

When the true goal is "Deployment rolled out the new revision," prefer:

```bash
kubectl rollout status deployment/catalog-api \
  -n default --timeout=180s
```

### 5.4. Timeouts, errors, and exit codes

In automation, always set an explicit `--timeout` suited to the workload. Never configure pipelines to wait forever, because a Pod may never become Ready due to insufficient capacity, image errors, storage issues, or policies.

```bash
if kubectl wait --for=condition=Ready pod/catalog-demo \
     -n default --timeout=90s; then
  echo "Pod is Ready"
else
  echo "Pod did not reach Ready before timeout"
  kubectl describe pod/catalog-demo -n default
  exit 1
fi
```

This snippet is for Bash. A `wait` failure alone does not pinpoint the exact cause; inspect `describe`, Events, logs, and related controllers. A **client** timeout does not mean the controller marked the resource `Failed`.

## 6. Deployment: Available differs from rollout completion

This is one of the most common sources of confusion.

When a Deployment is updated, its status fields include:

- `.spec.replicas`: desired replica count.
- `.status.replicas`: total replicas reported by the Deployment.
- `.status.updatedReplicas`: replicas running the current Pod template.
- `.status.readyReplicas`: Ready replicas.
- `.status.availableReplicas`: replicas meeting availability criteria, including `minReadySeconds` if set.
- `.status.conditions`: details such as `Available`, `Progressing`, and related reasons.

A Deployment with three old replicas still available while the new version is starting can **simultaneously** report `Available=True` while `updatedReplicas` has not met the target. Waiting on `Available` then can exit immediately even though the new release has not finished rolling out.

```bash
# View overall progress
kubectl get deployment catalog-api -n default -o wide

# Watch status updates over time
kubectl get deployment catalog-api -n default --watch

# Read detailed replica counts and conditions
kubectl describe deployment catalog-api -n default
kubectl get deployment catalog-api -n default -o yaml

# Wait for rollout using Deployment semantics
kubectl rollout status deployment/catalog-api -n default --timeout=180s
```

`kubectl rollout status` uses rollout semantics to wait for completion and can fail if the Deployment exceeds `progressDeadlineSeconds`. When multiple updates occur back-to-back, it defaults to tracking the latest revision; pass `--revision` when a pipeline must track a specific revision.

`rollout status` succeeding does not replace application smoke tests: Deployment health is an important signal, yet does not prove DNS, Services, Ingress, databases, or business logic all work.

## 7. Hands-on lab: observing a Deployment change

Practice on a **lab cluster** with schedulable nodes, working CNI, and image registry access. Use a dedicated namespace `watch-lab` so commands do not affect other workloads. You need permission to create namespaces/Deployments and read/watch resources inside that namespace.

### Step 1 — Create a Deployment with a readiness probe

Save the manifest as `watch-wait-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: watcher-demo
  labels:
    app.kubernetes.io/name: watcher-demo
spec:
  replicas: 2
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: watcher-demo
  template:
    metadata:
      labels:
        app: watcher-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
```

Create the namespace and apply the manifest:

```bash
kubectl create namespace watch-lab
kubectl apply -n watch-lab -f watch-wait-demo.yaml
kubectl get deployment watcher-demo -n watch-lab -o wide
kubectl get pods -n watch-lab -l app=watcher-demo -o wide
```

New Pods may show `Pending`/`ContainerCreating` before `Running`. Having a `readinessProbe` means kubelet must verify the configured probe before marking the Pod Ready.

### Step 2 — Observe with watch across two terminals

Open **Terminal A** (leave running to print updates):

```bash
kubectl get pods -n watch-lab -l app=watcher-demo -w -o wide
```

In **Terminal B**, run:

```bash
kubectl rollout status deployment/watcher-demo \
  -n watch-lab --timeout=180s
kubectl get deployment watcher-demo -n watch-lab -o yaml
```

If both Pods became Ready before you opened Terminal A, you might have missed startup transitions. To trigger a controlled update cycle, run in Terminal B:

```bash
kubectl rollout restart deployment/watcher-demo -n watch-lab
kubectl rollout status deployment/watcher-demo \
  -n watch-lab --timeout=180s
```

`rollout restart` updates the Pod template so the controller replaces Pods per rollout strategy. Watch Terminal A: old Pods transition to `Terminating`, new Pods appear, pass the readiness probe, and join Ready. Stop watch with **Ctrl+C** once finished.

### Step 3 — Use wait for the right condition

In Terminal B, before waiting by selector, confirm Pods already exist:

```bash
kubectl get pods -n watch-lab -l app=watcher-demo

kubectl wait --for=condition=Ready pod \
  -n watch-lab -l app=watcher-demo --timeout=180s

kubectl wait --for=condition=Available deployment/watcher-demo \
  -n watch-lab --timeout=180s
```

Compare the three outcomes:

- `wait Pod Ready` reports that **the selected Pods** reached `Ready` during the wait.
- `wait Deployment Available` confirms the Deployment's `Available=True` condition, **not** that the latest revision finished rolling out.
- `rollout status` evaluates the Deployment's **revision rollout progress**.

Never check only `status.phase=Running` and conclude readiness succeeded; readiness probes can fail while the container keeps running.

### Step 4 — Inspect the Ready condition directly

Fetch Pod names:

```bash
kubectl get pods -n watch-lab -l app=watcher-demo
```

Replace `POD_NAME` with an actual name from the output:

```bash
kubectl get pod POD_NAME -n watch-lab \
  -o jsonpath='{range .status.conditions[*]}{.type}{": "}{.status}{" ("}{.reason}{")\n"}{end}'

kubectl describe pod POD_NAME -n watch-lab
kubectl get events -n watch-lab --sort-by=.metadata.creationTimestamp
```

Note `PodScheduled`, `Initialized`, `ContainersReady`, and `Ready`; if not Ready, read `Events`, container status, and readiness probe details. `reason` does not always explain the full cause, especially for networking, storage, or access issues.

### Step 5 — Clean up lab resources

```bash
kubectl delete -n watch-lab -f watch-wait-demo.yaml
kubectl delete namespace watch-lab
```

Delete the namespace only if you **created it specifically for this lab** and know it contains no resources to preserve. Deleting a namespace removes all namespaced resources inside it; never run broad deletion commands on shared namespaces.

## 8. Real-world monitoring and diagnostic scenarios

### 8.1. Pod stuck Pending before getting a node

Run:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get events -n NAMESPACE --sort-by=.metadata.creationTimestamp
```

If `spec.nodeName` is unassigned, look for `FailedScheduling` events: oversized requests, unmatched `nodeSelector`/affinity, missing tolerations for taints, topology/volume constraints, or no eligible nodes. `kubectl wait --for=condition=Ready` will **not resolve** any of those on its own.

If `spec.nodeName` is assigned yet the Pod is not Ready, check kubelet, container image, volumes, network sandbox, readiness probes, and logs.

### 8.2. Pod Running but Ready=False

`Running` does not mean able to serve requests. For example, the container listens on port 8080 while the readiness probe checks port 80, or the app is waiting to connect to a database. In this case:

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs pod/POD_NAME -n NAMESPACE --all-containers=true --tail=100
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Check `readinessProbe`, ports, HTTP paths, startup duration, and dependencies. Do not extend wait `--timeout` endlessly to mask a misconfiguration.

### 8.3. Deployment Available while rollout is incomplete

Inspect:

```bash
kubectl get deployment DEPLOYMENT_NAME -n NAMESPACE -o wide
kubectl describe deployment DEPLOYMENT_NAME -n NAMESPACE
kubectl rollout status deployment/DEPLOYMENT_NAME \
  -n NAMESPACE --timeout=180s
kubectl get replicasets -n NAMESPACE
```

Compare `updatedReplicas`, `readyReplicas`, `availableReplicas`, `observedGeneration`, and Deployment conditions. Check for `ProgressDeadlineExceeded` events or failing new Pods. If image, readiness, or resource errors exist, fix the root cause before rolling out again.

### 8.4. Waiting for a Job to complete

`kubectl wait --for=condition=Complete` only suits Jobs expected to succeed; for failing or long-running workloads, waiting may time out.

```bash
kubectl wait --for=condition=Complete job/report-once \
  -n NAMESPACE --timeout=300s
kubectl describe job report-once -n NAMESPACE
kubectl get pods -n NAMESPACE -l job-name=report-once
```

If the Job is `Failed=True` or Pods keep failing, inspect `backoffLimit`, image errors, exit codes, quotas, or active deadlines. If a Job succeeds with a TTL cleanup policy, the Job might be deleted before `wait` runs; design pipeline timing accordingly.

### 8.5. Node Ready does not mean all workloads are healthy

`kubectl wait --for=condition=Ready node/NODE_NAME --timeout=120s` only proves the node's `Ready=True` condition held at that moment. Pods on that node can still be unready due to image errors, volume mounts, or readiness probes, and the node may lack capacity for new Pods. Also check `kubectl describe node`, Pod conditions, CPU/memory/disk pressure, and related events.

## 9. Quick reference: choosing the right command for the goal

| What you want to know… | Appropriate command | Limitations to remember |
| --- | --- | --- |
| Where is the Pod, is it Running? | `kubectl get pods -o wide` | Snapshot; `Running` does not guarantee `Ready` |
| How is the Pod changing during startup? | `kubectl get pods -w` | Depends on watch connection and keeps no full history |
| Is a specific Pod Ready? | `kubectl wait --for=condition=Ready pod/NAME` | Checks condition at time reached; Pod must already be found |
| Are all current Pods matching a label Ready? | `kubectl wait --for=condition=Ready pods -l app=...` | Selected Pod set may differ from future rollout Pods |
| Does the Deployment have enough available capacity? | `kubectl wait --for=condition=Available deploy/NAME` | Does not prove latest revision completed |
| Did the Deployment rollout finish? | `kubectl rollout status deploy/NAME` | Still requires testing app/network path |
| Did a Job finish? | `kubectl wait --for=condition=Complete job/NAME` | Inspect Job failures and timeout if unmet |
| Is a PVC Bound? | `kubectl wait --for=jsonpath='{.status.phase}'=Bound pvc/NAME` | `Bound` is a phase, not a standard condition |
| Was the resource deleted? | `kubectl wait --for=delete TYPE/NAME` | Only confirms absence from API at that time |
| Why is it not Ready? | `kubectl describe`, `get -o yaml`, `logs`, `events` | Cross-check both controller and child objects |

## 10. Safe operational principles

1. **Choose context/namespace explicitly.** Verify `kubectl config current-context` and pass `-n` in commands touching workloads. Test on a lab cluster before adding to production pipelines.
2. **Use finite timeouts and check exit codes.** Failure of `wait` or `rollout status` must halt subsequent deployment steps and collect diagnostics.
3. **Wait on the condition matching the operational goal.** Pod Ready, Deployment Available, rollout complete, Job Complete, and PVC Bound are distinct goals.
4. **Do not replace watch with aggressive polling.** Frequent polling increases API server load. Watch delivers updates efficiently, though you must still handle disconnects, timeouts, and non-durable streams.
5. **Do not equate green status with end-to-end testing.** Even when Pods are Ready or a Deployment rollout completes, run smoke tests for Service/DNS/network/database and monitor error rates, latency, and SLOs.
6. **Read Events alongside conditions.** Conditions tell *what is true/false*; `reason`/`message`, Events, logs, and metrics reveal *why*.
7. **Respect RBAC and kubeconfig secrets.** Grant proper `get/list/watch` permissions, avoid sharing `admin.conf`/tokens, and never leak credentials into pipeline logs.
8. **Account for eventual consistency.** State can change immediately after a command exits; write idempotent scripts, verify downstream conditions, and have recovery procedures when cluster state shifts.

## 11. Self-check questions

1. Why can `kubectl apply` return success while Pods remain `Pending` or `ContainerCreating`?
2. What are the differences among `kubectl get pods`, `kubectl get pods -w`, and `kubectl wait --for=condition=Ready`?
3. Should a Pod with `phase=Running` and `Ready=False` be considered ready to serve traffic?
4. Does a Deployment's `Available=True` condition always prove the new revision finished rolling out? Which command should you use to confirm?
5. Why can `kubectl wait pod -l app=...` fail immediately before Pods exist, or succeed prematurely during a rollout?
6. How does `kubectl get --watch-only` differ from `--watch`?
7. When `kubectl wait` times out, which sources help distinguish lack of nodes, image pull errors, and readiness probe failures?
8. Why check `metadata.generation` alongside `status.observedGeneration` when interpreting a recently updated Deployment's status?

**Hints:** (1) controller/scheduler/kubelet operate asynchronously; (2) snapshot, change stream, and predicate wait respectively; (3) no; (4) no, prefer `rollout status`; (5) selector binds to the set found when invoked and does not cover future rollout Pods; (6) omits initial snapshot; (7) `describe`, Events, `get -o yaml`, logs, and controller/node status; (8) status may still correspond to the previous spec.

## Summary

**`watch` observes changes; `wait` confirms a condition; `rollout status` waits for controller rollout progression.** These three mechanisms complement one another when operating Kubernetes under the desired-state model. Crucially, never conflate `Pod phase`, `status.conditions`, the `STATUS` display column, and rollout progress.

In real deployments, define **which resource**, **which condition**, and **which timeout** serve as success criteria; then use `kubectl` to observe, wait, and gather evidence when conditions fail. Combining proper kubeconfig/context, RBAC, timeouts, Events, and smoke tests lets you automate deployment, monitoring, and troubleshooting under control.
