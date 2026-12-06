# Sidecars via the Multi-Container Pattern and Kubernetes's Native Sidecar Lifecycle Mechanism

## Learning Objectives

In module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, while practicing deploying, updating, monitoring, and troubleshooting workloads on a cluster according to **desired state** and **safe operations**. Within the **Pods and Containers** chapter, this lesson clarifies how to deploy a supporting component alongside an application and, specifically, the difference between two sidecar styles in Kubernetes.

After this lesson, you will be able to:

1. Explain that a sidecar is an **architectural role**, whereas Kubernetes offers multiple ways to represent that role in a Pod.
2. Distinguish a traditional sidecar declared in `spec.containers` from a **native sidecar** declared in `spec.initContainers` with `restartPolicy: Always`.
3. Predict startup order, readiness, restart behavior, termination order, and the impact of both approaches on **Jobs**.
4. Author Pod/Deployment/Job manifests with multiple containers sharing volumes, resource allocations, and appropriate probes.
5. Use `kubectl` to inspect per-container status, logs, and events, and diagnose Pods stuck initializing or Jobs failing to complete.

> **Version context:** The **sidecar containers** mechanism via init containers with `restartPolicy: Always` became a stable feature in Kubernetes **v1.33**. When working on older clusters or distributions with specific feature policies, verify that both the **API server and kubelet** versions actually support it before applying manifests. Examples use a lab cluster with permissions to create Pods, Deployments, Jobs, and namespaces.

## 1. From Multi-Container Pods to Sidecars

A **Pod** is the smallest deployable unit typically assigned onto a node by the scheduler. A Pod can contain multiple containers cooperating to serve **a single application unit**. Containers inside a Pod:

- Are assigned to the **same node**, share the Pod lifecycle, and normally share an IP address and network port space. They can communicate over `localhost`; they cannot bind the same address/port concurrently in the standard manner.
- Can share data via `volumeMounts` referencing the same volume declared in `spec.volumes`.
- Have **separate images, command/args, environment variables, probes, resources, securityContext, statuses, and logs**.
- Do not automatically share image-specific filesystems; exchanging files requires mounting a shared volume or another intentional mechanism.
- Do not share a *process namespace* by default: seeing PIDs across containers depends on settings like `shareProcessNamespace` and security policies.

### 1.1. Sidecar Is a Role, Not Necessarily a Separate Resource Kind

A **sidecar** is a supporting container running beside the main application container inside the same Pod. It does not directly implement the primary business logic, yet provides a companion responsibility such as:

- Reading application logs from a volume and forwarding them to log collection.
- Acting as a network proxy, mTLS handler, traffic router, or observability helper when operationally required.
- Updating config files/certificates in a shared volume from an authorized source.
- Exporting metrics, translating protocols, or providing supporting tasks tied to the app's lifecycle.

Logical diagram example:

```mermaid
flowchart LR
    subgraph Pod["One Pod, one node"]
        App["Application container"]
        Side["Sidecar: log/proxy/metrics"]
        Vol[("Shared volume")]
        App <-->|"localhost, if network endpoint exists"| Side
        App <-->|"read/write"| Vol
        Side <-->|"read/write"| Vol
    end
    Side --> Sink["Log/metrics sink or upstream"]
```

Sharing a Pod keeps the application and helper **co-located**, though it also introduces tight coupling: a resource or config failure in the helper can affect readiness, capacity, or Pod startup.

### 1.2. Do Not Confuse Sidecars With Regular Init Containers

A **regular init container** in `spec.initContainers` runs **until successful completion**, after which kubelet proceeds to the next init container or app containers. It fits one-time tasks such as generating initial config files, waiting on a dependency with reasonable criteria, or running brief setup steps.

A sidecar behaves differently: it **keeps running** concurrently with the application. Before native sidecars existed, the common approach was declaring the helper as a regular container beside the app in `spec.containers`. The native sidecar mechanism adds explicit startup and termination ordering for helpers.

## 2. Two Ways to Represent a Sidecar in a Pod

| Criterion | Traditional Sidecar (Multi-Container Pattern) | Native Sidecar (Dedicated Lifecycle) |
| --- | --- | --- |
| Where declared? | `spec.containers[]`, same array as the app container | `spec.initContainers[]`, with **`restartPolicy: Always`** on that container |
| Is it long-running? | Yes, if its command keeps running | Yes, per restartable init container semantics |
| Condition before app starts | No enforced startup order merely from position in `containers` | Sidecar must be marked **started** before kubelet proceeds to subsequent init containers or apps |
| Waiting for sidecar "ready to serve"? | Must design readiness/gating appropriately | **`startupProbe`** can gate when the sidecar counts as started; readiness probe gates Pod readiness |
| Restarts | Follows regular container mechanics and `Pod.spec.restartPolicy` | Native sidecar restarts per its own `Always`, even if Pod sets `restartPolicy: Never`/`OnFailure` |
| Shutdown order | No guarantee "helper always stops after app" just from appearing last in `containers` | When Pod terminates, kubelet tries stopping app containers first, then native sidecars in reverse `initContainers` order |
| Short-lived Job tasks | Forever-running helper in `containers` typically keeps the Pod from completing | Job can complete when app containers finish; sidecar does not have to exit on its own |
| Where is status reported? | `status.containerStatuses` | `status.initContainerStatuses` |
| Compatibility | Long-standing multi-container Pod model | Requires cluster support for sidecar containers |

**Key takeaway:** Kubernetes has no standalone field named `spec.sidecars`. Native sidecars are declared under `initContainers`, yet **do not** carry the "run and exit" semantics of regular init containers; `restartPolicy: Always` is the distinguishing marker.

## 3. Lifecycle When Using a Native Sidecar

### 3.1. Startup: Sequential Init, Sidecar Keeps Running

Kubelet processes `initContainers` in declared order. Regular init containers must complete successfully before moving on. For a native sidecar:

1. Kubelet starts the helper container at its position in `initContainers`.
2. Once the sidecar is recorded as **started**, kubelet can run the next init container or start app containers; the sidecar **keeps running in parallel**.
3. If the sidecar has a `startupProbe`, that probe must succeed for it to count as started. Without a startup probe, started state is determined when the container process runs per kubelet rules.
4. If the sidecar fails while the Pod is active, kubelet continues applying the sidecar's **Always restart** behavior.

Ordering example:

```yaml
spec:
  initContainers:
    - name: prepare-once
      image: busybox:1.36
      command: ["sh", "-c", "echo prepare && exit 0"]
    - name: proxy-sidecar
      image: busybox:1.36
      restartPolicy: Always
      command: ["sh", "-c", "echo sidecar-started; exec sleep 3600"]
    - name: verify-after-proxy
      image: busybox:1.36
      command: ["sh", "-c", "echo verification && exit 0"]
  containers:
    - name: application
      image: nginx:1.27-alpine
```

Logical flow:

```text
prepare-once:        [finished]
proxy-sidecar:                  [started ────────────── keeps running ───>]
verify-after-proxy:                      [finished]
application:                                        [running ────────────>]
```

**Note:** A sidecar being `started` **does not automatically mean** the service it provides works from the application's perspective. If the app needs a proxy/listener genuinely ready before starting, configure `startupProbe` to test the *exact required condition* (such as a real health endpoint) instead of checking only whether the process is alive.

### 3.2. Probes: startup, readiness, and liveness Work Differently

| Probe | What It Indicates | Impact to Remember |
| --- | --- | --- |
| **startupProbe** | Has the sidecar initialized enough to be considered started? | For native sidecars, gates advancing to subsequent init/app steps until passing; repeated failures can trigger restarts |
| **readinessProbe** | Is the sidecar currently ready to handle requests? | Sidecar readiness contributes to **Pod Ready**; failure can remove the Pod from Service Ready endpoints |
| **livenessProbe** | Is the sidecar healthy enough to keep running? | Repeated failures can cause kubelet to restart the sidecar |

Probes must match real responsibilities. A log-reading sidecar does not necessarily need an HTTP readiness endpoint; a proxy controlling inbound app traffic typically needs explicit readiness. Overly sensitive probes cause restart loops; overly lax probes let the app start before dependencies are ready.

### 3.3. Termination: App First, Native Sidecar After

When a Pod is terminated or all app containers in a Pod complete, kubelet executes native sidecar termination:

- App containers are stopped first; this gives them a window to finish processing and emit final logs while helpers stay alive.
- Native sidecars are requested to stop **in reverse order** of their positions in `initContainers`.
- All processes remain subject to `terminationGracePeriodSeconds`, forced termination, node failures, and runtime limits.

This is a **lifecycle ordering intent**, not a guarantee that helpers will always flush every log or enjoy unlimited shutdown time. Sidecars must handle `SIGTERM`, flush data properly, and ensure collection pipelines handle hard kills gracefully.

### 3.4. Why Does This Matter for Jobs?

A **Job** runs until a finite task finishes, unlike a Deployment running long-lived services.

- With a regular helper in `spec.containers`, a Job cannot consider the Pod completed as long as **any regular container keeps running forever**, even after the main compute container exits 0.
- With a native sidecar in `spec.initContainers` and `restartPolicy: Always`, the Job can be marked complete once **app containers** finish successfully; kubelet then terminates the sidecar cleanly.

This does not mean the sidecar is the sole factor determining Job status: `backoffLimit`, `completions`, `parallelism`, `activeDeadlineSeconds`, container exit codes, and Job policies still apply as configured.

## 4. Practicing the Traditional Pattern: Two Long-Running Containers

The first example shows the simple pattern runnable across many Kubernetes versions: an app writes log lines to a volume; a helper reads the volume and prints to stdout for observation. This is a **log-forwarding simulation**, not an agent shipping logs to a central backend.

Create `classic-sidecar.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: classic-sidecar-demo
  labels:
    app: classic-sidecar-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: classic-sidecar-demo
  template:
    metadata:
      labels:
        app: classic-sidecar-demo
    spec:
      volumes:
        - name: shared-logs
          emptyDir: {}
      containers:
        - name: application
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "application heartbeat" >> /shared/app.log
                sleep 5
              done
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
        - name: log-reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              touch /shared/app.log
              exec tail -n +1 -f /shared/app.log
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

In the lab, apply:

```bash
kubectl create namespace sidecar-lab
kubectl apply -n sidecar-lab -f classic-sidecar.yaml
kubectl rollout status deployment/classic-sidecar-demo \
  -n sidecar-lab --timeout=120s

kubectl get pods -n sidecar-lab -l app=classic-sidecar-demo
kubectl logs -n sidecar-lab deployment/classic-sidecar-demo \
  -c log-reader --follow
```

Stop log streaming with **Ctrl+C**. Both containers live in `spec.containers`, each with its own status and restart count. Kubelet runs them as regular app containers in the same Pod; their YAML order creates no guarantee that "sidecar starts before application."

**Note on volumes:** `emptyDir` is created when the Pod is bound to a node, exists for the Pod's lifetime, and is shared among containers mounting it. It **is not durable storage**: data is lost when the Pod is evicted or deleted, so do not treat it as the sole log archive if long-term retention is required.

## 5. Native Sidecar: Example of a Job Completing While the Helper Runs

The next example highlights the most important difference of native sidecars: **a Job can complete when the main task container finishes, even though the log-reader sidecar is written to run continuously**.

Create `native-sidecar-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: native-sidecar-job
spec:
  backoffLimit: 1
  template:
    metadata:
      labels:
        demo: native-sidecar-job
    spec:
      restartPolicy: Never
      volumes:
        - name: shared-logs
          emptyDir: {}
      initContainers:
        - name: log-reader
          image: busybox:1.36
          restartPolicy: Always
          command: ["/bin/sh", "-c"]
          args:
            - |
              touch /shared/job.log
              exec tail -n +1 -f /shared/job.log
          startupProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /shared/job.log"]
            periodSeconds: 1
            failureThreshold: 30
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "task started" >> /shared/job.log
              sleep 3
              echo "task completed" >> /shared/job.log
          volumeMounts:
            - name: shared-logs
              mountPath: /shared
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Note three key lines:

1. `log-reader` sits inside `spec.initContainers[]`, yet has **`restartPolicy: Always`** so it continues running after startup.
2. `startupProbe` checks that the log file was created. Once the sidecar is marked started, kubelet starts `task`. In this lab the probe only tests *file existence*, not that an external logging backend is working.
3. `task` writes two lines into the same `emptyDir` and exits with code 0. **`spec.restartPolicy: Never`** applies to regular task containers and does not override the native sidecar's `Always` policy.

Run on a lab cluster **that supports native sidecars**:

```bash
kubectl apply -n sidecar-lab -f native-sidecar-job.yaml
kubectl get pods -n sidecar-lab -l demo=native-sidecar-job -w
```

Open a second terminal to wait for the Job:

```bash
kubectl wait --for=condition=Complete job/native-sidecar-job \
  -n sidecar-lab --timeout=120s
kubectl describe job native-sidecar-job -n sidecar-lab
kubectl get pods -n sidecar-lab -l demo=native-sidecar-job -o wide
```

Stop `kubectl get ... -w` after observing. If the Pod/Job still exists (not yet removed by a TTL controller or cleanup), read:

```bash
kubectl logs -n sidecar-lab job/native-sidecar-job -c task
kubectl logs -n sidecar-lab job/native-sidecar-job -c log-reader
```

Typically you observe the Job completing when `task` exits, and `log-reader` having read the file contents during execution. Whether the helper's logs contain the very last lines also depends on scheduling, buffering, and process termination timing.

### 5.1. Comparison With a Job Using a Traditional Helper

In another Job, if a continuously running helper is placed in **`spec.containers`**:

```yaml
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["sh", "-c", "echo finished"]
        - name: helper
          image: busybox:1.36
          command: ["sh", "-c", "while true; do sleep 30; done"]
```

This is a **Pod `spec` portion of a Job**, not a full manifest. `task` finishes quickly and succeeds, yet `helper` keeps running; the Pod cannot complete as a successful Job. Do not assume `kubectl wait job --for=condition=Complete` is broken: **the helper's lifecycle pattern does not fit a Job**. Either design the helper to exit once `task` finishes, or use a native sidecar when supported by the cluster.

## 6. Resources, Readiness, and Operational Constraints

### 6.1. Accounting Resources for Both App and Sidecar

The scheduler does not place only the main container. In a Pod with a helper, you must budget **CPU, memory, and other resources for every container running concurrently**:

- With a traditional sidecar in `spec.containers`, its requests are summed alongside the app container's requests.
- With a native sidecar in `spec.initContainers`, the scheduler and kubelet account for the **sidecar running concurrently** with subsequent init containers and app containers. Therefore, do not treat a native sidecar's requests like a one-shot init container by taking only the "max" and ignoring its ongoing consumption.
- When computing effective Pod requests/limits, Kubernetes also factors in init sequence, overlapping concurrent requests, Pod overhead, and other resource rules. Never guess a universal formula just from seeing the `initContainers` key.

Example: if the app needs 200m CPU and a long-running helper needs 100m CPU, the active app phase needs at least the requests of **both** (300m CPU), before counting overlapping init containers or Pod overhead. Requests that are too low cause runtime contention or OOM; requests that are too high leave Pods `Pending` when no node has enough capacity.

### 6.2. Sidecar Readiness Can Block Traffic

For Pods served via a Service, a sidecar with a failing readiness probe can force **Pod Ready=False**, even when the app container responds fine over HTTP. This is desirable when a mandatory proxy sidecar must be ready before receiving traffic, yet undesirable when a helper provides non-essential observability.

Answer these questions:

1. Does a helper failure render the app **unsafe to serve**, or merely degrade observability?
2. Is a startup gate needed? Which file/process, port, or health endpoint should the probe check?
3. Should a helper failure pull the Service endpoint out of traffic, or should the helper be separated into a node-level DaemonSet/agent if not tightly coupled?

Do not add readiness probes to every sidecar out of habit, nor omit probes on proxies that the app depends on to function properly.

### 6.3. Sharing a Pod Does Not Remove Security Boundaries

Main containers and sidecars normally share the Pod network and may share volumes. When adopting third-party sidecars:

- Verify image provenance, pin versions/digests per policy, scan vulnerabilities, and set reasonable requests/limits.
- Apply `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop Linux capabilities, limit writable filesystems, and apply seccomp where supported.
- Mount only strictly necessary volumes/Secrets, limit write access, and protect `localhost` endpoints. **`localhost` is not an authentication boundary between containers in the same Pod**.
- Do not automatically grant ServiceAccount tokens or broad RBAC just to make a helper "work easily"; if the Pod does not need the Kubernetes API, consider `automountServiceAccountToken: false` at the Pod level.
- Respect Pod Security Admission, NetworkPolicies, and cluster policies; sidecars do not automatically create isolated network layers.

If a sidecar spikes CPU/memory, crash-loops, or gets compromised, the impact can spill over to other containers in the Pod. "Different container" does not mean "different trust zone."

## 7. Inspecting Individual Container Statuses

A very common mistake when diagnosing a native sidecar is looking only at `status.containerStatuses` and concluding the sidecar "disappeared." Its status is reported in **`status.initContainerStatuses`**.

Inspection commands:

```bash
# Overall Pod status snapshot and events
kubectl get pods -n sidecar-lab -o wide
kubectl describe pod POD_NAME -n sidecar-lab
kubectl get pod POD_NAME -n sidecar-lab -o yaml

# Init container and native sidecar statuses
kubectl get pod POD_NAME -n sidecar-lab \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{"\t"}{.ready}{"\t"}{.started}{"\t"}{.restartCount}{"\n"}{end}'

# Regular app container statuses
kubectl get pod POD_NAME -n sidecar-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.ready}{"\t"}{.restartCount}{"\n"}{end}'
```

| Field | How to Read It |
| --- | --- |
| `spec.initContainers[*].restartPolicy` | `Always` indicates that init container is a native sidecar |
| `status.initContainerStatuses[*].started` | Whether kubelet has marked the init container started per init/startup semantics |
| `status.initContainerStatuses[*].ready` | Current readiness status of the native sidecar/init container as reported by kubelet |
| `status.initContainerStatuses[*].restartCount` | Number of times that container has restarted |
| `status.containerStatuses[*]` | App containers from `spec.containers` |
| `status.conditions` | Pod-level conditions, e.g., `Initialized`, `ContainersReady`, and `Ready` |

When reading logs, always specify the container to avoid ambiguity:

```bash
kubectl logs POD_NAME -n sidecar-lab -c log-reader --tail=100
kubectl logs POD_NAME -n sidecar-lab -c task --tail=100

# Previous run logs if container restarted and prior logs remain
kubectl logs POD_NAME -n sidecar-lab -c log-reader --previous

# Events and reasons reported by kubelet
kubectl get events -n sidecar-lab \
  --sort-by=.metadata.creationTimestamp
```

The name `task` in the example belongs to the native sidecar Job container, not the classic Deployment; replace with actual container names of the Pod when inspecting.

## 8. Troubleshooting: Isolating by Lifecycle Phase

### 8.1. Pod Stuck in Initialization

If a Pod shows `Init:0/2` or has not created app containers yet:

1. `kubectl describe pod` to see which container is waiting and events like image pull, volume mount, or probe failure.
2. `kubectl get pod -o yaml` to inspect `initContainers` order, `restartPolicy`, `startupProbe`, and `status.initContainerStatuses`.
3. `kubectl logs POD -c SIDECAR` to check whether the helper process started. If the container wasn't created yet, check Events and kubelet/runtime logs per cluster procedures.
4. Check whether `startupProbe` depends on a condition that **only appears after the app container runs**. That creates an **unresolvable dependency loop**: app won't start until sidecar is started; sidecar waits on app.
5. Check whether a regular init container's command exits successfully. An infinitely running regular init container **without `restartPolicy: Always`** blocks the app forever.

### 8.2. Sidecar Restarting Continuously

`CrashLoopBackOff` or rising `restartCount` can stem from wrong commands, volume permissions, broken configs, incompatible images, overly strict probes, or insufficient memory. Check:

```bash
kubectl describe pod POD_NAME -n sidecar-lab
kubectl logs POD_NAME -n sidecar-lab -c log-reader --previous
kubectl get pod POD_NAME -n sidecar-lab -o yaml
```

Do not just raise restart delays/timeouts. Fix the root cause and determine whether the helper should gate Pod readiness.

### 8.3. Pod Running Yet Not Ready

Inspect readiness of **all relevant containers**. A sidecar proxy might not have opened its health endpoint, or an app container probe might hit the wrong port. Check `status.conditions` and every entry in `containerStatuses`/`initContainerStatuses`; if the app can serve even when a logging helper is degraded, consider adjusting readiness design per business requirements.

### 8.4. Job Does Not Reach Condition Complete

Distinguish three cases:

- Job uses a **traditional helper** in `spec.containers` that runs forever: the Pod has not finished; change helper lifecycle or switch to a native sidecar.
- Job has a **native sidecar**, yet `task` is still running/waiting: diagnose the main container (do not immediately blame the sidecar).
- Job has a native sidecar that never became started, blocking `task` from launching: check startup probe, image, volumes, and preceding init containers.

Never blindly run `kubectl delete pod` to force a Job to Complete. That can trigger the Job controller to create a replacement Pod, re-running the task or losing in-flight data.

### 8.5. Scheduler Reports Insufficient Resources

A native sidecar also consumes CPU/memory while the app runs; if regular init containers run after the sidecar, they can overlap during initialization as well. Compare `requests` across all containers, `kubectl describe pod` (`FailedScheduling` events), and `kubectl describe node` (`Allocatable` and `Allocated resources`). Do not conclude a node has spare capacity from instantaneous CPU utilization graphs alone.

### 8.6. Startup/Shutdown Ordering Does Not Guarantee Data Synchronization

Startup/termination ordering helps **coordinate lifecycles**, yet is not a transactional synchronization protocol:

- A sidecar may be started before it has actually connected upstream.
- During Pod deletion, the app may need to flush data; the sidecar must continue processing logs and finish within the grace period.
- If a node dies abruptly or gets hard-killed, there is no guarantee sidecars run termination hooks.

For critical data, implement retries, idempotent processing, queues, or durable storage at the application layer rather than relying solely on container ordering.

## 9. When to Use a Sidecar vs. Another Component

| Need | Option to Consider | Reason |
| --- | --- | --- |
| Proxy that must run next to a specific app | Sidecar in Pod; consider native if startup/termination ordering matters | Shared network namespace, localhost, and Pod lifecycle |
| Helper for a short-lived Job needed while task runs | **Native sidecar** when cluster supports it | Does not block Job completion because helper runs continuously |
| Two containers serving one long-lived workload without custom lifecycle ordering | Traditional multi-container pattern suffices | Simple, broad compatibility |
| Collecting logs from **every Pod on a node** | Consider node-level DaemonSet agent | Avoids duplicating heavy agents inside every Pod and wasting resources |
| Independent background processing with separate scaling | Separate Deployment or Job communicating via Service/queue | Reduces coupling between helper and app lifecycles |
| One-time setup that exits before main app starts | Regular init container | No need for a helper process running for the entire Pod lifetime |

Sidecars are not always optimal. If a helper needs independent scaling, a distinct failure domain, overly broad privileges, or heavy resources, placing it inside every app Pod introduces unnecessary cost and risk.

## 10. Lab Cleanup and Safe Operations

Run the following only if namespace `sidecar-lab` was created by you specifically for this lesson:

```bash
kubectl delete -n sidecar-lab -f native-sidecar-job.yaml
kubectl delete -n sidecar-lab -f classic-sidecar.yaml
kubectl delete namespace sidecar-lab
```

Deleting a namespace destroys **all namespaced resources inside it**, so never delete shared namespaces. If you only want to clean up the two examples, omit the last command.

Before adopting sidecars in production, confirm the following:

- [ ] Kubernetes/kubelet versions support the sidecar declaration used; manifests are not rejected by validation/admission.
- [ ] Clarify whether the sidecar is **mandatory** or **optional** for app availability; design startup/readiness/liveness probes accordingly.
- [ ] Size Pod-wide requests/limits, especially resources used **concurrently** by sidecars alongside init and app containers.
- [ ] Verify shared volumes, file write permissions, log buffering, and data lifecycle upon Pod deletion.
- [ ] Test cold-node startup, image failures, dependency loss, Pod termination, and rollouts/drains in staging.
- [ ] For Jobs, verify the main task exits cleanly and the Job reaches Complete without depending on helpers exiting manually.
- [ ] Configure `securityContext`, Secrets/ServiceAccounts/RBAC, and NetworkPolicies following least privilege.
- [ ] Monitor each container and its logs separately; do not look only at `Pod phase` or the main app container's state.

## 11. Self-Check Questions

1. Why can two containers in the same Pod call each other over `localhost` yet not automatically share image filesystems?
2. Does calling a container a "sidecar" require a `sidecar` field in YAML?
3. In which YAML field and behavior does a native sidecar differ from a regular init container?
4. Can a Job with `restartPolicy: Never` contain a native sidecar with `restartPolicy: Always`?
5. Why can an endlessly looping traditional helper keep a Job from completing even when the main task exits 0?
6. For a native sidecar, what two distinct problems do `startupProbe` and `readinessProbe` solve?
7. To check a native sidecar's status, look in `containerStatuses` or `initContainerStatuses`?
8. If a sidecar is already `started` yet the app remains blocked by a network dependency, what should you inspect?
9. Why does stopping a native sidecar after the app still not guarantee shipping every log record during a sudden node failure?
10. When is a node-level log-collecting DaemonSet preferable to running a sidecar in every Pod?

**Hints:** (1) Pods share networking and declared volumes, not default root filesystems; (2) no; (3) `initContainers[].restartPolicy: Always`, keeps running; (4) yes; (5) Jobs require regular app containers to complete; (6) startup gates moving to subsequent startup steps, readiness affects Pod Ready; (7) `initContainerStatuses`; (8) probes, endpoints, CNI/policies, and actual upstream readiness; (9) grace periods/node failures have hard limits; (10) when one shared agent can serve many Pods on the same node.

## Summary

A sidecar is a pattern for adding supporting functionality right beside an application **in the same Pod**: sharing IP, optionally sharing volumes, placed on the same node, yet retaining separate images, resources, probes, and logs. In the traditional pattern, helpers sit in `spec.containers` and are managed like regular app containers. A **native sidecar** is declared in `spec.initContainers` with **`restartPolicy: Always`**; kubelet coordinates when the sidecar becomes started, allows it to run concurrently with the app, and terminates it after app containers during Pod shutdown.

This difference is especially important for **Jobs**, since a long-running native sidecar does not block the main task from completing successfully. When designing safe workloads, consider startup order, readiness criteria, concurrent resource consumption, data sharing, and shutdown limits. Understanding the lifecycle enables deploying, monitoring, and troubleshooting multi-container Pods and Jobs according to Kubernetes's desired-state principles.
