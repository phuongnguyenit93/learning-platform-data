# What Application Orchestration Is and What Problems It Solves

## 1. The Concept of Application Orchestration

Application orchestration is the automation and coordination of the activities required to deploy, operate, and maintain a multi-component application across one or more computers. These activities can include placing workloads on suitable machines, maintaining the required number of running instances, recovering when components fail, connecting services, attaching storage, updating versions, and adjusting resources according to demand.

In this module, orchestration is examined primarily in the scope of container orchestration on a cluster, with Kubernetes as the reference platform. A cluster groups multiple machines (called *nodes*) to run workloads. The orchestration platform provides a declarative way to specify the desired system state and continuously coordinates components to bring the actual state closer to that state.

For example, an order-processing service needs three running API instances to serve requests, two worker instances to process background tasks, and a database with persistent data storage. When deploying across multiple nodes, operators must simultaneously address several questions: where to place each workload, how to ensure enough instances are always running, how users find the API, where the data resides, and how the system responds when a node or container fails. Orchestration provides mechanisms to manage these concerns as a unified system.

## 2. Why Containers Alone Are Not Enough

Containers package an application along with its dependencies so that the application can run consistently across environments. A container runtime can create, run, and stop containers on a single machine. However, as an application grows into multiple services and needs to run across multiple machines, managing individual containers quickly becomes difficult.

Suppose an application has multiple API instances. If one container stops, who detects it and creates a replacement? If the machine running a container loses connectivity, where should the workload be rescheduled? When traffic increases, should we increase the number of API instances or increase resources for each instance? After a version update, how do new instances gradually replace old ones while the service can still accept requests? If a container's IP address changes, how do other components find it?

These tasks require coordination across multiple layers: application state, machine resources, networking, storage, access policies, and update procedures. Orchestration solves the system-level coordination part, helping operators manage workloads by goals rather than manually operating on each machine.

| Without proper orchestration | Resulting issues |
| --- | --- |
| Operators manually choose machines to run each container | Hard to utilize resources evenly; one machine may be overloaded while another has spare capacity |
| Having to manually track the number of running containers | The number of running instances may fall below demand or differ from the intended configuration |
| A container or node fails | The service may lack running instances for a long time without detection and recovery mechanisms |
| Containers change addresses when recreated | Calling components must update addresses manually or rely on a separate service discovery mechanism |
| Updating multiple running instances at once | Risk of service disruption or difficulty rolling back to a stable version |
| Applications need data to persist across container recreations | Data may be lost if stored only in the container's ephemeral filesystem |

## 3. Core of Orchestration: Desired State and Continuous Reconciliation

A key principle of Kubernetes is **declaring the desired state**. Operators describe the outcome to be achieved—for example, the `orders-api` application must have three ready Pods, using a specific image version and requesting a certain amount of CPU and memory. The system stores that configuration as API resources.

The desired state differs from the *actual state*. The actual state reflects what is currently happening in the cluster: how many Pods have been created, which Pods are running, which Pods are not yet ready, and which nodes still have capacity to accept workloads. Controllers continuously observe both states and take actions to reduce the difference between them. This process is commonly called *reconciliation*.

For example, the configuration requires three API instances. If a Pod is deleted, the controller detects that the current count is lower than the desired count and creates a replacement Pod. If the operator changes the configuration to five instances, the controller coordinates creating additional Pods. If changed down to two instances, the system reduces the number of running instances to the new level.

```mermaid
flowchart TD
    A[Operator declares desired state] --> B[API server receives and stores resource]
    B --> C[Controller observes desired and actual state]
    C --> D{Difference to handle?}
    D -- Yes --> E[Create, update, or remove workload]
    D -- No --> C
    E --> F[Scheduler selects suitable node for unassigned Pod]
    F --> G[Kubelet on node instructs container runtime to run container]
    G --> H[Workload status is updated]
    H --> C
```

The diagram describes the general flow. In Kubernetes, the API server is the entry point for requests regarding cluster resources; controllers execute reconciliation loops; the scheduler selects nodes for unscheduled Pods; and the kubelet on each node coordinates with the container runtime to realize the Pods. Components may operate in their own loops, all working toward the declared state.

This model has two practical consequences:

- Operators describe goals and constraints; the platform determines the specific operations to achieve those goals.
- The system continues checking and adjusting after deployment. One successful resource creation does not mean the workload will always remain in the right state; reconciliation still happens when changes or failures occur.

Declaring the desired state does not mean the platform can guarantee all application requirements. For example, a controller can recreate a Pod, but cannot automatically fix a logic bug that causes the program to repeatedly exit. Orchestration provides operational mechanisms; application quality, data design, and infrastructure capacity still need to be ensured separately.

## 4. Key Problems Orchestration Solves

### 4.1. Workload Scheduling and Placement

In a cluster, a workload must be placed on a node that has sufficient resources and satisfies constraints. Kubernetes calls the process of selecting a node for a Pod *scheduling*; the component performing this is the scheduler.

The scheduler evaluates information such as requested CPU and memory, available resources, node labels, affinity/anti-affinity rules, taints and tolerations, and topology constraints if declared. After selecting a suitable node, the scheduler binds the Pod to that node. The kubelet on the node is responsible for instructing the container runtime to create and maintain the containers belonging to the Pod.

Declaring resources gives the scheduler a basis for scheduling and helps the cluster avoid placing too many workloads on a single node. However, `requests` and `limits` values must be chosen appropriately. Declaring requests that are too high may make it hard for a Pod to find a node; declaring them too low may cause placement plans not to reflect actual demand. Nor can the scheduler create additional compute capacity if the entire cluster is out of resources.

### 4.2. Maintaining Replica Counts and Self-Healing

A critical service often needs multiple running instances to increase availability and reduce reliance on a single process. In Kubernetes, a Deployment manages Pod replicas through a ReplicaSet. Operators can declare the desired replica count; the controller creates or removes Pods to bring the actual count to that level.

When a container terminates abnormally, a Pod is deleted, or a node is determined to be inactive, controllers and node-management mechanisms coordinate to handle the situation. Depending on the workload type and cluster conditions, the Pod may be recreated or replaced on another node. Note that detecting a failed node and starting a replacement takes time; this process does not necessarily happen instantaneously.

Self-healing has limits. Kubernetes can restart or recreate workloads according to configuration, but cannot automatically fix source code bugs, recurring configuration errors, dependent service outages, or corrupted data. Nor does a new Pod automatically recover data previously stored in the old Pod's ephemeral storage.

### 4.3. Service Discovery and Traffic Distribution

Pods have a dynamic lifecycle: they can be created, deleted, or replaced, and their IP addresses can change. Therefore, application components should not hardcode the IP addresses of individual Pods.

In Kubernetes, a Service provides a stable access point for a group of Pods selected by a label selector. The cluster's DNS mechanism helps workloads locate a Service by name. Traffic sent to the Service is routed to appropriate endpoints, typically Pods that qualify to receive traffic based on their readiness status.

Service decouples how services are called from the lifecycle of individual Pods. When a Pod is replaced, the endpoint list can be updated while calling applications continue using the familiar Service name. For traffic from outside the cluster, additional mechanisms such as Ingress or Gateway can be used depending on the architecture and installed components.

### 4.4. Configuration and Storage Management

Applications need configuration such as dependent service URLs, runtime parameters, or credentials. Kubernetes provides ConfigMap for non-sensitive configuration data and Secret for sensitive data. Using these resources separates configuration from application images, though Secrets still need to be protected with appropriate access control, encryption, and management processes.

For data that must persist across Pod lifecycles, applications need a persistent storage mechanism. Kubernetes models storage requests via PersistentVolumeClaim (PVC); PersistentVolume (PV) represents storage provisioned for the cluster, and StorageClass can describe how dynamic storage provisioning works. Pods can mount volumes according to configuration and use them inside containers.

Persistent storage prevents data from relying solely on a container's ephemeral filesystem. However, orchestration does not replace backup, recovery, data replication, or database consistency design. Volume attachment capability also depends on storage type, location, access modes, and infrastructure topology.

### 4.5. Version Updates and Workload Lifecycle Management

When releasing a new version, operations teams need to replace old running instances in a controlled sequence. Deployment supports rolling updates: gradually creating Pods with the new version and scaling down Pods with the old version according to the configured update strategy. Settings such as `maxSurge`, `maxUnavailable`, and readiness probes affect both speed and availability during updates.

If the new version causes issues, operators can revert the Deployment to a previous revision while rollout history remains available. Rollback only restores the stored workload configuration; it does not automatically reverse database schema changes, business data modifications, or external side effects produced by the new version. Therefore, application updates must be designed for compatibility with data and release processes.

### 4.6. Scaling on Demand

When load increases, the system may need more running instances or additional cluster capacity. Kubernetes supports scaling across two common layers:

- **Workload scaling:** increasing the replica count or using Horizontal Pod Autoscaler (HPA) to adjust the number of Pods based on configured metrics, such as CPU or custom metrics.
- **Infrastructure scaling:** adding nodes when the cluster lacks room to run workloads. This usually requires node-level autoscaling mechanisms and integration with the underlying infrastructure.

The two scaling layers are related but not identical. HPA can request more Pods, yet those Pods will remain in Pending state if the cluster lacks sufficient resources. Conversely, adding nodes does not guarantee the application can handle the load if the application itself, the database, or a dependent service has become the bottleneck. Autoscaling requires appropriate metrics, min/max bounds, and reaction times tailored to workload characteristics.

### 4.7. Access Control and Resource Limits

A single cluster can serve multiple teams or multiple applications. Access control mechanisms such as RBAC determine which users or service accounts are allowed to perform which actions on which resources. Namespaces help organize resources by management scope; ResourceQuota and LimitRange can enforce limits or defaults on resource usage.

These mechanisms support orderly cluster governance, reduce the risk of one team accidentally affecting another team's resources, and help control resource consumption. They must be designed alongside network policies, Secret management, image security, and permission-granting processes; creating a namespace by itself does not establish an absolute security boundary.

## 5. Common Kubernetes Objects in Orchestration

Kubernetes provides various resource types to describe workloads and operational requirements. Some representative objects include:

| Object | Primary role | Common use cases |
| --- | --- | --- |
| Pod | Smallest schedulable unit; contains one or more containers sharing resources such as network namespace and volumes | Running a single instance of an application |
| Deployment | Manages lifecycle and replica count of stateless workloads through ReplicaSet | APIs, web frontends, request-processing services |
| StatefulSet | Manages Pods requiring stable identities and typically attached to stable storage | Certain database systems or stateful services |
| DaemonSet | Ensures a matching Pod runs on selected nodes | Log collection, monitoring, or networking agents |
| Job / CronJob | Manages tasks that run to completion; CronJob creates Jobs on a schedule | One-off data processing or periodic tasks |
| Service | Provides a stable access point for a group of Pods | Inter-service communication within the cluster |
| ConfigMap / Secret | Provides configuration and sensitive data to workloads | Environment parameters, tokens, or connection details |
| PVC / PV / StorageClass | Describes persistent storage requests and resources | Data that needs to persist across Pod replacements |

Choosing the right workload type is crucial. Deployment fits many stateless services; StatefulSet fits when an application requires stable identity and ordering. Using StatefulSet does not automatically turn a database into a high-availability system: replication, backup, failover, and recovery design remain the responsibility of the data solution.

## 6. Example: Deploying an API with Three Running Instances

Suppose the development team wants to run `orders-api` with three replicas. Each Pod uses the image `registry.example.com/orders-api:1.4.0`, declares CPU and memory requirements, and exposes a readiness check endpoint. The Deployment describes the replica count and Pod template; the Service provides a stable access name for Pods carrying the matching label.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

The manifest above reflects several important decisions:

1. `replicas: 3` declares the desired number of Pods. The Deployment controller monitors and adjusts the actual count.
2. `resources.requests` provides information for the scheduler to schedule Pods. `limits` sets resource caps for the container according to Kubernetes and container runtime mechanisms.
3. `readinessProbe` indicates when the application is ready to receive traffic. Unready Pods will not normally be included in the Service's serving endpoints.
4. The Service selects Pods using the label `app: orders-api` and provides a stable port inside the cluster. Clients can call the Service via DNS instead of storing individual Pod IP addresses.

When a Pod is deleted, the Deployment creates a replacement Pod to reach three replicas again. The new Pod must be placed onto a suitable node by the scheduler, after which the kubelet starts the container. Once the probe reports ready, the Pod can begin receiving traffic through the Service. If the team updates the image to a new version, the Deployment performs a rollout according to the configured strategy.

This example assumes the cluster has sufficient resources and the image can be pulled. In real-world operations, a Pod may remain Pending due to insufficient resources or scheduling constraints; a container may fail to start due to incorrect image, configuration, or access permissions; and readiness probes may fail because the application is not yet ready. Therefore, orchestration must go hand in hand with status observation and troubleshooting.

## 7. Which Components Participate in Orchestration?

At the architectural level, Kubernetes divides responsibilities between the control plane and worker nodes.

| Area | Typical component | High-level responsibility |
| --- | --- | --- |
| Control plane | API server | Provides the API for users and system components to interact with cluster resources |
| Control plane | etcd | Stores cluster state data |
| Control plane | Scheduler | Selects a node for Pods not yet assigned to a node |
| Control plane | Controller manager | Runs controllers to reconcile resource states |
| Worker node | Kubelet | Monitors Pods assigned to the node and coordinates creating and maintaining containers |
| Worker node | Container runtime | Pulls images and runs containers as requested by kubelet |
| Worker node / cluster | Networking components | Provides Pod, Service, and network traffic connectivity according to the cluster's network model |

The control plane coordinates cluster-level decisions; worker nodes provide the execution environment for workloads. Networking and storage components may be implemented by plugins or external systems, depending on how the cluster is built. As a result, two Kubernetes clusters with the same workload declarations can still exhibit different operational characteristics if their networking, storage, versions, or underlying infrastructure differ.

## 8. Which Layers Does Orchestration Not Replace?

Orchestration is one part of the software delivery and operations chain. To define its scope accurately, it helps to distinguish it from adjacent activities:

- **Containerization** packages applications into images and defines how containers run. Orchestration manages multiple workloads and their operational conditions across a cluster.
- **CI/CD** automates building, testing, and releasing software. Pipelines can update Kubernetes resources, while Kubernetes is responsible for realizing the declared workload state.
- **Service mesh** adds service-communication capabilities such as traffic management, encrypted connections, or service-layer telemetry. It can integrate with cluster orchestration, but does not replace the scheduler or controllers.
- **Monitoring and observability** collect metrics, logs, traces, and events so humans understand system health. Kubernetes provides statuses and events, but a complete observability solution typically requires additional tools and processes.
- **Application and data design** determine fault tolerance, consistency, and business recovery. Orchestration can restart workloads, but cannot automatically ensure business logic or data remain correct.

Orchestration also does not create infinite resources, does not guarantee every rollout is disruption-free, and does not automatically resolve every incident. Outcomes depend on cluster capacity, workload configuration, application design, networking and storage policies, as well as the operations team's visibility.

## 9. When Is Orchestration Needed?

Orchestration is especially useful when an application has multiple components, needs to run across multiple machines, requires scaling the number of instances, demands automatic recovery, or must be deployed frequently with a consistent process. It is also valuable when multiple teams share infrastructure and need access control, quotas, and operational standards.

For a small application running on a single machine that rarely changes and has no high-availability requirements, a simpler deployment approach may serve better. Kubernetes brings many capabilities while also introducing overhead in cluster administration, security, upgrades, monitoring, and training. The decision to use orchestration should be based on actual complexity, availability requirements, rate of change, and the organization's operational capacity.

When evaluating a problem, you can start with these questions:

1. How many components does the application have, and how many running instances are needed?
2. What resources, placement locations, or hardware constraints do the workloads require?
3. What needs to happen when a container, Pod, or node fails?
4. How do services discover and call one another when workload addresses change?
5. Which data must persist across workload replacements, and how is it backed up?
6. What conditions must version updates, scaling up, and scaling down follow?
7. Who is permitted to modify resources, and how will the operations team detect incidents?

These questions help translate operational requirements into desired state, resource constraints, and policies that can be declared in an orchestration platform.

## 10. Key Takeaways

Orchestration coordinates workload lifecycles across multi-node infrastructure. In Kubernetes, operators declare the desired state; controllers continuously reconcile actual state; the scheduler selects nodes for Pods; and kubelet along with the container runtime execute workloads. Objects such as Deployment, Service, PVC, HPA, and RBAC address different parts of deployment, connectivity, storage, scaling, and governance.

The core value of orchestration lies in turning operational goals into configuration that can be managed and maintained across changes. For a system to operate reliably, orchestration configuration must be paired with proper application design, sufficient resources, protected data, and clear observation and troubleshooting practices.
