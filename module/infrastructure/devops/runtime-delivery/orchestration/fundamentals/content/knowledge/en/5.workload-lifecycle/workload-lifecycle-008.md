# Handling Crash Loops and Backoff Delays Between Attempts

## When a container repeatedly starts and stops

In a Kubernetes cluster, a Pod is assigned to kubelet on a node for execution. If the main process in a container exits, is killed by the operating system, or is detected as unhealthy by a probe, kubelet may restart the container depending on the Pod's restart policy and workload type. When a container fails repeatedly within a short window, Kubernetes progressively increases the wait interval between restarts. In `kubectl get pods`, this condition is commonly identified by the `CrashLoopBackOff` status.

This situation often occurs when an application fails to start: misconfiguration, missing environment variables, unreachable dependencies, incorrect file permissions, exiting due to an error, or being killed for exceeding memory limits. It can also occur when a liveness probe is configured too aggressively, causing kubelet to repeatedly terminate the container before the application finishes starting.

It is important to understand that `CrashLoopBackOff` describes how Kubernetes is waiting before the next attempt. It is a **reason in the container's waiting state**, not a separate Pod phase and not an indicator of the root cause. To resolve it properly, find why the container terminated, identify what triggered the restart, and check the condition causing the next startup attempt to keep failing.

## Pod restart policies

The `spec.restartPolicy` field determines how kubelet handles terminated containers. The policy applies to containers in the Pod:

| Policy | Behavior when container terminates |
|---|---|
| `Always` | Always attempts to restart the container, even if the process exits with code 0. This is the Pod default and the policy used for Deployment Pod templates. |
| `OnFailure` | Restarts the container when the process exits with a nonzero code. |
| `Never` | Does not restart the container after it terminates. |

Example declaring a Pod with `OnFailure`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: batch-check
spec:
  restartPolicy: OnFailure
  containers:
    - name: check
      image: busybox:1.36
      command: ["sh", "-c", "./run-check.sh"]
```

`restartPolicy` controls container restart behavior within a single Pod. It does not determine how many Pods a Deployment maintains. For a Deployment, the ReplicaSet ensures the desired number of Pods; if a Pod is deleted or no longer exists, the controller can create a new Pod. The new Pod gets a new UID identity and begins its own lifecycle. Therefore, distinguish a container restarted within the same Pod from a replacement Pod created by a controller.

Deployments and DaemonSets require `restartPolicy: Always` in their Pod templates. Jobs typically use `OnFailure` or `Never` to control how failed containers are handled; the Job controller tracks attempt counts and completion criteria for batch workloads. Do not choose a policy solely based on the error name you see: determine whether the workload is a continuously running service or a finite task.

## Why does Kubernetes increase the wait delay?

If kubelet restarted a container immediately after every failure, a broken application could spawn a storm of startups, consuming CPU, memory, and I/O while hammering struggling dependencies. **Exponential backoff** progressively increases the delay between attempts to slow the loop and give external conditions a chance to recover.

Under common default settings, the delay starts around 10 seconds, doubles across consecutive failures, and caps at roughly 5 minutes. If the container runs stably long enough (about 10 minutes by default), the backoff counter resets. Exact observed timings can vary by Kubernetes version and kubelet configuration.

Illustrative progression of increasing delays:

```text
Failure attempt    Wait before next attempt
1                  ~10 seconds
2                  ~20 seconds
3                  ~40 seconds
4                  ~80 seconds
5                  ~160 seconds
6 onward           keeps increasing, capped around 300 seconds
```

These numbers illustrate the backoff trend, not a guaranteed exact schedule for every cluster. Events, container termination timing, kubelet processing time, and specific configuration can alter the observed timing.

Backoff only throttles retry cadence. It does not fix configuration, restore dependencies, or make the application healthier. If the underlying cause remains, the container will keep failing after each wait. Once the cause is fixed, the next attempt can succeed; if the container stays healthy long enough, backoff resets.

## Distinguishing restarts from other failure states

Not every non-running Pod is in `CrashLoopBackOff`. Before investigating, identify the exact status:

| Indicator | Common meaning | First place to check |
|---|---|---|
| `Pending` | Pod has not been scheduled or cannot complete preparation steps | Events, requests/limits, node selectors, taints/tolerations, PVC |
| `ErrImagePull` / `ImagePullBackOff` | Unable to pull image | Image name/tag, registry, `imagePullSecret`, network, and permissions |
| `CreateContainerConfigError` | Cannot create container due to invalid configuration reference or declaration | ConfigMap, Secret, keys, volume mounts, and Pod spec |
| `CrashLoopBackOff` | Container ran but repeatedly terminated and is waiting before the next restart | Current and previous logs, exit code, reason, probes, resources |
| `OOMKilled` | Container was terminated for out-of-memory via OOM killer | Memory limit, memory consumption, app logs, and node pressure |
| `Running` with `Ready=False` | Container is running, but the Pod does not meet readiness criteria | Readiness probe, dependencies, and Pod conditions |

A Pod can be in the `Running` phase while a container inside it is `Waiting` with reason `CrashLoopBackOff`, or while another container is still running. Pod phase, container state, readiness, and restart count are distinct signals; inspect them together.

## How do probes affect the container lifecycle?

Kubernetes provides three common probe types to evaluate applications:

- **Startup probe:** determines whether the application has finished starting. While the startup probe has not succeeded, liveness and readiness probes are not executed. This probe is useful for slow-starting applications.
- **Liveness probe:** checks whether the process is still working properly. If consecutive probe failures exceed `failureThreshold`, kubelet terminates the container and handles it per `restartPolicy`.
- **Readiness probe:** determines whether the container is ready to accept traffic. When readiness fails, the Pod is marked unready and typically removed from corresponding serving endpoints; kubelet does not restart the container solely because a readiness probe failed.

Example Deployment configuration with startup, liveness, and readiness probes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:1.8.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
```

In this example, the startup probe gives the application up to roughly 150 seconds based on the check schedule to report startup completion. Once the startup probe succeeds, liveness and readiness begin operating. If the liveness endpoint errors repeatedly, kubelet can restart the container; if only the readiness endpoint errors, the container stays running while the Pod is kept out of traffic.

Probes must accurately reflect application state. Liveness should detect unrecoverable process conditions, such as deadlocks. If liveness checks an external dependency that can suffer transient interruptions, all replicas may restart at once and worsen the incident. Readiness is better suited to temporarily halting traffic when the application cannot serve. Startup probes prevent liveness from concluding the application failed during legitimate startup.

## Finding the root cause from status, events, and logs

When you see `CrashLoopBackOff`, gather evidence before modifying the workload. Start by identifying the Pod, node, container, restart count, and most recent termination state:

```bash
# List Pods and restart counts
kubectl get pods -n production -o wide

# View detailed status, probes, and Pod events
kubectl describe pod catalog-api-7d8f9c7b6d-ab123 -n production

# View logs of the current run
kubectl logs catalog-api-7d8f9c7b6d-ab123 -n production -c api

# View logs of the most recently terminated container run
kubectl logs catalog-api-7d8f9c7b6d-ab123 -n production -c api --previous

# View the latest events in the namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

`kubectl logs --previous` is especially helpful because logs of the process that just terminated often contain startup errors not yet shown in current logs. In multi-container Pods, specify `-c` to read the right container. If the failing container is an init container, check the init container name and read that container's logs.

In the `Last State` section of `kubectl describe pod`, pay attention to `Reason`, `Exit Code`, `Started`, and `Finished`. Common patterns:

- `Reason: OOMKilled`: the container was terminated for exceeding memory limits. Check memory limit, memory request, memory usage trends, and logs immediately prior to termination.
- Nonzero exit code: the process reported an error or the entrypoint script exited with failure. Read logs and verify the command, arguments, environment variables, file permissions, and dependencies.
- Exit code 0 yet container still restarts: with `restartPolicy: Always`, even a clean exit of the main process triggers a restart. Verify whether the application is designed to run continuously or is executing a finite task.
- Events show probe failures: check endpoint, port, timeout, `initialDelaySeconds`, `periodSeconds`, `failureThreshold`, and actual startup duration.
- `FailedMount` or configuration errors: inspect PVC, Secret, ConfigMap, keys, and mount paths.

Additional commands for viewing configuration and rollout history:

```bash
# View Pod as YAML, including container state and lastState
kubectl get pod catalog-api-7d8f9c7b6d-ab123 -n production -o yaml

# View related ReplicaSets and Deployment
kubectl get deployment,replicaset,pods -n production -l app=catalog-api

# Check rollout history and status
kubectl rollout history deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production
```

## Common startup failure causes

### Incomplete or incorrect application configuration

An application may exit immediately when missing environment variables, unable to read configuration files, or missing keys in a Secret/ConfigMap. Verify variable names, key names, namespaces, and references in the Pod spec. Do not print secret values to logs or share them in incident reports; verify only their presence and required access permissions.

### Unready dependencies

An application may connect to a database, message broker, or internal service at startup. If the dependency is unready, the process may exit right away instead of retrying. Clarify expected application behavior: a long-lived service should normally implement bounded retries with backoff at the application layer, readiness should reflect serving capability, and liveness should check only whether the process itself is stuck. Avoid having every replica restart simultaneously just because a shared dependency is briefly interrupted.

### Incorrect command or image

An incorrect `command`, `args`, entrypoint, image architecture, or tag can cause the process to exit immediately. Check the image digest, actual command, file execute permissions, and image-to-node compatibility. If the image cannot be pulled, the status is normally `ErrImagePull` or `ImagePullBackOff`, unlike `CrashLoopBackOff`, which occurs after the container has been created and started.

### Insufficient resources or OOM

If the application exceeds its memory limit, the container can be `OOMKilled` and restarted. If the node lacks resources, the Pod may fail to schedule in the first place. Distinguish scheduling-level resource shortages from a container that ran and was killed by OOM. Inspect requests, limits, metrics, node conditions, and usage trends before raising limits; higher limits can also overload nodes if aggregate capacity is not accounted for.

### Misconfigured probes

A liveness probe may target the wrong port or path, or have too short a timeout. An application needing 90 seconds to start while liveness begins after 10 seconds can be caught in repeated restarts before becoming ready. Use a startup probe with suitable thresholds, configure readiness separately, and verify the health endpoint genuinely reflects application health.

## Controlled remediation workflow

An effective investigation workflow can follow this order:

1. **Confirm the exact workload:** locate the namespace, Deployment/StatefulSet/Job, Pod, container, and node. Determine whether new Pods are being created or a container inside the same Pod is restarting.
2. **Collect evidence:** record restart count, `Last State`, exit code, reason, events, current logs, and `--previous` logs; note timestamps to compare attempts.
3. **Classify the error:** distinguish self-exit, `OOMKilled`, liveness probe failure, mount/configuration error, image pull error, and scheduling issues.
4. **Fix the root cause:** update configuration, permissions, dependencies, resources, image, or probes in the authoritative management source. When using GitOps, update the repository so the next sync does not revert the fix.
5. **Observe the next attempt:** watch the new Pod or container restart, inspect events and logs, and check readiness and rollout status.
6. **Confirm stability:** verify restart count stops increasing, replicas are ready, the workload serves traffic normally, and dependencies are healthy.

```mermaid
flowchart TD
    A[Detect repeated container restarts] --> B[Inspect Pod, container state, and events]
    B --> C{Did container run then exit?}
    C -->|No| D[Investigate scheduling, image pull, or container config]
    C -->|Yes| E[Read logs and logs --previous]
    E --> F[Check exit code, OOMKilled, and probes]
    F --> G[Identify root cause]
    G --> H[Fix config or app in authoritative source]
    H --> I[Monitor next startup]
    I --> J{Workload stable and Ready?}
    J -->|No| B
    J -->|Yes| K[Verify rollout and service]
```

Do not repeatedly delete Pods as a default workaround. If the Deployment still specifies the same broken configuration, the controller creates a replacement Pod and the loop continues. Deleting a Pod can be useful to force recreation after fixing the root cause or to clear a stuck state, but it is no substitute for diagnosis.

If a new release introduced the failure, consider rolling back the Deployment to a stable revision after reviewing history and impact:

```bash
kubectl rollout undo deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production
```

Rollback changes the Deployment's Pod template revision; it does not automatically revert every dependent resource such as Secrets, mounted ConfigMaps, database migrations, or mutated data. Scope the rollback carefully and monitor the application afterward.

## Backoff, retries, and application resilience

Kubelet backoff and application retries operate at two different layers. Kubelet waits between container restarts after a container exits. An application can retry a network request, database connection, or transient operation while the process stays running. Both require bounds and proper error handling.

For a service depending on a database, for example, the application can retry connections using exponential backoff with jitter, rate-limit log output, and continue serving features that do not depend on the database if the design permits. The readiness probe can keep the Pod out of traffic until essential capabilities are ready. The liveness probe should focus on detecting internal unrecoverable process hangs. This coordination avoids restarting every replica when a shared dependency experiences a brief outage.

If every replica retries in lockstep or restarts simultaneously right as the database recovers, the system can generate a thundering-herd spike. Jitter, retry budgets, circuit breakers, sensible timeouts, and backoff help spread the load. When designing, consider application retry policies, kubelet backoff, and upstream client timeouts together to avoid multiplicative retry amplification across layers.

## What to verify after remediation

- Restart count stops increasing over a sufficiently long observation window.
- `Last State` stops recording the same error and the container is no longer in `CrashLoopBackOff`.
- Startup and liveness probes succeed; the readiness condition accurately reflects traffic-serving ability.
- The Deployment meets its target `updatedReplicas`, `readyReplicas`, and `availableReplicas`.
- New events no longer repeat image, mount, probe, or resource errors.
- The application connects to dependencies, handles requests normally, and does not generate abnormal retry traffic.
- Changes have been persisted to the authoritative configuration source so the next deployment or GitOps sync does not reintroduce the issue.

In container orchestration, crash loops and backoff are part of the mechanism that maintains workloads through failures. Understanding restart policies, container states, probes, events, and logs helps operators separate symptoms from causes, fix the right layer, and confirm stable workload recovery.
