# Distinguishing Container Runtime, Container Orchestration, and Workflow Orchestration

When deploying a system with multiple services or processing steps, three concepts often come up: **container runtime**, **container orchestration**, and **workflow orchestration**. They are closely related, yet solve different problems:

- A container runtime executes a container on a single machine.
- A container orchestration platform manages workloads across multiple machines in a cluster and maintains desired state.
- A workflow orchestrator manages the ordering, conditions, and outcomes of tasks that make up a process.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners study how a cluster maintains workload state through scheduling, discovery, storage, and lifecycle management. These three concepts help identify which component is responsible at each layer when practicing rollouts, self-healing, autoscaling, access control, and troubleshooting. A single system can use all three layers at once.

## 1. Looking from Three Different Questions

Let's start with three questions:

1. **How do we run a containerized process on a single node?** This falls within the scope of the container runtime.
2. **How do we run the right number of workloads across a cluster, place them on suitable nodes, and recover when failures occur?** This falls within the scope of container orchestration.
3. **How do we run tasks in the right order, start a step only after prior steps meet conditions, and handle a step failure?** This falls within the scope of workflow orchestration.

An application needing these three layers can be pictured as follows:

| Layer | Managed unit | Central question | Typical scope |
|---|---|---|---|
| Container runtime | Containers and processes inside containers | How to start, stop, and manage containers on this node? | One machine or one node |
| Container orchestration | Pods, workloads, services, and cluster resources | Where to place workloads and how to maintain desired state? | Multiple nodes in a cluster |
| Workflow orchestration | Tasks, processing steps, runs, and dependencies | Which steps to run, in what order, and under what conditions? | A process spanning multiple tasks or systems |

Having the word "orchestration" in the latter two layers easily causes confusion. The key distinction is **what is being orchestrated**: one manages the lifecycle of infrastructure workloads; the other manages execution progress at the task level.

## 2. Container Runtime: Executing Containers on a Node

A container packages an application together with necessary libraries and configuration so processes can run in an isolated environment. On Linux, isolation mechanisms typically rely on kernel features such as namespaces and cgroups. An image provides the filesystem and metadata to create a container; once running, the container still uses the host machine's kernel.

A **container runtime** is software responsible for creating and managing that execution environment. Depending on implementation, this term may refer to a high-level runtime or a low-level runtime:

- **High-level runtimes**, such as containerd or CRI-O, manage container and image lifecycles, prepare filesystems, coordinate snapshots, and invoke lower-level execution components.
- **Low-level runtimes**, such as runc, create container processes according to runtime configuration, set up required isolation boundaries, and start the process.
- **Docker Engine** is a platform with a daemon and API to build, distribute, and run containers. In its standard architecture, Docker Engine uses containerd and runc under the hood. Thus, Docker, containerd, and runc are related, not three interchangeable names.

OCI (Open Container Initiative) standards ensure container images and runtime configurations share compatible formats across tools. As a result, an image built by one packaging tool can be run by a compatible runtime without depending on the exact tool that created the image.

### What Does a Runtime Do?

A runtime typically participates in the following tasks:

1. Receives a request to create a container along with an image and configuration.
2. Pulls the image if not already present on the node, then prepares filesystem layers.
3. Creates the container with supplied settings such as startup command, environment variables, mounts, resource limits, and security options.
4. Starts, monitors, stops, and collects status of container processes.
5. Releases execution resources when the container exits or is deleted.

A runtime operates within the scope of the node it serves. It knows which containers are running on that node, but does not independently decide how many application replicas the whole cluster needs, which node should receive the next workload, or which service must be exposed to other workloads.

### Runtimes in Kubernetes

In Kubernetes, kubelet runs on each node and communicates with the container runtime via the **Container Runtime Interface (CRI)**. CRI is the interface kubelet uses to send requests such as creating or stopping sandboxes and containers. Runtimes such as containerd and CRI-O provide integrations conforming to this interface.

Simplified flow on a single node:

1. Kubelet receives the Pod state the control plane requires the node to maintain.
2. Kubelet calls the runtime over CRI to prepare the environment and run containers.
3. The runtime handles the image and container lifecycle; the low-level runtime creates the process.
4. Kubelet monitors status and reports back to Kubernetes.

Therefore, when a team chooses Docker to build images, it does not mean the Kubernetes cluster must use Docker Engine as its runtime. OCI-compliant images can be run by a suitable CRI runtime. When operating a cluster, inspect the actual runtime on nodes rather than inferring it from the tool used to build images.

### What Is a Runtime Not Responsible For?

A container runtime is not a cluster scheduler. It does not on its own:

- Pick the best node among multiple nodes.
- Maintain three replicas of an application when one replica disappears.
- Create a stable service address so other applications find the workload.
- Decide the execution order among data-processing steps.
- Execute cluster-wide rollout policies or load-based autoscaling.

Those are duties belonging to higher management layers.

## 3. Container Orchestration: Maintaining Workloads on a Cluster

**Container orchestration** is managing and coordinating containerized workloads across a group of nodes. An orchestration platform receives a description of desired state, distributes workloads onto the cluster, and continuously adjusts actual state toward that state.

Kubernetes is a common example. Operators typically declare desired state via the API—for instance, a Deployment requiring three Pods running the same image version. The control plane and node components coordinate to fulfill that requirement.

### Desired State and the Reconciliation Loop

At the heart of the orchestration model are **desired state** and the **reconciliation loop**.

For example, a Deployment configuration requesting three replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:1.4.0
          ports:
            - containerPort: 8080
~~~

When applying the configuration, the operator is asking the cluster to maintain three Pods matching the template. If only two Pods currently exist, the controller detects the difference and creates another Pod. If four Pods exist due to an unexpected condition, the controller can bring the count back to three. The scheduler picks nodes for unassigned Pods; kubelet on the chosen node instructs the runtime to create containers.

This loop continues running throughout the workload's lifecycle. It enables the cluster to react to failures and configuration changes without requiring operators to carry out every step manually.

### Key Capabilities of Container Orchestration

**Scheduling and resource management.** The scheduler selects a node for a Pod based on resource requests, available resources, placement constraints, taints and tolerations, affinity, and related conditions. The scheduler decides which node a Pod runs on; the runtime on that node performs container startup.

**Lifecycle management and self-healing.** Controllers watch workloads and create, delete, or replace objects to converge toward desired state. When a Pod belonging to a Deployment is lost, the controller can create a replacement Pod. When a node fails, eligible workloads can be rescheduled onto healthy nodes, depending on workload type and resource conditions.

**Rollouts and rollbacks.** Deployments can update Pods using a rolling update strategy to replace versions incrementally, track readiness, and support reverting to a previous revision when needed. Rollouts require combining readiness probes, resource limits, and suitable update policies to minimize disruption.

**Service discovery and traffic balancing.** Pods can be recreated and receive different IP addresses. Services provide a stable access point for a group of Pods matching a selector. In-cluster DNS helps workloads locate services by name. This mechanism reduces reliance on individual Pod addresses.

**Persistent storage.** Volumes and PersistentVolumeClaims allow workloads to request storage capacity as needed. CSI (Container Storage Interface) integrates storage systems. For workloads with data that must survive Pod replacements, choose suitable volume types and storage policies; a container's ephemeral filesystem should not be treated as persistent data storage.

**Autoscaling.** Horizontal Pod Autoscaler can adjust replica counts based on metrics and configured targets. Cluster Autoscaler, if deployed, can adjust node counts when the cluster lacks or has excess capacity. Autoscaling needs reliable metrics, sensible resource requests, and appropriate min/max bounds.

**Access control and limits.** RBAC controls who or which component is permitted to perform operations on the API. ResourceQuota and LimitRange constrain resource usage within namespaces. NetworkPolicy can control network flows between Pods when the network plugin supports such policies.

**Observation and troubleshooting.** Pod statuses, Events, container logs, resource metrics, and node information help pinpoint whether an error occurs during scheduling, image pulling, volume mounting, process startup, or readiness checks. Self-healing orchestration does not eliminate the need for root-cause analysis.

### Common Workload Types

Kubernetes provides several object types to describe different running intents:

| Object | Primary purpose | Example |
|---|---|---|
| Deployment | Maintains replicas of stateless applications and supports rollouts | Web APIs, frontends |
| StatefulSet | Manages Pods requiring stable identities and typically attached to stable storage | Database clusters |
| DaemonSet | Runs Pods across matching nodes in the cluster | Log or metrics collection agents |
| Job | Runs a finite task until completion conditions are met | Importing a batch of data |
| CronJob | Creates Jobs on a schedule | Nightly cleanup task |

Job and CronJob can handle many simple periodic tasks. However, they do not natively provide full workflow engine capabilities when a process has multiple branches, inter-step dependencies, business state, compensation handling, or needs to track an entire run as one unit.

## 4. Workflow Orchestration: Managing Steps and Dependencies

**Workflow orchestration** is defining, launching, and tracking a sequence of tasks to accomplish an objective. Each task may be a container, a SQL statement, an API call, a processing function, an operation on an external system, or a human-approval step.

Workflows are often modeled as a **DAG** (directed acyclic graph) or state machine. A DAG expresses dependencies: a step starts only once predecessor steps satisfy conditions. A state machine describes states and events allowing transitions from one state to another.

For example, a daily data-processing workflow might include:

1. Receiving and validating an input file.
2. Cleaning data after validation succeeds.
3. Aggregating data after cleaning.
4. Writing results to a data warehouse.
5. Sending a completion notification.

If the validation step fails, the system can halt dependent steps and send an alert. If writing data hits a transient error, the workflow engine can retry according to policy. The notification step runs only after writing data succeeds.

### What Does a Workflow Engine Typically Manage?

- **Task definitions and dependencies:** which task runs first, which tasks can run in parallel, which branch is taken based on outcomes.
- **Schedules or event triggers:** running on a timetable, on new file arrival, upon receiving an event, or when requested by another system.
- **Run states:** whether a workflow is pending, running, succeeded, failed, canceled, or awaiting intervention.
- **Retries, timeouts, and concurrency limits:** specifying retry counts, backoff intervals, maximum durations, and how many workflows/tasks can run simultaneously.
- **Passing data between steps:** defining how outputs of an earlier task become inputs of a subsequent task.
- **Checkpointing and recovery:** saving progress to resume or rerun appropriate parts after a failure, depending on engine capabilities.
- **Compensation:** executing compensating actions when a process has produced partial changes yet cannot complete in full.
- **Tracking and auditing:** storing task history, execution timestamps, outcomes, errors, and information needed for investigation.

Common tools include Apache Airflow for data pipelines, Argo Workflows for Kubernetes-native workflows, and Temporal for application workflows requiring durable execution state management. Each tool has its own programming model and strengths; choose based on process type, state storage requirements, integration patterns, and operational capacity.

### Workflow-Level Retries Require Careful Design

A workflow engine can retry a task after a network glitch or temporary service error. That does not guarantee the task produced side effects only once. A task may have written data successfully yet lost the response before the workflow engine received confirmation. Upon retrying, the task risks duplicate writes or repeated side effects.

Therefore, tasks with side effects should be designed to be **idempotent** (repeating execution with the same input still brings the system to the same desired outcome), or use idempotency keys, transactions, pre-write state checks, and reconciliation mechanisms. For steps that have already caused external effects that cannot be directly undone, consider compensating actions and manual handling rules.

A workflow engine manages process semantics, yet cannot automatically ensure all external systems support distributed transactions or exactly-once delivery. Reliability depends on task design, state persistence, integration protocols, and handling uncertain outcomes.

## 5. Direct Comparison of the Three Layers

| Criterion | Container runtime | Container orchestration | Workflow orchestration |
|---|---|---|---|
| Goal | Execute containers | Maintain and manage workloads on a cluster | Complete a multi-task process |
| Primary unit | Containers, processes | Pods, Deployments, Jobs, Services, and cluster resources | Tasks, DAGs, workflow runs, or state machines |
| Scope | One node | Multi-node cluster | One or more clusters/systems |
| Key decision | How to create and manage container processes | Where to place workloads, how many replicas to keep, and how to recover | Which steps to run, when, and under what conditions |
| Dependencies | Images, execution config, and node resources | API/control plane, scheduler, controllers, kubelet, runtime, and plugins | Workflow definitions, task state, schedules/events, and integrations |
| Example tools | containerd, CRI-O, runc; Docker Engine is a container platform using runtimes underneath | Kubernetes | Airflow, Argo Workflows, Temporal |
| Failure handling | Report status or terminate container; execute stop/delete requests | Reconcile state, recreate or reschedule workloads by policy | Retry task, follow failure branch, stop workflow, resume, or compensate |

All three layers can appear together in one system. A runtime does not replace a control plane; a control plane does not replace a workflow engine; and a workflow engine also needs an execution environment for its tasks.

## 6. Combined Example: Data-Processing Pipeline Running on Kubernetes

Suppose a company receives nightly transaction files and needs to validate, transform, aggregate, and load data into an analytics warehouse.

**Workflow orchestrator** manages the process:

- A new-file event triggers a workflow run.
- The format-validation task runs first.
- If valid, transformation and aggregation tasks run per declared dependencies.
- The load task runs only after data has been aggregated.
- If the load task hits a transient failure, the workflow engine applies retries and records run history.
- If data is invalid, the workflow branches to an error notification and skips dependent steps.

**Kubernetes** manages workloads executing tasks:

- The workflow engine requests creating a Pod or Job for a task.
- The API server accepts the object; the scheduler picks a node satisfying requirements.
- Kubelet on the node watches the Pod and invokes the runtime via CRI.
- Workload controllers and cluster mechanisms handle object lifecycles by workload type.
- Services, volumes, quotas, and RBAC provide required infrastructure capabilities.

**Container runtime** executes programs on the node:

- The runtime pulls or uses a cached image.
- The runtime creates the container environment per configuration.
- The runtime starts the validation, transformation, aggregation, or load process.
- The runtime supplies execution status so kubelet can update Pod status.

Overall flow diagram:

~~~mermaid
flowchart TD
    A["Event or schedule trigger"] --> B["Workflow orchestrator"]
    B --> C["Task: validate data"]
    C -->|Condition met| D["Task: transform and aggregate"]
    D --> E["Task: load data"]
    C -->|Invalid| F["Error notification branch"]
    E --> G["Task: send completion notice"]
    C -. "Create workload for task" .-> H["Kubernetes API and control plane"]
    D -. "Create workload for task" .-> H
    E -. "Create workload for task" .-> H
    H --> I["Scheduler selects node"]
    I --> J["Kubelet on node"]
    J --> K["Container runtime via CRI"]
    K --> L["Process inside container"]
    L -. "Status and results" .-> B
~~~

The diagram shows two parallel streams of responsibility. The workflow engine controls relationships between tasks. Kubernetes controls where and how workloads run. The runtime executes container processes on the selected node.

### When an Incident Occurs, Which Layer Handles It?

| Situation | Primary handling component | What to inspect |
|---|---|---|
| Image fails to pull on node | Runtime and kubelet report errors; cluster exposes Pod status | Image name, tag/digest, registry credentials, DNS, and network connectivity |
| Pod not yet assigned to a node | Scheduler and cluster state | CPU/memory requests, node capacity, taints/tolerations, affinity, and PVCs |
| Process inside container exits with error code | Application, runtime, and workload restart policy | Logs, exit code, configuration, secrets, permissions, and resources |
| Application Pod is lost | Workload controller in Kubernetes | Desired replicas, node status, readiness, and events |
| Load task fails after partial writes | Workflow engine along with task logic | Whether the task is idempotent, checkpoints, transactions, and compensation capability |
| Notification step runs before load step | Workflow definition | Dependencies, success conditions, and execution branches |

A restarted container does not mean a workflow task was retried properly. Pod restart policies manage process/container lifecycles per workload configuration; the workflow engine manages task state and retry policies. If both layers retry, design clearly to prevent unintended duplicate executions.

## 7. Common Misconceptions

**"Docker and Kubernetes are competing runtimes."** Docker Engine is a platform to build and run containers; Kubernetes is a platform to orchestrate workloads across a cluster. Kubernetes needs a runtime on each node, which can be containerd or CRI-O. Images built with Docker can still run on OCI-compliant runtimes.

**"The Kubernetes scheduler decides business step order."** The scheduler selects suitable nodes for Pods waiting to be scheduled. It does not understand that data reconciliation must succeed before payment processing runs. Those business relationships belong to workflow orchestration or application logic.

**"CronJob is equivalent to a workflow engine."** CronJob is useful for creating Jobs on a schedule. If a process has only one independent task, it may suffice. When multi-step DAGs, conditional branches, run state, business-semantic retries, or compensation are needed, consider a workflow engine.

**"Restarting a Pod means the task was safely reprocessed."** A new Pod may rerun the same program, yet side effects produced by the previous run may still exist. Tasks need idempotency or reconciliation mechanisms to avoid duplicate writes and repeated side effects.

**"A workflow engine can replace Kubernetes."** A workflow engine can decide when to create tasks and track outcomes, yet if tasks are deployed as Pods, Kubernetes or an equivalent execution environment is still required to provision resources and run workloads.

## 8. Choosing the Right Layer for the Problem

- Only need to create, run, and stop a container on one machine: use a container runtime or a container platform providing a runtime.
- Need to deploy services across multiple nodes, keep replica counts, roll out versions, provide service discovery, attach storage, and self-heal: use container orchestration.
- Need to drive a chain of tasks with dependencies, branches, schedules, retries, timeouts, state, and compensation: use workflow orchestration.
- Need both task pipelines and a distributed execution environment: combine workflow orchestration with Kubernetes; Kubernetes continues using runtimes on individual nodes.

When designing, clearly identify the source of truth for each kind of state. Kubernetes stores and reconciles workload state; the workflow engine stores run state and task progress; the runtime manages container execution state on the node. This separation makes it clear where to look for logs, events, and state during incidents.

## 9. Self-Check

1. A Pod has been assigned to a node, yet the container fails to start because the image cannot be pulled. Which component directly performs pulling and creating the container? Why does the scheduler not solve this error?
2. A Deployment requests four replicas, yet only three matching Pods currently exist. Which component detects the discrepancy and requests a new Pod?
3. A pipeline consists of validation, transformation, and data-loading steps. The load step must run only after transformation succeeds. At which layer should this dependency be described?
4. A task has written data, yet the workflow engine receives no response and decides to retry. Why does the task need idempotency or a reconciliation mechanism?
5. A CronJob runs every night executing only a single cleanup command. When is CronJob sufficient, and what signs indicate a workflow engine should be used?

If you can answer these questions, you have distinguished the three scopes of responsibility: runtimes execute containers, container orchestration maintains workloads on a cluster, and workflow orchestration manages multi-task processes. This builds the base for diving deeper into desired state, scheduling, discovery, storage, rollouts, self-healing, autoscaling, access control, and troubleshooting in Kubernetes.
