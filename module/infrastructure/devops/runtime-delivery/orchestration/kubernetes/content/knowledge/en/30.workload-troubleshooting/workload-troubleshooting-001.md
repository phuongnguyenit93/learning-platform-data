# Isolation Workflow from Controller to Pod, Container, and Application

## Objectives

When a Kubernetes workload fails, a message such as `Deployment unavailable`, `Pod Pending`, or `CrashLoopBackOff` only describes a **symptom at one layer**. A reliable investigation follows the desired-state management chain, identifies the first layer where a discrepancy appears, and checks evidence at the next layer.

In the **Workload Troubleshooting** chapter, this lesson guides you through:

- Starting from the initial symptom, identifying the cluster, namespace, workload, timestamp, and scope of impact.
- Tracing the **controller → Pod → container → application process** relationship; knowing when to check Services, networking, storage, scheduling, and RBAC.
- Cross-referencing `spec` (desired), `status` (observed), conditions, Events, container state, exit codes, and logs.
- Distinguishing scheduling errors, Pod creation failures, container startup issues, application errors, and traffic path problems.
- Practicing diagnosing a Deployment whose container repeatedly exits and fixing it at the **Deployment** level so the controller converges back to the desired state.
- Verifying after remediation, preserving evidence, and avoiding unnecessary changes on a running cluster.

## 1. Map of Layers to Isolate

For a Deployment, the typical orchestration loop is:

```mermaid
flowchart TD
    D["Deployment<br/>replicas, template, strategy"] --> R["ReplicaSet<br/>manages Pod count"]
    R --> P["Pod<br/>scheduling, volume, readiness"]
    P --> C["Container<br/>image, runtime, restart"]
    C --> A["Application<br/>config, dependency, HTTP, logic"]
    S["Service / EndpointSlice / Ingress<br/>traffic path"] -.-> P
    X["Node, Storage, DNS, RBAC<br/>infrastructure and dependencies"] -.-> P
    X -.-> C
    X -.-> A
```

Not every workload has a Deployment/ReplicaSet:

| Workload Type | Common Control Relationship | Key Points to Check |
| --- | --- | --- |
| Deployment | Deployment → ReplicaSet → Pod | Rollout, replica count, strategy, conditions, revision |
| StatefulSet | StatefulSet → Pods with stable name/identity | Rollout order, PVC, ordinal, readiness |
| DaemonSet | DaemonSet → Pods on eligible nodes | Node selector/taints, desired vs. available node count |
| Job | Job → Pod | Succeeded/failed counts, `backoffLimit`, execution deadline |
| CronJob | CronJob → Job → Pod | Schedule, created Jobs, `concurrencyPolicy`, last run |

**Principle:** start at the layer where the user reports the error, but trace back to the **actual owner** of the resource. For a Deployment, editing a Pod directly is usually only temporary because the controller can replace the Pod according to its template. Fix the root cause in the Deployment, ConfigMap, Secret, PVC, or appropriate dependency.

## 2. Gathering Context Before Diagnosing

Record four facts: **symptom, scope, start time, and most recent change**. For example: "Since 10:15, the checkout API has been returning 503 in the `shop` namespace; the Deployment desires 3 replicas but only 1 replica is ready; a rollout occurred just beforehand."

Confirm you are looking at the right cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl get deployments -n shop
```

In this lesson, `shop`, `checkout-api`, and the Pod names are examples; replace them with actual names. If you lack access permissions, use `kubectl auth can-i` to check your current permissions:

```bash
kubectl auth can-i get deployments -n shop
kubectl auth can-i list pods -n shop
kubectl auth can-i list events -n shop
```

Prioritize **read-only** operations during investigation: `get`, `describe`, `logs`, `rollout status`. Commands like `apply`, `set env`, `scale`, `rollout undo`, or `delete` can alter cluster state and must follow your environment's authorization and procedures.

### Initial Triage Commands

```bash
# Check the controller
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop

# List ReplicaSets and Pods matching the workload's labels
kubectl get replicasets -n shop -l app=checkout-api
kubectl get pods -n shop -l app=checkout-api -o wide

# Recent Events created in the namespace
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

**Do not assume the label `app=checkout-api` is always right.** Read `.spec.selector` on the Deployment or `kubectl describe deployment`, then choose the label that actually matches. Having the same application name in a dashboard does not necessarily match the controller's selector.

## 3. Controller Layer: Comparing Desired vs. Observed State

### 3.1. What Is the Deployment Requesting?

```bash
kubectl get deployment checkout-api -n shop -o wide
kubectl describe deployment checkout-api -n shop

# Check the generation observed by the controller
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.metadata.generation}{" desired generation / "}{.status.observedGeneration}{" observed generation\n"}'

# Check replica counts
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired; "}{.status.replicas}{" actual; "}{.status.updatedReplicas}{" updated; "}{.status.readyReplicas}{" ready; "}{.status.availableReplicas}{" available\n"}'
```

| Indicator | Interpretation |
| --- | --- |
| `spec.replicas=3`, `readyReplicas=1` | Not enough Pods are ready; check how many Pods the controller created and where they are failing. |
| `observedGeneration` is less than `metadata.generation` | The controller may not have processed the new spec yet; displayed status does not fully reflect the latest change. |
| `Progressing=False` with `ProgressDeadlineExceeded` | The rollout did not progress within `progressDeadlineSeconds`; investigate the associated Pods/ReplicaSets. |
| `ReplicaFailure=True` | The controller cannot create/delete replicas as desired; check the reason, Events, quotas, and related permissions. |
| `Available=False` | The Deployment has not met the minimum availability required by its rollout strategy. |

Conditions such as `Available`, `Progressing`, and `ReplicaFailure` live in `.status.conditions[]`. `Progressing=True` is **not sufficient** to conclude a rollout has finished. Also cross-check `reason`, replica counts, and rollout commands:

```bash
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl rollout status deployment/checkout-api -n shop --timeout=90s
kubectl rollout history deployment/checkout-api -n shop
```

`kubectl rollout history` helps discover Deployment revisions still retained in history, but it is not a store of every configuration change or a complete audit log.

### 3.2. Which ReplicaSet/Pods Did the Controller Create?

With a Deployment, a ReplicaSet manages the Pods according to the template:

```bash
kubectl get replicasets -n shop -l app=checkout-api
kubectl describe deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide
```

In `describe deployment`, inspect **NewReplicaSet**, **OldReplicaSets**, Events, and the number of Pods in each state. If no Pods appear, distinguish two cases:

- **The controller could not create Pods**: check the `ReplicaFailure` condition, `FailedCreate` Events, ResourceQuota, LimitRange, and controller configuration.
- **Pods were created but are not Ready**: move on to checking Pods/Nodes/containers; do not stop at the "Deployment unavailable" message.

You can identify the controller owning a Pod via `ownerReferences`:

```bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}{"/"}{.name}{"\n"}{end}'
```

For a Pod created by a Deployment, the direct owner is typically a **ReplicaSet**. The ReplicaSet, in turn, is owned by the Deployment. This helps avoid modifying the wrong Pod or an old ReplicaSet.

### 3.3. When the Controller Is a Job, StatefulSet, or DaemonSet

Do not mechanically apply Deployment rollout commands to every workload:

```bash
kubectl get statefulsets -n shop
kubectl get daemonsets -n shop
kubectl get jobs -n shop
kubectl get cronjobs -n shop
```

For a Job, focus on `succeeded`, `failed`, `active`, `backoffLimit`, and Pod logs for each attempt. For a StatefulSet, inspect the Pod ordinal and PVC of the failing replica. For a DaemonSet, compare `DESIRED`, `CURRENT`, and `READY` against Node selectors/taints. For a CronJob, trace CronJob → Job → Pod before reading container logs.

An HPA can change a workload's `spec.replicas` based on metrics. If replica counts fluctuate unexpectedly:

```bash
kubectl get hpa -n shop
kubectl describe hpa <hpa-name> -n shop
```

When an HPA exists, inspect its targets, metrics, min/max bounds, and HPA events before concluding someone "scaled wrongly".

## 4. Pod Layer: Scheduling, Conditions, Events, and Dependent Resources

After confirming the controller created Pods, pick **one Pod that has not reached the desired state** for deep analysis:

```bash
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl describe pod <pod-name> -n shop

kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Distinguish the **Pod phase** (`Pending`, `Running`, `Succeeded`, `Failed`, `Unknown`) from the **STATUS** column synthesized by `kubectl get pods`. `CrashLoopBackOff` and `ImagePullBackOff` are usually reasons in **container state**, not the Pod's `.status.phase` value.

### 4.1. Pod Is `Pending` or Not Assigned to a Node

Inspect `PodScheduled`, `FailedScheduling` events, and the **Events** section of `describe pod`.

| Indicator | Next Area to Inspect |
| --- | --- |
| `PodScheduled=False`, `Unschedulable` | CPU/RAM requests, taints/tolerations, affinity, nodeSelector, topology spread, quota |
| `FailedMount` or `FailedAttachVolume` | PVC/PV, CSI, volume attachment, Secret/ConfigMap, node |
| `FailedCreatePodSandBox` | Container runtime, CNI, node network configuration |
| `CreateContainerConfigError` | Container configuration such as missing Secret/ConfigMap/key, environment variables, or volumes |
| `ImagePullBackOff` | Image name/tag, registry, imagePullSecret, registry network, rate limit |

Follow-up commands based on your hypothesis:

```bash
# Node status and resource pressure conditions
kubectl get nodes
kubectl describe node <node-name>

# Namespace PVCs and details of the relevant claim
kubectl get pvc -n shop
kubectl describe pvc <pvc-name> -n shop

# Namespace Events sorted by creation timestamp
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

`kubectl top nodes` or `kubectl top pods -n shop` can help view CPU/RAM usage **if Metrics Server and the Metrics API are available**; instantaneous consumption metrics do not replace requests/limits when explaining scheduling.

### 4.2. Pod Is `Running` but `Ready=False`

A `Running` Pod may not yet be ready to serve traffic. Check:

- `ContainersReady` and `Ready` in `.status.conditions[]`.
- Readiness/startup probe status, probe failure counts, and `Unhealthy` Events.
- Whether the application is listening on the right port/interface, has enough initialization time, and can reach required dependencies.
- `readinessGates` if the Pod uses custom readiness conditions.

Probes have different effects:

| Probe | Impact When Failing |
| --- | --- |
| `startupProbe` | When configured, delays liveness/readiness checks until startup succeeds; exceeding its failure threshold can trigger a restart. |
| `readinessProbe` | The container/Pod is marked not ready; does not necessarily restart the container. |
| `livenessProbe` | If it fails enough times to reach the threshold, kubelet can restart the container. |

If readiness fails while liveness passes, the Pod can be `Running` without container restarts. Distinguish that from a process crash to choose the right investigation path.

## 5. Container Layer: Lifecycle, Restarts, Image, and Logs

For a Pod with multiple application/sidecar containers, **select the right container**:

```bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl describe pod <pod-name> -n shop
```

In `describe pod`, inspect `State`, `Last State`, `Reason`, `Exit Code`, and `Restart Count` for each container.

| State or Reason | Practical Meaning |
| --- | --- |
| `Waiting: ImagePullBackOff` | Unable to fetch the image; check the registry and image pull authentication. |
| `Waiting: CrashLoopBackOff` | The container exited repeatedly and kubelet is backing off before the next restart. |
| `Terminated: Error` | The process exited with an error; inspect the exit code and logs. |
| `Terminated: OOMKilled` | The container was terminated due to out-of-memory; check memory limits, usage trends, and the application. |
| Increasing `Restart Count` | Restarts occurred; cross-reference timing with `Last State`, probes, Events, and logs. |

Exit code `137` is commonly associated with `SIGKILL`, which can occur during OOM but **is not sufficient on its own** to confirm the cause; combine it with `reason=OOMKilled`, Events, and node/runtime information.

### 5.1. Current and Previous Session Logs

```bash
# Logs from the current app container session
kubectl logs <pod-name> -n shop -c app \
  --timestamps=true --tail=100

# Logs from the container session that terminated right before the latest restart
kubectl logs <pod-name> -n shop -c app \
  --previous --timestamps=true --tail=200

# Stream new logs, limiting initial lines returned
kubectl logs <pod-name> -n shop -c app \
  --follow --since=10m --tail=50
```

`--previous` only applies to the previous container session **within the same Pod**, if those logs still exist. It does not retrieve logs of a Pod already replaced by the Deployment during a rollout. If the container has never restarted or logs were rotated/cleaned up, the command may return no data.

Viewing multiple containers in a Pod:

```bash
kubectl logs <pod-name> -n shop \
  --all-containers=true --prefix=true --timestamps=true --tail=100
```

When suspecting an init container, fetch it specifically by init container name using `-c`. If the Pod has multiple replicas, check other Pods in the same ReplicaSet to distinguish an isolated issue from a common image/template defect.

### 5.2. Reading Logs to Form Testable Hypotheses

Example log:

```text
2026-11-29T02:11:41Z startup: loading configuration
2026-11-29T02:11:41Z fatal: missing environment variable DATABASE_URL
```

Initial hypothesis: the application exits because an environment variable is missing. The next step is to inspect the source configuration providing that variable in the **Deployment template** (`env`/`envFrom`) and the Secret/ConfigMap reference; there is no need to print the entire Secret value to the screen.

Do not assume "the Secret does not exist" by default: the key name could be wrong, the namespace might not match, the rollout may not have updated yet, or the application might read a different variable name than the template provides. Conclude only after confirming with additional evidence.

## 6. Application Layer and Traffic Path

When the container is running and the Pod is `Ready=True` yet users still experience HTTP errors, timeouts, or 5xx responses, expand the investigation from the process to the Service and dependencies.

### 6.1. Determining Whether the Application Is Actually Serving

Check application logs, the health endpoint, listening ports, configuration, and dependency connections. If `pods/portforward` is permitted, you can isolate and test the application via port-forward:

```bash
# Replace <pod-name> and ports with actual values
kubectl port-forward -n shop pod/<pod-name> 18080:8080
```

In another terminal, send a request to `http://127.0.0.1:18080/health` **if the application exposes that endpoint**. Port-forwarding opens a path from the machine running the command to the Pod; it does not prove that the Service, Ingress, or DNS is configured properly.

With minimal images lacking a shell or curl, do not assume `kubectl exec` will work. You can rely on logs, port-forwarding, or debug container workflows permitted by your organization. `kubectl debug` can create an ephemeral container/Pod and is a mutating operation requiring appropriate permissions.

### 6.2. Tracing Service → EndpointSlice → Pod

```bash
kubectl get services -n shop
kubectl describe service checkout-api -n shop

# EndpointSlices managed by the checkout-api Service
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api

kubectl get ingress -n shop
```

If the Service has no routable endpoints, check:

- Whether the Service's `spec.selector` matches the Pod's labels.
- Whether the Pod has `Ready=True`; normally EndpointSlice reflects endpoint readiness, though exceptions exist such as `publishNotReadyAddresses`.
- Whether the Service's `port` and `targetPort` point to the right container/application port.
- Whether the EndpointSlice has the right addresses and `ready`/`serving`/`terminating` flags as expected by the API and situation.
- If traffic goes through an Ingress/Gateway, check host/path rules, TLS, backends, and the corresponding controller.

If port-forwarding to the Pod works but accessing via the Service fails, prioritize checking the selector, endpoints, ports, and network policies/kube-proxy/CNI (depending on the cluster). If both port-forwarding and the Service fail, inspect the application process and its dependencies first.

### 6.3. Storage, Networking, and Application Permissions

Not all application failures are caused by code:

| Symptom | Dependency Layer to Check |
| --- | --- |
| Database connection timeouts | DNS, NetworkPolicy, target Service, endpoints, firewall, database |
| File write failures | PVC/PV, mount path, filesystem permissions, disk pressure |
| Application receives `Forbidden` from the Kubernetes API | ServiceAccount, Role/RoleBinding, ClusterRole/ClusterRoleBinding, API verb/resource |
| Application reads wrong configuration | ConfigMap, Secret, keys, `envFrom`/`env`, timing of environment variable updates |
| CPU jitter or OOM kills | Requests/limits, usage metrics, HPA/VPA (if present), Node pressure |

`kubectl auth can-i` checks permissions of the **identity currently using kubectl**. Impersonating a ServiceAccount with `--as` requires appropriate impersonation permissions; do not infer the application's permissions solely from the operator's `can-i` results.

Environment variables loaded into a container at startup do not automatically update just because the source Secret/ConfigMap values changed. Mounted files have a different update mechanism depending on how they are mounted; you still need to check whether the application reloads their contents.

## 7. Investigation Workflow with Clear Decision Points

```mermaid
flowchart TD
    A["Confirm context, namespace,<br/>timestamp, scope of impact"] --> B{"Did controller reach<br/>desired replicas/conditions?"}
    B -- "No" --> C["Inspect controller, ReplicaSet,<br/>Events, rollout, HPA"]
    B -- "Yes" --> N{"Are users still seeing errors?"}
    C --> P{"Were Pods created<br/>and scheduled?"}
    P -- "No" --> S["FailedCreate/FailedScheduling,<br/>Node, PVC, quota"]
    P -- "Yes" --> Q{"Are containers healthy<br/>and Pods Ready?"}
    Q -- "No" --> R["describe Pod, state/restarts,<br/>current and previous logs,<br/>probes/config"]
    Q -- "Yes" --> N
    N -- "Yes" --> V["Application, Service,<br/>EndpointSlice, Ingress,<br/>dependencies"]
    N -- "No" --> Z["Verify recovery,<br/>record evidence and root cause"]
    S --> Z
    R --> Z
    V --> Z
```

The diagram shows where to **choose the layer to inspect**; it does not mean every branch is resolved in a single step. After forming a hypothesis, confirm it, remediate at the right layer, and then re-observe the actual state.

### Quick Triage Table

| Initial Symptom | Check First | If Still Inconclusive |
| --- | --- | --- |
| Deployment shows `0/3 READY` | `describe deployment`, ReplicaSet, replica counts, conditions | Pods/Events; if Pods are missing, check quota/`FailedCreate` |
| Pod `Pending` | `describe pod`, `PodScheduled`, Events | Nodes, scheduling policies, PVCs |
| Pod `ImagePullBackOff` | Container Waiting reason, Events | Image/registry, imagePullSecret, DNS/registry network |
| Pod `CrashLoopBackOff` | `Last State`, `Restart Count`, `logs -p` | App config, probes, OOM, dependencies |
| Pod `Running` but `Ready=False` | Readiness condition and probe Events | App health endpoint, startup, port, dependencies |
| Pod `Ready=True` but Service does not respond | Service selector, EndpointSlice, targetPort | Ingress/Gateway, DNS, NetworkPolicy, node dataplane |
| One replica fails while others are healthy | Compare Pods, nodes, PVCs, images, configs | Node-local problem, data, workload distribution |
| All replicas fail simultaneously after rollout | Revision, Deployment template, current/previous logs | ConfigMap/Secret, new image, shared downstream system |

## 8. Hands-on Practice: Deployment with Crashing Container, Diagnose and Fix at Controller

This lab uses a dedicated `troubleshoot-lab` namespace and the BusyBox image to reproduce an application error caused by a missing environment variable. Only run this when you have permission to create resources in a learning cluster.

### 8.1. Create a Controlled Failing Deployment

```bash
kubectl create namespace troubleshoot-lab
```

Save the following YAML as `triage-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: triage-demo
  namespace: troubleshoot-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: triage-demo
  template:
    metadata:
      labels:
        app: triage-demo
    spec:
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "app: starting"
              if [ "$STARTUP_MODE" != "ok" ]; then
                echo "app: STARTUP_MODE is missing or invalid" >&2
                exit 23
              fi
              echo "app: healthy"
              while true; do sleep 60; done
```

Deploy and inspect the controller:

```bash
kubectl apply -f triage-demo.yaml

kubectl get deployment triage-demo -n troubleshoot-lab
kubectl describe deployment triage-demo -n troubleshoot-lab
kubectl get replicasets -n troubleshoot-lab -l app=triage-demo
kubectl get pods -n troubleshoot-lab -l app=triage-demo -o wide
```

Expected behavior: the controller desires two replicas and created Pods, but the application process exits with code `23` because `STARTUP_MODE` is unset. Kubelet attempts to restart the container; after several attempts, the STATUS column may display `CrashLoopBackOff`.

### 8.2. Isolate the Right Layer

Pick a Pod from the list just retrieved and replace `<pod-name>` in the commands below:

```bash
# View container state, Last State, Restart Count, and Events
kubectl describe pod <pod-name> -n troubleshoot-lab

# View logs from the previous container session if it has restarted
kubectl logs <pod-name> -n troubleshoot-lab \
  -c app --previous --tail=50 --timestamps=true

# View current logs
kubectl logs <pod-name> -n troubleshoot-lab \
  -c app --tail=50 --timestamps=true
```

Gather evidence:

1. **Controller:** `spec.replicas=2`, but not enough Pods are Ready.
2. **Pod:** Pods were created; scheduling and image pull may still have succeeded.
3. **Container:** container `app` exits with exit code `23`, and restart count increases.
4. **Application:** logs record `STARTUP_MODE is missing or invalid`. Configuration needs to be fixed in the Deployment's Pod template.

If `--previous` runs before the first restart, check `Restart Count` and retry after kubelet has restarted the container; avoid mistaking missing logs for another error.

### 8.3. Remediate at the Deployment and Verify Convergence

Add the environment variable to the **Deployment template** using a command intended only for the lab:

```bash
kubectl set env deployment/triage-demo \
  -n troubleshoot-lab STARTUP_MODE=ok

kubectl rollout status deployment/triage-demo \
  -n troubleshoot-lab --timeout=180s

kubectl get deployment triage-demo -n troubleshoot-lab
kubectl get replicasets -n troubleshoot-lab -l app=triage-demo
kubectl get pods -n troubleshoot-lab -l app=triage-demo -o wide
```

After the change, the Deployment creates a new ReplicaSet/Pods from the updated template. Expected behavior: two new Pods run and become Ready, and the Deployment reaches `2/2 READY`. Check logs of a new Pod to confirm the `app: healthy` line.

```bash
kubectl logs <new-pod-name> -n troubleshoot-lab \
  -c app --tail=30 --timestamps=true
```

The lab illustrates the principle of **feeding the right spec to the controller and verifying that observed state converges**. There is no need to directly edit the failing container or Pod because the controller is responsible for recreating them.

### 8.4. Cleanup

```bash
kubectl delete deployment triage-demo -n troubleshoot-lab
kubectl delete namespace troubleshoot-lab
```

Only delete the namespace if it is the practice namespace you just created and does not contain resources others need to keep.

## 9. Recording Evidence and Post-Remediation Verification

Concise investigation record template:

| Item | Example |
| --- | --- |
| Scope | `shop` / Deployment `checkout-api` / revision 12 |
| Time | 10:15–10:32, specify timezone |
| Symptom | 3 replicas desired, 1 available; HTTP 503 spike |
| Controller evidence | `Available=False`, new ReplicaSet has two Pods not Ready |
| Pod/container evidence | Pods scheduled, containers restarting, `Last State: Error` |
| Application evidence | `logs --previous`: missing `DATABASE_URL` |
| Hypothesis & verification | Env var not mapped from Secret key; verified template and key |
| Change & outcome | Fixed template through deployment workflow; rollout completed, 3/3 Ready |
| Follow-up actions | Review config alerts, prevent recurring configuration errors |

After remediation:

- Re-compare replica counts, rollout status, and controller conditions.
- Verify new Pods are Ready, restart counts stay stable, and container logs no longer show the incident error.
- Verify through the **real user path** (Service/Ingress/Gateway) if the initial symptom was an access failure.
- Monitor Events, error rates, latency, and metrics over an appropriate window to detect recurrence.
- Protect sensitive information when saving logs, manifests, and incident notes; avoid copying Secrets or tokens into reports.

## 10. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Pod `Running` means the application is healthy" | Must verify `Ready`, probes, app logs, and the traffic path. |
| "`CrashLoopBackOff` is a Pod phase" | It is typically a container waiting state reason; inspect `containerStatuses`. |
| "Deployment `Progressing=True` means the rollout succeeded" | Must check `reason`, `readyReplicas`, `observedGeneration`, and rollout status. |
| "One Pod with clean logs means every replica is healthy" | Select a Pod from the right revision and compare Pods owned by the same controller. |
| "`kubectl logs --previous` shows logs from old deleted Pods" | It only shows the previous container session in the same Pod, if still retained. |
| "Editing a Pod directly is a permanent fix" | With controllers, fix the spec/config/dependency at the proper management level. |
| "No Warning Events means no errors occurred" | Events may have expired, been aggregated, not yet emitted, or not cover the symptom. |
| "An in-container health check alone proves the Service works" | Must verify selector, EndpointSlice, networking, and the user-facing endpoint. |

### Kubernetes References

- [Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/)
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [`kubectl logs`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
