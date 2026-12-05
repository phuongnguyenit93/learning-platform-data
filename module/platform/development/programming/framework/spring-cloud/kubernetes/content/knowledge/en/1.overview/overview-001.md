# What Is Spring Cloud Kubernetes and What Problems Does It Solve?

## Lesson Objectives

After this lesson, you will be able to explain the role of Spring Cloud Kubernetes, distinguish it from Kubernetes' built-in capabilities, and choose the right approach for a Spring application. You will also understand why integrating discovery, configuration, and change tracking always comes with decisions about permissions, application lifecycle, and operability.

This lesson belongs to the **Overview** chapter of the **SPRING_CLOUD_KUBERNETES** module. The scope of the module is integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; as well as practicing RBAC, configuration updates, and Pod health monitoring.

## 1. From a Spring Application to a Kubernetes Environment

Suppose a sales system has two Spring Boot applications:

- `order-service` receives order placement requests.
- `inventory` provides stock information.

When developing locally, `order-service` can call a fixed address such as `http://localhost:8081`. When deployed to Kubernetes, an application typically has multiple Pods. Pods may be replaced when deploying a new version, when a node fails, or when the system scales the number of replicas. A Pod's IP address is therefore not a stable contract to hardcode in source code.

Kubernetes already provides many components to handle this deployment: Services create stable access points, DNS resolves Service names, ConfigMaps and Secrets provide configuration data, and probes help evaluate container health.

However, a Spring application may still need framework-level capabilities:

- Using Spring Cloud's `DiscoveryClient` interface to look up services in Kubernetes.
- Bringing data from ConfigMaps or Secrets into Spring's configuration system through the chosen integration mechanism.
- Using Spring Cloud LoadBalancer when the application needs to decide the target destination on the client side.
- Detecting configuration changes and triggering an appropriate update workflow.
- Providing health information to support operating the integrated components.

**Spring Cloud Kubernetes is a collection of integration components between the Spring Cloud ecosystem and Kubernetes.** It helps Spring applications consume certain resources, service information, and events from Kubernetes through familiar Spring models.

A Spring Boot application can run well on Kubernetes without using Spring Cloud Kubernetes. The starting point should be the application's specific needs, and only then selecting the integration components.

## 2. Distinguishing the Responsibilities of Each Layer

| Component | Primary Responsibility | Example in the Sales System |
| --- | --- | --- |
| Spring Boot | Initialize, configure, and run the Spring application | Run the order-receiving API, expose health endpoints when configured |
| Kubernetes | Orchestrate containers and deployment resources | Manage Deployment, Pod, Service, ConfigMap, Secret, and probes |
| Spring Cloud | Provide abstractions and components for distributed applications | `DiscoveryClient`, Spring Cloud LoadBalancer, corresponding refresh mechanisms |
| Spring Cloud Kubernetes | Integrate Spring Cloud capabilities with Kubernetes | Look up Kubernetes services via a discovery provider, integrate Kubernetes configuration sources |

For example, a Kubernetes Service can route traffic to a service's backends. Spring Cloud LoadBalancer, on the other hand, provides a mechanism to select a target destination within the application process. The two approaches can produce different behavior; you need to understand the actual request path rather than treating them as two names for the same functionality.

Similarly, Spring Cloud Kubernetes does not replace the Deployment controller, does not deploy containers on its own, and does not automatically create an appropriate security policy for the cluster. Those tasks still belong to Kubernetes deployment and operations workflows.

## 3. First Problem: Finding Services When Pods Constantly Change

### 3.1. Using Kubernetes Service and DNS

Within the same namespace, `order-service` can call:

```text
http://inventory/api/stocks/SKU-001
```

Assuming the `inventory` Service exposes HTTP port 80, the application does not need to know how many inventory Pods are running. With the default cluster domain `cluster.local`, a fully qualified name can be:

```text
inventory.team-a.svc.cluster.local
```

Where `team-a` is the Service's namespace. The cluster domain can be configured differently, so you should not assume this full string is valid in every environment.

This is the basic integration approach that usually suffices for internal API calls. The application uses a standard HTTP client; DNS and the Kubernetes networking layer provide the path to the Service.

### 3.2. When Do You Need DiscoveryClient?

`DiscoveryClient` is a Spring Cloud abstraction for querying the list of services or service instances. Spring Cloud Kubernetes provides discovery capabilities based on Kubernetes information according to the chosen implementation and configuration.

Example illustrating lookup in Java code:

```java
import java.net.URI;
import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Service;

@Service
public class InventoryDirectory {

    private final DiscoveryClient discoveryClient;

    public InventoryDirectory(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<URI> inventoryInstances() {
        return discoveryClient.getInstances("inventory").stream()
                .map(instance -> instance.getUri())
                .toList();
    }
}
```

The example requires Java support for `Stream.toList()`, appropriate Spring Cloud libraries, and a configured discovery provider. It only illustrates how to retrieve URIs and does not perform HTTP calls, load balancing, retries, or network error handling.

Discovery is useful when application code or libraries already rely on `DiscoveryClient`, or when the application needs service metadata to make decisions. Conversely, simply calling a Service with a known name does not automatically require application-level discovery.

### 3.3. Decisions to Make Before Enabling Discovery

- **Namespace scope:** does the application only need to see services in its own namespace, or is there a clearly defined cross-namespace requirement?
- **Addresses and ports:** does the service have multiple ports, multiple protocols, or metadata requiring custom selection logic?
- **Data freshness:** how do caching, watch mechanisms, and update timing behave when Pods are added or removed?
- **Resource read permissions:** which Kubernetes resources does the specific implementation need to access?

The instance list is information observed at a point in time. An instance can stop serving immediately after being selected. Therefore, discovery does not eliminate the need for timeouts and error handling when calling services.

## 4. Second Problem: Separating Configuration from the Build

### 4.1. Why Should Configuration Live Outside the Image?

The same version of `order-service` may run in development, testing, and production environments with different values: log levels, business limits, or connection details for other systems. Baking environment values into the image means every configuration change might require rebuilding the image.

Kubernetes provides two commonly used resource types:

| Resource | Typical Purpose | Example |
| --- | --- | --- |
| ConfigMap | Non-sensitive configuration data | Order line-item limits, feature flags, logging configuration |
| Secret | Data requiring strict access management | Passwords, tokens, credentials |

A Secret does not become secure merely because its data is represented in Base64. Data protection also depends on RBAC, encryption at rest, provisioning workflows, and avoiding leaking sensitive data into logs or diagnostic endpoints.

### 4.2. Ways to Bring Configuration into the Application

There are several ways for an application to receive data from ConfigMaps and Secrets:

1. Kubernetes injects values into container environment variables.
2. Kubernetes mounts the data as files; the application reads the files using an appropriate configuration mechanism.
3. A Spring Cloud Kubernetes integration component reads the resources and loads the data into Spring's configuration system, when this approach is supported and enabled for the version in use.

The first two approaches do not require the application to call the Kubernetes API itself to fetch that data. The third approach introduces additional needs for client configuration, access permissions, and policies for when the configuration source is unavailable.

Example of a ConfigMap storing an application configuration file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service-config
  namespace: team-a
data:
  application.yaml: |
    orders:
      max-items: 20
      allow-backorder: false
```

This manifest only creates data in Kubernetes. It does not specify where the Deployment mounts the data, nor does it configure the application to read that data. The name `order-service-config` does not automatically turn the resource into an active configuration source used by the application.

In subsequent hands-on lessons, you must clearly choose a configuration loading mechanism and connect all parts completely: the Kubernetes resource, the source name or location, the loading timing, and how the application binds values into Java code.

### 4.3. Consistency and Precedence

A configuration key may simultaneously appear in a file packaged with the application, an external file, an environment variable, and an additional configuration source. Before operating, you need to determine which source has higher precedence in the actual configuration of the version being used.

For example, a ConfigMap contains `orders.max-items=20`, but a higher-precedence source sets the value to `50`. Modifying the ConfigMap does not guarantee the effective value will become `20`.

For required configuration, you must decide whether the application should fail to start when the source cannot be read or use a fallback value. Missing passwords or critical system addresses should not be masked by an inappropriate default value.

## 5. Third Problem: Client-Side Load Balancing

Spring Cloud LoadBalancer provides client-side destination selection capabilities. When combined with discovery or an appropriate instance source, the application can use a logical service name instead of hardcoding target addresses.

Illustrative example with `RestTemplate`:

```java
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration
public class HttpClientConfiguration {

    @Bean
    @LoadBalanced
    RestTemplate inventoryRestTemplate() {
        return new RestTemplate();
    }
}
```

Then, calling code can use:

```java
String url = "http://inventory/api/stocks/SKU-001";
String response = inventoryRestTemplate.getForObject(url, String.class);
```

A `RestTemplate` bean annotated with `@LoadBalanced` requires Spring Cloud LoadBalancer and a properly configured instance provider. In this case, `inventory` is treated as the logical service name for the load balancing mechanism. The example does not yet configure timeouts or other production settings.

The same URL string can appear in two different paths:

```text
Standard HTTP client
  -> DNS resolves inventory
  -> Service address
  -> backend routed by Kubernetes networking layer

HTTP client with LoadBalancer integration
  -> processes service ID inventory
  -> retrieves target list per configuration
  -> selects target then sends request
```

The target chosen by the load balancer may correspond to workload endpoints or the Service address, depending on mode and implementation. You should not claim that enabling Spring Cloud LoadBalancer always sends requests directly to a Pod.

Before adding this mechanism, identify what needs to be achieved: compatibility with existing abstractions, selecting targets by metadata, or a client-side selection policy. If the only need is calling a stable Service, Kubernetes Service and DNS may already be enough.

Load balancing also does not replace timeouts, circuit breakers, or retry correctness. In particular, automatically retrying an order creation operation can cause side effects if the API does not guarantee idempotency.

## 6. Fourth Problem: Reacting When Configuration Changes

### 6.1. Saving New Configuration Does Not Mean the Application Uses the New Value

A configuration change typically goes through multiple steps:

```text
Modify ConfigMap or Secret
  -> watcher component detects change
  -> application receives update signal
  -> configuration source is reloaded per configured mechanism
  -> objects using the configuration receive or apply the new value
```

If even one step does not work, the application may continue using the old value.

For example, a bean reads a configuration value once in its constructor and stores it in a field. Even when the configuration data has been reloaded, that field does not change on its own without an appropriate mechanism to update or recreate the bean.

### 6.2. What Role Does Configuration Watcher Play?

Configuration Watcher is the component that monitors configuration changes in the Spring Cloud Kubernetes ecosystem. Depending on the version and deployment approach, it can send signals to the application or coordinate with a supported update notification mechanism.

The Watcher must be configured to know which resources to monitor, which applications are involved, and which notification mechanism to use. Deploying the Watcher alone does not guarantee that every ConfigMap, Secret, or application will be updated automatically.

A complete design needs to answer:

- Which resources are monitored and in which namespaces?
- Which applications or instances must receive notifications?
- How is the notification endpoint or channel secured?
- Which property groups can be dynamically applied safely?
- How do you verify that replicas are using the same configuration version?

You should not publicly expose the refresh endpoint merely to make configuration updates more convenient. Configuration update privileges can alter application behavior and must be restricted accordingly.

### 6.3. Refresh or Rollout?

| Scenario | Approach to Consider |
| --- | --- |
| Business flags designed to be read dynamically | Refresh with verified binding and bean lifecycle mechanisms |
| Information read once by a library at initialization | Recreate the component via a library-supported mechanism or restart |
| Changing connection pool passwords | Plan credential updates and recreate connections appropriately |
| Configuration injected into environment variables | Recreate Pods or roll out so the process receives new values |
| Need synchronized change control across a deployment | Rollout with status monitoring and a rollback plan |

For data mounted as files, Kubernetes can update file contents through volume synchronization, but the application still needs to know how to reread them. You should not assume file changes will automatically update beans; some mount options such as `subPath` also have different update behavior.

Refresh is an operational capability that must be designed and verified. For many systems, a controlled rollout is an easier option to observe, even though applying it takes longer than dynamic updates.

## 7. RBAC: What Is the Application Allowed to See?

If a component calls the Kubernetes API, it needs an identity and appropriate permissions. In a cluster, applications typically use a ServiceAccount, while RBAC defines the actions that identity is permitted to perform.

The main components include:

- **ServiceAccount:** the workload's identity.
- **Role:** a set of permissions within a single namespace.
- **RoleBinding:** assigns a Role to an identity.
- **ClusterRole and ClusterRoleBinding:** serve broader permission needs; cluster-wide permissions should not be used just because configuration is faster.

The example below only illustrates permission to read a specifically named ConfigMap using the `get` verb:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-service-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
```

For the workload to use this identity, the Deployment's Pod template must specify:

```yaml
spec:
  template:
    spec:
      serviceAccountName: order-service
```

The snippet above is an excerpt of a Deployment, not a complete deployment manifest.

The illustrative Role is not sufficient for a discovery client or watcher that needs `list` or `watch`, and it does not grant permission to read Secrets. Actual permissions must match the API calls made by the enabled components; restricting resources by name must also match how the client queries them.

The practical principle is to start from the smallest scope, identify required permissions, and expand with justification. Do not grant `cluster-admin` to a business application as a quick fix for a `403 Forbidden` error.

If an application only calls Services via DNS and receives configuration from environment variables or volumes, it may not need to call the Kubernetes API. This is an important reason to select features based on need rather than enabling all integrations.

## 8. Pod Health and Observability

### 8.1. Distinguishing Probe Types

| Probe | Question Answered | Impact When Consistently Failing per Configuration |
| --- | --- | --- |
| Startup | Has the application passed the startup phase? | The container may be restarted; liveness and readiness wait for startup to succeed when a startup probe is present |
| Readiness | Is this instance ready to receive traffic? | The Pod is marked unready; it is typically removed from Service traffic routing |
| Liveness | Is the process still in a state where it should keep running? | The container is restarted |

Spring Boot Actuator can provide health endpoints and probe health groups when appropriately configured. Spring Cloud Kubernetes can add information or health contributors related to the integrations in use, but probe configuration must still be done on the Kubernetes side.

Example of a partial container configuration, assuming Actuator already provides probe endpoints on the same HTTP port 8080:

```yaml
ports:
  - name: http
    containerPort: 8080
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  initialDelaySeconds: 5
  periodSeconds: 5
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  initialDelaySeconds: 15
  periodSeconds: 10
```

Timing parameters are for illustration only. Slow-starting applications may need a startup probe and appropriate thresholds. If Actuator uses a separate management port, the check configuration must be adjusted to accurately reflect the application's ability to serve.

### 8.2. Do Not Turn an External Outage into a Restart Loop

Suppose the Kubernetes API is temporarily unreachable, yet `order-service` can still serve requests using its already-loaded configuration. If this API status is mechanically included in liveness, multiple containers could be restarted simultaneously without resolving the root cause.

Similarly, readiness needs to reflect actual ability to receive traffic. Including every dependent service in readiness can cause an outage to cascade and remove all replicas from the serving path.

When enabling integrations, you should observe at least:

- Authentication or authorization errors when calling the Kubernetes API.
- Configuration load time and the effective configuration version represented safely.
- The number of instances or call targets visible to the application.
- The latest refresh notification and its application result across replicas.
- Readiness, liveness, restart count, and service call latency.

Do not log Secret values to prove that configuration was loaded. You can log a successful load status or a configuration version identifier that contains no sensitive data.

## 9. An Illustrative Architecture and Two Deployment Options

```mermaid
flowchart LR
    U[Client] --> O[order-service]
    O --> S[Service inventory]
    S --> P1[Inventory Pod 1]
    S --> P2[Inventory Pod 2]
    CM[ConfigMap and Secret] --> API[Kubernetes API]
    API -. Config source if API read is chosen .-> O
    API -. Discovery data if enabled .-> O
    API --> W[Configuration Watcher if deployed]
    W -. Update signal as configured .-> O
```

The diagram illustrates the business call path through a Service and optional API integrations. If the application uses a load balancer that selects endpoints directly, the request path may differ from the Service branch shown in the diagram. The API-read arrows describe information flow and do not imply that all connections are proactively pushed from the API Server to the application.

### Option A: Use Core Kubernetes Capabilities

`order-service` calls `http://inventory`, receives configuration via environment variables or volumes, and applies changes through controlled rollouts. Spring Boot Actuator provides health endpoints for Kubernetes to check.

This option fits when there is no need for discovery abstractions in source code or dynamic refresh. The application has fewer integration components to configure and fewer reasons to access the Kubernetes API.

### Option B: Add Spring Cloud Kubernetes as Needed

The application uses `DiscoveryClient`, integrated configuration sources, or Spring Cloud LoadBalancer according to defined requirements. Configuration Watcher is added when there is a clear dynamic configuration update design. ServiceAccounts are granted permissions scoped strictly to their workload needs.

This option fits when the application-level value is clear, such as when a system already uses `DiscoveryClient` or needs a notification-driven configuration update flow. In return, the development team must manage additional dependencies, API permissions, behavior during API failures, and update mechanisms across multiple replicas.

The two options can be combined partially. For example, an application can receive configuration via volumes while using discovery; or read configuration via the API while still calling services using standard DNS.

## 10. Which Feature Should You Choose for a Specific Requirement?

| Requirement | Suitable Starting Point | Questions Before Adding Integration |
| --- | --- | --- |
| Call an internal API with a stable name | Kubernetes Service and DNS | Do we need `DiscoveryClient` or metadata inside the application? |
| Reuse code that depends on `DiscoveryClient` | Spring Cloud Kubernetes discovery | Which namespaces, ports, and read permissions are needed? |
| Separate configuration from the image | ConfigMap or Secret via environment, file, or integrated source | How does the application load data and which source has precedence? |
| Select targets on the client side | Spring Cloud LoadBalancer when clearly required | Is the target a Service or endpoint, and what happens when no instances exist? |
| Apply configuration without waiting for a rollout | Refresh design, optionally using Configuration Watcher | Which beans support updates and how do we confirm replicas applied them? |
| Remove failing Pods from the serving flow | Readiness probe | Does this check accurately reflect readiness to serve? |
| Handle a stuck process | Appropriate liveness probe | Will restarting the container resolve this state? |

Choosing a feature also means choosing how to verify its value. For example, if enabling discovery to adapt during scaling, you need to observe the target list changing and how calls handle inactive instances. Simply seeing the application start up successfully does not prove the integration works correctly.

## 11. Common Misconceptions

**"Running Spring Boot in Kubernetes requires installing Spring Cloud Kubernetes."** There is no such requirement. Only add components that solve a concrete application need.

**"Discovery replaces cluster DNS."** DNS remains Kubernetes' name resolution mechanism. Discovery provides a way for Spring Cloud applications to query service information.

**"Adding LoadBalancer lets you remove the Service and ignore networking."** The path depends on configuration and implementation; network policies, timeouts, and target reachability remain decisive.

**"Editing a ConfigMap immediately updates every bean with the new value."** You must distinguish resource changes, reloading configuration sources, and applying values to running objects. Each step can have its own latency or constraints.

**"Secrets are encrypted because their content looks like Base64."** Base64 is a data representation format, not a confidentiality guarantee. Access must be controlled and data protected across its entire lifecycle.

**"Granting broad permissions makes the integration more reliable."** Broad permissions increase the scope of accessible data and operations. Permissions must be defined for the exact resources, verbs, and namespaces needed.

**"A health endpoint returning UP guarantees business requests will succeed."** Health is a signal defined by configured checks. It does not prove every processing path, dataset, and dependent service is functioning properly.

## 12. Preparing for the Next Hands-On Lessons

Before starting detailed configuration, document the following decisions for the sample application:

1. Compatible versions of Java, Spring Boot, Spring Cloud, and Spring Cloud Kubernetes; dependencies managed via an appropriate BOM rather than mixing arbitrary versions.
2. The Kubernetes client implementation or discovery mechanism chosen for the release in use; do not add multiple starters with overlapping roles without reason.
3. The namespace running the application and the ServiceAccount the Pod actually uses.
4. How `inventory` is called: standard DNS or a client with LoadBalancer integration.
5. How ConfigMaps and Secrets are received; behavior when data is missing and configuration source precedence.
6. How changes are applied: rollout, controlled refresh, or a library-supported mechanism.
7. Probes, logs, and observability signals sufficient to detect API permission, discovery, and configuration update errors.

Starter names, configuration properties, configuration source declarations, and reload features can differ across release generations. The code snippets in this lesson explain the role of each component; assembling a runnable application requires a consistent set of versions and corresponding concrete configuration.

## 13. Self-Check Your Understanding

**Question 1: `order-service` only needs to call `inventory` in the same namespace. Is it mandatory to enable discovery?**

No. You can start with a Kubernetes Service and DNS. Discovery is only needed when the application needs to consume service information or abstractions at the Spring Cloud level.

**Question 2: The ConfigMap was updated, but the application still reads the old value. Can we conclude the Watcher is broken?**

Not yet. You need to verify whether the application actually uses that ConfigMap, whether another source overrides the value, whether the notification arrived, whether the configuration source was reloaded, and whether the consuming object supports updates.

**Question 3: Is granting `get` permission on a ConfigMap enough for all integrations?**

No. Discovery and the watcher may require different resources and verbs. Permissions must match the behavior of the component and release in use, rather than generalizing from an illustrative manifest.

**Question 4: If a dependent system temporarily fails, should liveness always fail?**

No. You must consider whether restarting the process resolves the failure or merely causes additional disruption. Readiness and liveness serve different operational decisions.

**Question 5: Where does Spring Cloud Kubernetes provide the greatest value?**

In connecting familiar Spring Cloud models with Kubernetes services and configuration when the application genuinely needs that integration. Its value depends on clearly designed requirements, access permissions, and operational practices.

## Conclusion

Spring Cloud Kubernetes helps Spring applications access discovery, configuration, and several Kubernetes integration mechanisms within the Spring Cloud ecosystem. When combined with Spring Cloud LoadBalancer, Configuration Watcher, RBAC, and appropriate health signals, it supports building controlled operational workflows.

To make the right choices, start from Kubernetes' built-in capabilities, identify application-level needs, and add components incrementally. Every integration needs clear data sources, least-privilege permissions, defined failure behavior, and a way to verify results on running Pods.
