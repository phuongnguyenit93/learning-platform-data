# Distinguishing Single-Process Management from Replica-Group Management

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, learners need to understand how an orchestration platform maintains workloads according to desired state across a cluster. A fundamental distinction is that managing a single process on one machine and managing multiple replicas of an application across multiple nodes are two problems with different scopes. The first focuses on starting, monitoring, and stopping a single execution unit. The second must also decide replica counts, placement, how traffic is discovered and distributed, how failed replicas are replaced, and how the entire group is updated.

Both forms of management can coexist in one system. On each node, the operating system and container runtime still manage processes and containers. At the cluster level, Kubernetes orchestrates Pods so the overall application maintains the count and state declared by operators.

## 1. A Process Is an Execution Unit; a Replica Group Is a Service to Maintain

A process is a running program with its own memory space, threads, resources, and state. On a Linux machine, an administrator can use `systemd` to start a service at boot, monitor the main process, capture logs, and restart the service if the process exits abnormally. A process may also spawn child processes or multiple workers; thus, "managing a process" here refers to one managed service unit on a single machine, not asserting that the program has strictly one PID.

For example, a server may run a web process via a service unit. If the process stops, systemd can restart it according to configured policy. This mechanism handles keeping the service alive on that specific machine. It does not decide whether to move the service to another machine on hardware failure, spin up extra replicas on other nodes, or distribute requests across multiple replicas.

With a replica group, the questions change. An operator may require three replicas of a web service to remain available. Each replica is a Pod that can be scheduled onto a different node. If a Pod disappears, a controller creates a replacement Pod; if load increases, the system can increase the replica count; if a new version is released, replicas are updated according to a rollout strategy. A Service provides a stable access endpoint so clients do not need to know individual Pod addresses.

```mermaid
flowchart TB
    subgraph HOST[Managing a service unit on one machine]
        S[systemd or supervisor] --> P[Service process]
        P --> R[Restart when needed]
    end
    subgraph CLUSTER[Orchestrating a replica group on a cluster]
        D[Deployment: replicas = 3] --> RS[ReplicaSet]
        RS --> A[Pod A]
        RS --> B[Pod B]
        RS --> C[Pod C]
        V[Service] --> A
        V --> B
        V --> C
        RS -. reconcile and replace .-> RS
    end
```

The diagram emphasizes management scope. A supervisor on a host looks after the local service unit. Deployment and ReplicaSet orchestrate the set of Pods in the cluster; each Pod still relies on kubelet and the container runtime on its node for execution.

## 2. Managing a Single Process on One Machine

When managing a single process, operators typically focus on the following tasks:

- Choosing the executable, command-line arguments, environment variables, and working directory.
- Starting the process in the required dependency order.
- Monitoring whether the process is running or has exited, collecting logs and exit codes.
- Restarting according to policy when the process terminates.
- Sending stop signals and giving the program time to release resources.
- Restricting permissions, CPU, memory, and host resources.

Example minimal systemd service unit:

```ini
[Unit]
Description=Example web service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=webapp
ExecStart=/opt/web/bin/server --port 8080
Restart=on-failure
RestartSec=3
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
```

`ExecStart` specifies the program to run; `Restart=on-failure` tells systemd to restart when the service exits with an error; `TimeoutStopSec` sets the wait timeout during shutdown. This configuration helps a single machine keep a service running locally. If the machine loses power or suffers hardware failure, the service unit on that machine cannot automatically migrate the process to another machine.

Container runtimes also have mechanisms to monitor container lifecycles on a node. For instance, if a container's main process exits, the runtime and restart policy can decide whether to restart that container. Still, restarting a container on the same node remains local handling. Selecting another node, maintaining multiple replicas, and exposing those replicas as a service belong to the orchestration layer.

## 3. Managing a Replica Group on a Cluster

In Kubernetes, operators typically describe desired state using a workload resource. For stateless web applications, `Deployment` is a common choice. The `spec.replicas` field declares the desired number of Pods. The Deployment controller manages ReplicaSets; the ReplicaSet controller ensures the Pod count matches the requirement.

For example, `replicas: 3` asks the cluster to maintain three Pods matching the selector. Operators do not manually name each Pod or assign Pods to specific nodes. The scheduler selects nodes satisfying resource requests and placement constraints; kubelet on each chosen node instructs the container runtime to start the containers.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  labels:
    app.kubernetes.io/name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

In this example, the three Pods are three independent instances of the same Pod template. Each Pod has its own network address and lifecycle. A Pod may be recreated with a different name and IP address; clients should not hardcode Pod IP addresses. The selector in the Deployment must match the Pod template's labels so the ReplicaSet correctly identifies Pods belonging to the workload.

`replicas: 3` is a desired state, not a guarantee that three serving Pods exist at every instant. Pods may be Pending, starting up, not Ready yet, or undergoing replacement. Statuses to watch include desired replicas, current replicas, ready replicas, and available replicas.

## 4. The Difference Lies in Scope and Responsibilities

| Aspect | Managing One Process on One Machine | Orchestrating a Replica Group on a Cluster |
|---|---|---|
| Managed unit | A service or process on a host | A workload and set of Pods matching a selector |
| Scope | One operating system or node | Multiple nodes across a cluster |
| Count | Typically configures one service instance on the host | Declares desired replica count and scales with load |
| Startup | Supervisor or service manager runs the program | Controller creates Pods; scheduler picks nodes; kubelet starts containers |
| On process failure | Can restart the process/container on the host | Can restart container or create replacement Pod depending on failure type and controller |
| On node failure | Service on that node is impacted | Pods can be recreated on other nodes if the cluster has capacity |
| Access | Clients typically connect to host address or port | Service provides a stable address for backend Pods |
| Scaling | Typically increases resources or adds instances manually | Scales replicas manually or via HPA based on metrics |
| Updates | Replaces binary and restarts via host procedure | Rolls out between ReplicaSets and Pods per Deployment strategy |
| Data | May reside on the host's local filesystem | Requires volume and data models suited for multiple Pods |

The key difference is that replica-group orchestration must manage relationships among instances. An individual process may run fine while the overall service fails if backend selection, request distribution, unready-instance detection, or Pod count changes are not handled properly.

## 5. One Replica Does Not Mean One Process or One Container

When reading Kubernetes manifests, distinguish three concepts:

- **Container:** an execution environment for one or more processes, isolated by the runtime and OS configuration. The main process typically runs as PID 1 in the container's namespace; the program can still spawn child processes and multiple threads.
- **Pod:** the smallest unit Kubernetes schedules. A Pod may contain one container or multiple tightly coupled containers sharing a network namespace and optionally mounted volumes.
- **Replica:** an instance of the workload following the Pod template. With a Deployment, each replica typically corresponds to one independent Pod.

Thus, three replicas of a Deployment usually mean three Pods, not three threads inside one process and not necessarily three containers in total. If each Pod has an application container and a sidecar, three replicas produce six containers. Sidecars can handle proxying, certificate syncing, or log collection, and belong in the same Pod when they need to share the Pod's lifecycle or resources.

The replica model fits well when each replica can handle requests relatively independently. If an application runs a single-threaded process, increasing replicas creates additional application instances; it does not automatically parallelize a single in-flight request. Increasing replicas improves aggregate throughput across many independent requests and can improve fault tolerance when replicas are distributed appropriately.

## 6. Service Turns Multiple Pods into One Stable Access Point

When a Pod is recreated, its IP address can change. If clients connected directly to individual Pods, clients would have to update address lists themselves and handle disappearing Pods. A Kubernetes `Service` abstracts most of this complexity behind a stable name and IP address, paired with a selector to identify backend Pods.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app.kubernetes.io/name: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

The Service selects Pods with matching labels. Kubernetes maintains EndpointSlices to represent backend addresses and endpoint readiness. Readiness probes allow kubelet to determine whether a Pod is ready to serve; unready endpoints are normally excluded from regular Service traffic. In-cluster DNS lets clients look up the Service by the name `catalog-api` in the corresponding namespace.

A Service does not create additional replicas or fix application bugs on its own. It provides a stable access layer to the backends matched by its selector. Creating, replacing, and adjusting Pod counts belong to workload controllers or autoscalers. External traffic entering from outside the cluster may also require an Ingress, Gateway, or LoadBalancer Service.

## 7. Controllers Maintain Replica Counts via Reconciliation Loops

Kubernetes uses a declarative model. Controllers continuously compare desired state against actual state and execute needed changes. For a Deployment with three replicas, a simplified cycle proceeds as follows:

1. The operator declares a Deployment with `replicas: 3`.
2. The API server validates and persists the resource.
3. The Deployment controller creates a ReplicaSet matching the Pod template.
4. The ReplicaSet controller creates Pods until the desired count is reached.
5. The scheduler selects a node for each unscheduled Pod.
6. Kubelet on each node starts containers and monitors status.
7. Readiness probes determine whether each Pod can receive traffic.
8. If a Pod is deleted, the ReplicaSet observes that actual count is below desired and creates a replacement Pod.

```mermaid
flowchart TD
    A[Desired replicas = 3] --> B[ReplicaSet observes existing Pods]
    B --> C{Pod count matches?}
    C -->|Fewer than 3| D[Create new Pod]
    C -->|More than 3| E[Remove excess Pod]
    C -->|Exactly 3| F[Continue monitoring]
    D --> G[Scheduler and kubelet bring Pod up]
    G --> B
    E --> B
    F --> B
```

This loop lets the system self-adjust when state changes. However, controllers can only do what resources and policies permit. If no node has enough CPU or memory, Pods may stay Pending. If an image cannot be pulled, containers cannot start. If the application fails readiness, Pods may run without being placed into Service rotation.

## 8. Self-Healing and Fault Tolerance

Single-process management typically recovers by restarting the process on the same host. Replica-group orchestration adds the ability to replace a Pod and spread replicas across nodes. Both mechanisms can operate together:

- If a process inside a container exits, kubelet handles container restarts per the Pod's `restartPolicy`.
- If a Pod is deleted while the ReplicaSet still requires three replicas, the ReplicaSet creates a new Pod.
- If a node fails, Kubernetes must detect that the node is unready; after node and Pod handling steps, the workload can be recreated on another node if conditions allow.
- If a Pod fails readiness, the Service stops routing normal traffic to that endpoint while the controller continues maintaining the replica count.

Recreating a Pod does not restore in-memory state from the old process. Sessions, temporary files, and data stored only in the container's filesystem can be lost. If an application needs persistent state, use an appropriate storage mechanism or design state to be managed by an external system. Also spread replicas across different nodes or zones; placing all three Pods on one node leaves all replicas vulnerable to a single node failure.

Constraints like Pod anti-affinity and topology spread constraints help distribute replicas. Yet distribution only works if the cluster has enough nodes and truly independent failure domains. Orchestration-level self-healing does not replace backups, data replication, or application-level recovery.

## 9. Scaling Replicas and Its Limits

When load increases, operators can update `spec.replicas`. Horizontal Pod Autoscaler (HPA) can automatically adjust replica counts based on CPU, memory, or custom metrics. For HPA to compute CPU utilization as a percentage of requests, containers must declare appropriate CPU requests and the cluster must provide the required metrics.

Adding replicas only helps when the application can run across multiple instances. A stateless application usually scales horizontally easily because any Pod can handle requests without relying on another Pod's local memory. If an application stores sessions locally or writes to a local file, move that state to a shared store, database, or suitable session mechanism before scaling replicas.

HPA adjusts Pod counts; it does not conjure infinite compute capacity. If the cluster runs out of resources, new Pods may stay Pending. Cluster Autoscaler or an equivalent mechanism can provision additional nodes if installed and configured. Quota limits, zone capacity, node provisioning speed, and downstream dependency limits all constrain scaling outcomes.

Not every workload should simply scale replicas arbitrarily. A batch task with a start and end generally fits `Job` or `CronJob`. An agent that must run on every node fits `DaemonSet`. A service requiring stable identities and per-replica volumes may fit `StatefulSet`. Choosing the right workload kind matters more than just raising a replica number.

## 10. Stateful Replica Groups Need Dedicated Models

For stateless applications, Pods are generally interchangeable. For databases or stateful workloads, each replica may need a stable identity, dedicated volume, and ordered startup or shutdown. `StatefulSet` provides stable network identities and binds PersistentVolumeClaims per Pod ordinal.

StatefulSet does not solve data consistency on its own. If you have three database replicas, the application or database engine must still manage replication, primary election, quorum, log synchronization, and failover recovery. Having three Pods mount the same volume is also not inherently safe for multiple writers; access modes depend on the volume type and storage backend. Storage models and application protocols must align with the replica count.

For stateless services, a common pattern is storing session state and business data in a separate database or storage service. API replicas remain interchangeable while the data tier manages durability and consistency by design.

## 11. Rollouts: Updating a Group of Replicas

When a Deployment's Pod template changes—such as updating the image from `2.1.0` to `2.2.0`—the Deployment controller creates a new ReplicaSet. The `RollingUpdate` strategy gradually scales up new Pods and scales down old Pods according to `maxSurge` and `maxUnavailable`. Readiness probes help the Deployment determine when new Pods are ready before advancing the rollout.

With a single process on a host, updating usually means replacing the binary and restarting the service; with only one instance, downtime may occur. With a replica group, a rollout can keep a portion of old replicas serving while new replicas start up. Even so, zero-downtime rollouts are not automatic: the application needs cross-version compatibility, enough cluster capacity to run old and new Pods concurrently, accurate probes, and safe data migration procedures.

These commands help track updates:

```bash
kubectl get deployment catalog-api
kubectl get replicasets -l app.kubernetes.io/name=catalog-api
kubectl get pods -l app.kubernetes.io/name=catalog-api -o wide
kubectl rollout status deployment/catalog-api
kubectl rollout history deployment/catalog-api
```

Rolling back a Deployment restores the Pod template to a previous revision, but does not automatically undo data changes already written by the new version. Schema and data changes therefore require backward-compatibility planning or separate recovery procedures.

## 12. Practice: Observing the Differences

For a workload named `catalog-api`, these commands reveal the state of each layer:

```bash
# Desired and available state of the Deployment
kubectl get deployment catalog-api

# ReplicaSets managed by the Deployment
kubectl get rs -l app.kubernetes.io/name=catalog-api

# Pods and the nodes running them
kubectl get pods -l app.kubernetes.io/name=catalog-api -o wide

# Service and published backends
kubectl get service catalog-api
kubectl get endpointslice

# Why a Pod is unscheduled or unready
kubectl describe pod <pod-name>

# Container logs within a Pod
kubectl logs <pod-name> --all-containers=true

# Watch rollout progress
kubectl rollout status deployment/catalog-api
```

When reading the output, separate desired replicas, existing Pods, Ready Pods, and ready endpoints. For example, if a Deployment wants three replicas yet only two Pods are Ready, the third Pod may be Pending due to resource shortage, pulling an image, crashing, or failing readiness. If three Pods are Ready yet clients still cannot connect, inspect Service selectors, EndpointSlices, DNS, NetworkPolicies, and the traffic path ahead of the Service.

A helpful mental check is asking: "If a process exits, who restarts it? If the whole Pod disappears, who creates a replacement Pod? If a node disappears, where can the workload run? How do clients locate ready replicas?" Those questions lead respectively to kubelet/runtime, ReplicaSet, the scheduler and related controllers, and Service/DNS.

## 13. Key Points to Master

- A service manager like systemd manages a service unit on a host; it does not orchestrate workloads across multiple nodes.
- Kubernetes manages workloads via desired state. Deployments and ReplicaSets maintain Pod groups; the scheduler picks nodes; kubelet and the runtime run containers.
- One replica is usually one Pod, not one thread or one process. A Pod can contain multiple collaborating containers.
- A Service provides a stable access point to matching Pods; EndpointSlices reflect backend addresses and endpoint readiness.
- Cluster-level self-healing, scaling, and rollouts require adequate resources, probes, metrics, placement policies, and suitable application design.
- A replacement replica does not inherit the old Pod's in-memory state or temporary files. Stateful workloads require explicitly designed volumes and data protocols.
- StatefulSet, Job, CronJob, and DaemonSet serve different lifecycle patterns; not every workload is a Deployment with an arbitrary replica count.

By clearly separating single-process management from replica-group orchestration, learners can intervene at the right layer during incidents: restarting a process, replacing a Pod, adjusting replica counts, distributing workloads across nodes, or fixing access paths to a Service.
