# Service, Selectors, and the Set of Serving Pods

In Kubernetes, a Pod is where containers run, but it is not a stable address for other applications to call directly. A Pod can be replaced, moved to another node, assigned a new IP address, or become temporarily unready. A `Service` creates a stable access point and uses a selector to determine which Pods can receive traffic.

This is an important foundation when deploying Spring applications on Kubernetes. `order-api` can call `catalog-api` by Service name instead of knowing the IP of each Pod. When discovery is needed at the Spring Cloud layer, Service information and the endpoint set can serve as the source for `DiscoveryClient` or Spring Cloud LoadBalancer. However, calling via Service DNS and querying an instance list are two distinct usage patterns that should be chosen based on actual needs.

This lesson belongs to the **Kubernetes Foundations** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to understand the flow from `Service` to selector, `EndpointSlice`, and `Pod`; know why readiness affects the endpoint set; and distinguish when DNS/`Service` alone suffices versus when discovery integration inside the Spring application is needed.

## 1. Four Objects to Distinguish

A request arriving at an application typically involves four layers:

| Object | Role | Stability |
| --- | --- | --- |
| `Pod` | Runs one or more containers of the application | Low; IP and lifecycle can change |
| `Service` | Stable access point for a group of Pods | Stable within cluster scope by Service name and address |
| `Selector` | Label condition for a Service to select Pods | Declared by manifest; changing selector can change target set |
| `EndpointSlice` | List of managed target addresses for a Service | Changes dynamically with Pods, readiness, and endpoint state |

Conceptual flow:

~~~text
HTTP client in order-api
          |
          v
catalog-api DNS in Kubernetes
          |
          v
Service catalog-api
          |
          | selector: app=catalog-api
          v
EndpointSlice
          |
          v
catalog-api Pod eligible to receive traffic
~~~

A `Service` contains no business code and runs no containers on behalf of Pods. It is a network abstraction along with a mechanism for selecting and distributing traffic. Kubernetes controllers update `EndpointSlice` objects when matching Pods are created, deleted, relabeled, or change readiness state.

## 2. Pods and Labels: The Data Services Use to Pick Targets

A Service's selector typically matches labels in `metadata.labels` of Pods or labels in `spec.template.metadata.labels` of a Deployment. Selectors do not match Deployment names, container names, or image names.

Example Deployment creating two Pods labeled `app: catalog-api` and `version: stable`:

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
        version: stable
    spec:
      containers:
        - name: catalog-api
          image: registry.example.com/shop/catalog-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
~~~

The Deployment's `spec.selector.matchLabels` identifies which Pods belong to the Deployment. In this example, the label `app: catalog-api` is also used by the Service to select Pods. Both selectors relate to the same Pods but belong to two different objects: the Deployment uses its selector to manage replicas, while the Service uses its selector to choose network targets.

Do not manually edit labels on a running Pod and expect the Deployment and Service to retain the same meaning. If a label no longer matches the Service, the Pod can be removed from the endpoint set; if the change breaks the Deployment's selector, rollout management can also become confusing. Make label changes through manifests and verify relationships between selectors.

## 3. How a Service Selector Builds the Endpoint Set

A Service can declare a simple selector:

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

In this example:

- `selector.app=catalog-api` selects Pods with matching labels in namespace `shop`.
- `port: 80` is the port the Service exposes to clients.
- `targetPort: http` points to the port named `http` on the target container, declared as `8080` in the Pod template.
- Clients call the Service on port `80`; traffic is forwarded to port `8080` of an eligible Pod.

You can use a port number instead of a name in `targetPort`, but a named port clarifies intent and avoids repeating numbers across manifests. The port name must exist on selected Pods; if the mapping is wrong, the Service can still exist while requests fail.

Each Service with a selector is used by controllers to construct corresponding `EndpointSlice` objects. `EndpointSlice` represents endpoint addresses and statuses more efficiently than the older `Endpoints` model when target counts grow large. Applications usually do not need to read `EndpointSlice` directly just to call a Service via DNS; `kube-proxy` or the cluster's networking mechanism handles traffic distribution.

If a Service has no matching Pods, the Service can still be created without any serving endpoints. DNS may still resolve the Service name, while connections to it have no ready backend. Thus, "the Service name resolves" is not sufficient proof that the target application is serving.

## 4. Readiness Decides Whether a Pod Should Receive Traffic

A Pod whose labels match the selector is not necessarily ready to accept requests. Readiness probes allow the application to signal that it has initialized enough to serve. When a Pod is not ready, its endpoint is normally excluded from regular Service traffic.

Example container section for a Spring Boot application:

~~~yaml
containers:
  - name: catalog-api
    image: registry.example.com/shop/catalog-api:1.0.0
    ports:
      - name: http
        containerPort: 8080
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http
      periodSeconds: 5
      failureThreshold: 3
~~~

The endpoint must be enabled and properly configured by the application. Kubernetes does not automatically know `/actuator/health/readiness` exists merely because the image contains Spring Boot Actuator. Port, path, scheme, timeouts, and health criteria must match the application.

Distinguish three states:

1. Container running: the process may still be alive.
2. Pod ready: the Pod is considered eligible to receive traffic per readiness conditions.
3. Application processing properly: real business requests return correct results within acceptable latency.

Readiness is not a mechanical check of every dependency. If `catalog-api` loses an auxiliary feature but can still serve core APIs, marking the entire Pod unready can degrade availability. Conversely, if the application has not connected to a mandatory data source, readiness should reflect that the Pod should not receive traffic yet.

`livenessProbe` governs whether to restart a container when it is considered no longer functioning per liveness criteria. `startupProbe` allows time for slow-starting processes. Do not use liveness as a substitute for readiness, because a temporary external dependency failure can cause Kubernetes to restart many Pods at once instead of temporarily taking them out of rotation.

## 5. Service Ports and Container Ports

A common configuration mistake is mixing up three names:

| Field | Where it lives | Meaning |
| --- | --- | --- |
| `containerPort` | Pod template | Port the container is expected to listen on; primarily descriptive and used for named port references |
| `targetPort` | Service | Port on the Pod to which the Service forwards requests |
| `port` | Service | Port the Service exposes to clients |

Example:

~~~yaml
# Pod template
ports:
  - name: http
    containerPort: 8080

# Service
ports:
  - name: http
    port: 80
    targetPort: http
~~~

Clients in the same namespace call `http://catalog-api:80`. The Service forwards to the Pod port named `http`, which maps to `8080` in the example. Clients do not need to know the container port once the Service exposes a stable port.

`containerPort` does not automatically open firewalls or make a process listen. The application still must bind to the right address and port inside the container. `NetworkPolicy`, node firewalls, CNI, or environment network policies can also affect connectivity.

If a Service exposes multiple ports, each port must have a unique name:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http
  - name: management
    port: 8081
    targetPort: management
~~~

Do not expose management ports such as Actuator more broadly than necessary. Use a separate Service, `NetworkPolicy`, and authentication mechanisms to restrict management access paths.

## 6. DNS and Namespace Scope

A Service has a stable DNS name inside the cluster. From a Pod in the same namespace, clients can usually use the short name:

~~~text
http://catalog-api:80/products/42
~~~

From another namespace, you can use the namespace-qualified name:

~~~text
http://catalog-api.shop:80/products/42
~~~

The fully qualified domain name typically has the form:

~~~text
catalog-api.shop.svc.cluster.local
~~~

The cluster domain suffix can be configured differently, so applications should not hardcode the suffix if the environment has custom conventions. Short names also only apply within the Pod's DNS search domain.

DNS resolves the Service name; it does not supply an instance list to Java code. If an application only needs to call a stable Service, `WebClient`, `RestClient`, or an HTTP client can call that hostname without `DiscoveryClient`.

If an application needs to query a list of instances through the Spring Cloud abstraction, it can use `DiscoveryClient` with an appropriate implementation. Doing so adds requirements around permissions, data retrieval, and handling updates. Do not add discovery merely because every HTTP call inside a cluster is casually called "service discovery."

## 7. ClusterIP, Headless Service, and When to Use Each

### 7.1. Regular Service

A regular Service usually receives a virtual cluster IP, commonly called a `ClusterIP`. Clients call a single stable address; the cluster networking layer routes requests to an eligible endpoint.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

`ClusterIP` fits when clients only need to call a logical service and let Kubernetes handle distribution across Pods. This is usually the first choice for an internal API.

### 7.2. Headless Service

Setting `clusterIP: None` creates a headless Service. In this case, DNS does not provide the same single virtual IP as a regular Service; DNS can return the individual Pod endpoint addresses according to the cluster's DNS discovery mechanism.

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

A headless Service is useful when clients or systems need each member address individually, such as certain stateful patterns or protocols that manage membership themselves. It does not automatically provide client-side load balancing, retries, health policies, or guarantee the application picks the right endpoint.

Do not use a headless Service just to get "more detailed discovery" before determining what the client needs to do with the address list. For typical stateless APIs, a `ClusterIP` Service with clear readiness is usually simpler.

### 7.3. Service Without a Selector

A Service without a selector can be paired with manually managed `EndpointSlice` objects or another mechanism to point to targets outside standard Pod selection. This is an advanced pattern; it does not create backends on its own.

If a selectorless Service has no corresponding `EndpointSlice`, clients may resolve the Service name yet have nowhere to send traffic. Check the endpoint source before diagnosing application code.

## 8. A Service Is Not Always an External LoadBalancer

`ClusterIP` is only for in-cluster access. If an application must be exposed externally, `NodePort`, `LoadBalancer`, or `Ingress`/`Gateway` can be used depending on platform and architecture. These mechanisms extend the access path without changing how selectors and backing Pods work behind a Service.

- `ClusterIP`: stable internal address.
- `NodePort`: opens a port on nodes according to Kubernetes mechanisms.
- `LoadBalancer`: requests the environment to provision or integrate an external load balancer.
- `Ingress`/`Gateway`: routes HTTP or TCP at a higher layer to one or more Services.

The Kubernetes Service `LoadBalancer` type and Spring Cloud LoadBalancer only share a general purpose in name—they are not the same component. A Kubernetes Service distributes traffic within cluster infrastructure or from an external entry point. Spring Cloud LoadBalancer selects an instance on the client side when the client is integrated with it.

Avoid creating hard-to-observe double-routing loops, such as a client picking an endpoint with a LoadBalancer only to pass through another distributing Service without reason. Clarify what each layer selects and which layer owns timeouts, retries, circuit breaking, and error observability.

## 9. Service and Spring Cloud Kubernetes

There are three ways a Spring application can interact with a Service:

| Need | Appropriate approach | Kubernetes API permissions for the application |
| --- | --- | --- |
| Call a stable API by name | DNS + Service + HTTP client | Usually no Service read permissions needed just for network calls |
| Fetch instance list via Spring Cloud abstraction | `DiscoveryClient` and an appropriate implementation | May require read permissions on discovery resources |
| Select instances on the client | Spring Cloud LoadBalancer paired with an instance source | Depends on instance source and integration mode |

When using `DiscoveryClient` directly against the Kubernetes API, each application Pod may need its own `ServiceAccount` and RBAC. Required operations may include `get`, `list`, or `watch` on specific resources, depending on implementation and configuration. Do not grant `cluster-admin` just to fix a discovery error.

When using a dedicated Discovery Server, applications can call that server over HTTP instead of reading the Kubernetes API directly for discovery. That centralizes discovery read permissions on the server, though the server becomes a shared operational dependency. It does not eliminate permissions the application needs for `ConfigMap`, `Secret`, or other Kubernetes API features.

If a selector is misconfigured, both regular DNS clients and `DiscoveryClient` can produce misleading symptoms in different ways. A DNS client may connect to the Service and fail due to having no endpoints; `DiscoveryClient` may return an empty list or unexpected data. Checking Pod labels, selectors, `EndpointSlice`, and readiness in order separates network issues from application errors.

## 10. Troubleshooting a Service with No Backends

Suppose `order-api` gets a timeout error when calling `http://catalog-api.shop:80`. Trace this chain:

1. Does the DNS name resolve inside the `order-api` Pod?
2. Does the `catalog-api` Service exist in the right namespace?
3. Do `port` and `targetPort` match the application port?
4. Does the Service selector match actual labels on Pods?
5. Does the `EndpointSlice` contain any backend addresses?
6. Is the Pod ready according to its readiness probe?
7. Is the application inside the Pod listening on the expected address and port?
8. Does a `NetworkPolicy` or networking mechanism block the namespace or port?
9. Is the target application responding slowly, closing connections, or rejecting requests?

Quick diagnostic table:

| Observation | Possibilities to check |
| --- | --- |
| DNS does not resolve | Name, namespace, cluster DNS, or resolver configuration |
| Service exists but has no endpoints | Selector, Pod labels, namespace, readiness |
| Endpoints exist but connection refused | `targetPort`, process not listening, misdeclared `containerPort` |
| Connection times out | `NetworkPolicy`, network routes, unhealthy endpoints, unresponsive app |
| HTTP 404/500 | Request reached the app; check routes and business errors |
| `DiscoveryClient` returns empty list | Namespace scope, RBAC, resource types, or implementation cache |

Resolving the Service name only confirms part of the path. `EndpointSlice` having addresses only indicates published targets; it does not prove the application processes requests properly. Observe probes, application logs, metrics, and response codes together.

## 11. Rollouts and Selectors: Keeping the Target Set Safe

When releasing a new version, a Deployment typically creates new Pods with compatible labels and gradually scales down old Pods. The Service keeps using the shared selector, while readiness controls when new Pods begin receiving traffic.

A strategy may use a shared `app` label and a `version` label to distinguish versions:

~~~text
Old Pod: app=catalog-api, version=stable
New Pod: app=catalog-api, version=canary
Shared Service: app=catalog-api
~~~

With the shared selector `app=catalog-api`, both groups can receive traffic during the transition. If a canary Service should target only one group, use a separate Service or a routing mechanism supporting corresponding selectors/traffic policies. Simply adding a `version` label to Pods does not split or weight traffic on its own.

Do not change a Service's selector mid-rollout without mapping the Pod set before and after. A selector change can abruptly drop all Pods from the service or pull the wrong workload into the target pool. With Deployments, immutable selector rules in the API also prevent certain fields from being updated in place.

Readiness prevents sending requests to new Pods before the application is ready, but it does not solve data migrations, protocol compatibility, or in-flight requests on old Pods. Safe rollouts require considering the entire application lifecycle.

## 12. Sample Configuration for an Internal Spring Application

The sample below shows an internal Service for `catalog-api` and part of a Deployment. It assumes namespace `shop` already exists, the application listens on port `8080`, and the readiness endpoint is configured in Spring Boot.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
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
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
~~~

`order-api` can call `http://catalog-api` or `http://catalog-api.shop` depending on namespace. The Service does not need to know the replica count; when the Deployment scales from three to five Pods, controllers update the `EndpointSlice` according to matching, ready Pods.

If `order-api` needs a list of individual instances for custom logic, document that reason in the design and choose the right discovery abstraction. If only a stable API is required, the Service hostname reduces the number of application components to operate and minimizes required Kubernetes API permissions.

## 13. Design Checklist

Before deploying a Service, check:

- The Service selector matches the exact labels on the Pod template.
- The Deployment selector and Service selector are understood as two separate relationships.
- `port` is the port clients call, while `targetPort` is the port Pods receive on.
- Named `targetPort` values exist on the Pods if port names are used.
- Readiness probes reflect actual serving capability.
- Startup and liveness probes do not trigger mass restarts when external dependencies fail temporarily.
- DNS is called with the proper namespace and environment suffix.
- The Service type fits the requirement: `ClusterIP`, headless, or another exposure type.
- `NetworkPolicy` and application authentication allow the required call path.
- `DiscoveryClient` or LoadBalancer is added only when there is a clear requirement.
- If reading the Kubernetes API, `ServiceAccount` and RBAC belong to the component actually calling the API.
- Observability exists for DNS, endpoints, readiness, latency, response codes, and application errors.

## 14. Self-Check

1. Why does calling a Pod IP directly break clients when a Deployment replaces Pods?
2. Which labels in your Pod template does your Service selector match?
3. What is the difference between `port`, `targetPort`, and `containerPort`?
4. Why can DNS resolve while requests still time out or have no backends?
5. How does a failing readiness probe affect the endpoint set, and how does that differ from a failing liveness probe?
6. When does a headless Service make more sense than a `ClusterIP` Service?
7. If an application only calls `catalog-api` by hostname, why might `DiscoveryClient` not be needed?
8. Which component needs RBAC if `DiscoveryClient` reads `Service` and `EndpointSlice` directly via the Kubernetes API?
9. During a rollout with `stable` and `canary` Pods, which group does the Service selector target?
10. What evidence shows that a Pod newly added to an `EndpointSlice` can actually serve requests?

A Service is the boundary that lets applications call a group of Pods via a stable address, while selectors and readiness determine which Pods belong to that group at any moment. Once you understand these three layers, a Spring application can start with Kubernetes DNS and Services; only add `DiscoveryClient`, Spring Cloud LoadBalancer, or other integrations when you need behavior that the underlying Service does not provide.
