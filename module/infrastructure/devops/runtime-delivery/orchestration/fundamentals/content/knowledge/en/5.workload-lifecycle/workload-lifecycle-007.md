# Configuring Restart Policies by Workload Type

When a container terminates, Kubernetes needs to know whether to start that container again inside the same Pod. This decision is expressed by `restartPolicy` in the Pod spec. The right value depends on the workload's lifecycle: continuously serving applications must be kept running, whereas finite tasks must terminate upon completion and let the Job controller manage retry attempts.

For `Deployment`, `StatefulSet`, and `DaemonSet`, the Pod template's restart policy must be `Always`. For `Job` and `CronJob`, the Pod template may only use `OnFailure` or `Never`. Understanding these constraints helps avoid invalid manifests, unintended restart loops, and confusion between restarting a container and creating a replacement Pod.

## 1. What does restartPolicy control?

`restartPolicy` is a Pod-level policy enforced by kubelet when a container inside the Pod terminates. It determines whether kubelet restarts the container inside the current Pod.

| Value | Behavior when container terminates | Common use cases |
| --- | --- | --- |
| `Always` | Restarts the container after every termination, even when exit code is `0` | Continuously running apps such as APIs, web servers, databases, or agents |
| `OnFailure` | Restarts the container only when it terminates with an error (nonzero exit code) | Tasks that can retry within the same Pod; commonly used with Jobs |
| `Never` | Does not restart the container in the current Pod | Finite tasks that should let the Pod terminate cleanly so the Job controller handles the next attempt |

If omitted in a standalone Pod, the Kubernetes default is `Always`. For controller-managed workloads, specify a value supported by that resource type.

The policy applies to containers belonging to the Pod. In a multi-container Pod, kubelet handles the terminated container per policy; other running containers are not necessarily restarted at the same time. `restartPolicy` is not a policy for restarting an entire node or an entire application.

## 2. Distinguishing container restarts from Pod replacement

These are two distinct actions:

- **Container restart:** kubelet on the node continues managing the same Pod and asks the container runtime to recreate the container. The Pod retains its UID; the new container may have a different container ID and its restart count increments.
- **Pod replacement:** the old Pod is deleted or deemed no longer viable; the workload controller creates a new Pod to achieve the desired state. The new Pod gets a new UID and must be placed by the scheduler onto a suitable node.

```mermaid
flowchart TD
    A[Container terminates] --> B{Pod restartPolicy}
    B -->|Always| C[Kubelet restarts container]
    B -->|OnFailure| D{Nonzero exit code?}
    D -->|Yes| C
    D -->|No| E[Container completed]
    B -->|Never| E
    C --> F[New container in same Pod]
    E --> G[Pod may become Succeeded or Failed]
    G --> H{Managed by workload controller?}
    H -->|Job| I[Job controller evaluates next attempt]
    H -->|Deployment / StatefulSet / DaemonSet| J[Controller maintains Pod per desired state]
```

The diagram shows the general principle. Controllers have their own rules: continuously running workloads require `Always`; Jobs evaluate results and retry limits according to Job configuration.

For example, when an API container exits with code `1` in a Deployment Pod, kubelet restarts that container inside the same Pod. When an operator deletes the API Pod, the ReplicaSet creates a replacement Pod with a new UID. Changing `restartPolicy` does not turn a container restart into a rollout operation.

## 3. Policies by workload type

| Workload type | Valid restartPolicy in Pod template | Why |
| --- | --- | --- |
| Standalone Pod | `Always`, `OnFailure`, `Never` | The Pod creator chooses behavior after container termination |
| `Deployment` | `Always` | Deployment keeps applications running continuously via ReplicaSet |
| `StatefulSet` | `Always` | StatefulSet maintains Pods with stable identities; apps must stay alive so members can serve or join the cluster |
| `DaemonSet` | `Always` | Node-level agents or processes must keep running on target nodes |
| `Job` | `OnFailure` or `Never` | Job manages finite work and retry counts |
| `CronJob` | `OnFailure` or `Never` in Job template | Each scheduled run creates a Job; the policy applies to that Job's Pods |

The Kubernetes API validates these constraints. Setting `restartPolicy: OnFailure` in a Deployment, StatefulSet, or DaemonSet template makes the manifest invalid. For Jobs and CronJobs, `Always` is rejected because a container could keep restarting inside the Pod forever and never report completion to the Job.

## 4. Continuously running workloads: Deployment, StatefulSet, and DaemonSet

These workloads represent processes that must be maintained. When a container terminates, kubelet restarts it inside the same Pod per `Always`, regardless of exit code.

### Deployment

Deployments typically run APIs, web frontends, or stateless workers. If a process exits due to an error, kubelet restarts the container. The ReplicaSet still manages the Pod count; it does not create a new Pod just because a container exited and is being restarted by kubelet.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-api
  template:
    metadata:
      labels:
        app: web-api
    spec:
      restartPolicy: Always
      containers:
        - name: api
          image: example.com/team/web-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
```

`restartPolicy: Always` is both required for Deployment Pod templates and the default. When a container fails repeatedly, its restart count increases and kubelet applies increasing wait intervals. If the bug is in application code or configuration, repeated restarts will not fix the root cause on their own.

### StatefulSet

StatefulSets are used for members requiring stable identity and storage. `Always` keeps each Pod's process restarting when its container terminates. However, a container restarting does not mean data is consistent or the member can rejoin the cluster successfully. The application must handle recovery, log replay, replication, and leader election according to its data design.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
spec:
  serviceName: database-headless
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      restartPolicy: Always
      containers:
        - name: database
          image: example.com/team/database:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 20Gi
```

This manifest only illustrates the relationship between StatefulSet, restart policy, and PVCs. Real configurations require Services, probes, resource requests/limits, security settings, and proper database configuration. If a container fails repeatedly during data recovery, inspect logs and replication status instead of merely increasing restart tolerance.

### DaemonSet

DaemonSets typically run monitoring agents, log collectors, or node-supporting components. The agent must remain alive as long as the node stays in the target set; thus the Pod template uses `Always`.

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
spec:
  selector:
    matchLabels:
      app: node-agent
  template:
    metadata:
      labels:
        app: node-agent
    spec:
      restartPolicy: Always
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: agent
          image: example.com/platform/node-agent:1.0
```

If the agent exits cleanly with code `0`, kubelet still restarts the container because DaemonSet is designed for persistent processes. If the requirement is to run a one-off task on each node and then exit, choose a Job or appropriate batch design instead of a DaemonSet.

## 5. Finite tasks: Job and CronJob

A Job manages work that needs to finish. Pod termination outcomes are a key signal for the Job controller to determine whether work succeeded or failed and whether a new attempt is needed.

Two policies are supported for Job Pods:

- **`OnFailure`:** kubelet restarts a failed container inside the same Pod. Container restarts count toward the Job's `backoffLimit` mechanism.
- **`Never`:** kubelet does not restart containers in that Pod. When a container exits with an error, the Pod becomes `Failed`; the Job controller can create a new Pod for the next attempt until reaching the limit.

When a container finishes cleanly with exit code `0`, the Pod can become `Succeeded` and the Job records completion progress toward `completions`. When work fails, the Job applies `backoffLimit` and backoff delays to bound retries.

### Job example with OnFailure

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-generator
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 4
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: report
          image: example.com/team/report-generator:1.0
          args: ["--date", "yesterday"]
```

If the program fails transiently and exits with a nonzero code, kubelet retries running the container inside the same Pod. The Job tracks failure counts per policy and stops the Job when the limit is exceeded. If the program exits with `0`, the Pod finishes and the Job can transition to completed.

### Job example with Never

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: data-import
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: example.com/team/data-importer:1.0
          args: ["--source", "s3://example-bucket/input"]
```

If the container fails, the Pod ends in the `Failed` state. The Job controller creates another Pod to retry if `backoffLimit` has not been exceeded. Each attempt gets its own Pod, making it easy to inspect logs and distinguish runs, though the number of created Pods can grow with failure counts.

### CronJob inherits policy from the Job template

A CronJob creates Jobs on a schedule. `restartPolicy` resides in `jobTemplate.spec.template.spec`, configuring the Pods created by each Job.

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example.com/team/report-generator:1.0
```

In this example, every day at 02:00, the CronJob creates a Job. If the Job's Pod fails, the Job controller handles retries per `backoffLimit`. `concurrencyPolicy: Forbid` prevents the CronJob from creating a new Job while the previous Job is still running. This policy governs overlapping Jobs, not container restarts.

### Comparing OnFailure and Never in Jobs

| Aspect | `OnFailure` | `Never` |
| --- | --- | --- |
| When container exits with error | Kubelet attempts to restart the container in the same Pod | Container is not restarted in the current Pod |
| Pod ID/UID across attempts | Typically remains the same while kubelet restarts the container | New Pod gets a new UID for the next attempt |
| Log inspection | Use current logs and `--previous` to view the previous container | Each attempt is a separate Pod, easy to compare logs per Pod |
| `backoffLimit` | Tracks container restarts within the Pod as well | Tracks failed Pods |
| Best fit when | Retrying inside the same Pod environment is desired | Each attempt should be an isolated, easily analyzed Pod |

The choice depends on operational requirements. `OnFailure` can reduce the number of Pods created, though temporary filesystem state and auxiliary processes in the Pod may persist across container restarts. `Never` gives cleaner Pod isolation, though it can increase Pod counts and requires proper Job history cleanup.

## 6. Backoff and retry limits

If a container fails continuously, immediate restarts can create a tight loop consuming CPU, memory, network connections, and logs. Kubernetes uses exponential backoff to reduce pressure during retries.

For containers in a Pod, kubelet typically increases wait times along a progression such as 10 seconds, 20 seconds, 40 seconds, continuing up to a default cap around 5 minutes. When a container runs stably long enough, the backoff timer can reset. Exact details may vary by Kubernetes version and kubelet configuration.

Jobs have a separate controller-level backoff mechanism. `backoffLimit` caps the number of allowed failures before the Job is marked failed; the default for a Job is 6 if omitted. Wait intervals between new Pod creations increase exponentially up to a Job controller cap. Do not confuse kubelet's container backoff with the Job controller's Pod-creation backoff.

Related fields:

| Field | Effect |
| --- | --- |
| `restartPolicy` | Determines whether kubelet restarts containers in the current Pod |
| `backoffLimit` | Limits Job failures before marking the Job failed |
| `activeDeadlineSeconds` | Limits total time a Job may run; on expiry, the Job is marked failed and running Pods are terminated |
| `completions` | Number of successful completions the Job must achieve |
| `parallelism` | Target number of Job Pods allowed to run concurrently |
| `ttlSecondsAfterFinished` | Enables automatic cleanup of finished Jobs after a configured duration |
| `terminationGracePeriodSeconds` | Duration a Pod is given to terminate cleanly before processes are forcibly killed |

A Job may have a large `backoffLimit` and still be stopped by `activeDeadlineSeconds`. Overall time limits prevent hung tasks or excessively prolonged retries.

## 7. How do probes affect restarts?

Probes are container health signals, each serving a distinct purpose:

- **Readiness probe:** determines whether a container is ready to receive traffic. When it fails, the Pod can be removed from corresponding serving endpoints; the container keeps running and a readiness probe does not directly restart a container.
- **Liveness probe:** detects when a container is no longer operating properly. When consecutive failures exceed the threshold, kubelet terminates the container; `restartPolicy` then determines restarting.
- **Startup probe:** protects slow-starting applications. While the startup probe has not succeeded, liveness and readiness probes are not executed; if startup failures exceed the threshold, kubelet terminates the container and the restart policy applies.

For example, suppose an API loses connectivity to its database. If the readiness probe checks request-handling capability and fails, the API can be pulled from endpoints while the process stays alive. If the liveness probe also directly checks the database, all Pods could restart simultaneously even though the root issue is the database. That can prolong the outage.

Use liveness only to detect unrecoverable process states. Use readiness to decide traffic eligibility. Configure timeouts, `periodSeconds`, `failureThreshold`, and `initialDelaySeconds` to match actual startup times and latency.

## 8. Graceful termination and restarts

A container restarting after its process exits on its own differs from a Pod being deleted. When a Pod terminates, kubelet performs graceful termination:

1. Kubernetes sets the Pod deletion timestamp and sends a termination request to the node.
2. The `preStop` hook runs if declared and time remains in the grace period.
3. Kubelet sends `SIGTERM` to the container process.
4. The application has time to finish in-flight requests, close connections, and flush data.
5. Once `terminationGracePeriodSeconds` expires, processes that have not exited may be terminated with `SIGKILL`.

Then the controller may create a replacement Pod if desired state requires it. `restartPolicy` does not set graceful termination duration; it governs whether kubelet restarts a container upon termination. `preStop`, `SIGTERM`, and the grace period help applications stop safely.

For Jobs, ensure tasks handle stop signals to avoid partial data writes. For StatefulSets, stopping a member should follow the data system's procedures to prevent losing quorum or corrupting data. For DaemonSets, agents should flush buffered logs or metrics before leaving the node.

## 9. Diagnosing by workload type

When containers are unstable or Jobs do not complete, examine Pod status, container status, events, and controller configuration.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Deployment Pod restart count keeps rising | App bug, misconfiguration, insufficient resources, or overly sensitive liveness probe | `kubectl describe pod`; `kubectl logs <pod> --previous`; inspect probes and `OOMKilled` |
| StatefulSet Pod restarts repeatedly | App unable to recover data, volume error, peer config, or bad probe | Check PVC/PV, events, pre-restart logs, and replication status |
| DaemonSet missing agent on some nodes | Node fails selector, taint/toleration, or lacks resources | `kubectl get nodes --show-labels`; `kubectl describe daemonset`; check Pod events |
| Job creates many failed Pods | Error exit code, low `backoffLimit`, missing image, or unready dependency | `kubectl describe job`; `kubectl get pods -l job-name=<job>`; read each Pod's logs |
| Job has Pod running indefinitely without finishing | Hung process, never exits, or missing deadline | Check `activeDeadlineSeconds`, logs, container status, and completion criteria |
| CronJob not creating Jobs on schedule | Wrong schedule, suspended, deadline, or prior Job still running with `Forbid` | `kubectl describe cronjob`; check `lastScheduleTime`, events, and existing Jobs |
| Pod in `CrashLoopBackOff` | Container failed repeatedly and is waiting before the next restart | `kubectl describe pod`; `kubectl logs --previous`; inspect exit code, probes, and resources |

Useful commands:

```bash
# View Pods, container status, and restart count
kubectl get pods -A -o wide
kubectl describe pod <pod-name>

# View container logs from the previous run
kubectl logs <pod-name> -c <container-name> --previous

# Check Jobs and CronJobs
kubectl get jobs,cronjobs -A
kubectl describe job <job-name>
kubectl describe cronjob <cronjob-name>

# Check continuous workloads
kubectl get deployments,statefulsets,daemonsets -A
kubectl rollout status deployment/<deployment-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

`CrashLoopBackOff` is a waiting reason before the next container restart; it is neither a `restartPolicy` value nor a Pod phase. `ImagePullBackOff` relates to pulling the image, not an application process that ran and exited.

## 10. Common misconceptions

- **`Always` means the container must run successfully:** incorrect. Kubelet keeps retrying restarts, yet the application may still fail and enter backoff.
- **`OnFailure` means retrying only a fixed number of times:** incorrect for standalone Pods. Job retry limits are configured with `backoffLimit` and related fields.
- **`Never` means the Job will not retry:** incorrect. Kubelet does not restart the container inside that Pod, but the Job controller can create a new Pod for another attempt.
- **A Deployment can set `OnFailure` to reduce restarts:** invalid. Deployments, StatefulSets, and DaemonSets require `Always` in their Pod templates.
- **A failing readiness probe restarts the container:** incorrect. Readiness controls traffic eligibility; only liveness or startup probes cause kubelet to terminate a container.
- **Container restart means the Pod is recreated:** incorrect. Container restarts preserve the Pod UID; Pod replacement creates a new UID.
- **CronJob `concurrencyPolicy` replaces `restartPolicy`:** incorrect. One controls overlapping Jobs, while the other controls containers inside a Job's Pod.
- **Increasing `backoffLimit` always makes a Job more reliable:** incorrect if the error is permanent or the task is not idempotent; retries can repeat side effects and waste resources.

## Self-check

**Scenario 1:** An API running in a Deployment exits with exit code `0`. Why does the container still restart? Is a new Pod created?

**Scenario 2:** A Job needs to retry when the program errors. Explain the operational differences between `OnFailure` and `Never`.

**Scenario 3:** A CronJob has `concurrencyPolicy: Forbid` and `restartPolicy: Never`. Which two behaviors do these two settings control?

**Scenario 4:** A Pod is in `CrashLoopBackOff`, its readiness probe is failing, and its liveness probe is also failing. Which information should you inspect to identify the root cause?

Answer hints:

1. Deployments require `restartPolicy: Always`, so kubelet restarts the container after every termination, including exit code `0`. The Pod remains the same Pod; the new container gets a different ID.
2. `OnFailure` restarts the container within the same Pod and restarts count toward `backoffLimit`. `Never` lets the Pod fail and the Job controller creates a new Pod if attempts remain.
3. `Forbid` prevents creating a new Job while a previous Job is still running; `Never` prevents kubelet from restarting the container within the same Pod after it exits.
4. Check `kubectl describe pod`, exit code and reason, `kubectl logs --previous`, restart count, `OOMKilled`, image, probe settings, and external dependency status. Readiness does not restart containers; liveness can be the trigger terminating the container.

When configuring a restart policy, first determine whether the workload must run continuously or finish finitely, then choose the appropriate retry approach. `restartPolicy` governs kubelet behavior within a single Pod; the Deployment, StatefulSet, DaemonSet, Job, and CronJob controllers govern how the workload is maintained or retried at a higher level.
