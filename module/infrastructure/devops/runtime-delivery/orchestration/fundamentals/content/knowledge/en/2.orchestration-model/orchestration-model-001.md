# Distinguishing Desired State, Observed State, and Actual State

## 1. Why Must These Three States Be Distinguished?

In a cluster, what the operator requests to deploy, what the control plane records, and what is actually happening on the nodes can differ. A Deployment may be declared to run three replicas, and the API may report that all three Pods have been created, yet only two Pods are ready to receive traffic. If an operator treats these three kinds of information as identical, it is easy to wrongly conclude that the application has deployed successfully or fail to know where to start diagnosing.

In container orchestration, three concepts need to be kept separate:

- **Desired state:** the outcome that the user or configuration management system asks the cluster to achieve.
- **Observed state:** the information that the control plane and controllers have collected, stored, or read about the cluster at a given point in time.
- **Actual state:** what is truly happening with the workload and infrastructure, such as which containers are running, whether processes are healthy, whether network connectivity is working, and whether user requests are being handled.

Kubernetes is a prime example of this model. Operators declare the desired state in Kubernetes API objects. Controllers read the configuration and current state, then continuously take actions to bring the cluster closer to the desired state. Node agents such as kubelet report Pod and container status back to the control plane. This process runs continuously, involves latency, and depends on the quality of observability signals.

## 2. Desired State: What Does the System Need to Achieve?

Desired state describes the target outcome, not necessarily the step-by-step commands to execute. In Kubernetes, most of these requirements are declared in a resource's `spec` field. For example, a Deployment may require:

- Maintaining three replicas of the application.
- Using the `example/checkout:2.4.0` image.
- Labeling Pods so that a Service can discover them.
- Assigning CPU and memory limits to containers.
- Passing a readiness probe before receiving traffic.

Abbreviated manifest example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: example/checkout:2.4.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

In this example, `spec.replicas: 3` expresses the requirement to maintain three Pods. The image in the Pod template specifies the application version to deploy. The readiness probe defines the condition for a Pod to be considered ready to serve. These fields express the declarer's intent; they do not prove that three Pods have been created or that the application is already serving requests.

Desired state can come from manifests managed in Git, a deployment pipeline, an operator calling the Kubernetes API, or another controller. With autoscaling, for instance, a Horizontal Pod Autoscaler can update the replica count via the scale subresource. Therefore, during operations, it is important to identify which source holds authority over the desired value at the moment of inspection.

## 3. Observed State: What Does the Control Plane Know?

Observed state is the picture that the orchestration system collects from cluster components. In Kubernetes, operators typically inspect this information via an API object's `status`, Pod states, Node conditions, events, and telemetry data from metrics or logs.

For a Deployment, common fields include:

| Field | Meaning |
|---|---|
| `status.observedGeneration` | The configuration version (`metadata.generation`) that the Deployment controller has observed. |
| `status.replicas` | The number of non-terminated Pods recorded by the Deployment. |
| `status.updatedReplicas` | The number of Pods using the Deployment's latest Pod template. |
| `status.readyReplicas` | The number of Pods recorded as Ready. |
| `status.availableReplicas` | The number of Pods recorded as Available according to the Deployment's readiness and minimum availability criteria. |

An illustrative status section might look like this:

```yaml
metadata:
  generation: 12
status:
  observedGeneration: 12
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 2
  availableReplicas: 2
```

This is an example of data updated by Kubernetes, not a status section that a user adds to the manifest when creating a Deployment. The data indicates that the controller has observed generation 12 of the configuration and recorded three Pods matching the new template, but only two Pods are Ready and Available.

Observed state has three characteristics to keep in mind:

1. **It has latency.** After `spec` changes, the controller, scheduler, kubelet, and runtime need time to process the change and update their reports. During that window, `status` may still reflect the previous configuration or condition.
2. **It has limited scope.** Each component only reports what it can check. The API server does not directly see everything happening inside an application process; kubelet cannot independently conclude that the application's entire business logic is working properly.
3. **It can be incomplete or stale.** Disconnected nodes, failing agents, expired event retention, or uncollected metrics can leave the observed picture incomplete.

`observedGeneration` is especially useful for checking how fresh a report is. If `metadata.generation` is greater than `status.observedGeneration`, the controller has not yet reported observing the latest configuration version. If the two values are equal, that only indicates the controller has observed the current generation; it does not mean the rollout is complete or the application is healthy.

## 4. Actual State: What Is Happening in the Cluster?

Actual state describes what is happening at the underlying layers and from the user's perspective. It includes details that a single status field cannot fully capture:

- Whether the container runtime has actually created and is running the container with the desired image.
- Whether the process inside the container continues running normally or is hung, deadlocked, or repeatedly failing.
- Whether the Pod can communicate with DNS, Services, databases, message brokers, and dependent services.
- Whether volumes are mounted and readable/writable.
- Whether real requests reach the right Pod, complete on time, and return valid results.

No single API field represents the entire actual state. Operators must combine multiple sources of evidence: runtime state on the node, application logs, metrics, traces, connectivity checks, business-level probes, and user signals. Actual state is also tied to a specific time and check scope; one successful request does not prove all requests succeed.

Observed state is information about actual state, not identical to it. A Pod may be reported as Ready because the probe only checks that the HTTP process is alive, while payment operations still fail because the application cannot connect to the database. In that case, the control plane is accurately observing the probe result, but the probe signal is insufficient to represent business health.

## 5. How the Three States Interact in the Orchestration Loop

Controllers in Kubernetes operate in a reconciliation loop. A controller reads the desired state and the current state it observes, identifies the difference, takes appropriate action, and observes again. Actions may include creating Pods, deleting excess Pods, updating resources, or waiting for an external condition to be met.

```mermaid
flowchart TD
    A[Desired state<br/>spec] --> C[Controller reads and compares]
    B[Observed state<br/>API status, Pod, Node] --> C
    C --> D{Desired condition reached?}
    D -- No --> E[Perform orchestration action]
    E --> F[Scheduler, kubelet, container runtime]
    F --> G[Workload and infrastructure change]
    G --> H[Collect new state]
    H --> B
    D -- Yes --> I[Continue monitoring]
    I --> B
    G -. Verify with metrics,<br/>logs, and real requests .-> J[Assess actual state]
```

The goal of the loop is to drive the system toward the desired state and maintain it when drift occurs. Because steps happen asynchronously, the three states do not have to match at every instant. What matters is whether the discrepancy is being addressed, decreasing over time, and staying within acceptable bounds.

For example, when scaling replicas from two to three, the desired state changes as soon as the API accepts the update. The scheduler may not have found a suitable node yet; once a node is assigned, kubelet pulls the image and starts the container. Next, the readiness probe must succeed before the Pod is added to the set of ready endpoints. Throughout this process, observed state sequentially records intermediate steps while actual state on the node changes as execution progresses.

## 6. Reading a Non-Converged Deployment Scenario

Suppose the operations team updates the `checkout` Deployment to image `2.4.0` and requests three replicas. After a while, the signals show:

| Perspective | Result |
|---|---|
| Desired | Three replicas using image `2.4.0`. |
| Observed | `observedGeneration` matches `generation`; three Pods match the new template, but only two Pods are Ready and Available. |
| Actual check on nodes and application | Two Pods serve requests successfully; the remaining Pod created its container but fails the readiness check because it cannot connect to a dependent service. |

From this, we can conclude that the controller has recognized the new configuration and most of the workload has updated, but the system has not converged to the desired serving condition. Having `updatedReplicas` equal to three does not prove all three Pods are ready. Having a running container does not prove the application can serve requests.

Operators should trace the chain of evidence: identify which Pod is not Ready, read its conditions and events, inspect container logs, verify DNS and connectivity to dependent services, and then check related network configuration or credentials. Looking only at `kubectl get deployment` and seeing three replicas could cause you to miss the root cause.

Other common types of discrepancy:

| Symptom | Interpretation and Inspection Path |
|---|---|
| Desired is three Pods, observed shows only two | Pod creation has not completed. Check the scheduler, node resources, quotas, admission policies, and events. |
| Desired uses new image, Pods still run old image | Rollout has not finished or the new template has not been processed by the controller. Compare Pod template, generation, and rollout status. |
| API reports Pod Ready, but real requests fail | The probe may be too shallow, endpoints or networking may have issues, or the failure lies in business logic/dependencies. Check requests, logs, traces, and metrics. |
| Pod is deleted, but resources remain on the node | It may still be in termination or the runtime has not finished cleanup. Check deletion status, kubelet, and the container runtime. |
| Observed state stops updating when a node disconnects | Reports may be stale. Check Node conditions, heartbeats, and connectivity between the node and the control plane. |

## 7. Verification Workflow When the Three States Do Not Match

When a workload does not reach the desired outcome, follow this sequence:

1. **Confirm the requirement.** Read the manifest or authoritative configuration source to verify the required image, replicas, resources, selector, probes, and constraints. Check whether an autoscaler or another controller is modifying the same field.
2. **Check the control plane's report.** Inspect `spec`, `status`, `generation`, `observedGeneration`, conditions, and rollout status. Determine whether the report reflects the latest configuration.
3. **Isolate the workload.** List Pods, assigned nodes, container statuses, restart counts, readiness, and relevant events.
4. **Verify actual state.** Read logs, inspect metrics and traces, test connectivity to dependent services, check endpoints, and send representative business requests.
5. **Fix the root cause and re-observe.** Adjust configuration, resources, image, probes, or infrastructure based on the evidence. Then monitor the reconciliation loop and confirm the result in both `status` and application behavior.

Useful Kubernetes commands:

```bash
# Read the Deployment configuration and status
kubectl get deployment checkout -n production -o yaml

# Watch rollout progress
kubectl rollout status deployment/checkout -n production

# View Pods, nodes, statuses, and restart counts
kubectl get pods -n production -l app=checkout -o wide

# Inspect conditions, events, and reasons recorded by Kubernetes
kubectl describe pod <pod-name> -n production

# Read container logs
kubectl logs <pod-name> -n production -c checkout

# View recent events in the namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

These commands surface observed state and partial workload evidence. To evaluate actual state, you still need to verify requests, connectivity, and business metrics appropriate to the application.

## 8. Operational Principles to Remember

**Use a single authoritative source for desired state.** If Git manifests, pipelines, and manual edits all modify the same resource, the system can be pulled in conflicting directions. Establish a primary configuration source and a clear change workflow.

**Design meaningful observability signals.** Readiness probes should reflect whether the application can accept traffic. Liveness probes should detect when a process needs to be restarted. Avoid placing all external dependencies into a liveness probe if doing so could cause multiple Pods to restart simultaneously during a transient dependency outage.

**Distinguish observed from completed.** `observedGeneration` shows which configuration version the controller has seen; replica counts and conditions show progress; application-level checks show whether users are getting the intended results. Each signal answers a different question.

**Evaluate divergence over time.** A brief discrepancy during a rollout is normal. A prolonged, growing, or service-impacting discrepancy requires investigation and alerting. Combine convergence time with indicators such as request success rate, latency, and available replicas.

**Design controllers and workflows to be idempotent.** Reconciliation can run multiple times. Orchestration actions should be idempotent and grounded in current state to avoid side effects when a controller retries after an error or interruption.

## 9. Self-Check

1. A Deployment declares `spec.replicas: 4`, while `status.readyReplicas: 3`. Which field represents desired state and which represents observed state?
2. Does `metadata.generation` equaling `status.observedGeneration` prove that all Pods are ready to serve traffic? Why or why not?
3. A Pod is reported as Ready, yet payment requests fail because it cannot reach the database. What additional evidence should you inspect to determine the actual state?
4. Why should a Pod's `Running` phase not be treated as sole proof that the application is healthy?

**Suggested answers:** `spec.replicas` is the requirement; `status.readyReplicas` is the report of Ready Pods. Equal generations only indicate that the controller has observed the latest configuration. You should check probes, logs, metrics, traces, database connectivity, and business requests. `Running` describes the Pod/container lifecycle phase and does not guarantee readiness or business correctness.
