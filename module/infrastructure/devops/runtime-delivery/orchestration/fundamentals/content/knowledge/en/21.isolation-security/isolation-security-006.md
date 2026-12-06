# Securing the Access Path from External Clients to Internal Services

## 1. Why Protect the Entire Request Path?

A service running in Kubernetes often needs to be accessed from the Internet, a corporate network, or an external system outside the cluster. Requests can traverse multiple components before reaching a container: DNS, CDN/WAF, cloud load balancer, Ingress Controller or Gateway, Service, EndpointSlice, network plugin, and Pod.

Each point along the path is a security boundary. If HTTPS is configured only at the load balancer while internal Services remain directly reachable from any Pod, requests can bypass gateway policies. If the gateway validates tokens yet the application trusts an identity header supplied by the client, an attacker can spoof identities. If `NetworkPolicy` blocks ingress while egress remains unrestricted, a compromised Pod can still connect to many other systems.

The goal is to design a controlled access path from edge to workload:

- Expose only genuinely necessary endpoints.
- Encrypt data in transit and verify identities at the proper layers.
- Enforce authentication and authorization per user, workload, and resource.
- Restrict network connectivity between namespaces and Pods.
- Control egress to reduce data exfiltration and SSRF risks.
- Log, measure, and trace requests end to end across layers.

## 2. Access Path Model from Internet to Pod

A common architecture:

```mermaid
flowchart LR
    C[External client] --> DNS[Public DNS]
    DNS --> EDGE[CDN / WAF / DDoS protection]
    EDGE --> LB[Cloud Load Balancer]
    LB --> GW[Ingress Controller / Gateway]
    GW --> SVC[Kubernetes Service]
    SVC --> ES[EndpointSlice]
    ES --> POD[Application Pod]
    POD --> DEP[Internal dependencies]
```

Role of each layer:

| Component | Role | Typical Security Controls |
| --- | --- | --- |
| DNS | Maps hostnames to endpoints | Zone management, DNSSEC where appropriate, restricting unauthorized changes |
| CDN/WAF | DDoS mitigation, request filtering, and appropriate caching | WAF rules, bot protection, request size limits |
| Load balancer | Routes connections to gateway or ingress endpoints | Firewalls/security groups, TLS listeners, health checks |
| Ingress/Gateway | Routes HTTP(S) to Services | TLS, host/path/method routing, auth integration, rate limiting |
| Service | Provides a stable address for backends | Keep internal unless public exposure is needed; accurate selectors |
| NetworkPolicy | Restricts inbound and outbound Pod flows | Default-deny and allow rules by namespace, Pod, and port |
| Application | Executes business logic and data handling | Token validation, resource authorization, input validation, auditing |

These layers complement one another. A WAF does not replace authorization in the application; `NetworkPolicy` does not verify JWTs; TLS does not prove a user is authorized to view a specific order.

## 3. Expose Only the Right Services

Kubernetes provides several Service types with different access scopes:

| Service Type | Access Scope | When to Use |
| --- | --- | --- |
| `ClusterIP` | Cluster-internal address, default | Internal APIs, database proxies, backends called only by other workloads |
| `NodePort` | Opens a port on nodes; actual reachability depends on firewalls and networking | Certain self-managed environments or as a backend for load balancers |
| `LoadBalancer` | Requests an external load balancer from the platform | Intentionally exposed L4 or L7 endpoints |
| `ExternalName` | DNS CNAME to an external hostname; creates no proxy or firewall | Mapping an internal service name to an external hostname |

For APIs intended to be called solely through a gateway, the Service should typically be `ClusterIP`. The gateway acts as the public entry point; backend Services do not need separate load balancers.

Example internal Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Do not convert every Service to `LoadBalancer` or `NodePort` for convenience. Each public endpoint increases the attack surface and can create paths bypassing WAF, authentication, or rate limits at the gateway.

`NodePort` does not automatically imply Internet reachability; firewalls, routes, and infrastructure configuration determine actual exposure. Still, inventory all ports opened on nodes and avoid exposing them more broadly than intended.

`ExternalName` provides only a DNS alias. It does not encrypt traffic, proxy connections, enforce `NetworkPolicy` on the target service, or guarantee the destination hostname is trustworthy.

## 4. Ingress and Gateway API as the L7 Routing Layer

### 4.1. Ingress

`Ingress` is an API describing HTTP(S) routing rules by hostname and path. An `Ingress` resource does not process traffic on its own; a running and configured Ingress Controller is required to enforce the rules.

An `Ingress` can route `api.example.com/orders` to the `orders-api` Service. The controller typically provisions one or more load balancer endpoints as the cluster entry point.

Example `Ingress` terminating TLS at the controller:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api
  namespace: production
spec:
  ingressClassName: public-nginx
  tls:
    - hosts:
        - api.example.com
      secretName: api-example-com-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /orders
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 80
```

`Ingress` describes only host/path and backend mappings. Features such as authentication, rate limiting, WAF, rewrites, IP allowlists, and body size limits typically depend on the controller or add-on products; not all annotations are Kubernetes standards.

### 4.2. Gateway API

Gateway API separates responsibilities more cleanly:

- `GatewayClass`: implementation type provided by a controller.
- `Gateway`: listeners and entry-point configuration, such as hostname, port, and TLS.
- `HTTPRoute`: routing rules to backends by host, path, header, or other conditions.
- `ReferenceGrant`: permits cross-namespace resource references when required.

Example HTTPS Gateway and HTTPRoute in the same namespace:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: production
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: https-api
      hostname: api.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: api-example-com-tls
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
      backendRefs:
        - name: orders-api
          port: 80
```

`example-gateway-class` is an illustrative name; the cluster needs a Gateway Controller supporting Gateway API and that class. Gateway API provides a more standardized model for listeners, routes, and reference permissions, though advanced security features remain implementation-dependent.

### 4.3. Choosing Between Ingress and Gateway API

`Ingress` fits basic HTTP(S) rules and existing controller ecosystems. Gateway API fits scenarios needing separation between platform gateway management and application team route declarations, multiple route types, or clearer listener policies.

Do not let multiple controllers ambiguously manage the same `IngressClass` or `GatewayClass`. Clarify which controller owns endpoints, certificates, routes, and policy configurations.

## 5. TLS: Encrypting from Client to Backend

TLS protects data confidentiality and integrity in transit while helping clients verify servers via certificates. Determine where TLS terminates and which segments remain encrypted.

### 5.1. TLS Termination at the Edge

Common flow:

1. The client opens an HTTPS connection to the load balancer or gateway.
2. The gateway presents the certificate for the public hostname and decrypts the request.
3. The gateway forwards the request to the internal Service/Pod.

If the hop from gateway to Pod uses plain HTTP, decrypted data traverses the internal network unencrypted. In shared clusters, high-compliance environments, or where nodes/networks are not fully trusted, consider TLS all the way to the backend.

### 5.2. TLS Re-Encryption and mTLS

With TLS re-encryption, the gateway terminates client TLS and initiates a new TLS connection to the backend. With mutual TLS (mTLS), both sides verify each other's certificates. mTLS can authenticate workload identity, though authorization still requires policies defining which workloads may call which APIs.

A model:

```mermaid
flowchart LR
    C[Client] -->|HTTPS: server certificate| G[Gateway]
    G -->|TLS or mTLS: workload identity| P[Application Pod]
    P -->|mTLS / TLS| D[Internal dependency]
```

A service mesh can automatically issue and rotate workload certificates, establish mTLS, and enforce service-to-service policies. A mesh adds operational components; you must protect the mesh control plane, certificate authority, identity bindings, and authorization configurations.

### 5.3. Certificate Management

- Use a CA and controlled issuance workflow; automate renewals where appropriate.
- Restrict read access to Secrets containing private keys.
- Monitor expiration dates and alert before certificates expire.
- Rotate certificates periodically and maintain a response plan if a private key is compromised.
- Verify hostnames/SANs, certificate chains, issuers, and trust stores; never disable certificate verification as a "quick fix" for TLS errors.
- Distinguish public server certificates from internal workload certificates.

A Kubernetes Secret holding a certificate does not automatically encrypt traffic. The gateway/controller must reference the right Secret and be configured with the corresponding TLS listener.

## 6. Multi-Layered Authentication and Authorization

Authentication (AuthN) answers "who is calling?". Authorization (AuthZ) answers "what is this caller allowed to do?". Both steps can occur at the gateway, in the application, or across multiple layers combined.

### 6.1. Authentication at the Gateway

The gateway can validate sessions or tokens before forwarding requests into the cluster. For JWT/OIDC, verify at minimum:

- Signature and accepted algorithms.
- `iss` (issuer) matches a trusted source.
- `aud` (audience) matches the receiving service.
- `exp` and related time claims.
- Required scopes/roles or claims per policy.
- Key rotation and secure JWKS retrieval.

If the gateway uses an external authorization service, define clear timeouts and fail-open/fail-closed policies. For sensitive APIs, failure to authenticate should normally reject requests; however, design carefully so auth service outages do not trigger uncontrolled cascades.

### 6.2. Applications Still Must Enforce Business Authorization

Gateways typically know only that a token is valid and hold broad claims. Applications must check permissions on specific resources—for example, whether a user can view `order-123` belonging to their tenant.

Do not skip application-level authorization merely because requests arrive through a gateway. A routing bug, direct access to an internal Service, or a compromised workload can create calls bypassing the gateway.

### 6.3. Never Trust Client-Supplied Identity Headers

Clients can spoof `X-User`, `X-Role`, `X-Forwarded-For`, or similar headers. The gateway must strip untrusted identity headers from external requests, verify tokens itself, and inject only verified claims into internal headers if the architecture uses that pattern.

Backends should trust identity headers only from authenticated gateways/proxies, backed by network controls preventing clients from reaching backends directly. `X-Forwarded-For` is trustworthy only along configured proxy chains; never use arbitrary client-supplied values for authorization decisions.

### 6.4. Service-to-Service Identity

When one Pod calls another internal service, do not assume every Pod in the cluster is trusted. Options include:

- ServiceAccounts and short-lived tokens for Kubernetes API access.
- Platform-issued workload identities or credentials for cloud services.
- mTLS certificates to authenticate workload identity.
- Authorization policies restricting source service, namespace, method, and resource.

ServiceAccount tokens should not be mounted into every Pod if the workload does not need to call the Kubernetes API. Workload identity for the Kubernetes API and workload identity for calling a microservice are distinct goals requiring corresponding policies.

## 7. NetworkPolicy: Restricting Which Pods Can Connect to Which Pods

`NetworkPolicy` lets you declare ingress and egress rules at the Pod level. The CNI/network plugin must support enforcing `NetworkPolicy`; if the plugin does not enforce it, resources may exist without filtering any traffic.

`NetworkPolicy` is an L3/L4 layer: it primarily filters addresses, namespaces, Pods, and ports/protocols. It does not replace HTTP authentication, JWTs, WAFs, or URL and business-data authorization.

### 7.1. Default Deny

One approach is denying ingress and egress by default in application namespaces, then opening only required flows:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects all Pods in the `production` namespace and declares no allow rules, so selected ingress and egress traffic is blocked under the `NetworkPolicy` model. Deploy required allow rules simultaneously or in a safe order to avoid breaking DNS, logging, metrics, and application connectivity.

### 7.2. Allowing Only the Gateway to Call the API

Suppose the gateway runs in the `edge` namespace with Pod label `app.kubernetes.io/name: public-gateway`, and backend `orders-api` runs in `production`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-from-gateway
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app.kubernetes.io/name: public-gateway
      ports:
        - protocol: TCP
          port: 8080
```

Within a single `from` item, `namespaceSelector` and `podSelector` combine with logical AND: the source must be a matching Pod inside the `edge` namespace. Splitting them into two separate `from` entries changes the meaning to OR and widens permitted access.

The gateway Pod label here is illustrative; replace it with your controller's actual label. If gateways run across multiple namespaces or replica classes, specify accurate selectors and avoid relying on labels modifiable by untrusted workloads.

### 7.3. Allowing Only the API to Call the Database and DNS

When default-deny egress is enforced, open DNS and essential dependencies. The following example allows `orders-api` Pods to reach the database in the `data` namespace on TCP/5432 and CoreDNS in `kube-system` on UDP/TCP 53:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

CoreDNS labels vary across Kubernetes distributions. Verify actual labels and the cluster's DNS path. Some environments use node-local DNS caches or custom resolvers; policies must allow the real DNS endpoints.

Standard `NetworkPolicy` does not provide universal FQDN rules. To allowlist external hostnames, use CNI capabilities, egress gateways, proxies, or appropriate firewalls. Do not assume `to: api.vendor.example.com` is valid standard `NetworkPolicy` syntax.

### 7.4. NetworkPolicy Is Additive

Policies applying to the same Pod combine as the union of permitted flows. Another broad allow policy can reopen traffic a narrower policy attempts to restrict. Therefore, review all policies selecting the same Pod and verify real behavior via connectivity tests.

`NetworkPolicy` does not apply uniformly to all address types across every CNI; host networking, node traffic, service routing, and egress NAT can exhibit implementation differences. Verify with your active network plugin.

## 8. Egress Controls and Mitigating SSRF Risks

Public applications may accept user-supplied URLs to fetch images, webhooks, or documents. Without controls, attackers can exploit Server-Side Request Forgery (SSRF) to make Pods connect to internal addresses, cloud metadata services, or the control plane.

Mitigations:

- Deny egress by default and open only required dependencies.
- Use an egress gateway/proxy to enforce hostname allowlists and log connections.
- Block private, loopback, link-local, and metadata IP ranges unless operationally justified and approved.
- Resolve DNS and validate destination IPs after resolution; avoid checking a hostname once and connecting to a different IP due to DNS rebinding.
- Limit redirects and re-validate every redirect target.
- Set timeouts, response size limits, and allowed content types.
- Block application Pods from reaching the Kubernetes API or cloud metadata when unnecessary.

`NetworkPolicy` operates by IP/port and does not inherently understand URL paths or hostnames across all CNIs. To filter by FQDN, use a verified proxy or platform egress policy capability.

## 9. Hardening the Gateway and Ingress Controller

The gateway directly faces untrusted traffic. Manage it as a high-risk workload:

- Expose only necessary listeners/ports; keep admin endpoints, dashboards, and metrics endpoints on a separate management network.
- Update the controller and images regularly; use trusted images and vulnerability scanning.
- Scope the controller's RBAC to required namespaces and resource types.
- Prevent application teams from arbitrarily setting annotations that alter proxy behavior or open out-of-scope routes.
- Govern `GatewayClass`, `IngressClass`, listeners, and permissions to create `HTTPRoute`/`Ingress` objects.
- Bound request bodies, header sizes, connections, request rates, and timeouts.
- Configure WAF rules, bot protection, and DDoS protection at the appropriate layers.
- Write access logs with request ID, route, backend, status, and latency; never log tokens or secret data.
- Monitor certificate expiry, 4xx/5xx rates, upstream resets, queues, and saturation.

Features like rate limiting, external auth, WAF, and header rewriting differ across controllers. Read the documentation and test your exact implementation rather than copying annotations between controllers.

## 10. Request Controls at the HTTP and Application Layer

After requests pass the edge and gateway, applications still must defend themselves:

- Enable only required HTTP methods and paths; never expose administrative endpoints on public routes.
- Validate input schemas, sizes, and encodings.
- Use parameterized queries and proper output encoding to mitigate injection.
- Set request timeouts, concurrency limits, and connection caps toward dependencies.
- Apply rate limiting by IP, token, user, or tenant depending on the goal; a single IP is not a reliable identity.
- CORS governs browser behavior only; it is neither an authentication mechanism nor a block against non-browser clients.
- Never return stack traces, Secret contents, internal hostnames, or infrastructure details in error responses.
- Authorize at the object and tenant level, not merely by coarse roles.

Rate limits at the gateway shed load early, while application quotas protect business resources. Both layers need consistent limits so clients cannot switch access paths to bypass quotas.

## 11. Managing Secrets and Connection Identities

TLS private keys, OIDC client secrets, API keys, and database credentials must never be embedded in images, public manifests, ConfigMaps, or repositories.

- Store secrets in Kubernetes Secrets with restricted RBAC and datastore encryption at rest configured.
- Restrict `get`, `list`, and `watch` on Secrets; avoid granting cluster-wide Secret read access to gateways or controllers unless necessary.
- Mount secrets as files or use an appropriate secret provider; limit placing credentials in environment variables where dumps/process inspection could expose them.
- Rotate credentials and certificates; maintain a revocation plan for exposures.
- Never log tokens, cookies, authorization headers, or private keys in access logs.
- Use workload identity instead of static credentials where supported by the platform.

A gateway needs permission to read TLS certificates for its listeners. Scope that permission to the exact namespaces and secrets required; never grant permission to read all Secrets cluster-wide for convenience.

## 12. Network Segmentation and Namespace Boundaries

Namespaces group resources and scope RBAC, quotas, and NetworkPolicy. However, namespaces do not automatically create network boundaries. Without `NetworkPolicy` or CNI enforcement, Pods in one namespace can reach backend Pods in another over the cluster network.

A reference segmentation layout:

| Zone | Components | Permitted Flows |
| --- | --- | --- |
| `edge` | Gateway/Ingress | Accepts traffic from load balancer; calls permitted public backends |
| `production` | APIs and workers | Accepts traffic from gateway or designated workloads; egress to required dependencies |
| `data` | Databases/caches | Accepts connections only from authorized APIs/workers |
| `management` | Monitoring, deployment agents, operators | Accesses management endpoints only per RBAC and network policies |

Do not let databases accept traffic from the entire `production` namespace if only specific workloads need connections. Use Pod/namespace labels and ports to restrict access. Protect permissions to label namespaces, as label-based policies are trustworthy only when users cannot arbitrarily alter security labels.

## 13. Observability, Auditing, and Request Tracing

To trace requests from outside the cluster down to Pods, maintain a correlation/request ID across all layers. The gateway can generate an ID if none is supplied or normalize incoming IDs; applications log the same ID in logs and traces.

Data to collect:

- Edge/WAF: request source, rule actions, hostname, normalized path, and filtering outcome.
- Gateway: route, verified identity at an appropriate level, backend, status, latency, and TLS details.
- Kubernetes: Service, EndpointSlice, Pod, node, NetworkPolicy, and relevant events.
- Application: request ID, verified principal/tenant, authorization decision, and business outcome.
- Dependencies: connection failures, timeouts, retries, and destination audit logs.

Do not log full request bodies or credentials by default. Logs require appropriate retention, access controls, and integrity protection; gateway logs are also sensitive data.

## 14. Diagnosing the Access Path

When clients cannot reach an API, walk through each layer from outside in:

```mermaid
flowchart TD
    A[Client request fails] --> B{DNS resolves accurately?}
    B -- No --> B1[Check DNS records and resolver]
    B -- Yes --> C{Load balancer accepts connection?}
    C -- No --> C1[Check firewall, listener, health checks]
    C -- Yes --> D{TLS handshake succeeds?}
    D -- No --> D1[Check cert, SAN, chain, and TLS policy]
    D -- Yes --> E{Gateway route matches?}
    E -- No --> E1[Check host/path/HTTPRoute/Ingress]
    E -- Yes --> F{AuthN/AuthZ passes?}
    F -- No --> F1[Check token, issuer, audience, policy]
    F -- Yes --> G{Service has Ready endpoints?}
    G -- No --> G1[Check selector, Pod readiness, EndpointSlice]
    G -- Yes --> H{NetworkPolicy permits?}
    H -- No --> H1[Check ingress/egress policies and CNI]
    H -- Yes --> I[Check application and dependencies]
```

Useful commands:

```bash
# Check Services and endpoints
kubectl get svc -n production
kubectl get endpointslices -n production

# Check Ingress/Gateway API if corresponding CRDs are installed
kubectl get ingress -A
kubectl get gateway,httproute -A

# Inspect route details and listener conditions
kubectl describe ingress public-api -n production
kubectl describe gateway public-gateway -n production
kubectl describe httproute orders-route -n production

# View NetworkPolicies in the namespace
kubectl get networkpolicy -n production
kubectl describe networkpolicy allow-orders-from-gateway -n production

# Check Pod labels, readiness, and nodes
kubectl get pods -n production -o wide --show-labels
kubectl describe pod <pod-name> -n production

# Test DNS and HTTPS from an appropriate client
nslookup api.example.com
curl -v https://api.example.com/orders/health
openssl s_client -connect api.example.com:443 -servername api.example.com
```

`kubectl get gateway,httproute` works only if Gateway API CRDs are installed. On managed clusters or specialized controllers, load balancer status and gateway logs may need to be checked via the provider's dashboard/telemetry.

If requests succeed from a debug Pod yet fail from the Internet, focus on DNS, firewalls, load balancers, TLS, and the gateway. If the gateway reaches the backend yet clients receive 503, inspect EndpointSlices, readiness, NetworkPolicy, and upstream logs. If only specific users receive 403, check token claims, tenant mapping, and authorization policies rather than loosening firewall rules.

## 15. Common Security Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Exposing every Service as LoadBalancer | Increases attack surface and bypasses gateway | Expose only the gateway publicly; keep backends `ClusterIP` |
| Using TLS only at edge while backends use HTTP over untrusted networks | Internal traffic can be sniffed | Use TLS re-encryption or mTLS where needed |
| Trusting client-sent `X-User` headers | Identity spoofing | Strip external headers at the gateway and forward only verified claims |
| Gateway authenticates while app skips authorization | Users access other tenants' data | Enforce resource-level authorization in the application |
| Allowing every Pod to call every Pod | Lateral movement when one workload is compromised | Default-deny and allow by workload/port |
| Default-deny egress while forgetting DNS | Pods fail to resolve Services/dependencies | Add DNS rules matching the actual resolver |
| Treating NetworkPolicy like a WAF | Cannot filter URLs, JWTs, or HTTP payloads | Pair with gateway/WAF and application authorization |
| Treating `ExternalName` like a firewall | DNS alias does not control connectivity | Use egress policies, proxies, or firewalls |
| Allowing Pods unrestricted access to metadata services | SSRF can steal cloud credentials | Restrict egress and protect metadata endpoints |
| Logging Authorization headers in access logs | Exposes tokens and sessions | Redact headers and restrict log access |
| Letting app teams broadly edit Gateway/Ingress policies | Creates public routes or drops controls | Separate platform and application RBAC permissions |
| Failing to test direct backend endpoints | Gateway bypass paths may remain | Enforce NetworkPolicy allowing backends only from gateway sources |

## 16. Design and Verification Workflow

1. **Inventory public endpoints:** hostnames, paths, methods, owners, and served data.
2. **Map the request path:** DNS, edge, load balancer, Gateway/Ingress, Service, Pod, and dependencies.
3. **Choose exposure:** only the gateway should be public; backends use `ClusterIP` or appropriate private endpoints.
4. **Design TLS:** define termination, re-encryption, mTLS, CAs, certificate rotation, and trust stores.
5. **Design AuthN/AuthZ:** OIDC/JWT or suitable mechanism; enforce business authorization in backends.
6. **Segment the network:** default-deny ingress/egress; open exact sources, destinations, and ports; verify CNI enforcement.
7. **Protect egress:** allowlist dependencies, use proxies/gateways, and block SSRF paths to sensitive networks.
8. **Harden the gateway:** RBAC, admin endpoints, request limits, rate limits, WAF, and controller updates.
9. **Enable observability:** request IDs, redacted access logs, metrics, traces, and audits.
10. **Test bypass paths:** attempt direct backend access, header spoofing, wrong-audience tokens, expired certificates, and disallowed egress.
11. **Run incident drills:** revoke tokens/certs, update policies, roll back routes, and restore the gateway.

## 17. Self-Check Questions

1. Why should backend Services generally remain `ClusterIP` when a public gateway is present?
2. How does an `Ingress` resource differ in role from an Ingress Controller?
3. How does Gateway API separate responsibilities between `Gateway` and `HTTPRoute`?
4. How does TLS termination differ from TLS re-encryption and mTLS?
5. Why is token verification at the gateway insufficient to protect business data?
6. Why should backends never trust client-supplied identity headers?
7. Which rules must accompany `NetworkPolicy` default-deny ingress/egress so applications continue operating?
8. Why doesn't `NetworkPolicy` replace a WAF or HTTP authorization?
9. How do egress controls mitigate SSRF risks?
10. When an Internet request fails, in what order should the layers be inspected?

Protecting internal services requires continuous control from the public entry point down to Pods and dependencies. The gateway routes requests and enforces edge policies; TLS protects data in transit; authentication verifies callers; authorization governs business access; NetworkPolicy bounds network connectivity; and egress controls reduce lateral movement and SSRF. When each layer has clear boundaries, backends accept traffic only from authorized sources, and requests are traceable end to end, unauthorized access risks drop significantly.
