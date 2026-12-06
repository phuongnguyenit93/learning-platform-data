# Distinguishing Transport-Layer Routing and HTTP Routing

When multiple workloads run together in a cluster, clients need a reliable way to send traffic to the right application. A Kubernetes Service provides a stable access point and distributes connections to matching Pods. For HTTP, Ingress or the Gateway API can inspect information inside a request to choose the destination service by hostname, path, headers, or application rules.

These two approaches are commonly described by two network layers:

- **Transport layer (Layer 4, L4):** routes based on IP addresses, ports, and protocols such as TCP or UDP. This mechanism does not need to understand HTTP content.
- **Application layer (Layer 7, L7):** routes based on application-protocol information, such as HTTP hostname, path, method, or headers. An L7 proxy can terminate TLS, inspect requests, and select backends according to rules.

Distinguishing these two layers helps you choose the right component, understand where TLS is handled, and diagnose failures. A Service can deliver a TCP connection to the right Pod, but it cannot choose a backend based on `/api` versus `/images`. To apply rules per HTTP request, an L7 component such as an Ingress controller or Gateway data plane is required.

## 1. Where Do L4 and L7 Routing Differ?

| Criterion | L4 Routing | L7/HTTP Routing |
| --- | --- | --- |
| Decision data | Source/destination IP, source/destination port, TCP or UDP | HTTP host, path, method, headers, query, and other request attributes |
| Understands HTTP content | Not required | Yes |
| Example | Send TCP port `5432` to a database; distribute TCP port `443` across backends | `api.example.com/v1` to an API; `shop.example.com/images` to an image service |
| Common Kubernetes components | Service `ClusterIP`, `NodePort`, `LoadBalancer` | Ingress controller and Ingress; Gateway controller and Gateway API routes |
| TLS | Can forward TCP/TLS without decrypting payload | Can terminate TLS to read HTTP, or use passthrough mode if supported by implementation |
| Decision scope | Usually selects a backend per connection or transport flow | Can select a backend per HTTP request, depending on proxy and connection protocol |
| Suitable for | General TCP/UDP, databases, DNS, game servers, non-HTTP services | Websites, REST APIs, web apps, domain- and path-based routing |

L4 and L7 are not two names for the same operation. L4 chooses destinations from transport information. L7 needs to understand the application protocol and typically runs on a proxy or gateway capable of parsing requests.

## 2. L4 Routing with Kubernetes Services

### 2.1. Services Provide a Stable Access Point

Pods can be replaced, recreated, or scheduled onto different nodes. A Pod's IP address should therefore not be treated as a fixed address for clients to store long-term. A Service provides a stable address or name and represents a set of backends identified by a selector or appropriately managed EndpointSlices.

For a standard Service with a selector, a Kubernetes controller finds Pods with matching labels and updates EndpointSlices. An EndpointSlice holds endpoint addresses along with port info and status conditions. A data plane component on nodes, such as kube-proxy or an equivalent networking implementation, uses Service and endpoint data to forward traffic.

Services typically operate at L4: a client connects to the Service's IP and port; the data plane selects an eligible endpoint and forwards the connection. For TCP, the backend is usually chosen when establishing the connection. Subsequent packets of that same connection continue to that backend; the Service does not inspect individual HTTP paths inside the TCP stream.

### 2.2. port, targetPort, and protocol

A Service can map the port accessed by clients to the port the application listens on inside the Pod:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

In this example:

- `port: 80` is the Service port used by clients inside the cluster.
- `targetPort: 8080` is the target port on the Pod.
- `protocol: TCP` specifies the transport protocol.
- `selector` selects Pods labeled `app: catalog`.

The Service does not know whether a request is `/products`, `/cart`, or `/admin`. Every HTTP request sent over that connection goes to the backend chosen at L4. The application or an L7 proxy behind it handles the HTTP content.

### 2.3. Common Service Types

| Service Type | Access point | Common purpose |
| --- | --- | --- |
| `ClusterIP` | Virtual IP inside the cluster | Internal communication between workloads |
| `NodePort` | Port opened on cluster nodes | Allows access via node addresses and an allocated port |
| `LoadBalancer` | External load balancer address/mechanism provisioned by environment | Exposes a service outside the cluster via an integrated load balancer |
| Headless Service (`clusterIP: None`) | DNS returns endpoint addresses instead of a single virtual ClusterIP | Direct Pod discovery, often used with StatefulSets or client-side endpoint selection |

`LoadBalancer` Services are typically provisioned through cloud integrations or platform implementations. Many environments create an L4 load balancer for TCP/UDP; some platforms offer dedicated L7 integrations or products. Identify the actual load balancer type rather than inferring it solely from the `LoadBalancer` name.

### 2.4. EndpointSlice and Readiness

EndpointSlices represent the endpoints currently belonging to a Service. When a new Pod is created or Pod readiness changes, the controller can update endpoint status. Unready endpoints are normally excluded from serving regular traffic through a Service.

This allows a Service to adapt to the Pod lifecycle. When an old Pod stops being ready and a new Pod becomes ready, the endpoint set is updated; clients continue using the stable Service name or address. This is a backend update within the endpoint set, not the Service moving Pods between nodes.

Inspection commands:

```bash
kubectl get service catalog -n <namespace>
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n <namespace>
kubectl get pods -n <namespace> -l app=catalog -o wide
```

If a Service has no endpoints, check the selector, namespace, Pod labels, and readiness before investigating the network layer.

## 3. HTTP Routing at L7

### 3.1. L7 Proxies Read Requests

An HTTP request carries multiple attributes that can determine the backend:

- Hostname, e.g., `api.example.com`.
- Path, e.g., `/v1/orders`.
- Method, e.g., `GET`, `POST`, or `DELETE`.
- Headers, e.g., `X-Tenant: north` or `Content-Type`.
- Query string, e.g., `?version=2`.

An L7 proxy receives the request, applies rules, and forwards it to a backend. For instance, the same IP address and port `443` can serve multiple distinct websites by hostname; the same hostname can send `/api` to an API service and `/static` to a static content service.

### 3.2. Ingress and Ingress Controllers

Ingress is a Kubernetes resource describing HTTP/HTTPS routing rules from outside into Services in the cluster. An Ingress resource is only declarative configuration; a running Ingress controller is needed to read the configuration and perform proxying. Creating an Ingress without a matching controller does not automatically create a data plane capable of receiving traffic.

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-routes
spec:
  ingressClassName: nginx
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: shop-api
                port:
                  number: 8080
          - path: /assets
            pathType: Prefix
            backend:
              service:
                name: shop-assets
                port:
                  number: 80
```

The Ingress controller receives requests for `shop.example.com`, matches the path, and forwards to the corresponding Service. Path rules, rewrite support, headers, and advanced features depend on the controller. The standard Ingress API provides a baseline feature set; controller-specific annotations can extend behavior but make configurations less portable.

### 3.3. Gateway API

The Gateway API provides a clearer routing and role-separation model for many deployment scenarios. Common resources include:

- `GatewayClass`: specifies the type of gateway managed by a controller.
- `Gateway`: describes an entry point, listeners, protocols, ports, and TLS configuration.
- `HTTPRoute`: declares HTTP rules such as hostname, path, headers, and backend references.
- `GRPCRoute`, `TLSRoute`, `TCPRoute`, or `UDPRoute`: additional route types depending on API version and controller support.

The Gateway API separates gateway infrastructure administrators from teams configuring application routes. This is useful when multiple teams need to expose services through one or more gateways under shared policies. Specific capabilities still depend on the controller and installed API version.

Conceptual HTTPRoute example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop-route
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: shop-api
          port: 8080
```

The example illustrates basic structure; the `Gateway` and controller must exist, have a matching listener configured, and accept the route. Supported fields may vary by Gateway API version.

## 4. How Does a Request Traverse L4 and L7?

A common web architecture may combine an external load balancer, an L7 gateway, and internal Services:

```mermaid
flowchart LR
    C[Client] -->|TCP 443| LB[External L4 Load Balancer]
    LB -->|TCP 443| GW[Ingress Controller / Gateway]
    GW -->|HTTP route: host + path| S1[Service shop-api]
    GW -->|HTTP route: host + path| S2[Service shop-assets]
    S1 --> P1[API Pods]
    S2 --> P2[Assets Pods]
```

Processing flow:

1. The client resolves the hostname via DNS and connects to the public address.
2. The external load balancer accepts the TCP connection on port `443` and forwards it to the gateway.
3. The gateway receives the connection, may terminate TLS, and reads the HTTP request.
4. The gateway matches hostname/path/headers against routes and picks a backend Service.
5. The Service data plane or the gateway's endpoint mechanism delivers the request to a ready Pod.
6. The Pod processes the request and returns the response along the reverse connection path.

In some deployments, the external load balancer itself may operate at L7 and handle HTTP routing directly. In that case, an additional Ingress controller behind it is not necessarily required. The diagram illustrates a common architectural pattern, not a mandatory setup for every cluster.

## 5. TLS: Termination, Re-encryption, and Passthrough

TLS protects data in transit. Where TLS is decrypted determines which component can read HTTP requests.

### 5.1. TLS Termination at the Gateway

The client establishes TLS to the gateway. The gateway presents a certificate matching the hostname, decrypts the request, and applies HTTP rules. From the gateway to the backend, internal HTTP or another TLS connection can be used depending on security policy.

The advantage is centralized certificate management and the ability to route by HTTP path, headers, and attributes. You need to manage certificates, Secret access permissions, renewals, and encryption on the gateway-to-backend leg if security requirements demand it.

### 5.2. TLS Passthrough

The gateway or load balancer forwards the encrypted TLS stream to the backend without decrypting HTTP content. Some implementations can inspect SNI in the TLS ClientHello to choose the destination, but they cannot read HTTP paths or headers encrypted inside TLS.

Passthrough is suitable when the backend must terminate TLS itself or when policy requires end-to-end encryption. Passthrough capability and supported route types depend on the implementation.

### 5.3. Re-encryption

The gateway terminates TLS from the client, processes HTTP, and then establishes a new TLS connection to the backend. This enables L7 routing while encrypting both legs. Backend certificate verification and service identity checks must be configured properly; enabling TLS to the backend without validating its certificate may not provide the intended authentication.

## 6. How Traffic Changes When Endpoints or Routes Change

Routing reacts to two distinct sets of changes:

| Change | L4 Service | L7 Ingress/Gateway |
| --- | --- | --- |
| New Pod becomes Ready and appears in EndpointSlice | Can become a backend for new connections | Proxy can use the new endpoint via Service or backend discovery |
| Pod readiness turns false | Endpoint is generally no longer used for new traffic | Gateway/proxy updates available backend set via integration mechanism |
| Service selector changes | Service endpoint set can change | Route may remain unchanged, while backend Service points to a different Pod set |
| Hostname or path rule changes | Does not affect Service L4 decisions | Changes which requests are sent to which backend |
| Traffic weight ratio changes | Standard L4 Service does not provide per-HTTP-request weight splitting | Supporting Gateway/controller can distribute traffic by configured ratios |
| Pod is deleted and recreated | Old endpoint is removed; new endpoint added when ready | Route stays the same; backend endpoints change |

An endpoint change does not mean a running Pod is migrated. If a Pod is deleted and recreated, the new Pod may be scheduled onto another node; the Service and gateway update their backend lists to keep routing. HTTP routes can stay unchanged while backend Pods change.

For existing TCP connections, EndpointSlice changes typically affect new connections. Established connections may continue to the old backend until closed or interrupted. An L7 proxy can select backends per request or per connection depending on protocol and configuration; HTTP keep-alive, HTTP/2 multiplexing, and connection pooling influence how traffic is distributed. Do not expect changing a weight to immediately shift all in-flight requests to a new backend.

## 7. How L4 and L7 Distribute Load

### 7.1. L4 Load Balancing

An L4 load balancer picks backends based on transport information. For TCP, it typically pins a connection to one backend for the lifetime of the connection. Specific algorithms can be round-robin, least connections, tuple hashing, or others depending on the data plane.

Because L4 does not read HTTP paths, different URLs sent over the same TCP connection cannot be routed to different backends by an L4 Service alone. This is why web applications typically place an L7 proxy in front when routing by request content is needed.

### 7.2. L7 Load Balancing

An L7 proxy can distribute requests according to rules and policies such as:

- Host/path/header/method.
- Traffic ratios between stable and new versions.
- Canary or blue-green releases.
- Retries, timeouts, and connection/request limits.
- Redirects, path rewrites, and adding/removing headers.
- Authentication or rate-limiting policies if supported by the implementation.

For example, 90% of requests can go to the stable version and 10% to a test version. This is an L7 decision; a standard ClusterIP Service does not understand HTTP request percentages.

### 7.3. Session Affinity and Consistency

Some Services support session affinity by client address, typically via `sessionAffinity: ClientIP`. This is a Service/data-plane layer behavior and is not equivalent to cookie-based session affinity in an L7 proxy. At L7, proxies can use cookies or headers to maintain session stickiness to a backend.

Session affinity does not replace storing session state in shared storage. If a Pod is deleted or a backend becomes unavailable, sessions may have to shift to another backend. Applications should design sessions to accommodate Pod lifecycle changes.

## 8. When to Choose L4 vs. L7?

| Requirement | Appropriate choice | Reason |
| --- | --- | --- |
| Exposing a database on TCP port `5432` | L4 Service or LoadBalancer | Clients need TCP connectivity to the port, not HTTP routing |
| Exposing DNS or a UDP service | L4 Service supporting UDP | Standard HTTP Ingress does not fit UDP protocols |
| Multiple websites sharing one public address distinguished by hostname | L7 Ingress/Gateway | Needs to read Host or TLS SNI and handle HTTP/TLS appropriately |
| One hostname with multiple API paths | L7 HTTP routing | Needs path matching and potentially rewriting |
| Canary traffic split by HTTP request ratio | L7 Gateway/proxy supporting weighted backends | Needs distribution by request or application rules |
| Forwarding encrypted TLS to an app that terminates TLS itself | L4 or TLS passthrough if supported | Intermediaries do not need to read HTTP payload |
| Custom non-HTTP TCP service | L4 | No HTTP structure to apply L7 routes |

A system can combine both: L4 brings connections to a gateway; L7 selects application backends. Choose the required layers based on routing needs, security, operations, and the complexity your team can manage.

## 9. Troubleshooting Routing Failures

Inspect from the outside in and identify which layer is failing.

### 9.1. DNS and L4 Connectivity

```bash
nslookup shop.example.com
dig shop.example.com
nc -vz <host> 443
curl -vk https://shop.example.com/
```

If DNS returns the wrong address or fails to resolve, check DNS records and resolvers. If TCP fails to connect, check public IP, firewalls, security groups, Service ports, NodePorts, and load balancer status.

### 9.2. Service and EndpointSlice

```bash
kubectl get svc -n <namespace>
kubectl describe svc <service-name> -n <namespace>
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=<service-name>
kubectl get pods -n <namespace> -o wide
```

If the Service exists but has no ready endpoints, check selectors, Pod labels, namespace, `targetPort`, container ports, and readiness probes. Endpoints may exist while the port or application is not listening on the expected port.

### 9.3. L7 Ingress or Gateway

```bash
kubectl get ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
kubectl get gateway,httproute -A
kubectl describe gateway <gateway-name> -n <namespace>
kubectl describe httproute <route-name> -n <namespace>
```

Check `IngressClass`/`GatewayClass`, listeners, hostnames, path matches, backend Service/port, controller acceptance status of routes, and TLS certificates. Read controller or gateway data plane logs to see whether requests were rejected, failed to match rules, or could not connect to backends.

### 9.4. Distinguishing Response Codes

| Symptom | Investigation direction |
| --- | --- |
| DNS resolution failure | DNS records, resolvers, search domains, and caches |
| TCP connection timeout | Routing, firewalls, listeners, Service ports, and load balancer health checks |
| Connection refused | Destination reachable, but no matching listener or connection actively rejected |
| HTTP `404` | Request reached an HTTP server/proxy, but no matching route or resource for host/path |
| HTTP `502` | Proxy received an invalid response from backend or backend connection failed |
| HTTP `503` | Proxy/service has no available backend or rejected serving per policy |
| HTTP `504` | Proxy timed out waiting for the backend |
| TLS certificate error | Hostname, chain, expiration, trust store, or listener/backend TLS configuration |

HTTP status codes are only initial indicators. The same code can be returned by either the application or the proxy; inspect response headers, gateway logs, and backend logs to identify which component generated the response.

## 10. Common Misconceptions

- **Assuming a ClusterIP Service routes by URL.** Services operate mainly at L4; they do not read HTTP paths or headers.
- **Assuming creating an Ingress is enough to expose an application.** A compatible Ingress controller must be running and picking up the configuration.
- **Assuming the Ingress controller is a Service.** The Service provides the access point and backends; the controller/data plane evaluates L7 rules.
- **Assuming every LoadBalancer is an HTTP proxy.** Many implementations are L4; check the actual product type and configuration.
- **Assuming TLS passthrough can still route by HTTP path.** Paths and headers are inside the encrypted payload; an intermediary that does not decrypt cannot read them.
- **Assuming EndpointSlice changes move Pods.** EndpointSlices update the backend set; Pod placement is decided by the scheduler when Pods are created and bound.
- **Assuming changing a route shifts all open connections.** Existing TCP connections may continue to the old backend; behavior depends on the proxy, protocol, and drain configuration.
- **Assuming NetworkPolicy creates HTTP routes.** NetworkPolicy controls permitted network traffic, typically at L3/L4; it does not replace HTTP routing.

## 11. Hands-On Exercises

### Exercise 1: Observe an L4 Service

Deploy an HTTP application with two replicas and create a ClusterIP Service. Send multiple requests to the Service DNS name. Observe the selector, EndpointSlice, and Pod addresses. Mark one Pod unready and watch the endpoint condition change.

Answer: Does the client need to know individual Pod IPs? What information does the Service use to select backends? Why can't the Service pick a backend by `/api` path?

### Exercise 2: HTTP Routing by Hostname and Path

Deploy an Ingress controller or Gateway controller in a lab namespace. Create two backend Services, configure the same hostname with two different paths, and send requests with `curl`.

Answer: Which component reads the Host and path? If a backend Service has no Ready endpoints, what responses might the client receive?

### Exercise 3: Observe Backend Changes

Scale the Deployment from two to three replicas, observe EndpointSlice, and send more requests. Then delete one Pod managed by the controller in the lab environment; observe the replacement Pod, its assigned node, and the new endpoint.

Answer: Which component creates the replacement Pod? Which component selects the node? Which component updates backends for the Service/gateway?

### Exercise 4: Compare TLS Termination and Passthrough

Draw the TLS path from client to backend in both models. Identify where certificates are stored, where TLS is decrypted, and which component can read the HTTP path.

## 12. Routing Design Checklist

- [ ] Is the application protocol TCP, UDP, or HTTP/HTTPS?
- [ ] Do routing decisions need to be based on IP/port or hostname/path/headers?
- [ ] Do the Service selector and EndpointSlice accurately reflect Ready Pods?
- [ ] Do `port`, `targetPort`, and `protocol` match the application's listener?
- [ ] If using Ingress, are the controller and `IngressClass` properly installed?
- [ ] If using Gateway API, are the `GatewayClass`, listeners, and routes accepted by the controller?
- [ ] Does TLS terminate at the load balancer, gateway, or backend? Where are certificates managed?
- [ ] Does the backend have enough replicas and readiness probes that reflect true serving capability?
- [ ] Are impacts on existing TCP connections, keep-alive, and connection pooling understood?
- [ ] Is routing clearly separated from NetworkPolicies and firewalls?
- [ ] Are metrics, access logs, and health checks in place to pinpoint failures at each layer?

Learners master this topic when they can choose L4 for services requiring TCP/UDP forwarding by address and port, choose L7 when HTTP request inspection is needed, and explain how Services, EndpointSlices, Ingress, or Gateways update traffic paths as workloads change. This provides the foundation for implementing discovery, service exposure, TLS, controlled rollouts, and troubleshooting access issues on a cluster.
