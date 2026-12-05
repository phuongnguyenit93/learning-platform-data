# Endpoints, EndpointSlice, and Their Relationship with Service

## 1. Why a Service Is Not Yet the Target Pod

When a Spring application calls `inventory-service`, it typically does not want to know where each individual Pod is running. The application needs a stable access point, while Kubernetes needs a way to record which addresses can receive traffic.

Three objects have related but distinct roles:

- **Service** defines a stable access point, ports, and how the workload set is selected.
- **EndpointSlice** records the grouped backend addresses for a Service, along with ports and associated status.
- **Pod** is where the container process actually runs.

You can visualize the data flow as follows:

```text
Spring application
    |
    | calls inventory-service:8080
    v
Service (ClusterIP/DNS/port)
    |
    | links to matching backends
    v
EndpointSlice
    |
    | Pod addresses and readiness conditions
    v
inventory Pod
```

A `Service` contains no application code and does not turn into a Pod by itself. An `EndpointSlice` is not a single address for an application to cache permanently. It is underlying data used to route traffic to the backends that the `Service` represents.

In the **Spring Cloud Kubernetes** module, understanding this boundary helps you pick the right integration. An application can call a Service via DNS without reading the Kubernetes API. When an instance list is needed for `DiscoveryClient` or Spring Cloud LoadBalancer, an integration can retrieve Service and endpoint data from Kubernetes. Each choice brings a different permission, caching, and change-handling model.

## 2. Service Provides the Name and Access Policy

A Service typically holds these key fields:

- Name and namespace, forming a stable cluster DNS name.
- One or more `port`s that clients call.
- `targetPort`, the port to which traffic is forwarded on the backend.
- Service type, such as `ClusterIP`, `NodePort`, `LoadBalancer`, or headless Service.
- Selector, if the Service uses labels to find backends automatically.

Example internal Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: shop
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
  type: ClusterIP
```

With a `ClusterIP` Service, clients inside the cluster can use:

```text
http://inventory-service:8080
```

If the client is in another namespace, the fully qualified name typically has the form:

```text
http://inventory-service.shop.svc.cluster.local:8080
```

The cluster domain name can be configured differently, so the example above should not be hardcoded when an environment uses another suffix. Spring Boot can receive the base URL via `ConfigMap`, `Secret`, or environment variables suited to the deployment.

When a client calls a Service, it does not need to read the Pod list itself just to send an HTTP request. DNS provides the Service address, while the cluster's networking layer and proxy mechanism route the connection to a backend. This is usually the simplest option for calls between services with stable names.

## 3. Selectors Create the Link to Backends

A Service selector is a set of label conditions. In the example above, the Service looks for objects matching:

```text
app = inventory
```

Only Pods carrying matching labels are considered for the Service. The selector does not rely on the Deployment name, container name, or Java class name.

A sample Deployment can attach labels on the Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory
  template:
    metadata:
      labels:
        app: inventory
    spec:
      containers:
        - name: app
          image: example/inventory:1.0
          ports:
            - name: http
              containerPort: 8080
```

Two places must be distinguished:

- The Deployment's `spec.selector.matchLabels` determines which Pods fall under the Deployment's management.
- The Service's `spec.selector` determines which Pods the Service selects.

They commonly use the same label `app: inventory`, but Kubernetes does not automatically enforce that both selectors are identical. If you edit one and forget the other, the Deployment can keep running Pods while the Service has no backends.

The Service selector also does not verify that a process is actually listening on the right port. `targetPort: 8080` only works if the container or Pod has a process accepting connections on that port. Port names can help keep references consistent, yet you still must verify that the application and manifest align.

## 4. Endpoints and EndpointSlice

### 4.1. Endpoints as Backend Data

Kubernetes originally represented Service backends via the `Endpoints` object. This object could hold the addresses and ports of all backends. In large systems, a single oversized list in one object is hard to scale and update efficiently.

`EndpointSlice` splits the backend set into smaller chunks. One Service can map to multiple `EndpointSlice`s. Each slice contains a subset of endpoints and shared port information for that slice.

Abbreviated example of an `EndpointSlice`:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: inventory-service-abcde
  namespace: shop
  labels:
    kubernetes.io/service-name: inventory-service
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.20.1.15
    conditions:
      ready: true
      serving: true
      terminating: false
    nodeName: worker-a
  - addresses:
      - 10.20.2.22
    conditions:
      ready: false
      serving: true
      terminating: false
    nodeName: worker-b
```

The manifest above illustrates the structure and should not be treated as a manual way to maintain backends for a selector-based Service. Normally, Kubernetes controllers create and update `EndpointSlice`s based on the Service, Pods, readiness, and related conditions.

The `kubernetes.io/service-name` label links the `EndpointSlice` to the Service name in the same namespace. A Service can have multiple slices, so discovery clients must merge data from all matching slices before building an instance list.

### 4.2. EndpointSlice Does Not Always Contain Only Ready Endpoints

An endpoint can carry multiple conditions:

| Condition | Meaning when reading discovery |
|---|---|
| `ready` | The backend is ready to receive traffic according to the state published by Kubernetes |
| `serving` | The backend is still serving; useful during transition phases |
| `terminating` | The endpoint belongs to a terminating Pod and must be handled per connection policy |

Exact transition-handling details depend on the Kubernetes version, Service type, and the component consuming the data. Applications should not blindly treat every address in every `EndpointSlice` as valid for new requests.

For normal business clients, unready backends should not be placed into the new-request instance pool. During graceful termination, an endpoint may continue serving existing open connections while not accepting new requests. Policies of `kube-proxy`, ingress, service mesh, or custom clients can make observed behavior differ.

When investigating a request routed to the wrong Pod, check all of:

1. Does the Pod have a readiness probe and is it passing?
2. What conditions does the `EndpointSlice` publish?
3. Does the Service have special settings like `publishNotReadyAddresses`?
4. Does the client or load balancer cache endpoint data?
5. Are HTTP connections kept alive across the moment endpoints change?

## 5. Readiness Decides Whether a Backend Should Receive New Traffic

A Spring application may already have an open port yet not be ready for business requests. For instance, the application might still be running migrations, not yet connected to its datastore, or still loading mandatory configuration.

The readiness probe describes the condition for a Pod to be considered ready. Example with Spring Boot Actuator:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: shop
spec:
  template:
    spec:
      containers:
        - name: app
          image: example/inventory:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
```

Readiness and liveness serve different purposes:

- **Readiness:** temporarily stops sending new traffic to a Pod when it cannot serve safely.
- **Liveness:** indicates whether a container needs to be restarted because it is stuck or unresponsive.
- **Startup:** gives slow-starting applications time to get past initialization before liveness begins applying.

Do not use liveness to represent a transient dependency such as the API server or a database if doing so causes all Pods to restart continuously. Misconfigured liveness can turn an external outage into a restart loop, wiping caches and adding load.

Readiness also does not replace comprehensive business checks. A health endpoint can return success while a specific feature is broken. Choose a set of checks that reflect traffic-serving eligibility for the service, with reasonable timeouts and without overloading dependencies.

## 6. When Does a Service Not Use a Selector?

A Service can omit a selector. This is useful when backends are not label-selected Pods, or when mapping to an external target outside the cluster must be managed separately.

For example, a selectorless Service creates a stable name and port:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-inventory
  namespace: shop
spec:
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Such a Service does not automatically get backend endpoints merely because `port` is declared. An appropriate mechanism must supply an `EndpointSlice`, or a Kubernetes-supported binding mode for that case must be used. You cannot arbitrarily attach an `EndpointSlice` with mismatched data and expect the system to accept it.

Remember that "the Service exists" and "the Service has backends to route to" are two different conditions. When DNS resolves the name yet connections fail, check endpoints too—not just whether the Service exists.

A headless Service with `clusterIP: None` also follows a different model:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-headless
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

DNS for a headless Service can return individual Pod addresses instead of a single `ClusterIP`. This is suitable for systems that need to identify each backend individually, though it changes client assumptions about DNS, load balancing, and address lifecycles. Do not switch from `ClusterIP` to headless just to "see Pods" without clearly defining client responsibilities.

## 7. Relationship with DiscoveryClient and Spring Cloud LoadBalancer

### 7.1. Calling a Service via DNS

If `order-service` only needs to call `inventory-service`, configuring the URL to the Service name is usually enough:

```properties
inventory.base-url=http://inventory-service.shop.svc.cluster.local:8080
```

This path does not require `order-service` to read Services or EndpointSlices via the Kubernetes API. The Pod only needs networking, DNS, and the right endpoint configuration. This reduces RBAC permissions and minimizes control plane connections.

Kubernetes is responsible for updating Service backends. The HTTP client must still handle timeouts, bounded retries, connection pooling, and transient errors. DNS succeeding does not guarantee backends are healthy; endpoints and networking still require observability.

### 7.2. Using DiscoveryClient When an Instance List Is Needed

`DiscoveryClient` creates an abstraction so a Spring component can query a list of instances by service name. A Kubernetes integration backend can pull data from `Service` and `EndpointSlice`, depending on features, version, and configuration.

High-level flow:

```text
DiscoveryClient
    -> Spring Cloud Kubernetes integration
    -> Service and EndpointSlice
    -> List of ServiceInstance
    -> Service-calling component
```

When using this approach, verify:

- Which resources the client reads: `Service`, `Endpoints`, `EndpointSlice`, `Pod`, or other metadata?
- Does the client read in the current namespace or across multiple namespaces?
- How is data cached and refreshed?
- Are unready endpoints filtered out?
- How are Service ports mapped into `ServiceInstance` host and port?
- Does the `ServiceAccount` have the required `get/list/watch` permissions?

Do not grant cluster-wide read permissions just because an application calls `DiscoveryClient`. If the module and client allow namespace scoping, restrict scope to the business boundary.

### 7.3. Using Spring Cloud LoadBalancer

Spring Cloud LoadBalancer can choose one instance from the list provided by `DiscoveryClient`. In that setup, two layers must be distinguished:

| Layer | Role |
|---|---|
| Kubernetes Service | Access point and cluster-level routing policy |
| `DiscoveryClient` | Reads and converts backend data into `ServiceInstance`s |
| Spring Cloud LoadBalancer | Picks one instance according to a client-side strategy |
| HTTP client | Opens connections, enforces timeouts, retries, and handles responses |

If the LoadBalancer picks a Pod address from `EndpointSlice`, the application participates in client-side load balancing. If the application calls the Service's `ClusterIP`, Kubernetes continues selecting the backend at the infrastructure layer. Stacking multiple layers can be valid, provided you know what each layer is selecting.

A design can exhibit unexpected request distribution because:

- LoadBalancer picks an instance, yet the connection pool keeps long-lived connections open.
- The discovery cache has not evicted an endpoint that is no longer ready.
- Both the Service and client-side load balancing apply separate strategies.
- Retries send a request to another instance after the first request may already have been processed.
- Service ports and Pod ports are mapped incorrectly.

Retries should only be enabled when operations are safely repeatable or backed by idempotency. Do not turn endpoint churn into a reason for unbounded retries.

## 8. RBAC for Reading Endpoints

Reading `EndpointSlice` requires permissions on resources in the `discovery.k8s.io` API group. Example minimal `Role` in one namespace:

```yaml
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
```

This `Role` only illustrates resource scope; actual permissions must match the behavior of the integration in use. A client might also need `endpoints`, `pods`, or `configmaps` for other features. Do not guess permissions from dependency names.

A `RoleBinding` binds the `Role` to a `ServiceAccount`:

```yaml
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
```

Common mistakes:

| Mistake | Consequence |
|---|---|
| `ServiceAccount` exists without a `RoleBinding` | API returns `403 Forbidden` |
| Granting permissions on core API only and omitting `discovery.k8s.io` | Cannot read `EndpointSlice` |
| `Role` in namespace `shop`, while client reads another namespace | Permissions do not apply outside that namespace |
| Granting `get` only, while client uses `list/watch` | Discovery startup or refresh fails |
| Granting `cluster-admin` to fix `403` | Permissions far exceed need and increase risk |

If you do not need to read the Kubernetes API, use Service/DNS and avoid granting these permissions. If dynamic discovery is needed, start from logs or the integration's configuration docs to determine actual API operations, then narrow permissions.

## 9. EndpointSlice Churn and Eventual Consistency

Endpoints are not static data. When a new Pod passes readiness, its address can be added to the ready set. When a Pod stops or loses readiness, its address can be removed or change state. These steps pass through controllers and networking mechanisms, so there is latency between a Pod state change and each client observing it.

A discovery client must tolerate:

- `EndpointSlice` updates arriving across multiple events.
- Watches disconnecting and having to reconnect.
- Caches temporarily holding stale data.
- A Pod just becoming ready while not yet visible everywhere.
- A Pod just stopping while connection pools still hold old connections.
- Instances changing while requests are in flight.

Do not treat the discovery cache as an absolute source of truth for transactions. Caching reduces queries and speeds up reactions, but business logic must still handle connection failures and unsuccessful responses.

With Spring Cloud Kubernetes, monitor last sync time, watch errors, instance list size, and refresh latency if the integration exposes those signals. Do not log tokens, Secrets, or full sensitive payloads during diagnostics.

## 10. Investigation Procedure When a Service Cannot Reach Pods

When `order-service` cannot reach `inventory-service`, inspect layer by layer:

1. Does the Service name have the right namespace and DNS suffix?
2. Do the Service `port` and `targetPort` match the application?
3. Does the Service selector match Pod labels?
4. Is there an `EndpointSlice` associated with the Service?
5. Do endpoints have the right addresses and ports?
6. What is the `ready` condition of each endpoint?
7. Is the Pod listening on the right interface and port?
8. Is a `NetworkPolicy` or firewall blocking traffic?
9. Is the client caching old addresses or holding stale connections?
10. If using `DiscoveryClient`, does the `ServiceAccount` have permissions in the right namespace and API group?

The following table helps isolate the cause:

| Symptom | Layer to inspect first | Interpretation |
|---|---|---|
| DNS fails to resolve | Namespace, Service name, and DNS | Has not reached the `EndpointSlice` step yet |
| DNS returns a result but connection refused | Pod, port, `targetPort`, and application | Address exists, but no process accepts connections |
| Timeout | Network, `NetworkPolicy`, node, and Pod | Distinguish blocked traffic from an unresponsive backend |
| Service has no backends | Selector, Pod labels, and readiness | Deployment may be running while Service selects the wrong targets |
| Discovery returns empty list | RBAC, namespace, API group, and cache | Client cannot read or filters out all endpoints |
| Requests hit old Pods | Cache, connection pool, and refresh timing | Endpoints changed but the client has not converged |
| API returns 403 | `Role`, `RoleBinding`, `ServiceAccount` | Control plane read permission error, distinct from business HTTP errors |

Do not solve DNS errors by adding RBAC. Do not solve `403` errors by changing readiness. Each layer has its own evidence to inspect.

## 11. Mini-Exercise: Adding a Pod Without Disruption

Suppose `inventory-service` currently has two Pods. The goal is to add a third Pod safely.

Expected flow:

```text
New Pod created
    -> Spring application starts
    -> startup probe passes (if configured)
    -> readiness probe succeeds
    -> EndpointSlice publishes ready endpoint
    -> Service/LoadBalancer can select backend
```

Verify that:

- Readiness passes only after the application has mandatory configuration.
- Application port and `targetPort` match.
- The new Pod carries the right Service selector labels.
- `EndpointSlice` gains the new address with the right port.
- Test traffic to the new Pod succeeds before increasing load.
- When a Pod is stopped, readiness drops or termination removes the Pod from new selection before the process exits.

For a Spring application using `DiscoveryClient`, the instance list may update after `EndpointSlice` changes. Thus, "Pod is ready" and "every client sees the Pod" are not the exact same instant. Rollout tests need a convergence window and real error checking.

## 12. Common Misconceptions

### "A Service is a special kind of Pod"

A Service is an access and routing abstraction. Pods run applications; `EndpointSlice` records backends a Service can associate with. The three concepts have distinct lifecycles and responsibilities.

### "If a Service exists, it definitely has backends"

A selectorless Service or one with a wrong selector may have no matching endpoints. Check `EndpointSlice` and Pod labels.

### "Every address in an EndpointSlice receives new requests"

An endpoint can be unready or terminating. Clients must respect conditions and integration policies.

### "Readiness makes the application completely healthy"

Readiness only reflects traffic-serving eligibility per chosen criteria at check time. It does not guarantee every transaction will succeed.

### "Using EndpointSlice means the application must call the API server"

Not required. Clients typically call a Service via DNS; only discovery components read `EndpointSlice` to build an instance list.

### "Having DiscoveryClient means Service is unnecessary"

`DiscoveryClient` still needs a discovery source and connection policy. In Kubernetes, `Service` is usually the foundational identity and configuration anchor; `DiscoveryClient` does not automatically replace every role of a `Service`.

## 13. Design Checklist

Before deploying a Spring application alongside a Service, answer:

- What are the Service name, namespace, `port`, and `targetPort`?
- Does the Service selector match the exact labels on the Pod template?
- Does the backend need a `ClusterIP` or headless Service?
- Which conditions does the readiness probe verify before an endpoint accepts traffic?
- Does the application need to inspect `EndpointSlice`, or is calling the Service via DNS enough?
- If using `DiscoveryClient`, which resources and namespaces does the client need to read?
- Is Spring Cloud LoadBalancer choosing a `ClusterIP` or backend instance addresses?
- How do caching, watches, timeouts, and retries handle endpoint changes?
- When Pod termination begins, how is new traffic stopped before the container exits?
- Are there metrics or logs for instance count, refresh timestamps, and discovery errors?

If the answer is simply "the application needs to call a service with a fixed name," Service/DNS is usually the sensible starting point. If the application needs an instance list or metadata-based selection, `DiscoveryClient` and Spring Cloud LoadBalancer can fit, provided they come with minimal RBAC, bounded caching, and clear error handling.

Endpoints and `EndpointSlice` are the bridge between Pod state and Service traffic. Understanding that bridge helps design accurate readiness checks, diagnose errors by layer, and decide when Spring Cloud Kubernetes features are truly necessary.
