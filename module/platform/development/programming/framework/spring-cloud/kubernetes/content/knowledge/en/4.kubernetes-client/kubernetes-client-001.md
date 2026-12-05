# Fabric8 Kubernetes Client and Kubernetes Java Client

A Spring application running in Kubernetes sometimes needs to read a ConfigMap, watch a Secret, discover Services, inspect Pods, or perform a controlled administrative task. To interact with the Kubernetes API from Java, two common options are **Fabric8 Kubernetes Client** and the Kubernetes-maintained **Kubernetes Java Client**. Both are client libraries; they do not replace the API server, RBAC, or cluster networking.

This lesson belongs to the **Kubernetes client** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module covers integrating Spring applications with Kubernetes via `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, while also practicing RBAC and Pod health monitoring. Understanding the difference between the two clients helps you pick the right library for each path instead of adding both to a project out of habit.

The objectives of this lesson are:

- distinguish the API model and programming style of Fabric8 from Kubernetes Java Client;
- understand how a client obtains its identity, namespace, and API endpoint;
- design least-privilege RBAC permissions for get, list, and watch;
- choose a client based on the Spring application's needs;
- avoid pitfalls such as blocking the event loop, leaving watches unclosed, retrying infinitely, or using an overly broad admin client on the request path.

## 1. Where Does the Java Client Sit in the Architecture?

A request from an application to Kubernetes typically passes through the following layers:

```mermaid
flowchart LR
    A[Spring bean or Spring Cloud Kubernetes] --> C[Java client]
    C --> T[HTTP transport and serialization]
    T --> API[Kubernetes API server]
    API --> AUTH[Authentication]
    API --> RBAC[Authorization / RBAC]
    API --> STORE[Cluster state]
    API --> T
    T --> C
    C --> A
```

The client is responsible for building requests, encoding/decoding models, managing connections, and exposing a Java API. The API server authenticates the identity and checks permissions. If the ServiceAccount is not permitted to read a ConfigMap, switching from Fabric8 to Kubernetes Java Client will not automatically fix the `Forbidden` error.

Spring applications commonly encounter three types of paths:

| Path | Data | Where the client may be involved |
|---|---|---|
| Configuration | ConfigMap, Secret | Configuration loader reads the API or uses volume mounts |
| Discovery | Service, Endpoints, EndpointSlice | `DiscoveryClient` fetches data and creates `ServiceInstance` objects |
| Watching | Resource watches, change events | Configuration Watcher or a custom watching bean |

If Kubernetes already mounts a ConfigMap as a file and the application only reads that file, there is no need to add a Java client to read the same ConfigMap over the API. A client should only be introduced when the application genuinely needs to communicate with the API server.

## 2. What Is Fabric8 Kubernetes Client?

Fabric8 provides a Java client with a fluent API for Kubernetes resources. A single client object typically serves as the entry point to operate on many resource types, select a namespace, invoke CRUD operations, or establish watches.

Example of reading a ConfigMap in a namespace:

```java
try (KubernetesClient client = new KubernetesClientBuilder().build()) {
    ConfigMap configMap = client.configMaps()
            .inNamespace("shop")
            .withName("catalog-settings")
            .get();

    if (configMap != null) {
        String yaml = configMap.getData().get("application.yaml");
        // Convert yaml into a property source according to the application design.
    }
}
```

Package names, builders, and models may change across major versions; this illustrative example focuses on the fluent API concept. Reading typically follows the pattern: select resource -> select namespace -> select name -> perform operation.

### Common Characteristics

- Fluent API that closely mirrors Kubernetes resource structure.
- Supports many resource types and custom resources in a uniform way.
- Provides watch mechanisms and utilities for working with events or resource lifecycles.
- Can be configured from kubeconfig, environment variables, or in-cluster information depending on the runtime.
- Suitable for applications that need to work with multiple resources without manually wiring individual API classes.

A fluent API is easy to read, but that does not mean requests are synchronous or asynchronous in all cases. A `.get()` call may wait on an HTTP response. In a reactive application, you must know whether the API being called blocks and isolate it if necessary.

## 3. What Is Kubernetes Java Client?

Kubernetes Java Client is the Java client generated from the Kubernetes/OpenAPI specification along with supporting components maintained by the Kubernetes project. The client exposes Java APIs organized by resource group, such as APIs for Core V1, Apps V1, or Discovery V1. This model surfaces the operations and models corresponding to the Kubernetes API more explicitly.

High-level example of reading a ConfigMap:

```java
ApiClient apiClient = ClientBuilder.cluster().build();
Configuration.setDefaultApiClient(apiClient);

CoreV1Api coreApi = new CoreV1Api(apiClient);
V1ConfigMap configMap = coreApi.readNamespacedConfigMap(
        "catalog-settings",
        "shop"
).execute();

if (configMap != null && configMap.getData() != null) {
    String yaml = configMap.getData().get("application.yaml");
}
```

Operation signatures and invocation styles may vary by client version. The key takeaway is that the application explicitly chooses an API class and operation, then calls the API server through `ApiClient`.

### Common Characteristics

- API closely follows Kubernetes endpoint groups and models.
- Easy to map a Java operation directly to the corresponding API documentation.
- Useful when fine-grained control over requests, models, or API versions is required.
- Can generate or build clients for Kubernetes APIs and custom resources via mechanisms supported by the library.
- Requires explicit management of the `ApiClient`, transport, and watch lifecycles.

Kubernetes Java Client is not an embedded server, nor does it grant permissions on its own. When running inside a Pod, it typically uses the token and CA provided by the ServiceAccount or a credential mechanism configured by the environment.

## 4. Quick Comparison of the Two Options

| Criterion | Fabric8 Kubernetes Client | Kubernetes Java Client |
|---|---|---|
| Style | Fluent: select resource, then perform operation | API class/operation organized by endpoint group |
| Abstraction level | Higher-level utilities for working with resources | Closer to raw Kubernetes API/models |
| CRUD code readability | Usually concise and intuitive | Usually explicit about the API and operation |
| Watch | Provides a fluent API and lifecycle utilities | Provides watch APIs aligned with the project's client/models |
| Custom Resources | Has supporting models and DSL depending on usage | Can use corresponding model/API mechanisms |
| Request control | More abstracted | Can be clearer at the API client layer |
| Existing integration | Fits well when the project ecosystem already uses Fabric8 | Fits well when the project standardizes on the official Kubernetes client |
| Main risk | DSL can obscure actual requests without foundational understanding | More boilerplate and lifecycle management if only small CRUD is needed |

Neither column is "strictly better." The decision should be based on the Spring Cloud Kubernetes library in use, API requirements, how the team wants to handle watches, compatibility requirements, and operational overhead.

## 5. Configuring the Client Inside and Outside the Cluster

### Running Inside the Cluster

When a Pod calls the API server, the client typically needs:

1. the API server endpoint or cluster details auto-detected by the client;
2. a CA certificate to verify TLS;
3. the ServiceAccount token or credentials;
4. the namespace and RBAC permissions;
5. timeouts, retries, and a connection pool.

High-level flow:

```text
Pod's ServiceAccount
  -> credentials/CA and cluster endpoint
  -> Java client
  -> HTTPS to Kubernetes API server
  -> authentication + RBAC
  -> resource or error
```

The client may support automatic in-cluster configuration, but the application still needs to verify the namespace and ServiceAccount that the Deployment actually uses. Never assume a Pod always runs under a default ServiceAccount with sufficient permissions.

### Running Outside the Cluster

When running locally or in CI, the client typically uses the kubeconfig, context, and credentials of that environment. Never bake real tokens into container images or commit them to a repository. Provision a scoped identity for testing tasks and clean up credentials after use.

An application can run the exact same Java code with two different configuration sources:

```text
local/CI -> kubeconfig and selected context
cluster -> Pod's ServiceAccount
```

This is why local errors do not always reproduce cluster errors. Permissions, namespaces, network routes, and CAs can differ.

## 6. Patterns for Integrating the Client into a Spring Application

Do not create a new client for every HTTP request. Create the client as a bean with an appropriate lifecycle so it reuses its connection pool and closes when the application context shuts down.

High-level example with Fabric8:

```java
@Configuration
class KubernetesClientConfiguration {

    @Bean(destroyMethod = "close")
    KubernetesClient kubernetesClient() {
        return new KubernetesClientBuilder().build();
    }
}
```

High-level example with Kubernetes Java Client:

```java
@Configuration
class OfficialClientConfiguration {

    @Bean
    ApiClient kubernetesApiClient() {
        return ClientBuilder.cluster().build();
    }

    @Bean
    CoreV1Api coreV1Api(ApiClient apiClient) {
        return new CoreV1Api(apiClient);
    }
}
```

Builders and destroy methods must match the actual library version. If the client maintains its own transport or executor, you must identify which bean owns it and ensure resources are closed when the context stops.

A business service should depend on a small interface rather than scattering the Kubernetes client across controllers:

```java
interface CatalogSettingsReader {
    CatalogSettings read();
}

@Service
class KubernetesCatalogSettingsReader implements CatalogSettingsReader {
    private final KubernetesClient client;

    KubernetesCatalogSettingsReader(KubernetesClient client) {
        this.client = client;
    }

    @Override
    public CatalogSettings read() {
        ConfigMap value = client.configMaps()
                .inNamespace("shop")
                .withName("catalog-settings")
                .get();
        return CatalogSettings.from(value);
    }
}
```

This adapter layer makes it possible to test business logic without calling an API server and makes swapping clients easier if requirements change. Do not let controllers know details about namespaces, resource names, or retry policies.

## 7. Reading ConfigMaps and Secrets Properly

### ConfigMap

A ConfigMap can contain simple keys or file-style strings:

```yaml
data:
  application.yaml: |
    training:
      catalog:
        page-size: 20
```

The Java client returns a resource object; the application still has to decide how to parse `application.yaml` and merge properties. Fetching an object from the API does not automatically mean its values appear in the Spring `Environment`.

### Secret

Secrets require separate permissions. Permission to read ConfigMaps does not implicitly grant permission to read Secrets. If the client reads Secrets via the API, RBAC must explicitly specify the required resources and namespaces.

Never log an entire Secret object. Some models may contain sensitive fields after decoding or serialization. If diagnostics are needed, only log the resource name, timestamp, or an irreversible fingerprint in accordance with system policy.

### Caching and Read Timing

There are three common ways to organize reads:

| Read Strategy | Advantages | What Must Be Handled |
|---|---|---|
| Read at startup | Easy to understand, few API requests | Requires a rollout when configuration changes |
| Read per request | Always close to the latest state | Increases latency and API load; requires caching |
| Watch and update cache | Fast reaction, reduces repeated reads | Watch lifecycle, reconnects, and cache synchronization |

Do not choose watch just to avoid a single config read. Watches carry state, events, connection failures, and dedicated permission requirements. If using a cache, define initial values, acceptable staleness duration, and behavior when the watch disconnects.

## 8. Resource Watches and Lifecycle

Watch lets the client receive events when resources change. A general flow looks like this:

```mermaid
sequenceDiagram
    participant C as Java client
    participant A as API server
    participant K as Application cache
    participant B as Business bean/client
    C->>A: Open ConfigMap watch
    A-->>C: ADDED/MODIFIED/DELETED
    C->>K: Update read state
    K->>B: Publish/refresh per policy
    A-->>C: Connection error or session expired
    C->>A: Reconnect and re-fetch current state
```

A watch is not a synchronous transaction. Events can be delayed, connections can drop, and the application must have a way to re-initialize from the current state. On reconnect, do not simply resume from stale cache without checking the resource version or resync mechanism supported by the client.

Important lifecycle rules:

- register a watch once per bean lifecycle, never per request;
- close the watch when the application context stops;
- handle error events and reconnect with backoff;
- limit the number of open watches to avoid exhausting connections;
- update the cache in order and handle the case where a resource is deleted;
- do not treat a received event as proof that every replica has applied the value.

Fabric8 and Kubernetes Java Client have different watch APIs. Carefully review how each version models events, closing, and exceptions; do not copy one library's lifecycle directly to the other.

## 9. Least-Privilege RBAC for the Client

If an application needs to read and watch ConfigMaps in the `shop` namespace, a Role might start like this:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-settings-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

Bind the Role to the right ServiceAccount:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-settings-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-app
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-settings-reader
```

The Deployment must specify `catalog-app`. If the client reads Secrets, deliberately add `secrets` permission. If the client discovers Services and EndpointSlices, grant the resources and verbs corresponding to the discovery mode.

`get`, `list`, and `watch` are not interchangeable aliases:

- `get` reads a specific resource;
- `list` retrieves a collection of resources or the initial state;
- `watch` receives subsequent changes.

A client that only needs to `get` a specific ConfigMap may not need `list`/`watch`. An informer or discovery mechanism typically needs a broader set of verbs. Inspect the actual requests made and grant permissions accordingly.

## 10. Synchronous vs. Reactive in the Java Client

Most performance issues do not come from which library is chosen, but from calling blocking operations in the wrong runtime.

### With Spring MVC

Blocking clients are usually appropriate because each request already has a servlet thread. Timeouts and connection pool limits are still necessary:

```text
servlet thread
  -> client.get()
  -> wait for API response within timeout
  -> process resource
  -> return HTTP response
```

Never let a request hold a thread indefinitely when the API server is slow.

### With Spring WebFlux

If a client operation is blocking, do not call it directly on the event loop. You can use an isolated scheduler when no reactive alternative is available:

```java
Mono<ConfigMap> readConfig() {
    return Mono.fromCallable(() -> client.configMaps()
                    .inNamespace("shop")
                    .withName("catalog-settings")
                    .get())
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(2));
}
```

This is only an adapter for blocking operations. Set concurrency limits, monitor the scheduler, and consider MVC if most of the system remains blocking. Do not call `.block()` on a reactive request path just to bypass pipeline design.

## 11. Fabric8 in Spring Cloud Kubernetes and the Official Client

Spring Cloud Kubernetes can provide integration modules backed by a specific client or transport depending on the release train and dependency choice. When a project already uses the Fabric8 integration module, adding Kubernetes Java Client for the same job can create two connection stacks, two ways of configuring credentials, and two sets of models.

Before adding a second client, answer these questions:

1. Which client does the current Spring Cloud Kubernetes module use in the project's version BOM?
2. Can the new task use an existing abstraction?
3. Does it require an API/model that existing abstractions do not support?
4. Who owns endpoint, CA, token, timeout, and lifecycle configuration?
5. Do both clients share the same namespace, ServiceAccount, and retry policy?

If you only need `DiscoveryClient`, prefer the abstraction already provided by Spring Cloud Kubernetes instead of writing extra code to read Service/EndpointSlice resources. If you need a specialized Kubernetes API that the abstraction does not expose, create a dedicated adapter and document why the direct client is used.

Do not mix models from both libraries in your domain model. Convert to internal DTOs right at the adapter boundary:

```text
Fabric8 model or official model
  -> application adapter
  -> internal CatalogSettings / DiscoveredTarget
  -> business service
```

This reduces coupling and prevents tests from depending on objects with metadata, annotations, or method signatures tied to a specific client.

## 12. Error Handling and Retries

Client errors should be categorized:

| Error Category | Example | Handling |
|---|---|---|
| Configuration | Missing endpoint, CA, or kubeconfig | Fail fast when required configuration is missing |
| Authentication | Expired token or invalid credentials | Fix identity/credentials; do not retry infinitely |
| Authorization | `Forbidden` | Fix Role/RoleBinding for the required resources |
| Resource lookup | `NotFound` | Determine whether this is an error or a valid state |
| Connectivity | Timeout, reset, API server DNS | Timeouts, backoff, and network checks |
| API version | Unsupported resource or field | Check API version and API group |
| Data | Model missing keys or invalid YAML | Validate before injecting into beans |

Retries are only appropriate for transient errors. `Forbidden`, a wrong resource name, and invalid YAML will not become valid after ten retries. For watches, reconnects may require backoff; for user requests, timeouts and fallbacks must align with SLOs.

## 13. Testing the Client Without a Real Cluster

Separating the Kubernetes adapter from business logic enables two levels of testing:

### Unit Tests

Mock internal interfaces such as `CatalogSettingsReader`, `ServiceEndpointReader`, or `SecretProvider`. Verify how controllers and services handle values, errors, and fallbacks.

### Integration Tests

Use a mock API server, a test Kubernetes environment, or tooling suited to the chosen client. Verify:

- model serialization and deserialization;
- namespace and resource name;
- `get`, `list`, `watch`;
- `Forbidden`, `NotFound`, and timeout errors;
- reconnecting after a watch closes;
- Secrets do not appear in logs;
- the client closes properly when the context stops.

Do not turn every unit test into a test that depends on a shared cluster. A shared cluster can have its resources or RBAC modified between runs. If real cluster tests are needed, create a dedicated namespace and identity with explicit cleanup.

## 14. Choosing a Client by Scenario

| Scenario | Initial Direction |
|---|---|
| App already integrates Spring Cloud Kubernetes via Fabric8 | Use existing abstractions/beans; use Fabric8 directly only if truly needed |
| Need CRUD on many resources with a fluent API | Evaluate Fabric8 |
| Need close alignment with Kubernetes API operations and models | Evaluate Kubernetes Java Client |
| Only need to read configuration from volumes | Do not add a Java client |
| Only need to call internal Services via DNS | Do not add a discovery client directly |
| Need discovery in Spring | Prefer `DiscoveryClient` compatible with the dependency set |
| Need specialized Custom Resources | Compare models, watch, codegen, and ecosystem of both clients |
| WebFlux app with a blocking client | Isolate blocking calls or reconsider the runtime |

This is a directional matrix, not a substitute for version verification. A choice that fits at the API level but fails dependency graph, CVE policy, JDK, or lifecycle checks is still an incomplete choice.

## 15. Production Readiness Checklist

Before merging code that uses a Kubernetes client, confirm:

- [ ] Only one client is used per responsibility unless there is a clear reason to use multiple.
- [ ] The client version matches the application's BOM and JDK.
- [ ] The client is a reusable bean, not instantiated per request.
- [ ] Endpoint, CA, credentials, and namespace come from environment-appropriate sources.
- [ ] The Pod's ServiceAccount is explicitly specified.
- [ ] The Role grants only the necessary resources and verbs.
- [ ] Timeouts, retries, and backoff are bounded.
- [ ] Watches are closed, reconnected, and resynced properly across their lifecycle.
- [ ] Tokens, Secrets, or entire sensitive resources are never logged.
- [ ] Blocking calls do not run on the reactive event loop.
- [ ] Metrics/logs/traces distinguish API, RBAC, DNS, network, and data errors.
- [ ] Tests cover NotFound, Forbidden, timeouts, and watch reconnects.

## 16. Conclusion

Both Fabric8 Kubernetes Client and Kubernetes Java Client enable Java applications to call the Kubernetes API, though they bring different styles and abstraction levels. Fabric8 is often convenient when you want to work with resources via a fluent API and are already in the matching Spring Cloud Kubernetes ecosystem. Kubernetes Java Client fits when you need direct alignment with Kubernetes API operations and models or when a project has standardized on that client.

The right decision starts with the requirement: reading ConfigMaps, reading Secrets, discovery, watching, or managing resources. Only then should you pick a client, design bean lifecycles, grant least-privilege RBAC, and verify blocking/reactive behavior. If DNS or volumes already solve the problem, do not add a Java client just to increase dependency count.

A good client cannot compensate for wrong permissions, wrong namespaces, missing timeouts, or watches without a resync mechanism. Keep the client behind a clean adapter, convert models to internal types, observe every stage, and let Spring Cloud Kubernetes handle existing abstractions whenever they meet your requirements.
