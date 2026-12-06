# From Running Containers on a Single Machine to Operating Applications Across Multiple Machines

## Context: What Do Containers Solve?

Containers package an application along with the libraries and configuration needed so the application runs consistently across compatible environments. As a result, development teams can build an image once and run that image on personal machines, testing machines, or servers. Runtimes such as containerd, CRI-O, or Docker are responsible for creating and managing containers on a single machine.

When an application is still small, a single server can run multiple containers: one container for the web interface, one container for the API, one container for the database, and some containers for background tasks. Tools such as Docker Compose help declare related containers, networks, and volumes within the same application. Operators can still observe and control most of the system from a single machine.

However, containers only solve packaging and process execution. They do not decide which machine an application should run on, how to replace containers when a server fails, how to distribute traffic across multiple replicas, or how to coordinate updates for an application spanning multiple machines. When multiple machines must be operated as a unified system, the problem shifts from managing individual containers to orchestrating workloads.

In the **Overview** chapter of the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners explore how container orchestration works through desired state, scheduling, discovery, storage, and workload lifecycle management on a cluster. Common Kubernetes concepts are used as a reference model to explain rollouts, self-healing, autoscaling, access control, and troubleshooting.

## Limits of Running Containers on a Single Machine

Suppose a server runs three containers: web, API, and database. An operator can start them in order, connect them to a private network, and attach a volume for the database. This model is simple, but resources and failure points are concentrated on the same server.

| Aspect | When running on one machine | As the application grows |
| --- | --- | --- |
| Resources | Containers share the server's CPU, RAM, disk, and network | A machine may run out of resources even while other machines have spare capacity |
| Availability | The server is a major single point of failure | A machine failure can bring down the entire application |
| Deployment | Operators typically update containers directly | Multiple replicas must be updated while keeping the service available |
| Scaling | Increase machine resources or increase container count on that machine | Replicas must be distributed across multiple machines with load balancing |
| Connectivity | Container names and ports are usually configured within the machine or Compose network | Container addresses can change when workloads are recreated or moved across machines |
| Storage | Volumes are typically tied to a specific server | Data must be safely provided to workloads running on different nodes |
| Recovery | Scripts or operators restart containers and the machine | The system must detect drift, choose where to rerun, and track recovery state |

A machine's power can be increased by upgrading CPU, RAM, or storage capacity. This scaling approach is called vertical scaling. Yet physical machines have limits, and upgrades often require maintenance windows. Another approach is running multiple application replicas across multiple machines, known as horizontal scaling. This approach improves load distribution and reduces reliance on a single machine, but introduces new coordination challenges.

For instance, if there are four servers, operators must know which machine has enough resources, where to place containers, how to assign addresses so components find one another, and how to handle a machine disappearing. If updated manually per machine, versions may become inconsistent. If replicas are increased without traffic distribution mechanisms, some replicas may receive too many requests while others sit idle.

## Clusters and the Orchestrator

A cluster is a group of machines managed as a shared environment for running workloads. Each machine participating in a cluster is usually called a node. Nodes can be physical machines or virtual machines. An orchestrator provides a cluster-wide management layer: operators describe the desired workloads, while the system decides how to deploy and maintain them across nodes.

In Kubernetes, nodes are generally divided into two logical roles:

- **Control plane** receives requests, stores cluster state, schedules workloads, and drives management loops.
- **Worker nodes** provide CPU, RAM, network, and storage to run Pods. The kubelet on each node monitors the Pods assigned to that node and coordinates with the container runtime to execute them.

Key control plane components have distinct responsibilities. The API server is the gateway of Kubernetes; clients and system components send requests through this API. etcd stores cluster state data. The scheduler picks suitable nodes for unassigned Pods. The controller manager runs controllers to compare current state against desired state and apply adjustments. On worker nodes, kubelet works with the container runtime through the Container Runtime Interface (CRI). Network plugins typically implement Pod networking via CNI; storage systems can integrate via CSI.

~~~mermaid
flowchart TB
    Operator[Operator or CI/CD] --> API[API server]
    API <--> Store[(etcd: cluster state)]
    API --> Scheduler[Scheduler]
    API --> Controllers[Controllers]
    Scheduler --> API
    Controllers --> API
    API --> Kubelet[Kubelet on worker node]
    Kubelet --> Runtime[Container runtime]
    Runtime --> Pods[Pods and containers]
    Client[In-cluster client] --> Service[Service / DNS]
    Service --> Pods
~~~

The diagram illustrates the conceptual flow. A real cluster can have many worker nodes and many workload replicas. Networking and storage components are implemented via plugins or integrated services, so packet and data path details depend on cluster configuration.

The orchestrator does not make physical machines disappear. It provides a unified management interface so operators work at the workload and cluster level rather than manually logging in, picking machines, and starting individual containers.

## Desired State and the Reconciliation Mechanism

The central idea of Kubernetes is declaring the desired state. Instead of issuing imperative commands to start exact containers on exact machines, operators describe the desired outcome—for example, the web application must have three replicas, use a specific image version, and expose a service port.

Controllers continuously observe the current state and compare it with the desired state. If three Pods are desired but only two exist, the controller seeks to create an additional Pod. If a Pod is deleted or a node fails, relevant controllers coordinate so the workload is recovered according to the declared policy. This repeating cycle is called **reconciliation**.

The declarative approach offers several benefits:

- Configuration describes the desired outcome and can be stored in version control and reviewed before applying.
- The orchestrator automatically handles many changes arising during operations.
- Desired state serves as the reference point to detect and correct drift.
- Applying the same configuration across environments reduces differences caused by manual steps.

The example below declares a Deployment with three web application replicas and a Service so other components access the application using a stable name. Image names, ports, and health check paths should be replaced with values appropriate for the actual application.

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
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/team/web:v1.0.0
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
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          livenessProbe:
            httpGet:
              path: /live
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

The Deployment manages a ReplicaSet, and the ReplicaSet ensures the number of Pods matches the declared replica count. The Service selects Pods with matching labels and provides a stable access point. When a Pod is replaced, the Pod's address may change, but clients still use the Service name. This mechanism decouples how clients locate a service from the specific location of containers.

## Scheduling: Selecting Nodes to Run Workloads

When a Pod needs to be created, the scheduler evaluates nodes in the cluster and picks a node meeting the conditions. This decision can be based on available resources, CPU and memory requests, node labels, affinity or anti-affinity rules, taints and tolerations, and other constraints.

The two fields **requests** and **limits** in a manifest have different meanings. **requests** describe the resource amount the scheduler uses when evaluating whether a Pod fits on a node. **limits** set container-level resource usage caps enforced by Kubernetes and runtime mechanisms. If requests are declared too low, nodes may become overcommitted with workloads. If declared too high, Pods may remain in Pending state even when the cluster still has unrequested capacity. CPU limits can cause process throttling; exceeding memory limits can lead to the container being terminated due to OOM.

The scheduler does not create additional compute capacity on its own. If no node satisfies the conditions, the Pod may remain in Pending state. Operators need to inspect Pod events, node resources, and scheduling constraints to find the cause. The cluster can only reschedule workloads when suitable nodes remain available and policies permit it.

Replica count alone does not guarantee high availability either. If all three Pods reside on the same node, a failure of that node can still take down all three replicas. Topology spread constraints or anti-affinity can be used to distribute Pods across nodes or failure zones. Designing multiple replicas must be combined with real capacity, load balancing, and the application's own fault tolerance.

## Service Discovery and Inter-Component Communication

A Pod is a deployment unit with a relatively short lifecycle. When a Pod is recreated, its IP address can change. Therefore, applications should not rely on fixed IP addresses of individual Pods.

In Kubernetes, a Service provides a stable address and name for a group of Pods selected by a label selector. In-cluster DNS allows components to call services using names such as **web** or **web.namespace.svc.cluster.local**. EndpointSlice reflects the endpoints currently used by the Service. When a Pod is no longer ready, the corresponding endpoint can be removed from the set of traffic-receiving targets.

ClusterIP Services are commonly used for internal cluster communication. NodePort or LoadBalancer can provide external access paths depending on the environment. Ingress or Gateway API provides an HTTP/HTTPS routing layer, such as routing by hostname or path. These mechanisms solve locating and reaching services; they do not replace designing timeouts, retries, connection limits, and error handling inside the application.

## Storage: Distinguishing Stateless and Stateful Workloads

Containers are typically treated as replaceable: when a container is deleted, the system can create a new container from the image. Data written inside a container's filesystem can be lost when the container is replaced. Thus, data that needs to persist long-term must be stored in a place whose lifecycle is independent of the container.

In Kubernetes, volumes attached to Pods provide storage space for containers. PersistentVolume (PV) represents a storage resource, PersistentVolumeClaim (PVC) is a workload's storage request, and StorageClass describes dynamic provisioning. CSI enables integration with different storage systems. Volume attachment capability, access modes, and performance depend on the storage provider and cluster configuration.

Stateless applications like web frontends are generally easier to replicate because each Pod can handle requests independently. Databases, queues, and stateful systems require dedicated design for storage, identity, backup, recovery, and data consistency. StatefulSet supports stable network identities and deployment ordering for certain stateful workloads, but StatefulSet itself does not provide data replication or guarantee data safety. Operators must still configure replication, backups, and recovery procedures suitable for the data technology in use.

## Workload Lifecycle: Deployment, Self-Healing, and Graceful Termination

A workload is a declaration of a group of Pods serving a purpose. Kubernetes has several workload controller types:

- **Deployment** fits stateless applications and supports version updates via rollout strategies.
- **StatefulSet** is intended for workloads needing stable identities or specific deployment ordering.
- **DaemonSet** ensures a Pod runs on eligible nodes, commonly used for monitoring agents or networking components.
- **Job** runs tasks to completion; **CronJob** creates Jobs on a schedule.

When updating a Deployment's image or configuration, the controller creates a new ReplicaSet and replaces Pods according to the rollout strategy. With **RollingUpdate**, the system can create new Pods and gradually remove old Pods within bounds like **maxSurge** and **maxUnavailable**. The readiness probe indicates whether a container is ready to receive traffic. The liveness probe helps kubelet detect containers no longer operating properly and restart them when probes fail past configured thresholds. The startup probe is useful for applications with long startup times, preventing other probes from prematurely concluding the application has failed.

When terminating a Pod, the application can receive a stop signal and have a grace period to finish in-flight requests, close connections, or flush data. Applications should handle graceful shutdown aligned with **terminationGracePeriodSeconds**. If the process does not stop within the allowed time, the container may be forcefully terminated.

Self-healing means the orchestrator can recreate Pods or containers to bring workload counts and state closer to the desired state. It cannot fix logic bugs in the image, corrupted data, misconfigurations, or downed external dependencies. If a buggy version is declared as the desired state, the controller will continue creating Pods running that buggy version. Hence, rollouts require health checks, post-deployment observation, and a rollback procedure.

## Autoscaling and Capacity Management

As request volume fluctuates, workload replica counts may need to increase or decrease. Horizontal Pod Autoscaler (HPA) adjusts replica counts based on configured metrics, typically CPU or memory utilization relative to requests, or custom metrics. Cluster Autoscaler, in supported environments, can adjust node counts to accommodate pending Pods or underutilized nodes.

Autoscaling must be designed based on actual application behavior. If an application cannot handle additional requests because the database is already overloaded, increasing API Pods may place even heavier load on the database. If requests do not accurately reflect demand, HPA may react incorrectly. If Pod startup takes a long time, the system may not respond fast enough to sudden traffic spikes. Application layers, dependent services, and the cluster must all be monitored to choose sensible thresholds, bounds, and scaling speeds.

## Access Control and Cluster Protection

When multiple teams share a cluster, access permissions must be controlled. Kubernetes RBAC binds roles to users, groups, or ServiceAccounts to restrict permitted actions on resources. Namespaces help organize resources by team or environment, but should not be viewed as a complete security boundary without supplementary policies.

Basic principles include granting least-privilege permissions, using dedicated ServiceAccounts for workloads, managing Secrets via proper protection mechanisms, restricting network communication with NetworkPolicy where supported by the network plugin, and deploying images only from trusted sources. In manifests, a Secret's data field uses Base64 to encode values; Base64 is not a security measure. Encryption at rest must be configured, Secret read permissions controlled, and sensitive data kept out of source control.

## Observation and Troubleshooting

Orchestration provides statuses and events to help operators locate root causes, but does not eliminate the need for system observability. A troubleshooting workflow typically narrows down from broad scope to specific components:

1. Identify the namespace, workload, and the time the incident started.
2. Check Pod status, node status, and actual versus desired replica counts.
3. Read events and describe Pods to find scheduling, image pull, volume mount, or probe errors.
4. Inspect logs of the current container; if the container recently restarted, view logs from the previous run.
5. Check Service, EndpointSlice, and DNS if Pods are running but clients cannot reach them.
6. Correlate CPU, memory, traffic, latency, and error metrics of the application and dependent services.

Common Kubernetes commands include:

~~~bash
kubectl get nodes
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl logs <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl get services,endpointslices -n <namespace>
kubectl top pods -n <namespace>
~~~

For example, a Pod in **Pending** state usually warrants checking events and scheduling conditions; **ImagePullBackOff** points attention toward the image name, registry, or credentials; **CrashLoopBackOff** indicates the container is repeatedly exiting and requires checking logs, configuration, and probes; a **Running** Pod that is unreachable requires checking readiness, Service selector, EndpointSlice, DNS, and network paths. Status names are only initial signals and do not determine the root cause on their own.

## Visualizing the Transition Through an Example

A team is running an application consisting of web, API, and database using Docker Compose on a single machine. As users grow, the team needs to run multiple API replicas across three servers and update versions without stopping the entire service.

First, the team packages each component into clearly versioned images and pushes them to a registry. The team identifies which components are stateless and which hold data, while separating persistent data from container filesystems. Next, the team prepares a cluster consisting of a control plane and worker nodes, configuring networking, storage, access permissions, and observability mechanisms.

The team declares the API as a Deployment with the desired replica count, requests/limits, and appropriate probes. A Service creates a stable address for web or other clients to call the API. The scheduler selects nodes with sufficient resources; controllers maintain the Pod count; kubelet on each node instructs the runtime to run containers. When deploying a new image, the Deployment performs a rollout per the declared strategy. If a Pod is not ready, it is excluded from the traffic-receiving endpoints. When a node fails, workloads can be rescheduled onto other nodes if the cluster has sufficient capacity and constraints allow.

The database needs separate handling. The team selects a storage solution with suitable durability, sets up backups, and tests recovery. If the database is deployed inside the cluster, the team must understand volume, identity, replication, and consistency requirements before migrating data. Moving a database container from an old machine to a new Pod without a data plan can cause data loss or service downtime.

Once operating, the team monitors error rates, latency, resource utilization, restart counts, and rollout status. When load increases, HPA can scale up API replicas; if the cluster lacks nodes, node scaling mechanisms can add capacity. The team continues verifying whether the database, cache, and dependencies can handle the increased load.

## Key Takeaways for Multi-Machine Operations

- Containers package and run applications consistently; an orchestrator manages workloads across a group of nodes.
- Clusters provide shared resources, yet scheduling still depends on actual resources, constraints, and node health.
- Desired state and reconciliation help the system maintain declared replica counts and configurations.
- Services and DNS decouple service identity from changing Pod addresses.
- Stateless workloads are generally easy to replicate; persistent data requires dedicated storage, backup, and recovery design.
- Rollouts, probes, and autoscaling support continuous operations, but require proper configuration and monitoring of results.
- Orchestrator self-healing does not replace fault tolerance, data protection, and error handling inside the application.

When transitioning from one machine to a cluster, the operational focus shifts: teams no longer manage each container as an isolated unit, but instead describe workloads, policies, and states to maintain. Understanding how a cluster schedules, discovers services, provisions storage, and controls lifecycles is the foundation for deploying multi-machine applications in a controlled manner.
