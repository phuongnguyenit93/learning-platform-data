# Lifecycle from Application Declaration to Serving and Termination

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, we examine how an orchestration platform turns an application declaration into running workloads on a cluster, keeps them in the desired state, routes traffic to the right places, and handles updates or termination. This provides the foundation for understanding scheduling, service discovery, storage, rollouts, self-healing, autoscaling, access control, and troubleshooting in Kubernetes environments.

An orchestrated application is more than just a running container. It also has a replica count to maintain, resources to allocate, conditions for receiving traffic, configuration, data requiring persistent storage, and rules for safe shutdown. The cluster coordinates multiple components to turn those requirements into actual state.

## 1. Viewing an Application as a Lifecycle

The lifecycle typically begins when the development team packages the application into an image and declares how to run the application using Kubernetes resources. The cluster then accepts the declaration, creates Pods, selects nodes, starts containers, checks readiness, and exposes an access point. While serving, controllers continuously compare the actual state with the desired state. When changes occur, the cluster updates or scales workloads. When the application is no longer needed, the cluster removes it from the serving path and terminates processes within a configured grace period.

```mermaid
flowchart TD
    A[Package application into image] --> B[Declare workload and resources]
    B --> C[API Server validates and stores desired state]
    C --> D[Controller creates ReplicaSet and Pods]
    D --> E[Scheduler selects node]
    E --> F[Kubelet and container runtime start Pod]
    F --> G[Check readiness]
    G -->|Ready| H[EndpointSlice and Service include Pod]
    H --> I[Ingress or Gateway brings traffic in]
    I --> J[Observe, self-heal, and scale]
    J --> K[Update or terminate workload]
    K -->|Update| B
    K -->|Terminate| L[Stop receiving traffic and stop process]
```

Steps in the diagram can occur in parallel. For example, controllers continue creating Pods while the scheduler assigns Pods one by one; endpoints and network configurations are also updated by separate control components. The diagram illustrates the conceptual flow so learners can locate each component's responsibilities.

## 2. Declaring the Desired State

Kubernetes uses a declarative model. Operators describe the state that must exist, while controllers continuously work to bring the cluster to that state. For a web application, a declaration typically answers the following questions:

- Which image and version should run?
- How many replicas of the application are needed?
- Which ports does the container use, and how much CPU and memory does it need?
- What conditions indicate the application has started, is alive, and is ready to accept requests?
- What configuration, credentials, or storage volumes does the application need?
- Under what service name should Pods be accessed?

A `Deployment` fits applications that do not store local state and need to maintain a set of Pods. `Deployment` manages `ReplicaSet`; `ReplicaSet` ensures the Pod count matches the desired replicas. Operators typically declare a `Deployment` instead of manually creating individual Pods, because Pods may be replaced during self-healing or updates.

The example below declares three replicas of a web service. Health check paths are examples only; an actual application must provide endpoints suited to how it initializes and handles requests.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app.kubernetes.io/name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app.kubernetes.io/name: web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: web
          image: ghcr.io/example/web:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "500m"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
```

`spec.replicas` describes the desired Pod count. `selector` must match the labels in `template`; if the two do not match, the Deployment cannot properly manage its Pods. Labels are also used by Services to locate target Pods. Images should be explicitly versioned; in environments requiring high reproducibility, images can be pinned by digest to prevent the same tag from pointing to different content over time.

`resources.requests` is the resource amount Kubernetes uses to schedule Pods. `limits` sets container resource caps enforced by the runtime and operating system. If requests are too low, the scheduler may place Pods on nodes lacking capacity under load; if requests are too high, the cluster may run out of suitable nodes. CPU and memory also behave differently when hitting limits: CPU is typically throttled, whereas exceeding memory limits can result in the container being terminated by the system.

A `Service` provides a stable address for a group of Pods with matching labels. For example, the Service below accepts connections on port 80 and forwards them to the port named `http` in matching Pods:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app.kubernetes.io/name: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

`ClusterIP` creates an internal access point within the cluster. To expose the application externally, systems typically combine Service with Ingress or Gateway and a corresponding controller. Service and Ingress/Gateway serve different roles: Service defines a stable backend group; Ingress or Gateway routes external traffic by host, path, protocol, and configured policies.

## 3. Cluster Receives Declarations and Reconciles State

When an operator submits a manifest using a tool like `kubectl apply`, the request passes through the API Server. The API Server authenticates identity, checks authorization, executes admission steps, and validates data before storing the desired state in the cluster datastore, typically etcd. Permission to read or modify each resource type depends on RBAC and active admission policies.

The API Server is the gateway to the Kubernetes API; it does not directly start containers. Controllers watch resources via the API and execute control loops:

1. Read the desired state, such as a Deployment requesting three replicas.
2. Observe the current state, such as only two matching Pods existing.
3. Create or update necessary resources to narrow the gap.
4. Repeat whenever changes occur or when the actual state does not yet meet requirements.

For a Deployment, the Deployment controller creates or adjusts a ReplicaSet. The ReplicaSet controller creates Pods to achieve the replica count. When a Pod is deleted or no longer maintained, the ReplicaSet can create a replacement Pod. Thus, the manifest describes the desired outcome and controllers are responsible for maintaining that outcome over time.

This is why you should think in terms of state rather than treating the cluster as a one-off sequence of commands. One successful Pod creation command does not ensure the application will keep running; controllers must continue monitoring and adjusting as nodes, containers, or resources change.

## 4. Scheduling: Choosing Where Pods Run

A new Pod usually starts in `Pending` state while not yet assigned to a node or still waiting for a required condition. The scheduler watches unassigned Pods, evaluates nodes able to satisfy requirements, and selects a suitable node. The scheduler does not start containers; it records the assignment decision so the kubelet on the node performs the next steps.

Scheduling decisions depend on multiple factors:

- **Resources:** requested CPU and memory must fit within available allocatable resources on the node. The scheduler primarily uses requests to evaluate Pod placement feasibility.
- **Labels and affinity:** `nodeSelector`, node affinity, and Pod affinity/anti-affinity restrict or prefer placement locations based on node characteristics or relationships between Pods.
- **Taints and tolerations:** taints can prevent normal Pods from running on a node; a Pod needs a corresponding toleration to be considered for that node.
- **Topology distribution:** topology spread constraints help distribute replicas across zones, nodes, or failure domains to reduce the risk of a single failure taking down the entire service.
- **Storage and hardware constraints:** volumes, CPU architecture, special devices, and cluster constraints can narrow the set of eligible nodes.

If no node meets the requirements, the Pod may remain in `Pending` state. In that case, check Pod events to identify the cause, such as insufficient CPU, insufficient memory, untolerated taints, unsatisfiable affinity rules, or unready volumes. Adding nodes does not always solve the problem if constraints in the manifest are inherently unsatisfiable.

## 5. Kubelet Starts and Maintains Containers

After a Pod is assigned to a node, the kubelet on that node receives the Pod specification and coordinates with the container runtime via CRI. Kubelet instructs the runtime to pull images if needed, create containers, apply configuration, and monitor status. CNI provides network connectivity for the Pod; CSI may participate in provisioning and attaching volumes when the Pod requests storage.

A Pod can contain one or more containers sharing certain resources such as the network namespace and declared volumes. Containers in the same Pod are commonly colocated when they need tight coordination, such as a main application and a sidecar assisting with proxying or log collection. Independent services should not be grouped into the same Pod merely because they belong to the same product; each workload needs an appropriate lifecycle and scaling capability.

Pod status and container status are two distinct layers of information. A Pod has common phases such as `Pending`, `Running`, `Succeeded`, `Failed`, and `Unknown`. A container can be `Waiting`, `Running`, or `Terminated`. A Pod in the `Running` phase does not mean the application is ready to accept traffic: the container may still be initializing, probes may not have passed, or external dependencies may not be ready.

### Three Probe Types and Their Meanings

Kubernetes provides three commonly used probe types to check container lifecycle:

| Probe | Question to answer | Action when probe fails |
|---|---|---|
| `startupProbe` | Has the application finished starting up? | Kubelet keeps checking; once the failure threshold is exceeded, the container is restarted. Until the startup probe succeeds, liveness and readiness probes are not executed. |
| `readinessProbe` | Can the application currently accept requests? | The Pod is marked unready and is normally removed from Service traffic-serving endpoints. The container is not restarted solely because readiness fails. |
| `livenessProbe` | Is the container still operating according to the application's criteria? | Once the failure threshold is exceeded, kubelet restarts the container. |

Probes must accurately reflect the meaning of each state. Readiness can check request-handling capability and mandatory dependencies of the application. Liveness should check internal health conditions that a restart can recover from; if liveness depends on an external service experiencing an outage, many healthy containers could be restarted simultaneously. Startup probes are useful for slow-starting applications because they prevent liveness from prematurely concluding the container is hung.

## 6. From Ready Pods to User Traffic

A Service selects Pods based on its selector. Kubernetes maintains EndpointSlices to represent the corresponding backend addresses and their states. Unready Pods are normally excluded from the list of ready serving endpoints. As a result, a Service can keep a stable address while backend Pods are created, replaced, or scaled.

Within the cluster, DNS typically allows workloads to find Services by names such as `web` or fully qualified names including the namespace. The cluster's data plane, such as kube-proxy or an eBPF-based networking implementation, forwards connections to appropriate backends. Implementation details depend on the networking solution and cluster configuration.

The typical path of an external HTTP request is:

1. The client connects to the cluster's public address or load balancer.
2. The Ingress controller or Gateway controller applies host, path, TLS, and routing policy rules.
3. Traffic is forwarded to the backend Service.
4. The Service data plane selects an appropriate endpoint.
5. A container inside the Pod processes the request and returns the response.

If Pods are running yet the Service has no ready endpoints, inspect the Service selector, Pod labels, and readiness probe. If the Service has endpoints yet external clients cannot reach it, inspect Ingress/Gateway, DNS, load balancer, NetworkPolicy, firewall, and network paths. Diagnosing layer by layer narrows down the root cause faster.

## 7. Configuration and Data Accompanying Workloads

Applications typically require environment-specific configuration. `ConfigMap` fits non-sensitive configuration data; `Secret` is meant for sensitive data such as tokens or passwords. Using Secrets does not automatically guarantee absolute confidentiality: RBAC must be restricted, stored cluster data protected, logs controlled, and integrating a dedicated secret management system considered. Passwords or tokens should not be placed directly into images or manifests stored in public source repositories.

Containers can be replaced at any time, so data that must survive Pod lifecycles should be stored on appropriate volumes. A `PersistentVolumeClaim` (PVC) describes storage requirements; a PVC can bind to an existing PersistentVolume or be dynamically provisioned via a StorageClass and cluster provisioner.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: web-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
```

The PVC above is merely an example requesting 10 GiB; actual provisioning capability depends on StorageClass, provisioner, quotas, and cluster policies. When using a PVC in a Pod, declare a volume referencing the claim and mount the volume into the path used by the application. `ReadWriteOnce` does not mean every container on every node can write concurrently; access semantics depend on volume type and storage implementation.

For workloads requiring stable network identities and storage per replica, `StatefulSet` may fit better than Deployment. However, StatefulSet does not replace backup, recovery, replication, or application-level data consistency design. Orchestration can attach and maintain volumes according to rules, but cannot automatically guarantee data stays valid or recoverable after every failure.

## 8. Maintaining Service: Self-Healing and Scaling

Self-healing is the result of multiple control layers. If the process in a container exits, kubelet can restart the container according to its restart policy. If a Pod managed by a ReplicaSet is deleted or ceases to exist, the ReplicaSet controller creates a replacement Pod. If a node fails, controllers and the scheduler can help recreate workloads on other nodes when conditions allow. Readiness probes stop traffic from being sent to Pods no longer eligible to serve.

These mechanisms have limits. A replacement Pod does not automatically recover data stored only in the old Pod's ephemeral filesystem. Nor can the cluster automatically fix logic bugs in the application, repair a corrupted database, or guarantee external dependencies stay operational. Self-healing must be paired with persistent data design, backups, distributing replicas across failure domains, and system observability.

As load changes, Pod counts can be scaled up or down. Horizontal Pod Autoscaler (HPA) adjusts replica counts based on metrics such as CPU, memory, or custom metrics. For CPU metrics measured as utilization against requests, requests must be configured sensibly; missing requests or broken metric pipelines can prevent autoscaling from producing intended results. HPA also needs time to collect metrics, create Pods, schedule, and start the application, so it cannot react instantaneously to every traffic spike.

Workload autoscaling and node autoscaling address two different layers. HPA increases Pod counts; if existing nodes lack space, new Pods may sit Pending. Cluster Autoscaler or an equivalent mechanism can add nodes when the cluster is configured to support it. Scaling capacity also depends on quotas, cloud limits, available resources, and node provisioning time.

## 9. Version Updates and Rollouts

When an image or Pod template configuration changes, the Deployment creates a new ReplicaSet. With the `RollingUpdate` strategy, Kubernetes gradually scales up Pods of the new version and scales down Pods of the old version within `maxSurge` and `maxUnavailable` bounds. In the earlier example, `maxSurge: 1` allows at most one extra Pod above the desired replica count during an update; `maxUnavailable: 0` requires maintaining the full number of available Pods per Deployment conditions during the rollout.

Readiness probes directly affect whether a rollout can proceed. If new Pods do not become ready, the Deployment may wait instead of continuing to remove old Pods. This is a useful mechanism to limit disruption, but does not replace cross-version compatibility testing, planned data migrations, error monitoring, and rollback strategies.

Rollout progress and previous revisions can be tracked or reverted using commands such as:

```bash
kubectl rollout status deployment/web
kubectl rollout history deployment/web
kubectl rollout undo deployment/web
```

`rollout undo` restores the Pod template to a previous revision stored in Deployment history. This command does not automatically reverse data changes written to the database by the new version. Therefore, application rollback and data schema rollback must be designed separately.

## 10. Graceful Workload Termination

When deleting a Deployment or scaling replicas down to 0, Kubernetes begins terminating the corresponding Pods. The API records the deletion request; EndpointSlices and networking components update endpoint states during this process. Traffic path updates experience propagation delay, so applications still need to handle receiving additional requests during shutdown.

Kubelet carries out container termination within `terminationGracePeriodSeconds`:

1. The Pod enters terminating state and is marked no longer ready to serve through standard endpoint mechanisms.
2. If a `preStop` hook exists, kubelet runs that hook. Hook execution time counts toward the allotted termination grace period.
3. Kubelet sends a `SIGTERM` signal to the container's main process so the application has an opportunity to shut down cleanly.
4. The application stops accepting new work, completes or closes in-flight requests, releases resources, and exits.
5. If the process has not exited when the grace period expires, the runtime may forcefully kill it with `SIGKILL`.

Request-serving applications should handle `SIGTERM`, stop accepting new connections, and drain in-flight requests within the allowed time limit. Queue-processing workers should stop picking up new jobs and complete or safely return active jobs. Shutdown grace periods must be set according to maximum processing time and load balancer configuration. Do not assume all networking components update instantaneously the moment Pod deletion starts.

Deleting a workload also does not mean all related resources are deleted. PVCs, PVs, Secrets, ConfigMaps, Services, or resources managed by other controllers may have independent lifecycles. Before deleting storage data, understand the system's reclaim policy and data protection rules.

## 11. Monitoring and Troubleshooting Stage by Stage

When an application does not behave as expected, identify the first stage in the lifecycle where actual state diverges from desired state. Common commands include:

```bash
# View Deployment, ReplicaSet, and Pods
kubectl get deployment,replicaset,pods -o wide

# View reason and events of a Pod
kubectl describe pod <pod-name>

# View container logs in a Pod
kubectl logs <pod-name> --all-containers=true

# Track rollout progress
kubectl rollout status deployment/web

# Inspect Service and EndpointSlice
kubectl get service web
kubectl get endpointslice

# Inspect storage claims
kubectl get pvc

# View metrics if cluster has Metrics Server installed
kubectl top pods
```

| Symptom | Layer to inspect first | Common causes |
|---|---|---|
| Pod `Pending` | Scheduling and storage | Insufficient CPU/memory, unmatched node selector, untolerated taint, unbound PVC. |
| `ImagePullBackOff` or `ErrImagePull` | Image and registry | Incorrect name/tag, unreachable registry, missing image pull secret or pull permissions. |
| `CrashLoopBackOff` | Container startup | Application exiting repeatedly, misconfiguration, missing environment variables, bad startup command, or unsuitable probe. |
| Pod `Running` but `NotReady` | Readiness | Wrong health check endpoint, application still initializing, mandatory dependency not ready. |
| Service has no ready endpoints | Service and labels | Mismatched selector, Pod lacking expected labels, or readiness not passing. |
| Endpoints exist but unreachable externally | Ingress/Gateway and networking | Wrong routing rules, DNS, TLS, load balancer, NetworkPolicy, or firewall. |
| PVC `Pending` | Storage | Missing StorageClass, quota, provisioner issue, or incompatible topology constraints. |
| HPA not scaling replicas as expected | Metrics and autoscaling | Metrics API unavailable, missing resource requests, invalid metric, or replica bounds already reached. |

Read `kubectl describe` and Events to see what condition Kubernetes is waiting on or what error occurred. Container logs explain behavior inside the application; Pod status and events explain orchestration behavior. The two information sources complement each other. When diagnosing a Service, check selector, EndpointSlice, network policies, and client access path in order rather than blaming all connection failures on the application.

## 12. An End-to-End Deployment Walkthrough

Suppose the development team releases version `1.4.0` of a web service. The team builds the image and pushes it to a registry, then updates the Deployment manifest to request three replicas. The API Server validates the request and stores the desired state. The Deployment controller creates a ReplicaSet; the ReplicaSet creates three Pods. The scheduler picks suitable nodes based on requests and placement constraints. Kubelet on each node pulls the image, creates the container, configures networking, and mounts volumes if present.

Once the application finishes starting up, the startup probe succeeds. The readiness probe continues checking serving capability; Pods passing readiness are published via the Service's EndpointSlice. In-cluster clients call the Service via DNS; external traffic can enter via Ingress or Gateway. If a Pod fails, readiness can remove it from endpoints; kubelet or ReplicaSet handles restarting or replacing it depending on the failure type.

As load increases, HPA can raise the replica count. If the cluster lacks space, new Pods wait for scheduling until sufficient resources become available or nodes are added. When the team releases `1.5.0`, the Deployment creates a new ReplicaSet and rolls out per the declared strategy. If new Pods fail readiness, the rollout may pause progression so operators can investigate. When the service needs to be retired, the team scales replicas down or deletes the workload; Pods leave the serving path, handle shutdown, and terminate within the allotted grace period.

Throughout the lifecycle, operators should monitor at least available replica count, Pod status, request error rates and latency, resource utilization, rollout status, volume health, and cluster events. These signals indicate whether the cluster is achieving the desired state and whether the application is truly serving properly.

## 13. Key Takeaways

- Manifests describe the desired state; the API Server accepts and stores state, while controllers continuously reconcile to maintain it.
- Deployment and ReplicaSet maintain Pod counts; the scheduler picks nodes; kubelet and the container runtime run containers on assigned nodes.
- A `Running` Pod is not necessarily ready. Startup, readiness, and liveness probes serve three distinct purposes.
- Service creates a stable access point to matching Pods; EndpointSlice reflects backends, while Ingress/Gateway handles external entry paths.
- Requests affect scheduling and how certain autoscaling metrics are calculated; suitable volumes help data persist across Pod lifecycles.
- Self-healing and autoscaling rely on controllers, metrics, resources, and application design; they do not replace backups or application-layer error handling.
- Rollouts require readiness and cross-version compatibility; rolling back a Pod template does not automatically revert data changes.
- Safe shutdown requires removing workloads from the serving path, handling `SIGTERM`, draining work, and respecting termination grace periods.

By understanding these steps, learners can trace a request from manifest to serving container, identify the responsible component at each stage, and select the right signals for diagnosis when the lifecycle is disrupted.
