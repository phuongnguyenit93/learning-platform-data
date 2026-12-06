# Deployment Managing ReplicaSets and the Stateless Application Lifecycle

> **Chapter:** ReplicaSets and Deployments  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes orchestrates Pods, Services, networking, storage, scheduling, RBAC, and autoscaling according to the **desired state** principle. For interchangeable APIs, web frontends, and workers, a **Deployment** is the standard mechanism to maintain Pod counts, update images/configurations, monitor rollouts, and recover when Pods are lost. This lesson explains how a Deployment manages **ReplicaSets**, how ReplicaSets manage **Pods**, and why **stateless** design enables these control loops to operate safely.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities of **Deployment**, **ReplicaSet**, **Pod**, **scheduler**, and **kubelet**.
2. Explain the reconciliation loop from `Deployment.spec` to ReplicaSets and running Pods, distinguishing **desired**, **current**, **updated**, **ready**, and **available replicas**.
3. Write a self-contained Deployment with a selector, Pod template, image, requests/limits, readiness/liveness probes, rolling update strategy, and its own Service.
4. Explain why modifying **`spec.template`** typically creates a new ReplicaSet/revision, whereas **scaling replica count** does not necessarily create a rollout revision.
5. Calculate and observe `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds` during a rolling update.
6. Practice controlled `kubectl scale`, `set env` or `set image`, `rollout status`, `history`, and `undo`.
7. Contrast Deployment with **StatefulSet** and **Job**, choosing the right mechanism for stateless workloads.
8. Troubleshoot stalled rollouts caused by readiness, image pull, scheduling, quotas, configuration, HPA/GitOps, or Service backends without blindly deleting Pods/ReplicaSets.

## 1. Why Use a Deployment Instead of Creating Pods Directly?

A Pod is the unit that runs containers on a node, but a standalone Pod **does not guarantee automatic replacement** if it is deleted from the API. If you create:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-single
spec:
  containers:
    - name: web
      image: nginx:1.28-alpine
~~~

Kubernetes can run and restart containers inside the Pod according to its restart policy, but **there is no Deployment/ReplicaSet controller** ensuring a new Pod is created if the `web-single` object is deleted. A real web application typically needs multiple replicas and the ability to update without manually managing each Pod.

A Deployment lets you declare:

- **`replicas`:** how many equivalent Pods are desired.
- **`selector`:** which Pods belong to the Deployment's workload set.
- **`template`:** the blueprint for creating each Pod: container images, probes, labels, resources, volumes.
- **`strategy`:** rules for replacing Pods when the template changes.

The controller continuously **observes actual state and reconciles** it toward the desired state. If a Pod is deleted, the Deployment-managed ReplicaSet attempts to create a new Pod; if the image changes, the Deployment coordinates old and new ReplicaSets during the update.

### 1.1. Three Distinct Layers: Deployment → ReplicaSet → Pod

~~~mermaid
flowchart TB
    U["Operator / GitOps: Deployment.spec"] --> D["Deployment controller"]
    D --> RS1["Old ReplicaSet: image v1"]
    D --> RS2["New ReplicaSet: image v2"]
    RS1 --> P1["Pod version v1"]
    RS2 --> P2["Pod version v2 - A"]
    RS2 --> P3["Pod version v2 - B"]
    S["Scheduler"] -. "Assigns Pod to node" .-> P1
    S -. "Assigns Pod to node" .-> P2
    S -. "Assigns Pod to node" .-> P3
    K["Kubelet / runtime on each node"] -. "Runs container and reports status" .-> P2
~~~

This diagram illustrates **logical responsibilities**, not direct calls along every arrow. Specifically:

| Component | Primary objects managed | Core responsibility |
| --- | --- | --- |
| **Deployment controller** | ReplicaSets belonging to the Deployment | Creates ReplicaSets from Pod templates, allocates replicas across old/new sets, monitors rollout progress |
| **ReplicaSet controller** | Pods belonging to the ReplicaSet | Maintains the desired Pod count for the ReplicaSet, creates replacement Pods when short |
| **Scheduler** | Unscheduled Pods | Selects nodes meeting resource and constraint requirements |
| **Kubelet + container runtime** | Containers in assigned Pods | Pulls images, starts/restarts containers, executes probes, reports status |
| **Service/EndpointSlice & dataplane** | Traffic path to Ready backends | Gives clients a logical address to reach Pods; does not create replicas |

**Deployment does not select nodes**, **ReplicaSet does not fix app bugs**, and **Service does not create Pods**. Separating these responsibilities is fundamental to diagnosing why an application fails to reach its desired state.

### 1.2. Why Not Usually Create ReplicaSets Directly?

A ReplicaSet can maintain a Pod count, but it **does not provide a convenient application update orchestration layer like a Deployment**. Creating ReplicaSets directly forces you to manually handle multi-step Pod template changes, replacing old Pod sets, revisions, and rollbacks.

Kubernetes generally recommends using a **Deployment** to manage ReplicaSets for stateless applications. ReplicaSets still exist in the cluster and you need to understand them for debugging, but **you should not manually edit** `replicas` or the Pod template of a Deployment-owned ReplicaSet: the Deployment's reconciliation loop can overwrite those changes.

## 2. Desired State and the Reconciliation Loop

Suppose you declare:

~~~yaml
spec:
  replicas: 3
~~~

The value `3` is a **desired state**, not a promise that three Ready Pods exist immediately. Controllers work asynchronously via the API:

1. The API server stores the new Deployment.
2. The Deployment controller notices the Deployment lacks a ReplicaSet matching the Pod template.
3. The controller creates a ReplicaSet with the target replica count.
4. The ReplicaSet controller creates Pods if owned Pods are fewer than desired.
5. The scheduler assigns each Pod to a node; kubelet/CRI/CNI/volume drivers prepare the environment and start containers.
6. Kubelet reports Pod/Container status; readiness, node conditions, and resources affect serving capability.
7. Controllers continue reconciling when Pods fail, nodes become unready, scaling occurs, or rollouts run.

~~~text
Deployment.spec.replicas = 3
           |
           v
Deployment → ReplicaSet.spec.replicas = 3
                      |
                      v
              3 Pods created
                      |
          +-----------+----------+
          |           |          |
       Pod A       Pod B       Pod C
       Ready       Ready       Pending
          |           |          |
          +-----------+----------+
                      |
             readyReplicas = 2
             desiredReplicas = 3
~~~

**The number of existing Pods does not equal the number of Pods able to receive traffic.** A Pod can be `Running` while failing readiness, or `Pending` because the scheduler lacks suitable nodes. Deployment/ReplicaSet continue maintaining the Pod objects while serving readiness takes time to converge.

### 2.1. Status Layers to Distinguish

| Field / Concept | What it generally reflects | What should not be inferred |
| --- | --- | --- |
| `spec.replicas` | Number of replicas desired by the Deployment | Does not guarantee that many Ready Pods right at read time |
| `status.replicas` | Number of Pod replicas currently tracked in Deployment status | Does not prove all can serve traffic |
| `status.updatedReplicas` | Pods belonging to the ReplicaSet with the latest Pod template | Not guaranteed to be Ready |
| `status.readyReplicas` | Number of replicas with the Ready condition | May not yet satisfy `minReadySeconds` to be Available |
| `status.availableReplicas` | Replicas counted as Available per readiness and `minReadySeconds` threshold | Does not guarantee the app has no business logic errors |
| `status.unavailableReplicas` | Information on replicas not yet meeting availability per controller | Not a count of failed HTTP packets |
| `status.conditions[]` | `Available`, `Progressing` status and associated reasons | Does not automatically fix or roll back the workload |
| `metadata.generation` | Generation of the Deployment's desired configuration | Not the Pod count or image revision |
| `status.observedGeneration` | Generation observed/processed by the controller | May temporarily lag behind while the controller converges |

**Illustrative output** example:

~~~text
NAME          READY   UP-TO-DATE   AVAILABLE   AGE
catalog-web   2/3     3            2           18m
~~~

Correct interpretation: the controller desires 3 Pods, 3 Pods match the latest template, but only 2 replicas are Ready/Available at the time of display. Inspect which Pod is not meeting conditions and why; do not conclude the Deployment controller is broken from this single line.

### 2.2. OwnerReferences and the Ownership Chain

A ReplicaSet typically has `metadata.ownerReferences` pointing to the Deployment; a Pod has `ownerReferences` pointing to the ReplicaSet. This lets controllers know which resources belong to whom.

~~~bash
kubectl -n demo get deployments,replicasets,pods
kubectl -n demo get replicaset TEN_REPLICASET -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

Look for `metadata.ownerReferences` in the output. Always use the **actual names/UIDs** read from the cluster—never guess names based on hash strings in examples.

Do not delete an old ReplicaSet merely because it has `replicas: 0`: it may be **rollout history** that the Deployment needs for rollback. How many old revisions are kept is governed by `revisionHistoryLimit` and the controller.

## 3. What Does "Stateless" Mean in a Deployment?

**Stateless** here does not mean "the application processes no data." It means **each replica can be replaced** without preserving a fixed Pod identity or critical data stored solely in that Pod's RAM or ephemeral disk.

Suitable examples:

- HTTP APIs that do not store sessions solely in a single replica's RAM.
- SSR frontends/web servers serving assets from images, object storage, or shared services.
- Workers consuming messages from a queue with proper ack/retry/idempotency mechanisms.
- Gateways or proxies whose configuration can be reloaded on new Pods.

Less suitable examples without additional design:

- Databases requiring stable replica identities, ordered volumes, and dedicated replication/recovery workflows.
- Long-running data processing jobs **without checkpoints**, which lose all progress when a Pod is replaced.
- Systems holding unique state in one Pod's memory while expecting sessions to survive rollouts.
- Workloads requiring each replica to have an ordinal-based stable address/volume.

### 3.1. Designing Pods to Be Replaceable

An application well-suited for Deployment typically has these characteristics:

1. **Persistent state** is externalized to a database, object storage, suitable cache/queue, or stateless token/session design.
2. **Configuration** is loaded from managed sources like ConfigMaps/Secrets or a config service, not manually edited in a running container's filesystem.
3. **Startup and readiness** are checkable; new Pods can begin receiving traffic without depending on an old Pod's identity.
4. **Shutdown** handles SIGTERM, stops accepting new requests, and drains in-flight connections within the grace period.
5. **Retries and idempotency** are built into requests/workers to tolerate mid-flight Pod replacement.
6. **Logs and metrics** are shipped to observability systems outside the Pod lifecycle.
7. **Resource requests/limits** reflect actual usage so the scheduler, HPA, and capacity management work properly.

**You can still use a Deployment for apps backed by external state**, such as an API calling PostgreSQL, provided the API Pods themselves are interchangeable. However, **merely attaching a PVC to a Deployment does not make an app stateless**, nor does it guarantee data durability or concurrent volume attachment.

### 3.2. Deployment, StatefulSet, and Job: Choosing the Right Kind

| Criterion | Deployment | StatefulSet | Job |
| --- | --- | --- | --- |
| Common purpose | Long-lived services with interchangeable replicas | Workloads needing stable Pod identity, dedicated volumes, and ordering | Finite tasks with completion criteria |
| Pod names | Dynamically generated, change across rollouts | Relatively stable ordinal names | Tied to Job execution, may change on retry |
| Replica identity | Typically ephemeral | Stable network/PVC identity per ordinal when configured appropriately | Tied to a run |
| Rollout | RollingUpdate/Recreate via ReplicaSets | StatefulSet-specific update mechanism | Retry/completion via Job controller |
| Maintains serving replicas | Yes | Yes | Not as a continuously running service |
| What not to assume | Pods keep the same IP/RAM across rollouts | StatefulSet automatically replicates databases or handles backups | Jobs run exactly-once |

This is a selection guide; proper implementation still requires reviewing storage, networking, controller, and application semantics.

## 4. Reading a Deployment Manifest End to End

Below is an example for a **stateless** web service. The file includes both a **Deployment** and a **Service** to illustrate both the Pod lifecycle and a stable access endpoint. The `demo` namespace is assumed to **already exist** in the lab cluster.

~~~yaml
# catalog-demo.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-web
  namespace: demo
  labels:
    app: catalog-web
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-web
  template:
    metadata:
      labels:
        app: catalog-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: web
          image: nginx:1.28-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-web
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: catalog-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Note on images:** `nginx:1.28-alpine` is an illustrative image version for lab use. Registry access and tag availability must be verified in your real environment. For production, pin **tested digests**, scan for vulnerabilities, and control image sources; tags can change or be removed.

### 4.1. Meaning of Key Fields

| Field | Meaning | When misconfigured |
| --- | --- | --- |
| `apiVersion: apps/v1` | Deployment API version | May be rejected if the API version is unsupported |
| `spec.replicas: 3` | Desires maintaining 3 Pods | Pods can still be Pending/NotReady if infra or app fails |
| `spec.selector.matchLabels` | Defines the Pod set recognized by the Deployment | Must match labels in the Pod template; mismatch may be rejected |
| `spec.template.metadata.labels` | Labels on newly created Pods | Service/ReplicaSet may fail to select Pods properly |
| `spec.template.spec.containers[]` | Container specs run in each Pod | Modifying the template typically triggers a rollout |
| `revisionHistoryLimit: 5` | Number of old ReplicaSet revisions the Deployment retains under normal cleanup | Does not back up external images, configs, or Secrets |
| `minReadySeconds: 5` | Seconds a Pod must remain continuously Ready before being counted Available | Flapping probes make rollouts fail to converge |
| `progressDeadlineSeconds: 180` | Deadline in seconds for evaluating rollout progress | Expiration may report `ProgressDeadlineExceeded`; does not auto-rollback |
| `maxSurge: 1` | Maximum Pods allowed temporarily above desired replicas during rolling update | Requires spare capacity, quota, and IPs |
| `maxUnavailable: 0` | Does not proactively drop Available Pods below desired per update strategy | Rollout can stall if new Pods fail to become Ready |
| `readinessProbe` | Confirms container is ready to receive traffic | Wrong path/port can leave Pod NotReady even while process runs |
| `livenessProbe` | Tells kubelet when to restart an unhealthy container | Overly sensitive checks can cause `CrashLoopBackOff` |
| `Service.selector` | Selects backends by labels | Service may have no matching EndpointSlices |

### 4.2. Selector and Pod Template Must Match

Minimum relationship:

~~~yaml
spec:
  selector:
    matchLabels:
      app: catalog-web
  template:
    metadata:
      labels:
        app: catalog-web
~~~

The Deployment controller uses the selector to identify related Pods/ReplicaSets. In `apps/v1`, `spec.selector` is **required** and generally **immutable after Deployment creation**. If you need to change selector structure, plan a proper object replacement/workload migration rather than patching blindly.

Labels in the template can include extra keys such as `version`, `team`, or `tier`, as long as they still satisfy the Deployment's selector. A Service has its own selector: in this example, it selects any Pod with `app: catalog-web`, including Ready Pods from both old and new ReplicaSets during a rollout.

**Avoid overlapping selectors** between independent controllers in the same namespace; controllers may contend over Pod ownership or cause unexpected behavior. Do not use overly broad labels like `app=web` across unrelated workloads.

### 4.3. Pod Template as the "Blueprint" for New Pods

`spec.template` is the Pod configuration ReplicaSet uses to create Pods. It includes:

- Container images, commands, args, and environment variables.
- Resource requests/limits, probes, ports, and volume mounts.
- Volumes, ServiceAccount, node selectors, affinity, tolerations, and security context.
- Template labels and annotations.

Modifying a running Pod via `kubectl exec` (e.g., editing a config file inside the container) **does not update the template**. When the Pod is replaced, manual edits are lost. Persistent changes must go through proper configuration/image/template updates via your team's deployment pipeline.

### 4.4. Service Is an Independent Object

The manifest contains a separate `catalog-web` Service because **a Deployment does not automatically create a Service**. Deployment maintains Pods; Service provides DNS/ClusterIP so clients can reach eligible, matching Pods.

~~~text
Client Pod
    |
    | DNS catalog-web.demo.svc.cluster.local
    v
Service catalog-web:80
    |
    +----> Pod from old ReplicaSet:80 (if Ready)
    |
    +----> Pod from new ReplicaSet:80 (if Ready)
~~~

During a rollout, the Service can route new connections to **both old and new versions**. Therefore, both versions must remain compatible across APIs, data, schemas, and protocols during coexistence; rolling update does not inherently guarantee zero downtime or an atomic cutover.

## 5. How Does a ReplicaSet Maintain Pod Counts?

A ReplicaSet has:

- `spec.replicas`: desired number of Pods in that ReplicaSet.
- `spec.selector`: identifies Pods belonging to the ReplicaSet.
- `spec.template`: blueprint for new Pods when additions are needed.
- `status`: reflects current replica status.

If a Pod is deleted from the cluster when the ReplicaSet wants 3 Pods:

~~~text
ReplicaSet wants 3 Pods
       |
       +-- Pod A: Ready
       +-- Pod B: Ready
       +-- Pod C: deleted
       |
       v
ReplicaSet controller sees deficit → creates Pod D
       |
       v
Scheduler + kubelet bring Pod D to running and potentially Ready
~~~

The ReplicaSet controller **creates a replacement Pod** rather than resurrecting Pod C intact. Pod D gets a new UID, potentially a new IP, a fresh `emptyDir`, and a zero container `restartCount`. Active TCP connections to Pod C do not migrate to Pod D with their session intact.

### 5.1. The `pod-template-hash` Label and ReplicaSet Names

When a Deployment creates a ReplicaSet for a Pod template, the ReplicaSet often has a name like:

~~~text
catalog-web-6d89cd7bcf
~~~

Pods belonging to that ReplicaSet may be named like:

~~~text
catalog-web-6d89cd7bcf-x7m9k
~~~

The hash in names/labels helps distinguish template versions. **Do not rely on a fixed hash string** or manually assign hash labels; this is a controller-managed detail that may include collision-handling mechanisms.

During a new rollout, two ReplicaSets typically exist:

~~~text
catalog-web-OLD-HASH     replicas: 3 → 2 → 1 → 0
catalog-web-NEW-HASH     replicas: 0 → 1 → 2 → 3
~~~

The ramp-down/ramp-up shown here is **illustrative**; actual sequencing depends on `maxSurge`, `maxUnavailable`, readiness, capacity, and controller events.

### 5.2. What Triggers a New ReplicaSet?

Typically, **changing `Deployment.spec.template`** creates a new revision/ReplicaSet, such as:

~~~bash
# Change container image in Pod template:
kubectl -n demo set image deployment/catalog-web web=nginx:1.29-alpine

# Change an environment variable in Pod template:
kubectl -n demo set env deployment/catalog-web RELEASE_CHANNEL=v2

# Request a rollout restart (changes annotation in Pod template):
kubectl -n demo rollout restart deployment/catalog-web
~~~

These are **alternative options**, not steps you must run sequentially to finish the lesson. Only switch images to tested, available tags/digests. `rollout restart` triggers a rollout by updating an annotation on the Pod template; it **does not automatically pull updated image code** if the tag/digest has not changed.

**Scaling `spec.replicas`** normally only adjusts the required Pod count and **does not create a new Pod template revision**. Changing `strategy` or certain top-level Deployment fields likewise does not require a new ReplicaSet if `template` stays unchanged.

## 6. Scaling: Maintaining Replica Counts

### 6.1. Manual Scaling

~~~bash
# On a verified lab namespace:
kubectl -n demo get deployment catalog-web

# Scale from 3 to 5 replicas:
kubectl -n demo scale deployment/catalog-web --replicas=5

# Observe Pods and ReplicaSets changing:
kubectl -n demo get deployment catalog-web
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo get pods -l app=catalog-web -o wide
~~~

Scaling from 3 to 5 asks Deployment/ReplicaSet to create 2 more Pods **from the current template**. It does not mean the cluster automatically adds nodes; if CPU/RAM/IPs are insufficient or quotas/taints block placement, new Pods may remain Pending.

### 6.2. Scaling to 0

~~~bash
# For lab workloads only; never run unexpectedly on user-facing services:
# kubectl -n demo scale deployment/catalog-web --replicas=0
~~~

Scaling to 0 requests **zero serving Pods**, while the Deployment and Service objects remain intact. This does not preserve data in RAM/`emptyDir`, and the Service will have no active backends.

### 6.3. With HPA or GitOps, Who Controls Replicas?

A **Horizontal Pod Autoscaler (HPA)** can adjust the Deployment's scale subresource based on metrics; **GitOps/IaC** can continuously reconcile declarative manifests. In such setups:

- Manual `kubectl scale` commands may be reverted by HPA to its calculated value.
- Reapplying a manifest with `spec.replicas: 3` when you want 5 may revert the count to 3 depending on field management and workflow.
- GitOps may revert manual image/env edits back to repository values.

**Do not manage the same field simultaneously from multiple sources of truth without a clear convention.** With HPA, teams typically configure how `replicas` is managed to avoid contention; when scale bounds need changing, adjust the HPA or appropriate config source.

### 6.4. Do Multiple Replicas Guarantee HA?

Not by themselves. If three Pods reside on the same node, a node failure can disrupt all three replicas. If all three Pods depend on a single database instance, that remains a shared point of failure. HA also requires considering:

- **Topology spread/anti-affinity** across nodes and zones.
- **Node capacity, requests/limits**, and autoscaling capability.
- **Readiness, termination, and connection draining**.
- **Service/backend availability** and NetworkPolicy rules.
- **Dependent services**, storage, and backup/recovery mechanisms.

Replicas are an important prerequisite, **not a guarantee of zero downtime**.

## 7. RollingUpdate: How Does a Deployment Swap Versions?

`RollingUpdate` is the standard strategy to reduce disruption when changing the Pod template: the Deployment gradually scales up Pods in the new ReplicaSet and scales down Pods in the old ReplicaSet within configured bounds.

~~~mermaid
flowchart LR
    A["Deployment v1: 3 Pods Ready"] --> B["Modify .spec.template"]
    B --> C["Create ReplicaSet v2"]
    C --> D["Create Pod v2 within maxSurge"]
    D --> E{"Pod v2 Ready and meets minReadySeconds?"}
    E -->|Not yet| W["Keep old Pods per maxUnavailable limit; investigate"]
    W --> E
    E -->|Yes| F["Scale up new replicas, scale down old replicas"]
    F --> G{"Enough new replicas Available?"}
    G -->|Not yet| D
    G -->|Yes| H["Rollout complete; old ReplicaSet may remain at 0 Pods"]
~~~

### 7.1. `maxSurge` and `maxUnavailable`

| Field | Role | Effect of low vs. high values |
| --- | --- | --- |
| `maxSurge` | Number of replicas allowed **above** desired count temporarily during rollout | Higher surge requires spare CPU/RAM/IP/quota; low surge can slow rollouts |
| `maxUnavailable` | Number of replicas allowed to be **not Available** during rollout | 0 prioritizes preserving serving capacity but can stall if new Pods aren't Ready |

You can specify **integers** or **percentages**. When converting percentages:

- `maxSurge` is generally **rounded up**.
- `maxUnavailable` is generally **rounded down**.
- Both cannot be set to 0 at the same time.

For `replicas: 3` with the common defaults `maxSurge: 25%` and `maxUnavailable: 25%`:

~~~text
maxSurge = ceil(3 × 25%) = ceil(0.75) = 1
maxUnavailable = floor(3 × 25%) = floor(0.75) = 0

Max total Pods during rollout  ≈ 3 + 1 = 4
Minimum Available replicas targeted by strategy ≈ 3 - 0 = 3
~~~

In the lab manifest, we set **`maxSurge: 1`, `maxUnavailable: 0`** explicitly to make the model clear. This **does not strictly guarantee** three healthy Pods at all times in reality: nodes can crash, probes can fail, or the application can error out. The strategy limits **controller-initiated scale adjustments**, not external infrastructure failures.

### 7.2. Rolling Update Progression with Three Replicas

Assume all three v1 Pods start Available:

| Logical step | v1 Pods | v2 Pods | Total Pods | Meaning |
| --- | ---: | ---: | ---: | --- |
| Before rollout | 3 | 0 | 3 | All three v1 Pods are serving |
| Start | 3 | 1 | 4 | One v2 Pod created per `maxSurge: 1` |
| v2 Pod Available | 2 | 1 | 3 | One v1 Pod can be removed while keeping three Available |
| Continue | 2 | 2 | 4 | Next v2 Pod created |
| Nearly done | 1 | 2 | 3 | New Pod meets conditions, old Pod scaled down |
| Complete | 0 | 3 | 3 | ReplicaSet v2 has three Available Pods |

This is an **idealized illustration**. Real rollouts involve scheduling latency, image pulls, readiness checks, `minReadySeconds`, active connection draining, resource quotas, and node limits.

### 7.3. `minReadySeconds` and `progressDeadlineSeconds`

`minReadySeconds` requires a Pod to stay continuously Ready for that duration before being counted as Available. For example, `minReadySeconds: 5` avoids counting a Pod that briefly passes readiness and immediately crashes as Available.

`progressDeadlineSeconds` specifies how long a Deployment may make **no significant progress** before the controller marks it as not progressing with `Progressing=False`, typically reason `ProgressDeadlineExceeded`. It **does not automatically roll back**; you must diagnose/fix configuration, roll back per procedure, or rely on separate higher-level automation if configured.

The command:

~~~bash
kubectl -n demo rollout status deployment/catalog-web
~~~

tracks rollout progress until it completes successfully or exits with an error/timeout if the rollout fails to converge. Do not ignore its exit code in CI pipelines.

### 7.4. `Recreate` vs. `RollingUpdate`

Deployment also supports `strategy.type: Recreate`: when the template changes, the controller terminates old version Pods before creating new Pods under the Recreate strategy. This can cause a **service gap**, though it is sometimes chosen when two versions cannot safely run concurrently.

| Criterion | RollingUpdate | Recreate |
| --- | --- | --- |
| Old/new Pods coexist | Usually **yes** | Usually avoided during version transitions |
| Downtime minimization | Better when probes, capacity, and app support it | Likely noticeable downtime |
| Two-version compatibility requirement | Critical because both may receive traffic | Less overlap, though data/dependencies still need care |
| Complexity | Must size surge/unavailable, probes, and spare capacity | Simpler model but larger disruption |

**Do not think of Recreate as an instantaneous delete/redeploy with no intermediate states.** It remains an asynchronous process governed by controllers and kubelets.

## 8. Readiness, Services, and Draining Old Pods from Traffic

Deployment manages *how many Pods are desired and how they update*. **Service** manages *how clients discover and connect to backends*. The two objects operate independently yet complement each other.

### 8.1. Why Does Readiness Determine Rollout Quality?

A new v2 Pod may go through:

1. Creation and successful scheduling.
2. Image pull and container startup.
3. Config loading, cache warm-up, database connection.
4. Passing the readiness probe.
5. Remaining Ready for `minReadySeconds` to be counted Available by the Deployment.

If readiness fails due to misconfiguration, the Pod may stay `Running` yet **not be counted Available**. With `maxUnavailable: 0`, the Deployment typically retains old Pods to protect capacity, making the rollout appear "stuck." That is intentional protective behavior, not necessarily a Deployment bug.

### 8.2. Terminating Pods and Open Connections

When a Deployment scales down old replicas:

- Pods receive a deletion timestamp and enter termination per Kubernetes semantics.
- EndpointSlices and dataplanes/proxies/LBs may take time to remove or handle terminating endpoints.
- Kubelet enforces the grace period, may execute `preStop`, and then sends termination signals to processes per runtime mechanics.
- Applications should stop accepting new connections, finish in-flight requests within bounds, and close resources cleanly.

**An open TCP/WebSocket connection does not automatically "migrate" to another Pod** during a rollout. Design client reconnects, bounded retries, idempotency, and graceful shutdown accordingly.

### 8.3. Do Not Confuse `READY` with Business-Logic Health

Liveness/readiness probes only check what you define. A `/healthz` endpoint returning HTTP 200 may still miss payment logic failures, stale data bugs, or rising downstream error rates. Beyond `kubectl get`, production requires:

- **Request success/error rates**, latency, and saturation.
- Ready/Available replica counts, rollout duration, and restart counts.
- Metrics and tracing for dependencies.
- Canary/blue-green or progressive delivery strategies when risk is high.

Deployment rolling update lacks full L7 **weighted canary traffic splitting**; use an ingress, gateway, service mesh, or rollout controller if you need fine-grained traffic control.

## 9. Revisions, Rollout History, and Rollback

When the Pod template changes, the Deployment typically creates a new ReplicaSet and corresponding revision. You can inspect them via:

~~~bash
kubectl -n demo rollout history deployment/catalog-web
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo describe deployment catalog-web
~~~

### 9.1. Basic Rollback

~~~bash
# Revert to the previous eligible revision, if retained in history.
kubectl -n demo rollout undo deployment/catalog-web

# Or specify a particular listed revision.
# kubectl -n demo rollout undo deployment/catalog-web --to-revision=2

# Wait and verify rollout after rollback.
kubectl -n demo rollout status deployment/catalog-web
kubectl -n demo get deployments,replicasets,pods -l app=catalog-web
~~~

`rollout undo` updates the Pod template back to a retained revision. It is a **Deployment update operation**, not a resurrection of old Pods or preservation of their old connections.

### 9.2. Limitations of Rollback

Deployment rollback **does not automatically**:

- Revert database schema changes or migrated data.
- Revert ConfigMap/Secret contents modified independently outside the template.
- Revert cloud infrastructure, external queues, or stale caches.
- Recover lost PVCs/`emptyDir` contents or previous Pod IPs.
- Guarantee old images remain pullable if tags/digests were removed from the registry or access changed.
- Restore open traffic/sessions onto new Pods.

If old revisions were pruned per `revisionHistoryLimit` or cleanup policies, `undo --to-revision` may no longer have data to restore. **Deployment revisions are not a complete release backup system.**

### 9.3. Pause and Resume

For certain deployment workflows, you can pause a Deployment rollout:

~~~bash
# Only when intentionally controlling a Deployment you own:
kubectl -n demo rollout pause deployment/catalog-web

# After completing controlled template edits:
kubectl -n demo rollout resume deployment/catalog-web
kubectl -n demo rollout status deployment/catalog-web
~~~

Pausing lets you batch multiple Pod template edits before resuming rollout, but **it is not a "freeze" button for all Pod/ReplicaSet activity**. Pods can still fail, be replaced, or scale due to other actors; understand scope and effects before using it in production.

## 10. Lab: Observing a Deployment Manage ReplicaSets

This lab uses the `demo` namespace and the `catalog-demo.yaml` manifest from Section 4. **Run only on a practice cluster with verified context and permissions**, never on production Deployments. Commands are mostly read-only; create/scale/update/undo/delete actions are clearly marked.

### 10.1. Verify cluster/namespace before writing

~~~bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get namespaces

# If permitted and the demo namespace does not yet exist:
# kubectl create namespace demo
~~~

**Do not create the `demo` namespace if your organization already uses it for other workloads.** If you must use a different namespace, consistently update `metadata.namespace` in both manifest resources and all `-n` flags.

### 10.2. Apply the manifest and inspect ownership

~~~bash
# Lab namespace only; file must contain Deployment + Service as in Section 4.
kubectl apply -f catalog-demo.yaml

kubectl -n demo rollout status deployment/catalog-web --timeout=180s
kubectl -n demo get deployment catalog-web -o wide
kubectl -n demo get replicasets -l app=catalog-web -o wide
kubectl -n demo get pods -l app=catalog-web -o wide
kubectl -n demo get service catalog-web
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-web
~~~

Expected output if the cluster has enough resources, images pull, and readiness passes:

~~~text
deployment/catalog-web     READY 3/3
replicaset/<new-hash>      DESIRED 3, CURRENT 3, READY 3
pod/<hash>-...             3 Pods Ready
service/catalog-web        ClusterIP and port 80
~~~

Actual hash names and IPs vary per cluster. Do not treat illustrative output as proof your lab succeeded without verifying actual cluster state.

To view the owner chain:

~~~bash
# Retrieve actual ReplicaSet and Pod names from get output; do not guess.
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo get pods -l app=catalog-web

kubectl -n demo get replicaset TEN_RS -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

In the YAML, inspect `metadata.ownerReferences`: the ReplicaSet is owned by the Deployment, and the Pod is owned by the ReplicaSet.

### 10.3. Scale without creating a new template revision

~~~bash
kubectl -n demo scale deployment/catalog-web --replicas=5
kubectl -n demo get deployment catalog-web -w
~~~

Press `Ctrl+C` once observed. Then run:

~~~bash
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo get pods -l app=catalog-web -o wide
kubectl -n demo rollout history deployment/catalog-web
~~~

Observation: new Pods are created; normally **the same existing ReplicaSet** increases its replicas without creating a new Pod template revision just for scaling. If Pods are Pending, inspect `kubectl describe pod` and node capacity before scaling further.

Return to 3 replicas before the rollout step:

~~~bash
kubectl -n demo scale deployment/catalog-web --replicas=3
kubectl -n demo get deployment catalog-web
~~~

### 10.4. Create a new revision via a safe Pod template change

To avoid depending on the registry having a different image, the lab modifies an **environment variable unused by nginx**. Even though the app does not read it, changing `spec.template.spec.containers[].env` still triggers a rollout.

~~~bash
kubectl -n demo set env deployment/catalog-web RELEASE_CHANNEL=v2

# Watch rollout and the new ReplicaSet.
kubectl -n demo rollout status deployment/catalog-web --timeout=180s
kubectl -n demo get replicasets -l app=catalog-web -o wide
kubectl -n demo get pods -l app=catalog-web -o wide
kubectl -n demo rollout history deployment/catalog-web
~~~

**This change is strictly for observing the mechanism**, not a real new nginx release. In production, revisions normally come from tested image digests, app configs, and Pod templates in CI/CD pipelines rather than dummy env vars.

If you want to observe an actual image update after verifying registry tag availability and compatibility:

~~~bash
# Optional; do not run without verifying the tag exists in the registry.
# kubectl -n demo set image deployment/catalog-web web=nginx:1.29-alpine
~~~

### 10.5. Observe differences between old and new ReplicaSets

~~~bash
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo describe deployment catalog-web
kubectl -n demo rollout history deployment/catalog-web
~~~

You will typically see the old ReplicaSet at `DESIRED: 0` and the new ReplicaSet at `DESIRED: 3` after a successful rollout. The old ReplicaSet is retained per the history/revision policy to support rollback.

If you create additional revisions, `revisionHistoryLimit` does not guarantee all old ReplicaSets remain present at every instant; the controller cleans them up when eligible.

### 10.6. Rollback and verify effectiveness

~~~bash
kubectl -n demo rollout undo deployment/catalog-web
kubectl -n demo rollout status deployment/catalog-web --timeout=180s
kubectl -n demo get deployment catalog-web -o yaml
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo rollout history deployment/catalog-web
~~~

Look for `RELEASE_CHANNEL` in the Pod template to compare against previous/subsequent revisions. Rollback does not necessarily decrease revision numbers; it is typically a deployment state update based on retained history.

### 10.7. Observe Pod loss and ReplicaSet replacement

Only on a **verified lab Deployment**:

~~~bash
kubectl -n demo get pods -l app=catalog-web -o wide

# Pick an actual Pod name from the output above.
# kubectl -n demo delete pod TEN_POD_LAB

# Watch the replacement Pod and new UID.
kubectl -n demo get pods -l app=catalog-web -w
~~~

If a Pod is deleted, the ReplicaSet attempts to maintain the desired count and creates a replacement Pod. Never select production Pods or delete Pods en masse. With stateless apps and a proper Service, clients can keep using Service DNS rather than hardcoding Pod IPs.

### 10.8. Practice handling a stalled rollout — optional

This is an **intentional failure exercise**. Only run it if you have permissions and **sufficient lab cluster capacity**, never in a shared namespace:

~~~bash
# Optional: use a nonexistent tag to trigger ImagePullBackOff.
# kubectl -n demo set image deployment/catalog-web web=nginx:tag-khong-ton-tai-trong-lab

# Observe only:
# kubectl -n demo get pods -l app=catalog-web
# kubectl -n demo describe pod TEN_POD_MOI
# kubectl -n demo describe deployment catalog-web
# kubectl -n demo rollout status deployment/catalog-web --timeout=60s

# Restore the template from the previous revision before continuing:
# kubectl -n demo rollout undo deployment/catalog-web
# kubectl -n demo rollout status deployment/catalog-web --timeout=180s
~~~

With `maxUnavailable: 0` and `maxSurge: 1`, if the new image cannot be pulled, healthy old replicas can generally continue serving while the rollout stalls. However, **do not treat this as an absolute guarantee** against independent node or app failures.

If an image pull error occurs, `rollout undo` only restores the Pod template if the prior revision still exists; it does not fix registry infrastructure or errors in external Secrets/ConfigMaps. Record Events and failure reasons for analysis before rolling back.

### 10.9. Clean up lab resources

~~~bash
# Delete only the Deployment and Service from the lab manifest.
kubectl -n demo delete -f catalog-demo.yaml
~~~

Only delete the `demo` namespace if you created it exclusively for this lab, inventoried it, and confirmed no one else's resources remain. Deleting a Deployment triggers deletion of its ReplicaSets/Pods according to propagation policy and asynchronous controller progress; wait to confirm lab objects are gone.

## 11. Troubleshooting: When a Deployment Fails to Converge

### 11.1. A structured check sequence instead of blind restarts

~~~mermaid
flowchart TD
    A["Deployment lacks enough Ready/Available Pods"] --> B["kubectl get / describe deployment"]
    B --> C{"Has new ReplicaSet created Pods?"}
    C -->|No| D["Selector/template, quota, admission, controller, Events"]
    C -->|Yes| E{"Have Pods been assigned to nodes?"}
    E -->|No| F["FailedScheduling, requests, taints, affinity, quota"]
    E -->|Yes| G{"Have containers started?"}
    G -->|No| H["ImagePull, Secret, volume/CSI, CNI, runtime"]
    G -->|Yes| I{"Pods Ready and past minReadySeconds?"}
    I -->|No| J["Probes, crash/OOM, app logs, dependencies"]
    I -->|Yes| K["Check Service/EndpointSlice and actual traffic"]
~~~

### 11.2. Core inspection commands

~~~bash
# Verify correct context, namespace, and Deployment.
kubectl config current-context
kubectl -n demo get deployment catalog-web -o yaml
kubectl -n demo describe deployment catalog-web

# View old/new ReplicaSets and their replica counts.
kubectl -n demo get replicasets -l app=catalog-web -o wide

# View all app Pods, nodes, and statuses.
kubectl -n demo get pods -l app=catalog-web -o wide

# For a failing Pod, use the actual name from above.
kubectl -n demo describe pod TEN_POD_LOI
kubectl -n demo logs TEN_POD_LOI -c web --tail=100
kubectl -n demo logs TEN_POD_LOI -c web --previous --tail=100

# View Events and Service endpoints:
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo get svc catalog-web -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-web -o yaml
~~~

`logs --previous` may be empty if the container has never restarted or logs were pruned. Do not treat absent previous logs as proof the app is healthy; inspect `containerStatuses`, Events, and the Pod lifecycle.

### 11.3. Symptoms and Root-Cause Layers

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Deployment `0/3 Ready`, Pods `Pending` | Insufficient resources, taints, nodeSelector, quota | `describe pod` / `FailedScheduling`, node allocatable |
| New Pod `ImagePullBackOff` | Wrong tag, registry error, missing credentials | Actual image, `imagePullSecrets`, Events |
| New Pod `CrashLoopBackOff` | Entrypoint/app config, dependencies, OOM, liveness | `logs --previous`, exit code, probes, resource metrics |
| Pod `Running` but `0/1 Ready` | Readiness wrong path/port, app not serving | `describe pod`, probe Events, app logs |
| New Pod Ready but not Available | `minReadySeconds` not elapsed, flapping readiness | `get deployment -o yaml`, Pod conditions |
| New ReplicaSet exists without Pods scaling up | Quota/admission, resource conflict, or controller issue | Deployment/ReplicaSet Events, namespace quota |
| Rollout hits `ProgressDeadlineExceeded` | Insufficient progress over deadline | Image/probes/scheduling/config, status; **no auto-rollback** |
| `maxSurge: 1` but new Pod Pending | Insufficient CPU/RAM/IP/quota for surge Pod | Capacity, node autoscaling, requests |
| `rollout undo` finds no revision | History pruned, Deployment lacks old revision | `rollout history`, external release artifacts/manifests |
| Manual scale gets reverted | HPA, GitOps, IaC, or other automation | `get hpa`, field management, controller logs/automation |
| Deployment shows 3 Ready but clients cannot reach it | Service selector/ports, DNS, NetworkPolicy, backend app | Service + EndpointSlice + Pod IP vs. ClusterIP |
| All 3 replicas on a single node | Missing spread/anti-affinity, node availability | `get pods -o wide`, scheduling constraints |
| Sessions/cart lost after rollout | Session stored only in old Pod's RAM/`emptyDir` | Externalize state, app/session design |
| 5xx errors after rollout despite Ready Pods | Version/schema mismatch, draining, downstream, shallow readiness | API compatibility, traces/error rate, graceful shutdown |

### 11.4. Misleading Situations

**Deployment shows enough replicas but not Available.** This could be liveness vs. readiness differences, `minReadySeconds`, or slow app startup. **Do not keep increasing replicas** when the root cause is a bad image or unavailable dependency.

**Old ReplicaSet still exists with 0 Pods.** This is usually normal rollout history. Do not delete it manually just to shorten lists unless you understand `revisionHistoryLimit`.

**New Pods have different IPs.** This is standard Pod lifecycle behavior; Services provide stable logical access. If clients hardcode Pod IPs, the flaw is in client/discovery design.

**New Pods are Ready yet requests still fail.** Readiness probes only check the configured endpoint; inspect business metrics, traces, downstream connections, traffic routing, and schema versions.

**`rollout status` timed out.** That is not necessarily a Kubernetes API error; rollout may continue after the client timeout expires. Check Deployment conditions, RS/Pod/Events to conclude.

**Deleting Pods to "fix" errors** just causes the ReplicaSet to recreate Pods with the **same broken template** if the cause is in image/config. It wastes time and destroys evidence before root cause is identified.

## 12. Designing Safe Rollouts for Stateless Applications

### 12.1. Compatibility While Two Versions Coexist

RollingUpdate can send Service traffic to both v1 and v2 concurrently. Ensure:

- **Backward/forward API compatibility** during version transitions.
- Database migrations following **expand → migrate → contract**, avoiding dropping columns while v1 still uses them.
- Sessions or request state are not stored solely in one Pod's RAM.
- Feature flags/configs have clear transition workflows.
- Bounded client retries and idempotency for operations with side effects.

If two versions strictly cannot coexist, consider `Recreate` or another controlled release mechanism, accepting and communicating the downtime impact.

### 12.2. Capacity Must Account for Surge Pods

With `replicas: 10`, `maxSurge: 25%` can temporarily add up to 3 Pods (rounded up). If each Pod requests 500m CPU and 512Mi RAM, reserve roughly **1.5 CPU and 1.5Gi RAM** extra for surge at the basic container request level, excluding Pod overhead, DaemonSet/node overhead, or other constraints. Insufficient capacity can stall rollouts when `maxUnavailable: 0` is set.

A larger `maxUnavailable` can help rollouts progress under tight capacity, at the cost of reduced serving capacity. Choose values based on SLOs, real load, cluster scaling speed, and warm-up duration.

### 12.3. Spread and Fault Tolerance Across Nodes/Zones

A Deployment does not automatically spread replicas across separate nodes or zones. Consider adding:

- `topologySpreadConstraints` to control distribution across nodes/zones.
- `podAntiAffinity` or other labels/constraints.
- Node autoscaling and adequate capacity across multiple failure domains.

Do not set overly strict hard constraints on a single-node lab cluster; new Pods may stay Pending. Design according to real cluster topology.

### 12.4. PodDisruptionBudget Does Not Replace Deployment Strategy

A **PodDisruptionBudget (PDB)** restricts certain **voluntary disruptions** through the Eviction API (e.g., node drains). A PDB is **not** a tool that directly limits how many Pods a Deployment replaces during a rolling update; Deployment uses `maxSurge`/`maxUnavailable` and its own rules. Do not configure a PDB and assume every rollout is protected against capacity drops.

### 12.5. RBAC, GitOps, and Configuration Fields

Operators need appropriate API permissions to read/patch/update Deployments, ReplicaSets, Pods, and related objects. RBAC restricts **who can modify desired state**; it does not ensure healthy rollouts or filter internal network traffic. With GitOps/IaC, modify manifests in the **source of truth** rather than running manual `kubectl set image` commands that automation will revert.

### 12.6. Monitoring After Rollout Completes

A successful `kubectl rollout status` is a **technical signal**, not proof that all business logic works. Monitor:

| Metric | Why it helps |
| --- | --- |
| Ready/Available replicas | Shows serving replica counts per Kubernetes conditions |
| Request 5xx/timeouts and latency | Detects business errors or Service network issues |
| Container restarts/OOM | Catches crashes and resource exhaustion |
| CPU/memory/queue backlog | Confirms workloads are not overloaded |
| Rollout duration and conditions | Detects stalled progress or exceeded deadlines |
| Dependency health | Separates new-image bugs from DB/queue/registry/CNI/CSI issues |
| Pod placement by node/zone | Assesses fault tolerance |

Above all, rollout correctness must be measured by **real traffic and application behavior**, not merely Running Pod counts.

## 13. Case Study: Updating a 4-Replica API Under Peak Load

Suppose `orders-api` has four Ready Pods behind a Service. Each Pod requests 250m CPU and 256Mi RAM. The team prepares to deploy v2 while handling hundreds of requests per second.

### 13.1. Update Plan

The team selects:

~~~yaml
replicas: 4
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 10
progressDeadlineSeconds: 300
~~~

**Consequence:** The Deployment can temporarily create a fifth Pod, preserve four Available replicas during controller-initiated changes when conditions permit, and only count new Pods Available after 10 continuous seconds of Ready. The cluster needs spare capacity for the surge Pod; if nodes are full, the v2 Pod may stay Pending.

### 13.2. Real-World Issue Encountered

The v2 Pod enters `Running`, but readiness continuously fails because API v2 references a database field that has not been migrated. Under this configuration:

1. ReplicaSet v2 creates the new Pod.
2. The v2 Pod is neither Ready nor Available.
3. The Deployment keeps v1 Pods to preserve serving capacity per `maxUnavailable: 0`.
4. After no progress within the configured threshold, `ProgressDeadlineExceeded` may appear.
5. `rollout status` reports failure, without auto-fixing the migration or rolling back.

### 13.3. Reasonable Response

Do not delete the serving v1 Pods. First, inspect:

~~~bash
kubectl -n demo get deployment orders-api
kubectl -n demo describe deployment orders-api
kubectl -n demo get replicasets -l app=orders-api
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo describe pod TEN_POD_V2
kubectl -n demo logs TEN_POD_V2 -c api --tail=100
~~~

Then:

- Confirm the true cause is a **schema mismatch**, not missing nodes or a bad image.
- Decide whether to apply a backward-compatible migration or roll back the template if the release cannot proceed.
- If rolling back, remember that **already-applied migrations** may not automatically reverse.
- Verify 5xx rates, latency, Ready replica counts, and Service access after recovery.

**Lesson:** Deployment provides controlled Pod replacement, but data compatibility and release quality remain responsibilities of the application and release process.

## 14. Exercises and Self-Check Questions

### Exercise 1 — Trace the Ownership Chain

Deployment `billing-api` has `replicas: 3`. One Pod is deleted while the other two remain Ready. Which component creates the replacement Pod, which selects the node, and which runs the container?

**Answer hint:** Deployment manages the ReplicaSet; the **ReplicaSet controller** detects the missing Pod and creates a new one; the **scheduler** assigns a node; **kubelet/runtime** on that node runs the container. The new Pod does not retain the old Pod's UID or `emptyDir`.

### Exercise 2 — Does Scaling Create a New ReplicaSet?

You change `spec.replicas` of a Deployment from 3 to 6 without changing the Pod template. Will it necessarily create a new ReplicaSet?

**Answer hint:** **No**. Scaling adjusts the Pod count on the current ReplicaSet and generally does not create a new rollout revision/template. Verify with `kubectl get rs` and `rollout history`.

### Exercise 3 — Selector and Template

A Deployment has:

~~~yaml
selector:
  matchLabels:
    app: checkout
template:
  metadata:
    labels:
      app: payments
~~~

What is wrong and how do you fix it?

**Answer hint:** The selector does not match the Pod template labels; the API may reject the manifest. Design matching labels from the start; for an existing `apps/v1` Deployment, do not arbitrarily edit `spec.selector` because it is essentially immutable.

### Exercise 4 — Calculate Surge/Unavailable

A Deployment has `replicas: 7`, `maxSurge: 25%`, `maxUnavailable: 25%`. What are the limits after rounding?

**Answer hint:** `maxSurge = ceil(7×0.25) = 2`; `maxUnavailable = floor(7×0.25) = 1`. The controller may temporarily allow up to roughly **9** total Pods, while the minimum target Available count per strategy is **6**, barring independent failures.

### Exercise 5 — Running but Not Yet Available

A new Pod has been `Running` and `Ready=True` for 2 seconds, and the Deployment has `minReadySeconds: 10`. Should it be counted Available immediately?

**Answer hint:** **No**. The Pod must stay continuously Ready for the configured duration before the Deployment counts it Available.

### Exercise 6 — Does `ProgressDeadlineExceeded` Auto-Rollback?

After image v2 hits `ImagePullBackOff`, the Deployment has condition `Progressing=False`, reason `ProgressDeadlineExceeded`. Should you wait for Kubernetes to automatically revert to v1?

**Answer hint:** **No**. The Deployment reports lack of progress, but does not auto-rollback. Inspect the image, registry, Secrets, and Events; perform a rollback or template fix per approved procedure.

### Exercise 7 — Service Does Not See New Pods

A Deployment already has three v2 Pods, yet Service `catalog` has no Ready endpoints. What do you check?

**Answer hint:** Compare `Service.spec.selector` against Pod labels, readiness/ports, EndpointSlices, whether the app is actually listening, and NetworkPolicies. Having Pods in a Deployment does not mean the Service has serving backends.

### Exercise 8 — Keeping Sessions in RAM

A web API stores shopping carts in a global variable inside the Pod. Rollouts cause users to lose carts even though the Deployment maintains enough Available replicas. Is this a ReplicaSet bug?

**Answer hint:** Not necessarily. Replacing Pods destroys old in-memory state. Externalize session/state or use appropriate data design; rolling updates do not preserve Pod memory.

### Exercise 9 — HPA and Manual Scaling

You run `kubectl scale deployment/api --replicas=10`, yet a few minutes later replicas drop back to 4. What should you inspect?

**Answer hint:** Check HPA, GitOps/IaC, other automation, and `spec.replicas`/managed fields. Another control source likely reconciled back to its desired value; avoid repeatedly scaling manually without identifying the owner.

### Exercise 10 — Old and New Receive Traffic Together

A RollingUpdate has one v1 Pod and two v2 Pods Ready. The Service selects all Pods with `app=api`. Can requests reach v1?

**Answer hint:** **Yes**, as long as v1 remains among eligible backends. Design API/schema compatibility between versions or use an appropriate routing strategy rather than assuming all traffic switches instantly to v2.

### Exercise 11 — Old ReplicaSet with `replicas: 0`

You see three ReplicaSets for the same Deployment, with only the newest holding Pods. Should you delete all old ReplicaSets to save CPU?

**Answer hint:** Do not delete them manually just because they exist. A ReplicaSet with 0 Pods consumes no Pod runtime CPU and serves as useful rollback history; let the Deployment manage cleanup via `revisionHistoryLimit`.

### Exercise 12 — Does PodDisruptionBudget Control RollingUpdate?

A team sets a PDB with `minAvailable: 3` on a 4-replica workload expecting the PDB to cap how many Pods the Deployment replaces during rollout. Is that right?

**Answer hint:** **Not accurately.** PDB primarily governs voluntary disruptions via the Eviction API such as node drains; Deployment rolling updates use `maxSurge`/`maxUnavailable` and their own rules. Configure each layer independently for fault tolerance.

## 15. Stateless Deployment Operational Checklist

Before deployment:

- [ ] Verify **context, namespace, RBAC permissions**, and manifest source of truth.
- [ ] Ensure **selector matches Pod template labels** and does not overlap other controllers.
- [ ] Specify reliable images for the target architecture; production should use tested digests.
- [ ] Include **resource requests/limits** sized for load, not arbitrarily tiny values.
- [ ] Configure readiness, liveness, and startup (if needed) probes matching real endpoints, warm-up, and app behavior.
- [ ] Externalize persistent state out of Pod RAM/`emptyDir`; ensure backups and migrations are in place.
- [ ] Choose `maxSurge`, `maxUnavailable`, `minReadySeconds`, and verify sufficient capacity for rollouts.
- [ ] Verify v1/v2 compatibility during concurrent traffic and ensure graceful shutdown handling.
- [ ] Check Service selector/ports, EndpointSlices, DNS, and network policies.

During and after rollout:

- [ ] Monitor `kubectl rollout status` and exit codes; inspect `rollout history` as needed.
- [ ] Inspect Deployment conditions and which ReplicaSets/Pods run which Pod template.
- [ ] Verify Pod Ready/Available counts, actual images, Events, `restartCount`, error rates, and latency.
- [ ] If stalled, investigate from **Deployment → ReplicaSet → Pod → scheduler/kubelet/app** using evidence.
- [ ] Know which revisions can be rolled back and **rollback limits regarding databases/external configs**.
- [ ] Never manually edit Deployment-owned ReplicaSets or delete Pods en masse to mask symptoms.
- [ ] With HPA/GitOps/IaC, make edits at the **source of truth** to prevent field contention.

## 16. Summary

**A Deployment does not run containers directly.** The Deployment controller manages ReplicaSets; the ReplicaSet controller maintains Pods; the scheduler selects nodes; kubelet and the container runtime run containers. This chain continuously works to bring **actual state** in line with the **desired `spec`**.

Key distinctions:

| Concept | Takeaway |
| --- | --- |
| **Deployment** | Manages **version lifecycle, replica count, and rollouts** for suitable workloads |
| **ReplicaSet** | Maintains the **Pod count** matching a specific template/selector |
| **Pod** | Scheduled unit running containers on a node; has its own UID/IP/lifecycle |
| **RollingUpdate** | Gradually swaps old/new replicas governed by `maxSurge`/`maxUnavailable` and readiness |
| **Scaling** | Changes desired Pod count; **does not necessarily create a new revision** |
| **Rollback** | Restores the Pod template of a retained revision; **does not automatically revert external data** |
| **Stateless** | Replicas can be replaced without losing persistent business state |

When a Deployment is configured properly, Pods can be scaled and replaced, Services give clients a stable logical endpoint, and applications can recover cleanly. When a rollout fails, inspect **Deployment conditions, ReplicaSets, Pod readiness, Events, logs, and node resources** to isolate the issue rather than blindly adding replicas or deleting Pods. This provides the foundation for Service networking, storage, scheduling, RBAC, autoscaling, safe updates, and troubleshooting on real clusters.
