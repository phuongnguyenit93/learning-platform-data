# Spring Cloud Kubernetes Configuration Watcher Architecture

## Lesson Objectives

In the **SPRING_CLOUD_KUBERNETES** module, Kubernetes provides ConfigMap and Secret to decouple configuration from the image. However, changing Kubernetes data does not mean every running Spring bean automatically receives the new values.

**Spring Cloud Kubernetes Configuration Watcher** is a separately deployed controller application that watches configuration sources and sends signals so target applications perform a refresh. To use it properly, you need to clearly understand who detects changes, who discovers instances, who sends signals, and who reloads the data.

After this lesson, you will be able to:

- Draw the components of the watcher architecture and the path of a change.
- Distinguish the refresh notification path from the configuration loading path.
- Compare delivering notifications via HTTP and Spring Cloud Bus.
- Correctly map ConfigMaps/Secrets to the target application and instances that need updating.
- Identify access permissions, network connectivity, and the limitations of refresh.
- Choose when to deploy the watcher and when to use a rollout.

The examples use the `orders` application in the `shop` namespace. They illustrate the architecture; image versions, dependencies, and version-dependent properties must be checked against the Spring Cloud release train in use.

## 1. The Gap the Watcher Solves

Suppose an application has a checkout timeout of `2s` in a ConfigMap. An operator changes it to `3s`, yet the HTTP client in the JVM still keeps the old timeout.

There are three different layers:

| Layer | Responsibility |
|---|---|
| Kubernetes | Stores ConfigMap/Secret data, provides the API, and projects data into volumes when configured |
| Application configuration reader | Loads data from the API or files into Spring's property sources |
| Beans and resources using configuration | Bind values, create clients, manage connections, and execute business logic |

The watcher adds the change detection and refresh signaling path. It does not replace the two data-reading and data-consuming layers inside the application.

For example, a file in a volume may have changed, yet a bean that captured the value at startup may still keep `2s`. Conversely, receiving a refresh notification is not enough if the application does not know which ConfigMap to read.

The official documentation describes the watcher as a controller deployed in the cluster to trigger refreshes of Spring Cloud applications: [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

## 2. Components in the Architecture

| Component | Role in the Update Flow |
|---|---|
| ConfigMap/Secret | Holds data and metadata used for source selection and target mapping |
| Kubernetes API server | Access point for resources and watched changes |
| Watcher | Watches sources within the configured scope and decides which application to notify |
| DiscoveryClient on the watcher side | Finds the `ServiceInstance`s to call in the HTTP approach |
| HTTP or Spring Cloud Bus | Transports the refresh signal |
| Target Spring application | Receives the signal and executes the supported refresh mechanism |
| PropertySource/Config Data or config files | The path through which the application reads data |
| Business beans and clients | Consume the effective configuration |
| ServiceAccount, RBAC, and network policies | Permit and restrict each access path |

The watcher typically runs in a separate Deployment. It is not required to be a sidecar in every business Pod, nor is it a Deployment controller managing the application's ReplicaSet.

Because it has its own lifecycle, the watcher can be deployed, observed, and granted permissions independently. In return, the system gains an additional operational component and an application management path that must be protected.

## 3. Two Paths to Draw Separately

### 3.1. The Signal Delivery Path

```mermaid
flowchart LR
    U["Operator or pipeline"] --> K["ConfigMap / Secret in API"]
    K --> W["Configuration Watcher"]
    W --> D["Watcher's DiscoveryClient"]
    D --> H["HTTP POST to instances"]
    H --> R["Refresh mechanism in the application"]
```

The diagram above illustrates the HTTP approach. The watcher finds the targets and then sends a management request. You should not picture it as sending the entire ConfigMap/Secret content in the body of a refresh request to replace the configuration loading mechanism.

### 3.2. The Data Reading Path

```mermaid
flowchart LR
    A["Spring Application"] --> P["Configuration loader"]
    P --> API["Kubernetes API"]
    P --> F["Mounted config files"]
    API --> E["Spring Environment"]
    F --> E
    E --> B["Refresh-capable beans and resources"]
```

The API and file branches are design choices. You do not need to enable both to read the same data.

The key point is that **signals and data can travel along two different paths**. Therefore, it is possible for the watcher to successfully send a notification while the application fails to read the source, or for the application to read data at startup while the watcher fails to send a notification.

## 4. What Steps Does a Change Go Through?

Consider the ConfigMap `orders-runtime` mapped to the `orders` application:

1. A pipeline updates the ConfigMap data in the `shop` namespace.
2. The watcher observes the change within the configured namespace and source type scope.
3. The source's metadata is used to determine whether the source falls under notification scope.
4. The watcher identifies the target application according to naming rules or supported mappings.
5. With HTTP, the watcher's DiscoveryClient returns matching instances.
6. The watcher sends a refresh signal over the management path of each selected instance.
7. The application reloads sources using Spring Cloud's integrated mechanism.
8. Refresh-capable beans/resources use the new data.
9. Operations verifies the effective configuration version and application behavior.

The final steps are not an atomic transaction across all Pods. One instance may succeed while another has not received the request or failed to read the source.

Source events, HTTP requests, and bean state are three different types of evidence. Do not treat a log line saying "change detected" as proof that the application has completed the update.

## 5. HTTP: Discovering Instances and Calling the Management Endpoint

The HTTP approach is the default delivery mechanism described in the watcher documentation. The watcher uses Spring Cloud Kubernetes DiscoveryClient to find instances and sends a `POST` to the refresh path, usually `/actuator/refresh`. See [HTTP Implementation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#http-implementation).

An illustration:

```text
Service orders
  -> orders-a:8080
  -> orders-b:8080
  -> orders-c:8080

Watcher
  -> POST orders-a:8080/actuator/refresh
  -> POST orders-b:8080/actuator/refresh
  -> POST orders-c:8080/actuator/refresh
```

The actual list depends on discovery results, readiness, filters, and network state. The diagram is not a guarantee that every Pod is called successfully at the same moment.

### 5.1. Why Not Just Send One Request Through the Service?

A single `POST http://orders/actuator/refresh` request through a ClusterIP typically reaches only one backend. It does not prove that the remaining replicas have refreshed.

In business traffic, Spring Cloud LoadBalancer may pick one instance to handle a call. In configuration updates, however, the goal is to notify the set of instances that need updating. These are two different needs.

### 5.2. Management Addresses Must Be Aligned

If the application changes its management port or Actuator base path, the watcher must be configured to build the right target URL. The documentation supports `boot.spring.io/actuator` metadata on the Service and path/port configuration properties on the watcher side.

Do not assume the business port always matches the management port. Before investigating refresh failures, clearly verify:

- The instance host or IP returned by discovery.
- The actual management port.
- The base path and refresh endpoint.
- The protocol, authentication requirements, and network policies.

Exposing an endpoint only allows the endpoint to be mapped over HTTP according to configuration. It does not mean the watcher is authenticated or allowed by the network to connect.

## 6. Spring Cloud Bus: Distributing Signals via a Broker

The messaging approach replaces direct HTTP calls with Spring Cloud Bus events:

```mermaid
flowchart LR
    K["ConfigMap / Secret"] --> W["Watcher"]
    W --> M["RabbitMQ or Kafka broker"]
    M --> A["Application A with Bus"]
    M --> B["Application B with Bus"]
    M --> C["Other instances in receiving scope"]
```

The watcher supports profiles such as `bus-amqp` and `bus-kafka` per the corresponding deployment documentation. Receiving applications must include Bus integration and appropriate broker connection configuration.

The Bus event is a signal for applications to refresh their own sources; the broker does not become a storage repository for ConfigMap/Secret data in this architecture.

The [Bus Refresh Endpoint](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html#bus-refresh-endpoint) documentation describes the impact on refresh scope and Bus bindings. Instance addressing is explained in [Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html).

| Aspect | HTTP | Spring Cloud Bus |
|---|---|---|
| Signal path | Watcher calls instance endpoints | Watcher publishes events through a broker |
| Additional components | Management HTTP connectivity to applications | Broker and receiver-side Bus integration |
| Distribution | Based on targets discovered by the watcher | Based on event routing/addressing and Bus members |
| Troubleshooting points | Discovery, URL, network, HTTP security | Broker connectivity, destination, ID, event handling |
| What the app still must do | Reload sources, apply, and verify | Reload sources, apply, and verify |

Do not assume a Kubernetes namespace acts as an isolation boundary for a shared broker. Bus send/receive scoping must be designed according to the exact version's documentation. Bus instances also need proper identifiers, avoiding duplicate IDs that break event handling.

## 7. Four Selection Layers Commonly Confused

A configuration source can have multiple kinds of names and labels:

| Selection Layer | Question It Answers |
|---|---|
| Namespace/sources watched by watcher | Where does the watcher monitor resources? |
| Source selection label | Which ConfigMaps/Secrets are considered for sending notifications? |
| Target application mapping | Which application should be notified when this source changes? |
| Sources loaded by the application | Which resources will the application read data from? |

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: shop
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: orders
data:
  app.release-id: "runtime-r1"
  app.checkout.timeout: "2s"
```

Here:

- `orders-runtime` is the ConfigMap name.
- The label selects the source for the watcher.
- The annotation maps changes to the `orders` application.
- The application must still be configured to read `orders-runtime`.

The notification annotation does not automatically add that resource to the application's PropertySource.

If the source name and application name match, default rules may suffice. For shared sources, version-suffixed sources, or profile-specific sources, make the mapping explicit instead of relying on accidental name similarity.

The documentation describes labels and mappings in [Monitoring ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#monitoring-configmaps-and-secrets).

## 8. Two Application-Side Data Loading Models

### 8.1. Reading via the Kubernetes API

In this model, the application has the appropriate Config library, API identity, and explicitly configured sources. On refresh, data is reloaded according to the library's integration.

Example startup configuration for the `orders` application:

```yaml
spring:
  application:
    name: orders
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        sources:
          - name: orders-runtime
            namespace: shop
        include-profile-specific-sources: false
      secrets:
        enabled: false
      discovery:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

Intentional choices:

- `kubernetes:` enables the supported Config Data path when the corresponding dependency is present.
- The source name is `orders-runtime`, not inferred from the application name.
- Secret sources are disabled because the example does not yet use sensitive data.
- Discovery is disabled inside the application because the example does not need service discovery from the app itself; **the watcher still has its own DiscoveryClient**.
- The refresh endpoint requires support from Spring Cloud and Actuator; Spring Boot Actuator alone does not provide the full Spring Cloud refresh mechanism.

Do not place source-selection configuration solely inside the very source that needs to be discovered first. Startup configuration must be sufficient for the library to determine where to read from.

The import mechanism is described in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html). Source and profile selection are described in [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

### 8.2. Reading Mounted Files

In the file model, kubelet projects data into a volume, and Spring reads files from a location such as `/etc/orders-config/application.yaml`. The application may not need Kubernetes API permissions just to read that mount.

The path in this case:

```text
API changes
  -> watcher receives signal
  -> kubelet updates volume after a delay
  -> application receives refresh and reloads file
```

This exact ordering is not guaranteed to happen as depicted. The refresh can arrive before the new file appears.

`spring.cloud.kubernetes.configuration.watcher.refreshDelay` allows delaying the signal, but a fixed wait time is not proof that the data has reached every Pod. You must observe the configuration identifier that was read and applied.

Environment variables of a running process do not change when a ConfigMap/Secret updates; `subPath` mounts also do not receive automatic source updates like directory mounts do. The watcher does not eliminate those limitations. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 9. Bean Example to Observe Refresh Impact

The following example assumes the application already has web starter, Actuator, Spring Cloud Context, and a compatible Kubernetes Config starter. It only exposes non-sensitive properties on an internal endpoint.

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Component
@RefreshScope
class CheckoutPolicy {

    private final String releaseId;
    private final Duration timeout;

    CheckoutPolicy(Environment environment) {
        this.releaseId = environment.getRequiredProperty("app.release-id");
        this.timeout = environment.getRequiredProperty(
                "app.checkout.timeout", Duration.class);
    }

    public Map<String, String> view() {
        return Map.of(
                "releaseId", releaseId,
                "checkoutTimeout", timeout.toString());
    }
}

@RestController
class ConfigViewController {

    private final CheckoutPolicy policy;

    ConfigViewController(CheckoutPolicy policy) {
        this.policy = policy;
    }

    @GetMapping("/internal/config-view")
    public Map<String, String> configView() {
        return policy.view();
    }
}
```

The `CheckoutPolicy` bean reads values when initialized. Refresh scope allows invalidating the cached instance so that a new instance is created on the next use.

This snippet does not prove that every other object changes configuration as well. If an HTTP client or connection pool copies the timeout at creation time, that object's lifecycle must be evaluated separately.

Do not annotate every bean with `@RefreshScope` just to try to make everything update. Some bean types or resources do not support refresh, and context refresh also has limitations with AOT/native images. Check [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope) for the stack in use.

## 10. Service as the Bridge Between Application Name and Instances

A simple Service for the example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app.kubernetes.io/name: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Application Pods need labels matching the selector and a container port named `http`:

```yaml
# Snippet in the Pod template of the orders Deployment.
metadata:
  labels:
    app.kubernetes.io/name: orders
spec:
  serviceAccountName: orders-config-reader
  containers:
    - name: orders
      image: registry.example.com/shop/orders:REPLACE_WITH_APPROVED_VERSION
      ports:
        - name: http
          containerPort: 8080
```

The image name is a placeholder to be replaced with a real application image. The snippet above is not a complete Deployment; the application's ServiceAccount and API permissions must be granted separately based on the chosen source-loading method.

DiscoveryClient uses Kubernetes Service information and endpoint addresses according to its configuration. If a Service has no backends, has the wrong selector, or is excluded by discovery filters, the watcher may see the ConfigMap change yet fail to find any instance to call. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

## 11. Deploying and Authorizing the Watcher Separately

### 11.1. Do Not Use the Same Identity for Every Component

The watcher needs to read configuration events and discover applications. The application needs to read its own sources if using the API approach. The pipeline needs to write resources. These are three distinct responsibilities.

| Identity | Permissions to Consider |
|---|---|
| Deployment pipeline | Write the right resource types within the granted scope |
| Watcher ServiceAccount | Read/watch sources, read discovery data |
| API-using application ServiceAccount | Read required configuration sources per query mode |
| Volume-only application | Does not need API `get` on Secrets just to receive a mount |
| HA-enabled watcher | Additional permissions for leader election resources depending on version |

An illustrative Role for a watcher that only monitors ConfigMaps in `shop` and uses discovery via Endpoints:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps", "pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-watcher-reader
```

The example does not grant Secret read permissions because Secret watching is disabled. If you enable that feature, you must evaluate and grant the corresponding permissions.

If discovery is configured to use EndpointSlices, permissions for `endpointslices` in the `discovery.k8s.io` API group are required rather than assuming the Role above suffices for every discovery backend. The configured namespace scope must also match the actual RoleBinding.

The [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html) documentation describes the relationship between features and required resource access.

A source selection label is not an RBAC policy. A client using list/watch may still need broader access than just the subset of objects carrying the processed label.

### 11.2. Watcher Configuration Must Be Placed in the Right Deployment

The snippet below uses image `5.1.0`, as illustrated in the referenced documentation. When using a different stack, choose the matching image and documentation, and avoid copying new properties into an unsupported version.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-watcher
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: config-watcher
  template:
    metadata:
      labels:
        app.kubernetes.io/name: config-watcher
    spec:
      serviceAccountName: config-watcher
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:5.1.0
          ports:
            - name: management
              containerPort: 8888
          env:
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: shop
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: shop
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "10000"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
```

This is a lab structure and does not yet include resource, network, and authentication policies for production environments. The ServiceAccount token must be available for the watcher to call the API.

Port `8888` in the example is the **watcher** port, not the `8080` Actuator port of the `orders` application.

The variables selecting watched namespaces and discovery namespaces are two configurations that must be checked separately. Expanding only one side can leave the watcher seeing the source without finding targets, or seeing targets without watching the needed sources.

### 11.3. Secrets and HA Are Additional Decisions

Secret watching must be explicitly enabled per version, with sources selected by the proper label and appropriate permissions granted. Having the watcher send a refresh for a Secret does not automatically change passwords on the backend or make a running connection pool pick up new credentials.

Scaling the watcher to two replicas must be paired with coordination if you want to avoid two active publishers running simultaneously. The `5.1.0` reference documentation includes watcher HA configuration tied to leader election; do not assume that feature exists or is enabled by default in every release line.

Leader election helps pick the active publisher. It does not turn the refresh distribution path into an exactly-once transaction and does not prove every instance applied the update successfully.

## 12. RBAC, HTTP Security, and NetworkPolicy Are Three Different Layers

A `403 Forbidden` error from the Kubernetes API and a `403` error from an application endpoint have different root causes and fixes:

| Connection Path | Relevant Identity/Policy |
|---|---|
| Watcher → Kubernetes API | ServiceAccount, token, Role/RoleBinding |
| API-using application → Kubernetes API | Application's own identity and permissions |
| Watcher → Application Actuator | HTTP security, authentication, endpoint authorization |
| Watcher/application → broker | Broker identity, ACLs, and connection settings |
| Pod-to-Pod connectivity | NetworkPolicy, routing, service mesh if present |

Kubernetes RBAC does not authenticate an HTTP request to Actuator. Opening a NetworkPolicy does not automatically authorize Spring Security to handle management requests.

Do not expose the refresh endpoint to the Internet just because the watcher needs to call it. Design an internal management path and caller identity compatible with the supported mechanisms. If HTTP security uses CSRF checks, management POST requests must also be handled according to the designed security configuration.

Spring Boot describes endpoint exposure and protection in [Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 13. What Happens When a Component Fails?

| Failure Point | Symptom | Architectural Analysis |
|---|---|---|
| Watcher cannot read API | Fails to observe sources, permission/connection errors | Check token, RBAC, and watcher namespaces |
| Source not selected | ConfigMap edited but no signal emitted | Check labels and source selection configuration |
| Wrong application mapping | Cannot find `ServiceInstance`s to call | Check application name, annotations, and discovery |
| HTTP to application fails | Timeout, connection refused, 401/403/404 | Check IP, port, path, network, and HTTP security |
| Application cannot read source | Refresh received but config reload fails | Check source configuration and application permissions |
| File not yet updated | Refresh still reads old version | Compare mount path, delay, and read version |
| Bean cannot update | New Environment but old behavior | Examine bean/client lifecycle and refresh capability |
| Only some Pods change | Inconsistent behavior across replicas | Check each instance individually, not just via Service |
| Broker failure in Bus approach | Events do not reach receivers | Check publisher, broker, routing, and consumers |

If the watcher stops, new Pods can still start up and load the current configuration through their independent data path. Running Pods, however, may not receive update signals during that period.

Do not rely on an assumption that all missed changes will be replayed and applied exactly once after the watcher recovers. Operational design must re-verify the effective configuration on instances and provide an authorized recovery path.

A Ready watcher only proves the health status checked by the watcher's probes. It does not replace an end-to-end check from source change to application behavior.

## 14. Observing a Complete Update Flow

Assume the application, Service, API permissions, watcher, and management path are already configured in a lab environment.

### 14.1. Establishing a Baseline

Read the source and list Pods:

```bash
kubectl get configmap orders-runtime -n shop
kubectl get service orders -n shop
kubectl get pods -n shop -l app.kubernetes.io/name=orders
kubectl get pods -n shop -l app.kubernetes.io/name=config-watcher
```

Verify `/internal/config-view` on each Pod to be inspected. You can port-forward to a specific Pod:

```bash
kubectl port-forward -n shop pod/ORDERS_POD_NAME 18080:8080
```

In another terminal, with an authorized internal path:

```bash
curl http://localhost:18080/internal/config-view
```

Replace `ORDERS_POD_NAME` with the actual name; add the corresponding authentication mechanism if the endpoint is protected. Stop the current port-forward before switching to another Pod.

Sample output before the update:

```json
{
  "releaseId": "runtime-r1",
  "checkoutTimeout": "PT2S"
}
```

### 14.2. Updating Data and Tracking Each Stage

Edit the ConfigMap to change `app.release-id` to `runtime-r2` and the timeout to `3s`, keeping the source selection metadata and target mapping intact:

```bash
kubectl edit configmap orders-runtime -n shop
kubectl logs deployment/config-watcher -n shop --tail=100
```

After an appropriate wait, check each target Pod. Expected output for the example:

```json
{
  "releaseId": "runtime-r2",
  "checkoutTimeout": "PT3S"
}
```

`PT3S` is Java's `Duration` representation in the example, not proof that an HTTP client not yet wired into the code has changed its timeout. For a real service, add a business test that exercises the actual resource being updated.

Pods do not necessarily get recreated during a refresh flow. Record the Pod UID and restart count to distinguish an in-process refresh from a rollout or crash that happened at the same time.

## 15. Limitations to Factor Into Design

The watcher does not by itself guarantee:

- All replicas switch configuration simultaneously.
- Environment variables of a running process are updated.
- Volume references switch from a V1 source to a V2 source.
- Every bean, connection pool, or TLS context refreshes safely.
- ConfigMap, Secret, and backend state are applied atomically.
- One event always corresponds to exactly one refresh.
- Bad configuration is completely rolled back automatically.
- Delaying notifications equals debouncing or rate limiting.

A refresh may merely invalidate a bean so it is recreated on next use. Therefore, a successful HTTP response still must be verified against the configuration identifier and effective behavior.

Consecutive changes can also trigger multiple refreshes close together. How to handle this depends on requirements: batching publications, watching fewer sources, throttling signal emission, or integrating an intentional coordinator.

If choosing shutdown/restart instead of refresh per a release's capabilities, treat it as a different lifecycle strategy. Do not describe it as if the JVM always stays up and only swaps a few properties.

## 16. When Should You Introduce the Watcher?

| Need | Suitable Design Direction to Consider |
|---|---|
| Config read only at startup, release traceability required | Versioned ConfigMap/Secret and rollout |
| A few business properties truly support runtime changes | Watcher and verified refresh mechanism |
| Only need Service DNS and Kubernetes load balancing | Pick the right feature; do not add the watcher just because you run on Kubernetes |
| Multiple apps already use Bus | Evaluate the messaging approach and receiving scope |
| Do not want apps calling the Kubernetes API to read config | Volume mount, accounting for delay and reload capability |
| Changing connections, credentials, or complex initialization structures | Check refreshability; roll out if refresh conditions are not met |

A clear architecture description must be able to answer:

1. Which sources does the watcher monitor, and in which namespaces?
2. Which metadata maps sources to applications?
3. Who discovers instances, and do signals travel over HTTP or a broker?
4. Do applications read data via the API or via files?
5. Which objects can update in place, and which require starting a new process?
6. Which identities and policies authorize each connection path?
7. What evidence shows that each instance is using the right configuration version?

Once these questions are answered, Configuration Watcher becomes a component with a concrete role in the system, with clearly defined data paths, management paths, and operational boundaries.
