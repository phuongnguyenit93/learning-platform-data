# MinReadySeconds, progressDeadlineSeconds, and Identifying Stalled Rollouts

Suppose you update an API from v1 to v2 using a Kubernetes Deployment. The v2 Pods have appeared and one Pod even displays `Running`, yet the Deployment still has not reported rollout success. A few minutes later, `kubectl rollout status` times out. Is the application broken, or do you just need to wait longer? Should you raise the timeout, restart Pods, or roll back immediately?

To answer, you must distinguish **running Pods**, **ready Pods**, **Pods stable enough to be counted available**, and **whether the Deployment is still making progress**. Two key Deployment configuration fields govern this:

- **`spec.minReadySeconds`:** how long a new Pod must remain continuously Ready before being counted *Available*.
- **`spec.progressDeadlineSeconds`:** the maximum duration a Deployment can go **without recording rollout progress** before the controller sets `Progressing=False` with reason `ProgressDeadlineExceeded`.

Neither field makes the application healthier by itself, nor replaces readiness probes or rollback mechanisms. They help Kubernetes **evaluate rollout progress under the desired-state model** and help operators spot troubled updates. This lesson belongs to the **ReplicaSets and Deployments** chapter in the Kubernetes operational journey covering Pods, Services, networking, storage, scheduling, RBAC, and autoscaling.

After this lesson, you will be able to read `READY`, `UP-TO-DATE`, `AVAILABLE`, and Deployment conditions accurately, determine whether a rollout is advancing or stalled, and practice investigating and recovering a broken update with `kubectl` without touching production workloads.

## 1. What Is the Deployment Trying to Maintain?

A **Deployment** declares the desired state for a replicated—typically stateless—application: Pod count, Pod template, and update strategy. The Deployment drives **ReplicaSets**, while ReplicaSets maintain Pods matching the template and selector; the scheduler picks nodes and kubelet runs containers.

~~~mermaid
flowchart TD
    D["Deployment: replicas=3<br/>template v2"] --> RS2["New ReplicaSet: v2"]
    D --> RS1["Old ReplicaSet: v1"]
    RS1 --> P1["Pod v1 A"]
    RS1 --> P2["Pod v1 B"]
    RS2 --> P3["Pod v2 C"]
    RS2 --> P4["Pod v2 D"]
    P3 --> R["Ready?"]
    R --> T["Ready for minReadySeconds?"]
    T --> AV["Counted as Available"]
~~~

When the Pod template changes (e.g., image, environment variables, or liveness/readiness probes), the Deployment typically creates a **new ReplicaSet**, gradually scaling up the new ReplicaSet and scaling down the old ReplicaSet under RollingUpdate. To reach the desired state, new Pods must meet readiness/availability criteria before the rollout is considered complete.

Three distinct status layers to separate:

| Layer | Question answered | Example |
| --- | --- | --- |
| **Container / Pod** | Is the Pod scheduled, is the container running, is readiness passing? | `Running` yet `0/1 Ready` |
| **ReplicaSet / Deployment** | How many replicas are up-to-date, Ready, or Available? | `updatedReplicas=2`, `availableReplicas=1` |
| **Rollout progress** | Has the Deployment recorded progress recently? | `Progressing=False`, `ProgressDeadlineExceeded` |

A **Service** is the access layer to eligible endpoints; it creates neither Deployments nor Pods, nor does it evaluate `minReadySeconds`. A Ready Pod can be added to Service endpoints before `minReadySeconds` elapses because **Pod readiness and Deployment Available criteria serve different purposes**.

## 2. Distinguishing Running, Ready, and Available

### 2.1. Running Does Not Mean Ready

Pod phase `Running` means the Pod was assigned to a node and all containers were created, with at least one container running or in the process of starting/restarting per API definition. It does **not** verify that the app can serve HTTP or finished initializing data.

Example of an API whose process is running before connecting to its database:

~~~text
Pod phase: Running
Containers: Running
Ready condition: False
Deployment availableReplicas: does not count this Pod yet
~~~

A **readiness probe** lets kubelet check whether a container is ready to receive traffic. When a container is unready and related conditions are unmet, the Pod is not Ready. Readiness governs Service endpoint eligibility without directly restarting containers; liveness and startup probes serve different roles.

### 2.2. Ready Still May Not Mean Available

When a Deployment sets `minReadySeconds: 20`, a Pod must stay **continuously Ready for at least 20 seconds** to count as Available. If readiness fails at second 18, the continuous Ready streak breaks; the Pod must recover and sustain the full required duration.

~~~text
New Pod created
      |
      v
Container Running
      |
      v
Readiness probe passes → Pod Ready
      |
      |  Continuously Ready for minReadySeconds
      v
Pod counted Available in Deployment
~~~

| Hypothetical time | Pod readiness | Satisfies minReadySeconds=20? | Counted Available? |
| --- | --- | --- | --- |
| Second 0 | Not Ready | Not yet | No |
| Second 8 | Becomes Ready | Not yet | No |
| Second 19 | Still Ready | Only 11 continuous seconds | No |
| Second 25 | Readiness fails | Ready streak interrupted | No |
| Second 30 | Ready again | New streak starts | No |
| Second 50 onward | Still Ready | 20 continuous seconds met | Eligible to count Available |

This timeline is **illustrative**, not a fixed metric or instantaneous controller clock. Kubelet, probes, and reconciliation loops update status asynchronously.

### 2.3. minReadySeconds Is a Stability Filter, Not a Probe

`minReadySeconds` **does not execute HTTP checks**, ping databases, or determine business correctness. It only requires the Ready state to remain stable for a set period.

To use it effectively:

- Design a **meaningful readiness probe**: succeed only when the replica can accept work.
- If the app has a long startup, configure a **startup probe** (if suitable) so the liveness probe does not kill the container prematurely.
- Use `minReadySeconds` to avoid counting a newly Ready Pod that might flap immediately.
- Monitor request errors, latency, and business metrics. A continuously Ready Pod can still serve logic bugs or overload downstream systems.

## 3. Configuring minReadySeconds

The field sits at **`Deployment.spec.minReadySeconds`**, not under `spec.template.spec` or inside a container spec.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  minReadySeconds: 20
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: example.invalid/company/checkout-api:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
~~~

This manifest is a **structural illustration**: `example.invalid` is not a deployable real image. To apply it, substitute an image listening on port 8080 with `/readyz`, plus resource requests/limits and operational policies.

Properties:

| Attribute | Meaning |
| --- | --- |
| Location | `spec.minReadySeconds` on Deployment |
| Default value | `0` seconds |
| Valid range | Non-negative integer |
| `0` | Pods can count Available immediately upon Ready per status updates |
| `20` | Must stay continuously Ready for at least 20 seconds before counting Available |
| Impact | Affects `availableReplicas`, availability conditions, and rollout pacing |
| No direct impact | Does not fix failing readiness, restart containers, or add replicas |

### 3.1. Is a Larger minReadySeconds Always Better?

Not necessarily. For stable applications, an overly large value forces new Pods to wait a long time before the rollout can scale down old ReplicaSets or finish. That lengthens updates and keeps extra surge Pods consuming resources longer.

Conversely, too small a value can count a Pod Available right after its first Ready check even if the app tends to flap seconds later.

Choose a value based on:

1. Startup time and cache/connection-pool warm-up.
2. Readiness stability once a new Pod receives traffic.
3. Fault tolerance and remaining serving replicas.
4. Update speed requirements versus risk appetite.
5. Rollout tests under controlled load.

Never use `minReadySeconds` to mask a readiness probe that reports Ready prematurely. When Ready Pods still fail requests, **fix the probe and application** first before tuning stability delays.

## 4. What Does progressDeadlineSeconds Measure?

`spec.progressDeadlineSeconds` defines how many seconds a Deployment may make **no progress** before the controller marks the rollout as exceeding its progress deadline.

**The default is 600 seconds** when omitted. Its value must be **strictly greater than `minReadySeconds`**; Kubernetes enforces this constraint. Example:

~~~yaml
spec:
  minReadySeconds: 20
  progressDeadlineSeconds: 180
~~~

With this setup:

- Pods must stay continuously Ready for 20 seconds to count Available.
- If the Deployment makes no controller-recognized progress for 180 seconds, it may be marked `ProgressDeadlineExceeded`.
- Do not interpret this as "the whole rollout must finish within 180 seconds of `apply`": **the deadline measures stalled intervals**, so a rollout can take longer overall whenever progress milestones continue occurring.

### 4.1. What Does Kubernetes Count as Progress?

Typical actions the Deployment controller counts as rollout progress include:

- Creating a **new ReplicaSet** for the new Pod template.
- **Scaling up** the new ReplicaSet.
- **Scaling down** old ReplicaSets.
- New Pods becoming **Ready or Available** during the update.

Not every Event or counter change represents meaningful progress. If containers keep crashing and kubelet keeps restarting them without new replicas becoming Ready/Available, the rollout can still stall.

### 4.2. A Deadline Does Not Replace Monitoring or Auto-Rollback

When the deadline expires, the Deployment controller typically sets:

~~~yaml
status:
  conditions:
    - type: Progressing
      status: "False"
      reason: ProgressDeadlineExceeded
      message: Deployment "checkout-api" has timed out progressing.
~~~

This is a **structural status example**, not the sole output or exact phrasing. The two critical fields are:

- `type: Progressing`, `status: "False"`.
- `reason: ProgressDeadlineExceeded`.

**The controller only reports that the rollout failed to progress on time; it does not automatically roll the Deployment back to the old image.** Humans or external automation must monitor the condition, investigate root cause, and decide whether to roll back, fix config, or keep waiting per runbook.

### 4.3. Do Not Confuse Progress Deadline with kubectl Timeout

| Setting | Where? | Used by? | What timeout means |
| --- | --- | --- | --- |
| `spec.progressDeadlineSeconds: 180` | Deployment API object | Deployment controller | No recorded progress within deadline; may mark `ProgressDeadlineExceeded` |
| `kubectl rollout status ... --timeout=60s` | Flag on one `kubectl` call | `kubectl` client | Watch command exited because **client waited past 60s**; does not prove controller marked failure |
| `kubectl --request-timeout=10s ...` | Client/API request flag | Kubernetes client | A single API HTTP request timed out; does not mean rollout stalled |
| `spec.minReadySeconds: 20` | Deployment API object | Deployment controller | Pods must stay stably Ready 20s before counting Available |

For instance, `kubectl rollout status deployment/web --timeout=15s` may time out on the client simply because a Pod is midway through its 20-second `minReadySeconds` stability window while the Deployment progresses normally. **Never roll back solely because a short CLI command timed out.**

### 4.4. Paused Deployments and Deadlines

When a Deployment is **paused** to batch multiple Pod template edits, the controller **does not evaluate the progress deadline as it does for an active rollout**. Therefore, remaining paused for a long time does not trigger a deadline failure.

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT \
  -o jsonpath='{.spec.paused}{"\n"}'
~~~

If `true`, check why it was paused in your team's change workflow. `rollout resume` lets the Deployment proceed, so run it only after reviewing the planned edits and impact. **Never automatically resume a Deployment someone else intentionally paused.**

## 5. Reading kubectl get deployment Columns Accurately

Example:

~~~text
NAME             READY   UP-TO-DATE   AVAILABLE   AGE
rollout-demo     2/3     3            2           2m
~~~

Never read `UP-TO-DATE=3` as "all three Pods are serving traffic." Each column means something distinct:

| Column | How to interpret | Common trap |
| --- | --- | --- |
| `READY 2/3` | Two Ready replicas out of three desired replicas in aggregated status | Ignoring why the remaining replica is not Ready |
| `UP-TO-DATE 3` | Three replicas match the Deployment's current Pod template (updated), not necessarily Ready | Equating updated count with healthy count |
| `AVAILABLE 2` | Two replicas count Available per continuous readiness and controller criteria | Treating newly Ready Pods as immediately Available when `minReadySeconds > 0` |
| `AGE 2m` | Age of the Deployment object | Does not directly reflect when the latest rollout started |

Numbers can shift between `kubectl` runs due to asynchronous reconciliation, and total actual Pods can temporarily exceed `spec.replicas` during RollingUpdate because of `maxSurge` or terminating Pods.

### 5.1. Inspecting detailed status via JSONPath

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT \
  -o jsonpath='{.spec.replicas}{" desired\n"}{.status.replicas}{" current\n"}{.status.updatedReplicas}{" updated\n"}{.status.readyReplicas}{" ready\n"}{.status.availableReplicas}{" available\n"}'
~~~

Depending on timing, a `status` field may be unset and print blank in JSONPath. Always combine with `kubectl describe deployment` to read Events and Conditions.

### 5.2. Progressing and Available Conditions

~~~bash
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
~~~

Key conditions:

| Condition | Common Status / Reason | What to understand |
| --- | --- | --- |
| `Progressing=True` | `NewReplicaSetCreated`, `ReplicaSetUpdated` | Recorded a rollout progress milestone |
| `Progressing=True` | `NewReplicaSetAvailable` | Rollout may be complete once template state and availability meet criteria |
| `Progressing=False` | `ProgressDeadlineExceeded` | Controller detected lack of progress beyond deadline |
| `Available=True` | `MinimumReplicasAvailable` | Available replicas meet minimum threshold per strategy |
| `Available=False` | `MinimumReplicasUnavailable` | Not enough available replicas per threshold |

**`Available=True` does not mean "v2 rollout finished."** The Deployment may still have enough v1 Pods available while v2 Pods are failing. Inspect `updatedReplicas`, `availableReplicas`, ReplicaSets, and `Progressing` together.

### 5.3. Inspecting ReplicaSets and Pods

~~~bash
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Cross-check:

1. **Which ReplicaSet is new?** Check Pod template/image and revision.
2. **Does the old ReplicaSet still hold replicas?** Old Pods may still keep serving during rollout.
3. **Are new Pods `Pending`, `ContainerCreating`, `ImagePullBackOff`, `CrashLoopBackOff`, or `Running/NotReady`?**
4. **Has the readiness probe passed, and for how long?**
5. **Does the cluster have headroom to create the surge Pod?**

Never look at just one "newer-looking" Pod to draw conclusions; the controller evaluates the whole replica set.

## 6. How RollingUpdate Decides Whether a Rollout Can Proceed

Two RollingUpdate parameters govern how many Pods are added/replaced at a time:

- **`maxSurge`:** Pods allowed above `spec.replicas` during rollout.
- **`maxUnavailable`:** replicas allowed to be unavailable relative to `spec.replicas` during rollout.

Values can be integers or percentages. With percentages, `maxSurge` rounds **up** and `maxUnavailable` rounds **down**. Both cannot be 0 simultaneously.

Example:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 15
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Here, the Deployment can temporarily spin up a fourth Pod while keeping at least three replicas Available during rollout. While the new Pod is not Available, the controller will not scale down old Pods further. If the cluster lacks CPU/memory or eligible nodes for the fourth Pod, the new Pod stays `Pending`, slowing or stalling the rollout.

### 6.1. With Only One Replica

Suppose `replicas=1`, `maxSurge=0`, `maxUnavailable=1`. The Deployment may terminate the old replica before the new replica is Ready, creating downtime. Conversely, `maxSurge=1`, `maxUnavailable=0` allows starting the new replica before stopping the old one, requiring temporary extra capacity.

Hence, **there is no single optimal surge/unavailable pair for every cluster**. Balance availability, resource cost, and replica count.

### 6.2. Failing Readiness Can Preserve Old Pods

~~~text
Desired: 3 v2 replicas

ReplicaSet v1: 3 Pods Available
ReplicaSet v2: 1 Pod Running yet NotReady

maxSurge: 1       → up to 4 Pods allowed in this phase
maxUnavailable: 0 → controller avoids scaling down v1 while v2 lacks Available Pods

Result: v1 keeps serving, v2 rollout remains incomplete.
~~~

This is **intentional availability protection**, not a hung controller. Fix why the v2 Pod is not Ready or why scheduling fails, rather than deleting v1 Pods to "unstick" the rollout.

## 7. Hands-On: Observing minReadySeconds and a Failing Rollout

This section uses NGINX in a **test namespace**. You will observe the difference between Ready and Available, then intentionally apply a broken Pod template to trigger `ProgressDeadlineExceeded`. **Never run fault-inducing commands in production.**

You need `kubectl` connected to a test cluster, permissions to create namespaces and Deployments/Services, and read access to Pods/ReplicaSets/Events. The cluster must be able to pull `nginx:1.27-alpine`; if registries are restricted, use an organization-approved mirror image.

### 7.1. Preflight and namespace setup

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace rollout-lab
~~~

Reading the namespace may return `NotFound` before creation—that is expected. Proceed only if `rollout-lab` is not owned by someone else and your context targets a test cluster:

~~~bash
kubectl create namespace rollout-lab
kubectl auth can-i create deployments -n rollout-lab
kubectl auth can-i update deployments -n rollout-lab
kubectl auth can-i get pods -n rollout-lab
~~~

If you lack permissions, use an admin-assigned test namespace and update the namespace flag across commands. Never alter production RBAC just to complete a lab.

### 7.2. Create an easily observable Deployment

Save `rollout-demo.yaml` on a machine with `kubectl`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-demo
spec:
  replicas: 2
  minReadySeconds: 15
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-demo
  template:
    metadata:
      labels:
        app: rollout-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 3
            failureThreshold: 2
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: rollout-demo
spec:
  selector:
    app: rollout-demo
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

Apply:

~~~bash
kubectl -n rollout-lab apply -f rollout-demo.yaml
kubectl -n rollout-lab get deployment rollout-demo -w
~~~

`get -w` watches the Deployment continuously; press `Ctrl+C` to stop watching. In another terminal:

~~~bash
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get replicasets
kubectl -n rollout-lab describe deployment rollout-demo
~~~

### 7.3. Demonstrate Ready occurring before Available

Once NGINX Pods become Ready, the `READY` column rises, yet Deployment `AVAILABLE` **does not rise immediately** because `minReadySeconds: 15`. Wait for continuous readiness and watch `AVAILABLE` increment.

~~~bash
kubectl -n rollout-lab get deployment rollout-demo
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo
~~~

Expected once rollout completes:

~~~text
NAME           READY   UP-TO-DATE   AVAILABLE
rollout-demo   2/2     2            2
~~~

Output fluctuates across checks; these numbers represent the **expected steady state once the workload is healthy and stable**, not guaranteed immediate cluster output.

If you see `READY 2/2` with `AVAILABLE 0` or `1` during the first few seconds, **do not jump to conclusions**. Check Ready duration, rollout start time, `minReadySeconds`, and Events.

### 7.4. Induce an intentional rollout failure: nonexistent image

Once the healthy version is running, change the image **only on the test Deployment** to a nonexistent tag:

~~~bash
kubectl -n rollout-lab set image deployment/rollout-demo \
  web=nginx:tag-khong-ton-tai-cho-bai-lab
kubectl -n rollout-lab get deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get replicasets
~~~

In PowerShell, write `kubectl -n rollout-lab set image deployment/rollout-demo web=nginx:tag-khong-ton-tai-cho-bai-lab` **on one line**, since `\` line continuation is Unix shell syntax.

Expected:

- The Deployment creates a new ReplicaSet for the Pod template with the nonexistent image.
- The new Pod enters `ErrImagePull` or `ImagePullBackOff`, while old Pods continue serving.
- `UP-TO-DATE` rises for the Pod created from the new template, yet that Pod is **not Ready/Available**.
- With `maxSurge: 1`, `maxUnavailable: 0`, healthy old Pods continue maintaining availability.

Inspect the primary cause:

~~~bash
kubectl -n rollout-lab describe deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Once the Deployment **records no progress** up to `progressDeadlineSeconds: 120`, the condition flips to `Progressing=False`, reason `ProgressDeadlineExceeded`.

~~~bash
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.status.conditions[?(@.type=="Progressing")].reason}{"\n"}'
kubectl -n rollout-lab describe deployment rollout-demo
~~~

`rollout status` may exit with an error because the controller reported deadline exceeded or because the client timeout elapsed, depending on cluster timing. **Conclude the Deployment hit `ProgressDeadlineExceeded` only when you actually read that reason in Deployment status**, not merely from a CLI timeout message.

To observe the distinction, you can run `kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=20s`. The 20-second client timeout only stops waiting; it **does not shorten `progressDeadlineSeconds`** stored on the Deployment.

### 7.5. Why Not Increase the Deadline Before Diagnosing?

If the new Pod is in `ImagePullBackOff` due to a nonexistent tag, raising `progressDeadlineSeconds` from 120 to 600 seconds only delays the alert. The image still will not pull. Read Events to spot the bad tag, then **fix the image or roll back**.

Conversely, if a new Pod is pulling a valid large image over a slow link or a startup probe genuinely requires longer initialization, the deadline might actually be too tight for the environment. Measure with telemetry before adjusting it.

### 7.6. Roll back the broken version

Once the bad image is confirmed in the lab namespace, you can run:

~~~bash
kubectl -n rollout-lab rollout history deployment/rollout-demo
kubectl -n rollout-lab rollout undo deployment/rollout-demo
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
~~~

`rollout undo` instructs the Deployment to revert to the prior eligible revision's Pod template. This is a **workload-mutating operation** requiring permissions and approval in real environments. If a GitOps/Helm source still declares the broken image, external deployment controllers may reintroduce the failure; fix the **source of truth** too.

Verify after rollback:

1. New Pods run the valid image `nginx:1.27-alpine`.
2. `READY 2/2`, `UP-TO-DATE 2`, `AVAILABLE 2` after stabilization.
3. The `Progressing` condition no longer reflects the broken rollout error; re-check `describe deployment`.
4. The NGINX Service continues serving through ready endpoints.

### 7.7. Variant: rollout failure caused by readiness probe

An image may pull and its container run normally while `readinessProbe` checks a broken path. On a **recovered healthy Deployment**, deliberately alter the probe endpoint:

~~~bash
kubectl -n rollout-lab patch deployment rollout-demo --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/duong-dan-khong-co"}]'
kubectl -n rollout-lab get pods -l app=rollout-demo
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

`-p` syntax above uses Unix shell quoting. In PowerShell, JSON escaping varies by shell version and invocation; generate patches via your team's manifest tooling rather than guessing escapes on a production terminal.

Expected:

- New Pod's container is `Running`, yet readiness returns HTTP 404, leaving the Pod `NotReady`.
- The old ReplicaSet keeps serving Pods running.
- Enough stalled time triggers `ProgressDeadlineExceeded` if unaddressed or not rolled back.

After recording evidence, recover:

~~~bash
kubectl -n rollout-lab rollout undo deployment/rollout-demo
kubectl -n rollout-lab rollout status deployment/rollout-demo --timeout=180s
kubectl -n rollout-lab get deployment rollout-demo
~~~

You do not have to run both failure scenarios in one session; the bad-image scenario already illustrates the deadline. On shared clusters, run experiments strictly inside your assigned namespace.

### 7.8. Safe cleanup

Once finished and you confirm the namespace holds only your test resources:

~~~bash
kubectl -n rollout-lab get all
kubectl -n rollout-lab get pvc
kubectl delete namespace rollout-lab
~~~

Deleting a namespace can delete many resources, including PVCs; when a StorageClass uses reclaim policy `Delete`, deleting a PVC can delete the underlying storage volume. **Never run this on a namespace containing someone else's data or workloads.**

## 8. Workflow for Investigating a Stalled Rollout on a Real Cluster

During an incident, avoid blindly editing multiple fields before understanding the fault source. Trace from the Deployment controller to ReplicaSet, Pod, and scheduler/network/storage dependencies.

~~~mermaid
flowchart TD
    A["Rollout not yet complete"] --> B["Read Deployment conditions<br/>Progressing, Available"]
    B --> C{"ProgressDeadlineExceeded?"}
    C -->|Yes| D["Confirm stalled past deadline"]
    C -->|No| E["Check if rollout is waiting,<br/>client timed out, or paused"]
    D --> F["Inspect new ReplicaSet and Pods"]
    E --> F
    F --> G{"Are new Pods running?"}
    G -->|No| H["Scheduling / image / mount / admission"]
    G -->|Yes| I{"Are new Pods Ready?"}
    I -->|No| J["Readiness / startup / config / dependencies"]
    I -->|Yes| K{"Past minReadySeconds?"}
    K -->|No| L["Wait for stability and check flapping"]
    K -->|Yes| M["Check availableReplicas<br/>and old RS scale-down"]
~~~

### 8.1. Step 1 — Snapshot Deployment status

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE rollout history deployment/TEN_DEPLOYMENT
~~~

Record:

- `spec.replicas`, `spec.minReadySeconds`, `spec.progressDeadlineSeconds`.
- `spec.paused` and RollingUpdate `maxSurge`, `maxUnavailable`.
- `status.replicas`, `updatedReplicas`, `readyReplicas`, `availableReplicas`, `unavailableReplicas` if present.
- `Progressing` and `Available` conditions with reasons, messages, and timestamps.
- Current revision, image/Pod template, and when changes started.

**Desired state** on the Deployment may have been changed by CI/CD, GitOps, Helm, HPA, or another operator. Never assume the person investigating triggered the rollout.

### 8.2. Step 2 — Identify old/new ReplicaSets and related Pods

~~~bash
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

If the namespace holds multiple workloads, filter Pods using the verified selector from the Deployment rather than drawing conclusions from all Pods. Read `ownerReferences` or `describe` to confirm which ReplicaSet owns each Pod.

### 8.3. Step 3 — Classify Pod symptoms

| Status / Sign | Cause category to investigate | Verification steps |
| --- | --- | --- |
| `Pending` + `FailedScheduling` | Excessive CPU/memory requests, taints, node selector/affinity, topology spread, quota | `describe pod`, Node capacity/allocatable, scheduler Events |
| `ImagePullBackOff` / `ErrImagePull` | Wrong image/tag, registry, pull secret, network/DNS | Container waiting reason, Pod Events, `imagePullSecrets` |
| `CreateContainerConfigError` | Referenced Secret/ConfigMap missing or invalid container config | `describe pod`, env/volume references, namespace |
| Stuck in `ContainerCreating` | CNI sandbox, PVC/CSI mount, runtime, or image extraction | Pod Events: `FailedMount`, `FailedCreatePodSandBox`, etc. |
| `CrashLoopBackOff` | App crash, bad args, OOM, probe-induced restart | `logs --previous`, `lastState`, reason/exit code, probes |
| `Running` yet `0/1 Ready` | Misconfigured readiness probe, app still initializing, failing dependency | `describe pod`, probe path/port, app logs |
| Pod flips `Ready` then drops repeatedly | Flapping, resource starvation, dependency, overly sensitive probe thresholds | Pod Conditions, Events, metrics, `minReadySeconds` |
| Pod stably Ready yet Deployment Available stays flat | `minReadySeconds` not elapsed or status update lag | Compare Ready timestamp, `minReadySeconds`, controller status |
| New Pods Ready/Available yet rollout incomplete | Old RS remaining, slow scale-down, insufficient updated replicas | Deployment strategy, RS sizes, terminating Pods, Events |

Never edit `progressDeadlineSeconds` just because `ProgressDeadlineExceeded` appeared. Fix the **actual root cause** blocking Deployment progress first.

### 8.4. Step 4 — Identify which layer owns the fault

Examples:

- **Networking:** Pod runs, HTTP readiness times out due to Service/backend or network policy misconfiguration. Check Pod IP, port, probes, network policies, and app logs.
- **Storage:** Pod cannot mount PVC, stays in `ContainerCreating`, no new Pods become Ready. Check PVC/PV/StorageClass/CSI and Events.
- **Scheduling:** ReplicaSet creates Pod yet it stays `Pending` because no node fits `maxSurge`. Check requests, allocatable resources, taints/affinity, and node autoscaling.
- **RBAC/admission:** app or controller lacks specific ServiceAccount/API permissions or Pod is rejected by policy. Check Events and request least-privilege access; never grant cluster-admin as a workaround.
- **Autoscaling:** HPA modifies `spec.replicas` mid-rollout. Compare HPA scale target and desired replicas; prevent multiple controllers/manifests from fighting over `replicas`.
- **Application:** new Pods pass probes yet return business logic errors. Run functional tests and check metrics; never rely on Deployment Available to assume zero errors.

### 8.5. Step 5 — Decide to wait, fix, or roll back

| Situation | Usually sensible decision | Notes |
| --- | --- | --- |
| New Pods still starting up as expected | Wait longer; adjust deadline if metrics justify | Do not change image without evidence it is wrong |
| Wrong image/tag or config causing crashes | Fix manifest or execute controlled rollback | Ensure source of truth is also fixed |
| Misconfigured readiness probe | Fix probe/app, re-rollout, and monitor | Never disable readiness just to turn status "green" |
| Insufficient node capacity for `maxSurge` | Add capacity or adjust strategy after assessing availability | Lowering `maxUnavailable`/`maxSurge` arbitrarily can cause outages |
| Old version resources serving stably | Preserve old capacity while investigating; avoid deleting old Pods | Check entire Service path and SLOs |
| New Pods cause severe bugs and old revision is verified safe | Roll back per incident runbook | Pod template rollback does not revert databases/schemas or data |

**Never intentionally delete old ReplicaSet Pods** to force updates while new Pods are unavailable. Doing so degrades capacity and bypasses `maxUnavailable` protections.

## 9. Common Misconceptions

**"Pod Running means rollout succeeded."** No. Containers can run while readiness fails. Not Ready means not Available.

**"As soon as a Pod is Ready, it immediately counts Available."** Not when the Deployment sets `minReadySeconds > 0`. It must stay continuously Ready for that duration.

**"`minReadySeconds` guarantees the app runs stably throughout the entire rollout."** No. It checks **each Pod's continuous Ready streak** before counting it Available. It does not replace real monitoring/SLOs.

**"`progressDeadlineSeconds` is the total timeout from start until all Pods finish."** Inaccurate. It detects intervals where the rollout **makes no controller-recognized progress**, not simple wall-clock duration.

**"`ProgressDeadlineExceeded` triggers auto-rollback."** No. Kubernetes only sets the failure condition; operators or external automation must initiate recovery.

**"`kubectl rollout status --timeout=30s` timed out, so the Deployment also exceeded its progress deadline."** Not necessarily. That can just be your client timeout. Inspect `status.conditions`.

**"Deployment `Available=True` means all Pods run the new image."** False. Old Pods can sustain availability while the new ReplicaSet is stuck.

**"Raising `progressDeadlineSeconds` fixes `ImagePullBackOff`."** No. It merely delays detecting the stall.

**"With `maxSurge=1`, a new Pod is guaranteed to appear."** No. The scheduler still needs nodes, resources, permissions, valid images, and volumes.

**"Liveness and readiness are equivalent."** No. Readiness controls traffic eligibility; liveness can restart containers.

**"`ProgressDeadlineExceeded` proves the cluster can no longer serve traffic."** Not necessarily. Old Pods may still serve users; check Service endpoints and request metrics.

## 10. Thought Exercises and Verification Checks

1. A Deployment has `minReadySeconds: 30`. A Pod turns Ready at second 10, stays Ready until second 28, turns NotReady, and becomes Ready again at second 40. Under the simplified model, what is the earliest it can count Available?
2. You run `kubectl rollout status deployment/api --timeout=10s` and it times out. On the Deployment, `progressDeadlineSeconds=600`, a new Pod has been Ready for 8 seconds, and `minReadySeconds=20`. Is that enough to conclude the rollout is stalled?
3. A Deployment has 3 replicas, `maxSurge=1`, `maxUnavailable=0`. The new Pod is in `ImagePullBackOff` while three old Pods remain Available. Explain why the Deployment has not scaled down the old Pods.
4. Are `Available=True` and `Progressing=False` with `reason=ProgressDeadlineExceeded` contradictory? Describe a scenario producing both.
5. A new Pod is Running/Ready yet not Available. Which fields will you inspect to verify whether it is waiting on `minReadySeconds`?
6. Name at least four events the Deployment controller treats as rollout progress milestones.
7. If a Deployment has `paused: true`, why shouldn't you use paused duration to declare it exceeded its deadline?
8. An HPA adjusts `spec.replicas` while GitOps repeatedly applies a manifest containing `replicas: 2`. Why does this make diagnosis difficult, and who should own the scale field?
9. A rollout stalls because a PVC cannot attach. Will increasing `minReadySeconds` or `progressDeadlineSeconds` fix the root cause?
10. Does rolling back to an old Pod template automatically revert database migrations run during the v2 update? What should you prepare before deploying schema changes?

### Reference Hints

- **Question 1:** continuous Ready streak restarts at second 40; earliest around second 70, plus controller update latency.
- **Question 2:** not yet; the 10-second CLI timeout differs from the controller deadline, and the Pod still needs 20s Ready.
- **Question 3:** the strategy requires keeping at least 3 Available; since the new Pod is not available, old Pods cannot be scaled down safely.
- **Question 4:** not contradictory; old Pods still satisfy minimum availability while the new rollout fails to progress.
- **Question 5:** `spec.minReadySeconds`, Pod Ready condition/timestamp, `status.readyReplicas` and `status.availableReplicas`, and Events.
- **Question 6:** creating a new ReplicaSet, scaling up the new RS, scaling down the old RS, and new Pods becoming Ready/Available.
- **Question 7:** the progress deadline is not evaluated like an active rollout while paused.
- **Question 8:** two writers editing `replicas` cause contention and oscillation; establish one source of truth—let HPA manage the scale subresource when designed for autoscaling.
- **Question 9:** no; investigate PV/PVC/CSI, node affinity, attach drivers, and Events.
- **Question 10:** no; schemas/data require backward compatibility, backup/restore, migrations, and separate rollback plans.

## 11. Pre-Production Rollout Safety Checklist

| Check | Evidence |
| --- | --- |
| Right context/namespace | `kubectl config current-context` and explicit `-n` |
| Sufficient replicas and node headroom | Matching requests/limits, allocatable capacity, `maxSurge` |
| Readiness reflects serving ability | Probe hits the right endpoint and is tested under load |
| Startup/liveness do not cause crash loops | Sufficient startup budget; liveness restarts only truly wedged processes |
| `minReadySeconds` chosen from data | Measured Ready stability of new Pods under initial traffic |
| `progressDeadlineSeconds` wide enough without hiding outages | Alerts wired on stalled rollouts with incident runbooks |
| Monitoring distinguishes Ready/Available/Updated | Dashboards and alerts reading Deployment conditions and Pod Events |
| Strategy matches SLOs | `maxSurge` and `maxUnavailable` avoid unnecessary backend shortages |
| Rollback plan and revision governance ready | Source of truth and known-good revisions identified |
| Dependencies and data verified | Database/schemas, PVCs, Services, networking, and Secret versions compatible |
| Clear permissions and deploy policies | Least-privilege RBAC, admission controls, auditing, and approvals |
| Failed rollouts tested in staging | Rehearsed bad images, failing readiness, capacity exhaustion, and recovery |

Note that many systems update images alongside database schemas, Secret configs, or API contracts. `kubectl rollout undo` only restores the Pod template to an eligible revision—it **does not automatically reverse** external data or dependency changes. Safe deployment also requires version compatibility, business monitoring, and recovery plans.

## Summary

**`minReadySeconds`** requires a Pod to remain continuously Ready long enough before the Deployment counts it **Available**; its default is **0 seconds**. **`progressDeadlineSeconds`** defines how long a rollout can make no progress before the Deployment controller marks **`Progressing=False` with `ProgressDeadlineExceeded`**; its default is typically **600 seconds** and must exceed `minReadySeconds`. When the deadline passes, the Deployment **does not auto-rollback**. To know whether a rollout is truly stuck, cross-check `READY`, `UP-TO-DATE`, `AVAILABLE`, Deployment conditions, old/new ReplicaSets, Pod Events, and scheduler/network/storage limits. Never treat a single `kubectl` timeout or a `Running` Pod as proof the entire rollout succeeded or failed; identify the root cause before choosing to wait, fix forward, or roll back safely.
