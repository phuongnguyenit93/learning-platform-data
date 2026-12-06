# RollingUpdate, maxSurge, and maxUnavailable

In Kubernetes, changing `Deployment.spec.template` is not merely swapping an image string: the Deployment controller must gradually shift from Pods belonging to the **old ReplicaSet** to Pods belonging to the **new ReplicaSet** while the application continues meeting its committed availability level. The two primary parameters governing this process are **`maxSurge`** (how many extra Pods may temporarily be created) and **`maxUnavailable`** (how many available Pods may be lacking during the update).

This lesson belongs to the **ReplicaSets and Deployments** chapter. When deploying, updating, monitoring, and troubleshooting workloads based on **desired state**, you need to understand RollingUpdate to plan CPU/memory headroom, set readiness requirements, protect Service availability, read rollout status, and know when to pause or roll back.

After this lesson, you will be able to:

- Explain the Deployment → ReplicaSet → Pod relationship during a **RollingUpdate** and distinguish this strategy from **Recreate**.
- Calculate `maxSurge` and `maxUnavailable` limits accurately whether declared as integers or percentages, including their different rounding rules.
- Describe the sequence of scaling up the new ReplicaSet and scaling down the old ReplicaSet, accounting for readiness and `minReadySeconds`.
- Recognize that `Terminating` Pods still consume resources and can cause total observed Pods to exceed the limit computed for non-terminating replicas.
- Practice configuring, triggering, monitoring, pausing, resuming, and rolling back rollouts with `kubectl`.
- Diagnose stalled rollouts caused by capacity shortages, bad images, failing readiness, quotas, scheduling constraints, or incompatible configurations.

## 1. How RollingUpdate Works in a Desired-State System

A Deployment declares the desired replica count and Pod template. The **Deployment controller** typically creates or adjusts **ReplicaSets** corresponding to different Pod templates; each ReplicaSet maintains its own Pods. The scheduler assigns new Pods to nodes; kubelet and the runtime start containers; Pod readiness informs the controller's pacing.

~~~mermaid
flowchart TD
    DEV["Engineer updates Deployment.spec.template"] --> API["kube-apiserver"]
    API --> DC["Deployment controller"]
    DC --> OLD["Old ReplicaSet: version A"]
    DC --> NEW["New ReplicaSet: version B"]
    OLD --> P1["Pods A"]
    NEW --> P2["Pods B"]
    P2 --> S["Scheduler picks node"]
    S --> K["Kubelet pulls image, creates container, runs probes"]
    K --> STATUS["Pod conditions / readiness / availability"]
    STATUS --> DC
    STATUS --> ES["EndpointSlice / Service"]
~~~

The controller continuously observes `spec` and `status` and **reconciles** until reaching the target state or hitting an obstacle. A successful `kubectl apply` only proves the API accepted the request; it does not prove the rollout completed.

### When Does a Deployment Create a New ReplicaSet?

Modifying **`spec.template`** (such as image, env, container resources, Pod labels, annotations, or probes) typically creates a new Pod template revision; the Deployment orchestrates the corresponding ReplicaSet. Modifying only `spec.replicas` normally **scales** existing ReplicaSets without necessarily creating a new ReplicaSet.

`kubectl rollout restart` updates an annotation in the Pod template to request creating new Pods even when the image string stays unchanged. However, **restarting does not prove a fresh image was pulled** if a mutable tag is used alongside caching and specific pull policies.

| Component | Responsibility |
| --- | --- |
| **Deployment** | Declares replicas, strategy, Pod template, and tracks progress/availability |
| **Deployment controller** | Adjusts old/new ReplicaSet replica counts according to RollingUpdate rules and status |
| **ReplicaSet controller** | Creates/deletes Pods to match the replica count assigned to its ReplicaSet |
| **Scheduler** | Selects suitable nodes for new Pods considering requests, affinity, taints, topology, etc. |
| **Kubelet/runtime** | Pulls images, runs containers, executes probes, reports status |
| **EndpointSlice/Service dataplane** | Maintains endpoints and forwards traffic according to cluster networking |

RollingUpdate alone does not automatically produce application-level "zero downtime." Actual availability also depends on probes, replica counts, load capacity, active connections, shutdown handling, and external infrastructure.

## 2. Configuring RollingUpdate in a Deployment

An explicit Deployment configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: rollout-lab
  labels:
    app: checkout
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 180
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
            failureThreshold: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
~~~

Key fields:

| Field | Meaning |
| --- | --- |
| `spec.replicas` | Desired Pods after convergence; may be adjusted by HPA via the Scale API |
| `strategy.type: RollingUpdate` | Updates in waves, interleaving new and old ReplicaSets |
| `maxSurge` | Number of Pods allowed **above desired replicas** during rollout, as an integer or percentage |
| `maxUnavailable` | Maximum number of Pods allowed to be **unavailable** during rollout relative to desired replicas |
| `minReadySeconds` | Seconds a Pod must stay continuously Ready (without crashing) to be counted Available |
| `progressDeadlineSeconds` | Progress wait limit before the Deployment marks the rollout as exceeding its progress deadline |
| `revisionHistoryLimit` | Number of old ReplicaSet revisions retained for inspection/rollback once eligible for cleanup |
| `readinessProbe` | Checks whether a container is ready to receive traffic; drives Pod Ready |
| `terminationGracePeriodSeconds` | Time granted for a Pod to shut down gracefully after a delete request |

If `strategy` is omitted, Deployment uses **RollingUpdate** by default. When RollingUpdate parameters are omitted, the standard default for **both `maxSurge` and `maxUnavailable` is `25%`**. For predictable rollouts, configure them explicitly based on service characteristics.

**Validity:** both values can be non-negative integers or non-negative percentage strings; with RollingUpdate, you cannot set **`maxSurge: 0` and `maxUnavailable: 0`** simultaneously because no progress can be made. With `type: Recreate`, omit both RollingUpdate parameters.

## 3. What Do maxSurge and maxUnavailable Actually Bound?

Let:

- **R** = `spec.replicas` of the Deployment at calculation time.
- **S** = `maxSurge` converted to a Pod count.
- **U** = `maxUnavailable` converted to a Pod count.

Two core RollingUpdate bounds:

\[
\text{Non-terminating replicas managed during rollout} \;\lesssim\; R + S
\]

\[
\text{Minimum target Available Pods during rollout} = R - U
\]

The `\lesssim` symbol reminds us that the formula bounds **controller-orchestrated replicas**, not an absolute physical ceiling on Pod objects visible at every instant: `Terminating` Pods may still exist, and asynchronous controller/node convergence also introduces lag. `R - U` is the availability threshold the controller tries to preserve during strategy steps, **not a guarantee that infrastructure will always preserve that count** if Pods or nodes fail unexpectedly.

### 3.1. maxSurge Determines Headroom for the New Version

With `replicas: 3`, `maxSurge: 1`, the Deployment can temporarily run **up to 4 orchestrated replicas** during rollout (3 desired + 1 surge). The new ReplicaSet can start one Pod before the controller scales down an old Pod, helping preserve serving capacity.

If `maxSurge: 0`, the controller does not proactively create Pods above desired count. It must scale down an old Pod before creating a new one, so `maxUnavailable` must allow at least some unavailability for the rollout to advance.

**Surge counts Pods, not spare CPU/memory.** The new Pod still needs a node from the scheduler plus sufficient quota, IPs, volume attachments, registry access, and physical resources. If a cluster has room for exactly three Pods and no slot for a fourth, `maxSurge: 1` can leave the rollout waiting.

### 3.2. maxUnavailable Determines Allowed Deficit of Available Pods

With `replicas: 3`, `maxUnavailable: 0`, the controller avoids **proactively dropping availability below three** during the rollout. It waits for a new Pod to become **Available** before scaling down an Available old Pod.

With `maxUnavailable: 1`, the system permits dropping to **two Available Pods** during updates per strategy threshold. For a service that needs at least three Pods to carry traffic, a setting of 1 can degrade service even while every Kubernetes operation is valid.

"Unavailable" here relates to workload **Available** status, not simply missing Pod objects or non-Running phases. A Running Pod whose readiness fails is still not Available.

### 3.3. Integers and Percentages

You can write:

~~~yaml
maxSurge: 2
maxUnavailable: 1
~~~

or:

~~~yaml
maxSurge: 25%
maxUnavailable: 25%
~~~

In YAML, `25%` is a string accepted as a percentage; quoting `"25%"` is also valid for clarity. In manifests generated by Helm, Kustomize, or other templating tools, ensure the final rendered field is an integer or percentage string as expected by the API.

**Most common pitfall:** when converting percentages, Kubernetes rounds **`maxSurge` up (ceil)** and rounds **`maxUnavailable` down (floor)**.

### 3.4. Calculation Examples Under Rounding Rules

With both values at `25%`:

| Desired replicas (R) | S = ceil(25% × R) | U = floor(25% × R) | Rollout cap R + S | Minimum Available R − U |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 2 | 1 |
| 2 | 1 | 0 | 3 | 2 |
| 3 | 1 | 0 | 4 | 3 |
| 4 | 1 | 1 | 5 | 3 |
| 5 | 2 | 1 | 7 | 4 |
| 10 | 3 | 2 | 13 | 8 |

Example with `R=3`:

\[
S = \lceil 0.25 \times 3 \rceil = \lceil 0.75 \rceil = 1
\]

\[
U = \lfloor 0.25 \times 3 \rfloor = \lfloor 0.75 \rfloor = 0
\]

Thus, the `25%`/`25%` default with three replicas actually permits **one surge Pod and zero intentional loss of Available Pods**. Yet when scaled to four replicas, the same config yields `U=1`, meaning Available Pods can drop to three. Never assume a percentage translates to the same Pod count across scales.

**HPA shift:** if an HPA changes `spec.replicas` from 3 to 10 mid-rollout, bounds are recomputed from the **new R**. Surge and unavailable caps depend on current desired replicas, not the numbers when the rollout started.

## 4. Step-by-Step Path of a RollingUpdate

Suppose Deployment `checkout` currently has **three version A Pods**, all Available. After updating the Pod template to version B:

~~~text
R = 3, maxSurge = 1, maxUnavailable = 0
Availability rule: minReadySeconds = 10
~~~

Convergence may proceed as follows:

| Stage | ReplicaSet A (old) | ReplicaSet B (new) | Total orchestrated replicas | Minimum Available protected |
| --- | ---: | ---: | ---: | ---: |
| Before rollout | 3 | 0 | 3 | 3 |
| Create first B Pod | 3 | 1 | 4 | 3 |
| First B Available, scale down A | 2 | 1 | 3 | 3 |
| Create next B Pod | 2 | 2 | 4 | 3 |
| Next B Available, scale down A | 1 | 2 | 3 | 3 |
| Create final B Pod | 1 | 3 | 4 | 3 |
| Final B Available, scale down A | 0 | 3 | 3 | 3 |

This is an **illustrative sequence**. The Deployment controller may batch steps or update status at a different cadence depending on readiness, API load, scheduling speed, and ReplicaSet state. Once A Pods are marked for deletion, some A Pods may remain `Terminating`, temporarily making total **observed Pod objects** higher than the table's total column.

~~~mermaid
flowchart TD
    A["3 Pods A Available, 0 Pods B"] --> B["Create 1 Pod B: 3 A + 1 B"]
    B --> C{"B Ready for minReadySeconds?"}
    C -->|"Not yet"| W["Wait / inspect events / status"]
    W --> C
    C -->|"Yes"| D["Scale down 1 Pod A: 2 A + 1 B"]
    D --> E["Create next Pod B"]
    E --> F["Repeat until 0 A + 3 B Available"]
~~~

### Another Case: Zero Surge, One Unavailable Allowed

With:

~~~yaml
replicas: 3
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 0
    maxUnavailable: 1
~~~

The controller scales down one Pod A first, leaving **2 Available**, to make room to create Pod B. Once B becomes Available, it scales down the next A. This lets updates proceed on clusters with no spare slot for a fourth Pod, though during replacement only two Pods remain Available—so verify load capacity and acceptable degradation.

### When New Pods Repeatedly Fail Readiness

With `maxSurge=1`, `maxUnavailable=0`, and three Available A Pods, the controller creates **one** Pod B. If B remains `Ready=False`, the controller will not proactively delete an A Pod holding the three-Available requirement, nor can it create more B Pods because the surge slot is full. The rollout **stalls** while A Pods keep serving. This is intentional availability protection, not necessarily a Deployment controller bug.

## 5. Ready, Available, and minReadySeconds

Similar-looking fields have distinct meanings:

| Object / Field | Meaning |
| --- | --- |
| `Pod.status.phase=Running` | Container may be running; **does not guarantee Ready** |
| `Pod.status.conditions[Ready]=True` | Pod satisfies Pod-level readiness conditions |
| `Deployment.status.readyReplicas` | Number of replicas with Ready Pods |
| `Deployment.status.availableReplicas` | Number of replicas continuously Ready long enough to meet Available criteria |
| `Deployment.status.updatedReplicas` | Number of replicas running the Pod template being rolled out |
| `Deployment.status.replicas` | Number of Pod replicas belonging to the Deployment tracked by the controller |

With `minReadySeconds: 10`, a Pod must stay continuously Ready for **10 seconds** without crashing to be counted Available. If it passes Ready briefly and drops out of readiness, the continuous timer resets. When omitted, `minReadySeconds` defaults to 0, so Available can be recorded as soon as the Pod is Ready.

Example:

~~~text
Pod B just started:        Running=True, Ready=False, Available=False
Readiness passes:          Ready=True, Available still waits minReadySeconds
Continuously Ready >=10s:  Available=True
Then replica A can scale down without exceeding maxUnavailable
~~~

**`readinessProbe` and `minReadySeconds` must reflect application characteristics.** If readiness returns 200 too early, Pods receive traffic before caches warm up or dependencies connect. If readiness is overly strict or coupled to flaky external services, rollouts can stall even while the app process is healthy.

### Why Can Service Errors Still Happen with maxUnavailable=0?

`maxUnavailable=0` constrains **controller actions during rollout**. It cannot guarantee three healthy Pods if a node fails suddenly, a Pod hits OOM, networking drops, or the app stops passing readiness. Moreover, a Pod passing a shallow probe can still fail business requests. Combine Kubernetes status with error rates, latency, and service SLOs.

## 6. Terminating Pods and Resource Headroom

When the controller scales down the old ReplicaSet, Pods enter `Terminating` and are stopped by kubelet per `terminationGracePeriodSeconds`, `preStop` hooks, node state, and cleanup routines. During this window, old containers **can still consume CPU/memory, IPs, volumes, or connections**, even though orchestrated replica count dropped.

For example, with `R=3` and `S=1`, you may observe **more than four Pod objects** if old Pods have not finished terminating while new Pods are already created during rollout. Keep this in mind for quotas, node allocatable capacity, and infrastructure cost. Certain Kubernetes versions/features expose separate terminating replica status fields; verify your cluster's API and feature gates before relying on them.

Operational implications:

- Provision **surge capacity** plus extra buffer if Pods shut down slowly.
- For large images, slow pulls can keep surge Pods occupying CPU/memory/disk longer than expected.
- For apps holding connections, implement graceful shutdown, termination signal handling, and Service endpoint draining.
- For stateful workloads or attach-limited volumes, detach/mount delays can also slow creating new Pods.

**RollingUpdate is not instantaneous container creation/deletion.** Orchestrated replica bounds and when Pods actually release physical resources are two separate things.

## 7. Choosing a Strategy for Application Requirements

| Requirement | Reference configuration | Trade-off |
| --- | --- | --- |
| Keep full Available Pod count during version swap | `maxSurge: 1`, `maxUnavailable: 0` | Needs spare capacity to schedule new Pods; can stall when slots are tight |
| Cluster lacks capacity for extra Pods | `maxSurge: 0`, `maxUnavailable: 1` | Temporarily fewer Available Pods; verify load headroom |
| High-replica workload with spare capacity | `maxSurge: 25%`, `maxUnavailable: 25%` | Faster rollouts with possible availability dip; Pod count scales with R |
| Small replica count needing continuous serving | `replicas >= 2`, `maxUnavailable: 0`, adequate surge | Works only when Pods become Ready and infra handles load; app-level gaps still possible |
| App cannot run two versions concurrently | Consider `strategy.type: Recreate`, or compatible migration process | Recreate typically introduces a service outage between old and new versions |

### Recreate vs. RollingUpdate

`Recreate` aims to terminate old-version Pods before creating new-version Pods under controller rules. It fits certain apps that cannot tolerate two versions running concurrently, at the cost of availability gaps. Never configure `maxSurge`/`maxUnavailable` with `Recreate`.

For breaking database schemas, protocols, or event formats, even RollingUpdate with `maxUnavailable=0` will not help if versions A and B are **incompatible side by side**. Design phased backward-compatible migrations or choose an appropriate deployment strategy.

### How Does maxUnavailable Relate to a PDB?

A **PodDisruptionBudget (PDB)** primarily regulates **voluntary evictions** via the Eviction API (such as `kubectl drain`), protecting availability during node maintenance. `maxUnavailable` on a Deployment is that Deployment's **rolling update** parameter. A PDB **does not directly restrict the Deployment controller from scaling/deleting Pods during a rollout**, though Pods unavailable during a rollout can affect how the PDB computes `disruptionsAllowed`.

Do not add a PDB expecting it to rescue a risky RollingUpdate configuration; configure both mechanisms appropriately for their respective scopes.

## 8. Hands-On: Observing RollingUpdate with 3 Replicas

### 8.1. Lab prerequisites and manifest

You need a test cluster with `kubectl`, permissions to create namespaces/Deployments/Services, and capacity for at least four small Nginx Pods. Steps use a dedicated **`rollout-lab`** namespace and never touch production workloads.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace rollout-lab
~~~

Save the following manifest as `web-rollout.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rollout-lab
  labels:
    app: rollout-web
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 120
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-web
  template:
    metadata:
      labels:
        app: rollout-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 3
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rollout-lab
spec:
  selector:
    app: rollout-web
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

`nginx:stable-alpine` is a convenient lab tag, **not a digest-pinned image**. Production should verify artifacts, pin images by digest, and follow registry policies.

Deploy and wait initially:

~~~bash
kubectl apply -f web-rollout.yaml
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get deployments,replicasets,pods -l app=rollout-web -o wide
kubectl -n rollout-lab get service web
~~~

Expectation: the Deployment reaches three Ready Pods, then Available after `minReadySeconds=10`. If it times out due to registry, missing node capacity, or quotas, inspect `describe deployment/pod` before continuing.

### 8.2. Record desired state, status, and strategy

~~~bash
kubectl -n rollout-lab get deployment web -o yaml
kubectl -n rollout-lab describe deployment web
kubectl -n rollout-lab get deployment web \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,REPLICAS:.status.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
~~~

Inspect `spec.strategy`, `spec.minReadySeconds`, `spec.progressDeadlineSeconds`, `metadata.generation`, `status.observedGeneration`, and `status.conditions`.

### 8.3. Trigger RollingUpdate and watch old/new ReplicaSets

In terminal 1, watch:

~~~bash
kubectl -n rollout-lab get deployments,replicasets,pods -l app=rollout-web -w
~~~

In terminal 2:

~~~bash
kubectl -n rollout-lab rollout restart deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab get replicasets -l app=rollout-web
~~~

`rollout restart` edits an annotation in `spec.template`, causing the Deployment to create/adjust a new ReplicaSet revision. You will see a new Pod appear, pass Ready, wait `minReadySeconds`, and old Pods scale down progressively. In the watch terminal, press `Ctrl+C` when finished.

**Observations to note:**

1. Old and new ReplicaSets coexist during the rollout.
2. Total orchestrated non-terminating replicas stay within `R + maxSurge = 4`.
3. The controller works to keep at least `R − maxUnavailable = 3` Available Pods.
4. Pods marked for deletion may linger in `Terminating` and appear in listings, so total Pod objects at a moment can exceed 4.
5. Once complete, the new ReplicaSet holds three replicas and the old ReplicaSet scales to 0 replicas, retained per `revisionHistoryLimit`.

### 8.4. Inspect progress with JSONPath and events

~~~bash
kubectl -n rollout-lab get deployment web \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\t"}{.status.updatedReplicas}{"\t"}{.status.readyReplicas}{"\t"}{.status.availableReplicas}{"\n"}'

kubectl -n rollout-lab get events --sort-by=.lastTimestamp
kubectl -n rollout-lab get endpointslices -l kubernetes.io/service-name=web
~~~

`observedGeneration` catching up to `generation` indicates the controller observed the new spec; **it does not prove new Pods are Available**. Read replica counts, conditions, and rollout status before concluding. EndpointSlices show ready endpoints per Service logic, not end-to-end request success rates.

## 9. Extended Lab: Intentionally Stalling a Rollout via Readiness

The goal is to prove `maxSurge=1` and `maxUnavailable=0` protect old Pods while new Pods fail readiness. Run only in the `rollout-lab` namespace you just created.

### 9.1. Create a new template with a broken readiness probe

Once the Deployment is stable, use a **JSON Patch** to change the probe path from `/` to a nonexistent Nginx path:

~~~bash
# Bash/Unix shell syntax; intentionally creates a failing rollout to observe.
kubectl -n rollout-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-found-for-training"}]'
~~~

Because this modifies `spec.template`, it creates a corresponding revision/ReplicaSet. New Pods typically show `phase=Running` yet `Ready=False` because `readinessProbe` receives HTTP 404. The controller can create only one new Pod in the surge slot and cannot proactively drop old Pods keeping three Available per `maxUnavailable=0`.

### 9.2. Observe the stalled symptoms

~~~bash
kubectl -n rollout-lab get deployment,replicaset,pods -l app=rollout-web -o wide
kubectl -n rollout-lab describe deployment web
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
kubectl -n rollout-lab rollout status deployment/web --timeout=45s
~~~

`rollout status --timeout=45s` exits with a **client-side timeout error** because the rollout has not finished. That differs from **`progressDeadlineSeconds: 120`**: after sufficient lack of progress per controller logic, the Deployment sets `Progressing=False` with reason **`ProgressDeadlineExceeded`**. Depending on timing and events, the deadline condition might not appear yet within the first 45 seconds.

**Deployment does not automatically roll back just because `ProgressDeadlineExceeded` appears.** The controller keeps reconciling, and operators or external automation must alert or initiate a rollback if desired.

### 9.3. Recover by fixing the desired state

Restore the readiness probe path in the Pod template:

~~~bash
kubectl -n rollout-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/"}]'

kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get deployments,replicasets,pods -l app=rollout-web
~~~

Once new Pods pass readiness, the controller converges on the current template. If an earlier revision matched the restored template, the Deployment may reuse that ReplicaSet rather than creating a brand-new one. If capacity/image/network issues also exist, fix those causes too; fixing the probe alone will not suffice.

**Do not delete healthy old Pods just to "unblock" a failing rollout.** With `maxUnavailable=0`, preserving availability while you repair the template is the whole point.

### 9.4. Clean up the lab environment

~~~bash
kubectl delete namespace rollout-lab
~~~

Run this only when certain the namespace was created strictly for this lab and holds no resources or data to keep. It deletes all namespaced resources inside.

## 10. Rollout Controls: Pause, Resume, Undo, and Scaling

### 10.1. Pause and resume

When batching multiple template changes into a single revision or pausing during investigation:

~~~bash
kubectl -n <NAMESPACE> rollout pause deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> -o yaml
kubectl -n <NAMESPACE> rollout resume deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

Pausing instructs the Deployment controller to hold off processing subsequent template updates; scaling `spec.replicas` may still take effect. Do not treat pause as freezing all Pods or blocking node failures, image pulls, kubelet restarts, or external controller changes.

### 10.2. Undo and rollback limitations

~~~bash
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout undo deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

`rollout undo` restores a previous revision's Pod template if history remains. It **does not** reverse database migrations, external side effects, queue messages, or API incompatibility. With mutable image tags, an old revision may not even pull the exact old binary; use verified image digests and retain artifacts long enough.

If a Deployment is paused, resume per workflow before expecting progress/undo to execute. Rollback availability also depends on ReplicaSet history and `revisionHistoryLimit`.

### 10.3. Scaling mid-rollout

When changing replica count during an active rollout, the Deployment distributes scale across active ReplicaSets via **proportional scaling** to preserve the ratio between old and new versions. Therefore, an HPA or `kubectl scale` modifying `spec.replicas` shifts both total Pods and `maxSurge`/`maxUnavailable` thresholds mid-update.

~~~bash
kubectl -n <NAMESPACE> get hpa
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> \
  -o jsonpath='{.spec.replicas}{"\n"}'
~~~

If a Deployment has an HPA, manual scaling will soon be overwritten by HPA calculations. In production, clarify replica ownership before intervening.

## 11. Monitoring Rollout Status and Completion Criteria

Quick inspection commands:

~~~bash
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,REPLICAS:.status.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'

kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

| Field / Condition | What to understand |
| --- | --- |
| `metadata.generation` | Spec change generation on the object |
| `status.observedGeneration` | Generation observed by the Deployment controller |
| `status.updatedReplicas` | Replicas running the new Pod template |
| `status.readyReplicas` | Replicas with Ready Pods |
| `status.availableReplicas` | Replicas Available per readiness and `minReadySeconds` |
| `status.unavailableReplicas` | Replicas lacking availability as reported by controller status |
| `Progressing` | Whether the Deployment is progressing or exceeded its progress deadline |
| `Available` | Whether availability meets Deployment requirements |

A Deployment rollout is typically considered complete when the controller has observed the new spec, updated replicas equal desired, no old replicas remain active, and required replicas are Available. `kubectl rollout status` waits on Kubernetes' assessment; **never rely solely on `updatedReplicas=replicas`** if new Pods are not yet Ready/Available.

### `progressDeadlineSeconds` Is Not an Auto-Rollback Mechanism

With `progressDeadlineSeconds`, Kubernetes sets a condition when a rollout stalls too long. Reason `ProgressDeadlineExceeded` enables monitoring and automation to detect stalled releases. The Deployment controller itself **never auto-rolls back** on this condition. Maintain a runbook specifying when to wait, patch manifests, run `rollout undo`, or fix infrastructure.

### `revisionHistoryLimit` Also Has Limits

`revisionHistoryLimit` caps old ReplicaSets retained for inspection/rollback, though cleanup awaits eligible ReplicaSets and rollout completion. Lower limits shrink rollback options; higher limits keep more metadata. Choose based on rollback needs and GitOps/CI/CD practices.

## 12. Troubleshooting RollingUpdate Along the Dependency Chain

Do not look solely at the `READY` column in `get pods` and blame the controller. Trace from **Deployment desired state → ReplicaSet → Pod → node/runtime/network/volume**:

~~~bash
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> get replicasets -o wide
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

| Symptom | Layer to inspect | Remediation hints |
| --- | --- | --- |
| New ReplicaSet creates no Pods despite surge room | Controller events, quota, admission, RBAC, `spec.selector` | Fix Pod creation, quota, or admission errors; avoid editing Deployment-owned ReplicaSets directly |
| New Pod `Pending`, `FailedScheduling` | CPU/memory requests, nodes, taints, affinity, PV topology | Add capacity or adjust scheduling constraints with justification |
| New Pod `ImagePullBackOff` | Image tag/digest, registry credentials, node→registry network | Fix image/Secret/CA/registry policy at source |
| New Pod `Running` yet not Ready | Readiness probe, app, dependencies, custom readiness gates | Fix endpoint/port/config; inspect container logs |
| Pod Ready yet not Available | `minReadySeconds` and continuous Ready duration | Wait out valid duration or adjust value for real needs |
| New Pod `CrashLoopBackOff` | `lastState.terminated`, `logs --previous`, startup/liveness, OOM | Fix app bug/image/config/resources |
| New Pod cannot be created due to surge capacity shortage | `maxSurge`, requests, quota/node allocatable | Add nodes/capacity or evaluate surge 0 with suitable unavailable |
| Rollout stuck at 3 old Pods + 1 unready new Pod | `maxUnavailable=0`, surge exhausted, B readiness fails | Keep old Pods serving; fix new template |
| `ProgressDeadlineExceeded` | Deployment conditions, readiness/scheduling/events | Fix root cause or roll back per runbook; Kubernetes does not auto-rollback |
| Observed Pod count exceeds `R+S` | `Terminating` Pods? Long cleanup/grace period? | Check `deletionTimestamp` and terminating Pods; measure real resource usage |
| HPA changes replicas mid-rollout | HPA target/metrics and `spec.replicas` | Coordinate autoscaling and check capacity for new R |
| Service has few endpoints despite existing Pods | Pod Ready, Service selector, EndpointSlices, dataplane | Check readiness and routing; do not just count Pods |

### Practical Diagnostic Sequence

1. **Confirm context/namespace**, Deployment name, template image/digest, and R/S/U.
2. **Compute bounds from current desired replicas**, including percentage rounding.
3. **Read `updatedReplicas`, `readyReplicas`, `availableReplicas`**, and conditions, comparing against `metadata.generation`.
4. **Inspect old/new ReplicaSets** to see current scale rather than guessing from Pod names.
5. **Inspect new Pods**: Pending, waiting reason, readiness, `imageID`, node, and Events.
6. **Check capacity and terminating Pods**, including requests, quotas, PDBs during drains, and shutdown duration.
7. **Fix desired state via Deployment/GitOps**, never by patching individual Pods expecting changes to stick.
8. **Verify convergence** via rollout status, endpoint readiness, and application metrics.

### When Readiness Is Unreliable

If a Pod reports Ready too early and immediately serves HTTP 5xx, the controller may scale down old Pods based on passing readiness, breaking traffic despite `maxUnavailable=0`. Design readiness probes that reflect real serving capability, pair `minReadySeconds` with warm-up, and maintain SLO alerts and rollback plans. RollingUpdate parameters and health checks must be designed together.

## 13. Safe Operational Principles

1. **Size rollout headroom:** compute `R + ceil(maxSurge%)`, accounting for resource requests/limits, quotas, IPs, volumes, and `Terminating` Pod overhead.
2. **Derive availability limits from load requirements:** decide minimum replicas needed to handle traffic before choosing `maxUnavailable`. Percentages produce different Pod counts as R scales.
3. **Use image digests in production:** mutable tags can be overwritten; template rollouts still depend on deterministic, retained registry artifacts.
4. **Align probes with app behavior:** readiness shields unready Pods from traffic; `minReadySeconds` avoids counting transient Ready spikes as stable Available replicas.
5. **Roll out backward-compatible schema changes:** RollingUpdate interleaves A and B; when versions cannot coexist, use phased migrations or another strategy.
6. **Monitor outside Kubernetes:** error rates, latency, saturation, throughput, and dependency health determine whether the service is truly healthy.
7. **Maintain a stop/rollback runbook:** `ProgressDeadlineExceeded` is only a signal; rollback requires explicit action or automation protecting data and compatibility.
8. **Separate PDB and RollingUpdate roles:** PDBs regulate evictions; `maxUnavailable` paces Deployment updates; HPA can alter R mid-rollout.
9. **Modify at the source of truth:** in GitOps/Helm workflows, edit repositories/values instead of running `kubectl patch` on production clusters only to be overwritten on sync.
10. **Enforce least privilege:** observers only need RBAC read access to Deployments/ReplicaSets/Pods/Events; update/delete permissions belong strictly to authorized roles.

## 14. Self-Check Questions

**1. A Deployment has 3 replicas, `maxSurge=25%`, `maxUnavailable=25%`. What are the bounds?**  
Surge `ceil(0.25×3)=1`, unavailable `floor(0.25×3)=0`. The controller can orchestrate up to 4 non-terminating replicas and aims to preserve 3 Available during rollout per strategy.

**2. A Deployment has 10 replicas with both settings at 25%.**  
Surge `ceil(2.5)=3`; unavailable `floor(2.5)=2`. Rollout cap is 13 replicas and minimum Available is 8 per strategy.

**3. Are `maxSurge: 0`, `maxUnavailable: 0` valid?**  
No. Setting both to 0 leaves RollingUpdate with no way to create new Pods or scale down old Pods to make progress.

**4. `replicas=3`, `maxSurge=1`, `maxUnavailable=0`; new Pod B is Running but fails readiness. Why haven't old Pods A been scaled down?**  
Because B is not Available and the controller avoids dropping below three Available Pods. The surge slot is occupied; fix readiness or whatever prevents B from becoming ready.

**5. A new Pod has `Ready=True`, yet `availableReplicas` has not increased—why?**  
`minReadySeconds` may not have elapsed continuously yet, or the controller has not updated status yet.

**6. Why might 5 Pods be visible when `replicas=3` and `maxSurge=1`?**  
One or more old Pods may still be `Terminating` and visible; strategy bounds are not a strict cap on all existing Pod objects.

**7. Does `ProgressDeadlineExceeded` cause the Deployment to auto-rollback?**  
No. It is a condition indicating the progress deadline passed. Follow a runbook or external automation to fix or roll back.

**8. If HPA scales R from 3 to 8 mid-rollout, does `surge=1` stay fixed?**  
Not necessarily. When `maxSurge` is a percentage, Kubernetes computes bounds from current `spec.replicas`; changing R changes the limits.

**9. Does a PDB `minAvailable` prevent a Deployment rollout from dropping Pod count?**  
PDB primarily governs voluntary evictions via the Eviction API; it does not directly constrain Deployment controller rollout pacing. Configure `maxUnavailable` and readiness separately.

**10. Why does a successful `rollout status` still not guarantee zero user errors?**  
Kubernetes evaluates replicas and conditions using probes/status; probes might miss request bugs, dependency failures, or high latency. Check real SLOs and metrics.

## 15. Cheat Sheet and References

| Item to remember | Summary |
| --- | --- |
| RollingUpdate defaults | `maxSurge=25%`, `maxUnavailable=25%` |
| Percentage `maxSurge` rounding | **Rounded up** |
| Percentage `maxUnavailable` rounding | **Rounded down** |
| Orchestrated surge replica cap | `R + S`, excluding `Terminating` Pods as a hard physical ceiling |
| Minimum Available Pods per strategy | `R − U` |
| Read current image/template | `kubectl get deployment <NAME> -o yaml` |
| Inspect old/new ReplicaSets | `kubectl get rs -l app=<LABEL>` |
| Watch rollout progress | `kubectl rollout status deployment/<NAME>` |
| View revisions | `kubectl rollout history deployment/<NAME>` |
| Intentional restart | `kubectl rollout restart deployment/<NAME>` |
| Pause / resume | `kubectl rollout pause` / `kubectl rollout resume` |
| Restore old Pod template | `kubectl rollout undo deployment/<NAME>` |
| Inspect errors | `kubectl describe deployment`, `describe pod`, `get events` |

Official references to verify against your cluster version:

- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — RollingUpdate, maxSurge, maxUnavailable, rollouts, and conditions.
- [Update a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment) — transition mechanics between old and new ReplicaSets.
- [Performing a Rolling Update](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/) — hands-on application updates.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — readiness signals driving progress.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod Ready, termination, and status.
- [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — distinguishing voluntary eviction/PDBs from rollout behavior.

**Key takeaway:** RollingUpdate paces transitions between old and new ReplicaSets. `maxSurge` governs how many temporary extra Pods can be added, `maxUnavailable` governs how much availability deficit the controller may introduce, and `readinessProbe` plus `minReadySeconds` determine when new Pods count as Available. Safe rollouts require proper percentage calculations and capacity headroom, accounting for `Terminating` Pods, monitoring conditions, and pairing Kubernetes signals with real service health.
