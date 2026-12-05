# Boundaries Between Spring Cloud Kubernetes, Spring Boot, and Kubernetes

## 1. Three Participating Layers, Three Groups of Responsibilities

A Spring Boot application can run on Kubernetes without installing Spring Cloud Kubernetes. The first requirement is that the application is packaged to run in a container, receives appropriate configuration, and has the necessary Kubernetes resources. Spring Cloud Kubernetes only becomes necessary when the application needs to connect Spring Cloud mechanisms with Kubernetes resources or events.

To properly understand the scope of the **SPRING_CLOUD_KUBERNETES** module, let us distinguish the three layers:

- **Spring Boot** helps build and run the Java application process: initializing the Spring ApplicationContext, auto-configuring components, binding configuration to objects, and providing management capabilities when using Actuator.
- **Kubernetes** manages running workloads in the cluster: scheduling Pods, maintaining replica counts via controllers, providing Services, distributing configuration, and managing API access permissions.
- **Spring Cloud Kubernetes** is the integration layer: bringing capabilities such as service discovery, reading Kubernetes configuration, or watching configuration changes into the Spring Cloud ecosystem.

For example, an `order-service` needs to call `inventory-service` and read order limits from a ConfigMap. Kubernetes can provide the Service address and inject configuration into the container. Spring Boot uses that address and configuration to run business logic. Only when you want to use `DiscoveryClient`, select instances via Spring Cloud LoadBalancer, or react to configuration changes via an integrated mechanism does the development team need to consider Spring Cloud Kubernetes.

The goal of this lesson is to identify where each layer begins and ends, thereby choosing the right approach for service discovery, configuration distribution, RBAC authorization, and Pod health monitoring.

## 2. Responsibility Model Seen from an HTTP Request

```mermaid
flowchart TB
    Client[Client] --> Entry[Deployed Ingress or Gateway]
    Entry --> Service[Kubernetes Service: order-service]
    Service --> Pod[Pod running order-service]
    subgraph Application[Inside the Java Process]
        Boot[Spring Boot: config, HTTP, lifecycle]
        Business[Order business logic]
        Integration[Spring Cloud Kubernetes: optional integration]
        Boot --> Business
        Integration --> Boot
    end
    Pod --> Boot
    Integration --> API[Kubernetes API: permissions restricted by RBAC]
    Business --> Inventory[Kubernetes Service: inventory-service]
```

The diagram illustrates logical boundaries. The specific data path from a Service to a Pod depends on how the cluster implements networking; a Service is not necessarily a standalone proxy process sitting in front of every request. An Ingress or Gateway also requires a corresponding controller; adding Spring Cloud Kubernetes does not create them automatically.

Different operations in this flow belong to different owners:

| Need | Spring Boot | Kubernetes | Spring Cloud Kubernetes |
| --- | --- | --- | --- |
| Initialize Java controllers, services, and repositories | Builds ApplicationContext and auto-configures | Starts the container running the application | Does not replace Boot's initialization mechanism |
| Maintain three replicas | Each process serves one instance | Deployment and related controllers maintain desired state | Is not a replica orchestrator |
| Provide a stable address for a service | HTTP client calls the configured address | Service and DNS inside the cluster | Can add a service discovery model for Spring Cloud |
| Bind configuration to beans | Reads Environment, uses `@ConfigurationProperties` | Supplies data via ConfigMap, Secret, environment variables, or volumes | Can load Kubernetes data into Spring configuration sources via integration |
| Update configuration at runtime | Beans and resources must support the corresponding update mechanism | Distributes resource changes or performs rollouts | Can participate in detecting changes and triggering refresh when configured |
| Decide which Pods receive traffic | Provides appropriate readiness signals | Executes probes and updates conditions and serving endpoints | Does not replace readiness probes |
| Grant permission to read ConfigMap via API | Uses the identity provided by the environment | ServiceAccount, Role, and RoleBinding establish permissions | Integration client uses the granted permissions |

A feature may require all three layers to coordinate. That does not mean all three share ownership of the same responsibility. For instance, Boot provides the readiness endpoint, while Kubernetes calls the endpoint and decides how to use the probe result.

## 3. What Does Spring Boot Own Inside the Application?

### 3.1. Process Initialization and Configuration

Spring Boot orchestrates starting the Spring application, applies auto-configuration based on dependencies and configuration conditions, and supports externalized configuration. The application can receive data from configuration files, environment variables, and additionally integrated sources.

Example of a business property:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public record OrderProperties(int maxItems) {
}
```

For Spring Boot to create this bean, the application must register it via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OrderProperties.class)`. The value `orders.max-items` can come from application configuration; when supplied via an environment variable following Boot's binding rules, the corresponding name can be `ORDERS_MAXITEMS`.

The code does not know whether the original value was declared in a ConfigMap, provided by a deployment pipeline, or set directly by an operator. This is a useful boundary: business code depends on properties meaningful to the business, while how properties are distributed is a deployment decision.

Spring Boot also does not create a ConfigMap or read the Kubernetes API merely because a property name appears in it. To use ConfigMap data, there must be a path to deliver data into the application, such as `env`, a volume combined with file-reading configuration, or an appropriate integration layer.

### 3.2. Management Endpoints and Application Lifecycle

When using Spring Boot Actuator with appropriate configuration, the application can expose health, metrics, and management endpoints. These endpoints describe state or allow operations within the application's scope.

Having `/actuator/health` does not automatically create a Kubernetes probe. Conversely, declaring a probe pointing to a nonexistent path does not cause Boot to generate that endpoint. The workload definition and Actuator configuration must align.

Spring Boot can support graceful shutdown. For this to be effective in Kubernetes, the application's shutdown timeout, request processing time, and `terminationGracePeriodSeconds` must work together. Kubernetes sends the termination signal and manages the Pod lifecycle; the application is responsible for reacting to the signal, finishing in-flight work within the deadline, and closing its resources.

### 3.3. What Boot Does Not Do on Behalf of the Cluster

Spring Boot does not decide which node a Pod runs on, does not maintain the replica count of a Deployment, and does not create Services, Ingresses, or network policies for the application. An application starting up successfully only proves the process reached a certain state; it does not prove external cluster access is working.

## 4. What Does Kubernetes Own Outside the Process?

### 4.1. Desired State and Running Containers

Deployers describe workloads using resources such as a Deployment. Controllers work to reconcile actual state toward desired state, while the scheduler and kubelet handle scheduling and running the corresponding Pods/containers.

Two situations must be distinguished:

- A failing container inside a Pod can be restarted by the kubelet according to the restart policy applied to that Pod.
- When a Pod is lost or replaced, the workload controller can create a new Pod; the scheduler selects a node for the new Pod when needed.

Spring Cloud Kubernetes does not perform these tasks. A library running inside the application also cannot guarantee availability if the Deployment, node resources, or workload design fail to meet requirements.

### 4.2. Service, DNS, and Routing Capabilities

A Kubernetes Service provides a stable way to access a matching group of endpoints. With a standard Service, DNS helps clients find the Service address, and the cluster networking layer forwards connections to endpoints based on the current configuration.

An application in the same namespace can call:

```text
http://inventory-service:8080/api/stock/SKU-001
```

If the service lives in the `catalog` namespace, a commonly used address is:

```text
http://inventory-service.catalog.svc:8080/api/stock/SKU-001
```

These examples assume cluster DNS is working and the Service exposes port `8080`. The Service port and container port may differ because a Service maps `port` to `targetPort`.

This calling pattern does not require `DiscoveryClient`. A standard HTTP client can use DNS to locate the Service. If using a headless Service or another networking mechanism, resolution and target selection behavior will differ; you should not apply the ClusterIP model verbatim to every Service type.

### 4.3. Configuration Distribution and Identity

Kubernetes stores ConfigMaps and Secrets as API resources. Pods can reference them to receive environment variables or mounted files. Kubernetes also provides ServiceAccount identities and the RBAC mechanism to control API resource access.

Having the resource in the cluster is not enough for the application to use it. The Pod must reference the right resource, the application must read the right source, and any API access must have appropriate permissions.

A Secret does not become secure simply because values in the manifest use base64. Protection also depends on authorization, encryption at rest configuration, distribution methods, and how the application handles sensitive data. Avoid writing Secret values to logs or returning them through management endpoints.

## 5. Where Does Spring Cloud Kubernetes Fit?

Spring Cloud Kubernetes connects Spring applications with Kubernetes' built-in capabilities. The relevant scope in this module includes:

- Bringing Kubernetes service information into Spring Cloud's `DiscoveryClient` model.
- Integrating ConfigMaps and Secrets with application configuration in ways supported by the chosen version and components.
- Coordinating with Spring Cloud LoadBalancer when the application needs client-side destination selection.
- Watching configuration changes with appropriate mechanisms, including Configuration Watcher in architectures that use this component.

This is a list of capabilities to choose from, not a list of components that must all be enabled at once. Dependencies, client implementations, property names, and configuration loading methods must match the project's set of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions. This lesson focuses on responsibility boundaries and therefore does not dictate specific versions or a universal set of starter names for all projects.

### 5.1. `DiscoveryClient` Is an Interface for the Application

`DiscoveryClient` allows code or Spring Cloud components to query services and instances through a common model. When using the Kubernetes integration, that data originates from Kubernetes according to the mechanism of the implementation in use.

Two different access paths can be envisioned:

```text
Path A: HTTP client → DNS → Kubernetes Service → serving endpoint

Path B: Spring Cloud LoadBalancer → Kubernetes-integrated DiscoveryClient
       → instance list → destination selected by client
```

Path B is the model when LoadBalancer is configured to choose among instances provided by discovery. Some integration configurations may target the Service rather than Pod addresses directly, so the actual target must be identified clearly. You should not infer that having Spring Cloud LoadBalancer means requests always go directly to a Pod.

Adding a discovery dependency does not automatically turn every HTTP call into a load-balanced call. The HTTP client, service name resolution mechanism, and Spring Cloud LoadBalancer must be wired together properly.

### 5.2. API and RBAC Are Visible Architectural Costs

An application that only calls a Service via DNS does not need permission to list Pods just to make that call. If switching to API-based service discovery, the component performing discovery must be granted appropriate permissions.

Similarly, receiving a ConfigMap via environment variables does not require the Java process to read ConfigMaps via the API itself. If the integration is configured to read the API, access permissions must be granted to the identity performing the operation. When Configuration Watcher runs separately, watch permissions may belong to the Watcher's ServiceAccount, while the notification-receiving application must be secured according to the chosen connection model.

Required permissions depend on the actual access path: which namespaces, which resource types, whether reading a single resource or listing and watching changes. Do not grant permission to read every Secret in the cluster just to solve a discovery error. Likewise, do not grant `cluster-admin` to an application just to make a `403 Forbidden` error disappear.

## 6. Choosing a Primary Mechanism for Service Discovery and Load Balancing

### 6.1. When Service and DNS Are Sufficient

Suppose `order-service` only needs to call `inventory-service`'s API, does not need to know the instance list, and has no custom instance selection requirements. Configuring the URL with the Service address is usually a sensible choice:

```yaml
inventory:
  base-url: http://inventory-service:8080
```

The application uses a standard HTTP client to call this URL. Kubernetes manages the endpoints behind the Service according to the associated resources and conditions.

The advantage of this approach is that the application depends less on the Kubernetes API and leverages existing service discovery infrastructure. However, load balancing via a Service does not mean every HTTP request is always split evenly across Pods. Long-lived connections, HTTP keep-alive, and connection pools can affect traffic distribution.

### 6.2. When There Is a Reason to Use Spring Cloud LoadBalancer

The Spring Cloud model may be needed when the application uses a unified discovery abstraction, has client-side instance selection policies, or needs to integrate with other Spring Cloud components.

At that point, the deployment team must be able to answer:

1. Where does the instance list come from, and by what mechanism is it updated?
2. Does the client select a Pod address, a Service, or another target?
3. Which Pods are considered eligible to serve, and how does readiness information affect discovery results?
4. Who has permission to read Kubernetes resources, and in which namespaces?
5. When the Kubernetes API is temporarily unreachable, how does the client handle cached data and discovery errors?

Adding a load-balancing layer increases the number of components that must be observed and configured. If the client selects Pods directly, client policies have a different effect than when the client selects a Service and lets cluster networking choose the endpoint. You must determine the exact path before analyzing retries, load distribution, or connection errors.

Retries, timeouts, and circuit breakers also need separate configuration according to the client and libraries used. Discovery does not guarantee these behaviors automatically.

## 7. Configuration: Distributing Data, Loading Values, and Applying Changes

A common mistake is assuming that modifying a ConfigMap immediately makes every bean in the application use the new value. Three steps must be separated:

1. **Distribution:** is the new value delivered to the container's environment or filesystem, or reread by the integration component?
2. **Reloading:** is the configuration source inside the Spring process updated?
3. **Application:** are running beans or resources recreated, rebound, or updated appropriately?

Completing only the first step is not enough to change application behavior.

| Data Delivery Method | What Happens When the Source Changes | What the Application or Deployment Process Must Do |
| --- | --- | --- |
| ConfigMap/Secret via environment variables | Values inside the running process do not automatically change with the source resource | Recreate Pods or roll out when new values should take effect |
| ConfigMap/Secret as a standard volume | Files may update after a delay; mount style and cluster configuration affect behavior | The application still needs a mechanism to reread and apply data |
| File mounted via `subPath` | Does not receive automatic updates like standard ConfigMap/Secret volumes | Plan a redeployment or use a different distribution method |
| Read via Kubernetes configuration integration | Initial load and change detection depend on integration configuration | Choose an appropriate refresh or restart mechanism and identify which beans can apply it |

If a resource is marked immutable, the configuration change workflow must also account for that constraint. Do not use the mutable resource update model to reason about every case.

### 7.1. Example Configuration via Environment Variables

These manifests illustrate how Kubernetes supplies values to Spring Boot without requiring the Java process to read ConfigMaps via the API:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
data:
  max-items: "20"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: order-service
          image: example.invalid/order-service:replace-me
          ports:
            - containerPort: 8080
          env:
            - name: ORDERS_MAXITEMS
              valueFrom:
                configMapKeyRef:
                  name: order-settings
                  key: max-items
```

The image is a placeholder and must be replaced with the application's actual image. The example omits Services, probes, and other deployment settings; its purpose is to show the path of a configuration value. The ConfigMap and Deployment in the example must be created in the same namespace.

Kubernetes takes the `max-items` key and injects it into the `ORDERS_MAXITEMS` environment variable. Spring Boot binds that value to the `orders.max-items` property, provided `OrderProperties` is registered as shown earlier. If the ConfigMap changes from `20` to `30`, the two running Pods do not automatically update their environment variables. The deployment workflow must create new Pods to pick up the new value.

### 7.2. Configuration Watcher Detects Changes; the Application Applies Them

In an architecture using Configuration Watcher, a component monitors selected resources and executes a notification or refresh mechanism matching the configuration. How resources are selected, target applications are discovered, and notifications are delivered must match the version and deployment model.

Even when an event reaches the application, consider:

- Does the property belong to a configuration source the application will reload?
- Does the bean using the value support the chosen refresh or rebinding mechanism?
- Has a value already been copied into a field, cache, or internal structure that still holds the old copy?
- Does the change require closing and recreating resources such as a connection pool?

`@Value` does not guarantee an existing bean will automatically update its value after every type of configuration event. `@RefreshScope` is also not a guarantee that all in-process state will transition safely. Similarly, the `OrderProperties` example above only illustrates value binding and has not designed refresh behavior.

For sensitive configuration or settings affecting resource initialization, a controlled rollout can be more predictable than a hot refresh. Choose refresh when you clearly understand how it applies and how to observe results; choose rollout when a fresh startup lifecycle is needed to guarantee consistent state.

### 7.3. Precedence Is a Configuration System Decision

If the same key appears in multiple sources, the effective value depends on Spring Boot's precedence order and how integrated sources are inserted into the Environment. Do not assume a ConfigMap always beats environment variables or vice versa across all configurations.

When troubleshooting an incorrect value, identify which source actually provides the effective value. Do not expand Kubernetes permissions to solve an issue that actually stems from configuration source precedence.

## 8. Pod Health: Application Signals and Platform Decisions

### 8.1. Distinguishing Startup, Readiness, and Liveness

| Probe | Primary Question | Typical Impact When Failing Beyond Threshold |
| --- | --- | --- |
| Startup | Has the application finished startup sufficiently to begin further checks? | Kubelet may restart the container; while a startup probe protects startup, readiness and liveness wait for startup to succeed |
| Readiness | Is this instance ready to receive traffic through a Service? | The Pod is marked unready; endpoint usage is affected by Service configuration and related mechanisms |
| Liveness | Is the process still in a state where it can continue running usefully? | Kubelet may restart the container |

Readiness failure by itself does not require restarting the container. Liveness failing past its threshold does not mean Kubernetes fixes the bug in code; the platform simply acts according to the probe and restart policy.

Actuator can expose health groups for readiness and liveness when configured, commonly at `/actuator/health/readiness` and `/actuator/health/liveness`. The probe manifest must match the application's actual path, port, and security configuration.

If the management server runs on a separate port, a working management endpoint does not prove the business-serving port is still functioning properly. Probe design must reflect the serving path the operations team wants to protect.

### 8.2. Do Not Bundle Every Dependency into Liveness

If the database goes down temporarily and all Pods fail liveness, the cluster may mass-restart containers without fixing the database. The system also suffers extra startup load, cold caches, and recovery delays.

Liveness should be defined around the survivability of the process itself. Whether to include dependencies in readiness is a business decision: a Pod may still serve part of its API or respond in degraded mode. That decision belongs to application design, while Kubernetes executes according to the received signals.

Spring Cloud Kubernetes does not replace Actuator, kubelet, or probes. The library can provide additional information or integrations, but the responsibility for emitting accurate signals and declaring accurate probes still requires clear design.

## 9. Follow Boundaries to Diagnose Failures

When an incident occurs, start by asking "which layer is responsible for the failing behavior?" and test hypotheses within that layer.

| Symptom | Boundary to Check First | What Not to Conclude Hastily |
| --- | --- | --- |
| Container continuously restarts | Container status, process errors, resource limits, probes, and restart policy | Discovery is broken so another starter must be added |
| Pod runs but receives no requests via Service | Readiness, Service selector, endpoints, ports, and network path | Boot starting successfully means the Service is definitely right |
| DNS call to Service works, but `DiscoveryClient` returns no instances | Discovery configuration, namespaces, API permissions, and implementation filters | The Service is broken because discovery returned nothing |
| API read reports `403 Forbidden` | ServiceAccount identity and RBAC permissions for the exact resource and scope | Cluster-wide admin permissions are needed |
| ConfigMap changed, value in application stays old | Distribution path, reload mechanism, higher-precedence sources, and consuming beans | Kubernetes automatically updates all beans immediately |
| Only some replicas apply new configuration | Rollout status or per-instance refresh notifications | One replica updating means the whole system is synchronized |
| Uneven traffic across Pods | Target selection path, connection pools, long-lived connections, and load-balancing strategy | Adding another load-balancer layer will definitely solve it |

This analysis avoids fixing the wrong layer. For example, a broken Service selector belongs in Kubernetes manifests; enabling DiscoveryClient does not fix the selector. A bean holding an old value belongs to the in-process configuration application path; granting extra watch permissions does not make the bean change state on its own.

## 10. Applying This to an Order System

Suppose the system has `order-service`, `inventory-service`, and a ConfigMap containing the item count limit. You can start from the smallest requirement and add capabilities one by one:

**Initial approach:** Spring Boot runs in a Deployment, receives configuration via environment variables, calls `inventory-service` via Service DNS, and exposes readiness/liveness via Actuator. Kubernetes maintains replicas, routes to endpoints, and runs probes. Changing the item limit is applied via a rollout. This approach does not need Spring Cloud Kubernetes yet.

**When runtime configuration changes are needed:** Choose the configuration integration and change-watching mechanism, identify which values can be refreshed, how refreshes reach every replica, and what access permissions are required. The application must prove the new value affected behavior. A successful watch event is not yet final proof.

**When client-side instance selection policies are needed:** Add Spring Cloud LoadBalancer along with a suitable discovery source, clearly define target addresses and resource read permissions. Measure load distribution, behavior when instances disappear, and the impact of open connections. Do not treat adding a dependency as completing the design.

**When credentials need to be rotated:** Analyze how the Secret reaches the application and how resources using those credentials are recreated. An updated Secret in the cluster does not automatically re-authenticate open connections. You may need refresh with explicit resource close/reopen mechanisms or an application rollout.

At each step, keep a short description: which requirement triggered adding the component, what resources it reads, who grants permissions, and what signals show the system is working properly. If you cannot point to a requirement, you do not yet have a basis to enable another integration.

## 11. Self-Check Your Understanding

### Does a Boot application that can call a Service via DNS need DiscoveryClient?

Not necessarily. Service and DNS already provide an access path. DiscoveryClient makes sense when the application needs Spring Cloud's service discovery model or components built on top of that model.

### Does enabling Spring Cloud Kubernetes automatically create Deployments and Services?

No. Deployment resources are managed by manifests, deployment tools, or corresponding controllers. Integration libraries inside the application do not replace workload declaration and operations.

### Does an updated ConfigMap guarantee every request uses the new value?

No. You must examine the distribution path, reload method, and how beans apply changes. With multiple replicas, you must also verify each instance received and applied the desired state.

### Who decides to restart a container when liveness fails?

Kubelet performs the action based on probe results and the relevant policy. Spring Boot provides the signal on the application side; Spring Cloud Kubernetes is not the restart executor.

### How should you choose Spring Cloud Kubernetes features?

Start from a concrete requirement not yet met by the current deployment approach. Choose only the integration needed, grant least-privilege permissions matching the actual access path, and define how to observe results. Spring Boot manages process behavior, Kubernetes manages the runtime environment, and Spring Cloud Kubernetes bridges the two sides when application requirements call for that connection.