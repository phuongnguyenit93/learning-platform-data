# Choosing a Model for Long-Running Services, Finite Tasks, and Scheduled Tasks

When deploying an application to a Kubernetes cluster, you must first determine whether **the workload should exist continuously, run to completion, or be triggered on a schedule**. The answer dictates which resource type should be declared and how the system manages the Pod lifecycle.

A web API typically needs to run continuously and may have multiple replicas to serve traffic. A data import task may run once and exit. A report aggregation task may run every night. These three cases have different lifecycles, so Kubernetes provides different workload models: Deployment, StatefulSet, DaemonSet, Job, and CronJob.

Choosing the right model helps the cluster know when to maintain Pods, when to create replacement Pods, when a piece of work is considered complete, and how to handle failed or overlapping runs. This lesson focuses on how to choose and declare those models within the scope of container orchestration.

## 1. Start from the Program's Lifecycle

Before choosing a resource type, answer three questions:

1. Does the program need to stay continuously available to receive requests or provide a background function?
2. Does the program aim to complete a finite amount of work and then stop?
3. Does the program need to be triggered repeatedly at specific times or intervals?

| Requirement | Lifecycle Characteristics | Commonly Used Model |
| --- | --- | --- |
| Long-running, replicable service | Runs continuously; replaces Pods on failure; updates versions via rollout | Deployment |
| Long-running service with stable identity and storage per replica | Runs continuously; each Pod has a stable identity and can attach its own volume | StatefulSet |
| Process that must run on each matching node | Creates one Pod on each node satisfying the conditions | DaemonSet |
| Finite task running once or in a batch | Creates Pods to finish work; terminates when target is reached | Job |
| Finite task triggered on a schedule | Scheduler creates Jobs according to a schedule expression | CronJob |

An important point is distinguishing the **workload lifecycle** from the **network access path**. A Kubernetes `Service` is a networking resource that provides a stable access address and routes to matching endpoints. It is not a workload type used to keep a process running continuously. A Deployment can be accessed through a Service; a Job usually does not need a Service unless the task requires network communication under a specific design.

## 2. How Kubernetes Manages a Workload Declaration

Kubernetes uses a declarative model. Operators describe the desired state in an API object; controllers observe the actual state and take actions to reduce any discrepancy.

Most workload controllers include a Pod template. The template describes the Pods the controller should create, including container image, command, environment variables, volumes, ports, requests/limits, probes, and security settings. When replacing a Pod or creating additional replicas, the controller relies on this template.

A declaration typically contains the following components:

- `apiVersion` and `kind` identify the API group and resource type.
- `metadata` sets the name, namespace, and labels for the object.
- `spec` describes the desired state, policies, and Pod template.
- `status` is updated by cluster components to reflect the observed state.

For example, a Deployment with `spec.replicas: 3` requests maintaining three Pod replicas. The controller manages a ReplicaSet to create and maintain the corresponding number of Pods. If a Pod is deleted, the controller can create a replacement Pod. The new Pod is a fresh entity; do not rely on the ephemeral filesystem of the old Pod to preserve data.

Labels and selectors link controllers to Pods. `spec.selector.matchLabels` must match the labels in `spec.template.metadata.labels`. Selectors must be designed consistently because controllers use them to determine which Pods belong to the workload. Avoid having two independent controllers manage the same set of Pods through unintentionally overlapping selectors.

```mermaid
flowchart TD
    D[Workload declaration] --> C[Controller]
    C -->|Compare desired and observed state| R{Goal reached?}
    R -->|Not yet| A[Create, replace, or adjust Pods]
    A --> P[Pod runs from template]
    P --> C
    R -->|Yes| W[Continue observing]
    W --> C
```

Different controllers have different goals. Deployment maintains the replica count of a service; Job tracks the number of completions; CronJob creates Jobs on a schedule. Therefore, do not use the same resource type for every program just because they all run containers.

## 3. Long-Running Services: Deployment, StatefulSet, and DaemonSet

### 3.1. Deployment for Stateless Services

Deployment fits continuously running applications whose replicas are interchangeable, such as APIs, frontends, web servers, or workers continuously consuming messages. Deployment manages ReplicaSets, while ReplicaSets maintain the requested number of Pods.

Commonly configured fields:

- `replicas`: desired number of Pods.
- `selector`: identifies Pods belonging to the Deployment.
- `template`: configuration of Pods to be created.
- `strategy`: how Pods are replaced during updates; a common strategy is `RollingUpdate`.
- `minReadySeconds`, `progressDeadlineSeconds`: help track rollout progress and readiness duration.

Example Deployment for a stateless API:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example/catalog-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
```

In this example, the selector matches the Pod template's label. `maxSurge: 1` allows creating at most one extra Pod above the desired replica count during a rollout; `maxUnavailable: 0` requires keeping available Pods according to the rollout conditions. These values should be considered alongside cluster resources and how the application starts up.

Deployment fits when replicas do not need fixed identities and shared state is stored in external systems such as a database, cache, or object storage. If each Pod stores its own data on an ephemeral filesystem, Pod replacement or scaling can lead to inconsistent data or data loss.

### 3.2. StatefulSet for Workloads Needing Stable Identity

StatefulSet fits workloads where each replica needs a stable network identity or storage, such as certain databases, distributed storage systems, or components requiring ordered startup. Pods typically have ordinal names such as `db-0`, `db-1`, `db-2`; their names and identities remain stable across Pod recreations.

StatefulSet is often paired with a headless Service to provide stable DNS for each Pod and `volumeClaimTemplates` to create a dedicated PVC for each Pod. Concise example:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: finance
spec:
  serviceName: ledger-peer
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: ledger
          image: example/ledger:2.1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: [ReadWriteOnce]
        resources:
          requests:
            storage: 20Gi
        storageClassName: fast-block
```

This is an example of declaration structure; a real-world StatefulSet requires additional application configuration, probes, resources, security settings, and the `ledger-peer` headless Service. StatefulSet helps maintain identity and bind volumes per Pod, but it does not automatically design replication, quorum, failover, backups, or database consistency. Those requirements must be solved by the application itself, an operator, or an appropriate data system.

Choose StatefulSet when the stable identity of each replica matters to the application. Do not choose it merely because the application writes data; a stateless Deployment connecting to an external database is often simpler and more suitable.

### 3.3. DaemonSet for Per-Node Processes

DaemonSet ensures one Pod runs on each node matching the selection criteria. When a new node meeting the selector and tolerations joins, the controller can create a corresponding Pod; when a node is removed from the cluster, the Pod bound to that node is handled according to the node lifecycle.

DaemonSet is commonly used for infrastructure components that need to be present on every node or a group of nodes:

- Log or metrics collection agents.
- Network plugins or node-level networking support components.
- Security, monitoring, or device management agents.
- Node-level storage support processes.

DaemonSet is not the default choice for regular APIs or workers. Its Pod count depends on the number of eligible nodes, so scaling a DaemonSet differs from increasing `replicas` on a Deployment. When using node selectors, affinity, or tolerations, explicitly define the exact group of nodes on which the agent should run.

## 4. Finite Tasks: Job

A Job creates and manages Pods to complete a finite piece of work. When the number of completions reaches the target, the Job is marked complete. If a Pod fails, the Job can create another Pod and retry according to the declared policy.

Job is suitable for:

- Importing a dataset or processing a batch.
- Running a bounded and controlled migration.
- Generating a one-off on-demand report.
- Processing a set of tasks with a clear endpoint.

### 4.1. Job Control Fields

| Field | Meaning |
| --- | --- |
| `completions` | Number of successful completions required; usually defaults to one |
| `parallelism` | Number of Pods that can run concurrently; usually defaults to one |
| `backoffLimit` | Number of failures allowed before the Job is considered failed under the retry policy |
| `activeDeadlineSeconds` | Maximum active duration limit for the Job |
| `ttlSecondsAfterFinished` | Wait time after the Job finishes or fails before the controller cleans up the Job object |
| `completionMode` | How work items are distributed; `Indexed` mode assigns an index to each completion |

Job Pods typically use `restartPolicy: Never` or `OnFailure`; do not use `Always` in a Job's Pod template. With `Never`, when a container fails, the Job controller can create a new Pod according to the retry policy. With `OnFailure`, kubelet can restart the container within the same Pod. This choice affects logs, execution count, and how failures are observed.

Example Job processing a batch:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-catalog
  namespace: shop
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: example/catalog-importer:1.0.0
          args: ["--source", "s3://imports/catalog.csv"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

The Job above requires one successful completion, allows up to three failures with backoff, caps execution duration, and retains the Job object for one day after completion to facilitate inspection. TTL only cleans up the Job object and related Pods per policy; it is not a mechanism to delete business data written by the task to a database or object storage.

### 4.2. Completion, Retries, and Idempotency

A Job can retry after errors. In distributed systems, a process being interrupted or losing connectivity does not always reveal how far an operation got. A task may have written data successfully and then failed before reporting the result; a retry may execute the operation again.

Therefore, tasks should be designed to be idempotent whenever possible: running again with the same input does not create duplicate side effects. You can use unique keys, transactions, progress tracking tables, idempotency keys, or resumable per-partition processing. For tasks that cannot be idempotent, clear control and recovery mechanisms are required.

When using `completions` greater than one or `parallelism` greater than one, define how data is partitioned so Pods do not inadvertently process duplicate work. If each worker processes a separate slice, a work distribution and acknowledgment mechanism is needed. Increasing parallelism also increases load on databases, external APIs, and storage systems.

## 5. Scheduled Tasks: CronJob

CronJob creates Jobs according to a schedule expression. CronJob fits recurring tasks such as report aggregation, data synchronization, expired data cleanup, or periodic exports.

The relationship flow is:

```mermaid
flowchart TD
    S[Schedule in CronJob] --> CJ[CronJob controller]
    CJ -->|Scheduled time reached| J[New Job]
    J --> P[Pod executes task]
    P -->|Success or failure| J
    J --> H[Store Job status and history]
```

CronJob does not run containers directly. It creates a Job; the Job creates and tracks Pods. Therefore, many settings for retries, deadlines, completions, and parallelism live inside `jobTemplate.spec`.

### 5.1. Schedule Expressions and Time Zones

The `schedule` field uses five-field cron syntax: minute, hour, day of month, month, and day of week. Examples:

| Expression | Meaning |
| --- | --- |
| `*/5 * * * *` | Every 5 minutes |
| `0 * * * *` | At the start of every hour |
| `30 2 * * *` | 02:30 every day |
| `0 4 * * 1` | 04:00 every Monday |
| `0 0 1 * *` | 00:00 on the first day of every month |

Time zones can affect trigger times. If your Kubernetes version supports `spec.timeZone`, declare an appropriate IANA time zone, such as `Asia/Ho_Chi_Minh`, to avoid depending on the controller manager's default time zone. This field is supported in modern Kubernetes versions; verify the cluster version before using it. Do not place `TZ` variables or `CRON_TZ` syntax directly inside `schedule` instead of using `timeZone`.

### 5.2. Controlling Executions

| Field | Effect |
| --- | --- |
| `concurrencyPolicy: Allow` | Allows Jobs from the same CronJob to run concurrently; this is the default |
| `concurrencyPolicy: Forbid` | Skips the new run if the previous Job from that CronJob is still running |
| `concurrencyPolicy: Replace` | Requests replacing the currently running Job with a new Job when the schedule arrives |
| `startingDeadlineSeconds` | Limits the acceptable delay to start a missed run |
| `suspend` | Pauses creating new Jobs from the schedule; does not automatically stop running Jobs |
| `successfulJobsHistoryLimit` | Number of old successful Jobs to retain |
| `failedJobsHistoryLimit` | Number of old failed Jobs to retain |

`Forbid` is useful when you do not want two aggregation runs writing to the same dataset concurrently, though it may skip a scheduled run if the previous one runs too long. `Replace` can terminate old work to start new work; only use it when the task can be interrupted safely. `Allow` fits when runs are independent and the system can handle concurrent load.

Example CronJob generating a daily report:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-sales-report
  namespace: shop
spec:
  schedule: "30 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example/sales-report:1.2.0
              args: ["--period", "previous-day"]
```

CronJob is an approximate scheduling mechanism based on the controller's observation loop, not a real-time timer. In certain scenarios such as controller interruption, missed schedules, or too many missed runs, a Job may be created late or not created as expected. Depending on timing and system state, tasks should also be designed to tolerate a run being triggered more than once. Therefore, do not use CronJob as an exactly-once execution guarantee.

Design scheduled tasks around the data interval to process—for example, "process records with `created_at` from the previous day"—rather than relying solely on an assumption that the Job starts at an exact second. Store progress watermarks, use unique keys, or perform upserts so reruns are safe. Distinguish the trigger schedule from the data window processed by the task.

## 6. Choosing a Model by Real-World Scenario

| Scenario | Usually Suitable Choice | Reasoning and Considerations |
| --- | --- | --- |
| API serving continuous requests with identical replicas | Deployment | Easy to scale and roll out; business state should reside in an appropriate data service |
| Web frontend or stateless service | Deployment | Pods are interchangeable and receive distributed traffic from a Service |
| Database needing per-replica Pod identity and volume | StatefulSet or dedicated database service | Has stable identity; still requires separate replication, backup, and failover |
| Agent that needs to read logs on every node | DaemonSet | Automatically maintains a Pod on every matching node |
| Running a one-off migration with an endpoint | Job | Tracks success/failure, retries, and deadline |
| Processing a large batch split into parts | Job with appropriate completions/parallelism | Needs work partitioning, deduplication, and downstream load limits |
| Generating a report at 02:30 daily | CronJob | Schedules Job creation; must define time zone, concurrency, and duplicate data handling |
| Cleaning up expired data weekly | CronJob | Periodic task; must bound deletion scope and support safe reruns |
| Worker continuously consuming messages from a queue | Deployment | Long-lived process; scales with load and handles duplicate message delivery |
| A temporary debugging Pod | Direct Pod or appropriate interactive tool | Do not use a standalone Pod as a mechanism to maintain production services |

A helpful question is: "If the Pod is deleted right after running, does the system need to create a replacement Pod immediately?" If yes, you likely need a Deployment, StatefulSet, or DaemonSet. If not, because the work is complete, a Job is usually more appropriate. If the work needs to start again at defined times, CronJob manages the schedule and creates Jobs.

## 7. Shared Configurations to Consider

Regardless of which workload type you choose, the Pod template still needs to be designed for stability and operability.

### 7.1. Images and Configuration

Choose images with explicit versions, preferring digests when exact reproducibility is needed. Place environment configuration in ConfigMaps, and sensitive data in Secrets or an appropriate secret management system. Avoid baking production passwords directly into images or publicly stored manifests.

### 7.2. Resources and Scheduling

Declare CPU/memory requests so the scheduler can estimate required resources and limits to cap usage per policy. Parallel Jobs can create sudden load spikes; Deployments scaling with requests can also overload databases. Calculate total resources based on expected Pod counts and node limits.

Node selectors, node affinity, taints, and tolerations can restrict where a workload runs. DaemonSets often use these conditions to run on the exact group of nodes; Jobs or Deployments may use them when specific hardware or storage zones are needed.

### 7.3. Probes and Termination Time

Readiness probes decide whether a Pod should receive traffic. Liveness probes help detect stuck processes needing restart. Startup probes support slow-starting applications. For a Job, program completion criteria and exit codes are usually more important than readiness; probes do not replace completion reporting logic.

Long-running applications should handle shutdown signals to stop accepting new requests, finish in-flight work, and close connections. `terminationGracePeriodSeconds` sets the waiting period before the process is forcibly killed. Finite tasks also need to handle signals so they do not leave half-finished data when hitting a deadline or being replaced.

### 7.4. Permissions and Identity

Grant only necessary permissions to containers and ServiceAccounts. Avoid running as root when unnecessary; consider `securityContext`, read-only filesystems, capabilities, and volume access permissions. Job/CronJob tasks often have broader write or delete permissions than standard APIs, so restrict namespaces, Secrets, and database permissions according to the task's goal.

### 7.5. Logs, Metrics, and Execution Traces

Write logs to standard output/error for collection. For Jobs, logs should include the run ID, processed data range, counts of succeeded/failed records, and checkpoints; do not log tokens or sensitive data. For CronJobs, record timestamps and processed data intervals to investigate missed or duplicate runs. Metrics should help identify runtime duration, error rates, retry counts, backlog, and resource consumption.

## 8. Common Model Selection Mistakes

**Using a Job for an API that needs to run continuously.** Job treats task completion as a success state. If the API process exits with code 0 after starting, the Job may finish instead of continuing to serve requests. Use Deployment for long-running processes.

**Using a Deployment for a batch that must complete a specific number of work items.** Deployment attempts to keep Pods running continuously; it does not track `completions` like a Job. Use Job to represent a completion target.

**Using a CronJob for a worker that must consume messages continuously.** CronJob only creates Jobs on a schedule, not a continuously running queue-monitoring process. Use Deployment for long-running workers.

**Allowing CronJob overlaps without data design.** Two runs can read and write the same dataset concurrently. Choose an appropriate `concurrencyPolicy` and design idempotency, checkpoints, or data-layer locking when needed.

**Assuming a Job executes exactly once.** Retries, interruptions, and distributed system behavior can lead to duplicate processing. Do not rely on Pod creation count to guarantee that a business transaction occurs only once.

**Using a StatefulSet expecting automatic database HA.** StatefulSet provides per-Pod identity and volumes, but does not replace database data synchronization and failover algorithms.

**Using a DaemonSet for every application.** DaemonSet ties Pod count to the number of matching nodes. It is not a good choice for scaling an API by traffic.

## 9. Observing and Diagnosing Workloads

When a workload does not behave as expected, first identify its resource type and goal.

```bash
# View workloads and Pods in a namespace
kubectl get deployments,statefulsets,daemonsets,jobs,cronjobs -n <namespace>
kubectl get pods -n <namespace> -o wide

# Inspect declarations and events
kubectl describe deployment <name> -n <namespace>
kubectl describe job <name> -n <namespace>
kubectl describe cronjob <name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# View Pod logs for a Job
kubectl logs job/<job-name> -n <namespace>
```

Some inspection directions by workload type:

- Deployment: desired replicas, available replicas, selector, rollout status, image pull, readiness, and resource pressure.
- StatefulSet: ordinals, PVC attached to each Pod, volume status, creation/deletion order, and application readiness conditions.
- DaemonSet: number of eligible nodes, node selector, taints/tolerations, and current Pods on each node.
- Job: completions, succeeded/failed counts, backoff, deadline, exit code, and logs of each attempt Pod.
- CronJob: schedule expression, time zone, last schedule time, active Jobs, concurrency policy, suspend flag, and Job history.

When a Job fails, do not just increase `backoffLimit`. Identify whether the error stems from the image, configuration, permissions, resources, connectivity, input, or business logic. Retrying repeatedly with the same bad input can repeat side effects or overload downstream systems.

## 10. Selection and Declaration Exercises

### Exercise 1: Lifecycle Classification

For each requirement below, choose Deployment, StatefulSet, DaemonSet, Job, or CronJob and explain why:

1. A product catalog reading API needing three replicas and rollouts when a new image is released.
2. A log collection agent that must run on every worker node.
3. A program importing a CSV file and exiting when finished.
4. A program generating a revenue report at 02:30 every day.
5. A database cluster needing stable Pod names and a separate PVC per replica.

### Exercise 2: Choosing Policies for a Scheduled Task

A CronJob aggregating data takes about 40 minutes and is scheduled to run every hour. Determine:

- Should two Jobs be allowed to run concurrently?
- If the previous run has not finished, should the new run be skipped, queued, or replace it?
- Can the task rerun safely on the same data interval?
- What checkpoints need to be saved to resume after failure?
- How should `activeDeadlineSeconds`, `startingDeadlineSeconds`, and Job history be set?

There is no single right configuration for every system. Answers depend on data requirements, completion times, and the load capacity of dependent services.

### Exercise 3: Reading a Declaration

Using the Deployment manifest in Section 3.1, identify the selector, Pod labels, replica count, container port, requests/limits, and readiness probe. Then replace the image with a new version and explain what can happen during a RollingUpdate.

### Exercise 4: Designing Safe Retries

A Job reads an invoice list and sends notifications to customers. A Pod is terminated after sending a notification but before recording progress. Propose ways to avoid duplicate sends when the Job retries, such as a unique constraint per invoice, an outbox state, or an idempotency key on the notification service.

## 11. Pre-Deployment Checklist

- [ ] Determined whether the program is a long-running service, finite task, or scheduled task.
- [ ] Selected the right model: Deployment, StatefulSet, DaemonSet, Job, or CronJob.
- [ ] Selector matches Pod template labels and does not conflict with other controllers.
- [ ] Image, configuration, Secrets, permissions, and resources are declared appropriately.
- [ ] Identified which data needs persistent storage and how Pod replacement is handled.
- [ ] For Jobs, defined completions, parallelism, backoff, and deadline.
- [ ] For CronJobs, defined schedule, time zone, concurrency policy, and missed-run handling.
- [ ] Retryable tasks are designed to be idempotent or have deduplication safeguards.
- [ ] Probes, graceful shutdown, logs, and metrics fit the program's lifecycle.
- [ ] Tested failure scenarios and identified how to inspect, clean up, or recover.

Learners master this topic when they can look at a business requirement and determine whether the program must run continuously, complete once, or run repeatedly on a schedule; explain which controller manages the Pods; and show how to retry, scale, roll out, or handle overlapping runs without corrupting data. This is the basis for declaring workloads intentionally in a Kubernetes cluster.
