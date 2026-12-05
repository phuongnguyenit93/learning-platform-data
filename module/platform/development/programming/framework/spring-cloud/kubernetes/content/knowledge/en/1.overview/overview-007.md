# In-Application Components vs. Independently Deployed Components

When integrating a Spring application with Kubernetes, adding a library to the application and deploying an additional service in the cluster are two different architectural decisions. They change where code runs, which identity accesses the Kubernetes API, how requests flow, and how incidents are resolved.

Spring Cloud Kubernetes includes both components integrated into the application process and components that can be deployed independently to provide shared functionality. Understanding this boundary prevents two common misconceptions: assuming every starter requires a separate server, or assuming simply adding a library gives you a working Configuration Watcher in the cluster.

This lesson belongs to the **Overview** section of the **SPRING_CLOUD_KUBERNETES** module. Its scope is how to arrange DiscoveryClient, ConfigMap/Secret integration, Spring Cloud LoadBalancer, and Configuration Watcher; while connecting to RBAC, configuration updates, and Pod health to select only the components needed.

## 1. Classifying by Runtime Location and Responsibility

An **in-application** component is library code packaged with the application, typically initialized by Spring as beans inside the same JVM. It shares the process lifecycle, resources, and Kubernetes identity of the application Pod.

An **independently deployed** component has its own process and workload, usually a Deployment with its own Pods, ServiceAccount, and operational configuration. Applications communicate with it over the network or receive signals from it.

| Criterion | In-Application | Independently Deployed |
| --- | --- | --- |
| Distribution unit | Dependency in the application's build | Container image and manifests of a separate workload |
| Execution location | Same JVM as business code | Separate process, typically in a separate Pod |
| Lifecycle | Starts and stops with the application | Can be upgraded, restarted, and scaled independently |
| Kubernetes identity | Application Pod's ServiceAccount if accessing API | Separate workload's ServiceAccount if accessing API |
| Additional network paths | May call Kubernetes API directly from the app | Adds app-to-shared-service or shared-service-to-app connections |
| Blast radius on failure | Tied to individual application replicas | Can affect multiple applications sharing that service |

Same namespace does not mean same process. Even same Pod does not necessarily mean same process: a sidecar is another container inside the same Pod, not a bean embedded in the application JVM. Sidecar deployment is a separate placement option, not a general requirement for using Spring Cloud Kubernetes.

## 2. Components That Typically Run Inside the Application

### 2.1. DiscoveryClient and Discovery Implementations

`DiscoveryClient` is Spring Cloud's abstraction for querying services and instances. When using a Spring Cloud Kubernetes implementation that accesses the Kubernetes API directly, discovery code runs inside the application itself and uses cluster resource info as its data source.

Conceptual flow:

```text
JVM of order-api
  business code or Spring Cloud component
                 |
                 v
          DiscoveryClient
                 |
                 v
    In-app Kubernetes client
                 |
                 v
         Kubernetes API server
```

Each application replica has its own instances of beans and internal state. If the implementation uses caches or resource watches, that state is also per-process; you should not picture a single Java object shared across all replicas.

In this model, `order-api`'s ServiceAccount must have permissions on the resources the implementation actually accesses. Namespace scope and resource types to read depend on configuration and version, such as Services and related endpoint info. You should not assume every discovery feature requires cluster-wide permissions.

If you only need to call a Service via a DNS name like `http://catalog-api:8080`, the application can use a standard HTTP client without `DiscoveryClient`. DNS and Service routing belong to Kubernetes infrastructure, not a Spring Cloud Kubernetes server that must be deployed additionally for every app.

### 2.2. Components Bringing ConfigMaps and Secrets into Spring Configuration

Spring Cloud Kubernetes configuration integration can run inside the application JVM to inject Kubernetes configuration sources into Spring `Environment`. When choosing API-based reading, the application needs data source configuration, API connectivity, and appropriate permissions.

What must be distinguished is **where data is stored** versus **where the data-reading code runs**:

- ConfigMaps and Secrets are Kubernetes resources.
- Beans that read and convert data into property sources can live inside the application.
- Data existing in the cluster does not mean every application automatically sees or loads that data.

Reading Secrets via the API must be enabled and granted permissions based on actual need. Do not treat a library's support for Secrets as a reason to grant Secret-read permissions to every ServiceAccount.

Kubernetes can also deliver configuration via environment variables or volumes. With this approach, the application process can simply read environment variables or files via Spring Boot's standard mechanisms. The application does not necessarily need a Spring Cloud Kubernetes library to consume values Kubernetes already provides.

### 2.3. Spring Cloud LoadBalancer Runs on the Integrated Client Side

Spring Cloud LoadBalancer performs target selection inside the process of the client using it. When `order-api` uses a LoadBalancer-integrated HTTP client, instance selection occurs inside `order-api`.

```text
JVM order-api
  LoadBalancer-integrated HTTP client
                 |
                 v
       instance list source
                 |
                 v
         select a target
                 |
                 v
      catalog-api or its Service
```

The instance source and target address type depend on the integration approach. One mode may select specific endpoints; another mode may point to the Service. You must verify the actual configuration before concluding whether the call path goes through the Service or not.

A service providing an instance list does not mean that service proxies every business HTTP request. Likewise, having discovery is not enough to assert that a standard HTTP client is using Spring Cloud LoadBalancer.

If LoadBalancer lives inside a gateway, target selection decisions happen in the gateway process. Applications behind the gateway do not automatically get LoadBalancer just because the gateway uses it.

### 2.4. Health Endpoints and Refresh Receivers

Spring Boot Actuator health endpoints typically run inside the application process. They can use a management port different from the business port, but separating ports does not automatically create a separate Deployment or JVM server.

If the application receives refresh signals via a management endpoint, the receiving and processing logic also lives inside the application. An independently deployed Configuration Watcher can only send signals or coordinate via configured mechanisms; it does not directly mutate JVM memory from the outside.

Receiving a signal does not guarantee every object inside the application updates its values automatically. Beans, connection pools, or already-initialized HTTP clients must support an appropriate update mechanism, or be recreated by design.

## 3. Components That Can Be Deployed Independently

### 3.1. Kubernetes Discovery Server and HTTP DiscoveryClient

One architectural option in Spring Cloud Kubernetes is deploying a dedicated Discovery Server, then having applications use an appropriate HTTP DiscoveryClient to query discovery information through that server. Exact capabilities and configuration must match the chosen release line.

```text
order-api: HTTP DiscoveryClient ----+
                                   |
payment-api: HTTP DiscoveryClient --+--> Discovery Server
                                              |
                                              v
                                    Kubernetes API server
```

Discovery Server centralizes Kubernetes API access for discovery. Applications using the server still have client code inside their own JVMs; deploying the server does not eliminate the client component.

In this model, permissions to read Kubernetes resources for discovery can be centralized on the server's ServiceAccount. Applications that only query the server may not need Kubernetes API read permissions for that discovery function. However, if an application also reads ConfigMaps via the API, it still needs separate permissions for configuration.

In return, the server becomes a shared operational dependency. You must consider availability, processing capacity, client timeouts, access protection, and behavior during server outages. If caching exists, validity and staleness depend on the implementation; do not assume clients will keep working indefinitely when the server disconnects.

After obtaining the target address, business requests typically travel from the client to the chosen target according to the integration mode. Discovery Server does not automatically become a reverse proxy for those requests. Having a gateway or proxy requires a component dedicated to that responsibility.

### 3.2. Configuration Watcher

Configuration Watcher can be deployed as a standalone application to watch changes to selected ConfigMaps or Secrets and trigger configuration update flows for target applications.

A conceptual model:

```text
Kubernetes API server
        |
        | config resource change events
        v
Configuration Watcher
        |
        | signal via configured mechanism
        v
Refresh receiver in order-api
        |
        v
Reload config and update supporting components
```

Depending on the release line and integration choices, the notification mechanism may involve HTTP or event infrastructure such as Spring Cloud Bus. You must pick a supported mechanism, deploy all corresponding components, and configure transport security. Do not assume every mechanism is enabled out of the box.

The Watcher needs to know the watch scope and how to locate target applications. If locating applications requires discovering Services or other resources, the Watcher's permissions must include those exact operations, in addition to config-watching permissions.

Three conditions must be verified separately:

1. Does the Watcher receive changes for the intended resource?
2. Does the signal reach the replicas needing updates?
3. Does each replica actually use the new value?

Seeing the Watcher Pod in `Running` state only proves the process started. It does not prove the update flow completed, nor does it prove all replicas share the same configuration.

### 3.3. Cluster Components and Other Shared Components

The API server, cluster DNS system, scheduler, and Kubernetes controllers are Kubernetes infrastructure. They are neither libraries packaged into the application nor Spring Cloud Kubernetes Deployments that must be created when adding a starter.

If choosing a message broker for configuration notification flows, the broker is another separate deployment dependency. If choosing a gateway, the gateway also has its own lifecycle and network paths. Only introduce those components into the architecture when a feature genuinely uses them.

## 4. Three Deployment Models to Choose From

### 4.1. Model A: Using Core Kubernetes Platform Mechanisms

In the minimalist model, the application calls services via DNS, receives configuration via environment variables or files, and uses probes to report serving status.

```text
order-api ---- DNS/Service ----> catalog-api
    ^
    |
env vars or files from ConfigMap/Secret
```

This model may require no Spring Cloud Kubernetes components at all. It is a sensible starting point when there is no requirement for discovery abstractions, API-based configuration access, or dynamic refresh.

When configuration is delivered via environment variables, changing a ConfigMap or Secret does not update the environment of running containers. A controlled rollout may be the mechanism for applying new configuration. With mounted files, you still must define the file update mechanism and how the application rereads them; a file changing must not be treated as proof that beans changed.

### 4.2. Model B: Direct Integration Inside Each Application

Applications contain an API-accessing DiscoveryClient and may also contain API-reading configuration components. These components run alongside business code.

```text
order-api [discovery + config] -----+
                                   +--> Kubernetes API server
payment-api [discovery + config] ---+
```

The advantage is not needing an extra Discovery Server just to serve discovery data. However, each application may incur its own connections, caches, internal watchers, and RBAC requirements depending on how clients operate.

As replica counts grow, observe the impact on the API server and in-application resources. Do not equate "no extra standalone workload" with "zero operational cost."

### 4.3. Model C: Separating Some Shared Functions

Applications use HTTP DiscoveryClient to query Discovery Server; Configuration Watcher is deployed separately if a centralized change-detection mechanism is needed.

```text
order-api ---- discovery query ----> Discovery Server ----> API server
    ^
    |
    +---- update signal ---------- Configuration Watcher <-- API server
```

This is not an all-or-nothing bundle of two servers. You can use only Watcher while still discovering directly; you can also use only Discovery Server and apply new configuration via rollouts.

Centralizing discovery read permissions at the server does not automatically centralize all configuration read permissions. An application that receives a refresh and then reads ConfigMaps via the API itself still needs identity and permissions for that read operation.

This model clarifies separation of responsibilities, but adds network and operational dependencies. If one server serves many applications or namespaces, the blast radius of misconfiguration or outages is also wider.

## 5. Minimalist Example: No Extra Spring Cloud Kubernetes Server Needed

Suppose `order-api` only needs a business limit from a ConfigMap and calls `catalog-api` via DNS. The manifest below illustrates a ServiceAccount, ConfigMap, and Deployment in an existing `shop` namespace.

The application is assumed to bind property `order.max-items`, use environment variable `ORDER_MAXITEMS`, and enable appropriate Spring Boot Actuator probe endpoints on port `8080`. The image is an illustrative address and must be replaced with a real application image before deploying.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: shop
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: shop
data:
  max-items: "20"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      automountServiceAccountToken: false
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: ORDER_MAXITEMS
              valueFrom:
                configMapKeyRef:
                  name: order-settings
                  key: max-items
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
```

In this example, the process does not need a ServiceAccount token to call the Kubernetes API itself. Kubernetes supplies the environment value when the container is created. Not mounting the token still lets the application use DNS and call network services, provided network policies and target services allow it.

The manifest does not yet define a Service exposing `order-api`; it only illustrates where configuration and probes run. The `catalog-api` Service is also assumed to exist. Probe periods are illustrative values and must be tuned to startup times and application characteristics.

If switching to reading configuration or discovery directly via the Kubernetes API, authentication and RBAC must be redesigned. With token-based in-cluster authentication, the tokenless configuration above will not satisfy that requirement.

Adding Configuration Watcher also would not make this environment variable update automatically. You must switch configuration loading and application to a compatible refresh mechanism, or continue using rollouts to create new Pods.

## 6. RBAC Must Follow the Component Actually Calling the API

Process placement determines where access permissions live. A dependency inside the JVM typically acts under the application Pod's identity; a separate server typically acts under the server's ServiceAccount.

| Component | May Need to Call Kubernetes API? | Permissions to Review |
| --- | --- | --- |
| App calling Service only via DNS | Not needed just for DNS/HTTP calls | Do not grant resource read permissions just for service calls |
| Direct API-accessing DiscoveryClient | Yes | Discovery resources, namespaces, and verbs per implementation |
| HTTP DiscoveryClient calling only Discovery Server | Not needed just for querying server | Network access to server and server authentication mechanism |
| Discovery Server | Yes | Read discovery data within served scope |
| Config component reading ConfigMap/Secret via API | Yes | Configuration sources actually used; read Secrets only when needed |
| Configuration Watcher | Yes | Watch config sources plus extra permissions to locate targets if integration requires |

The `get`, `list`, and `watch` verbs are not interchangeable. Reading a named ConfigMap with `get` differs from initializing a mechanism that lists and watches multiple resources. A Role with only `get` is not automatically sufficient for a Watcher that needs `list/watch`.

A Role within a namespace suits single-namespace scope; if cross-namespace needs exist, design bindings and permission scopes accordingly. Do not start with cluster-admin permissions just to avoid `403 Forbidden` errors.

With a server serving multiple applications, the server's RBAC only controls how far the server can access the API. It does not automatically define which applications may view data returned by the server. You must also consider authentication, server-layer authorization, and network access restrictions per actual architecture.

If multiple containers share one Pod, they do not automatically have independent Kubernetes ServiceAccounts. Putting a component into a sidecar therefore may not establish the desired identity boundary. A separate Deployment with a separate ServiceAccount usually makes that boundary clearer.

## 7. Updating Configuration Is a Chain of Responsibilities

Consider a requirement to raise the order limit from `20` to `30` without stopping the entire system. Map responsibilities before choosing a Watcher:

| Step | Responsible Component | Evidence Needed |
| --- | --- | --- |
| Save new value | Kubernetes stores updated ConfigMap | Resource carries the new value |
| Detect change | Standalone watcher or chosen watch mechanism | Change event is processed |
| Identify and notify targets | Notifier component per configuration | Right app and replicas receive the signal |
| Reload configuration source | Component inside the application | New value appears in active configuration source |
| Apply to behavior | Update-capable beans or resources | Business requests actually enforce the new limit |

If the application only reads environment variables at startup, this chain cannot be completed with a mere refresh signal. If an object holds a copy of the old value, updating `Environment` alone is not enough to change that object.

You must plan for two replicas receiving updates at slightly different times. For configuration requiring strict consistency across multiple services, design safe transitions rather than assuming processes switch state simultaneously.

When enabling a refresh endpoint or management event receiver, permit only authorized components to use it. Securing the endpoint and avoiding logging Secret values are direct parts of configuration-flow design.

## 8. Pod Health and Failures of Shared Dependencies

Separating Deployments helps observe and restart individual components, but does not automatically eliminate dependencies between them. You must distinguish a live process, an application ready to serve, and integration features working properly.

| Symptom | Where to Check First | Interpretation |
| --- | --- | --- |
| Direct discovery receives `403` | Application Pod identity and RBAC | App is being denied on its direct API flow |
| App cannot call Discovery Server | DNS, Service, endpoints, network, auth, and server health | Client-server flow is disrupted; does not prove app RBAC is wrong |
| Discovery Server receives `403` from API server | Discovery Server ServiceAccount and RBAC | Fix permissions on the component actually calling the API |
| Watcher Running but config unchanged | Events, target selection, notifications, and in-app apply mechanism | Pod status does not confirm a successful refresh flow |
| ConfigMap changed but env var keeps old value | Config delivery method and container creation time | Recreate Pods or switch to an appropriate update mechanism |
| A shared server stops serving | Client readiness and timeout/cache behavior | Can affect multiple dependent applications |

Readiness indicates ability to receive traffic; liveness detects states requiring a restart; startup probes support the startup phase. Do not tie the liveness of every application to the instantaneous availability of a shared discovery server, because a server outage could trigger a restart loop that does not fix the root cause.

A client holding cached discovery data may still serve in some scenarios, but that must be verified from the implementation and configuration. Designing timeouts, retries, and load limits remains the responsibility of the application and related components.

Do not simply increase Watcher replicas and conclude you have an exactly-once event processing mechanism. Coordination, duplicate notifications, and how applications handle refreshes must match the supported deployment model.

## 9. Choosing Components by Need

Before every decision to add a dependency or Deployment, describe the need in terms of concrete behavior.

- If you only need to call a Service with a known name, start with DNS and Service.
- If you need the discovery abstraction in Spring Cloud, choose a suitable DiscoveryClient implementation and decide where the Kubernetes API is accessed.
- If you want to centralize discovery data reading, consider Discovery Server with the corresponding HTTP client; also design server availability and access control.
- If you only need configuration at startup, environment variables or files with rollouts may suffice.
- If you need configuration changes at runtime, define the data source, change detector, notification mechanism, and applying components before adding Configuration Watcher.
- If you need client-side instance selection, integrate Spring Cloud LoadBalancer on the client making the calls.
- If you need failed Pod replacement or replica maintenance, configure Kubernetes workloads and probes; that is not the job of Discovery Server or Watcher.

Dependency names, server images, configuration properties, and integration capabilities vary across Spring Boot, Spring Cloud, and Spring Cloud Kubernetes combinations. Finalize a compatible combination before turning this architectural map into detailed deployment configuration.

## 10. Self-Check

1. In your system, which code runs inside the business JVM and which workloads have separate processes?
2. Which component actually opens connections to the Kubernetes API, and which ServiceAccount does it use?
3. If switching from direct discovery to HTTP DiscoveryClient, which permissions on the application can be removed and which config permissions must still stay?
4. After deploying the Watcher, what capabilities must the application still have to receive and apply new configuration?
5. When Discovery Server is down, which calls are affected first: instance-list queries or all business requests? Do cache settings and call paths change the answer?
6. Does an Actuator endpoint on a separate port mean a separate Deployment?
7. What evidence shows that both replicas are using the new ConfigMap value, rather than merely showing that the Watcher is Running?

A clear design always identifies where each component runs, its identity, network paths, and lifecycle. From there, you can choose the right degree of Spring Cloud Kubernetes integration, grant RBAC in the right place, and verify discovery, configuration updates, and health monitoring along each concrete flow.