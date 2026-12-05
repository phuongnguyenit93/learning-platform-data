# Direct Application Connections to the Kubernetes API and Alternatives

## 1. Framing the Problem: What Does the Application Need to Know About Kubernetes?

A Spring application running inside a Pod can call other services, receive configuration, and undergo health checks without querying the Kubernetes API itself. The platform already provides Services, DNS, environment variables, volumes, and probe mechanisms for those needs.

Spring Cloud Kubernetes adds deeper integration capabilities: the application can discover services using DiscoveryClient, fetch configuration from ConfigMaps or Secrets, combine with Spring Cloud LoadBalancer, and participate in configuration update flows triggered by Configuration Watcher. In return, the system must manage access permissions, connections to the API server, caches, and how to react when platform data changes.

The key design question is:

> Which decisions genuinely require Kubernetes data at runtime, and which component should be responsible for reading that data?

This lesson belongs to the overview section of the **Spring Cloud Kubernetes** module. The goal is to understand the boundary between the business application and the Kubernetes API, then choose an integration approach that is just right for each need.

After this lesson, you will be able to:

- Distinguish business traffic from Kubernetes management API access.
- Explain the responsibilities incurred when an application directly uses a Kubernetes client.
- Compare direct access with DNS/Service, Pod-injected configuration, and a centralized watcher component.
- Choose where to place DiscoveryClient, LoadBalancer, and Configuration Watcher.
- Identify the RBAC, resilience, and observability requirements needed before taking a design into production.

## 2. Two Types of Connections with Different Purposes

Suppose `order-service` needs to call `inventory-service` in the `shop` namespace.

### 2.1. Connections for Business Processing

The application sends HTTP requests to a Service name:

```text
http://inventory-service.shop.svc.cluster.local:8080
```

This is an illustrative name format for a cluster using the `cluster.local` DNS domain. The cluster domain and Service port must match the actual configuration. If both applications are in the same namespace, the short name `inventory-service` is usually sufficient for DNS resolution.

Conceptual path:

```text
order-service
    |
    | Business HTTP
    v
inventory-service (Kubernetes Service)
    |
    v
Target Pod in the ready endpoints set
```

With a standard ClusterIP Service, DNS provides the Service address; the cluster networking layer forwards connections to appropriate backends. Forwarding details depend on the network implementation. A Headless Service has different DNS behavior, so you cannot assume every Service has a virtual IP.

The application does not need `list pods` or `get services` permissions just to call a Service name over the network. DNS and networking still need to work, but that is a different dependency from the application itself authenticating to the Kubernetes API.

### 2.2. Connections for Reading Platform State

A Kubernetes client might send requests such as:

```http
GET /api/v1/namespaces/shop/services/inventory-service
GET /api/v1/namespaces/shop/endpoints
```

Or query EndpointSlices using the corresponding API. These are requests to the API server to read Kubernetes resources, not requests to the inventory service's business API.

Distinguish two types of addresses:

| Address | Recipient | Purpose |
|---|---|---|
| `http://inventory-service:8080` | Service leading to the inventory app | Stock lookup, stock reservation |
| Cluster API server | Kubernetes API server | Reading Services, endpoints, configuration, or metadata |
| Spring app management endpoint | Spring application | Health, operational info, permitted management actions |

The Kubernetes API lives in the *control plane*. Traffic serving orders lives in the *data plane*. A good design avoids turning every order request into a new request to the control plane.

## 3. "Direct Connection" Takes Several Forms

Within the scope of this lesson, direct access means **the application process uses its own identity to call the Kubernetes API**.

Three forms can occur:

1. Application code initializes a Kubernetes client itself and calls the API.
2. An integration library, such as a Spring Cloud Kubernetes component, calls the API on behalf of the application.
3. An independent agent or service calls the API, then supplies data or signals to the application.

The first two forms both require the application Pod to have network reachability and appropriate permissions to the API server. Using an abstraction like DiscoveryClient reduces Kubernetes-dependent code in the business layer, but does not automatically eliminate the underlying operational dependencies.

The third form shifts the API connection point to an intermediary component. For instance, Configuration Watcher can watch configuration changes and notify the application according to the configured mechanism. In that case, you must examine the entire flow: which resources the watcher reads, where the application gets the new configuration values from, and whether the notification is processed successfully.

You cannot conclude "the application does not need the Kubernetes API" solely because a watcher has been deployed. If the application's configuration source still reads ConfigMaps via an in-process client, the application still needs permissions for that read operation.

## 4. When an Application Reads the Kubernetes API, What Is It Responsible For?

### 4.1. Authentication, Namespace, and TLS

Inside a cluster, client libraries can usually use credentials provided to the Pod: the API server address, CA certificate, and ServiceAccount token. Specific auto-configuration details depend on the library and how the Pod is deployed.

These pieces of data answer different questions:

- **API server address:** where to send requests?
- **CA:** how to verify the TLS server?
- **ServiceAccount token:** what identity does the caller carry?
- **Namespace:** which scope do the resources to read belong to?
- **RBAC:** which operations is that identity allowed to perform?

A ServiceAccount does not automatically grant permission to read all resources. A Pod with a valid token can still receive `403 Forbidden` if permissions are missing.

Do not disable TLS verification as a "quick fix" for connection errors. Do not write tokens, Secret contents, or full kubeconfigs to logs. If a token is provisioned via a volume with rotation, the client must also be compatible with that token lifecycle; do not assume the token is a static string valid forever.

When running outside a cluster, development environments may use kubeconfig or another authentication mechanism. Admin privileges on a developer's machine do not reflect a production Pod's permissions.

### 4.2. RBAC Matched to Actual Needs

The following example illustrates a ServiceAccount permitted only to read Service and endpoint data in the `shop` namespace. This is an example to understand permission scope, not a manifest covering every Spring Cloud Kubernetes feature.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-runtime
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-runtime
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-discovery-reader
```

A Pod intending to use this identity must be assigned `serviceAccountName: order-runtime`.

In a real deployment, keep only the resources and verbs that the chosen client actually needs. One discovery mode might need Pod metadata; another might only need Services or EndpointSlices. Do not grant read permissions for Pods, ConfigMaps, Secrets, and all namespaces by default.

If the application only needs to read a single named ConfigMap, the need may be narrower than a client that `list/watch`es an entire set of resources. You must evaluate the client's actual API behavior before restricting by resource name; `get` permission on a specific name does not automatically satisfy `list/watch` operations.

In particular, `list secrets` permission can allow reading Secret contents within the granted scope. It is not merely permission to view a list of names.

Applications that do not use the Kubernetes API may consider disabling automatic mounting of the ServiceAccount token. Only apply this after verifying that no component inside the Pod depends on that token.

### 4.3. Connection Count and Load on the API Server

Suppose there are 120 application Pods, each periodically reading three resource groups every 15 seconds:

```text
120 Pods × 3 requests / 15 seconds = 24 requests per second
```

This is an illustrative estimate, not counting pagination, retries, simultaneous restarts, or other namespaces. If every business request also reads resources, the load will also scale directly with user traffic.

A well-behaved `list/watch` loop is usually better than frequent polling for changing data, but watches also have costs:

- Connections can close or drop due to network issues.
- The client must reconnect with backoff and avoid many Pods retrying simultaneously.
- When a resource version is no longer valid, it may have to re-list and establish a new watch.
- Caches may temporarily lag behind actual state.
- Multiple application replicas may still open multiple separate watches.

Watch is not a business event queue with exactly-once delivery guarantees. Do not use Kubernetes resource events to replace transactions or order queues.

### 4.4. When the API Server Is Temporarily Unreachable

Two scenarios must be separated:

- **Already running steadily:** the application may continue using cached configuration or instance lists if policy allows.
- **Just starting up:** it may not yet have the data needed to serve safely.

For example, a stale instance list can help bridge a brief outage, but it may also contain Pods that have died. A feature flag may allow using a stale value; revoked credentials, however, require a different policy.

You must decide clearly:

1. Which data is mandatory before the application becomes ready?
2. Are stale values acceptable, and for how long?
3. When data cannot be refreshed, what alerts does the application emit or which operations does it reject?
4. Do timeouts and backoff prevent indefinite waiting or aggressive retries?

Do not tie every Kubernetes API failure to liveness. If a control plane outage causes all Pods to restart, the application may lose useful caches and create extra startup load.

## 5. Alternatives for Each Need

### 5.1. Service Discovery via Kubernetes Service and DNS

If `order-service` only needs to send HTTP requests to `inventory-service`, a stable Service name is usually a suitable starting point.

Advantages:

- Business code does not have to list Pods or understand Kubernetes labels.
- Application Pods do not need resource read permissions just to find call targets.
- Replacing Pods and maintaining endpoints are platform responsibilities.

Limitations to understand:

- The client does not directly receive per-instance metadata lists.
- Long-lived HTTP connections may keep using the same backend; do not assume every HTTP request is guaranteed to be distributed evenly.
- You must observe DNS, connections, timeouts, and connection pool behavior.

If routing by instance-specific metadata or integrating a Spring Cloud component requiring DiscoveryClient is needed, then Kubernetes API-based discovery provides clear additional value.

### 5.2. Supplying ConfigMaps and Secrets to Pods

An application can receive configuration via environment variables or files mounted into the container.

| Configuration Delivery Method | What the Application Receives | Things to Watch Out for on Changes |
|---|---|---|
| Environment variables | Values at container creation time | Changing a ConfigMap/Secret does not update environment variables in a running process; Pods must be recreated per deployment process |
| ConfigMap/Secret volume | Files supplied by the platform | Files may update with a delay; the application must have a mechanism to reread them |
| Volume via `subPath` | File at a specific mount path | Do not rely on this mechanism to receive automatic updates from ConfigMaps/Secrets |
| In-app client | Reads resources via Kubernetes API | Requires identity, RBAC, cache policy, and a mechanism to apply new values |

With volumes, **a file changing does not mean Spring beans or connection pools automatically change**. There are three distinct steps:

```text
Configuration source changes
    -> new value reaches the application
    -> application applies that value to running behavior
```

Spring Boot can read configuration from files or properly configured config imports. Updating at runtime requires separate mechanisms for rereading and applying values.

Mounting a Secret avoids the application calling the API itself to fetch that Secret. However, the Secret still resides within the container's access boundary; file permissions, logging practices, and credential lifecycles must still be controlled. Secret data represented in base64 does not mean it is securely encrypted.

### 5.3. Updating Configuration via Controlled Rollout

Not every configuration setting is suitable for changing live inside a running process. Examples include changing library initialization parameters, altering connection structures, or needing uniform verification before serving.

One approach is attaching a configuration version to the Pod template or using versioned ConfigMap names, then rolling out new Pods. Simply editing a standalone ConfigMap usually does not trigger a Deployment rollout on its own.

This approach is advantageous when:

- You need to roll back to a deterministic combination of code and configuration.
- The application primarily reads configuration at startup.
- Many beans do not support safe dynamic updates.

In return, you must manage the deployment process, readiness, and resource capacity while replacing Pods. Rollouts must be triggered by the chosen workflow or controller; they do not happen automatically just because a key in a ConfigMap changed.

### 5.4. Using Configuration Watcher or a Shared Watcher Component

A watcher component can take responsibility for observing configuration resources and sending signals to applications that need updates.

```text
Kubernetes API
    |
    | watches changes
    v
Configuration Watcher
    |
    | notifies via configured mechanism
    v
Spring Application
    |
    | fetches/rereads data and applies
    v
New behavior takes effect
```

This approach can reduce each application having to implement change-detection logic itself. Yet several things still must be addressed:

- Which RBAC permissions does the Watcher need and which namespaces can it watch?
- How does it identify target applications to notify?
- Does the application need to read the Kubernetes API upon refresh?
- If notifications are missed or the application temporarily pauses, how does the system reconverge?
- Is the management endpoint authenticated and access-restricted?
- Does a refresh actually change the component using the configuration?

Notification mechanisms and deployment requirements depend on the chosen version, dependencies, and configuration. Do not assume simply adding a watcher makes every ConfigMap, Secret, and bean update automatically.

The Watcher is another workload to operate: you must monitor its errors, health, permissions, and recovery capabilities. If the watcher must discover notification targets via the API, total permission requirements may also exceed ConfigMap reading alone.

### 5.5. Configuration Service, Secret Manager, or Dedicated Controller

In multi-environment or multi-platform systems, configuration may be managed by a separate configuration service or secret manager. A controller can also synchronize data from that system into resources or volumes for workloads.

This shifts integration responsibilities:

- Applications may read files or call a separate configuration API.
- The controller or agent handles synchronization and identity against the upstream system.
- The Kubernetes API may still appear in the flow, though not necessarily called by the business application.

You must additionally evaluate the source of truth, sync latency, credential lifecycle, failure points, and blast radius. An intermediary layer is useful when solving a concrete requirement; it also introduces another component to operate.

## 6. Putting Spring Cloud Kubernetes in the Right Place

### 6.1. DiscoveryClient: Abstraction for Service Discovery

DiscoveryClient is useful when an application or Spring Cloud library needs to work with service names and instance lists via a common abstraction.

Mental model:

```text
Spring component needs instances of inventory-service
    -> DiscoveryClient
    -> chosen Kubernetes discovery mechanism
    -> instance list used for calling
```

The benefit of the abstraction is that the consuming layer does not necessarily have to write Service, Pod, or EndpointSlice queries itself. However, operators still need to know which resources the backend reads, whether caching is involved, and how data is updated.

Do not use DiscoveryClient just to read all services in a cluster if the application only calls one fixed Service name.

### 6.2. Spring Cloud LoadBalancer: Identify What Is Being Selected

You must answer: is the application-side load balancer selecting **Pod instances** or **Service addresses**?

- If selecting instance addresses, the application participates in client-side load balancing and needs an appropriate instance list.
- If calling a Service address, Kubernetes already has mechanisms to forward to backends; the benefit of an extra target-selection layer must be evaluated against the actual design.

Exact integration modes depend on configuration. Do not infer that having Spring Cloud LoadBalancer means traffic always goes straight to Pods, or that the client reliably knows the instantaneous health status of every Pod.

For each target-selection approach, examine ports, protocols, namespaces, ready endpoints, connection pools, timeouts, and retries. Retries can repeat business operations; enable them only with a clear understanding of request safety.

### 6.3. ConfigMap, Secret, and Configuration Updates

Spring Cloud Kubernetes can bring Kubernetes configuration into Spring's configuration ecosystem. Before choosing this approach, determine:

1. Is configuration fetched via the API or mounted files?
2. Which source takes precedence when the same property appears in multiple places?
3. How are configuration-fetching errors handled at startup?
4. When a source changes, what triggers rereading?
5. Which components in the application are capable of receiving new values?

Secrets should be evaluated separately because their sensitivity and permission scope differ from ConfigMaps. Do not treat enabling Secret reads as a default convenience option.

### 6.4. Monitoring Pod Health Does Not Mean Reading the API

Kubelet can call container probes to determine whether an application has started, is alive, or is ready. With Spring Boot Actuator appropriately configured, the application can expose health endpoints for that mechanism.

Distinguish:

- **Startup probe:** has the application passed its startup phase?
- **Liveness probe:** does the container need to be restarted?
- **Readiness probe:** is the Pod ready to receive traffic?

An application does not need permission to read Pods just so kubelet can call its health endpoints.

Conversely, a dashboard or controller wanting to observe many Pods may need to read the Kubernetes API. That is a different need from an application exposing its own health.

Readiness also does not make discovery instantaneously consistent. You must account for the time it takes the platform to update endpoints and for client-side caches to converge. Behavior also depends on Service type and whether unready addresses are published.

## 7. Selection Table by Requirement

| Real Need | Option to Consider First | When Is Deeper API Integration Needed? |
|---|---|---|
| Call an internal service via HTTP | Kubernetes Service and DNS | When an instance list or metadata is needed for target selection |
| Configuration only needed at startup | Environment variables or files, combined with rollouts | When data must be pulled as Kubernetes resources and client responsibilities are accepted |
| Change configuration while running | Define the application mechanism first, then choose mount/watch/refresh | Clear requirement for change detection and API-sourced configuration |
| Read confidential info | Suitable Secret delivery or secret manager | Application must retrieve directly, with clear permission and lifecycle design |
| Kubelet checks application health | Probes and health endpoints | No API needed just for the probe flow |
| Monitor many resources or automate cluster control | Dedicated controller/agent or specialized client | Core functionality depends directly on Kubernetes resources |
| Many apps need the same config notification flow | Watcher or shared coordination mechanism | Centralized control over watching and notification distribution is needed |

There is no single best option for all applications. The criterion is whether the benefit of Kubernetes data outweighs the costs of access permissions, resilience, and operations it introduces.

## 8. Design Scenario: Order System

The system consists of `order-service`, `inventory-service`, and `pricing-service`. All run in the `shop` namespace.

### 8.1. Initial Requirements

- Order calls Inventory and Pricing over HTTP.
- Item-count limit configuration is read at startup.
- Credentials are supplied to the container via the chosen mechanism.
- Services expose health endpoints.

The design can start with:

```text
order-service
  |-- HTTP -> inventory-service (DNS/Service)
  |-- HTTP -> pricing-service   (DNS/Service)
  |-- config from environment variables/files
  |-- credentials from provisioned source
  '-- health endpoints <- kubelet probe
```

At this requirement level, there is no mandatory reason for Order to list Pods itself or open Kubernetes API watches.

### 8.2. Metadata-Based Routing Requirement Emerges

Suppose Order needs to select a group of Pricing instances based on standardized business metadata. The team must determine:

- Which metadata represents the selection and who manages it?
- Can groups be represented using separate Services and selectors?
- If the client must choose instances, is metadata properly exposed by the discovery backend?
- When cache updates lag, what business impact does choosing the wrong group have?

If groups are stable and can be represented with separate Services, Order can call those Service names. If dynamic per-instance decisions are needed, DiscoveryClient with a target-selection strategy may be a better fit.

Do not treat labels or annotations on Pods as automatically present on every ServiceInstance object. You must configure and verify the mapping for the discovery mechanism in use.

### 8.3. Fast Configuration Update Requirement Emerges

The team wants to toggle a feature flag without recreating Pods. Then the entire flow must be designed:

```text
Update configuration source
    -> detect change
    -> deliver signal/value
    -> reread
    -> apply to refresh-capable components
    -> observe effective version
```

You can choose Configuration Watcher and an appropriate refresh mechanism, or choose another configuration delivery approach. Only deploy once you have established which beans will use the new value, how update errors are handled, and whether rollback is needed.

For settings that cannot be applied safely in-process, rollout remains a valid option even when the system already has a watcher.

## 9. Observing and Troubleshooting in the Right Layer

When a design involves API access, operational signals should cover:

- API call counts, latency, timeouts, and errors by operation type.
- Latest successful sync, watch reconnection errors, and cache staleness.
- Number of instances seen by discovery.
- Effective configuration version or latest apply timestamp.
- Successful/failed refresh notification counts, if using a watcher.

Log only necessary identifiers or version info; avoid exposing sensitive values. "Notification received" and "configuration applied" should be two distinct signals.

| Symptom | Layer to Check First | Reasoning Direction |
|---|---|---|
| Calling Service name fails | DNS, Service, endpoints, and network | Do not default to assuming an RBAC error |
| API returns `401` | Identity and token | Check whether token is valid and matches the auth mechanism |
| API returns `403` | RBAC | Check exact ServiceAccount, resources, verbs, and namespace |
| API timeout | Network to API server, TLS, timeouts, load | Separate control plane errors from business HTTP errors |
| Discovery sees no instances | Namespace, filters, permissions, endpoints, and cache | Compare expected data against data the client actually has |
| Config file changed but behavior stays old | Rereading and applying config inside the app | Successful mount does not prove successful refresh |
| ConfigMap updated but Pods do not roll out | Deployment workflow / Pod template | Editing a ConfigMap does not automatically create a new ReplicaSet |
| API disruption causes many Pods to restart | Probe design and startup dependencies | Check whether remote dependencies are tied too tightly to liveness |

If you receive `403`, do not fix it by granting `cluster-admin` to the application. Identify the specific denied API request and grant only the required scope.

## 10. Misconceptions That Easily Lead to Over-Engineered Designs

### "Running on Kubernetes requires using Spring Cloud Kubernetes"

A Spring application can run on Kubernetes with Services/DNS, environment variables, volumes, and probes without enabling API integration features. Choose Spring Cloud Kubernetes based on discovery, configuration, or watching needs that genuinely add value.

### "Having a ServiceAccount means having enough permissions"

A ServiceAccount provides identity. RBAC determines permissions; networking and TLS determine the ability to establish secure connections. These must be verified separately.

### "Watch keeps data immediately accurate at all times"

Watch reduces polling and delivers changes, yet latency, caching, disconnections, and resynchronization still exist. The application must tolerate observed state temporarily differing from actual state.

### "Changing a Secret updates every connection automatically"

The new value must reach the process, and then the consuming component must reread or safely reinitialize. Open connections may still use old credentials. Both provisioning and consumption sides must be designed.

### "With a watcher, nobody in the application needs API permissions"

A watcher only offloads the part of the work it performs. If the application still reads configuration or discovery via the API, the corresponding permissions must still exist.

### "More load-balancing layers are better"

You need to know which target each layer selects and what problem it solves. Services, client load balancers, connection pools, and retries coordinated poorly can produce unpredictable distribution behavior.

## 11. Self-Check Questions Before Choosing an Architecture

1. If the Pod's Kubernetes API permissions were removed, which specific business feature would stop working?
2. Would a stable Service name satisfy service calling needs?
3. Does configuration need to change live inside the process, or can it be tied to a rollout?
4. Who reads the ConfigMap/Secret: the application, kubelet, watcher, agent, or controller?
5. When the API server is disrupted, how do running applications and newly starting applications behave differently?
6. Which `get`, `list`, `watch` permissions on which resources and namespaces does the client need?
7. When a Pod is no longer ready, how long does it take for the target-selector to stop using it?
8. Is there evidence that configuration has taken effect, beyond the source file or resource having changed?
9. What requirement does enabling DiscoveryClient or LoadBalancer solve that Service/DNS does not yet meet?
10. Which component is responsible for recovering if a configuration change notification is missed?

If these questions cannot be answered yet, clarify requirements and data flows before adding dependencies. Spring Cloud Kubernetes delivers value when it provides the exact capability the application needs, within a design that has clear permission boundaries, update mechanisms, and failure behavior.