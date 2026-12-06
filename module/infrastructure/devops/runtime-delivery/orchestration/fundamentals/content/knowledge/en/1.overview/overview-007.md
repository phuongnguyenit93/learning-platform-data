# What the Orchestration Platform Handles vs. What Remains the Application's Responsibility

A container orchestration platform manages how workloads are deployed and operated across a cluster. The platform can select nodes to run Pods, maintain desired replica counts, replace failed Pods, roll out new versions, provide stable service names, attach volumes, and adjust replica counts with load. These capabilities help operations teams manage applications consistently across multiple machines.

However, the orchestration platform does not understand the business semantics of an application. It cannot fix broken algorithms, prevent duplicate data writes, decide whether a transaction is valid, or make calls to external systems always succeed. The application remains responsible for its logic, data, communication, and process behavior.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this boundary serves as the foundation for learning desired state, scheduling, service discovery, storage, rollouts, self-healing, autoscaling, and troubleshooting as commonly practiced in Kubernetes.

## 1. Two Cooperating Parts: Workload Orchestration and Business Execution

You can picture the system as two parts working together:

- **The orchestration platform** manages resources and workload lifecycles on the cluster. Operators declare desired state; control components continuously observe actual state and work to bring it closer to desired state.
- **The application** runs inside containers. It receives requests, executes business logic, reads and writes data, and communicates with dependent services.

With Kubernetes, users typically declare Deployments, Services, PersistentVolumeClaims, HorizontalPodAutoscalers, and related resources through the API. Controllers watch these resources and create or adjust required objects. The scheduler picks nodes for unassigned Pods. On nodes, kubelet coordinates with the container runtime to start and monitor containers. Status and health signals are reported back to the control system.

~~~mermaid
flowchart LR
    A["Application team declares desired state"] --> B["Kubernetes API"]
    B --> C["Controllers maintain workload counts and lifecycle"]
    C --> D["Scheduler selects suitable node"]
    D --> E["Kubelet and container runtime"]
    E --> F["Pod runs application"]
    F --> G["Status, probes, and metrics"]
    G --> C
~~~

The control loop allows the cluster to adjust continuously when changes occur: a node stops operating, a Pod is deleted, replica count drifts from configuration, or the deployed version updates. This loop manages workload state. It does not replace the request-processing loop inside the application.

An important point is that declaring desired state does not mean the platform guarantees that state will always be achieved. For instance, if a Deployment requests three Pods while the cluster lacks CPU or memory, one or more Pods may remain in Pending state. The controller keeps attempting to converge toward desired state, while adding cluster capacity or adjusting resource requests requires appropriate operational decisions.

## 2. What the Orchestration Platform Can Handle

### 2.1. Maintaining Desired State

Rather than requiring operators to manually start each container, the platform receives a declaration describing the intended outcome, such as:

- Having three replicas of an API.
- Pods using a specific image version.
- Pods scheduled only onto nodes meeting declared conditions.
- The application needing a network port, configuration, credentials, or a volume.
- A service being reachable by a stable name within the cluster.

Controllers compare actual state with the declaration and apply necessary changes. If a Pod belonging to a Deployment is deleted, the controller can create a replacement Pod to maintain the replica count. If the image configuration changes, the controller executes an update process per the configured strategy.

This mechanism is called **reconciliation**. Operators describe the target state; controllers continuously handle drift between actual state and target state.

The platform can only adjust attributes it manages and observes. It cannot deduce that an order was processed properly or that a financial report holds valid figures merely because Pods are running.

### 2.2. Choosing Where Workloads Run (Scheduling)

The scheduler decides which node a Pod is assigned to based on resources and declared constraints. Common factors include:

- CPU and memory requested by containers via **resources.requests**.
- Node resource limits and availability.
- **nodeSelector**, node affinity, and pod affinity/anti-affinity.
- Taints and tolerations.
- Rules for spreading Pods across nodes or zones to reduce risk concentration.

The application or operations team must supply appropriate resource requests and constraints. The scheduler does not inherently know whether a process is CPU-heavy or needs to sit close to a specific data service unless that information is declared.

Successful Pod scheduling does not guarantee fast application responses either. The scheduler picks a location capable of running the workload per cluster criteria; runtime performance still depends on code, data, networking, and services the application calls.

### 2.3. Lifecycle Management and Workload-Level Self-Healing

The platform can detect and handle several operational situations:

- A container terminates unexpectedly and the restart policy calls for retrying startup.
- A Pod is deleted or a node fails; the workload controller creates a replacement Pod when possible.
- Existing Pod count falls below desired replicas; the controller creates additional Pods.
- A Pod is not ready to receive traffic; Service mechanisms exclude that Pod from normal traffic-serving endpoints.

Kubernetes provides three probe types with distinct roles:

| Probe | Question to answer | Action or effect |
|---|---|---|
| **startupProbe** | Has the application finished starting up? | Gives the application time to start; other probes are not executed until the startup probe succeeds. |
| **readinessProbe** | Is the Pod ready to receive requests? | Unready Pods are removed from the corresponding Service's traffic-serving endpoints. Containers are not restarted solely because a readiness probe fails. |
| **livenessProbe** | Is the process still in a state where it can continue operating? | If consecutive failures exceed the configured threshold, kubelet restarts the container. |

Probes are only helpful when the application provides accurate signals. If a readiness endpoint always returns success even when the application cannot process requests, the platform will keep sending traffic to a Pod that is not truly ready. If a liveness probe checks an external flaky service, an external outage may trigger unnecessary restarts across many containers.

**Self-healing has limits.** The platform can replace a stopped process, yet cannot fix logic bugs causing the process to keep returning wrong results. Nor can it restore an overwritten record, repair corrupted data, or fix an application version containing business-logic bugs.

### 2.4. Releasing New Versions and Managing Rollouts

With Deployment, Kubernetes can orchestrate Pod updates using a rolling update strategy. A portion of Pods running the new version are created while old-version Pods continue serving. Readiness probes help the platform determine whether new Pods are ready to participate in serving.

Settings such as **maxSurge** and **maxUnavailable** control how many extra Pods can be created or temporarily unavailable during an update. Operators can also monitor rollouts, pause or resume updates, and revert to a previous Deployment revision when needed.

However, a successful rollout at the Kubernetes level only indicates that deployment conditions tracked by Kubernetes were met. It does not prove the new version is free of business bugs. Nor does the platform automatically ensure database schema changes are compatible with both old and new versions running concurrently during the transition.

Applications must support incremental deployment: APIs and schemas must stay compatible during transitions, migrations need planning, and release workflows must verify outcomes at the business level.

### 2.5. Providing Internal Networking and Service Discovery

Pods have short lifecycles; a Pod's IP address can change when the Pod is recreated. Service provides a stable access point for a group of Pods chosen by a label selector. Inside the cluster, applications can use a Service's DNS name to locate target services instead of hardcoding individual Pod IPs.

When the backing set of Pods behind a Service changes, Kubernetes updates the corresponding endpoints. This allows clients to keep calling a stable service name while Pods are replaced or scaled.

Service discovery solves address lookup and routing to eligible endpoints. Applications still need to handle communication-layer scenarios such as:

- Timeouts when a target service responds slowly or does not respond.
- Transient failures and bounded retry policies.
- Avoiding retries on unsafe operations or operations that could create duplicate transactions.
- Enforcing authentication, authorization, and validation of exchanged data.
- API version compatibility between services.

Resolving a DNS name does not guarantee a call will succeed or return accurate results.

### 2.6. Attaching Storage

The orchestration platform can provision or attach storage to Pods through resources like PersistentVolumeClaim and PersistentVolume. StorageClass can describe how volumes are provisioned according to storage types supported by the cluster. When a Pod is replaced, the volume can continue to be attached depending on configuration and storage system capabilities.

This enables workloads to use persistent data across Pod lifecycles. However, **volumes do not automatically equate to backup or disaster recovery**. Data protection still requires snapshot/backup policies, restore testing, access controls, and recovery plans if storage or a deployment zone fails.

The application is responsible for how data is read and written, transactions, concurrency locking, data formats, migrations, and I/O error handling. If two replicas write to the same file concurrently without proper coordination, successful volume attachment by the platform will not resolve write conflicts.

### 2.7. Adjusting Replica Counts and Enforcing Resource Limits

HorizontalPodAutoscaler (HPA) can change replica counts based on metrics, such as CPU utilization or custom metrics. Resource requests and limits help the scheduler and node resource-management mechanisms make better decisions. Namespace ResourceQuota and LimitRange can help constrain resource usage.

These mechanisms require proper configuration and metric data. HPA does not inherently know which metric accurately reflects the application's serving capacity. If the system is bottlenecked by database queries, increasing Pod count can put even heavier load on the database. If the application stores sessions in a single Pod's local memory, scaling replicas also requires planning how user sessions are maintained.

Application teams must understand load characteristics, define sensible requests/limits, expose meaningful metrics, and design applications to scale horizontally when needed.

### 2.8. Providing Cluster-Level Access Control and Policies

Kubernetes provides mechanisms such as RBAC, ServiceAccounts, NetworkPolicies, and Pod security policies to control API access, workload identity, network flows, and certain container runtime privileges.

These mechanisms provide a foundation for policy enforcement, yet effectiveness depends on configuration. For example, granting overly broad permissions to a ServiceAccount still leaves a workload with greater access scope than necessary.

Kubernetes RBAC controls which user or ServiceAccount may manipulate Kubernetes resources. It does not replace end-user authentication in the application, per-record access checks, or verifying whether a user is authorized to perform a specific business operation.

## 3. Responsibilities Remaining with the Application

### 3.1. Business Logic and Data Correctness

The application must decide whether a request is valid, whether a transaction is accepted, and what data must be created or updated. The platform does not understand billing rules, order states, credit limits, or the meaning of a data field.

The application must ensure properties suited to the business domain, such as:

- Validating inputs and handling predictable errors.
- Maintaining transactions and required consistency.
- Preventing duplicate processing when clients or intermediaries resend requests.
- Managing migrations and data compatibility across versions.
- Having data-level recovery plans coordinated with the storage platform's backup policies.

A healthy new Pod can still write incorrect data if the bug resides in code or business rules.

### 3.2. Process Behavior During Startup and Shutdown

The platform can send a stop signal to a container and wait for **terminationGracePeriodSeconds**. The application should handle signals such as **SIGTERM** in a controlled manner:

1. Stop accepting new work or switch readiness state to unready.
2. Complete or gracefully cancel in-flight requests.
3. Close connections, release resources, and flush required data.
4. Exit before the allowed timeout expires.

If the process ignores stop signals or leaves data writes incomplete, the platform sending the proper signal still does not ensure safe shutdown. For queue-processing workers, applications also need appropriate ack/nack mechanisms, visibility timeouts, or idempotency to prevent lost or duplicate work.

### 3.3. Providing Meaningful Health Signals

The application must clearly define what each probe endpoint or mechanism reflects. A common division is:

- Startup signals that primary initialization has completed.
- Readiness signals that the process can accept more requests at the current moment.
- Liveness signals that the process can continue operating and is not stuck in a state requiring a restart.

Do not mechanically bundle every external dependency into liveness. If the database temporarily loses connectivity, failing liveness can cause every replica to restart one after another while the outage is actually at the database. Readiness can reflect that the application is temporarily unable to serve, whereas liveness should focus on the process's own ability to keep functioning.

Probe definitions must align with how the application serves requests and how the cluster handles failures.

### 3.4. Fault Tolerance When Communicating with Dependent Services

The platform can keep Service addresses stable, yet the application must still design reliable communication. A dependent service may be slow, overloaded, reject connections, or return errors. Applications should select timeouts, bounded retries, exponential backoff, circuit breakers, and fallback handling where business rules permit.

Retries must account for idempotency. If a client receives no response after sending a payment-creation request, it cannot assume the operation did not happen and unconditionally resend it. Applications need idempotency keys or reconciliation mechanisms to avoid duplicate transactions.

### 3.5. Designing State for Scaling and Pod Replacement

Pods can be replaced at any time during the workload lifecycle. Consequently, data requiring long-term persistence should not be stored solely in a container's ephemeral filesystem or in one replica's memory if the application needs to access it again after Pod replacement.

Applications typically need to place shared state in databases, object storage, caches, or suitable storage systems. If state lives in local memory, session affinity, state synchronization, or recovery mechanisms must be clearly established. When scaling from three to six replicas, replicas must coordinate properly with the same data source without creating conflicts.

### 3.6. Security at the Business Layer and Application Interface

The platform manages part of cluster identity and access boundaries. The application still must authenticate client identities, verify role or resource permissions, validate input data, protect secrets in use, and avoid logging tokens or sensitive data.

For instance, a ServiceAccount having permission to read a Secret in a namespace does not mean every user calling the application's API is permitted to view that Secret's contents. The application must enforce end-user permissions at the proper layer.

### 3.7. Observing and Measuring Business Behavior

The cluster can supply Pod status, events, resource metrics, and container logs. Application teams must add contextual logs, business metrics, distributed traces across inter-service calls, and indicators such as error rates, latency, successful transaction counts, or queue depth.

Observing only CPU and Pod status can show workloads running while failing to reveal that users are encountering errors. Platform signals and application signals must be combined for troubleshooting.

## 4. Responsibility Boundaries Across Common Scenarios

| Capability | Orchestration platform handles | Application or application team handles |
|---|---|---|
| Scheduling | Select nodes based on declared resources and constraints. | Declare requests/limits, affinity, and resource requirements matching actual load. |
| Desired state | Compare actual state with desired state and adjust workloads. | Choose appropriate replica counts, images, configuration, and policies. |
| Self-healing | Restart containers per policy, create replacement Pods, and maintain replicas where possible. | Handle code bugs, bad data, deadlocks, business errors, and idempotency. |
| Health checks | Execute probes and use results to decide restarts or removing Pods from serving endpoints. | Implement probes accurately reflecting startup, serving readiness, and continued liveness. |
| Rollout | Create and replace Pods per deployment strategy and monitor rollout conditions. | Ensure API/schema compatibility, safe migrations, and validate business outcomes. |
| Service discovery | Provide Services, DNS, and update endpoints. | Configure timeouts, retries, authentication, error handling, and protocol compatibility. |
| Storage | Provision or attach volumes per configuration and supported drivers. | Ensure read/write correctness, backup/restore, migrations, and concurrent access coordination. |
| Autoscaling | Change replica counts based on metrics and configured thresholds. | Pick metrics, design for horizontal scaling, manage state, and control load on dependencies. |
| Security | Provide RBAC, ServiceAccounts, and cluster-level policies. | Authenticate, enforce business authorization, protect data, and handle secrets safely. |
| Observability | Supply infrastructure/workload status and signals. | Instrument the application and define indicators reflecting user experience and business health. |

Many capabilities require both sides to execute together. For example, the platform includes a Pod in endpoints only when readiness passes, yet the application team must define what "ready" means. HPA can scale up replicas, yet the application must support multiple active replicas and dependent services must withstand the added load.

## 5. Example: Deploying an API with Three Replicas

Suppose a development team provides a product catalog API running on port 8080. The team wants three Pods, each with resource bounds, health probes, and access via a stable Service.

An illustrative Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/catalog-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
~~~

Service providing a stable access name for Pods carrying the matching label:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

When applying these declarations, the platform handles:

1. Deployment controller creates and maintains three Pods matching the selector.
2. Scheduler selects nodes matching Pod requests and constraints.
3. Kubelet on nodes starts containers and executes probes.
4. Service maintains a stable access point and updates endpoints based on Pod status.
5. When the image updates, Deployment orchestrates the rollout per configured strategy.

The application team remains responsible for:

- Providing an image that starts up and listens on the right port.
- Implementing **/startupz**, **/readyz**, and **/livez** with appropriate semantics.
- Shutting down safely within the allotted grace period, handling in-flight requests, and releasing connections.
- Ensuring three replicas can process requests concurrently, such as not relying on sessions stored only in one Pod's memory.
- Handling errors when calling databases or other services, including timeouts and safe retries.
- Ensuring version 1.4.0 is compatible with data and versions that may still be running during a rollout.

If a Pod is deleted, the platform can create a replacement Pod. If version 1.4.0 has a bug causing the API to miscalculate product prices, the platform may still keep all three Pods in Ready state. The pricing bug must be fixed in the application and addressed through an appropriate release process.

This example shows that Kubernetes manifests describe how to run an application. Service quality and correctness still depend on how the application is built.

## 6. Reading Signals Accurately During Incidents

When diagnosing, distinguish platform errors from errors inside the application. A few typical scenarios:

| Symptom | Platform-side checks | Application-side checks |
|---|---|---|
| Pod in Pending state | Requests, node capacity, taints/tolerations, affinity, quotas, and scheduling events. | Review declared resource levels and deployment requirements. |
| Pod in CrashLoopBackOff | Restart count, container status, probes, configuration, and Pod events. | Read process logs, startup errors, dependencies, deadlocks, or misconfiguration. |
| Pod Ready yet API returns 5xx | Service selector, endpoints, network policies, and traffic path. | Handlers, error logs, database queries, timeouts, and dependencies. |
| Rollout not progressing | Deployment/ReplicaSet status, new Pods, readiness, and cluster resources. | Startup/readiness, version compatibility, migrations, and initialization errors. |
| HPA not scaling replicas | Metrics API, HPA status, requests, and min/max replica limits. | Does the metric accurately reflect load; is the app bottlenecked on CPU, database, locks, or queues? |
| PVC not Bound or mount error | StorageClass, provisioner/CSI, quotas, permissions, and volume events. | Mount path, filesystem permissions, and how the app handles I/O errors. |

An effective troubleshooting process usually works from the outside in:

1. **Can the cluster allocate resources?** Check nodes, quotas, scheduling, and storage.
2. **Are workloads created and running?** Check Deployment, Pods, container states, and events.
3. **Are Pods considered ready?** Check readiness probes and Service endpoints.
4. **Do requests reach the right application?** Check DNS, Service, endpoints, and network policies.
5. **Is the application processing requests correctly?** Check logs, metrics, traces, data, and dependent services.

Do not conclude "the cluster is healthy" simply because all Pods are Running. Running describes the Pod's lifecycle phase; Ready indicates configured readiness conditions passed; neither proves all business logic is working. Conversely, a Pending Pod is not necessarily a code bug: the cluster may simply lack a node meeting resource requirements.

## 7. Misconceptions to Avoid

- **"Three replicas guarantee the service is available."** Three replicas is a desired state. The cluster might lack resources, and all three replicas can share an application bug or dependency failure.
- **"A restarted container means the application has self-healed."** A restart merely reruns the process. Logic bugs, corrupted data, or misconfigurations remain intact.
- **"Rollout complete means the release succeeded."** Rollout reflects deployment conditions at the workload level. Errors, latency, and business outcomes still need verification.
- **"Service discovery guarantees inter-service calls succeed."** Service helps locate endpoints. Timeouts, retries, authentication, and error handling remain the responsibility of client and server.
- **"PersistentVolumeClaim means data is backed up."** A PVC represents a storage request. Backups, restores, and recovery testing require separate mechanisms.
- **"HPA solves every performance problem."** HPA changes replica counts based on metrics. It does not fix slow queries, lock contention, CPU-heavy algorithms, or overloaded dependencies.
- **"Cluster RBAC replaces user authorization."** RBAC protects the Kubernetes API. Applications must still enforce user and service permissions per business rules.

## 8. Self-Check Questions on Responsibility Boundaries

For every incident or operational requirement, ask yourself:

1. Is this a state Kubernetes can observe and control directly, or a business outcome only the application understands?
2. Does the platform have enough declarations to act: requests, probes, selectors, volumes, policies, metrics?
3. Does the application honor the right contracts: health endpoints, stop-signal handling, timeouts, idempotency, and version compatibility?
4. If a Pod is replaced or replica counts change, will persistent state remain accessible and data stay consistent?
5. What do current observability signals prove, and what signals are still missing to confirm user experience?

Once you can answer these questions, you can pinpoint the right layer to inspect and avoid expecting the orchestration platform to automatically solve issues belonging to application logic or data.

The orchestration platform provides mechanisms to run workloads reproducibly, scalably, and self-adjusting toward desired state. The application provides meaningful behavior: handling requests accurately, protecting data, communicating safely, and starting or stopping cleanly. Reliable cluster operations require both sides cooperating through clear contracts on resources, health, networking, storage, and process lifecycles.
