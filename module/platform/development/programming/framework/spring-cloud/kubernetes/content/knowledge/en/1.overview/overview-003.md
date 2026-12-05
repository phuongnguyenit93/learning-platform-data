# Functional Groups: Service Discovery, Configuration, and Orchestration

In a Spring application deployed on Kubernetes, three questions arise very early: how does the application call other services, how is configuration supplied and updated, and who is responsible for keeping the system running when Pods are created or replaced?

Spring Cloud Kubernetes provides integrations for Spring applications to work with Kubernetes resources and mechanisms. These integrations involve `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. However, not every Spring application running in a cluster needs all of those features. Kubernetes already has mechanisms for discovery via DNS, providing configuration, and orchestrating workload lifecycles.

This lesson belongs to the **Overview** section of the **SPRING_CLOUD_KUBERNETES** module. The goal is to distinguish the three functional groups, recognize what Kubernetes already handles, and choose the Spring Cloud Kubernetes integration parts actually needed for a specific deployment.

## 1. Responsibility Map

Consider a sales system consisting of `order-api` and `catalog-api`. `order-api` needs to call `catalog-api`, read order processing limits, and continue serving when a replica of `catalog-api` is replaced.

| Functional Group | Core Question | What Kubernetes Provides | What Spring Cloud Kubernetes Can Add |
| --- | --- | --- | --- |
| Service Discovery | Where is the service and what instances exist? | Service, DNS, and endpoint information | `DiscoveryClient` integration; brings service information into the Spring Cloud ecosystem |
| Configuration | Where does the application get parameters and sensitive data? | ConfigMap, Secret, environment variables, and volumes | Brings Kubernetes configuration into Spring `Environment`; coordinates change detection with refresh mechanisms when configured |
| Orchestration and Operational Coordination | Who creates, replaces, routes to Pods, and coordinates work across replicas? | Deployment, scheduler, controllers, probes, and Service mechanism | Integrates cluster environment info, discovery for routing, and optional coordination mechanisms supported by the version in use |

**Workload orchestration belongs to Kubernetes.** Adding Spring Cloud Kubernetes does not turn the application into a Pod scheduler, does not create Deployments automatically, and does not replace cluster controllers.

Additionally, service discovery and load balancing are two separate decisions. Discovery answers "who can be called"; load balancing answers "which target does this call select." Configuration also has two distinct phases: getting values into the application and making running behavior use the new values.

## 2. The Service Discovery Group

### 2.1. Service Creates a Stable Address in Front of Changing Pods

Pods can be replaced during new version rollouts, node failures, or replica scaling. Therefore, hardcoding individual Pod IP addresses often causes the application to call stale addresses.

A Service uses a selector to match an appropriate group of Pods. In a typical Service configuration, the cluster networking layer routes traffic to eligible endpoints. DNS helps the application locate the Service by name.

The example below assumes the `shop` namespace already exists and the catalog application's Pods carry the label `app: catalog-api`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: shop
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

From `order-api` in the same namespace, a standard HTTP client can call:

```text
http://catalog-api:8080/products/42
```

With a fully qualified name, the address typically looks like `catalog-api.shop.svc.cluster.local`; the cluster domain part may be configured differently. To call from another namespace, a name like `catalog-api.shop` also helps identify the target namespace in a standard Kubernetes DNS environment.

This path uses Kubernetes Service and DNS mechanisms. The application does not need a `DiscoveryClient` solely to resolve Service names, and typically does not need Kubernetes API read permissions for DNS-based HTTP calls.

### 2.2. DiscoveryClient Brings Service Discovery into the Spring Cloud Model

When the application needs to query a list of services or instances through Spring Cloud's abstraction, `DiscoveryClient` integration becomes useful. Typical cases include building dynamic routing, using Spring Cloud components already integrated with discovery, or observing instance metadata at the application layer.

The following example illustrates reading the instance list. It assumes the application has configured an appropriate Spring Cloud Kubernetes `DiscoveryClient` implementation and has the required access permissions:

```java
import java.net.URI;
import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Service;

@Service
public class CatalogDirectory {

    private final DiscoveryClient discoveryClient;

    public CatalogDirectory(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<URI> findCatalogInstances() {
        return discoveryClient.getInstances("catalog-api")
                .stream()
                .map(instance -> instance.getUri())
                .toList();
    }
}
```

This is an example of the discovery abstraction, not a complete HTTP client. The list can be empty; discovery information can also change between lookup and connection. Actual calling code still needs to handle timeouts, connection errors, and the case where no serving targets exist.

You should not assume every implementation or discovery mode returns the same type of address. Targets may relate to Service addresses or specific endpoints depending on integration and configuration. When a Service has multiple ports, selecting the right port and protocol must also be explicitly configured.

Namespace scope is part of the design. Allowing discovery across all namespaces can widen access permissions and create confusion when multiple namespaces use the same Service name. For a system making internal calls only within `shop`, start from that scope.

### 2.3. Spring Cloud LoadBalancer Selects Targets on the Client Side

Spring Cloud LoadBalancer provides an application-side instance selection mechanism. When combined with an appropriate instance source, it can choose targets for a logical service name like `catalog-api`.

Two call paths must be distinguished:

```text
Calling via Service:
order-api -> DNS catalog-api -> Service -> eligible endpoint

Calling with client-side load balancing by endpoint:
order-api -> instance list -> LoadBalancer selects target -> endpoint
```

The second diagram describes the case configured to load balance by endpoint. A different integration configuration may direct the client to the Service; in that case, the Service still participates in the path. You should not infer that adding Spring Cloud LoadBalancer makes every call bypass the Service.

A standard HTTP client only sees a hostname in the URL. For a logical service name to be processed by Spring Cloud LoadBalancer, the client must be integrated with LoadBalancer using the API supported by the Spring version in use. Simply adding a discovery library or writing a URL with a Service name does not prove client-side load balancing is active.

For many applications, calling through a Service is enough. Only add client-side load balancing when there is a clear requirement for instance selection, metadata, or integration with other Spring Cloud components. The target selection mechanism does not automatically provide proper timeouts, safe retries, or overload protection; those policies must still be designed separately.

## 3. The Configuration Group

### 3.1. ConfigMap and Secret Serve Different Purposes

ConfigMap is suited for non-sensitive values such as processing limits, feature flags, or environment names. Secret is used for sensitive data such as passwords or tokens. Secrets still require access control, encryption at rest, and keeping values out of logs; Base64 data representation is not security encryption.

Example ConfigMap for `order-api`:


```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: shop
data:
  ORDER_MAXITEMS: "20"
  ORDER_CATALOGTIMEOUT: "2s"
```

All values here are strings. The application must bind and validate them according to the desired data types, such as positive integers for item limits and finite durations for timeouts.

### 3.2. Two Ways to Bring Configuration into the Application

**The first way is letting Kubernetes supply configuration when the container runs.** The application reads environment variables or mounted files using Spring Boot's standard configuration mechanism. This approach can meet needs without requiring a component inside the application to read ConfigMaps via the Kubernetes API.

The snippet below is the configuration section of a container in a Pod template, not a full Deployment manifest. It assumes ConfigMap `order-settings` and Secret `order-credentials` already exist in the Pod's namespace:

```yaml
env:
  - name: ORDER_MAXITEMS
    valueFrom:
      configMapKeyRef:
        name: order-settings
        key: ORDER_MAXITEMS
  - name: ORDER_CATALOGTIMEOUT
    valueFrom:
      configMapKeyRef:
        name: order-settings
        key: ORDER_CATALOGTIMEOUT
  - name: ORDER_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: order-credentials
        key: api-token
```

Spring Boot can bind environment variables according to its naming rules. For example, the following properties class represents two non-sensitive settings:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "order")
public class OrderProperties {

    private int maxItems = 20;
    private Duration catalogTimeout = Duration.ofSeconds(2);

    public int getMaxItems() {
        return maxItems;
    }

    public void setMaxItems(int maxItems) {
        this.maxItems = maxItems;
    }

    public Duration getCatalogTimeout() {
        return catalogTimeout;
    }

    public void setCatalogTimeout(Duration catalogTimeout) {
        this.catalogTimeout = catalogTimeout;
    }
}
```

The class must be registered, for example via `@ConfigurationPropertiesScan` on the Spring Boot application. The example only illustrates initial binding; having getters and setters does not automatically create refresh capability when the ConfigMap changes. In a real application, validation should be added to avoid accepting negative limits or invalid timeouts.

**The second way is using Spring Cloud Kubernetes configuration integration.** An appropriate integration can read ConfigMaps, and if enabled with corresponding permissions, Secrets as well, to place data into Spring `Environment`. The application may need to configure sources, namespaces, resource names, and loading mechanisms according to the release line in use.

The two approaches do not have the same operational requirements. A process that only receives environment variables does not need to read the Kubernetes API itself to get those values. A process using API-based integration needs an identity, connectivity to the API server, and appropriate permissions. You should not grant Secret-read permissions to every application just because a configuration component has the capability to use Secrets.

Exact starter names, configuration loading mechanisms, and property names depend on the combination of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes. This overview establishes responsibilities and data flow; during implementation, select a compatible version set before writing detailed integration configuration.

### 3.3. Changing a Resource Does Not Mean the Application Changed Behavior

At least three milestones must be distinguished:

1. The new value has been saved in the ConfigMap or Secret.
2. The new value has reached a configuration source the process can read.
3. Components processing requests are using the new value.

With environment variables, a running container does not automatically receive new values when the ConfigMap or Secret changes. Pods must be recreated so the process starts with the new environment.

With files from a volume, Kubernetes can update the contents after some delay, but the application must still reread them or have an appropriate reload mechanism. Mounting via `subPath` has its own update limitations and should not be chosen under the assumption that files will automatically track changes. A file changing does not force an already-initialized Spring bean to change.

With API-read configuration, you must clearly identify when reading occurs and how changes are reacted to. An HTTP client created with an old timeout may continue using that timeout unless reconfigured or recreated by design.

### 3.4. Configuration Watcher Connects Change Events to Update Actions

Configuration Watcher is an option for monitoring Kubernetes configuration changes and triggering an update mechanism for applications configured to participate. It is a component that must be deployed and properly configured; simply adding a ConfigMap does not create a complete refresh pipeline.

A conceptual flow is:

```text
ConfigMap changes
        |
        v
Watcher receives event within granted permission scope
        |
        v
Identifies target applications per watch configuration
        |
        v
Sends update signal via integrated mechanism
        |
        v
Application reloads configuration and updates refresh-enabled components
```

For this flow to work, concrete questions must be answered:

- Which resources, labels, and namespaces is the Watcher monitoring?
- Which ServiceAccount does the Watcher use, and does it have permission to receive the needed events?
- How does the update signal reach each application replica?
- Does the application enable the signal-receiving mechanism and allow the corresponding caller?
- Which beans or resources can change at runtime?
- How do you observe whether all replicas are using the new configuration?

"Having Watcher" should not be understood as meaning every bean updates instantaneously. Some changes suit refresh; some changes, such as reinitializing complex resources, may require a rollout. Replicas may also update at slightly different times, so transition windows must be accounted for when designing feature flags or protocol parameters.

If using a management endpoint to receive refreshes, access must be restricted with authentication and appropriate network policies. That endpoint must not become a public feature for end users.

## 4. The Orchestration and Operational Coordination Group

### 4.1. Kubernetes Manages the Workload Lifecycle

In Kubernetes, deployers declare desired state, such as three replicas of `order-api`. Controllers continuously reconcile actual state against desired state. The scheduler selects nodes for new Pods; the kubelet on each node runs containers and executes configured probes.

Spring Cloud Kubernetes can help applications integrate with that environment, but it is not responsible for replacing dead Pods or deciding which node runs a Pod.

With three replicas, operational responsibilities typically include:

| Responsibility | Primary Component |
| --- | --- |
| Maintain replica count | Deployment and ReplicaSet controller |
| Select node for Pod | Kubernetes scheduler |
| Decide whether a container needs restart per probe | Kubelet and liveness/startup probe configuration |
| Determine whether Pod is ready to receive traffic | Readiness probe and readiness status |
| Update endpoints to support routing | Service mechanism and endpoint-managing controllers |
| Provide health status at the application layer | Spring application, typically via configured health endpoints |

Spring Boot Actuator can provide health endpoints for probes when enabled and configured appropriately. Simply having the endpoint does not make Kubernetes use it automatically; manifests must declare probes and ensure paths, ports, and timeouts match the application.

### 4.2. Readiness, Liveness, and Startup Serve Different Decisions

**Readiness** answers "is this Pod ready to serve?". With a standard Service, an unready Pod will not be chosen as a normal serving endpoint. Configurations such as publishing unready addresses can alter that behavior.

**Liveness** answers "is the container in a state that requires restarting?". Mechanically putting a shared dependency, such as a database, into liveness conditions can cause all replicas to restart continuously when that dependency is disrupted.

**Startup probe** gives the application time to start up before liveness and readiness checks take effect under Kubernetes' probe mechanism. It is useful when an application takes a long time to start and should not be considered hung from the beginning.

For `order-api`, temporary unavailability of `catalog-api` should be evaluated against business requirements. If the application can still serve some APIs, removing all Pods from traffic may unnecessarily reduce availability. Probe decisions must reflect the application's capabilities, not merely whether a discovery library is installed.

### 4.3. Coordination Between Replicas Differs from Pod Orchestration

There are application tasks where only one replica should execute at a time, such as scheduled data scanning and aggregation. Multiple replicas running the same scheduled method do not automatically collapse into a single cluster-wide task.

Depending on the version and chosen solution, you can use coordination mechanisms such as leader election, distributed locks, or moving the work to a Kubernetes Job/CronJob. You must clearly define who owns the task, how leadership transfers when the leader loses connectivity, and how duplicate results are prevented.

Leader election does not guarantee a task executes exactly once. During disruptions or leader transitions, two processes may hold differing views for a period of time. Critical tasks still need idempotency, data constraints, or appropriate write controls.

If the need is simply running an independent scheduled task, a Job/CronJob can be an easier operational starting point than embedding leader coordination into every replica of a web service.

## 5. RBAC Is a Prerequisite for Integrations Accessing the API

An application calling `http://catalog-api:8080` via a Service does not have the same permission needs as an application querying a Service list or watching a ConfigMap via the Kubernetes API.

In a cluster, the process typically uses the ServiceAccount identity assigned to the Pod. RBAC defines which actions that identity can perform on which resources and in which namespaces.

The following example only illustrates permission to read a named ConfigMap in `shop`. The namespace and ConfigMap are assumed to already exist:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-settings-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-settings-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-settings-reader
```

The application's Pod template must declare `serviceAccountName: order-api` to use this identity. A RoleBinding only binds permissions to an identity; it does not select the identity for the Pod.

The example above is **not a complete permission set for all Spring Cloud Kubernetes features**. A client reading a ConfigMap by name with `get` may fit that permission. A discovery or change-watching mechanism may need `list`, `watch`, and permissions on other resource types. Whether Service, Endpoints, EndpointSlice, or other resources are needed must be determined by the actual implementation and configuration.

You should not add `list/watch` to a Role with `resourceNames` and assume every client can use it: list or watch requests restricted by name still depend on how the client constructs requests. Application permissions and Watcher permissions should be designed separately by responsibility.

A `403 Forbidden` error when calling the Kubernetes API usually points investigation toward identity and RBAC. A timeout error when making an HTTP call to `catalog-api` requires also checking the Service, endpoints, readiness, NetworkPolicy, and the target application's ability to serve. The two error types belong to different flows.

## 6. Choosing Features Based on Real Needs

For the sales system under consideration, you can start with a simple deployment: `order-api` calls `catalog-api` via Service, receives configuration at startup, and picks up new configuration via a controlled rollout. Then add integrations when specific requirements arise.

| Need | Starting Choice | When to Consider Adding More |
| --- | --- | --- |
| Call an internal service with a stable name | Kubernetes DNS and Service | Add `DiscoveryClient` if discovery abstractions or discovery-based Spring Cloud integrations are needed |
| Select instances using application-layer information | Clarify how far the existing Service already goes | Use Spring Cloud LoadBalancer with an appropriate instance source and integrated client |
| Read configuration at startup | Environment variables or files supplied to the Pod | Use API-based configuration integration when Kubernetes sources need to enter `Environment` directly per that design |
| Apply configuration changes at runtime | Clarify whether settings support dynamic changes | Consider Configuration Watcher and refresh, or rollout if reinitialization is safer |
| Maintain replica count and replace failed Pods | Kubernetes Deployment, probes, and controllers | No need to add Spring Cloud Kubernetes just for this goal |
| Only one replica processes shared work | Choose Job/CronJob or an appropriate coordination mechanism | Add leader election or locks if the application model requires them, with duplicate-handling controls |

Every integration accessing the Kubernetes API creates responsibilities for permissions, resource scope, connectivity, and error observability. Every refresh mechanism creates responsibilities for application state during transitions. The value of an integration lies in solving the right need, not in the number of starters added to the project.

## 7. Walking Through an Operational Scenario

Suppose the system has two replicas of `order-api`, three replicas of `catalog-api`, a ConfigMap `order-settings`, and a Secret `order-credentials`.

**When a `catalog-api` Pod is replaced**, the Deployment maintains the replica count, the new Pod goes through startup and readiness, and the serving endpoint set is updated. If `order-api` calls via the Service, it continues using the stable Service name. If calling directly from an instance list, discovery data may lag slightly and the client must still handle errors when connecting to a target that just disappeared.

**When `ORDER_MAXITEMS` is increased from `20` to `30`**, identify how configuration is supplied. If the value comes from environment variables, running Pods keep the old value until recreated. If using a refresh-capable configuration source and Watcher is set up, observe event reception, signal delivery, and value updates on both replicas. Success cannot be concluded solely from seeing that the ConfigMap changed.

**When the Watcher receives permission denied**, check the Watcher's own ServiceAccount, watched namespaces, and the denied verb/resource. Do not expand `order-api`'s permissions if the failing component is the Watcher. Separating identities clarifies responsibility during diagnosis and limits permission scope.

**When `order-api` responds slowly**, check processing capacity, timeouts to `catalog-api`, endpoint status, and probes. DiscoveryClient provides target information; it does not fix slow queries, blocked threads, or retry designs that amplify load.

## 8. Self-Check After the Lesson

1. If `order-api` only calls a Service in the same namespace over HTTP, why might the application not need `DiscoveryClient`?
2. In your deployment, does LoadBalancer select specific endpoints or the Service address? Which component handles traffic after that choice?
3. After updating a ConfigMap, what evidence shows that behavior on every replica is using the new value?
4. Do configuration-reading permissions belong to the application's ServiceAccount or the Watcher's? Does any component actually need to read Secrets?
5. When a Pod is not ready, what happens to traffic through the Service? How does that differ from a liveness failure?
6. When a task must have only one executor across multiple replicas, does Pod orchestration automatically guarantee the task does not run twice?

Understanding these boundaries helps choose the right integration: use Kubernetes for stable service addresses, configuration delivery, and workload orchestration; use Spring Cloud Kubernetes when the application needs to connect those capabilities with Spring Cloud models, while clearly designing access permissions, configuration updates, and Pod health observability.