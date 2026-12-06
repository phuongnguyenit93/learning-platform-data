# Mapping Domains, Paths, and Ports to Services

## Why Is Traffic Routing Needed?

A cluster can run many applications simultaneously. Each application may consist of multiple Pods, Services, and versions, while users typically only remember domain names and paths such as `shop.example.com`, `/api/orders`, or `/account`. The system needs to direct requests from external entry points to the right service and port inside the cluster.

**Traffic routing** is the process of deciding where a network request should go based on information such as IP address, TCP/UDP port, HTTP domain name, URL path, headers, or protocol. In Kubernetes, Services provide a stable access point for a group of Pods; Ingress or the Gateway API describes how to bring external HTTP/HTTPS traffic to Services; DNS maps public domains to the cluster's entry-point address.

To understand the routing flow, separate the layers of responsibility:

- **DNS:** resolves a domain name to an IP address or target record.
- **Load balancer or cluster entry point:** accepts client connections and forwards them to an appropriate node or gateway.
- **Ingress controller or Gateway data plane:** evaluates host/path rules, terminates TLS if configured, and picks a backend Service.
- **Service:** provides a stable address and port for a group of endpoints.
- **EndpointSlice and Pod:** describe the instances able to receive traffic and the actual container port.

A request reaches the application only when mappings align at every layer. A domain may resolve properly while no route matches; a route may be valid while the Service has no Ready endpoints; a Service may have endpoints while `targetPort` is wrong or the application is not listening on that port.

## Flow from Domain Name to Pod

Suppose a user accesses `https://shop.example.com/api/orders`. A typical flow with Kubernetes Ingress proceeds as follows:

1. The client performs a DNS lookup for `shop.example.com` and receives the address of the load balancer or entry point exposed for the Ingress controller.
2. The client opens a TCP connection to port 443 and sends a TLS ClientHello with SNI set to `shop.example.com`.
3. The Ingress controller handles TLS, selects the matching certificate, and processes the HTTP request after TLS termination.
4. The controller matches hostname `shop.example.com` and path `/api/orders` against Ingress rules.
5. The rule selects Service `catalog` and Service port 80 as the backend.
6. The controller uses the Service's endpoint information to forward the request to an eligible Pod, such as Pod `catalog-7f...` on port 8080. Depending on implementation, the proxy may send directly to the Pod endpoint or go through the Service's ClusterIP/data plane.
7. The container inside the Pod receives the request and returns a response along the corresponding connection path.

```mermaid
flowchart TD
    A[Client: https://shop.example.com/api/orders] --> B[DNS: shop.example.com]
    B --> C[External Load Balancer / Cluster entry]
    C --> D[Ingress Controller or Gateway]
    D --> E[TLS and Host / Path matching]
    E --> F[Backend Service: catalog port 80]
    F --> G[EndpointSlice / endpoint selection]
    G --> H[Pod catalog: targetPort 8080]
```

In this flow, DNS does not decide which backend `/api/orders` goes to. DNS only helps the client find the entry point's address. Decisions based on hostname and path occur at the HTTP routing layer; the logical backend is Service `catalog` port 80. The controller can pick endpoints from EndpointSlices and proxy directly to Pods, or forward via ClusterIP depending on implementation. Service `port` and `targetPort` remain the port-mapping contract for the backend.

## Port Mapping in a Service

A Service creates a stable access point for a group of Pods. Three port fields commonly need to be distinguished: `port`, `targetPort`, and `nodePort`:

| Field | Role | Example |
|---|---|---|
| `port` | Port clients use when connecting to the Service | `80` |
| `targetPort` | Destination port on the Pod endpoint | `8080` or port name `http` |
| `nodePort` | Port opened on each node for `NodePort` or `LoadBalancer` Services | `30080` |

Example of a Service receiving connections on port 80 and forwarding to a Pod's named port `http`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

The Pod template can declare the corresponding named port:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog:2.0.0
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
```

Clients inside the cluster call `catalog.production.svc.cluster.local:80`. The Service selects Pods with label `app: catalog` and forwards connections to port 8080. Naming the port `http` lets the Service reference the port in the Pod template; if the container port number changes while keeping the port name, the Service does not need to change.

`containerPort` in a Pod spec documents the port the container is expected to use and makes manifests clearer; this field itself does not open a socket, configure firewalls, or make an application listen automatically. The application must actually bind the proper address/port inside the container. If the process listens only on `127.0.0.1`, connections forwarded to the Pod IP may fail to reach the process; many containerized applications need to bind to `0.0.0.0` or an appropriate address.

### Service Types When Exposing Ports

| Service Type | Access method | Common use case |
|---|---|---|
| `ClusterIP` | Virtual IP usable only inside the cluster | Internal communication between workloads; backend for Ingress/Gateway |
| `NodePort` | Port opened on nodes, usually within a cluster-configured range | Environments needing node-level entry or acting as a backing target for a load balancer |
| `LoadBalancer` | Requests platform to provision an external load balancer or equivalent integration | Directly exposing a Service outside the cluster |
| `ExternalName` | DNS CNAME to an external hostname | Mapping an internal name to another DNS name; creates no proxy or ClusterIP |

With a `NodePort` Service, clients access `<node-ip>:<nodePort>`. With a `LoadBalancer` Service, the platform or integrated controller allocates an external address and forwards traffic to the Service; exact behavior depends on the cloud or bare-metal environment. `ClusterIP` is the default type and is commonly used as the backend for Ingress or Gateway inside the cluster.

## HTTP Routing with Ingress

Ingress is a Kubernetes resource describing HTTP/HTTPS routing rules from outside into Services. Ingress supports mapping hostnames and paths to backends. The Ingress resource itself only holds configuration; a running and configured **Ingress controller** watching Ingress resources is required for the rules to take effect.

An Ingress controller might be NGINX Ingress Controller, HAProxy, Traefik, or a controller provided by the platform vendor. The `ingressClassName` field specifies which controller class handles the resource. Controller-specific annotations can add behaviors such as rewrites, timeouts, request limits, or authentication, though not every controller supports the same set of annotations.

For example, one domain shared across two services: `/api` goes to the `catalog` backend and `/` goes to `frontend`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: production
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-example-com-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: catalog
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: frontend
                port:
                  number: 80
```

In this example, both backends reference Service port 80. The Ingress does not directly reference the Pod's `targetPort` 8080. Services `catalog` and `frontend` handle mapping their Service ports to the corresponding Pod ports.

### Hostname and Path Matching

The `host` field restricts rules by HTTP hostname. An Ingress can declare multiple hosts, each with its own paths and backends. If `host` is omitted, the rule may apply to requests arriving for any hostname accepted by the controller, depending on controller configuration.

Ingress supports three `pathType` values:

| `pathType` | Matching behavior | Example with path `/api` |
|---|---|---|
| `Exact` | Matches the entire path exactly | Matches `/api`; does not match `/api/` or `/api/orders` |
| `Prefix` | Matches by path elements, respecting `/` boundaries | Matches `/api`, `/api/`, and `/api/orders`; does not match `/apix` |
| `ImplementationSpecific` | Matching behavior decided by the Ingress controller | Depends on the specific controller and configuration |

When multiple paths match, the rule with the longer path takes precedence. If lengths are equal, an `Exact` rule takes precedence over `Prefix`. With `Prefix`, element-by-element matching prevents `/api` from accidentally matching `/apix`.

For example, an exact health endpoint can be separated from the API group:

```yaml
paths:
  - path: /api/health
    pathType: Exact
    backend:
      service:
        name: catalog-health
        port:
          number: 8080
  - path: /api
    pathType: Prefix
    backend:
      service:
        name: catalog
        port:
          number: 80
```

This snippet illustrates the `paths` section of a host rule; backend Services must exist in the same namespace as the Ingress and expose the specified Service ports.

### TLS and Domains

To accept HTTPS, an Ingress can declare `spec.tls`. `hosts` lists the domain names to secure; `secretName` references a Secret of type `kubernetes.io/tls` containing the certificate and private key in the same namespace as the Ingress. The Ingress controller uses the certificate to terminate TLS before forwarding requests to backends as configured.

Public DNS for `shop.example.com` must point to the address exposed for the Ingress controller, typically the IP address or hostname of an external load balancer. After DNS resolves, the client still sends SNI in TLS and the `Host` header in HTTP; the controller uses these values to select the corresponding TLS config and routing rule.

TLS termination at Ingress usually means the client-to-controller leg is encrypted. The controller-to-Service/Pod leg can be HTTP or HTTPS depending on controller and backend configuration. If end-to-end encryption or mTLS is required, backend connections and mutual verification between components must be configured separately.

Ingress focuses on HTTP/HTTPS. It is not a general-purpose mechanism for routing arbitrary TCP/UDP protocols. Some controllers offer vendor-specific extensions for TCP/UDP, but such configurations are product-dependent; for standard L4 needs, consider `LoadBalancer` Services, `NodePort`, or the Gateway API with appropriate listeners.

## Gateway API: An Extensible Routing Model

The Gateway API is a set of Kubernetes APIs for describing entry-point infrastructure and routing rules with clearer role separation. `GatewayClass` describes a class of Gateways managed by a controller; `Gateway` declares listeners and entry-point configuration; `HTTPRoute` describes hostnames, match conditions, and backends. The Gateway API is designed to support more protocols and routing scenarios than the basic Ingress model.

Example Gateway with an HTTPS listener for `shop.example.com`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: production
spec:
  gatewayClassName: example-gateway-controller
  listeners:
    - name: https
      hostname: shop.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: shop-example-com-tls
      allowedRoutes:
        namespaces:
          from: Same
```

`gatewayClassName` must point to a `GatewayClass` supported by a controller in the cluster. The certificate Secret in the example resides in the same `production` namespace as the Gateway. The listener allows routes only from the same namespace via `allowedRoutes.namespaces.from: Same`.

An `HTTPRoute` maps hostname and paths to backend Services:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: storefront-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      sectionName: https
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: catalog
          port: 80
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: frontend
          port: 80
```

In the Gateway API, `parentRefs` attaches the route to a Gateway/listener; `hostnames` defines accepted hosts; `matches` describes conditions such as path, method, or headers; `backendRefs` points to a Service and **Service port**. The listener must allow the route to attach, and the controller must support the declared features. `Accepted` and `ResolvedRefs` conditions in the route's status help verify whether the route was accepted and whether backend references are valid.

The Gateway API is valuable when separating permissions between infrastructure teams and application development teams. Platform teams can manage Gateways, listeners, and TLS; application teams only create `HTTPRoute` objects in permitted namespaces referencing their backends. Ingress remains a stable, widely supported API; the Gateway API offers a more extensible model for systems needing richer route types, listeners, and shared infrastructure policies.

## How Host, Path, Port, and Backend Connect Together

When a request arrives at the cluster, you can trace four core mappings:

| Information in request/config | Where it is processed | Result |
|---|---|---|
| Domain `shop.example.com` | DNS and HTTP host/SNI matching | Entry-point address and matching virtual host configuration |
| Path `/api/orders` | Ingress/Gateway HTTP route | Backend Service `catalog` |
| Service port `80` | Service spec and route backend reference | Service endpoint set |
| `targetPort: 8080` | Service/EndpointSlice | Container port receiving the connection |

A common mistake is specifying the wrong port. An Ingress backend must reference the port declared on the Service, not the Pod's `containerPort`, if those two differ. For example, if a Service listens on port 80 and forwards to Pod port 8080, Ingress must point to Service port 80. When a route references `8080` while the Service only declares port 80, the controller may fail to resolve the backend or report a reference error.

Another common mistake involves path rewriting. `pathType: Prefix` only determines which requests match; it does not automatically strip the `/api` prefix before forwarding to the backend. If the backend application serves only `/orders` while clients call `/api/orders`, you must configure rewriting according to your controller's capabilities or design the backend to accept that prefix. With Ingress, rewrites usually use controller-specific annotations; with the Gateway API, use an appropriate filter such as `URLRewrite` if supported by the controller.

## DNS and Publishing the Entry-Point Address

Once an Ingress controller or Gateway is deployed, you need the address reachable by external clients. Depending on the environment, the controller may expose a `LoadBalancer` or `NodePort` Service, or integrate with an external load balancer/proxy. An Ingress resource's `status` field can contain the address published by the controller; a Gateway can report listener addresses in its status.

DNS records for public hostnames must point to that entry point:

| Record type | Common usage |
|---|---|
| `A` | Maps a hostname to the IPv4 address of the load balancer |
| `AAAA` | Maps a hostname to an IPv6 address |
| `CNAME` | Maps a hostname to a hostname published by the load balancer provider |

DNS only points to the entry point. Routing by host and path happens after connections reach the Ingress controller or Gateway. If the load balancer IP or hostname changes, DNS must be updated through an appropriate management workflow; ExternalDNS or similar tools can automate DNS synchronization from resource annotations or status, though zone update permissions should be scoped conservatively.

## Inspecting and Troubleshooting Routing Failures

When users cannot reach an application, inspect step by step from the outside in to isolate the failing layer:

```bash
# Check public DNS
dig shop.example.com

# View Ingress and the address published by the controller
kubectl get ingress -n production
kubectl describe ingress storefront -n production

# Check Gateway and HTTPRoute if using the Gateway API
kubectl get gateway,httproute -n production
kubectl describe httproute storefront-route -n production

# Check Services and ports
kubectl get svc -n production
kubectl describe svc catalog -n production

# Check actual endpoints
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog
kubectl get pods -n production -l app=catalog -o wide
```

You can test sending a request with a specific hostname to a known entry-point address. For instance, `curl --resolve` forces hostname resolution to an IP for that single invocation while preserving both the `Host` header and TLS SNI for the domain:

```bash
curl -v --resolve shop.example.com:443:203.0.113.10 https://shop.example.com/api/orders
```

Replace `203.0.113.10` with the actual test address of your load balancer. This technique distinguishes DNS failures from listener, TLS, or route issues. Do not use the documentation address `203.0.113.10` as a production address.

| Symptom | Layer to inspect |
|---|---|
| DNS returns NXDOMAIN or stale address | Zone, A/AAAA/CNAME records, TTL, and DNS update pipeline |
| Connection times out before any HTTP response | Firewalls, security groups, routes to load balancer, node ports, listeners, and load balancer health checks |
| TLS reports wrong hostname or certificate | SNI, hostname in Ingress/Gateway listener, TLS Secret, expiration, and certificate SANs |
| Returns 404 from ingress/gateway | Host header, path, `pathType`, listener/route attachment, and default backend |
| Returns 503 or no upstream available | Backend Service, Service port, EndpointSlice, readiness, and controller status |
| Returns 502 or backend connection refused | `targetPort`, whether application listens on the expected IP/port, HTTP/HTTPS protocol between proxy and backend |
| Only one path fails | Path matching, route precedence, rewrite/filters, and the path expected by the backend application |

With Ingress, check controller logs and resource events. With the Gateway API, check conditions on the Gateway and HTTPRoute—especially `Accepted`, `Programmed`, and `ResolvedRefs` if provided by the controller. Not every controller emits identical messages or supports every feature; your active controller's documentation is the authoritative source for specific behavior.

## Security When Mapping Hostnames and Paths

Hostnames and paths are client-supplied inputs, so routing configurations must be controlled. Expose only necessary hosts; use TLS and manage certificate lifecycles; restrict which namespaces may attach routes to a Gateway; review backend and rewrite changes to avoid forwarding requests to unintended services.

Do not treat hostnames or paths as authorization mechanisms. An `/admin` route merely forwards requests to a backend; it does not replace application authentication and authorization checks. To restrict access at the network level, use `NetworkPolicy` or appropriate firewalls. To authenticate users, enforce authentication at the gateway or application. Properly configure trusted proxies and forwarded headers (`X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded`) so applications do not trust spoofed client headers.

With TLS termination at the gateway, explicitly decide whether the gateway-to-backend leg needs encryption or mTLS. TLS Secrets must be protected with RBAC, and private keys must never be placed in public manifests or logs. Annotations and filters capable of rewriting headers or paths should be reviewed carefully because they can affect how backends determine the original URL or real client.

## Choosing Between Ingress, Gateway API, and Service

Services are the foundation giving cluster workloads stable addresses and ports. Use `ClusterIP` for internal communication and as backends for HTTP routing. Use `NodePort` or `LoadBalancer` when exposing a Service at L4. Use Ingress when requirements center on host/path HTTP/HTTPS routing with an existing controller. Consider the Gateway API when you need diverse listeners, richer routes, role separation between infrastructure and application teams, or a clearer extensibility model.

When designing, verify the entire mapping chain: DNS points to the right entry point; the listener accepts the right port and protocol; TLS has a matching certificate; host/path matches correctly; backend references specify the right Service and Service port; the Service selector matches the right Pods; `targetPort` points to the port the application actually listens on. Monitor route status, EndpointSlices, and backend health after each rollout to catch mismatches before they impact users.

In container orchestration, mapping domains, paths, and ports establishes a clear boundary between external access and workloads inside the cluster. By understanding DNS, Services, Ingress, the Gateway API, and port mapping layers, operators can expose multiple services through a single entry point, direct traffic accurately per request, and troubleshoot failures starting from the exact layer at fault.
