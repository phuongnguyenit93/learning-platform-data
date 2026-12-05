# Service Discovery Within a Single Namespace

In Kubernetes, a Service has a unique name within its own namespace, not across the entire cluster. Therefore, catalog-api in the shop namespace and catalog-api in the billing namespace are two different services despite having the same name. When a Spring application needs service discovery, the namespace is part of the target identity and must be designed alongside DNS, DiscoveryClient, RBAC, and network policies.

If the application only calls a Service with a known name in the same namespace, Kubernetes DNS is usually sufficient. If the application needs to retrieve a list of Services or instances using the Spring Cloud abstraction, DiscoveryClient can read information from the Kubernetes API or from a Discovery Server. In that case, the namespace scope determines what data is visible, which permissions must be granted, and how well name collisions between identically named services are avoided.

This lesson belongs to the **Namespaces and Scopes** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to design single-namespace discovery according to the principle of least privilege: understand Service names, selectors, and EndpointSlices; choose between DNS and DiscoveryClient; constrain RBAC; and handle readiness, caching, and namespace errors.

## 1. Namespace is part of the service name

A namespace defines a naming scope and the scope of many Kubernetes resources. A Service named catalog-api in the shop namespace does not conflict with a Service of the same name in the billing namespace.

~~~text
shop/catalog-api
billing/catalog-api
~~~

The two Services can have:

- Different selectors.
- Different sets of Pods.
- Different ports.
- Different ServiceAccounts and network policies.
- Different owners and release lifecycles.

From a Pod in the shop namespace, the name catalog-api usually resolves to the Service in shop. From a Pod in another namespace, the short name catalog-api usually only searches within the current namespace's search domain. To explicitly call the Service in shop, use a namespaced name:

~~~text
http://catalog-api.shop:80/products/42
~~~

The fully qualified name typically takes the form:

~~~text
catalog-api.shop.svc.cluster.local
~~~

The cluster domain suffix can vary by environment. Applications should follow the DNS convention published by the platform and avoid hardcoding the suffix if the cluster has a custom configuration.

A DNS name distinguishes the namespace, but does not give a Java application a list of individual instances. DNS and DiscoveryClient solve two different needs:

| Need | Suitable approach |
| --- | --- |
| Calling a logical Service with a known name | DNS + HTTP client |
| Retrieving a list of Services/instances | DiscoveryClient or Discovery Server |
| Selecting an endpoint on the client side | Discovery source + Spring Cloud LoadBalancer |
| Restricting readable resources | Namespace and RBAC |

## 2. A Service selects Pods in its own namespace

A Service with a selector normally selects Pods in the same namespace by label. For example, the catalog-api Service in shop:

~~~yaml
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
      port: 80
      targetPort: http
~~~

Selected Pods must also reside in the shop namespace and carry the label app: catalog-api:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: catalog-api
          image: registry.example.com/shop/catalog-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
~~~

A Service selector does not select Pods in another namespace. If an application in shop needs to call a workload in billing, the client must call the billing/catalog-api Service via namespaced DNS or a discovery abstraction with cross-namespace scope. You cannot change a Service's namespace simply by adding a namespace to its selector.

Target selection flow:

~~~text
order-api in shop
       |
       v
catalog-api.shop
       |
       v
Service catalog-api in shop
       |
       v
EndpointSlice of the Service
       |
       v
Eligible catalog-api Pods in shop
~~~

If the selector does not match, the Service can still exist without any endpoints. DNS may still resolve the Service name; that alone does not prove any Pods are serving traffic.

## 3. Calling within the same namespace using DNS

If order-api and catalog-api are both in shop, the client can call:

~~~text
http://catalog-api/products/42
~~~

The default port in the URL must match the Service. If the Service exposes port 80, the client can call the hostname without a port when using HTTP; if it exposes another port, the corresponding port must be used.

Calling via DNS has several characteristics:

- The client does not need to know the IP of each Pod.
- Kubernetes Services handle endpoint selection using the cluster's mechanism.
- The application typically does not need to read Services or EndpointSlices through the Kubernetes API just to make HTTP calls.
- The ServiceAccount token does not need to be mounted solely for DNS-based calls.
- Readiness affects which endpoints are considered eligible to receive traffic.

For example, a Pod that only calls Services via DNS can disable token automounting:

~~~yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: order-api
      image: registry.example.com/shop/order-api:1.0.0
~~~

This configuration does not block HTTP traffic to Services. It only avoids placing a Kubernetes API token inside the Pod when the application does not need to call the API itself. If DiscoveryClient is later enabled to read Services directly, authentication and RBAC must be redesigned.

DNS does not replace timeouts, retries, circuit breakers, or HTTP status handling. catalog-api can still be slow, return 500, or close connections. Discovery only helps locate the target; it does not fix business errors at the destination.

## 4. DiscoveryClient within a single namespace

When an application needs the Spring Cloud abstraction to query services and instances, DiscoveryClient can be a suitable choice. In the direct Kubernetes API access model, the client typically needs to read discovery resources within the configured namespace.

A lookup can be illustrated as:

~~~text
DiscoveryClient
      |
      | serviceId = catalog-api
      | namespace = shop
      v
Kubernetes API
      |
      +--> Service
      +--> EndpointSlice or related resources
      v
List of instances/addresses per implementation
~~~

The serviceId name does not inherently include the namespace across all implementations. You must check how the integration selects the namespace, service labels, ports, and endpoint types. Do not assume the serviceId catalog-api always has only one result cluster-wide.

If DiscoveryClient is restricted to shop:

- The cache only needs to retain resources within the required scope.
- RBAC can use a Role instead of a ClusterRole.
- Same-named entries in billing do not pollute lookups.
- Discovery incidents have a smaller blast radius.
- Request audits are easier to read.

If the implementation lists cluster-wide even though the application only needs one namespace, inspect the properties and client behavior. A configured namespace name has no value if the integration still runs cluster-scoped in practice because another feature requires it.

## 5. RBAC for single-namespace discovery

An application using direct discovery needs permissions matching the resources and verbs that the client calls. For example, a Role that only reads Services in shop:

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
~~~

If the client uses EndpointSlice:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-endpoint-reader
  namespace: shop
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

Bind the Role to order-api's ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-discovery-reader
~~~

This is an illustrative example, not the exact permission set for every implementation. A client might only read Services, might read EndpointSlices, or might require other resources depending on the release train. Verify the actual requests made.

Do not grant a ClusterRole just because the application runs inside the cluster. If discovery only needs shop, a namespaced Role limits the impact if credentials are leaked or code is buggy.

## 6. get, list, and watch are not the same

The verbs have different meanings:

| Verb | Used for | Risk/scope |
| --- | --- | --- |
| get | Reading a resource with a known name | Narrow if the name is fixed |
| list | Retrieving a list of resources in scope | Can expose many names and metadata |
| watch | Receiving continuous changes | Holds a stream open, requires reconnect and RBAC |
| create/update/delete | Modifying the cluster | Not needed for read-only discovery |

If DiscoveryClient only reads the catalog-api Service via get, list/watch are not strictly necessary. If the integration builds a cache using list/watch, the Role must reflect that.

A Role with resourceNames works for getting a known Service by name, but usually does not satisfy list/watch. Do not add resourceNames and assume all discovery operations will still work.

When enabling watch in a namespace, consider the number of replicas and workloads. Each Pod holding a watch stream can add load to the API server. A Discovery Server or shared cache can reduce direct watch streams, but increases operational dependency on that server.

## 7. Headless Service and per-Pod discovery

A regular Service provides a single logical address for clients to call. A Headless Service with clusterIP: None lets DNS return individual endpoint addresses, which fits certain systems that need to know each member:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-nodes
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: catalog-node
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

A Headless Service does not automatically provide a client-side instance selection policy. An application receiving the address list still has to handle:

- Endpoint readiness and terminating states.
- Stale addresses when Pods change.
- Retries and timeouts.
- Selection ordering or weights.
- Session affinity if the protocol requires it.
- Actual node or Pod status.

For typical stateless APIs, a Service with a ClusterIP is usually simpler. Only choose headless when the client or protocol needs a member list or needs to manage target selection itself.

Spring Cloud LoadBalancer can select instances on the client side if integrated with a compatible discovery source. Do not confuse headless DNS with LoadBalancer: DNS returns results according to DNS semantics; LoadBalancer is instance-selection logic inside the client.

## 8. Duplicate names across namespaces

Suppose there are:

~~~text
shop/catalog-api
billing/catalog-api
~~~

An application in shop may need to call shop's catalog-api, while a batch job in platform may need to call billing's catalog-api. If a short name is used in the platform application, the result depends on the Pod's namespace. This is an easily overlooked source of bugs when copying manifests.

Selection table:

| Caller | Target | Explicit hostname |
| --- | --- | --- |
| shop/order-api | shop/catalog-api | catalog-api or catalog-api.shop |
| billing/invoice-api | billing/catalog-api | catalog-api or catalog-api.billing |
| platform/job | shop/catalog-api | catalog-api.shop |
| platform/job | billing/catalog-api | catalog-api.billing |

A namespaced name prevents confusion, but does not grant network or API permissions. NetworkPolicy must still allow traffic, the Service still needs endpoints, and the target application must still authenticate requests if applicable.

If DiscoveryClient returns multiple instances for the same serviceId because the scope is too broad, restrict the namespace or use a service identity with an explicit namespace. Do not pick the first instance in the list without checking its namespace and metadata.

## 9. Is cross-namespace always a good choice?

Cross-namespace access may be needed when a shared platform service is called by multiple teams. However, it increases coupling:

- The caller must know the target's namespace.
- NetworkPolicy must allow cross-namespace traffic.
- Discovery RBAC may need to read multiple namespaces.
- Duplicate resource names must be disambiguated.
- Rollouts and ownership become harder to track.
- A wrong namespace can route requests to a different workload.

Before allowing cross-namespace discovery, ask:

1. Can the caller and callee be placed in the same logical namespace?
2. Can an explicit Service facade or gateway be used?
3. Does the caller need stable DNS or a list of instances?
4. Who owns the API and network policies?
5. Is reading the Kubernetes API across namespaces actually necessary?
6. Does discovery data contain metadata from other namespaces?

If you only need to call a Service across namespaces, namespaced DNS usually requires fewer permissions than a cluster-wide DiscoveryClient. If you need a cross-namespace instance list, design a platform service or Discovery Server with clear scope and authorization.

## 10. Namespace scope of Discovery Server

A separately deployed Discovery Server can centralize reading the Kubernetes API for multiple applications. One model:

~~~text
order-api in shop
       |
       | HTTP discovery request
       v
Discovery Server
       |
       | Kubernetes API with dedicated ServiceAccount
       v
Services/EndpointSlices within the allowed scope
~~~

Benefits:

- Business applications do not need to read the API directly for discovery.
- Caching and watching can be centralized.
- Namespace filtering and metadata can be standardized.
- API read permissions can be separated from individual application permissions.

Risks:

- The Discovery Server becomes a shared dependency.
- The server may have visibility into more namespaces than a caller needs.
- Caller authorization is required at the server's API.
- Failures or stale caches can affect multiple applications.
- The network path and timeouts add another layer.

A Discovery Server does not automatically act as a reverse proxy for business requests. It returns target information; the caller must still invoke the Service/endpoint over an allowed network path.

If the server serves both shop and billing, explicitly define a namespace allowlist and caller policies. Do not allow every application to query every namespace just because the server has a broad ClusterRole.

## 11. Readiness and endpoint sets in a namespace

Label matching on a selector is not enough for a Pod to receive traffic. Readiness determines whether a Pod is considered ready in the endpoint set.

Example:

~~~yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
  failureThreshold: 3
~~~

When a catalog-api Pod in shop is not ready:

- The Service may still exist.
- DNS may still resolve catalog-api.shop.
- The EndpointSlice may mark or exclude the endpoint based on status.
- Clients calling the Service will typically not be routed to that Pod under normal semantics.
- The discovery cache may take time to update.

If an application reads endpoints directly, you must understand how the integration handles ready, serving, and terminating states. Do not automatically treat every address in the response as a healthy target.

Readiness is also part of namespace discovery. During a rollout of catalog-api in shop, EndpointSlices for billing/catalog-api should not affect callers in shop if the scope is properly configured. Broad scopes complicate caching and diagnostics.

## 12. Namespace in Spring configuration

The namespace can be set via properties, environment variables, or the Downward API. If a workload always runs in a single namespace, the Downward API helps avoid repeating the value in the image:

~~~yaml
env:
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
~~~

The application or client integration may use POD_NAMESPACE as the default namespace if the mechanism supports it. Check the properties and behavior of the actual Spring Cloud Kubernetes version; do not assume every starter automatically reads arbitrary variables.

A more explicit way is to set a property in the Deployment:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_NAMESPACE
    value: shop
~~~

The property/environment names here are illustrative; actual names must match the release train and integration in use. What matters is that the runtime namespace matches the resource namespace and RBAC.

Do not extract the namespace from the hostname by splitting strings. If the DNS search domain changes, that logic will break. Use the Downward API or controlled deployment configuration.

## 13. Namespace and ConfigMap/Secret discovery

Service discovery does not mean config discovery. An application might:

- Call catalog-api.shop via DNS.
- Read ConfigMaps in the shop namespace via env/volume.
- Read Secrets via the Kubernetes API.
- Watch Services in shop via watch.
- Call a Discovery Server to retrieve billing instances.

Each path has its own scope and RBAC. Do not grant Secret read permissions just because an application needs Service discovery. Do not let a discovery client list ConfigMaps if it does not use config.

Example separation:

| Component | Namespace | Required resources |
| --- | --- | --- |
| order-api DNS caller | shop | No API read needed for DNS |
| order-api config reader | shop | Specific ConfigMap |
| order-api discovery reader | shop | Service/EndpointSlice if used directly |
| Watcher | shop or allowlist | ConfigMap/Secret and target-locating resources |
| Discovery Server | Multiple approved namespaces | Service/EndpointSlice per scope |

Separating ServiceAccounts per workload makes 403 errors easier to trace. If the watcher is denied, do not expand order-api's Role when order-api is not the component making that request.

## 14. Discovery caching within a single namespace

A namespaced cache can reduce API server load and bound data held in memory:

~~~text
list Service/EndpointSlice in shop
              |
              v
watch changes in shop
              |
              v
cache catalog-api and other services
              |
              v
DiscoveryClient lookup by serviceId
~~~

Verify:

- Whether the cache actually filters by namespace.
- How the cache refreshes when the watch connection drops.
- How stale ResourceVersions are handled.
- Whether stale endpoints are removed when a Pod is terminating.
- Whether the cache stores sensitive metadata.
- How memory grows as the number of Services/Pods increases.

A namespaced cache does not eliminate race conditions. An endpoint can be deleted right after a lookup. Callers still need safe timeouts and retries.

If a serviceId is not unique within the cache's scope, use a key combining namespace and Service name:

~~~text
shop/catalog-api
billing/catalog-api
~~~

This prevents code from accidentally overwriting data from two namespaces under the same key.

## 15. NetworkPolicy and namespace discovery

RBAC controls API access; NetworkPolicy controls network traffic. The two layers must work together:

~~~text
Discovery API request:
Pod -> egress policy -> API server -> authentication/RBAC

Business request:
Pod -> egress policy -> Service namespace -> target Pod
~~~

An application might be able to read Services in shop via the API yet fail to call catalog-api.shop because a NetworkPolicy blocks traffic. Conversely, an application might be able to call catalog-api.shop via DNS yet lack permission to list Services for DiscoveryClient.

When designing policies, separate:

- Egress to the Kubernetes API server.
- Egress to business Services in the namespace.
- Ingress from caller to callee.
- Traffic to management or Actuator endpoints.
- Cross-namespace traffic if truly needed.

Do not open cluster-wide egress just to fix single-namespace discovery errors. Do not use RBAC to solve TCP errors. Explicitly specify namespace selectors and Pod selectors in policies to avoid overly broad rules.

## 16. Diagnosing discovery in a single namespace

Suppose order-api in shop cannot find catalog-api. Sequence:

1. Which namespace is order-api in?
2. Which serviceId and namespace is the client using?
3. Does DNS catalog-api.shop resolve?
4. Does the catalog-api Service exist in shop?
5. Does the selector match catalog-api Pods in shop?
6. Does the EndpointSlice have ready targets?
7. If calling the API directly, does the ServiceAccount have get/list/watch on the right resources?
8. If using a Discovery Server, is the server permitted to view shop?
9. Does NetworkPolicy allow egress to the API server or the business Service?
10. Is the cache stale or has the watch disconnected?

Troubleshooting table:

| Symptom | Where to check |
| --- | --- |
| DNS catalog-api does not resolve | Caller namespace, DNS policy, Service name |
| DNS resolves but no response | Service port, endpoints, NetworkPolicy, Pod |
| Service exists with no endpoints | Selector, labels, readiness |
| DiscoveryClient 403 | ServiceAccount, Role, RoleBinding, verb/resource |
| DiscoveryClient returns empty | Namespace scope, API resource, cache, endpoints |
| Discovery Server returns data from another namespace | Filters, tenant authorization, cache keys |
| API calls succeed but calling the Service fails | NetworkPolicy, Service port, target readiness |

Do not start by granting a ClusterRole or randomly changing serviceId. Record the request context—including namespace, resource, verb, and hostname—to isolate the failing layer.

## 17. Local profile and production namespace

Applications running locally usually do not have a Kubernetes namespace. The local profile should use local URLs, mock discovery, or test containers; the kubernetes profile uses the cluster's namespace and Service DNS.

Do not let local automatically infer a namespace from a default name and call a real cluster. Do not let the kubernetes profile fall back to localhost when resource discovery fails in production.

Model table:

| Environment | Namespace | Discovery |
| --- | --- | --- |
| Local | None or simulated | Static/mock configuration |
| Test | Test namespace if cluster exists | Test resources and test ServiceAccount |
| Staging | Staging namespace | DNS or DiscoveryClient restricted to staging |
| Production | Production/team namespace | Approved scope and minimal RBAC |

Profiles help select the namespace, but do not replace runtime checks. Logs should record the profile, namespace, and discovery mode at a safe level.

## 18. Designing service identity

A Service name should reflect the stable identity of the API rather than embedding a version if the Service is used to shift traffic between rollouts:

~~~text
catalog-api
~~~

Version labels can be used to select canary groups via a separate Service or routing policy. Avoid ambiguous serviceIds like api when there are many namespaces and applications.

A complete identity key might include:

~~~text
cluster-context / namespace / service-name / port-name
~~~

Application code does not necessarily need to use this entire key in URLs, but discovery caches and audits should distinguish namespaces. When the same Service name appears in multiple namespaces, logging only the serviceId catalog-api is insufficient.

## 19. Single-namespace discovery checklist

Before enabling discovery, verify:

- Caller and callee share the same logical namespace.
- Service name, namespace, and port are clear.
- Whether DNS meets the need or DiscoveryClient is required.
- Service selector matches the Pod template in the right namespace.
- Readiness accurately reflects endpoints able to receive traffic.
- If using the API directly, the Role is scoped to the required namespace.
- The Pod's ServiceAccount matches the RoleBinding.
- The get/list/watch verbs match the actual implementation.
- EndpointSlice/API resources are served by the cluster.
- Cache keys include the namespace if the scope may expand.
- NetworkPolicies for the API server and business Services are separate.
- Cross-namespace access is justified and allowlisted.
- The Discovery Server enforces filters and caller authorization.
- Local profile does not call the production cluster.
- Logs/metrics include the namespace without exposing Secrets.
- Selectors, endpoints, RBAC, and cache are checked after rollouts.

## 20. Self-check

1. Why is a Service name only unique within a namespace?
2. From a Pod in another namespace, how does calling catalog-api.shop differ from calling catalog-api?
3. Does a Service selector match Pods in another namespace?
4. When is DNS sufficient and when is DiscoveryClient needed?
5. Why is a namespaced Role usually more appropriate than a ClusterRole for single-namespace discovery?
6. What is the difference between get, list, and watch in discovery?
7. Why can DNS resolve yet a Service still have no backends?
8. Does a Headless Service automatically provide client-side load balancing?
9. If DiscoveryClient returns 403, which ServiceAccount needs to be inspected?
10. Which two paths do NetworkPolicy and RBAC control?
11. Why should a discovery cache use a key containing both namespace and Service name?
12. What evidence shows that a Service in a namespace is ready to receive traffic?

Service discovery in a single namespace starts from a clear identity: namespace, Service name, and port. If Service DNS already satisfies the requirement, do not add Kubernetes API read permissions. If DiscoveryClient is needed, constrain resources, verbs, and namespaces; verify selectors, EndpointSlices, readiness, caching, and NetworkPolicies. This design reduces name collisions across namespaces and keeps failure domains, data, and access permissions manageable.
