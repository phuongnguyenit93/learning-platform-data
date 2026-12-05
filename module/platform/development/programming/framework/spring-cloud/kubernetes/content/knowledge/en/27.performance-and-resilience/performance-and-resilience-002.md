# Caches, Informers, and Usage Scope by Client Type

## Objectives and Scope

In the **Performance and Resilience** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains why the same call to `DiscoveryClient.getInstances("inventory")` might read from in-memory data, call the Kubernetes API, or call a Discovery Server. Understanding the actual execution path helps you place caches appropriately, limit the data being watched, and predict what happens when Pods or connectivity to the control plane change.

After this lesson, you can:

- Distinguish the informer cache, Spring Cloud LoadBalancer's instance list cache, and configuration loaded into the Spring Environment.
- Compare Fabric8, Kubernetes Java Client, and HTTP DiscoveryClient by query location, cache, and RBAC.
- Explain initial sync, LIST/WATCH, reconnect, resync, and the risk of using stale endpoints.
- Design namespace scope, resources, and access permissions aligned with discovery or ConfigMap/Secret update needs.
- Set up measurements that evaluate both API cost and how quickly non-serving instances are removed.

**Baseline version:** the implementation comparisons and configuration examples below use **Spring Cloud Kubernetes 3.3.3**, **Endpoints**-based discovery, and Spring Cloud Commons 4.3.x within a compatible release train. This is a baseline for verifying behavior, not a recommendation to upgrade or downgrade a project's version. When using another branch, re-check the implementation, configuration metadata, and BOM; do not infer caching behavior solely from the client library name.

Prerequisites: Kubernetes Services, Pod readiness, namespaces, ServiceAccount/RoleBinding, and adding starters via the Spring Cloud BOM. You do not need to write informers manually to use discovery auto-configured by Spring Cloud Kubernetes.

## 1. Start from the Path of a Request

Suppose `orders` needs to call `inventory`. There are two independent questions:

1. **Address selection:** which instance list is fetched and which address is chosen?
2. **Sending the request:** does the HTTP connection to the chosen address succeed?

The discovery cache directly affects the first question. A list read very quickly can still contain a Pod IP that has already been replaced; conversely, a fresh list does not guarantee the business request will succeed.

```mermaid
flowchart LR
    R[orders receives request] --> LB[Spring Cloud LoadBalancer]
    LB --> C{Instance cache available?}
    C -->|Valid data exists| S[Select ServiceInstance]
    C -->|None| D[DiscoveryClient]
    D --> P{Implementation and version}
    P --> F[Query Kubernetes API]
    P --> I[Read local informer cache]
    P --> H[Call HTTP Discovery Server]
    F --> S
    I --> S
    H --> S
    S --> B[Call inventory]
```

This diagram illustrates architectural possibilities. Which branch is actually taken depends on the starter, auto-configuration, and active `ServiceInstanceListSupplier` chain.

Reasoning example: if business traffic increases from 100 to 1,000 requests/second and GET/LIST calls to the Kubernetes API increase roughly in proportion, look for an uncached direct query path. If API traffic stays nearly constant while heap grows with the number of Services/endpoints in the cluster, inspect the informer scope and the number of cache copies.

## 2. State Layers Commonly Grouped Under "Cache"

| Layer | Held contents | How it changes | Diagnostic question |
| --- | --- | --- | --- |
| Informer cache | In-process copy of resources such as Services and Endpoints | Initial sync followed by updates via watch | Has the cache synced, and is the watch still active? |
| LoadBalancer cache | List of `ServiceInstance` keyed by service ID | Expiration or refresh/eviction mechanism of the active supplier | How long does a stale list stay alive in this layer? |
| Spring Environment and config beans | Values read from configuration sources | Source reload and appropriate refresh/rebind or restart | Have consuming beans received the new value? |
| Custom business cache | Prices, inventory, or processing results | Application rules | Is it accidentally confused with discovery state? |

These layers have different keys, lifecycles, and correctness criteria. Increasing a business cache TTL will not fix a broken discovery watch. Decreasing LoadBalancer TTL will not restart an informer failing on RBAC.

Specifically, an informer cache does not require `@EnableCaching` or a Spring `CacheManager` to exist. Likewise, `spring.cache.*` settings do not automatically control the memory used by the Kubernetes client library for informers.

## 3. How Does an Informer Work?

### 3.1. Syncing a Local Copy Instead of Reading Everything Every Time

The standard model reads an initial set of resources, stores state along with `resourceVersion`, and then receives changes over WATCH to update the local copy. When watch history is no longer available, the client must recover state, typically by relisting and then resuming the watch. Kubernetes may return `410 Gone` for a version that is too old; `resourceVersion` is an opaque value, not a timestamp for applications to subtract or compare numerically. See [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

```mermaid
sequenceDiagram
    participant A as Application
    participant I as Informer and cache
    participant K as Kubernetes API
    I->>K: LIST within configured scope
    K-->>I: Initial state and resourceVersion
    I->>I: Populate cache, complete initial sync
    I->>K: WATCH from appropriate resourceVersion
    A->>I: getInstances via lister
    I-->>A: Current snapshot
    K-->>I: Resource added, modified, or deleted
    I->>I: Update cache
    Note over I,K: If watch is interrupted, client reconnects or resynchronizes
```

This is the traditional LIST/WATCH explanatory model; stream initialization details can vary by client library and Kubernetes API version. Do not write business code that depends on exact connection counts or the exact callback sequence shown in the diagram.

### 3.2. Three Terms That Must Be Separated

- **Initial sync:** the informer has loaded its starting state. It answers whether the application can begin reading a meaningful dataset.
- **Relist:** re-reading resources from the API to recover or rebuild state when needed.
- **Resync:** depending on implementation, passing already-known objects back through the processing pipeline. Do not treat a resync period as a guarantee that all objects are re-downloaded from the API on every interval.

`hasSynced()` does not prove data will remain fresh afterward. A synced cache can continue holding the last known state while the connection is broken. Similarly, a quiet namespace with no new events does not prove a watch is dead; observe errors, reconnects, and connection state.

By design, treat an informer as an **eventually consistent** copy. If two resources change close together, do not assume both caches update atomically as a transaction. Custom handlers should be idempotent, offload heavy work via a bounded queue, and re-read current state when processing. Avoid creating new informers or clients per HTTP request.

### 3.3. What Scope Does a Shared Informer Share?

The word `shared` usually refers to sharing a matching watch/cache mechanism within a single process and factory, not automatically creating a cache shared across all Pods. Verify whether actual resources, namespaces, and selectors share the same scope before concluding two consumers share one watch.

If 40 replicas each enable direct discovery with an informer, budget for 40 local state copies. Scaling application replicas can increase both aggregate heap and event fan-out from the API, even when individual `getInstances()` calls make no network requests.

## 4. Scope by Client Type

### 4.1. Comparison Table for the 3.3.3 Baseline

| Discovery option | Primary read path in Endpoints example | Where does cache/watch live? | Consequences to measure |
| --- | --- | --- | --- |
| Fabric8, starter `spring-cloud-starter-kubernetes-fabric8` | Discovery implementation queries via Fabric8 client | Do not infer an informer cache for discovery just because Fabric8 supports informers | API query frequency can grow with discovery call frequency |
| Kubernetes Java Client, starter `spring-cloud-starter-kubernetes-client` | `KubernetesInformerDiscoveryClient` reads Services/Endpoints via listers | Informer/cache inside the application Pod | Initial sync cost, memory, and event propagation latency |
| HTTP, starter `spring-cloud-starter-kubernetes-discoveryclient` | Application queries Spring Cloud Kubernetes Discovery Server | Kubernetes access and related state on the server side; application-side cache is a separate layer | HTTP latency, server availability, and request load from all applications |

The Fabric8 row in the table is verified from [KubernetesDiscoveryClient 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/KubernetesDiscoveryClient.java); the Kubernetes Java Client row from [KubernetesInformerDiscoveryClient 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-discovery/src/main/java/org/springframework/cloud/kubernetes/client/discovery/KubernetesInformerDiscoveryClient.java). Starters and configuration locations for the HTTP client are described in [DiscoveryClient reference 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

### 4.2. Fabric8: Library Capabilities Differ from the Discovery Execution Path

Fabric8 provides watch/informer APIs, but an application only benefits from that cache when the execution path actually uses it. In the Endpoints implementation examined here, `getInstances()` fetches endpoints and reads Services via the client. Adding informer wait settings does not automatically turn this call path into a cache read.

For an application using Fabric8 at this baseline, LoadBalancer caching can reduce discovery query counts for calls routed through LoadBalancer. A diagnostic endpoint calling `DiscoveryClient` directly may still go straight to the API and bypass that cache. Always measure the exact call path used by production traffic.

### 4.3. Kubernetes Java Client: Listers Read a Local Copy

In the Endpoints path at this baseline, auto-configuration creates informers for Services/Endpoints and corresponding listers. You can cross-check [KubernetesClientInformerAutoConfiguration 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-discovery/src/main/java/org/springframework/cloud/kubernetes/client/discovery/KubernetesClientInformerAutoConfiguration.java).

Do not overgeneralize that to "no application operation ever calls the API." For example, enabling Pod metadata enrichment can add Pod lookups; ConfigMaps/Secrets and health contributors also have separate read paths. When building an API budget, list all enabled features rather than counting only `getInstances()`.

A populated cache reduces immediate reliance on the control plane for subsequent reads. It does not persist data across Pod restarts and does not guarantee address selection remains accurate during an extended network outage.

### 4.4. HTTP Client: Move the Access Point, Add a Dependency

An application using only HTTP discovery may not need Kubernetes API permissions **for discovery alone**. Discovery namespaces and filters must be configured on the Discovery Server. If the application itself also reads ConfigMaps/Secrets via the API, permissions for those features still need separate evaluation.

Two-sided example, using the corresponding 3.3.3 server:

```yaml
# HTTP discovery application side
spring:
  cloud:
    kubernetes:
      discovery:
        discovery-server-url: http://discovery-server.platform.svc.cluster.local:80
```

```yaml
# Env snippet in the Discovery Server Deployment
env:
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALL_NAMESPACES
    value: "false"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
    value: shop
```

The `discovery-server` Service and port `80` are example assumptions that must match actual manifests. Centralizing discovery can reduce the number of processes directly holding Kubernetes connections, yet every application now depends on the server, the network path to it, and its capacity to handle centralized load. Do not deploy the server simply assuming caching will automatically be better.

## 5. Limit Scope Before Growing Caches

The cost of holding state can be estimated with the model:

```text
Approximate total memory
  ≈ replica count × sum(retained objects × heap size per object)
    + indexes, queues, and supporting structures

Approximate startup cost
  ≈ initial sync payload × replicas starting concurrently

Approximate event cost
  ≈ change rate in scope × matching watchers
```

This is a hypothesis-building model, not an exact RAM calculation formula. Wire JSON and Java objects in the heap differ in size; object count does not fully reflect the number of addresses packed inside an Endpoints object.

Constructed example: an application only needs the `shop` namespace, yet is configured to watch 15 namespaces of similar scale. If each namespace holds 400 objects of interest and there are 30 replicas, the broader scope can raise the total number of logical copies from roughly `400 × 30 = 12,000` to `15 × 400 × 30 = 180,000`. Selectors, indexes, and implementation details can change actual numbers; the calculation illustrates why scope must be measured.

### 5.1. Namespaces, Labels, and SpEL Have Different Effects

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop
        service-labels:
          discovery-scope: storefront
```

Namespaces bound the set of addresses the application needs to see. Labels express Service groupings by purpose. SpEL provides attribute-based filtering but is typically evaluated after objects have already been fetched.

**Implementation-dependent note:** in the default Kubernetes Java Client 3.3.3 informer path examined here, the informer loads Services by namespace and discovery then checks labels against lister data. Therefore, do not claim `service-labels` always shrinks the informer cache or reduces WATCH traffic. Conversely, the corresponding Fabric8 utilities have a path that sends label filters to the API; see [Fabric8KubernetesDiscoveryClientUtils 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/Fabric8KubernetesDiscoveryClientUtils.java).

To prove a filter saves resources, inspect the selectors on LIST/WATCH requests and the actual object count in cache. A shorter discovery result list alone is insufficient proof.

Do not enable multiple namespace modes simultaneously and rely on a precedence order remembered from another version. In the example, explicitly set `all-namespaces: false` and list only the required namespaces.

### 5.2. EndpointSlice Is a Resource Choice, Not a Cache Switch

In supported discovery configurations, `spring.cloud.kubernetes.discovery.use-endpoint-slices=true` switches to the EndpointSlice path; verify the corresponding implementation and `discovery.k8s.io/endpointslices` permissions. EndpointSlice splits endpoint sets across multiple objects to support large scale. Switching does not remove the need to measure address counts, payloads, and convergence speed. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Do not simply change the resource name in a Role and consider the migration complete. Verify that the configuration binds, which discovery/supplier classes are created, and which API requests actually occur. The hands-on section below keeps Endpoints to compare variables consistently.

## 6. Waiting for Cache Readiness and Startup Handling

With Kubernetes Java Client 3.3.3, you can express an explicit startup policy:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        wait-cache-ready: true
        cache-loading-timeout-seconds: 60
```

`wait-cache-ready` and the timeout above are documented in [Common application properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html). They govern waiting for the initial cache in implementations that use them; they are not a TTL and not an age limit once the application is running.

When the timeout expires before the cache is ready, the initialization path may fail startup if waiting is required to succeed. Disabling this requirement allows startup to proceed after a wait failure, but does not produce a valid endpoint list. Cross-check [informer initialization logic 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-discovery/src/main/java/org/springframework/cloud/kubernetes/client/discovery/KubernetesDiscoveryClientUtils.java).

Distinguish three operational situations:

| Situation | Risk | Policy decision needed |
| --- | --- | --- |
| New Pod, never synced yet | Empty or incomplete list from the start | Do not accept traffic requiring discovery yet; fix connectivity/permissions first |
| Running Pod, watch interrupted | Still reads fast, but state may grow stale | Monitor lost updates and set acceptable staleness limits per SLO |
| Service genuinely has no ready endpoints | Cache may be completely accurate returning empty | Return an appropriate error, meaningful fallback, or bounded wait for recovery |

A startup probe gives startup time to complete; readiness determines whether the Pod receives traffic. Liveness should reflect whether the process itself can continue operating. Tying every transient API error to liveness can trigger simultaneous restart waves, causing even more initial syncs. Probe semantics are explained in [Kubernetes probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Applications must define appropriate readiness checks if they want to tie readiness to discovery state; merely declaring an HTTP probe path does not automatically create a cache-age check.

## 7. Deciding Whether LoadBalancer Caching Is Needed

Spring Cloud LoadBalancer has its own instance list cache, with TTL configured via `spring.cloud.loadbalancer.cache.ttl`; Commons 4.3 docs state a default TTL of 35 seconds. If DiscoveryClient already caches, consider disabling LoadBalancer caching to avoid holding an extra snapshot. See [LoadBalancer caching 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/loadbalancer.html#loadbalancer-caching).

### 7.1. When an Informer Already Supplies Local Data

Starting configuration for **Kubernetes Java Client with a verified informer path**:

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: false
```

The design rationale is to remove a layer that could retain stale addresses after the informer has received updates. Confirm the actual supplier chain: per-client configurations or custom suppliers can make the execution path differ from default auto-configuration.

### 7.2. When Discovery Requires Network Calls

With Fabric8 at this baseline or an HTTP client calling a server, you can test a short TTL and then measure load and convergence latency:

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        ttl: 5s
```

`5s` is an experimental value, not a universal optimum. If each cache holds a service receiving continuous traffic, 60 replicas with a 5-second TTL can generate roughly 12 list refreshes/second in an ideal model. Do not equate this figure with 12 Kubernetes API requests: each refresh may generate multiple API requests or just one HTTP request to a server.

Staleness example: Pod A is removed at `t0`; the informer reflects the change at `t1`; LoadBalancer happened to cache the old snapshot just before `t1`. It can still pick A until the snapshot expires or is invalidated according to the active mechanism. Therefore:

```text
Delay until application stops picking stale address
  ≈ latency to receive change at discovery source
    + remaining lifetime of the upstream snapshot
    + scheduling and instance selection time
```

This is a reasoning model, not a hard bound. A disconnected watch can lengthen the first term; event-based invalidation or supplier configuration can shorten the second term.

Catalog Watch heartbeat emission is a separate mechanism from the Kubernetes WATCH stream feeding informers. Do not use `catalog-services-watch-delay` as a cache TTL or as a guaranteed interval for new endpoints appearing. With HTTP discovery, catalog watch also has separate configuration on both client and server; when needed, verify against the exact version before enabling.

## 8. ConfigMap, Secret, and Configuration Watcher

Discovery tracks serving addresses; Configuration Watcher tracks configuration source changes and emits refresh notifications. A Service/Endpoints cache does not automatically update the Spring Environment.

For mounted ConfigMaps/Secrets, files inside the container may update before or after the application receives a notification. Configuration injected via environment variables does not change automatically in a running process; mounting via `subPath` also does not receive ConfigMap updates like a normal volume mount. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

In **Configuration Watcher 3.3**, distinguish:

- Labels `spring.cloud.kubernetes.config: "true"` or `spring.cloud.kubernetes.secret: "true"` determine which sources trigger notifications.
- The watcher's informer filtering mechanism is a separate setting; 3.3 docs describe `SPRING_CLOUD_KUBERNETES_CONFIG_INFORMER_ENABLED=TRUE` along with the label `spring.cloud.kubernetes.config.informer.enabled: "true"`.
- Watcher namespaces are configured via `SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0` and subsequent entries, not inherited from another application's discovery namespace list.

Reference: [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html). Do not carry these exact settings to another version without checking.

An update workflow must verify the full chain: source changes → watcher receives event → notification reaches the right application/replicas → application reloads new value → consuming beans reflect that value. Measure end-to-end duration rather than just counting event logs.

Hypothetical example: the team expects configuration to take effect within 20 seconds, yet mounted files sometimes take 12 seconds to update. Sending refresh immediately when the watcher receives the event can cause applications to re-read the old file. Choose the delay based on cluster observation, verify the active value in use, and provide a recovery path when refresh falls short.

In-process reload via `spring.cloud.kubernetes.reload.*` has been marked deprecated; [PropertySource Reload 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html) points to Configuration Watcher as the replacement. Do not also enable in-process reload just to "have an informer," as it opens an additional watch and refresh lifecycle.

For Secrets, avoid enabling bulk read/watch if the application only needs a mounted file and tolerates a rollout on change. Selectors help limit requested data within a given path, but do not replace authorization. Never write Secret values to logs or cache diagnostic endpoints.

## 9. RBAC Must Match Resources Actually Accessed

The example below is for the `orders` application in the `shop` namespace, with discovery using Services/Endpoints. It separates discovery permissions from Pod read-by-name permissions to support Pod info integration if needed:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-discovery
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: orders-discovery
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-reader
```

The `orders` Deployment must set `spec.template.spec.serviceAccountName: orders-discovery`. If watching other namespaces, create appropriate roles/bindings in the target namespaces; adding a namespace name to config does not automatically grant permissions.

This Role excludes ConfigMaps/Secrets. When switching to EndpointSlice, add the appropriate permissions for that resource after checking the execution path. When enabling features that list/watch Pods, `get` on Pods here is also insufficient.

`get`, `list`, and `watch` are distinct permissions. A successful GET test does not prove an informer can initialize and watch. Kubernetes RBAC does not treat application label selectors as security boundaries; `resourceNames` restrictions on LIST/WATCH also require matching field selectors from the client. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Verification commands from an admin account permitted to impersonate:

```powershell
kubectl auth can-i get services --namespace shop --as system:serviceaccount:shop:orders-discovery
kubectl auth can-i list services --namespace shop --as system:serviceaccount:shop:orders-discovery
kubectl auth can-i watch services --namespace shop --as system:serviceaccount:shop:orders-discovery
kubectl auth can-i list endpoints --namespace shop --as system:serviceaccount:shop:orders-discovery
kubectl auth can-i watch endpoints --namespace shop --as system:serviceaccount:shop:orders-discovery
```

If the current account lacks impersonation permission, errors from `--as` commands are not conclusions about the ServiceAccount's permissions. Ask an administrator to check or use a properly authorized verification context.

## 10. Hands-On: Measuring Cost and Convergence Latency

### 10.1. Lab Prerequisites

Use a test cluster with namespace `shop`, an `inventory` Deployment initially at 3 ready replicas, and an `inventory` Service selecting those Pods with a port named `http`. Have a Spring Boot `orders` application with Web MVC and Actuator. These are environmental prerequisites to prepare; the snippets below add discovery observability and are not complete manifests for the whole system.

Using a compatible BOM, choose **one** discovery starter: Kubernetes Java Client or Fabric8. If testing the LoadBalancer path, add `org.springframework.cloud:spring-cloud-starter-loadbalancer` and an integrated HTTP client. Do not include both Kubernetes discovery starters to compare them in the same process.

Initial setup for the **Kubernetes Java Client 3.3.3** run:

```yaml
spring:
  application:
    name: orders
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: false
        include-not-ready-addresses: false
        wait-cache-ready: true
        cache-loading-timeout-seconds: 60
        metadata:
          add-pod-labels: false
          add-pod-annotations: false
    loadbalancer:
      cache:
        enabled: false
```

Keep test configuration in an appropriate project config source. Only enable ConfigMap/Secret/Watcher when measuring those features to avoid mixing costs from out-of-scope features.

### 10.2. Discovery Snapshot Reader Endpoint

Place this controller in a package scanned by the application, with discovery enabled and the corresponding starter present:

```java
package example.orders;

import java.util.List;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DiscoverySnapshotController {

    private final DiscoveryClient discoveryClient;

    public DiscoverySnapshotController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/inventory")
    public List<InstanceView> inventory() {
        return discoveryClient.getInstances("inventory").stream()
                .map(instance -> new InstanceView(
                        instance.getHost(), instance.getPort()))
                .toList();
    }

    public record InstanceView(String host, int port) {}
}
```

This endpoint is for internal testing only, contains no Secret values, and should not publicly expose internal address lists. It **calls DiscoveryClient directly**, so it does not measure LoadBalancer TTL.

First terminal:

```powershell
kubectl -n shop port-forward deployment/orders 8080:8080
```

Second terminal, sampling to stdout:

```powershell
1..100 | ForEach-Object {
    $snapshot = Invoke-RestMethod -Uri 'http://localhost:8080/internal/discovery/inventory'
    [pscustomobject]@{
        ObservedAt = [DateTimeOffset]::UtcNow.ToString('o')
        Instances = ConvertTo-Json -InputObject @($snapshot) -Compress
    }
    Start-Sleep -Milliseconds 200
}
```

Do not expect the list order to remain fixed. When comparing, treat each `host:port` as a set element and ignore ordering-only differences.

### 10.3. Three Independent Verification Runs

**Run A — steady state.** Wait for cache sync, record baseline API traffic, then call the diagnostic endpoint repeatedly. With the Java informer path, repeated Service/Endpoints reads are expected to mostly use the cache; WATCH and other background activities still occur. If GET/LIST spikes with call frequency, inspect the implementation and enabled features.

**Run B — endpoint changes.** In the test cluster, scale `inventory` from 3 down to 2 and then restore:

```powershell
kubectl -n shop scale deployment/inventory --replicas=2
kubectl -n shop get endpoints inventory --watch
# After observing sufficiently, stop the watch with Ctrl+C.
kubectl -n shop scale deployment/inventory --replicas=3
kubectl -n shop rollout status deployment/inventory
```

While the watch runs, continue sampling in another terminal. Measure from the moment the change appears in the cluster resource to the moment the application's instance set reflects it. Note clock synchronization and sampling resolution; do not attribute the entire scale/termination duration to the cache.

**Run C — actual LoadBalancer path.** Call a business endpoint on `orders` that uses a LoadBalancer-integrated HTTP client and log/trace the selected downstream address. Test cache disabled and cache TTL 5 seconds, changing one variable per run. Do not simply re-run the snapshot endpoint and conclude TTL has no effect.

To compare Fabric8 at this baseline, deploy a separate run with the Fabric8 starter and the same namespace scope. Separate discovery call counts from API request counts; results should show both GET/LIST and WATCH, not just HTTP latency of the diagnostic endpoint.

### 10.4. Recording Table

| Metric | Why needed | How to read results |
| --- | --- | --- |
| Time from startup to initial sync | Detect cache loading cost and permission errors | Separate cold startup from steady state |
| GET/LIST/WATCH by resource and caller | Identify direct queries, fan-out, and reconnects | Use available audit/telemetry; check data-access permissions |
| Heap/RSS and GC | Identify object retention overhead | Compare at same scope, replica count, and load |
| Time to drop stale endpoints | Measure stale snapshot risk | Report p95/p99 across multiple changes |
| Error rate during rollout | Assess business impact | Correlate with selected address, readiness, and timeouts |

Do not assume every version exports the same built-in informer metrics. If adding custom metrics, clearly define their meaning and avoid tags like Pod IP or resourceVersion that cause high time-series cardinality.

## 11. When the API Is Interrupted: How Far Does Cache Help?

Hypothetical scenario: `orders` has already synced, then loses connectivity to the API for 90 seconds while still able to reach `inventory`. Some requests can continue to be served using cached addresses. If `inventory` rolls out during that window, the stale list becomes increasingly unreliable.

In an authorized test environment, simulate connection loss using the environment's network controls and observe separately: running applications, newly starting Pods, and watch recovery. Do not delete Services or alter DNS just to fake an API outage, because that changes a different component.

The test should answer:

1. Is the stale cache still used or do call paths start failing immediately?
2. Can new Pods complete initial sync, and how does readiness status behave?
3. Are there repeated reconnects/relists driving up control plane load when connectivity returns?
4. After recovery, are endpoints deleted during the outage removed?
5. Do business errors exceed the accepted error budget?

Keep timeouts and retries bounded according to operation semantics. A cache does not make an order-creation command safe to retry repeatedly; retrying writes requires proper idempotency mechanisms. Avoid adding unbounded outer retry loops around the client's reconnect mechanism.

## 12. Choosing Features Actually Needed for Deployment

| Need | Starting option to evaluate | Conditions to verify |
| --- | --- | --- |
| Only call a stable Service by name | Kubernetes DNS and Service | No need to select Pods or custom metadata in Java |
| Need instance selection via Spring Cloud | Appropriate discovery implementation and LoadBalancer | Cache location, supplier path, endpoint removal latency |
| Many replicas, large watch scope | Narrow namespaces/resources first; consider HTTP Discovery Server if operationally justified | Centralization cost, availability, and server permissions |
| Receive config only at rollout | Mount or inject config per deployment design | No need for a continuous watch/refresh loop |
| Need dynamic ConfigMap/Secret updates | Configuration Watcher and supported refresh method | New source, notifications, beans, and all replicas converge |

Kubernetes LoadBalancer's `SERVICE` mode still performs Service lookup per the integration's logic; do not treat switching to `SERVICE` as automatically eliminating all Kubernetes API access. If you only need to call a Service DNS name using a standard HTTP client, that is a different architecture and may not need Spring Cloud Kubernetes discovery at all. See [LoadBalancer for Kubernetes 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

The final decision should document four things: what data is retained, who updates it, which resource/namespace scope may be read, and how long the application tolerates stale data. Once these four items are clear, tuning TTLs, choosing informers, or deploying a watcher will have concrete measurement targets.

## 13. Self-Check Questions

- If `getInstances()` is very fast during an API outage, can you conclude endpoints are still accurate? **No; distinguish read speed from snapshot freshness.**
- If lowering LoadBalancer TTL does not change the direct snapshot endpoint, is the configuration definitely wrong? **No; the two measurements traverse different layers.**
- If labels shrink discovery results, can you conclude the informer uses less RAM? **Not yet; verify where the selector is applied and which objects are actually retained.**
- If the discovery informer is working, will changing a Secret automatically refresh beans? **No; an appropriate config read and apply flow is required.**
- If the Java informer cache is already in-process, does RBAC still matter? **Yes; initial sync, reconnects, and features reading other resources still require appropriate permissions.**
