# Cluster, Control Plane, Nodes, and the Kubernetes API

## 1. The Big Picture

Kubernetes is a container orchestration system. Users declare the desired state, and Kubernetes stores that state, observes the actual state, and continuously reconciles to bring the two states closer together.

A cluster consists of two role groups:

1. **Control plane** receives requests, stores state, and drives changes.
2. **Nodes** provide CPU, memory, networking, and a container runtime to run Pods.

This boundary is a logical boundary. A small cluster can use a single machine for both the control plane and workloads; production environments usually separate them to reduce resource contention and limit cascading impact when a workload fails.

~~~text
                         Kubernetes cluster
       +--------------------------------------------------+
       |                  Control plane                   |
       | API server | scheduler | controllers | datastore |
       +-------------------------+------------------------+
                                 |
                         Kubernetes API
                                 |
       +-------------------------+------------------------+
       |                         Nodes                    |
       | kubelet + runtime + network + Pods               |
       | kubelet + runtime + network + Pods               |
       +--------------------------------------------------+
~~~

A `kubectl apply` command can succeed before the container actually runs. The API server accepting the object, controllers creating child resources, the scheduler selecting a node, the kubelet starting the container, and the readiness probe confirming serving readiness are separate steps.

Understanding this chain is foundational for integrating Spring applications with `DiscoveryClient`, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, and Configuration Watcher. Each integration may use the Kubernetes API, but calling the Kubernetes API is a different requirement from calling an HTTP Service in the cluster.

## 2. Cluster, Control Plane, and Nodes

### 2.1. Cluster

A cluster is a set of machines managed by Kubernetes as a unified environment. The cluster provides the API, scheduling mechanisms, Pod networking, DNS, and resources for running workloads.

A cluster is not a single server. Pods can be scheduled across multiple nodes, while their state is controlled from the control plane. When a Pod fails, Kubernetes can create a replacement Pod on another node if constraints and resources allow.

### 2.2. Control Plane

The control plane maintains the state of the cluster. The main components typically have the following roles:

| Component | Role |
| --- | --- |
| kube-apiserver | HTTP gateway of the Kubernetes API; handles authentication, authorization, admission, and serving resources |
| Control plane datastore | Stores resource state and information needed for cluster control |
| kube-scheduler | Selects a node for Pods that have not been assigned a node |
| Controller manager | Runs reconciliation loops to drive the actual state toward the desired state |

Component names and packaging may differ across distributions, but the responsibility model remains similar.

### 2.3. Nodes

A node is a machine that can run Pods. Key components include:

- **Kubelet** receives Pods assigned to the node, asks the runtime to create containers, runs probes, and updates status.
- **Container runtime** pulls images, creates sandboxes, and starts and stops containers.
- **Networking components** provide Pod connectivity, Service routing, and DNS according to the cluster's implementation.

The kubelet is not the scheduler. It does not decide which Pod belongs to which node. Nor does the kubelet turn a running container into a Service; a Service is an API resource, and the Service data path is provided by the cluster's networking components.

Spring applications should rely on stable contracts such as Service DNS names, Service ports, and readiness state. Applications should not depend on how a specific distribution implements its proxy or dataplane.

## 3. Role of the Control Plane

### 3.1. kube-apiserver

`kube-apiserver` exposes the Kubernetes API over HTTP. `kubectl`, the scheduler, controllers, and authorized applications all communicate with the cluster through the API server.

A request typically passes through these layers:

1. Authentication of identity, such as certificates or tokens.
2. Authorization via RBAC and configured authorizers.
3. Admission to validate, default, or mutate objects.
4. Reading or writing state via the control plane datastore.
5. Returning the result or keeping a watch open so clients receive changes.

A Spring application being able to reach the API server does not mean it is allowed to read every resource. A ServiceAccount has its own identity and permissions. Permission to `get` a ConfigMap in one namespace is different from permission to `list` all Secrets across the entire cluster.

### 3.2. Datastore

In a standard Kubernetes cluster, etcd typically stores resource state behind the API server. Applications should not access this datastore directly. Every operation should go through the API server so that authentication, authorization, and policies are enforced.

The API server storing a Deployment does not mean the container is already running. The Deployment controller and ReplicaSet controller turn that declaration into Pods; the scheduler assigns Pods to nodes; and the kubelet and runtime start the containers.

### 3.3. Scheduler

The scheduler watches unassigned Pods and finds suitable nodes based on:

- requested CPU and memory;
- node taints and Pod tolerations;
- `nodeSelector` or node affinity;
- topology spread and anti-affinity;
- other resource constraints or policies.

The scheduler only makes the node assignment decision. It does not directly pull images or run processes inside containers. The decision is written via the API, and then the kubelet on the corresponding node picks up the Pod.

### 3.4. Controllers

Controllers observe resources and perform reconciliation. For example:

- The Deployment controller manages ReplicaSets.
- The ReplicaSet controller maintains the desired number of Pods.
- The Node controller reacts when a node loses contact.
- The Job controller tracks completed runs.

A controller is not a one-off script that runs once after apply. If a Pod is deleted while the Deployment still requires two replicas, the controller observes that the actual state is missing a Pod and requests a replacement Pod to be created.

## 4. Pods and Workload Lifecycle

A Pod is the smallest unit that Kubernetes schedules. A Pod can contain one or more containers that share a network namespace and can share volumes. The common pattern for Spring applications is one application container per Pod.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: shop
  labels:
    app: catalog
spec:
  containers:
    - name: catalog
      image: registry.example.com/catalog:1.0.0
      ports:
        - name: http
          containerPort: 8080
~~~

In real deployments, a Deployment is typically used to create Pods, scale replicas, and perform rolling updates. A Pod has its own IP, but that IP can change when the Pod is replaced. Clients should not store Pod IPs as long-lived addresses; a Service provides a more stable name and access point.

With the following Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 2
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
          image: registry.example.com/catalog:1.0.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
~~~

The main flow is:

1. The client sends the Deployment to the API server.
2. The API server authenticates, authorizes, runs admission if applicable, and stores the object.
3. The Deployment controller creates or updates the ReplicaSet.
4. The ReplicaSet controller creates two Pods according to the template.
5. The scheduler selects nodes for the unassigned Pods.
6. The kubelet instructs the runtime to pull the image and start the container.
7. The kubelet runs the readiness probe and updates status.
8. When the Pod becomes ready, the Service's EndpointSlice can include the Pod as a backend.

A successful `kubectl apply` usually only confirms that the API server accepted the object. It does not guarantee that the HTTP endpoint is ready.

## 5. Kubernetes API and Resources

### 5.1. Resource Structure

An API object typically has `apiVersion`, `kind`, `metadata`, and its specific specification. Deployment belongs to the `apps` group; Service and ConfigMap belong to the core API.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: shop
data:
  catalog.timeout-ms: "800"
~~~

`metadata.name` identifies the name within a namespace. `metadata.namespace` applies only to namespaced resources. Node is an example of a cluster-scoped resource and does not belong to a namespace.

### 5.2. Spec and Status

`spec` expresses the desired state. `status` reflects current observations. A Deployment may request two replicas in `spec` while `status` temporarily reports only one Available replica.

When diagnosing issues, inspect both sides. A selector that does not match the Pod template labels causes the controller to manage the wrong set of Pods. A valid `spec` whose `status` has not converged may point to the scheduler, image, runtime, probe, networking, or the application itself.

### 5.3. Get, List, and Watch

Clients can:

- `get` a single object;
- `list` a set of objects;
- `watch` change events.

Watch allows controllers and integration components to react to changes without repeatedly reloading the entire list. However, a watch can close due to connection drops, resource version expiration, or API errors. Components must reconnect and handle state consistently.

When Spring Cloud Kubernetes uses the API for discovery, ConfigMap, Secret, or Configuration Watcher, each operation is a request with an identity and permissions. Having permission to `get` one ConfigMap does not automatically grant permission to `watch` all ConfigMaps in the namespace.

## 6. Kubernetes API vs. the Service Call Path

These two paths must be distinguished:

| Need | Primary path | Components or permissions |
| --- | --- | --- |
| `checkout` calls HTTP to `orders` | Internal DNS → ClusterIP → Pod endpoint | Service, readiness, networking, and business API |
| Read list of Services or Pods | Application → Kubernetes API | Authentication and RBAC |
| Read configuration via API | Application → Kubernetes API | `get`, `list`, or `watch` on ConfigMap/Secret |
| Track resource changes | Application → Kubernetes API via watch | `watch`, reconnect, and resource version handling |
| Call API for diagnostics | `kubectl` → Kubernetes API | Operator permissions |

If `checkout` only calls `http://orders:8080`, it does not need to list Pods to find IPs. Service and DNS already handle addressing. Only if the application needs to select instances by metadata or inspect individual endpoints should you evaluate `DiscoveryClient` and appropriate API permissions.

This distinction directly affects security. Do not grant `list` and `watch` on Pods to every application just because it runs in Kubernetes. Start by asking: does the application actually call the Kubernetes API, which resources does it need, and which verbs does it need?

## 7. Service, DNS, and Pod State

A Service provides a stable access point for a set of Pods. Its selector matches Pods by labels; EndpointSlice represents the discovered endpoints. Readiness probes affect whether a Pod is considered a ready backend.

~~~text
checkout Pod
    |
    | http://orders.shop:8080
    v
Cluster DNS Service
    |
    v
orders ClusterIP
    |
    v
EndpointSlice of Service orders
    |
    +--> orders Pod A (Ready)
    +--> orders Pod B (Ready)
    +--> orders Pod C (NotReady)
~~~

The Kubernetes API provides information about Services, Pods, and EndpointSlices; DNS and the dataplane handle the runtime call path. An HTTP client does not need to read the API for every request.

Common errors that are often conflated:

- Name resolution failure: check Service name, namespace, DNS policy, and path to DNS.
- DNS resolves but times out: check NetworkPolicy, endpoints, routes, and backend.
- Connection refused: check Service port, `targetPort`, and whether the application is listening.
- HTTP 503: inspect logs, endpoints, and whether the target API has any ready backends.
- Pod `Running` but not `Ready`: the container is running, but it does not yet meet serving conditions.

`Running` is a Pod or container lifecycle state. `Ready` is a signal for serving traffic based on probes and workload conditions. Do not infer one state from the other.

## 8. ServiceAccount and RBAC

### 8.1. Pod Identity

A Pod can run with a `ServiceAccount`. Tokens or identity credentials are provided according to cluster configuration; Kubernetes clients inside the application can use this identity to call the API.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: shop
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  template:
    spec:
      serviceAccountName: catalog-reader
      containers:
        - name: catalog
          image: registry.example.com/catalog:1.0.0
~~~

A `ServiceAccount` is an identity; it does not grant permissions on its own. Permissions are created via a `Role` or `ClusterRole` and bound to the identity via a `RoleBinding` or `ClusterRoleBinding`.

### 8.2. Namespace-Scoped Role

If the application only reads ConfigMaps in the `shop` namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: shop
roleRef:
  kind: Role
  name: catalog-config-reader
  apiGroup: rbac.authorization.k8s.io
~~~

`apiGroups: [""]` is the core API group, where ConfigMap and Secret live. Permission to read Secrets should be tightly restricted because it can expose sensitive data.

Do not add `create`, `update`, `patch`, or `delete` if the component only needs to read. Do not use a `ClusterRoleBinding` when the proper scope is a single namespace.

### 8.3. Permissions for Discovery and Watchers

A Kubernetes-based `DiscoveryClient` may need to read Services and EndpointSlices or equivalent resources, depending on the implementation. A component reading ConfigMaps needs permissions on ConfigMaps. Configuration Watcher needs `watch` permissions on the resources it monitors. Actual permissions must match how the library and dependency version access the API.

| Question | Example |
| --- | --- |
| Which resource type is read? | ConfigMap in namespace `shop` |
| Reading one object or a list? | `get` a specific name or `list`/`watch` within scope |
| What is the scope? | Single namespace or entire cluster |
| Why is the permission needed? | Load configuration, discovery, or watch changes |
| What if the API is temporarily unreachable? | Use already loaded values, bounded retry, or fail startup |

RBAC controls calls to the Kubernetes API. It does not automatically open network ports to a Service and does not replace business API authentication between two applications.

## 9. Spring Cloud Kubernetes Integration Example

Suppose the `catalog` application needs to read a ConfigMap containing a timeout duration and react when configuration changes. The design should separate:

1. Kubernetes configuration: `ConfigMap`, `ServiceAccount`, `Role`, and `RoleBinding`.
2. Spring Cloud Kubernetes configuration: enabling the right integration and specifying the namespace.
3. Application policy: which beans are refreshed, how in-flight requests are handled, and whether invalid configuration is rolled back or stops the application.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: shop
data:
  catalog.timeout-ms: "800"
  catalog.feature-recommendation: "true"
~~~

An application can receive data via environment variables or mounted volumes without calling the Kubernetes API itself. If an API-based integration is used to read and watch ConfigMaps, the ServiceAccount must have matching permissions. The two models differ in when updates arrive and how the application reloads them.

Conceptual configuration example:

~~~yaml
spring:
  application:
    name: catalog
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        name: catalog-settings
~~~

This is a conceptual example. Property names, starters, and reload mechanisms must match your project's Spring Cloud Kubernetes version. When you only need to call a Service via DNS, there is no need to enable discovery just to resolve the `orders` name.

If `DiscoveryClient` is needed, determine what Services, endpoints, or metadata the application requires. If Spring Cloud LoadBalancer is needed, determine the instance source and whether client-side selection controls the final backend. If Configuration Watcher is needed, design reconnection, validation, and behavior when new configuration is invalid.

## 10. Lifecycle of a Change from API to Application

When increasing replicas from two to three:

~~~text
Change Deployment spec
        |
        v
API server stores new state
        |
        v
Deployment and ReplicaSet controller reconciliation
        |
        v
New Pod created and scheduler assigns Node
        |
        v
kubelet and runtime start container
        |
        v
readiness probe passes
        |
        v
EndpointSlice and Service can accept backend
        |
        v
Client observes changed serving capacity
~~~

Each step introduces latency and can fail. Configuration Watcher follows a similar chain: a resource is edited, the watch receives the event, the component processes the data, and the application applies the configuration. The API having saved the new value does not mean every in-flight request is already using it.

When rolling out new configuration, you need to know:

- which configuration version is currently active;
- which components receive the change;
- where invalid values are rejected;
- whether application of the change is atomic across requests;
- how to observe and recover when an update fails.

## 11. Layer-by-Layer Diagnostics

| Symptom | Layer to inspect first | Question |
| --- | --- | --- |
| Pod fails to be created | API, admission, controller | Is the manifest valid and did the controller create the Pod? |
| Pod stuck in `Pending` | Scheduler and resources | Is there a matching Node with sufficient resources? |
| `ImagePullBackOff` | Runtime and registry | Are the image, credentials, and network path to the registry correct? |
| `CrashLoopBackOff` | Application and configuration | Why did the process exit, and are Secrets and environment variables correct? |
| `Running` but `NotReady` | Probes and application | Does the readiness endpoint reflect actual serving readiness? |
| Cannot call Service | DNS, Service, endpoint, network | Do the name, port, selector, EndpointSlice, and policies match? |
| Discovery or config not working | API client, RBAC, namespace | Does the ServiceAccount have the right permissions? |
| Watch stops updating | API connection and reconnect | Are there connection errors or resource version issues? |

Operator permissions for diagnostics must not be confused with runtime permissions granted to the application. Broadening RBAC permissions will not fix a broken selector, DNS issue, Service port mismatch, or readiness failure.

## 12. Choosing the Right Spring Cloud Kubernetes Features

| Feature | Decision question | Impact |
| --- | --- | --- |
| Service and DNS | Only need to call an internal API by a stable name? | No need to call the Kubernetes API to find Pods |
| `DiscoveryClient` | Need a list of Services or instances by metadata? | Requires API access and handling list changes |
| `ConfigMap` | Need to pass configuration into Pods? | Can use env vars, volumes, or API integration |
| `Secret` | Need to distribute sensitive data? | Restrict RBAC, protect logs, and secure transport |
| Spring Cloud LoadBalancer | Need client-side instance selection? | Requires instance source and selection policy |
| Configuration Watcher | Need to react when resources change at runtime? | Requires watch, reconnect, and application rules |

The principle of least privilege is to grant only the necessary verbs, resources, namespaces, and timing. An application that only calls a Service does not automatically need Pod read permissions. An application that reads ConfigMaps does not automatically need Secret read permissions. A namespace-scoped watcher does not automatically need cluster-wide permissions.

## 13. Thought Exercise

Consider a Spring `checkout` application with these requirements:

- call the `orders` API in the same namespace;
- receive feature flags from a `ConfigMap`;
- no need to select a specific Pod;
- when the `ConfigMap` changes, apply it after a verification cycle or controlled rollout.

Analysis:

1. The call path from `checkout` to `orders` can use a Service and DNS; there is no reason yet to use `DiscoveryClient`.
2. Feature flags can be delivered to the Pod via a `ConfigMap`. If reading and watching via the Kubernetes API is needed, a `ServiceAccount` along with a `Role` or `RoleBinding` must be added.
3. When configuration changes, choose between env vars, volumes, API integration, or rollout. Environment variables of an already running process do not update automatically.
4. The readiness of `orders` affects its ability to accept requests; it does not validate `checkout`'s configuration.
5. On errors, separate the HTTP call path from the Kubernetes API call path to identify the failing layer and required permissions.

## 14. Conclusion

A cluster is an orchestration environment. The control plane stores and drives state via the Kubernetes API; nodes run kubelet, the container runtime, and networking components to turn that state into active Pods. The scheduler selects Nodes, controllers maintain workloads, and the kubelet executes assigned Pods.

The Kubernetes API is an important communication and security boundary. `kubectl`, controllers, and integrations such as `DiscoveryClient`, `ConfigMap`, or Configuration Watcher can call the API, but each caller must have an appropriate identity and permissions. Calling a Service via DNS is a different path from reading resources via the API.

Understanding these layers helps you design Spring Cloud Kubernetes applications with right-sized RBAC, diagnose issues by root cause, and select features according to actual needs. When only a stable endpoint is required, Service and DNS may already be enough. When metadata, instance lists, dynamic configuration, or watches are needed, add the corresponding integration and clearly specify the resources, verbs, namespaces, and state-change behavior.
