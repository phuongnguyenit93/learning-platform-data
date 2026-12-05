# Retrieving Service IDs and ServiceInstances

## 1. What are a Service ID and a ServiceInstance?

In Spring Cloud, discovery is typically presented through two concepts:

- **Service ID** is the logical name of a service, such as orders or catalog.
- **ServiceInstance** is a callable address for an instance belonging to that service ID, typically containing host, port, scheme, metadata, and security details depending on the implementation.

A Service ID keeps the application from hard-coding backend hosts. ServiceInstance provides the data so a client or LoadBalancer can choose a concrete target.

When using Kubernetes, remember that a service ID in the Spring abstraction does not automatically equate to:

- a Deployment name;
- a Pod name;
- a namespace name;
- a full DNS name;
- an address that a client can connect to directly.

An integration can map a service ID to a Kubernetes Service, an EndpointSlice, or another discovery source. Therefore, before using the instance list, you must know which resource the data is built from and which layer the returned address belongs to.

## 2. The discovery path

A general model:

~~~text
Spring Application
      |
      | getServices() or getInstances(serviceId)
      v
DiscoveryClient abstraction
      |
      +--> Kubernetes Service / EndpointSlice
      |       or another registry
      |
      v
ServiceInstance list
      |
      v
Spring Cloud LoadBalancer or application code
      |
      v
HTTP client sends request
~~~

If you only call a Kubernetes Service via DNS, the path can be shorter:

~~~text
HTTP client -> orders.shop.svc.cluster-domain -> ClusterIP -> Pod
~~~

In that case, the application does not need to fetch the list of service IDs or instances to make a simple API call. The Discovery API is only needed when the application genuinely requires the list data.

## 3. What operations does DiscoveryClient provide?

At the abstraction level, DiscoveryClient typically provides two types of operations:

~~~java
List<String> serviceIds = discoveryClient.getServices();
List<ServiceInstance> instances =
        discoveryClient.getInstances("orders");
~~~

Specific method names and interfaces depend on the Spring Cloud dependency. The semantics to keep in mind:

- getServices returns the service IDs known to the discovery source;
- getInstances takes a service ID and returns the corresponding instances;
- the list can be empty;
- the data can have latency or come from a cache;
- the response does not guarantee an instance will still be ready at the moment the request is sent.

Do not call getServices on every HTTP request to pick a backend. Discovery data should be cached or managed by LoadBalancer according to the integration's behavior.

## 4. A Service ID is not a hostname

Suppose discovery returns the service ID orders. There are at least three ways it can be mapped:

| Model | Service ID orders becomes | Backend selection layer |
| --- | --- | --- |
| Service DNS | orders:8080 | Kubernetes Service |
| Instance discovery | host and port of each endpoint | Client or LoadBalancer |
| Gateway discovery | gateway URL and route metadata | Gateway or client |

If an HTTP client receives the URL http://orders:8080, orders is a hostname resolved by DNS. If the client receives the service ID orders, a resolver, interceptor, or LoadBalancer is needed to turn the service ID into a ServiceInstance.

Do not turn a hostname into a service ID simply by changing the URL string. An integration must exist to process the service ID.

## 5. Structure of a ServiceInstance

A ServiceInstance typically holds conceptual fields:

~~~text
serviceId: orders
host: 10.10.1.12
port: 8080
scheme: http
secure: false
metadata:
  zone: a
  version: v2
~~~

Commonly used fields:

- serviceId: logical name of the service;
- host: hostname or IP of the instance;
- port: target port;
- scheme: http, https, or a supported scheme;
- secure: indicator of a secure connection;
- metadata: labels used for selection policies.

Not every implementation populates every field the same way. The host may be a Pod address, a Service address, a gateway hostname, or a DNS name. Metadata may be absent or inconsistent.

Before using host and port to construct a URL, verify:

- whether the client can route to the host;
- whether the host exists on the Pod's network;
- whether the port is the one the client should call;
- whether the scheme matches TLS;
- whether metadata can be trusted for policy decisions.

## 6. How does Kubernetes map instances?

Kubernetes has multiple related resources:

- Service provides a stable name and port;
- EndpointSlice represents endpoint addresses;
- Pod has an IP and labels;
- readiness affects which endpoints are ready;
- namespace provides scope for Services and endpoints.

A discovery integration may treat Service as the service ID unit and use the backing endpoints to construct ServiceInstance objects. The exact mapping depends on the implementation and configuration.

~~~text
Service orders
  namespace: shop
  port: 8080
       |
       v
EndpointSlice
  10.10.1.12:8080 Ready
  10.10.2.18:8080 Ready
       |
       v
ServiceInstance list for orders
~~~

If the integration only returns a ClusterIP, two Pod instances will not necessarily appear as two ServiceInstances. If the integration returns endpoints directly, the client needs a network path to those addresses. Do not infer behavior from class names; verify the actual data and the dependency version's documentation.

## 7. Retrieving the list of service IDs

One use case is displaying the list of services known to the discovery source:

~~~java
@Service
public class ServiceCatalog {

    private final DiscoveryClient discoveryClient;

    public ServiceCatalog(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<String> serviceIds() {
        return discoveryClient.getServices();
    }
}
~~~

Do not expose this list publicly if it contains internal topology or names. If used for diagnostics, protect the endpoint and filter the data.

The list of service IDs may:

- omit services outside the namespace;
- include services with no Ready endpoints;
- vary according to RBAC;
- vary according to the integration's labels or filters;
- be empty when the API server or discovery source is not yet ready.

getServices is not a health check. Seeing a service ID in the list does not guarantee the service can handle requests.

## 8. Retrieving ServiceInstances by service ID

Example of a gateway looking up instances of orders:

~~~java
@Service
public class OrdersInstanceLookup {

    private final DiscoveryClient discoveryClient;

    public OrdersInstanceLookup(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<ServiceInstance> findOrders() {
        return discoveryClient.getInstances("orders");
    }
}
~~~

Application code should not pick an instance by taking the first element:

~~~java
// Do not use as a production policy
return discoveryClient.getInstances("orders").get(0);
~~~

The list may be empty, ordering is not a load-balancing policy, and the first instance is not necessarily healthy or in the right zone. Use Spring Cloud LoadBalancer or an explicit policy if selection is required.

If you only need to call the orders API, a simpler option may be a Service DNS base URL. The discovery list should only be used when metadata or instance-level routing is a real requirement.

## 9. Combining with Spring Cloud LoadBalancer

Common model:

~~~text
service ID orders
       |
       v
DiscoveryClient: [instance A, instance B, instance C]
       |
       v
LoadBalancer selects an instance
       |
       v
HTTP client calls instance
~~~

LoadBalancer is responsible for the selection policy and may maintain a cache. DiscoveryClient is responsible for supplying the data. Avoid mixing the two layers:

- discovery does not guarantee retries for business requests;
- LoadBalancer cannot create an instance if discovery is empty;
- the HTTP client still needs timeouts;
- a selected instance may disappear after selection;
- a connection pool may keep requests on the same connection.

If discovery returns a ClusterIP instead of a Pod endpoint, LoadBalancer may pick the ClusterIP; the Kubernetes Service still chooses the backing Pod. In that case, the client-side policy does not directly control the final Pod.

## 10. Namespace and service ID

A service ID can collide across namespaces:

~~~text
orders in shop
orders in staging
orders in payments
~~~

If the discovery client only receives orders without namespace context, you need to know how the integration handles scope. Options include:

- discovering only in the current namespace;
- qualifying the service ID with the namespace;
- configuring a list of namespaces;
- having the discovery source filter by label;
- having the application place the namespace in metadata.

Do not manually concatenate orders.shop as a new service ID if the integration does not support it. For DNS, orders.shop is a valid hostname in the cluster model; for DiscoveryClient, a service ID is a logical identifier in the abstraction.

A safe choice is to restrict discovery to the workload's namespace and use clear Service names. Cross-namespace discovery should only be used when there is a clearly documented architectural requirement.

## 11. RBAC for getServices and getInstances

If discovery relies on the Kubernetes API, listing service IDs and instances requires read permissions on resources. Specific resources depend on the integration, though a permission model may include Service and EndpointSlice:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

Bind it to the ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-discovery-reader
~~~

Do not grant read access to Secrets if discovery only needs Services and EndpointSlices. Do not grant list Pods just because you want to call a Service via DNS. Check the implementation before finalizing rules.

## 12. Readiness and the instance list

Discovery data must be considered alongside readiness:

~~~text
Pod process running
      |
      v
readiness probe
      |
      +--> NotReady: should not be a normal serving endpoint
      |
      +--> Ready: can appear in endpoint discovery
~~~

There is latency between the probe, EndpointSlice, the discovery cache, and client requests. An instance may be returned right before it is marked NotReady; the client must still handle timeouts and connection errors.

A discovery list does not replace health checks. Do not call every instance's health endpoint on every getInstances call if doing so adds load and slows down discovery. Rely on Kubernetes signals along with appropriate observability.

## 13. Cache and list freshness

The ServiceInstance list may be cached to avoid continuously calling the API server. The cache needs a policy covering:

- time-to-live;
- updates when watch events arrive;
- resync when a watch is lost;
- behavior when the cache is empty;
- behavior when the cache is too stale;
- memory limits if there are many service IDs.

Example policy:

~~~text
Fresh cache:
  use for LoadBalancer.
Short-lived watch loss:
  keep cache and emit a warning.
Expired cache:
  do not select stale instances indefinitely.
No initial instances:
  return a clear error or use Service DNS fallback.
~~~

Timeout values must reflect the system's sensitivity. A payment service has a different policy than a catalog-reading service.

Do not build your own cache if LoadBalancer or the discovery integration already manages caching. Multiple caching layers make it hard to know which instance is actually being used.

## 14. Handling an empty list

getInstances can return an empty list because:

- the service ID does not exist;
- the namespace is wrong;
- the selector does not match;
- no Pods are Ready;
- RBAC filters or blocks the resource;
- the API server is unreachable;
- a discovery filter excludes all instances;
- the cache has not been initialized yet.

The application needs to distinguish:

~~~text
wrong service ID
differs from
service exists but has no Ready endpoints
differs from
API server is timing out
~~~

The three cases have different messages, fallbacks, and alerts. Do not return a generic HTTP 500 without safely logging an internal cause that aids diagnosis.

If falling back to Service DNS, make sure Service DNS is a supported path and its routing semantics are acceptable. A fallback must not cause the client to silently bypass zone or tenant selection requirements.

## 15. Metadata and routing

Metadata can support policies such as zone, version, or capability:

~~~text
serviceId: orders
metadata:
  zone: a
  version: v2
  capability: refund
~~~

Do not treat metadata as security truth. Metadata can come from labels, annotations, or integration mappings and must be controlled by the deployment system.

If a policy selects instances by metadata:

1. identify the metadata source;
2. check whether the key is always present;
3. define what happens when metadata is wrong or missing;
4. constrain the set of candidate instances;
5. set timeouts and fallbacks;
6. observe which instance was selected.

Do not put tenant authorization in discovery metadata and trust it blindly. Access control must still be authenticated and authorized by the business API.

## 16. Do not use getServices as a health endpoint

A health endpoint that calls getServices every time can cause problems:

- health probes run frequently;
- the API server receives extra load;
- a slow API server causes the Pod to become NotReady;
- discovery failures cause liveness probes to restart the container;
- topology information gets exposed.

If a health indicator is needed for discovery, use short timeouts, cache the state, and separate readiness from liveness. Discovery can be an optional dependency; not every API server error warrants restarting the process.

## 17. Layered diagnostics

| Symptom | Check |
| --- | --- |
| getServices returns empty | Namespace, filters, RBAC, API availability |
| getInstances returns empty | Service name, selector, readiness, EndpointSlice |
| 403 from API server | Role, Binding, ServiceAccount, verbs, and namespace |
| Instance host is unreachable | Network route, NetworkPolicy, port, and scheme |
| Stale list | Cache age, watch reconnects, resync, and resource version |
| Skewed instance selection | LoadBalancer policy, cache, connection pool |
| Service DNS works but discovery fails | Discovery API/RBAC is separate from DNS |
| Discovery works but API returns 401 | Business API authentication is separate |

Diagnostic commands operators can use:

~~~bash
kubectl -n shop get service orders
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders
kubectl auth can-i list endpointslices \
  --as=system:serviceaccount:shop:checkout -n shop
~~~

These are diagnostic operations, not permissions that checkout needs for a normal DNS call path.

## 18. Workflow for choosing a call approach

Before using getServices or getInstances:

1. Does the client genuinely need the list of services?
2. Can a Service be called via DNS instead?
3. If instances are needed, are the returned addresses directly reachable?
4. Which metadata governs selection?
5. Is the discovery source a Service, an EndpointSlice, or a registry?
6. What is the namespace scope?
7. Which RBAC resources and verbs are required?
8. At which layer are caching and watches managed?
9. How are empty lists and API timeouts handled?
10. Does LoadBalancer actually choose the final Pod, or only the Service?

Answering these questions before adding code helps avoid turning a simple call path into multiple unnecessary discovery layers.

## 19. Conclusion

A Service ID is the logical name of a service; a ServiceInstance contains the address and metadata of a callable target. DiscoveryClient supplies the list, while the HTTP client sends requests and LoadBalancer can pick an instance. Kubernetes Services and DNS form a different model, often sufficient for clients calling internal APIs by a stable name.

When using DiscoveryClient on Kubernetes, you need to know which resources the integration maps, how namespaces are scoped, whether hosts and ports are reachable, how readiness and caching affect results, and which RBAC resources and verbs are needed. Empty lists, stale instances, and API server errors must be distinguished.

Only retrieve the list of service IDs or ServiceInstances when the application truly needs that information. Otherwise, using Service DNS and a standard HTTP client reduces dependencies, RBAC permissions, and operational failure modes.
