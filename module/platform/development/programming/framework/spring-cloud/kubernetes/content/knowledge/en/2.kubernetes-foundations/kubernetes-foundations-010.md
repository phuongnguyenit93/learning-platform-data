# Internal DNS, Service Addresses, and Target Ports

In Kubernetes, Pods typically have ephemeral IP addresses. A Pod can be replaced after a rollout, moved to another node, or restarted with a new IP. Spring applications should not store Pod IPs as fixed call targets. A **Service** provides a stable access point, while **internal DNS** lets applications locate that access point by name.

This lesson belongs to the **Kubernetes Foundations** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module teaches how to integrate Spring applications with Kubernetes via `DiscoveryClient`, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, and Configuration Watcher; in this lesson we focus on the networking foundations needed before deciding whether application-side discovery is necessary.

The goal is to read a Service manifest, explain a request's path from DNS name to container, distinguish `port` from `targetPort`, choose the right address across namespaces, and diagnose connection failures without confusing DNS with readiness, selectors, or application ports.

## 1. Why Do Applications Need a Service Instead of Pod IPs?

Suppose `catalog-service` needs to call `inventory-service`. If the inventory Deployment has three Pods:

```text
inventory Pod A: 10.42.1.10
inventory Pod B: 10.42.2.11
inventory Pod C: 10.42.3.12
```

These IPs are the addresses of individual Pods at one point in time. When Pod B is replaced, the new IP may differ. If `catalog-service` calls `10.42.2.11` directly, that address is not a stable contract.

A Service creates a logical address and maintains a list of matching backends:

```mermaid
flowchart LR
    A[catalog-service] -->|inventory-service:8080| D[Internal DNS]
    D --> S[ClusterIP of inventory-service]
    S --> P1[inventory Pod A]
    S --> P2[inventory Pod B]
    S --> P3[inventory Pod C]
```

A Service typically selects Pods using a `selector`. As new Pods with matching labels become ready, the backing pool behind the Service can change without the calling application needing to know specific IPs.

A Service's logical address does not equate to a dedicated process listening like a Pod. Depending on the Service type and networking implementation, Kubernetes provides DNS, a virtual IP, and forwarding rules to backends. Applications should use the Service's name and port per the defined contract.

## 2. Four Concepts to Keep Separate

A minimal Service configuration typically involves four components:

| Component | Meaning | Example |
|---|---|---|
| Service name | Logical DNS name within the namespace | `inventory-service` |
| `clusterIP` | Virtual IP of the Service inside the cluster | `10.96.20.15` |
| `port` | Port the Service exposes to clients | `8080` |
| `targetPort` | Port on each backend Pod | `8081` |

If a client calls `inventory-service:8080`, the request goes to port `8080` of the Service. The Service can forward the request to port `8081` on the Pod if the manifest sets `targetPort: 8081`.

```text
catalog-service
  → inventory-service:8080
  → ClusterIP:8080
  → an inventory Pod:8081
  → Java process inside container
```

`containerPort` on a Pod only documents the port the container intends to use; it does not create DNS, expose a Service, or map `port` to `targetPort`. Traffic-routing port mapping is defined on the Service.

## 3. The Service Manifest and How to Read Each Field

Example Service for `inventory-service`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: shop
  labels:
    app.kubernetes.io/name: inventory
spec:
  selector:
    app.kubernetes.io/name: inventory
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8081
  type: ClusterIP
```

Meaning of the manifest:

- The Service is named `inventory-service` in namespace `shop`.
- The Service only selects Pods with label `app.kubernetes.io/name: inventory`.
- Clients call Service port `8080`.
- Backends receive traffic on port `8081`.
- `ClusterIP` is the default type, used only for in-cluster traffic unless further exposure is configured.
- The port name `http` makes references clearer across manifests and tools, though it does not replace verifying the actual port numbers.

The Deployment must create Pods whose labels match the selector, and the process inside the container must actually listen on port `8081` on an interface capable of receiving traffic:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: inventory
  template:
    metadata:
      labels:
        app.kubernetes.io/name: inventory
    spec:
      containers:
        - name: inventory
          image: example.invalid/inventory-service:demo
          ports:
            - name: http
              containerPort: 8081
```

The image field is an illustrative placeholder. `containerPort: 8081` documents the manifest; the application must still configure its server to actually listen on that port.

## 4. Internal DNS for a Service

When a Service is created, cluster DNS typically provides a short name within the namespace and a fully qualified name under the cluster DNS domain. Common forms are:

```text
inventory-service
inventory-service.shop
inventory-service.shop.svc
inventory-service.shop.svc.cluster.local
```

The short name fits when both client and Service reside in namespace `shop`. If `catalog-service` resides in namespace `store`, the short name `inventory-service` may resolve within `store` and not point to the Service in `shop`. When calling across namespaces, use at least:

```text
inventory-service.shop
```

The fully qualified domain name makes the target unambiguous in manifests or configurations shared across multiple namespaces:

```text
http://inventory-service.shop.svc.cluster.local:8080
```

`cluster.local` is a common default domain, though it can vary by cluster configuration. Therefore, avoid hardcoding this domain into logic if your deployment platform specifies a different domain; supply it via environment configuration when needed.

```mermaid
flowchart TD
    N[inventory-service] -->|current namespace| Q[inventory-service.shop]
    Q --> S[inventory-service.shop.svc]
    S --> F[inventory-service.shop.svc.cluster.local]
    F --> IP[ClusterIP or address set returned by DNS]
```

Short names are expanded using search domains in the Pod's resolver. That is why the exact same string `inventory-service` can mean different things when run in different namespaces. "Cannot resolve host" errors must be checked from inside the source Pod itself, not solely from a developer laptop outside the cluster.

## 5. `port`, `targetPort`, and `containerPort` by Example

Suppose the Java application listens on `8081`:

```yaml
containers:
  - name: inventory
    image: example.invalid/inventory-service:demo
    ports:
      - containerPort: 8081
```

The Service exposes port `80` and forwards to `8081`:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8081
```

Clients must call:

```text
http://inventory-service:80
```

Do not call `inventory-service:8081` merely because the container listens on `8081`. The path is:

```text
client:inventory-service:80
  → Service port 80
  → backend Pod port 8081
  → inventory application
```

If you want to use a port name as `targetPort`, the Pod must declare the matching port name:

```yaml
# Pod template
ports:
  - name: http-api
    containerPort: 8081

# Service
ports:
  - name: http
    port: 80
    targetPort: http-api
```

Using port names reduces duplicated numbers, provided names match and are checked whenever manifests change. For multi-port Services, every port must have a unique name within the Service.

## 6. Selectors Determine Backends; DNS Only Finds the Service

DNS resolves the Service name to Service metadata; it does not fix a broken selector. A Service can exist and have a `ClusterIP` yet have no usable endpoints if the selector does not match Pods.

Broken example:

```yaml
# Pod
labels:
  app: inventory

# Service
selector:
  app: inventory-service
```

In this example, the label values differ, so the Service selects no Pods. Clients can resolve `inventory-service`, yet requests have no backend to forward to.

When troubleshooting, separate two questions:

1. Does the Service name resolve?
2. Does the Service have ready endpoints to accept requests?

Do not conclude DNS is broken just because a Service has no backends. Conversely, having endpoints does not guarantee the application returns responses if `targetPort`, protocol, readiness, or network policies are wrong.

## 7. Readiness Affects the Backend Set

A Service typically uses Pod readiness state to decide whether a Pod should receive normal traffic. If the readiness probe fails, the Pod may still be running and hold an IP, yet should not be treated as a ready backend.

```yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8081
  initialDelaySeconds: 5
  periodSeconds: 10
```

This is an illustrative configuration; endpoint and port must match the application. Readiness is not a DNS health check. The Service name can still resolve while all Pods are unready. This distinction is very useful during diagnostics:

```text
DNS succeeds + no ready backends
  ≠ DNS failure
```

During rollouts, old Pods can be removed from the backend set before or after new Pods become ready depending on the Deployment strategy. Applications calling Services need timeouts and transient-error handling because backend set churn is a normal part of the cluster lifecycle.

## 8. Service Types and Their Effect on Addressing

### 8.1. ClusterIP

`ClusterIP` is the default choice for internal communication. In-cluster clients call the Service's DNS name, and the virtual IP operates inside the cluster network. This is the common model for `catalog-service` calling `inventory-service`.

```yaml
spec:
  type: ClusterIP
  ports:
    - port: 8080
      targetPort: 8081
```

### 8.2. Headless Service

Setting `clusterIP: None` creates a headless Service. DNS can return individual Pod addresses or related records rather than a single `ClusterIP`. This model fits when clients need to know each Pod individually, such as certain stateful systems or self-managed membership protocols.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-headless
  namespace: shop
spec:
  clusterIP: None
  selector:
    app.kubernetes.io/name: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8081
```

Do not switch to headless just to "make DNS faster." Clients must understand that results can contain multiple addresses and must implement selection, retries, unhealthy address eviction, and Pod churn handling.

### 8.3. NodePort and LoadBalancer

`NodePort` opens a port on nodes for external access in a cluster-dependent way. `LoadBalancer` asks the platform to provision or integrate an external load balancer. These two types change external access paths; they are not a reason for internal applications to bypass Service DNS.

For Pod-to-Pod calls in the same cluster, distinguish internal URLs from external addresses. Calling a public address from one Pod to another adds unnecessary network hops, cost, and failure points.

## 9. Ports in Spring Boot vs. Ports in Kubernetes

Spring Boot can listen on a port governed by `server.port`:

```yaml
server:
  port: 8081
```

If the Service sets `targetPort: 8081`, the path aligns. If the application listens on `8080` while the Service forwards to `8081`, DNS still works, yet connections to the backend may be refused or time out.

Port-mapping checklist:

| Location | Value to verify |
|---|---|
| Spring Boot config | `server.port` |
| Container | Port the process actually binds |
| Pod manifest | `containerPort` and documented port name |
| Service | `port` that clients call |
| Service | `targetPort` that backends receive on |
| Client URL | Service DNS name and `port` |
| Probes | Probe port and path |

`containerPort` does not force Spring Boot to change its port. Nor should you change the client URL to match `containerPort` if the Service exposes a different `port`.

## 10. Using DNS from a Spring Application

When calling a Service directly, application configuration may only need the DNS name and Service port:

```yaml
inventory:
  base-url: http://inventory-service.shop.svc.cluster.local:8080
```

Client beans read `inventory.base-url` and send requests to that address. For local or out-of-cluster test environments, that value can be overridden with another URL via the corresponding configuration source. This decouples service addresses from the image.

If `catalog-service` and `inventory-service` share the same namespace, you can use:

```yaml
inventory:
  base-url: http://inventory-service:8080
```

The fully qualified name is useful when configuration is shared or when clients call across namespaces. Still, treat the namespace as part of the deployment contract, not an optional detail.

### When to Add `DiscoveryClient`?

If a Service DNS URL is sufficient, adding `DiscoveryClient` may not bring benefits worth the added API permissions, caching, and configuration. Consider discovery when the application genuinely needs to:

- Retrieve a list of instances from Kubernetes resources.
- Filter services by namespace, labels, or supported metadata.
- Let the client pick instances rather than sending all requests through a Service name.
- Integrate with Spring Cloud LoadBalancer according to the chosen model.

`DiscoveryClient` supplies discovery data, while LoadBalancer chooses targets. Neither removes the need to verify Service, selector, ports, and readiness.

## 11. RBAC When Using the Kubernetes API for Discovery

Calling Service DNS usually does not require the application to read Services via the Kubernetes API. By contrast, `DiscoveryClient` integrated with the API requires an identity and appropriate permissions. An example `Role` to read Services and EndpointSlices in namespace `shop`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Actual resources and verbs must match the discovery mode, integration version, and how the client fetches data. Do not grant broader permissions just to hide a `Forbidden` error. If the application only calls `inventory-service` via DNS, this discovery `Role` may not be needed at all.

When seeing a `Forbidden` error, distinguish clearly:

```text
DNS Resolver → resolves names
Kubernetes API → returns discovery/config data
RBAC → decides what the API client may read
```

DNS succeeding does not prove the `ServiceAccount` has permission to read Services. An API denial also does not mean the DNS name does not exist.

## 12. Diagnostic Workflow from the Client Pod

Inspect from the same namespace, the same Pod, or a debug Pod with network context equivalent to the source application. A general workflow:

### Step 1: Check Name and Namespace

Confirm the URL uses the right Service name and namespace. If the client is in `store` while the Service is in `shop`, test the namespace-qualified name:

```text
inventory-service.shop
```

### Step 2: Check DNS Resolution

Use tools available in the image or an appropriate debug Pod to check the resolver. Results should show whether the name resolves to address information. Do not infer from a laptop if internal DNS exists only inside the cluster.

### Step 3: Check Service and Selector

Compare `metadata.name`, `metadata.namespace`, and `spec.selector` against Pod labels. A mismatched selector creates a Service with no backends even while DNS resolves the name.

### Step 4: Check Ports

Compare client `port`, Service `port`, Service `targetPort`, application port, and probes. If using named ports, verify the name appears accurately on the Pod.

### Step 5: Check Readiness and Endpoints

A `Running` Pod is not necessarily `Ready`. Check readiness status and the endpoint set usable by the Service.

### Step 6: Check Network and Application

If DNS, endpoints, and ports are all right yet connections still fail, check timeouts, network policies, listener interfaces, TLS, HTTP paths, and application logs. HTTP 404 differs from TCP connection refused; timeout differs from host resolution failure.

## 13. Symptom Matrix

| Symptom | Common cause | How to distinguish |
|---|---|---|
| `could not resolve host` | Wrong name, wrong namespace, cluster DNS issue | Test the full name from the source Pod |
| DNS resolves yet times out | No route, network policy, unresponsive backend | Check endpoints, policies, and listener |
| `connection refused` | Address reachable, no process listening on target port | Compare `targetPort` against Spring port |
| HTTP 404 | Reached the app, wrong path | Call the right health/API path and check server logs |
| Service has no backends | Wrong selector or Pod not ready | Compare labels, readiness, and endpoints |
| Works in one namespace but fails in another | Out-of-scope short name | Use `service.namespace` |
| Discovery gets `Forbidden` | `ServiceAccount` lacks API permissions | Check `RoleBinding` and required resources |
| Client calls wrong port | Confused `containerPort` with Service `port` | Redraw client → Service → Pod mapping |

This classification helps fix the right layer. Do not alter DNS when the error is `targetPort`; do not expand RBAC when the app only uses DNS; do not raise timeouts when a selector matches zero backends.

## 14. Practical Exercise Path with Spring Cloud Kubernetes

A minimal path can proceed step by step:

1. Deploy `inventory-service` with application port `8081` and a readiness endpoint.
2. Create Service `inventory-service` with `port: 8080`, `targetPort: 8081`.
3. Deploy `catalog-service` and call `http://inventory-service:8080` in the same namespace.
4. Move `catalog-service` to another namespace and update the URL to `http://inventory-service.shop:8080`.
5. Intentionally break the selector to observe the difference between successful DNS and zero backends.
6. Intentionally change `targetPort` to distinguish `connection refused` from resolution errors.
7. Only then try `DiscoveryClient`, grant minimal RBAC, and compare discovery data with Service DNS.
8. Add Spring Cloud LoadBalancer when requirements call for client-side instance selection.

At each step, record:

```text
DNS name → Service address/type → Service port → Pod port → readiness state → HTTP result
```

This record creates a map that helps reviewers inspect manifests and logs without guessing which address the application is calling.

## 15. Core Principles to Remember

- Use Service names as stable addresses instead of Pod IPs.
- Treat namespace as part of the name when client and Service are in different namespaces.
- Clients call the Service `port`; the Service forwards to `targetPort` on the Pod.
- `containerPort` describes the container's port and does not create a Service by itself.
- DNS resolving a name does not guarantee the selector has ready backends.
- Readiness, listening port, selector, and network policies are separate inspection layers.
- `ClusterIP` fits standard internal communication; headless changes the addressing model and requires clients to handle multiple backends.
- Only add `DiscoveryClient` and Spring Cloud LoadBalancer when the problem requires instance lists or application-side target selection.
- Kubernetes API RBAC is not a prerequisite for regular Service DNS calls.

Once you map `DNS name → Service port → targetPort → Pod → application` clearly, Spring Cloud Kubernetes features become easier to choose. Applications can start with stable DNS and Services, then add discovery, load balancing, or watchers when concrete operational requirements arise. Every new component should come with a clear need, scoped permissions, and a clear verification method.
