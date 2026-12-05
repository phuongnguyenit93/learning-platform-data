# When Kubernetes Service and DNS Are All You Need

## 1. Starting from the Need to Call a Service

A Spring application running in Kubernetes does not necessarily have to install Spring Cloud Kubernetes to call another application in the same cluster. For a common need like `checkout` calling `orders`'s API, Kubernetes already provides two foundational capabilities:

- **Service** provides a stable access point to a group of Pods delivering the same service.
- **Internal DNS** allows the application to use a Service name instead of storing individual Pod IP addresses.

If the application only needs to send HTTP requests to a service with a stable name, without needing to know individual instances or select Pods itself, a URL like `http://orders:8080` is usually sufficient.

In the Spring Cloud Kubernetes module, you must distinguish this need from others: listing instances via `DiscoveryClient`, selecting instances with Spring Cloud LoadBalancer, reading ConfigMaps or Secrets through integrated mechanisms, or receiving configuration change notifications from Configuration Watcher. Each capability solves a distinct problem; deploying to Kubernetes is not enough reason to conclude the application needs all of them.

The goal of this lesson is to establish that boundary, practice a call path using Service and DNS, and identify situations where additional mechanisms are required.

## 2. What Do Service and DNS Do in the Call Path?

### 2.1. Stable Name, Changing Pods

Pods typically have short lifespans. When rolling out a new version, scaling replica counts, or replacing a failed Pod, Pod IP addresses can change. Writing those addresses directly into application configuration forces you to manage updating and removing stale addresses yourself.

A `ClusterIP` Service creates an access point with a stable name and virtual IP address for the lifetime of that Service object. For a Service with a `selector`, Kubernetes tracks matching Pods and represents endpoints via EndpointSlices. The cluster's data plane uses endpoint information to forward traffic to suitable backends.

When Pods change, the Service's name and ClusterIP can remain unchanged. If you delete and recreate a Service, you should not assume the old ClusterIP is preserved; the DNS name is a more convenient configuration point for applications.

```text
checkout application
    |
    | DNS lookup for orders
    v
Internal DNS returns ClusterIP of orders Service
    |
    | connect to ClusterIP:8080
    v
Cluster Service data plane
    |
    +----> Pod orders A:8080
    +----> Pod orders B:8080
    +----> Pod orders C:8080
```

This is a logical diagram. After name resolution completes, HTTP data does not pass through the DNS server. Data-plane implementation can vary across clusters; the application does not need to rely on a specific proxy mode.

### 2.2. DNS and Load Balancing Are Two Separate Roles

For a standard `ClusterIP` Service, the address record of the Service name returns the ClusterIP, not the list of individual Pod IPs. Distributing traffic to backends belongs to Kubernetes' Service data plane.

Therefore, you should not interpret this as DNS picking a new Pod for every HTTP request. DNS results can be cached, and a single HTTP connection can be reused across many requests.

### 2.3. Short Names and Namespace-Qualified Names

Suppose a Service is named `orders`, resides in the `shop` namespace, and exposes port `8080`:

| Client Location | Usable URL | Meaning |
| --- | --- | --- |
| Pod in namespace `shop` | `http://orders:8080` | Short name resolved relative to the client's namespace |
| Pod in another namespace | `http://orders.shop:8080` | Explicitly specifies the Service's namespace |
| Full name needed | `http://orders.shop.svc.<cluster-domain>:8080` | Explicitly specifies the full cluster DNS name |

`<cluster-domain>` is a placeholder and must be replaced with the cluster's actual domain. Many clusters use `cluster.local`, but this should not be treated as a constant across all environments.

These examples assume the Pod uses DNS settings compatible with Kubernetes, typically `dnsPolicy: ClusterFirst`, and networking allows the client to reach DNS and the target Service. A developer laptop or a process running outside the cluster generally cannot resolve or directly access these names.

## 3. When Are Service and DNS Enough?

You can choose this solution as a starting point when the following key conditions hold:

1. The target service is exposed via a Kubernetes Service and the client has network reachability to it.
2. The client only needs to know the service name, port, and API contract.
3. Replicas behind the Service are equivalent in their ability to handle requests under that contract.
4. The client does not need to list Pods, read per-instance metadata, or select targets using custom rules.
5. The Service's connection distribution meets the system's current requirements.

A typical example is internal HTTP APIs that do not store session state in the memory of a specific Pod. `checkout` sends order lookup requests to `orders`; whichever replica receives the request can process it from the same data source.

In this scenario, the application can use a standard Spring or Java HTTP client. The client takes the URL from configuration and calls `http://orders:8080`. There is no need to enable discovery or add `@LoadBalanced` just to make the name `orders` work.

The service name is part of an operational contract: the deployment side ensures the Service exists, the selector is right, and backends are ready; the application side ensures calling the right API, handling errors, and enforcing timeouts.

## 4. Hands-On Example: checkout Calling orders

### 4.1. Example Assumptions

The `shop` namespace already exists. The `orders` application listens for HTTP on port `8080`, has a `GET /orders/{id}` endpoint, and a `GET /ready` endpoint for its readiness probe. Illustrative images must be replaced with real images implementing these behaviors before applying manifests.

The example uses internal HTTP to clarify the call path. If an environment requires TLS or inter-service authentication, those capabilities must be configured separately; DNS and Service do not provide them automatically.

### 4.2. Deployment and Service for orders

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:1.0.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Relationships to read carefully:

- `Service.spec.selector.app: orders` matches `Deployment.spec.template.metadata.labels.app: orders`.
- `Service.spec.ports[].port: 8080` is the port the client calls.
- `targetPort: http` points to the container port named `http`, which here is `8080`.
- `containerPort` documents the container's port; it does not make the application listen on it and does not expose a Service by itself.
- `readinessProbe` checks whether the backend is ready to receive traffic. The `/ready` endpoint in the example is an application assumption, not a default endpoint every Spring application automatically has.

In a standard Service configuration, unready Pods are not selected as ready backends for normal traffic. Do not enable `publishNotReadyAddresses` for a normal API without clearly understanding the reason and consequences of that choice.

### 4.3. Passing the URL into checkout

In the Pod template of the `checkout` Deployment, you can declare:

```yaml
spec:
  template:
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.0.0
          env:
            - name: ORDERS_BASE_URL
              value: "http://orders:8080"
```

This is an excerpt of the `checkout` Deployment, not a standalone manifest. This Pod also resides in the `shop` namespace. If moving the client to another namespace, you can use `http://orders.shop:8080` or the full DNS name per cluster configuration.

Declaring the property in Spring configuration:

```yaml
orders:
  base-url: ${ORDERS_BASE_URL:http://localhost:8081}
```

This configuration uses the URL from the environment variable when running in the cluster and uses the local address during development. As a result, business code contains neither Pod IP addresses nor hardcoded namespace names.

### 4.4. Calling with a Standard HTTP Client

The following Java example assumes the Spring project supports `RestClient` and already provides a `RestClient.Builder` bean, as in a Spring Boot application with appropriate auto-configuration:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    RestClient ordersRestClient(
            RestClient.Builder builder,
            @Value("${orders.base-url}") String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

A class using the client:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class OrdersGateway {

    private final RestClient client;

    public OrdersGateway(
            @Qualifier("ordersRestClient") RestClient client) {
        this.client = client;
    }

    public String findOrder(String orderId) {
        return client.get()
                .uri("/orders/{id}", orderId)
                .retrieve()
                .body(String.class);
    }
}
```

Here, `@LoadBalanced` is not placed on the builder. `orders` is a hostname in the URL and is resolved by the DNS mechanism used by the Java process inside the Pod. It does not need to be treated as a service ID to query `DiscoveryClient`.

The example returns a string to stay focused on addressing mechanics. In real business usage, map to DTOs, handle status codes, and configure timeouts on the actual HTTP client the project uses. These snippets do not yet show timeouts, retries, or authentication configuration.

`RestClient` can be replaced with `WebClient` or another suitable HTTP client. Deciding to use Service and DNS does not lock the application into a single HTTP library.

## 5. Readiness, Connections, and Traffic Distribution

### 5.1. Readiness Helps Choose Backends; DNS Does Not Check API Health

The name `orders` can still resolve to a ClusterIP even when the Service currently has no ready backends. Successful resolution therefore does not mean the API is working.

Readiness should reflect the application's own ability to serve requests. An HTTP server that has opened its port but not finished loading data may not be ready yet. Conversely, a probe depending too deeply on every external service may cause the entire group of Pods to be removed simultaneously when one dependency has an issue.

Liveness has a different role: helping detect conditions requiring a container restart. Do not use liveness as an alternate name for readiness.

When readiness changes, updating endpoints and the data plane takes some delay. Existing connections must also be considered. Readiness must be combined with graceful shutdown, Pod termination grace periods, and HTTP client behavior; do not assume every in-flight request is protected just because a probe exists.

### 5.2. Multiple Replicas Do Not Guarantee Even Per-Request Splitting

With TCP, the Service data plane typically selects a backend when establishing a stream or connection. HTTP keep-alive can send many requests over the same connection. HTTP/2 and gRPC can even multiplex many application streams over a single long-lived TCP connection.

For example, a client maintaining only one connection to a Service with three replicas may send many consecutive requests to the same Pod; adding more replicas does not force an existing connection to move to a new Pod.

If skewed distribution is observed, inspect connection counts, connection pools, protocols, and connection lifetimes before concluding DNS or Service is broken. For high-load gRPC, a protocol-aware load balancer or gRPC client-side backend selection may be needed. Spring Cloud LoadBalancer for HTTP does not automatically solve every gRPC call path.

### 5.3. Service Does Not Replace Client-Side Error Handling

The application still needs appropriate policies:

- Limits on connection establishment time and response wait time.
- Overall deadline for a business operation.
- Meaningful error handling for callers, instead of waiting indefinitely.
- Bounded retries when the operation and error type permit.
- Observing latency, errors, and connection counts to detect operational issues.

For order creation operations, a request may have already been processed even if the client did not receive the response. Blind retries can create duplicate data; design idempotency or appropriate deduplication mechanisms before automatically retrying.

Service and DNS provide addressing and traffic forwarding. They do not determine for the application whether a business operation succeeded or can be safely retried.

## 6. Comparison with DiscoveryClient and Spring Cloud LoadBalancer

| Need | Standard Service and DNS | Capabilities to Consider Adding |
| --- | --- | --- |
| Call an internal API via stable name | Usually sufficient | HTTP client with timeouts and error handling |
| Pod IP changes or replica scaling | Service updates endpoint set | Readiness and proper deployment operations |
| Call Service in another namespace | Use namespace-qualified name if network allows | NetworkPolicy, namespace conventions |
| List individual instances with metadata | Not provided through a ClusterIP URL | `DiscoveryClient` or appropriate discovery mechanism |
| Select instances via client rules | Does not give client direct control via Service URL | Spring Cloud LoadBalancer with appropriate instance source |
| Route by HTTP header, user, or business weights | Transport-layer Service does not understand these rules | Gateway, mesh, proxy, or custom application logic |
| Watch configuration changes | DNS does not solve this | Configuration update mechanism and, when suitable, Configuration Watcher |

`DiscoveryClient` is useful when application code genuinely needs the service and instance model. It is not a prerequisite for Kubernetes DNS names to work.

Spring Cloud LoadBalancer is useful when the application needs to pick an instance from a list it receives. To evaluate effectiveness, you must know whether that list contains **Pod addresses** or only **Service addresses**. If the client chooses a Service address and Kubernetes then chooses a Pod behind it, client-side selection rules do not automatically control the final Pod.

Therefore, before adding a target-selection layer, pinpoint the exact decision that layer must make: which metadata to select instances by, which signals to exclude instances on, or which requirement the Service path does not meet. Without such a decision, a DNS URL is usually simpler to configure and operate.

## 7. Headless Service Is Not the Same as Standard ClusterIP

A Service declaring `clusterIP: None` is a headless Service. For a headless Service with a selector and corresponding backends, DNS can publish endpoint addresses directly instead of returning a shared ClusterIP. This is a different model from the example above.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-headless
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
```

A headless Service is useful when a system needs to discover or address individual members. However, it does not automatically turn every HTTP client into a per-request load balancer. Which address the client uses, how long it caches DNS, and how it keeps connections alive still depend on the client library and configuration.

If the need is simply calling an API backed by interchangeable replicas, `ClusterIP` is usually a better starting point. Choose headless when the system model needs to see endpoints directly and already has a way to handle that endpoint set.

## 8. RBAC and Networking: Calling a Service Does Not Mean Reading the Kubernetes API

With the standard path `checkout -> DNS -> orders Service`, the `checkout` application does not need to call the Kubernetes API to list Pods or Services. Therefore, there is no need to grant `list` or `watch` permissions on those resources just to send HTTP requests to `orders`.

Two permission layers must be separated:

| Layer | What It Controls | Example |
| --- | --- | --- |
| Kubernetes RBAC | Accessing resources via the Kubernetes API | Permission to read Service, EndpointSlice, or Secret |
| Call-path policy and security | Network traffic and permission to use application APIs | NetworkPolicy, TLS, application tokens |

A Pod may not be permitted to list Services via the Kubernetes API yet still be able to call a Service if networking and the target API allow it. Conversely, permission to read a Service does not guarantee network connectivity to the backend will succeed.

If using NetworkPolicies enforced by the cluster's networking solution, required traffic must be permitted, including DNS lookups and connections to target workloads. Defining exact rules must be based on namespaces, Pod labels, and how the cluster deploys DNS.

When enabling a Kubernetes API-based discovery or watcher mechanism, identify the exact resources, namespaces, and verbs that mechanism requires. Do not grant cluster admin permissions just to fix an undiagnosed HTTP call error.

## 9. ConfigMap, Secret, and Configuration Watcher Are Separate Decisions

Using only Service and DNS for the call path does not prevent an application from using ConfigMaps or Secrets. Kubernetes can inject configuration data into Pods via environment variables or volumes without application code calling the Kubernetes API directly.

However, three milestones must be distinguished:

1. The ConfigMap or Secret object is modified in Kubernetes.
2. The new data reaches the runtime environment via the chosen mechanism.
3. The application rereads the data and applies the new behavior.

These three milestones do not happen simultaneously on their own. Environment variables of a running process do not automatically change when a ConfigMap changes. Mounted files may be updated by Kubernetes' mechanism, yet the application still needs a way to reread them; mounting via `subPath` also lacks the automatic update behavior of normal ConfigMap volumes.

Configuration Watcher serves the problem of detecting and notifying configuration changes in a properly set-up architecture. It is not a required component for calling `http://orders:8080`, and merely having a watcher is not enough to conclude every bean or setting in the application reloads.

The selection question should be: does the application need configuration to change at runtime, or does a controlled redeployment suffice? This decision is independent of whether listing instances is needed.

## 10. Verifying the Call Path Layer by Layer

The commands below are examples for learners to practice in an environment with appropriate permissions. They are not outputs executed for this lesson. Replace `<checkout-pod>` with the actual Pod name; the shell inside the container must have the tools used.

### 10.1. Check the Right Objects and Endpoints

```bash
kubectl -n shop get service orders
kubectl -n shop get pods -l app=orders -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders
```

Read the results by relationship:

- Does the Service have the expected name, port, and selector?
- Do Pod labels match the selector?
- Are Pods ready?
- Does the EndpointSlice have matching addresses, ports, and readiness status?

If more detail is needed for diagnosis:

```bash
kubectl -n shop describe service orders
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml
```

These `kubectl` commands are actions by an operator with permission to read resources. Those permissions are not extra RBAC requirements for the HTTP client inside the application.

### 10.2. Check DNS from the Client's Location

If the container has `nslookup`:

```bash
kubectl -n shop exec <checkout-pod> -- nslookup orders
```

Testing from the client's own environment helps catch wrong namespaces or DNS settings. Do not use a lookup result from a laptop to conclude DNS inside the Pod is broken.

If a minimal application image lacks diagnostic tools, use debugging tools aligned with cluster policy. There is no need to add those tools to production images just to complete exercises.

### 10.3. Check HTTP from the Client

If the container has `curl`:

```bash
kubectl -n shop exec <checkout-pod> -- \
  curl --connect-timeout 2 --max-time 5 \
  http://orders:8080/orders/123
```

The example assumes the API permits this request in the lab environment and order `123` exists if a successful response is expected. An HTTP `404` because the order does not exist means something completely different from a name-resolution failure.

| Symptom | First Direction to Check |
| --- | --- |
| Cannot resolve name | Service name, namespace, Pod DNS, DNS access path |
| DNS works but connection times out | NetworkPolicy, network path, endpoints, and backend status |
| Connection refused | Service/targetPort port mapping, whether app is listening, actual backend |
| Returns HTTP `404` | API path, request payload, whether the right app received the request |
| Returns HTTP `401` or `403` | Authentication and authorization mechanism of the API or proxy |
| Uneven request distribution across Pods | Connection pools, keep-alive, HTTP/2, number of clients and connections |

This table suggests starting points; it does not assert every symptom has only one cause. In particular, the same endpoint failure can manifest differently depending on the cluster's data plane.

## 11. Common Misconceptions

### "Running Spring in Kubernetes requires DiscoveryClient"

No. If the application only needs a Service's URL, internal DNS already provides addressing. Only add discovery when you need service- or instance-related capabilities that this call path does not meet.

### "Resolving DNS means the Service is healthy"

No. A `ClusterIP` Service's DNS and backend serving capability are two different layers. You must inspect readiness, endpoints, and HTTP responses.

### "Three replicas will receive exactly one-third of requests"

There is no such guarantee. Long-lived connections, small client counts, and protocol characteristics can all produce skewed distributions. Measure real behavior under the actual workload.

### "Without Spring Cloud Kubernetes, you cannot use ConfigMap or Secret"

No. Kubernetes has mechanisms to deliver data into Pods. How the application reads, updates, and applies configuration is the part that requires additional design.

### "A Service is a security boundary or public URL"

A `ClusterIP` Service primarily serves internal access per the cluster's network design. It does not automatically create a public Internet address and does not authenticate callers. Exposing services externally is a separate problem that may require Ingress, Gateway, or an appropriate Service type.

## 12. Self-Verification Exercise

In the example's practice environment, perform the following in order:

1. Have `checkout` call `orders` using `http://orders:8080` in the `shop` namespace.
2. Change `orders` replicas from three to four; keep the client-side URL unchanged.
3. Replace an `orders` Pod and observe endpoint addresses changing while the Service name stays the same.
4. Make one Pod unready and observe readiness in the EndpointSlice along with call-path behavior. Do not infer that all existing connections switch targets immediately.
5. Move the client to another namespace, update the URL to the namespace-qualified name, and recheck network policies.
6. Compare DNS errors, connection errors, and HTTP error responses; identify which layer each belongs to.

The result should explain why the client does not need to update Pod IP lists, while still needing timeouts and error handling despite having a Service.

## 13. Making Decisions for a Spring Application

You can use the following sequence of questions when designing the call path:

1. **Only need a stable address for an API?** Start with a `ClusterIP` Service, DNS, and a standard HTTP client.
2. **Does the application need to know individual instances?** Identify specific metadata and operations, then evaluate suitable discovery.
3. **Does the application need to select instances directly?** Examine instance sources, protocols, and selection policies before adding client-side load balancing.
4. **Need routing at the HTTP or gRPC layer?** Evaluate protocol-aware components and their corresponding operational requirements.
5. **Need to update configuration while the application is running?** Design separate update paths for ConfigMaps, Secrets, and reloading; consider a watcher if needed.

For most simple internal API calls, Service and DNS already solve finding a stable access point as Pods change. Spring Cloud Kubernetes' value emerges when there is a concrete integration need beyond that call path. Choosing features by need helps keep application code, RBAC permissions, and operational components at a level that can be explained and verified.