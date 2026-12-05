# DiscoveryClient in the Spring Cloud Commons Model

## 1. What problem does DiscoveryClient solve?

A Spring Cloud application may need to find the address of another service without hard-coding a list of Pods. Spring Cloud Commons provides the DiscoveryClient abstraction so the calling layer can ask:

~~~text
"Which instances currently exist for the service named inventory-service?"
~~~

The consuming layer does not necessarily know whether the discovery backend is Kubernetes, Eureka, Consul, or another system. The specific backend provides a suitable implementation, while the application works with the ServiceInstance concept.

In a Kubernetes environment, the implementation can fetch data from Services, EndpointSlices, or related resources and convert it into a list of instances. However, DiscoveryClient is not the Kubernetes API server and does not replace a Service. It is an application-side abstraction layer:

~~~text
Spring Application
    |
    v
Spring Cloud Commons DiscoveryClient
    |
    v
Kubernetes discovery integration
    |
    v
Kubernetes client -> Service/EndpointSlice/API server
~~~

If an application only calls a fixed Service via DNS, DiscoveryClient may not be necessary. If the application needs the instance list, metadata, dynamic selection, or Spring Cloud LoadBalancer integration, this abstraction provides clearer value.

This lesson belongs to the **Service Discovery** section of the **Spring Cloud Kubernetes** module. The goal is to understand the role of DiscoveryClient, how the Kubernetes implementation provides ServiceInstance objects, and the prerequisites to check before using discovery in a Spring application.

## 2. Spring Cloud Commons creates a boundary between caller and backend

The calling layer should not depend directly on the Kubernetes model if the requirement is only to look up instances. It can use the common abstraction:

~~~java
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;

import java.util.List;

class InventoryLocator {

    private final DiscoveryClient discoveryClient;

    InventoryLocator(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    List<ServiceInstance> instances() {
        return discoveryClient.getInstances("inventory-service");
    }
}
~~~

The code above only illustrates the idea. The service ID name, bean, and injection style depend on the application. The caller does not directly know about EndpointSlices or namespaces if the backend has already converted the data into ServiceInstance objects.

Information typically present in a ServiceInstance:

- Service ID.
- Host or instance address.
- Port.
- Scheme or secure flag.
- Backend-specific metadata.
- URI constructed from the components above.

The backend may return an empty list if the service ID does not exist, the namespace is wrong, endpoints are not ready, a filter excludes the instances, the cache is not yet synchronized, or the client lacks API read permissions. An empty list does not by itself indicate the cause.

The abstraction makes it easier to swap backends, but it does not eliminate operational differences. Kubernetes still has readiness, namespaces, RBAC, watches, caching, and convergence latency. The caller needs to handle missing instances and service call failures.

## 3. Blocking and reactive discovery

Spring Cloud Commons has a blocking integration path and, in some stacks, a reactive DiscoveryClient. You need to choose the path that matches the application:

| Application model | What to check |
|---|---|
| Spring MVC/blocking | Blocking DiscoveryClient and blocking HTTP client |
| Spring WebFlux/reactive | Reactive discovery path and reactive HTTP client |
| Application with both | Bean candidates, adapters, and how LoadBalancer selects a supplier |
| DNS-only calls | Discovery abstraction may not be needed |

Do not call blocking discovery on the event loop of a reactive application if the implementation performs I/O or waits on the API. Conversely, do not add the reactive abstraction just because another dependency is present.

Bean names and properties can vary by version. Check the types, auto-configuration, and startup logs instead of guessing a fixed bean name. If multiple implementations exist, determine which implementation is selected and why.

A discovery call may read from a cache instead of calling the API on every invocation:

~~~text
Caller -> DiscoveryClient -> cache
                         |
                         '-- watch/list Kubernetes when refresh is needed
~~~

This is good for API load, but it introduces data latency. The caller should not treat the instance list as instantaneously consistent state.

## 4. DiscoveryClient and Kubernetes Service

A Kubernetes Service provides a stable name and access point. DiscoveryClient can provide more detailed information depending on the integration:

~~~text
Service/DNS
  -> call a stable name
  -> Kubernetes selects the backend

DiscoveryClient
  -> retrieve the ServiceInstance list
  -> application or LoadBalancer selects an instance
~~~

Comparison:

| Need | Service/DNS | DiscoveryClient |
|---|---|---|
| Calling a Service with a known name | Suitable, simple | May be redundant |
| No need to read API from Pod | Usually achieved | Usually requires API integration |
| Needing an instance list | Not directly exposed to caller | More suitable |
| Needing instance metadata | Limited | Can be supported depending on backend |
| Client-side load balancing | Not its primary role | Provides the instance source |
| Namespace scope | Full DNS name or configuration | Discovery scope and RBAC |

If Order only calls inventory-service in the shop namespace, a full DNS URL may be sufficient:

~~~text
http://inventory-service.shop.svc.cluster.local:8080
~~~

If Order needs to select an instance based on metadata or use Spring Cloud LoadBalancer, DiscoveryClient may make sense. Do not enable discovery just to retrieve the ClusterIP address that DNS already provides.

## 5. How the Kubernetes implementation turns resources into ServiceInstance

A Kubernetes integration may go through the following steps:

1. Receive the service ID and namespace scope.
2. Read the Service, EndpointSlice, or configured resources.
3. Filter resources by selector, labels, readiness, and port.
4. Convert the backend into ServiceInstance objects.
5. Cache the results and watch for changes.
6. Return the list to the caller or LoadBalancer.

Diagram:

~~~text
Service ID
    |
    v
Kubernetes discovery integration
    |
    +-- namespace filter
    +-- Service/EndpointSlice query
    +-- ready/port/filter rules
    '-- cache/watch
    |
    v
List<ServiceInstance>
~~~

Resource and filtering details depend on the release train, client implementation, and properties. Do not assume the implementation always reads Pods directly. Some lines rely on Service/EndpointSlice, while some modes or features require Pod metadata.

When investigating, determine:

- Which resources are read.
- Which API groups are called.
- Which namespaces are scanned.
- Which verbs are needed: get, list, watch.
- Whether unready endpoints are excluded.
- Which port is selected.
- Whether the host in ServiceInstance is a ClusterIP, Pod IP, or hostname.
- What metadata is forwarded to the caller.

If the host is a ClusterIP, the application-side LoadBalancer is not necessarily selecting Pods. If the host is a Pod IP, the application participates in client-side load balancing and must deal with caching, readiness, connection pools, and retries.

## 6. Service ID and namespace

DiscoveryClient typically takes a string service ID. When multiple namespaces have the same Service name, a simple string may not be enough to distinguish them.

Example:

~~~text
shop/inventory-service
billing/inventory-service
~~~

An integration may use a separate namespace property, metadata, or a service ID convention; there is no universal rule that every implementation automatically understands slashes. Check how the backend creates and filters ServiceInstance objects.

Strategies:

1. Each environment uses only a single namespace scope.
2. Use different Service names across namespaces.
3. Place the namespace in the target configuration.
4. Use metadata or a qualified service ID if supported by the integration.
5. Use full DNS for calls to a known namespace.

Do not mix multiple instances under the same service ID if the caller has no way to select the right tenant. A list that is technically valid can still cause incorrect business routing.

The current namespace also does not automatically determine the discovery scope. The client may read only the current namespace, read configured namespaces, or read multiple namespaces if RBAC allows.

## 7. DiscoveryClient and Spring Cloud LoadBalancer

Spring Cloud LoadBalancer typically uses a ServiceInstance source to choose an instance:

~~~text
Service ID
    -> DiscoveryClient/service instance supplier
    -> Spring Cloud LoadBalancer
    -> selected ServiceInstance
    -> HTTP client
~~~

LoadBalancer does not build the instance list on its own. Without discovery or an appropriate supplier, it cannot select a target.

It is necessary to clarify which layer is responsible for what:

| Component | Responsibility |
|---|---|
| Kubernetes Service | Access point, selector, and platform routing |
| DiscoveryClient | Retrieve instance list by service ID |
| ServiceInstance supplier | Provide the list to LoadBalancer |
| LoadBalancer | Select an instance |
| HTTP client | Connection, timeout, retry, and response handling |

If DiscoveryClient returns a ClusterIP as the host, Kubernetes may continue load balancing on the Service side. If it returns a Pod address, LoadBalancer selects the instance directly. These two styles behave differently when Pod readiness changes.

Things to verify:

- Does the service ID in the request match the discovery service ID?
- Is the list empty or stale?
- Does the connection pool hold onto old backends?
- Do retries repeat business operations?
- Are the port and scheme of the ServiceInstance correct?
- Is namespace metadata lost when passed through the supplier?

Do not enable multiple load balancing layers without knowing how each layer selects its target.

## 8. Configuring and enabling discovery

Property names depend on the Spring Cloud Kubernetes version. Conceptually, the application needs to distinguish:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: true
~~~

This is an illustrative example; refer to the release train's property metadata. Some applications also need to configure namespaces, label selectors, service filters, or how endpoints are read.

When enabling discovery, check:

- Does the discovery starter match the right Kubernetes client family?
- Does the auto-configuration match?
- Has the DiscoveryClient bean been created?
- Is the discovery property overridden by a profile or environment variable?
- Is the client running inside or outside the cluster?
- Does the ServiceAccount have permission to read the resources?

Do not use an all-in-one starter if the application only needs DNS. Each additional capability can pull in dependencies, client connections, RBAC requirements, and operational logs.

## 9. RBAC for DiscoveryClient

If the integration reads Services and EndpointSlices, the Role needs the right API groups and verbs:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

Bind it to the Pod's ServiceAccount:

~~~yaml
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
~~~

This is an example of the minimum scope that may be needed, not a guaranteed list for every integration. A specific client may read Endpoints instead of EndpointSlice, or require another resource for metadata.

For multi-namespace discovery, repeat bindings per namespace or use a ClusterRole with namespaced RoleBindings. Avoid a cluster-wide ClusterRoleBinding unless the requirement is truly cluster-wide.

Common mistakes:

| Mistake | Consequence |
|---|---|
| ServiceAccount not attached to the Pod | Pod uses default or another identity |
| Binding in the wrong namespace | Pod has a token, but the resource namespace is not granted |
| Wrong API group | EndpointSlice is rejected |
| Missing list/watch | Cache or watch fails to start |
| Reading a namespace outside Role scope | Discovery is empty or returns 403 |
| Granting cluster-admin | Works, but exceeds what is needed |

A valid ServiceAccount token does not prove that DiscoveryClient has read permissions.

## 10. Cache, watch, and latency

DiscoveryClient typically requires a cache to avoid calling the API on every business request. The cache is updated via list/watch or the integration's refresh mechanism.

A change chain might look like this:

~~~text
Pod readiness changes
    -> EndpointSlice/controller updates
    -> discovery watch receives event
    -> cache updates
    -> new ServiceInstance list
    -> LoadBalancer uses new data
~~~

Each step has latency. During convergence:

- A newly ready Pod may not yet appear in every cache.
- A terminating Pod may still have active old connections.
- A watch may close and require a resync.
- The API server may return an older resource version.
- Multiple replicas may have caches at different points in time.

Do not use the discovery cache as the source of truth for operations that cannot fail. The HTTP client still needs timeouts and error handling. Retries must consider idempotency.

Signals to observe:

- Time of the most recent sync.
- Number of instances in the cache per service ID.
- Number of watch/reconnect errors.
- Cache age.
- Namespaces experiencing errors.
- Rate of requests with no instances.

Do not log tokens, Secrets, or entire resource payloads just to debug the cache.

## 11. Discovery does not replace health probes

Kubernetes readiness and DiscoveryClient are related but not identical:

- Readiness affects whether an endpoint is published as ready.
- DiscoveryClient reads published data and has its own cache and filters.
- LoadBalancer selects from the list it receives.
- A connection pool may keep connections open across readiness transitions.

If requests reach an unready Pod, check all of the following:

1. Does the readiness probe accurately reflect serving conditions?
2. Is the EndpointSlice marked ready false or terminating?
3. Has the discovery cache refreshed yet?
4. Is the connection pool reusing old connections?
5. Is the ServiceInstance host a ClusterIP or a Pod address?

Do not mechanically tie discovery API errors to liveness. Temporary API server unavailability does not necessarily mean the application should be restarted.

## 12. Handling missing instances

The caller must have a policy when DiscoveryClient returns an empty list:

~~~java
List<ServiceInstance> instances =
        discoveryClient.getInstances("inventory-service");

if (instances.isEmpty()) {
    // timeout/fallback/error according to business policy
}
~~~

Do not spin-loop indefinitely waiting for an instance. Do not retry rapidly when the API server is failing. Distinguish between:

- The service does not exist.
- The service exists, but has no ready endpoints.
- Discovery filters excluded all endpoints.
- The client lacks permissions.
- The cache is not yet synchronized.
- Temporary API server or network errors.

Responses may include returning a clear error, using a safe fallback, waiting with a bound, or offloading to a queue. Do not fall back to DNS if the hostname has not been properly verified and the operation is unsafe.

With load balancing, an empty supplier typically leads to a failure to find an instance. Health checks and metrics should distinguish "no instance" errors from error responses returned by a selected instance.

## 13. Common misconceptions

### "DiscoveryClient is a Kubernetes Service"

A Service is a platform resource; DiscoveryClient is a Spring-side abstraction for retrieving ServiceInstance objects.

### "With DiscoveryClient, DNS is not needed"

DiscoveryClient can read Services/endpoints, but a Service remains the Kubernetes identity source in many designs. Fixed DNS calls can be simpler.

### "LoadBalancer discovers Pods on its own"

LoadBalancer requires a ServiceInstance supplier. DiscoveryClient or another source provides the list.

### "The instance list is always up to date"

Caches, watches, and networks have latency. Stale data and old connections must be handled.

### "One service ID is enough for every namespace"

If multiple namespaces share the same name, a scope or naming convention is needed to avoid choosing the wrong target.

### "403 proves the Service does not exist"

403 is usually an authorization error. The Service may exist, but the ServiceAccount is not permitted to read it.

### "Granting cluster-wide read access is the fastest way"

Broad permissions increase data exposure, API load, and blast radius. Restrict namespaces and resources.

## 14. DiscoveryClient implementation checklist

- Does the application need an instance list, or is DNS enough?
- Does the discovery starter match the release train and client family?
- Have auto-configuration and the DiscoveryClient bean been verified?
- Are the service ID and namespace scope clear?
- Could two namespaces share the same service name?
- Is the ServiceInstance host a ClusterIP, Pod IP, or hostname?
- Does the Role cover Services/EndpointSlices or the resources the integration actually reads?
- Is the RoleBinding attached to the Pod's ServiceAccount?
- Does multi-namespace discovery have separate bindings or an appropriate scope?
- Are cache/watch/reconnect events and latency observed?
- Which instance is LoadBalancer selecting, and how do retries behave?
- What timeout or fallback handles an empty instance list?
- Are readiness, terminating endpoints, and connection pools accounted for?
- Are DNS, API, 401, 403, cache, and backend errors categorized separately?
- Are Secrets, tokens, and full Kubernetes resources kept out of logs?

DiscoveryClient in Spring Cloud Commons allows applications to work with the ServiceInstance abstraction instead of tying themselves tightly to a single discovery backend. With Spring Cloud Kubernetes, this abstraction can connect to Services and EndpointSlices, while still being subject to Kubernetes namespace, RBAC, readiness, caching, and network rules. Choose DiscoveryClient when dynamic discovery is needed; use Service/DNS when a stable access point already meets the requirements.
