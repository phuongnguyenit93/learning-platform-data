# Roles of the API, State Store, Scheduler, and Controllers

## Why Does a Cluster Need a Control Plane?

When running containers on a single machine, an operator can directly call the container runtime to create, stop, or inspect containers. When applications run across multiple machines, an additional orchestration mechanism is needed to accept unified requests, store cluster configuration, select suitable machines for workloads, and continuously handle emerging changes.

In Kubernetes, these functions belong to the **control plane**. Four components play central roles:

- **kube-apiserver** exposes the API for users and system components to submit requests, read, and update cluster objects.
- **etcd** durably stores cluster state data.
- **kube-scheduler** selects suitable nodes for unassigned Pods.
- **kube-controller-manager** runs multiple controllers to drive actual state closer to desired state.

These components coordinate through the Kubernetes API. The API server is the shared communication point; the scheduler and controllers read, watch, or update objects through the API server. They do not exchange state by writing directly to etcd on their own. On worker nodes, the kubelet receives Pod assignments for its node and coordinates with the container runtime to run containers.

## High-Level Control Flow

Operators typically describe workloads using YAML manifests or tools such as **kubectl**. Requests are sent to the API server. After authentication, authorization, admission steps, and validation, the API server persists changes into etcd. Interested components watch the API to detect new or modified objects. Controllers process changes within their scope; the scheduler selects nodes for waiting Pods. The kubelet on the chosen node then executes the Pod.

~~~mermaid
flowchart TB
    User[Operator / kubectl / CI-CD] -->|API Request| API[kube-apiserver]
    API <-->|Read and write state| ETCD[(etcd)]
    API -->|Watch / List| CTRL[kube-controller-manager<br/>controllers]
    API -->|Watch unassigned Pods| SCHED[kube-scheduler]
    CTRL -->|Create or update objects| API
    SCHED -->|Bind Pod to node via API| API
    API -->|Assigned Pod| KUBELET[kubelet on worker node]
    KUBELET --> RUNTIME[Container runtime]
    RUNTIME --> POD[Containers in Pod]
    KUBELET -->|Update node / Pod status| API
~~~

The flow above is a conceptual model. A cluster may have multiple API servers, multiple worker nodes, and many Pods. Control plane components may be deployed on the same machine or across multiple machines to improve availability. The key point is that cluster state and management operations all pass through the Kubernetes API.

## API Server: Gateway and Change Control

**kube-apiserver** exposes the RESTful interface of Kubernetes. **kubectl**, CI/CD systems, dashboards, the scheduler, controllers, and other components send requests to the API server to create, read, update, or delete objects such as Pods, Deployments, Services, Nodes, and ConfigMaps.

The API server handles several tasks while processing a request:

1. **Authentication:** identifies the user or component sending the request.
2. **Authorization:** checks whether that identity has permission to perform the requested action on the resource. RBAC is a common authorization mechanism.
3. **Admission control:** applies policies that can mutate or reject objects before persistence, such as enforcing labels, limits, or security rules.
4. **Validation and API handling:** verifies object structure, data types, and constraints according to the API version.
5. **Reading or persisting state:** retrieves required data or writes changes to the durable state store.

The API server also provides the **watch** mechanism. Clients can watch a resource type and receive notifications when objects are added, modified, or deleted. This prevents controllers and the scheduler from having to manually poll the entire cluster repeatedly. Clients typically combine **list** to retrieve initial state with **watch** to track subsequent changes; if the connection drops, the client can resynchronize.

The API server does not decide where every Pod will run. It accepts and stores requests, then provides the interface for specialized components to perform their work. For example, upon receiving a Deployment, the API server can store the object even before corresponding Pods are created or running.

Because it is the shared gateway, the API server must be protected with TLS, authentication, and appropriate authorization. In clusters requiring high availability, multiple API server replicas can run behind a load balancer. When one replica fails, the remaining replicas continue serving requests as long as dependencies, especially etcd, remain healthy.

## etcd: The Cluster's Persistent State Store

**etcd** is the distributed key-value store used by Kubernetes to persist cluster state. This data includes the objects and configuration managed by the API server, such as workload specs, metadata, resource status, and orchestration data that must survive control plane restarts.

You can think of etcd as holding the durable answer to the question: "Which objects and configurations has the cluster recorded?" The API server provides a structured interface for reading and modifying that data. Users and standard controllers do not interact directly with etcd.

etcd uses the Raft consensus algorithm so members agree on accepted changes. An etcd cluster requires **quorum** (a majority of active members) to continue accepting writes. For example, a three-member cluster needs at least two participating members; a five-member cluster needs at least three. If quorum is lost, the cluster may be unable to write new state even while some etcd machines are still running.

Key considerations when operating etcd:

- Run etcd on infrastructure with stable disk and network latency, since state writes depend on consensus and durable persistence.
- Monitor disk capacity, write latency, member health, and quorum-related alerts.
- Take periodic snapshots and store copies in a location aligned with the disaster recovery plan.
- Test the snapshot restore procedure; having a backup without ever testing recovery is not enough to prove recoverability.
- Restrict direct access and protect etcd data using authentication, TLS, and encryption suited to the environment.

etcd is not a business database for applications. Do not store orders, user profiles, or application transaction data in etcd. It serves Kubernetes state and configuration. Business data requires storage systems designed for applications.

## kube-scheduler: Choosing Suitable Nodes for Pods

When a Pod is created without a target node, it sits in the scheduling queue. **kube-scheduler** watches unassigned Pods, evaluates nodes capable of running the Pod, and chooses a suitable node.

The scheduling process can be understood in three stages:

1. **Pick up a Pod to schedule:** the scheduler identifies a Pod with no assigned node field.
2. **Filter nodes:** eliminates nodes that do not meet requirements, such as insufficient CPU or memory per requests, or failing node selector, affinity, taint/toleration, or other constraints.
3. **Score and select a node:** evaluates the remaining nodes against enabled scheduling criteria and plugins, then chooses a node with a suitable score. The scheduler sends a bind request to assign the Pod to the selected node via the API server.

The **resources.requests** fields play a key role in this decision. Requests specify the amount of resources required so the scheduler can calculate whether the Pod fits on a node. **limits** set resource usage caps for containers; they do not replace requests in calculating allocatable capacity during scheduling.

Beyond compute resources, the scheduler may evaluate:

- **nodeSelector** and node affinity to restrict or prefer groups of nodes with matching labels.
- Pod affinity and anti-affinity to co-locate or separate Pods according to rules.
- Taints on nodes and tolerations on Pods to control which workloads are permitted on a node.
- Topology spread constraints to distribute replicas across failure domains such as nodes or zones.
- Volume constraints and scheduling plugins configured in the cluster.

The scheduler only decides **which node a Pod will be bound to**. It does not directly call the container runtime to start containers. After the Pod is bound to a node, the kubelet on that node observes the Pod info via the API server, prepares required resources, and asks the container runtime to run the containers.

If no node satisfies the conditions, the Pod remains in the **Pending** state. This is not necessarily a scheduler failure: causes can include insufficient cluster capacity, nonexistent node requirements, unmatched taints without tolerations, or volumes that cannot yet attach. Operators should inspect events and the Pod description to identify the specific reason.

## kube-controller-manager: Maintaining the Desired State

A controller is a control loop dedicated to a specific resource type or group of behaviors. A controller observes the current state, compares it against the desired state stored via the API, and takes action to reduce the difference between the two. This repeated process is called **reconciliation**.

**kube-controller-manager** is the process that runs many built-in Kubernetes controllers. Each controller has a distinct responsibility; no single controller manages everything. For example:

- **Deployment controller** watches Deployments and manages corresponding ReplicaSets when configuration or replica counts change.
- **ReplicaSet controller** creates or deletes Pods so the Pod count matches the desired number of replicas.
- **Node controller** monitors node health and updates node information when a node stops responding according to configured conditions.
- **Job controller** watches Jobs and associated Pods to determine whether work has completed or must continue.
- Other controllers manage endpoints, namespaces, service accounts, or other built-in resources.

Controllers generally use the API to track resources via **list** and **watch**, then record results by updating objects or creating related objects. Controllers are designed to be idempotent and repeatable: if a pass is interrupted, the next loop reads the current state and continues adjusting. Because changes happen asynchronously, desired state and actual state may differ briefly.

Controllers do not guarantee every request will succeed. If capacity is lacking, an image does not exist, configuration is invalid, or nodes are unavailable, controllers may keep retrying reconciliation while the workload still fails to reach the desired state. Events, conditions, and logs help operators see what the system is waiting on or blocked by.

### Distinguishing a Controller from Controller Manager

- A **Controller** is the control logic for a specific responsibility, such as maintaining the Pod count of a ReplicaSet.
- **Controller manager** is the process that packages and runs multiple built-in controllers in the control plane.

Some controllers may be deployed independently outside **kube-controller-manager**, such as vendor-provided or application-specific controllers. Wherever they run, Kubernetes controllers typically interact with the API server to watch and update objects.

## Four Components Coordinating When Creating a Deployment

Suppose an operator wants to run three replicas of the **catalog** application. The manifest describes a Deployment with **replicas: 3** and a specific image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

When the operator runs **kubectl apply -f catalog.yaml**, the main steps occur as follows:

1. **kubectl** sends a request to create or update the Deployment to the API server.
2. The API server authenticates the sender, checks authorization, applies admission, and validates the object. If valid, the API server persists the change to etcd and returns a response to the client.
3. The Deployment controller observes the new Deployment through the API. It creates a ReplicaSet matching the declared template and replica count.
4. The ReplicaSet controller observes that the ReplicaSet requires three Pods and creates the missing Pods through the API server.
5. The scheduler detects three unassigned Pods. It filters and scores nodes and binds each Pod to an appropriate node through the API.
6. The kubelet on the selected nodes receives the Pod configuration and works with the container runtime to pull the image and run the containers.
7. The kubelet reports Pod and node status via the API server. Controllers continue watching status to determine whether the Deployment has met its desired conditions.

This flow shows that no single component completes the entire process alone. The API server accepts requests and coordinates communication; etcd persists state; controllers create and maintain workload objects; the scheduler selects execution locations; and the kubelet executes on nodes.

## What Happens When a Component Fails?

Impact depends on which component fails and how redundantly the cluster is deployed. Common symptoms include:

| Failing Component | Common Impact | Where to Check |
| --- | --- | --- |
| API server unavailable | Clients and control plane components cannot easily read or update state; management operations may fail | Check health endpoints, API server logs, load balancer, certificates, and connectivity to etcd |
| etcd loses quorum or is unreachable | API server cannot reliably read/write required state; cluster changes are not durably persisted | Check etcd members, quorum, disk, network latency, and logs |
| Scheduler stopped | Newly created unassigned Pods may stay in **Pending**; running Pods typically continue running | Check scheduler status, leader election, Pod events, and scheduling constraints |
| Controller manager stopped | Many reconciliation loops pause; existing workloads may continue running, but state drift is not corrected | Check process health, controller logs, and leader election status |
| Kubelet or node failure | Pods on that node may no longer be managed or report status; workloads must be evaluated and rescheduled if conditions allow | Check node conditions, kubelet, runtime, network, and events |

Running workloads generally do not stop immediately simply because the scheduler or controller manager encounters an issue. However, the cluster may be unable to create new Pods, replace lost Pods, or update state. If the API server or etcd stops working, control operations and state recording are affected much more broadly.

In production environments, the control plane should be designed for fault tolerance: multiple API servers, etcd with enough members to maintain quorum, monitoring of control loops, and tested recovery procedures. Control plane redundancy does not replace etcd backups and data recovery testing.

## Observing Control Plane Activity

When investigating orchestration issues, start with object status and events before digging into component logs. The following commands are often useful:

~~~bash
# Inspect nodes and Pods
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Check why a Pod has not been scheduled or started
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Check workload status and replicas
kubectl get deployments,replicasets -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>

# Check control plane components if exposed as Pods
kubectl get pods -n kube-system
~~~

How to interpret common signals:

- A **Pending** Pod with events such as **FailedScheduling** typically points to resources or constraints that the scheduler cannot satisfy.
- A Deployment missing replicas while its ReplicaSet lacks Pods may relate to Pod creation or cluster conditions.
- A Pod bound to a node but not running requires checking the kubelet, container runtime, image, volumes, and container configuration.
- Inability to create or update objects via **kubectl** requires checking API server connectivity, authentication, authorization, and etcd health.

In self-managed clusters, logs and metrics from the API server, etcd, scheduler, and controller manager provide additional evidence. In provider-managed clusters, parts of the control plane may not be directly visible; operators must use dashboards, logs, and metrics exposed by the provider.

## Design and Operational Principles

The four components have clear boundaries of responsibility yet depend on one another. The API server is the shared management interface; etcd holds durable state; the scheduler decides Pod placement; and controllers maintain objects toward the desired state. Understanding these boundaries accelerates fault isolation.

When designing and operating a cluster, keep in mind:

- Use the API server as the management interface and enforce least-privilege access control.
- Protect etcd, monitor quorum, and test snapshot/restore periodically.
- Declare appropriate requests, affinity, taints, and topology spread constraints so the scheduler has enough information to choose nodes.
- Monitor workload status and events to know whether controllers are converging or blocked by specific conditions.
- Deploy a redundant control plane and test failover, upgrade, and recovery procedures.
- Do not treat API server acceptance of an object as proof that an application is ready to serve; track Pod creation, readiness, and service health.

When a deployment request passes through the API server, is persisted in etcd, processed by controllers, assigned to a node by the scheduler, and executed by the kubelet, the cluster has translated a declarative specification into a running workload. This is the architectural foundation that allows Kubernetes to manage applications across multiple machines consistently and observably.
