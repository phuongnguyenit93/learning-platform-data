# Mapping a Kubernetes Service to an Application Service

A Kubernetes Service and a "service" in a Spring application are related, but they are not the same object. A Kubernetes Service is a resource that provides a network name, selector, ports, and a set of backends. An application service is a capability that code calls, typically identified by a service ID, URL, or specific client.

This lesson belongs to the **Service Discovery** chapter of the **Spring Cloud Kubernetes** module (`SPRING_CLOUD_KUBERNETES`). The module covers integrating Spring applications with Kubernetes via `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; this lesson focuses on connecting Kubernetes Service names, namespaces, ports, and instances with the service identifier Spring uses to call downstream services.

The goal is to understand the mapping path:

```text
Kubernetes Service
  → Service metadata + namespace + port
  → DiscoveryClient / DNS
  → ServiceInstance or base URL
  → HTTP client / LoadBalancer
  → application service call
```

When mapped correctly, `catalog-service` can call `inventory-service` reliably even as backend Pods change. When mapped incorrectly, the application may resolve the name yet call the wrong port, wrong namespace, wrong scheme, or pick an unready instance.

## 1. A Kubernetes Service is a network contract

An illustrative Service:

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

This Service describes:

- the logical name is `inventory-service`;
- the namespace is `shop`;
- the selector matches Pods with label `app.kubernetes.io/name: inventory`;
- clients call Service port `8080`;
- backend Pods receive traffic at `targetPort: 8081`;
- the Service is internal-only with type `ClusterIP`.

A Kubernetes Service does not know which Java controller will handle the request. It simply forwards traffic to matching backends. The Spring side needs to know the logical service name, scheme, port, path, timeouts, and how instances are chosen.

## 2. Two primary mapping models

### Model A: calling the Service's DNS

The application uses the Service name as the hostname:

```text
http://inventory-service:8080
```

If `catalog-service` and `inventory-service` are in the same `shop` namespace, the short name is usually sufficient. If they are in different namespaces:

```text
http://inventory-service.shop:8080
```

In this model, the Kubernetes Service handles forwarding to backends. The application does not need to read Services/Endpoints via the Kubernetes API just to know the address.

### Model B: DiscoveryClient produces ServiceInstances

The application reads Services and endpoint data through Spring Cloud Kubernetes `DiscoveryClient`, then passes `ServiceInstance` objects to an HTTP client or Spring Cloud LoadBalancer:

```text
service ID inventory-service
  → DiscoveryClient
  → ServiceInstance(host, port, scheme, metadata)
  → LoadBalancer selects instance
  → HTTP client calls target
```

This model gives the application instance data and client-side selection logic, but brings along RBAC, caching, watch/list, and endpoint state handling.

| Need | Suitable starting model |
|---|---|
| Calling an internal Service by a stable name | Kubernetes DNS |
| Needing an instance list | DiscoveryClient |
| Needing client-side instance selection | DiscoveryClient + LoadBalancer |
| Complex routing outside application code | Gateway/mesh or appropriate routing infrastructure |

Do not enable DiscoveryClient simply because the application runs on Kubernetes. Start from the actual mapping requirement.

## 3. Service name and service ID

In DiscoveryClient, the service ID is typically used to look up a logical service. The service ID needs a consistent convention:

```text
inventory-service
```

This name should match the Kubernetes Service's `metadata.name` if there is no separate mapping layer. Avoid setting the service ID to the Deployment name when the Service has a different name, unless an adapter explicitly defines the translation rule.

If multiple namespaces contain a Service named `inventory-service`, a service ID with only the name may not suffice:

```text
inventory-service@shop
inventory-service@test
```

You can address this by pinning DiscoveryClient to a single namespace, embedding the namespace in the service ID, or filtering metadata before LoadBalancer receives the list. The key is to avoid mixing two identically named Services into the same pool without rules.

## 4. From Service to ServiceInstance

A `ServiceInstance` typically needs a minimal representation:

```text
serviceId = inventory-service
host      = Service address or backend address
port      = port the client is allowed to call
secure    = whether the scheme uses TLS
metadata  = namespace, port name, labels, or supporting information
```

The exact address and port depend on the discovery mode. Do not assume `host` is always a Pod IP. One implementation may return the Service address, while another implementation or mode may return backend endpoints.

The application should convert discovery data into an internal DTO when needed:

```java
record ApplicationTarget(
        String serviceId,
        String namespace,
        String host,
        int port,
        boolean secure) {
}
```

When creating a target, verify that `port` is the port the client is allowed to call. If the Service defines `port: 8080` and `targetPort: 8081`, DNS/Service clients normally call `8080`, not `8081` directly—unless the discovery mode intentionally returns Pod endpoints and that contract is explicitly designed.

## 5. Mapping port and scheme

A wrong port is a common mapping mistake:

```text
Spring Boot inventory: server.port=8081
Service targetPort:    8081
Service port:          8080
Client URL:            inventory-service:8080
```

Checklist to cross-reference during review:

| Layer | Value |
|---|---|
| Spring Boot process | Actual bind port, e.g., `8081` |
| Pod/container | `containerPort`, documented port name |
| Service | `port`, e.g., `8080` |
| Service | `targetPort`, e.g., `8081` |
| ServiceInstance/client | Port the client actually calls |
| Probe | Health check port/path |

If a Service has a port named `http`, an adapter can use metadata to pick the right port when the Service exposes multiple ports. Do not pick the first port in the list solely based on manifest order.

The scheme is also part of the mapping:

```text
http://inventory-service:8080
https://inventory-service:8443
```

`port: 8443` does not by itself prove the Service uses TLS. The client needs the scheme from configuration, metadata, or the application contract. Calling HTTPS against an HTTP endpoint causes handshake failures; calling HTTP against an HTTPS endpoint causes protocol or security errors.

## 6. Selector and backend set

A Service only maps to Pods whose labels match its selector:

```yaml
spec:
  selector:
    app.kubernetes.io/name: inventory
```

The Pod template must have the corresponding label:

```yaml
spec:
  template:
    metadata:
      labels:
        app.kubernetes.io/name: inventory
```

Having the right Service name and resolvable DNS is not enough. If the selector is wrong, the Service may have no ready endpoints. If endpoints exist but port mapping is wrong, the client still fails at the connection layer.

```mermaid
flowchart LR
    A[service ID inventory-service] --> B[Service name/namespace]
    B --> C[selector labels]
    C --> D[ready backend set]
    D --> E[port/scheme]
    E --> F[ServiceInstance or DNS]
    F --> G[HTTP client]
```

DiscoveryClient may cache the instance set. When labels, readiness, or endpoints change, client results may update after a delay. Timeouts and retries must handle the transition window.

## 7. Readiness and callable instances

A `Running` Pod does not mean the Pod is ready to serve. A readiness probe can exclude a Pod from the normal backend set:

```yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8081
  periodSeconds: 10
```

A discovery implementation may return endpoints in its own way, and how closely it reflects readiness depends on the data it reads. The application should not assume every client removes unready Pods instantaneously.

When endpoints change:

```text
readiness changes
  → Kubernetes updates backend
  → discovery/cache updates
  → LoadBalancer chooses new list
```

During the delay window, a client may try an old instance. Timeouts, bounded retries, and connection error handling are needed. Retries do not replace readiness or fix selectors.

## 8. Namespace in mapping

The `inventory-service` Service in `shop` and `test` are two different targets:

```text
inventory-service.shop
inventory-service.test
```

If DiscoveryClient is scoped to a single namespace, the service ID `inventory-service` may suffice. If scoped across multiple namespaces, the namespace must be included in the filter, metadata, or service ID.

An incorrect discovery cache:

```java
Map<String, List<ServiceInstance>> cache;
// cache key only uses "inventory-service"
```

A correct cache for multiple namespaces:

```java
Map<String, List<ServiceInstance>> cache;
// key has the form "shop/inventory-service"
```

Logs must also record the namespace:

```text
serviceId=inventory-service namespace=shop port=8080
```

Do not put Secrets or tokens into metadata. Namespace is routing/scope information, not a credential.

## 9. Mapping via DNS in a Spring application

When calling via DNS, keep the base URL in configuration external to the image:

```yaml
inventory:
  base-url: http://inventory-service.shop:8080
  connect-timeout: 500ms
  response-timeout: 2s
```

The business controller/service uses a client configured with the base URL:

```java
@Service
class InventoryGateway {
    private final RestClient restClient;

    InventoryGateway(RestClient.Builder builder,
                     InventoryProperties properties) {
        this.restClient = builder
                .baseUrl(properties.baseUrl())
                .build();
    }

    Inventory find(String productId) {
        return restClient.get()
                .uri("/inventory/{id}", productId)
                .retrieve()
                .body(Inventory.class);
    }
}
```

The class name illustrates the MVC model; the concrete client could be `WebClient` or another client. The base URL must include the proper namespace and Service port. Timeouts, retries, and paths are part of the operational mapping.

## 10. Mapping via DiscoveryClient

When using DiscoveryClient, the application usually calls by service ID instead of hard-coding a host:

```text
serviceId = inventory-service
  → discovery.getInstances(serviceId)
  → LoadBalancer selects instance
  → HTTP client builds URI
```

For reactive applications, the pipeline may be expressed with `Mono`/`Flux`; for MVC, the client may receive a synchronous list. Regardless of runtime, identify:

- where the service ID comes from;
- which namespaces DiscoveryClient scopes;
- whether the returned host/port belongs to the Service or Pod;
- where scheme and path are added;
- who chooses the instance;
- whether the cache updates via events or polling.

Do not let every controller call DiscoveryClient and assemble URIs on its own. Keep a single gateway/adapter to enforce mapping rules.

## 11. Where does Spring Cloud LoadBalancer fit?

LoadBalancer typically sits after discovery and before the HTTP client:

```text
logical service ID
  → DiscoveryClient
  → ServiceInstance list
  → Spring Cloud LoadBalancer
  → chosen instance
  → HTTP request
```

LoadBalancer does not automatically fix wrong metadata. If the list contains port `0`, a wrong scheme, or an unreachable host, round-robin selection will still pick a broken target.

When there are multiple instances, examine:

| Question | Significance |
|---|---|
| Is the instance ready? | Avoids picking an unready backend |
| Is the port the client port? | Avoids confusing it with `targetPort` |
| Is the host reachable from the source Pod? | Network policy/routing |
| Is the scheme right? | HTTP/TLS handshake |
| Is the cache stale? | Endpoints recently changed |

If you only need Kubernetes Service routing, calling DNS can reduce the number of layers and permissions required. If client-side selection is needed, clarify the reason and test caching and failure cases.

## 12. Metadata and port names

A Service can expose multiple ports:

```yaml
ports:
  - name: http
    port: 8080
    targetPort: 8081
  - name: management
    port: 9090
    targetPort: 9091
```

Business applications should call the `http` port, not `management` simply because a port happens to be listed first. If discovery returns port-name metadata, the adapter should filter by the required port name:

```text
serviceId=inventory-service
requiredPortName=http
→ port=8080
```

Label/annotation metadata can help classify targets, but arbitrary annotations should not be treated as a standard contract without conventions and validation. When metadata is missing or conflicting, fail fast or filter out the instance by policy instead of guessing.

## 13. Cross-namespace and service IDs

If `catalog-service` in `shop` calls `inventory-service` in `shared`, there are two approaches:

```text
DNS: http://inventory-service.shared:8080
Discovery: scope=shared, serviceId=inventory-service
```

Both require appropriate permissions and network access. With DiscoveryClient, `catalog-app`'s Role must allow reading resources in `shared`; a Role only in `shop` is not enough.

Do not accept a namespace from user requests and use it to select an arbitrary Service. The target namespace should come from trusted configuration or a whitelisted mapping:

```yaml
downstreams:
  inventory:
    namespace: shared
    service: inventory-service
```

## 14. RBAC for discovery

An illustrative Role for discovery in namespace `shop`:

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

Actual resources and verbs depend on the implementation and version. If the application only calls a Service via DNS, do not grant API discovery permissions simply because the Service exists. If Configuration Watcher and DiscoveryClient share the same identity, review the combined permissions of both features and consider separating ServiceAccounts.

## 15. Diagnosing mapping errors

When `catalog-service` cannot reach inventory, inspect layer by layer:

### Layer 1: logical mapping

Is the service ID or base URL accurately `inventory-service`? Is there a typo or a Deployment name used instead of the Service name?

### Layer 2: namespace

Which namespaces are the client and Service in? Does a short name point to the right namespace? Does an out-of-cluster context point to the right cluster?

### Layer 3: Service selector

Does the selector match Pod labels? Does the Service have ready endpoints?

### Layer 4: port/scheme

Is the client calling the Service `port` or mistakenly calling `targetPort`? Do HTTP/HTTPS match? Is the path correct?

### Layer 5: discovery/RBAC

Is DiscoveryClient reading the right resource/API group? Does the ServiceAccount have `list/watch` if the implementation requires it?

### Layer 6: runtime network

Does the source Pod have a route to the host/port? Is a NetworkPolicy blocking traffic? Is the TLS certificate valid for the target?

## 16. Failure matrix

| Symptom | Mapping stage to inspect |
|---|---|
| DNS fails to resolve | Service name, namespace, cluster DNS |
| DNS resolves but times out | Endpoints, network policy, backend, readiness |
| Connection refused | `targetPort`, server port, listener interface |
| HTTP 404 | Application path or API contract |
| Empty discovery | Service ID, namespace filter, RBAC, endpoint resource |
| Discovery has instances but calls fail/misroute | Host/port/scheme metadata |
| `Forbidden` when listing Services | Role/RoleBinding/API group/namespace |
| Calls `test` instead of `shop` | Base URL, context, or cache key missing namespace |
| One replica uses a different target | Cache/discovery update and rollout timing |

Do not adjust RBAC when the bug is `targetPort`. Do not increase retries when the Service selector matches no backends. Do not change the service ID when the client is simply calling the wrong namespace.

## 17. Testing mappings with non-sensitive resources

An integration test can set up:

```text
namespace shop
  Service inventory-service → shop backend
namespace test
  Service inventory-service → test backend
```

The client must prove:

- `inventory-service.shop` reaches the shop backend;
- `inventory-service.test` reaches the test backend;
- a `shop`-scoped service ID does not receive `test` instances;
- a Role reading only `shop` cannot read `test`;
- readiness changes in the `shop` backend do not cause the application to mistakenly call `test`.

Test output should log the service ID, namespace, chosen host/port, and non-sensitive response markers. Do not assert on fixed Pod IPs since Pods can change.

## 18. A clean mapping adapter

Mapping rules should be consolidated into a single class:

```java
final class InventoryServiceRef {
    private final String serviceId;
    private final String namespace;
    private final String portName;

    InventoryServiceRef(String serviceId, String namespace, String portName) {
        this.serviceId = requireText(serviceId);
        this.namespace = requireText(namespace);
        this.portName = requireText(portName);
    }

    // The adapter uses these three values to call DNS or DiscoveryClient.
}
```

At the adapter layer, validate:

```text
service ID is non-empty
namespace belongs to allowlist/trusted configuration
port name or numeric port is valid
scheme matches policy
instance has valid host/port
```

Controllers should not assemble `http://` + service name + port themselves. Scattered string concatenation leads different endpoints to apply inconsistent rules and makes auditing difficult.

## 19. Choosing DNS or DiscoveryClient

| Question | If yes | Direction |
|---|---|---|
| Only need to call a stable Service? | Yes | Service DNS |
| Need to read the instance list? | Yes | DiscoveryClient |
| Need the client to select instances? | Yes | Discovery + LoadBalancer |
| Need namespace/metadata-based routing? | Yes | Discovery with explicit scope/filter |
| Want to reduce RBAC and API connections? | Yes | Prefer DNS if it meets requirements |
| Already have a gateway/mesh handling routing? | Yes | Evaluate using infrastructure rather than client-side |

DNS does not provide the application with an instance list the way DiscoveryClient does, but in return it offers a simpler model. Discovery does not create value on its own if the application has no need for instance-level data or metadata.

## 20. Production checklist

- [ ] Service name and service ID have a clear mapping.
- [ ] Namespace is included in the mapping when needed.
- [ ] Client calls the correct `port`, not `targetPort` by mistake.
- [ ] HTTP/HTTPS scheme and port name are explicitly defined.
- [ ] Selector matches Pod labels.
- [ ] Readiness and endpoint caching are accounted for.
- [ ] Discovery scope does not accidentally cover unintended namespaces.
- [ ] RBAC specifies the exact resources, API groups, and verbs.
- [ ] Cache keys, logs, and events preserve namespace when name collisions are possible.
- [ ] Timeouts, retries, and connection pools are bounded.
- [ ] User requests cannot choose arbitrary namespaces.
- [ ] Tested with two namespaces using the same Service name.
- [ ] Diagnostic logs do not contain Secrets or tokens.

## 21. Conclusion

Mapping a Kubernetes Service to an application service is a process that connects multiple layers: Service metadata and namespace, selector and ready backends, port/scheme, DNS or DiscoveryClient, and then the HTTP client/LoadBalancer. Having the right Service name is only the starting point.

A Spring application should maintain a clear mapping rule, treat namespace as part of the identity when needed, use DNS when only a stable address is required, and add DiscoveryClient only when instance lists or metadata are needed. When using discovery, verify RBAC, caching, readiness, and the actual port returned by `ServiceInstance`.

A clean mapping lets Pods be replaced, Deployments scaled, and multiple namespaces deployed without callers knowing backend IPs. An ambiguous mapping may still boot cleanly while calling the wrong environment. Verify with the actual service ID, namespace, host, port, scheme, and responses in the application's real runtime.
