# Distinguishing Transient Errors from Configuration Errors Requiring Human Fixes

Kubernetes can automatically restart containers, recreate Pods, reschedule workloads, and retry failed tasks. These mechanisms help a system recover when errors are short-lived, such as a node losing connectivity or a dependent service experiencing temporary overload. However, if the cause is a misconfiguration, insufficient permissions, a non-existent image, or a deterministic application bug, retrying usually just repeats the same failure.

It is essential to distinguish **errors likely to clear on retry** from **errors requiring changes to configuration, permissions, or application code**. Kubernetes does not understand the business cause of every failure. Controllers react to observed state and keep driving the system toward the declared desired state. If the desired state contains a broken configuration, controllers will persistently maintain a broken workload.

## 1. What Does Kubernetes Self-Healing Solve?

Kubernetes operates on a declarative model. Users describe the desired state, such as a Deployment needing three replicas. Controllers continuously compare actual state with desired state and act to reduce discrepancies.

Example with a Deployment:

1. The operator declares `replicas: 3`.
2. The Deployment controller creates or updates a ReplicaSet.
3. The ReplicaSet controller creates Pods to achieve three replicas.
4. The scheduler chooses nodes for unscheduled Pods.
5. The kubelet and container runtime on the node start the containers.
6. If a Pod is deleted, the ReplicaSet can create a replacement Pod; if a container exits inside a Pod, the kubelet handles it per `restartPolicy`.

```mermaid
flowchart TD
    A[Desired state] --> B[Controller compares desired and actual]
    B --> C{Any discrepancy?}
    C -->|No| D[Continue observing]
    C -->|Yes| E[Perform reconciliation action]
    E --> F[Kubelet / Scheduler / API controllers]
    F --> G[Actual state changes]
    G --> B
    D --> B
```

This loop is **reconciliation**. It can self-heal when external causes vanish without modifying the desired state. Yet controllers do not necessarily know why an application fails and do not automatically rewrite invalid configuration values.

### What Kubernetes Can Do Automatically

- Restart containers when they terminate according to `restartPolicy`.
- Create new Pods when Pods managed by Deployment, StatefulSet, DaemonSet, or Job are lost according to controller rules.
- Schedule unscheduled Pods when eligible nodes exist.
- Retry Pod creation or task execution according to controller backoff mechanisms.
- Update Service endpoints when Pod readiness changes.
- Replace Pods on other nodes when controllers and the scheduler can find suitable placement.

### What Usually Requires Human or Management-System Fixes

- Fixing a non-existent image tag/digest or wrong registry credentials.
- Adding missing ConfigMaps, Secrets, keys, or environment variables.
- Fixing misconfigured ports, paths, commands, arguments, or probes.
- Granting appropriate RBAC/IAM permissions or fixing ServiceAccounts.
- Adjusting resource requests/limits, node selectors, affinity, taints/tolerations, or unsatisfiable topology constraints.
- Fixing incompatible PVCs, StorageClasses, access modes, or CSI configurations.
- Fixing application code bugs that cause every startup attempt to fail.

## 2. How Transient Errors and Configuration Errors Differ

Transient failures can often clear when external conditions change or when retried after a wait. Configuration or deterministic failures typically persist until configuration, permissions, images, or source code are changed.

| Signal | Transient Error | Configuration/Deterministic Error |
| --- | --- | --- |
| Repeatability | May disappear on subsequent attempts | Usually recurs given the same inputs and environment |
| Environmental dependency | Often tied to network, node, registry, external service, or temporary capacity shortage | Often tied to manifests, credentials, images, permissions, ports, volumes, or code |
| Effectiveness of retries | May succeed after the service recovers | Typically repeats the same error and wastes resources |
| Handling approach | Wait within limits, retry with backoff, monitor recovery conditions | Identify root cause and fix config/permissions/image/code |
| Examples | DNS briefly unresponsive, registry timeout, node reboot | Wrong password, missing Secret, invalid image tag, probe hitting wrong port |

Not every error falls strictly into one bucket. `ImagePullBackOff` can stem from a temporary registry outage, but also from a non-existent image tag or invalid `imagePullSecret`. `FailedScheduling` can stem from nodes temporarily running out of CPU, or from a `nodeSelector` referencing a label absent on every node. Always read the specific cause rather than guessing from the status name alone.

### Four Questions to Classify an Error

1. **Can the failing condition change on its own?** A rebooting node can come back online; an incorrect `containerPort` value will not change by itself.
2. **Does the exact same failure occur across multiple attempts?** Identical exit codes and configuration messages across repeated restarts strongly suggest a deterministic error.
3. **Is there evidence from a dependent component?** The registry, DNS, storage backend, cloud API, or node may be experiencing an outage.
4. **Would a small change make the error vanish?** If fixing a Secret name, image tag, or RBAC role is a prerequisite, retries alone will not suffice.

## 3. Restart and Backoff Mechanisms

`restartPolicy` controls how the kubelet restarts containers within the same Pod:

| Value | Behavior When Container Terminates | Common Workload Types |
| --- | --- | --- |
| `Always` | Kubelet restarts container after every exit, including exit code `0` | Deployment, StatefulSet, DaemonSet, and standard Pods |
| `OnFailure` | Restarts container only when it exits with an error | Job Pods when retrying inside the same Pod is desired |
| `Never` | Does not restart container within the current Pod | Job Pods when the controller should create a new Pod for the next attempt |

Deployments, StatefulSets, and DaemonSets require Pod templates to use `Always`. Jobs only accept `OnFailure` or `Never`.

### Why Backoff Exists

If a container fails continuously, restarting immediately can create a tight loop consuming CPU, memory, connections, and logs. The kubelet applies an exponential backoff delay before trying to restart again. Delays typically start around 10 seconds, grow progressively, and cap around 5 minutes; exact details depend on the kubelet version and configuration.

`CrashLoopBackOff` indicates that a container has failed repeatedly and is waiting before its next restart attempt. It is a backoff state, not a root cause. Inspect the exit code, reason, previous-run logs, probes, and Pod events.

### Container Restart Is Not Pod Replacement

- When a container restarts, the Pod UID usually stays unchanged; the new container gets a new container ID. Pod volumes like `emptyDir` and PVCs remain attached to the Pod.
- When a Pod is deleted and the controller creates a new Pod, the Pod UID changes. The old container's writable layer does not carry over to the new Pod; volume persistence depends on storage type and policy.

If a Pod is repeatedly being recreated, investigate why a controller or node is removing the Pod. If only a container restarts within the same Pod, focus on the process, probes, resources, and runtime.

## 4. When Retries Help vs. When They Cause Harm

Retries are appropriate when an error is likely to clear within a reasonable timeframe, such as a brief timeout to a dependent API. Retries cannot fix a wrong password, an incompatible schema, or a missing config file.

A sound retry policy should include:

- **Bounded attempt count:** prevents infinite loops on finite tasks.
- **Exponential backoff:** increases wait intervals between attempts.
- **Jitter:** adds randomness so multiple clients do not retry at the exact same moment.
- **Overall timeout:** caps total wait duration across the entire operation.
- **Error classification:** retry only transient errors; authentication failures or invalid requests usually need to stop and surface errors.
- **Idempotency:** ensures retries do not create duplicate side effects, especially for writes or payments.
- **System-wide retry limits:** avoids each layer retrying independently and multiplying requests exponentially.

For example, an application calling a payment service can retry transient connection errors with backoff and an idempotency key. If the service returns `401` authentication failure due to expired credentials, the application must refresh credentials or require administrative action; retrying with the same token will not help.

### Retry Storms and Incident Amplification

Suppose 100 Pods simultaneously call an overloaded database. If every Pod retries continuously, the database receives even more requests right when its capacity is degraded. This increases latency, causes more timeouts, and triggers even more retries.

To avoid amplification:

- Use exponential backoff and jitter.
- Set timeouts and retry budgets per request.
- Use circuit breakers in the application or service mesh when appropriate.
- Cap connections and concurrency to dependencies.
- Never let a liveness probe restart all Pods merely because a database is temporarily unreachable.
- Use readiness to stop receiving requests if a Pod genuinely cannot serve.

## 5. Classifying Errors by Pod Lifecycle Stage

Diagnosis is faster when you pinpoint which stage failed: API admission, scheduling, image pull, volume mount, container startup, health check, or request handling.

| Stage | Potentially Transient Errors | Configuration/Deterministic Errors | First Inspection Direction |
| --- | --- | --- | --- |
| API request/admission | API server or webhook temporarily unresponsive | Invalid schema, policy denial, missing required field | Response from `kubectl apply`, admission events, and webhook logs |
| Scheduling | Node temporarily lacks CPU/memory or is cordoned | Non-matching node selector, untolerated taint, impossible topology constraint | `kubectl describe pod`, node labels, taints, and allocatable |
| Image pull | Registry timeout, DNS or registry network disruption | Invalid image tag, private image missing credentials, registry permission denied | Pod events, image name, `imagePullSecrets`, registry status |
| Volume mount | CSI controller/node plugin or storage backend temporarily failing | Bad PVC, non-existent StorageClass, incompatible access mode/topology | PVC/PV events, VolumeAttachment, and CSI logs |
| Container startup | Node/runtime busy, slow-starting dependency | Bad command/args, missing environment variable, missing binary or library | Container logs, exit code, Pod events |
| Health check | Dependency temporarily slow, app warming up | Wrong probe path/port, overly short timeout, liveness checking wrong condition | Probe events, probe configuration, and application logs |
| Runtime request | Network timeout or overloaded dependency | Wrong credentials, wrong endpoint, incompatible schema/config | Application logs, traces, DNS, network policy, and dependency health |

## 6. Scheduling: Insufficient Capacity or Bad Constraints?

A `Pending` Pod does not mean the cluster is broken. The scheduler simply has not yet found a node satisfying all requirements.

### Situations That May Resolve on Their Own

- A node is rebooting or temporarily `NotReady`.
- Another workload finishes and frees CPU/memory.
- An autoscaler provisions a new node, if Cluster Autoscaler is configured and infrastructure quota/capacity exists.
- A volume finishes detaching from an old node and becomes attachable.

### Situations Requiring Configuration Fixes

- `nodeSelector` requires a label that does not exist.
- Node affinity or topology spread constraints exclude every node.
- The Pod requests a GPU or extended resource unavailable in the cluster.
- A taint has no matching toleration.
- A PVC has a topology incompatible with the nodes the Pod is allowed to run on.
- CPU/memory requests exceed the capacity of every eligible node.

`FailedScheduling` messages typically specify which conditions failed. Do not lower requests or drop constraints without first verifying what resources and placement the workload genuinely needs.

## 7. ImagePullBackOff: Network Glitch or Bad Image Details?

Kubernetes must pull images before starting containers. If pulling fails, a Pod can transition to `ErrImagePull` and then `ImagePullBackOff`.

| Cause | Classification Possibility | Action |
| --- | --- | --- |
| Registry temporarily unreachable | Potentially transient | Check registry/network/DNS; let kubelet retry with backoff |
| Registry rate limit or overload | Potentially transient or requires quota increase | Inspect responses and pull limits; use cache/mirror if appropriate |
| Non-existent image tag or digest | Image reference error | Fix image reference and redeploy |
| Private registry missing `imagePullSecrets` | Credential configuration error | Create/update registry Secret and attach to ServiceAccount/Pod |
| Credential expired or revoked | Identity/permission error; needs valid credentials | Refresh credentials and verify pull permissions |
| Node does not trust registry CA | Trust/runtime configuration error | Install CA properly per node/runtime procedure |

Retries can succeed once a registry recovers. If an image tag is wrong or credentials are invalid, every retry repeats the same error. Always read the message in Pod Events instead of stopping at `ImagePullBackOff`.

## 8. Container Startup and CrashLoopBackOff

A container can exit immediately after starting due to a bad command, missing environment variable, configuration error, unavailable dependency, or code bug.

Fields to inspect:

- `state.waiting.reason`, `state.terminated.reason`, `exitCode`, and `signal`.
- `lastState.terminated` to check the previous run.
- `restartCount` to see how many times the container has restarted.
- `kubectl logs --previous` to view logs before the most recent restart.
- Pod Events to catch mount errors, image pull issues, probe failures, or runtime errors.

Example:

```bash
kubectl get pod <pod-name> -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c <container-name>
kubectl logs <pod-name> -c <container-name> --previous
```

### Interpreting Exit Codes

Exit codes point you in the right direction, though they do not prove the cause by themselves:

| Signal | Possible Meaning | What to Verify |
| --- | --- | --- |
| `0` | Process exited successfully | With Deployment/DaemonSet, `Always` still restarts the container; command may have exited unintentionally |
| `1` | General application error | Logs, exceptions, configuration, and dependencies |
| `126` | Command may not be executable | File permissions, binary, mounts, and shell |
| `127` | Command not found | Image, PATH, command/args |
| `137` | Process typically received SIGKILL; may be OOM or forced kill | `reason`, memory usage, node pressure, and termination events |
| `139` | Possible segmentation fault | Application logs, runtime, and native library errors |

Exit codes depend on the application and shell. For example, `137` does not automatically prove OOMKilled; inspect `reason` in container status and node events.

### Application Bug or Configuration Error?

- If logs report missing environment variables or unreadable config files, check ConfigMap/Secret, keys, mount paths, and namespace.
- If logs report authentication failures, check credentials, expiration, RBAC/IAM, and rotation timing.
- If logs report parse errors, check format, schema version, and configuration values.
- If the process was OOMKilled, check memory requests/limits and actual usage; raise limits only when the workload legitimately needs more memory.
- If the process died due to dependency timeouts, check DNS, routing, NetworkPolicy, firewalls, and dependency health before modifying liveness.

## 9. Probes: Distinguishing Unready from Requiring a Restart

Readiness, liveness, and startup probes trigger different responses:

| Probe | On Failure | Restarts Container? | When to Use |
| --- | --- | --- | --- |
| Readiness | Container/Pod becomes NotReady; endpoint is removed from normal Service traffic | No | Application cannot accept requests yet, but can keep running and recover |
| Liveness | Kubelet terminates container after failure threshold | Yes, per restart policy | Process is hung or cannot recover on its own |
| Startup | Kubelet terminates container if startup does not succeed within limit | Yes, per restart policy | Application has a slow startup or bootstrap phase |

Example: a database is temporarily unreachable. Readiness can return false to stop sending requests to the Pod. If liveness also checks the database, all Pods may restart simultaneously even though their processes are healthy and merely waiting for the database to recover.

A misconfigured probe is a configuration error. For example, `/healthz` actually listens on port 8080, while the probe calls port 80; the kubelet will mark it failed repeatedly. Retries cannot fix a wrong port. Check the endpoint, port, scheme, timeout, threshold, and startup duration.

## 10. Jobs and Retry Limits

A Job is a finite workload. The controller tracks successful completions and failures; `backoffLimit` bounds how many failures are allowed before the Job is marked Failed. The default `backoffLimit` is typically 6 if unspecified.

Two retry approaches:

- `restartPolicy: OnFailure`: kubelet restarts failed containers within the same Pod; container restarts count toward the Job's backoff mechanism.
- `restartPolicy: Never`: failed Pods are retained for inspection, and the Job controller can create a new Pod for the next attempt.

Example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-export
spec:
  backoffLimit: 3
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: example.com/finance/exporter:2.1
          args: ["--period", "daily"]
```

`backoffLimit` caps failure attempts; `activeDeadlineSeconds` caps total allowed Job runtime. If the program always fails due to wrong arguments or missing permissions, the Job will retry up to the limit and then fail. You must fix the root cause and create a new Job or rerun it procedurally.

Tasks needing retries must be idempotent or prevent duplicate execution. If an earlier run wrote partial data before the Pod was lost, the next attempt must know how to resume safely or clean up incomplete state.

## 11. ConfigMap, Secret, RBAC, and Configuration Dependency Errors

The following errors typically do not clear when the kubelet restarts containers:

| Error | Why Retrying Is Not Enough | Fix Required |
| --- | --- | --- |
| Missing ConfigMap | Pod cannot fetch the referenced object | Create the right ConfigMap in the namespace or fix the reference name |
| Secret missing key | Container lacks the required value | Add the key and verify the credential issuer |
| Wrong/expired password | Target system rejects the same credentials | Rotate or reissue credentials, then reload consumers |
| ServiceAccount lacks permissions | API server keeps returning `Forbidden` | Fix Role/RoleBinding with minimum required permissions |
| Invalid image pull credentials | Registry keeps rejecting authentication | Fix `imagePullSecret` or workload identity |
| Wrong probe port/path | Kubelet hits the wrong endpoint on every check | Fix probe to match the actual application |
| Incompatible config schema | Application parses the same bad data on every run | Fix configuration or application version |

When updating a Secret or ConfigMap:

- Environment variables already injected into a container do not update automatically; a restart/rollout is needed to pick up new values.
- Secret/ConfigMap volumes can be updated with eventual consistency; the application must re-read files or reload.
- Mounts using `subPath` do not receive automatic updates.
- After fixing, verify all replicas are using the desired configuration version and dependencies accept the new values.

## 12. Storage and Attach/Mount Errors

Pods can remain in `Pending` or `ContainerCreating` because volumes cannot attach/mount. Some storage errors are transient, such as a restarting CSI controller or slow backend. Others require fixes, such as a non-existent StorageClass, unsupported access mode, or incompatible zone.

| Symptom | Potentially Transient When | Needs a Fix When |
| --- | --- | --- |
| PVC `Pending` | Provisioner is working or backend is briefly slow | Wrong StorageClass/provisioner, insufficient quota, or unsatisfiable topology |
| `FailedAttachVolume` | Prior attach/detach not yet finished or CSI backend briefly failing | Volume does not support node/zone or driver config is wrong |
| `Multi-Attach error` | Volume is still detaching from old node | Two workloads request the volume in a way the backend does not support |
| `FailedMount` | Node plugin or backend briefly unresponsive | Wrong CSI Secret, permissions, filesystem, or mount options |

Inspect PVC/PV, StorageClass, VolumeAttachment, Pod Events, and CSI controller/node plugin logs. For StatefulSets, do not force-detach volumes while the old node might still be writing data; verify fencing and application state before failover.

## 13. Controllers Do Not Fix Bad Configurations

Controllers work strictly from the desired state stored in the API. If a Deployment requests image `orders:9.9` while the registry only has `orders:1.0`, the controller keeps maintaining a Pod template containing `9.9`. The kubelet keeps retrying image pulls with backoff; there is no automatic fallback to the nearest image.

Similarly:

- If a readiness probe points to the wrong port, the kubelet keeps probing that declared port.
- If a ServiceAccount lacks permissions, the API server keeps rejecting requests.
- If a node selector matches no nodes, the scheduler keeps finding no nodes.
- If a PVC requests an access mode unsupported by the driver, the provisioner cannot alter the request on its own.
- If an application has a bug causing the process to exit with the same error, the kubelet can restart it, but cannot patch the code.

When fixing configuration, update the authoritative source of declaration (GitOps repository, Helm values, Kustomize overlay, or manifest pipeline). Editing cluster objects directly while a GitOps controller still holds the old configuration can result in GitOps overwriting manual edits.

## 14. Diagnostic and Decision Workflow: Retry or Fix

A concise workflow applicable to Pods, Deployments, and Jobs:

1. **Determine scope:** One container, one Pod, one node, one namespace, or multiple workloads simultaneously?
2. **Pinpoint failure stage:** Admission, scheduling, image pull, volume mount, startup, probes, or runtime requests?
3. **Gather evidence:** Pod conditions, container state/exit codes, Events, current and `--previous` logs, node metrics, and dependency status.
4. **Classify root cause:** Is the error likely to clear on its own, or does it require changes to spec, credentials, permissions, images, or code?
5. **Choose action:** Bounded retries for transient errors; fix configuration source for deterministic errors; pause rollout if a new version introduces failures.
6. **Verify recovery:** Pods Ready, endpoints added back to Service, Job complete, rollout progressing, and dependencies free from retry storms.
7. **Record prevention:** Add alerts, validation, policies, configuration tests, or runbooks so the failure does not recur.

### Decision Matrix

| Evidence | Immediate Action | Next Action |
| --- | --- | --- |
| Dependency reports short outage, errors drop after waiting | Retry with backoff and timeout | Monitor dependency, limit concurrency, and alert |
| Node NotReady but recovering | Let controller/scheduler handle; check remaining replicas | Verify capacity and cause of node disconnection |
| Registry timeouts across multiple nodes | Check registry/network; avoid extra rollouts if images fail to pull | Restore registry/mirror and monitor pull rates |
| Wrong image tag, missing Secret, or `Forbidden` | Stop futile retries/rollouts and fix configuration source | Verify new Pods use the right image/credentials/permissions |
| Probe repeatedly failing on same port/path | Inspect manifest and application endpoint | Fix probe, roll out, and verify Ready condition |
| Job failing with same exit code across attempts | Stop or let Job hit limit per policy | Fix parameters, code, or dependency; rerun with idempotency |
| Repeated PVC/CSI errors | Avoid deleting claims or force-detaching while data state is unclear | Inspect topology, driver, and backend state |

## 15. Useful Observation Commands

```bash
# Pod status, restart count, and node
kubectl get pods -A -o wide

# Detailed status, reason, and events
kubectl describe pod <pod-name> -n <namespace>

# Current and previous run logs
kubectl logs <pod-name> -c <container-name> -n <namespace>
kubectl logs <pod-name> -c <container-name> -n <namespace> --previous

# Deployment and rollout status
kubectl get deployments,replicasets -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>

# Jobs and PVCs
kubectl get jobs,pods,pvc -n <namespace>
kubectl describe job <job-name> -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>

# Recent events
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp

# Node health and resources
kubectl get nodes
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -n <namespace>
```

`kubectl top` requires metrics-server or an equivalent metrics source. Events can be garbage-collected over time; gather them early and correlate them with logs and metrics by timestamp. Never conclude a root cause from a single status label like `CrashLoopBackOff` or `Pending`.

## 16. Common Misconceptions

- **Kubernetes fixes all errors automatically because it has self-healing:** Incorrect. It maintains desired state and performs retries/recreation; broken configurations still need fixing.
- **`CrashLoopBackOff` is the root cause:** Incorrect. It is a waiting state between restarts; examine exit codes, logs, probes, and events.
- **More retries always mean better recovery:** Incorrect. Unbounded retries can trigger retry storms and overload dependencies further.
- **`ImagePullBackOff` is always a temporary registry outage:** Incorrect. Wrong tags, credentials, or CA settings cause every attempt to fail.
- **A `Pending` Pod always means the cluster lacks CPU:** Incorrect. Constraints, taints, affinity, GPUs, volume topology, or quotas can also block scheduling.
- **Failed readiness restarts the container:** Incorrect. Readiness removes endpoints from traffic; liveness/startup probes are what can terminate containers.
- **Jobs retry indefinitely:** Incorrect. Jobs have `backoffLimit` and can also have `activeDeadlineSeconds` to bound retries.
- **Controllers automatically switch to a working image version:** Incorrect. They use the exact image declared in the Pod template.
- **Editing objects directly in the cluster always sticks:** Incorrect if GitOps or pipelines continuously reapply the old configuration source.
- **Deleting a Pod fixes any error:** Incorrect. The new Pod usually repeats the same failure if the cause lies in the spec, dependencies, or data.

## Self-Check

**Scenario 1:** A Deployment has three replicas. One Pod is deleted because a node lost connectivity; the other two Pods keep serving. Is this a transient failure? What can Kubernetes do automatically, and what should be monitored?

**Scenario 2:** A Pod is in `ImagePullBackOff`. How do you distinguish a temporary registry outage from a wrong image tag or missing credentials?

**Scenario 3:** A container is in `CrashLoopBackOff`, with identical exit codes and logs across repeated restarts. Why should you not just increase retry counts? What information should be inspected first?

**Scenario 4:** A Deployment Pod is not Ready because the readiness probe calls the wrong port. Why does restarting the container not fix this error? Where must it be fixed?

**Scenario 5:** A Job runs a data-writing task, fails, and gets a new Pod to retry. What conditions prevent duplicate writes or partial data corruption?

**Scenario 6:** GitOps keeps reverting an image tag back to the old version after an operator edits a Deployment directly. Which source must be updated for the change to persist?

Suggested answers:

1. Node disconnection can be a transient failure. The ReplicaSet can create a replacement Pod and the scheduler can pick a suitable node once the cluster stabilizes. Monitor Node conditions, Ready replica count, Pod events, capacity, and EndpointSlice.
2. Read Pod Events for DNS/timeout errors, rate limits, `not found`, `unauthorized`, or CA errors. Cross-check the image reference, registry status, `imagePullSecrets`, and credential permissions.
3. Backoff only slows down the next attempt and does not fix deterministic errors. Inspect `lastState`, exit code/reason, `kubectl logs --previous`, Pod Events, command/args, config, Secrets, probes, and resource pressure.
4. The kubelet keeps hitting the wrong port per the manifest; restarting does not alter configuration. Fix `readinessProbe` in the Deployment's declarative source, then roll out and verify the Pod becomes Ready.
5. Tasks need idempotency keys, transactions, or checkpoints, clear commit boundaries, and cleanup/recovery procedures for partial state. Retries require backoff and attempt limits.
6. Update the authoritative GitOps repository, Helm values, or Kustomize overlay, then let the pipeline/controller apply the change.

Self-healing works well when errors can resolve without changing the desired state. When errors recur with the same cause, use logs, events, container states, and scheduling conditions to identify the configuration or component that needs fixing. Bounded retries help weather brief disruptions; fixing the right configuration source prevents controllers from endlessly repeating a broken state.
