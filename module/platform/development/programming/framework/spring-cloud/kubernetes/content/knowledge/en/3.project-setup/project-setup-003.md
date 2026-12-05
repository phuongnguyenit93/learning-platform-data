# Starters by Capability and Kubernetes Client Type

## 1. What Problem Do Starters Solve?

When creating a Spring application for Kubernetes, adding an "all" dependency might get the project running quickly, yet makes it hard to know which features are active, what RBAC permissions are required, and which client the application depends on. A safer approach is to start from actual requirements:

- Does the application need to discover Services or simply call DNS?
- Does configuration come from files, ConfigMaps, Secrets, or another system?
- Is client-side Spring Cloud LoadBalancer needed?
- Does configuration need to update when Kubernetes resources change?
- Which component calls the Kubernetes API directly?
- Are the Spring Boot, Spring Cloud, and Spring Cloud Kubernetes lines compatible?
- Is the starter selecting Fabric8 or Kubernetes Java Client?

In the **Spring Cloud Kubernetes** module, starters serve as the bridge between a Spring application and Kubernetes. A starter typically brings in auto-configuration, integration code, and a Kubernetes client. It may cause the application to automatically create a `DiscoveryClient` bean, configuration sources, or a watch mechanism, but it does not automatically guarantee that the application has RBAC permissions or that the feature is necessary for deployment.

The same goal can be achieved in multiple ways:

```text
Call a fixed Service
    -> URL/DNS + HTTP client
    -> Kubernetes starter not strictly needed

Dynamic discovery
    -> discovery starter
    -> Kubernetes client
    -> Service/EndpointSlice -> ServiceInstance

Kubernetes configuration
    -> config starter
    -> Kubernetes client or mounted file
    -> ConfigMap/Secret -> Spring Environment
```

The goal of choosing a starter is to enable the exact required capability with explainable dependencies, permissions, and runtime behavior.

## 2. Three Layers to Separate During Project Initialization

An initial setup typically has three layers:

1. **Spring foundation:** Spring Boot, Actuator, Web, configuration, and lifecycle.
2. **Spring Cloud Kubernetes capability:** discovery, config, load balancer, or watcher.
3. **Kubernetes client:** the library executing calls to the API server.

You can picture it as:

```text
Spring Boot application
        |
        v
Spring Cloud Kubernetes integration
        |
        v
Kubernetes client implementation
        |
        v
Kubernetes API server
```

The starter in the second layer usually determines the third layer. Do not add two starter families using different clients for the same capability simultaneously unless you understand how auto-configuration selects beans. Both clients may end up on the classpath and cause confusion over transport, configuration, exceptions, and active beans.

The version set is also part of the design. Spring Boot, the Spring Cloud release train, and Spring Cloud Kubernetes must all fall within your project's compatibility matrix. Artifact names or configuration mechanisms can change across major/minor lines. Therefore, dependency examples must be verified against the BOM and documentation of your exact project version before applying them.

## 3. Starters by Capability

### 3.1. Discovery

The discovery starter is used when an application needs to retrieve instance lists from Kubernetes via the `DiscoveryClient` abstraction. It is better than writing custom API-calling code whenever a Spring Cloud component already expects `ServiceInstance`.

A dependency in the Kubernetes client family may be named like:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-kubernetes-client-discovery</artifactId>
</dependency>
```

Artifact names in examples must be checked against the release train in use. Some lines provide variants for a different client or an aggregate starter.

Discovery typically requires understanding:

- Which Services are allowed to be visible?
- Which namespaces are scanned?
- Is the backend a ClusterIP or individual Pod addresses?
- Are unready endpoints excluded from the list?
- Is data fetched by polling, list/watch, or some cache?
- Does it need to read Services, EndpointSlices, Endpoints, Pods, or other metadata?

If the application only calls a URL like `http://inventory-service:8080`, the discovery starter may be an unnecessary dependency. Kubernetes Services and DNS already provide stable names. Discovery adds value when the application needs an instance list, dynamic selection, metadata, or integration with Spring Cloud abstractions.

### 3.2. ConfigMap and Secret

The config starter feeds configuration data from Kubernetes into Spring's `Environment`. Depending on configuration, the source can be ConfigMaps, Secrets, or mounted resources.

Illustrative example in the Kubernetes client family:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

The config starter does not mean every application property changes automatically when a ConfigMap changes. Separate the steps:

```text
ConfigMap/Secret changes
    -> client or volume receives new value
    -> Spring Environment is reloaded
    -> refresh-capable beans are updated
    -> connection pool/HTTP client applies its own policy
```

If configuration is only needed at startup, a controlled rollout is usually easier to test than dynamic refresh. If a Secret is mounted as a file, the application can read the file without needing API permissions to read Secrets, though file permissions, update latency, and value application must still be handled.

The config starter may need `get/list/watch` on ConfigMaps or Secrets depending on the mode. Do not grant `list secrets` just because an application has a single secret value; determine the actual resources and verbs required.

### 3.3. Spring Cloud LoadBalancer

LoadBalancer is not a Kubernetes client. It selects an instance from a list provided by `DiscoveryClient` or another source.

When using client-side load balancing, the dependency typically sits at the Spring Cloud LoadBalancer layer:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-loadbalancer</artifactId>
</dependency>
```

The full flow can look like:

```text
Application needs to call inventory-service
    -> DiscoveryClient retrieves ServiceInstance
    -> Spring Cloud LoadBalancer selects an instance
    -> HTTP client sends request
```

If the application only calls the Service's ClusterIP, Kubernetes still distributes traffic at the platform layer. If LoadBalancer selects individual Pod addresses, the application is participating in client-side load balancing. Determine whether the two layers are targeting the same destination type or stacking policies.

LoadBalancer does not supply the instance list by itself. If you enable LoadBalancer without a `DiscoveryClient` or suitable service instance supplier, calls may not behave as expected. You also need to check timeouts, connection pools, and retries to avoid duplicating a business request.

### 3.4. Configuration Watcher

Configuration Watcher is a component that watches for configuration changes and triggers update flows for Spring applications. It does not turn every bean into a refreshable bean, nor does it solve rollback on its own.

A design with a watcher typically involves two workloads:

```text
Watcher
  |-- reads/watches ConfigMap or Secret with a dedicated ServiceAccount
  '-- sends refresh notification

Spring Application
  |-- receives notification
  |-- reloads source if needed
  '-- applies to update-capable beans
```

Before adding a watcher, answer:

- Is the change source a ConfigMap, Secret, or something else?
- Which namespaces does the watcher need to read?
- Over which channel does the application receive notifications, and how is it authenticated?
- Does the application reload values itself or does the watcher push them?
- Which beans support safe refresh?
- When a notification is missed, what is the convergence or re-refresh mechanism?
- When a Secret changes, do open connections need to be re-initialized?

If the application only needs configuration at startup time, a watcher adds components and permissions without clear benefit. If dynamic changes are required, test the entire path from configuration source to running behavior.

## 4. Two Kubernetes Client Families

### 4.1. Fabric8 Kubernetes Client

Fabric8 is a popular client in the Java/Kubernetes ecosystem. It provides resource models, a fluent API, and watch/informer mechanisms depending on library version.

When a project uses the Fabric8 starter family, artifact names typically include `fabric8` or a corresponding suffix in the Spring Cloud Kubernetes line. General example:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-kubernetes-fabric8-discovery</artifactId>
</dependency>
```

This is a naming pattern guide, not a value to copy without checking the BOM. Verify:

- Does the artifact exist in the chosen release train?
- Does the starter pull in the right discovery or config module?
- Which BOM manages the Fabric8 version?
- Are namespace, master URL, token, and TLS configurations compatible?
- Do auto-configured beans conflict with another client on the classpath?

### 4.2. Kubernetes Java Client

Kubernetes Java Client is the Java client maintained by the Kubernetes community, providing OpenAPI-based resource models and operations. Some Spring Cloud Kubernetes lines offer starters based on this client.

Artifact names typically contain `client` instead of `fabric8`, following the pattern:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-kubernetes-client-discovery</artifactId>
</dependency>
```

In per-line naming conventions, `client` may denote the Kubernetes Java Client family; inspect the dependency tree or version documentation to be certain. Do not infer the client type solely from part of an artifact name if your release train uses a different convention.

Kubernetes Java Client generally has different models and exceptions from Fabric8. Custom code written directly against one client cannot switch client families just by swapping a dependency and expecting identical APIs. If you rely on Spring Cloud Kubernetes abstractions, switching clients may have less impact, but you still need to test auto-configuration, permissions, watches, timeouts, and error handling.

### 4.3. Do Not Mix Two Clients Unintentionally

Selection-level comparison table:

| Criterion | Fabric8 | Kubernetes Java Client |
|---|---|---|
| Java API | Fluent API and library-specific models | OpenAPI-based client API/models |
| Starter integration | Choose the Fabric8 variant of the release train if available | Choose the corresponding client variant of the release train |
| Custom code | Depends directly on Fabric8 APIs | Depends directly on Java Client APIs |
| Watch/informer | Fabric8 mechanisms and event types | Java Client mechanisms and event types |
| When switching clients | May require updating code, configuration, and tests | May require updating code, configuration, and tests |
| How to reduce coupling | Use DiscoveryClient/config abstractions | Use DiscoveryClient/config abstractions |

An application should pick one client family as the foundation for integration features. If another library mandates the other client, verify versions, classpath, and beans before going to production. Consider splitting responsibilities into a separate workload if the two libraries should not coexist in one process.

## 5. Choosing Starters via a Needs Matrix

| Need | Starter to Consider | Need Kubernetes API inside Pod? |
|---|---|---|
| Call fixed Service | Web/HTTP client and configured URL | Not necessarily |
| Dynamic discovery | Discovery starter for chosen client | Usually yes |
| Read ConfigMap at startup | Config starter or file mount | Possibly yes or no |
| Read Secret at startup | Config/Secret integration or Secret mount | Possibly yes or no |
| Client-side instance selection | Spring Cloud LoadBalancer + instance source | Depends on discovery source |
| Watch configuration changes | Configuration Watcher and refresh mechanism | Watcher usually yes |
| Pod health checks | Actuator + probes | No API access needed just for kubelet probes |
| Manage Kubernetes resources | Dedicated client/controller | Yes, with broader permissions |

Do not treat the "possibly" column as the default. Trace the data flow: who reads the resource, via which method, and where the data is consumed.

## 6. Starter Dependency Sets by Scenario

### Scenario A: Calling a Service via DNS

`order-service` calls `inventory-service` via a configured URL:

```text
order-service
    -> http://inventory-service.shop.svc:8080
```

The minimal set may include only Spring Boot Web/HTTP client, Actuator if health endpoints are needed, and standard config sources. Do not add a discovery starter simply because the app runs on Kubernetes.

Advantages:

- Fewer dependencies.
- No RBAC needed to read Services or EndpointSlices for this call.
- Easy-to-reason-about behavior: DNS, Service, endpoints, network, and HTTP.

### Scenario B: Dynamic Discovery and Client-Side Load Balancing

The application needs an instance list to choose by metadata or client-side strategy:

```text
Discovery starter matching the client family
+ Spring Cloud LoadBalancer
+ Integrated HTTP client
```

Verify what host, port, scheme, and metadata the discovery backend provides. If an EndpointSlice contains multiple ports or Service types, the mapping to `ServiceInstance` must be clearly defined.

RBAC is needed to read the proper resources. The discovery cache must tolerate EndpointSlice changes and watch reconnects. Retries must align with operation idempotency.

### Scenario C: Configuration from ConfigMap/Secret

The application needs to read configuration managed by Kubernetes:

```text
Config starter matching the client family
+ Spring config source
+ Actuator/refresh if refresh is truly needed
```

If using volume mounts, you can replace the Config starter with an appropriate file/config import mechanism. That can reduce Pod API permissions, though update latency and reload behavior must be tested.

Secrets should be separated from ConfigMaps in permission reviews. Never log the `Environment` after loading just for a "quick check."

### Scenario D: Centralized Watcher

Multiple applications need the same change-detection mechanism:

```text
Configuration Watcher
+ Dedicated ServiceAccount/Role
+ Notification mechanism
+ Refresh-capable application
```

Correctness depends on both the watcher and the application. Receiving a notification does not mean beans have applied the new value. Expose metrics for detection, dispatch, receipt, and application.

## 7. Managing Dependencies with a BOM

Do not manually pin scattered versions for every Spring Cloud Kubernetes, Spring Cloud LoadBalancer, and Kubernetes client starter. Projects should use a BOM or dependency management supported by the release train:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>...</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`...` is a placeholder to replace with a version compatible with your project's Spring Boot version; it is not an executable value. Then declare starters without repeating versions when the BOM manages them.

When encountering startup errors or `NoSuchMethodError`, check:

- Are Spring Boot and the Spring Cloud release train within the compatibility matrix?
- Are two versions of the Kubernetes client pulled in by different dependencies?
- Is a transitive version overridden in a way the BOM did not expect?
- Which beans is auto-configuration creating?
- Did a property change its name or semantics between versions?

The dependency tree is a useful investigative tool, and checking it should be part of your project's build pipeline at the right stage. This lesson only describes how to reason about starter selection; do not treat an illustrative artifact name as guaranteed across all versions.

## 8. Configuration and Profiles Outside the Cluster

In a local environment, the application may not run inside a Pod. The client might use kubeconfig, the current context, or a custom configuration. Local account permissions are usually broader than a production ServiceAccount, so local tests are insufficient to verify RBAC.

Separate profiles:

```text
local
  -> mock, containerized Kubernetes, or restricted kubeconfig

cluster
  -> in-cluster API server, ServiceAccount, CA, and production RBAC
```

Never bake a personal kubeconfig into a container image. Never commit tokens or Secrets to the repository. When using a `local` profile to test ConfigMap/Discovery, document what is actually being verified and what can only be verified inside a cluster.

If the application can run without the Kubernetes API locally yet requires API calls in the cluster, test both startup paths. API server errors should not trigger endless liveness probe restarts if that feature can rely on caches or previously supplied values.

## 9. Signs of Choosing the Wrong Starter

| Symptom | Possible Cause | Remediation |
|---|---|---|
| No `DiscoveryClient` bean | Missing discovery starter, wrong client variant, or auto-configuration disabled | Check capability and client type |
| App resolves DNS fine yet discovery is empty | Discovery unnecessary, or missing RBAC/cache/namespace | Compare needs against Service/DNS |
| `403` when reading EndpointSlice | Role missing API group/resource/verb or wrong binding | Check ServiceAccount and RoleBinding |
| `NoSuchMethodError` | BOM mismatch or mixed client versions | Align release train and dependency management |
| ConfigMap changes yet bean stays unchanged | Missing refresh or bean does not support updates | Redesign the config application chain |
| Multiple client beans present | Mixing Fabric8 and Kubernetes Java Client or another library | Keep one client family for integration duties |
| Pod health is good yet requests fail | Readiness does not reflect business preconditions or Service error | Check endpoints, ports, network, and dependencies |

Do not fix errors by adding more umbrella starters. Identify which capability is missing, which client is in use, and which Kubernetes request is failing.

## 10. Project Setup Checklist

Before finalizing `pom.xml` or `build.gradle`, answer:

- Does the application need the Kubernetes API or only Service/DNS?
- Which features must be enabled: discovery, config, load balancer, or watcher?
- Which starters match the exact release train?
- Is the starter selecting Fabric8 or Kubernetes Java Client?
- Is a single BOM managing related versions?
- Does any dependency pull a second client family onto the classpath?
- Does the application need to read Services, EndpointSlices, ConfigMaps, Secrets, or Pods?
- What are the minimal Role and RoleBinding for the ServiceAccount?
- Is configuration read at startup or does it require dynamic refresh?
- Does LoadBalancer select ClusterIP or individual instance addresses?
- How do retries and connection pools interact with endpoint changes?
- Is the local profile masking production RBAC errors?
- Do Actuator probes distinguish startup, liveness, and readiness?

A good starter solves an identified need, belongs to a supported version matrix, and has clear operational permissions. With Spring Cloud Kubernetes, starter decisions are simultaneously decisions about discovery, configuration sources, Kubernetes client choice, RBAC, and how the application responds when the control plane is temporarily unavailable.
