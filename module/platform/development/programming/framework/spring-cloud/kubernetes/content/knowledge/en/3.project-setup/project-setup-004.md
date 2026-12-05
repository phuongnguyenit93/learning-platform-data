# Distinguishing Discovery, Configuration, and Load Balancing Dependencies

## 1. Three Needs Often Confused

When bringing a Spring application to Kubernetes, a common question quickly appears: "Do we need to add Spring Cloud Kubernetes?" That question is too broad. You must separate it into three distinct needs:

1. The application needs to know which services or instances exist.
2. The application needs to read configuration from the deployment environment.
3. The application needs to choose an instance to send a request to.

All three needs may exist in the same system, yet they do not always require the same library or the same Kubernetes API permissions.

- **Service discovery** answers where to find a service or instance.
- **Configuration** answers which operational values the application uses.
- **Load balancing** answers which instance receives a given request.

Kubernetes already provides Services and DNS for many internal calls. Therefore, a Spring application that simply calls `http://orders:8080` usually does not need `DiscoveryClient` or Spring Cloud LoadBalancer just to resolve the name `orders`. Similarly, a ConfigMap mounted as a file or environment variable does not necessarily require the application to call the Kubernetes API itself.

The goal of this lesson in the Project Setup chapter is to help select dependencies based on actual needs, separate mandatory dependencies from optional ones, and avoid granting broader RBAC permissions than necessary.

## 2. Overview Model

~~~text
                    Spring Application
                            |
        +-------------------+-------------------+
        |                   |                   |
        v                   v                   v
   Discovery          Configuration       Load balancing
   Find service/      Read operational    Choose instance
   instance           values              for request
        |                   |                   |
        v                   v                   v
 Kubernetes API       env/volume/API       instance list
 Service, Endpoint    ConfigMap, Secret    + selection policy
                            |
                            v
                     Runtime reload mode
~~~

The branches can be independent:

- Calling a Service via DNS uses only the network path and does not necessarily go through the Kubernetes API.
- Reading configuration via environment variables only requires Kubernetes to inject data into the Pod before the process starts.
- Client-side load balancing only makes sense if the client has an instance source and an explicit selection policy.

A dependency should be added for a specific capability the application needs, not because of a technology name in the infrastructure description.

## 3. What Is Service Discovery?

### 3.1. Discovery via Kubernetes Service and DNS

A Kubernetes Service provides a stable name for a group of Pods. Clients in the same cluster can address the Service name by namespace:

~~~text
http://orders:8080
http://orders.shop:8080
http://orders.shop.svc.cluster-domain:8080
~~~

The full name depends on the actual cluster domain. The Service selector matches Pods by label, while EndpointSlices represent the endpoints. When Pods change IPs or replicas scale, clients keep using the Service name.

In this model, the Kubernetes dataplane forwards traffic from the ClusterIP to the backend. The HTTP client does not need to list Pods and does not need `list` or `watch` Pod permissions just to call an API.

This is the simplest option when:

- the target API has a stable name;
- replicas share an equivalent processing contract;
- the client does not need per-instance metadata;
- the Service's connection distribution meets requirements;
- instance selection does not depend on business payload data.

### 3.2. DiscoveryClient

`DiscoveryClient` provides a model for an application to query a list of services or instances instead of calling only a fixed URL. The application can use service IDs, metadata, or instance addresses following Spring Cloud ecosystem abstractions.

`DiscoveryClient` makes sense when the application genuinely needs to:

- list services by name or attributes;
- know individual instances and their associated metadata;
- select or filter instances at the application layer;
- integrate with a unified discovery mechanism across multiple environments;
- react to instance list changes beyond what a Service URL provides.

If the application only calls a Service via DNS, `DiscoveryClient` may be an unnecessary extra layer. Enabling discovery does not automatically make business APIs better, nor does it replace timeouts, retries, authentication, or error handling.

### 3.3. Discovery Based on the Kubernetes API

A discovery integration may read Services, EndpointSlices, or related resources via the Kubernetes API. Depending on the implementation and dependency version, the exact resources may vary. Check your project version's documentation and behavior before writing RBAC manifests.

When discovery calls the API, the application needs:

- the right ServiceAccount;
- permissions to read the right resources;
- the right namespace or cluster scope;
- handling for API errors, reconnects, and list updates;
- a caching strategy if the API is temporarily unreachable.

Discovery API permissions do not equal permission to call business APIs. An application may be allowed to read Services yet still be blocked from making HTTP calls to a Service if NetworkPolicy or target API authentication denies it.

## 4. Configuration Is a Separate Need

### 4.1. Static Configuration, Environment Variables, and Volumes

Spring applications need values such as dependency URLs, timeouts, feature flags, and connection settings. Kubernetes can pass them into a Pod via:

- environment variables;
- volumes from ConfigMaps or Secrets;
- a file packaged inside the image;
- an external configuration system;
- an integration that reads the Kubernetes API.

Example injecting a ConfigMap into environment variables:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  ORDERS_BASE_URL: http://orders:8080
  CHECKOUT_TIMEOUT_MS: "800"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop
spec:
  template:
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.0.0
          envFrom:
            - configMapRef:
                name: checkout-settings
~~~

In this model, the Pod receives values when the container is created. A ConfigMap change does not automatically modify the running process's environment. For new values to take effect, a rollout or a dedicated reload mechanism is usually required.

### 4.2. Spring Cloud Kubernetes Config

Spring Cloud Kubernetes Config can help an application read configuration from ConfigMaps or Secrets according to the chosen integration. The advantage is a configuration access model aligned with the Kubernetes environment. In return, the application must have the right dependency, namespace, resource names, and API permissions if reading directly from the Kubernetes API.

Conceptual configuration illustration:

~~~yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      config:
        enabled: true
        name: checkout-settings
~~~

Property names and starters must match your project's dependency version. This example illustrates an architectural decision, not a substitute for checking version-specific documentation.

When choosing Config integration, decide:

- whether configuration is read at startup or can change at runtime;
- whether Secrets are ever allowed in logs or Actuator endpoints;
- whether invalid configuration fails startup or retains old values;
- how long a Pod may keep using stale values;
- how to roll back when a new ConfigMap is faulty.

### 4.3. Configuration Watcher and Reload

Configuration Watcher monitors resource changes and triggers the designed reaction. A watcher does not automatically ensure every Spring bean updates safely. Applying configuration must account for:

- whether beans hold old values in memory;
- whether in-flight requests use old or new values;
- whether changes require refresh scope or a restart;
- whether new configuration is validated before being applied;
- which values the application uses if the Kubernetes API disconnects.

An application can use ConfigMaps for startup configuration without needing a watcher. If configuration changes infrequently, a controlled rollout can be easier to operate than runtime reload.

## 5. Load Balancing Is an Instance Selection Decision

### 5.1. Load Balancing at the Service

When a client calls a ClusterIP, the Kubernetes Service forwards traffic to backends via the cluster's mechanism. This is an infrastructure-level form of load balancing. The client knows only one stable address.

Advantages:

- simpler application;
- no need to read the Kubernetes API to find Pods;
- replica changes are handled by the infrastructure;
- client API permissions can be smaller.

Limitations:

- the client cannot directly select a Pod by metadata;
- request distribution can depend on TCP connections and keep-alive;
- it does not inherently understand rules by user, header, tenant, or business weights;
- it does not replace retries, timeouts, and circuit breakers.

Many HTTP requests can travel over a single long-lived connection. Thus, scaling up replicas does not guarantee each Pod receives an exact equal share of requests.

### 5.2. Spring Cloud LoadBalancer

Spring Cloud LoadBalancer provides a client-side instance selection layer. It requires an instance list source and a selection policy, such as round-robin or custom logic.

LoadBalancer makes sense when:

- the client needs to choose an instance before sending a request;
- you want to apply selection rules on the application side;
- discovery returns instance addresses that the client can call directly;
- metadata must be combined with a selection policy;
- the environment has multiple discovery sources yet you want one abstraction.

Simply adding a LoadBalancer annotation or starter does not produce the right instance list. You must know whether the client is receiving:

1. Pod addresses;
2. Service addresses;
3. gateway addresses;
4. a cached list;
5. a list from another discovery source.

If LoadBalancer chooses a Service address and the Service then selects a Pod, the client-side selection rule does not necessarily control the final Pod. That may still be useful if LoadBalancer selects across multiple Services or regions, but it should not be confused with direct per-Pod load balancing.

### 5.3. Service ID vs. Fixed URL

An HTTP client calling a fixed URL like `http://orders:8080` has different semantics from a client calling a service ID `orders` through LoadBalancer. A fixed URL relies on DNS or a standard resolver. A service ID requires an interceptor, client integration, or factory that knows how to resolve a service ID into an instance.

If using LoadBalancer, check:

- which client is created;
- which beans carry the annotation or interceptor;
- whether the URL host is a service ID or a real hostname;
- where the instance list comes from;
- at which layer timeouts and retries reside;
- whether logs show the final selected instance.

Do not configure a DNS Service URL and expect LoadBalancer to pick individual Pods without evidence of the underlying instance source.

## 6. Table Distinguishing the Three Dependency Groups

| Need | Key Question | Available Mechanisms | Kubernetes API/RBAC |
| --- | --- | --- | --- |
| Call simple internal API | Is the Service name stable? | Service, DNS, HTTP client | Not strictly required |
| List services | Does the app need to know which services exist? | DiscoveryClient | Usually needs resource read permissions |
| Know individual instances | Need per-backend addresses or metadata? | DiscoveryClient or another registry | Needs permissions and change handling |
| Inject values at startup | Can values stay fixed for one run? | ConfigMap/Secret env or volume | App may not need API calls |
| Read configuration directly | Does the app need runtime resource access? | Config integration | Needs get/list depending on mode |
| Update configuration at runtime | Must changes take effect without Pod restart? | Watcher and reload mechanism | Needs watch and reconnect |
| Client-side backend selection | Does the client need instance selection rules? | Spring Cloud LoadBalancer | Depends on instance source |
| Infrastructure traffic routing | Only need distribution via Service? | ClusterIP and dataplane | No discovery needed inside app |

This table is a decision framework. A project may need multiple rows, but each row must have its own rationale and verification plan.

## 7. Minimal Dependencies by Scenario

### Scenario A: Calling a Service via DNS

Requirement: `checkout` calls `orders` in the same cluster; `orders` replicas are equivalent; Pod details are not needed.

Design:

~~~yaml
orders:
  base-url: http://orders:8080
~~~

The application uses a standard HTTP client, such as `RestClient`, `WebClient`, or another suitable library. No `DiscoveryClient` is needed just to resolve `orders`. No Spring Cloud LoadBalancer is needed if the Service already provides an appropriate endpoint and distribution.

Focus on timeouts, status codes, safe retries, authentication, and observability.

### Scenario B: Selecting Instances by Metadata

Requirement: the client only calls instances whose labels or metadata match a processing zone; the backend list changes at runtime.

Design needs:

1. A discovery source returning instances and metadata.
2. A policy to filter or prioritize instances.
3. LoadBalancer choosing an instance per request.
4. Caching and expiration for discovery data.
5. Fallback behavior when no matching instance remains.

In this scenario, `DiscoveryClient` and Spring Cloud LoadBalancer may both be needed, provided you verify which addresses discovery returns and whether the client can connect to them directly.

### Scenario C: Configuration at Startup

Requirement: timeouts and feature flags are set when Pods are created; configuration changes trigger a rollout.

The design can use ConfigMaps and Secrets via environment variables or volumes. The application does not need Configuration Watcher if rollout is the update policy.

Advantages include a simple lifecycle and easy auditability. The limitation is that changes do not take effect immediately inside already-running processes.

### Scenario D: Runtime Configuration

Requirement: certain feature flags must take effect without restarting all Pods.

Design needs:

- a change-delivery mechanism;
- validation;
- storage of current active values;
- synchronization across replicas;
- behavior when the watcher loses connection;
- rollback when new configuration is invalid;
- metrics or logs tracking configuration versions.

Configuration Watcher can be part of this design, but it does not automatically solve threads holding stale values or beans that do not support refresh.

## 8. Relationship Between Dependencies and RBAC

A dependency can change a Pod's API permission requirements. Build a permission table before deployment:

| Component | Resources Possibly Needed | Verbs Possibly Needed | Scope to Verify |
| --- | --- | --- | --- |
| DNS/HTTP client calling Service | No resource reads needed to call | None | NetworkPolicy and API auth |
| DiscoveryClient | Service, EndpointSlice, or matching resource | get, list, watch depending on implementation | Namespace or cluster |
| Config integration | ConfigMap, Secret | get, list, watch depending on implementation | Namespace |
| Configuration Watcher | Configuration resources | watch and related read permissions | Namespace or config scope |
| LoadBalancer | Instance list from discovery | Depends on discovery | Same instance source |

A ServiceAccount is only an identity. A Role or ClusterRole describes permissions; a RoleBinding or ClusterRoleBinding binds those permissions to the identity.

Least-privilege principles:

- Do not grant list/watch Pods just because the app calls a Service.
- Do not grant Secret read access if the app only needs ConfigMaps.
- Do not use ClusterRoleBinding when a namespaced Role is enough.
- Do not add create, update, patch, or delete for a read-only component.
- Verify permissions for dependencies actually enabled rather than granting permissions for every future capability.

RBAC does not replace NetworkPolicy. Having permission to read a Service does not guarantee you can open a TCP connection to the backend. Conversely, having network access does not grant permission to read resources via the API.

## 9. Structuring Project Dependencies in Layers

A project should separate dependencies into explainable layers:

### Application Layer

This covers the HTTP client, serialization, timeouts, and error handling. This layer is required regardless of whether endpoints are addressed via DNS or discovery.

### Discovery Layer

Add only when the application needs service or instance information. Document which service IDs are used, what the instance source is, and how an empty list is handled.

### Configuration Layer

Choose a primary mechanism for each configuration type. Sensitive Secrets need logging policies, read restrictions, and rotation. ConfigMaps are non-sensitive yet still require change control.

### Load Balancing Layer

Add only when client-side instance selection or policies unavailable at the Service level are required. Clarify whether load balancing happens per request, per connection, or at another layer.

### Reload or Watcher Layer

Add only when runtime updates bring sufficient value over rollouts. Identify which beans, caches, and requests are affected.

Layer separation helps isolate failures: a DNS error is not automatically a discovery error; a `403` from the Kubernetes API is not a business HTTP API error; stale configuration is not automatically a LoadBalancer bug.

## 10. Illustrative Spring Example

Suppose `checkout` calls `orders`. The simple approach:

~~~yaml
orders:
  base-url: http://orders:8080
~~~

In the application, the HTTP client uses this base URL. When running in Kubernetes, the environment can pass the Service URL:

~~~yaml
env:
  - name: ORDERS_BASE_URL
    value: http://orders.shop:8080
~~~

Do not attach LoadBalancer if the base URL is a hostname already resolved by DNS. If switching to a service ID model, update client creation and discovery/load-balancing configuration intentionally.

When adding a ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  ORDERS_BASE_URL: http://orders.shop:8080
  ORDERS_TIMEOUT_MS: "800"
~~~

It can be injected into the Pod via `envFrom`. Only if you want configuration read directly and watched for changes through the Kubernetes API should you add Config integration or a watcher along with matching RBAC.

A complete system can involve all three groups, provided the underlying questions remain separate:

- Where does the `orders` address come from?
- Where does the `timeout` value come from?
- At which layer is the specific instance chosen?

## 11. Common Misconceptions

### "Using Kubernetes always requires DiscoveryClient"

No. Services and DNS already provide stable names for many internal APIs. Discovery is only needed when the application requires specific discovery information.

### "Having DiscoveryClient automatically provides load balancing"

No. Discovery supplies information; LoadBalancer applies a selection policy. Both may live in the same integration yet remain two separate responsibilities.

### "With LoadBalancer, you don't need a Service"

Not necessarily. LoadBalancer needs an instance source and a network path. A Service may still serve as the access layer, or discovery may return direct addresses. You must know the exact model in use.

### "When a ConfigMap changes, Java's environment updates automatically"

No. An already-running process's environment does not self-update. You need a rollout, a volume with a reload mechanism, or a reload integration.

### "Config Watcher automatically refreshes every bean"

No. Watcher receives events; the application must have a safe mechanism to apply new data.

### "Grant read access to all resources so discovery works"

You shouldn't. Identify the exact resources and verbs required by your implementation, restrict to namespaces whenever possible, and test with the real ServiceAccount.

### "Services already load-balance, so timeouts aren't needed"

No. Services route traffic; HTTP clients still need timeouts, error handling, and conditional retries.

## 12. Decision-Making Workflow

Before adding a dependency, answer in order:

1. Does the client only need a stable address? If yes, start with Service and DNS.
2. Does the client need to list services or instances? If no, skip discovery.
3. Does configuration need API access, or are env/volumes sufficient? Choose the less stateful option when appropriate.
4. Must configuration changes take effect while the process is running? If no, a controlled rollout may be enough.
5. Does the client need to select instances by custom metadata or policy? If no, do not add client-side load balancing.
6. If LoadBalancer is needed, what is the instance source and are returned addresses reachable?
7. Which RBAC verbs, resources, and namespaces does the new dependency require?
8. When the Kubernetes API or discovery temporarily fails, does the app use cache, stale values, retries, or fail startup?
9. When no instances exist or new configuration is invalid, what are the observability and rollback behaviors?

A short decision record might look like:

~~~text
Calling orders: Service DNS, no DiscoveryClient.
Timeout configuration: ConfigMap env, updated via rollout.
Sensitive data: Secret volume, never log values.
Client-side selection: not needed.
Application RBAC: no Kubernetes API read access for the orders call path.
~~~

Such documentation keeps build dependencies, manifests, and RBAC aligned under one consistent rationale.

## 13. Post-Setup Verification

We do not run builds or tests in this lesson; the steps below serve as a checklist for learners in an appropriate environment:

- Verify the actual URL the application receives when running inside a Pod.
- Confirm whether the host is a Service DNS name or a service ID for LoadBalancer.
- Check the Service selector and endpoints when calling the API.
- If using discovery, inspect the returned instance list and metadata.
- If using ConfigMaps or Secrets, verify whether data arrives via env, volume, or the Kubernetes API.
- If using a watcher, test change events, reconnects, and configuration versioning.
- Verify the ServiceAccount and least-privilege permissions for exact resources, verbs, and namespaces.
- Observe timeouts, retries, connection counts, and selected instances.
- Test behavior when backends are unready or the instance list is empty.

Every check should answer a specific architectural question. Never add a dependency or RBAC permission just to silence an error without identifying the failing layer.

## 14. Conclusion

Service discovery, configuration, and load balancing are three related yet distinct needs. Services and DNS are often sufficient for a client calling an internal API by a stable name. `DiscoveryClient` fits when the application needs to know about services or instances. ConfigMaps, Secrets, and Config integration offer ways to supply configuration to an application; Configuration Watcher is only needed when runtime changes are truly required. Spring Cloud LoadBalancer fits when the client must select instances using its own policy.

Choosing dependencies by actual need reduces integration code, RBAC scope, and operational state. Before enabling a starter, identify where addresses are resolved, how configuration is loaded, and at which layer instances are selected. When these three questions have clear answers, your Spring Cloud Kubernetes project setup becomes much easier to verify and diagnose.
