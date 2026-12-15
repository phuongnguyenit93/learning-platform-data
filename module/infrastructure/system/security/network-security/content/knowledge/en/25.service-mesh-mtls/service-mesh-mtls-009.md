# Ingress Gateways and Public Exposure

An **ingress gateway** is the entry point accepting traffic **entering from outside** into a service system, typically listening on public ports, selecting backends by hostname/path, handling TLS, forwarding requests, and logging. In a **service mesh** architecture, the gateway can also be a workload or proxy integrated with the mesh control plane to apply routing policies, workload identities, and **mutual TLS (mTLS)** on internal hops.

**Public exposure** describes all ways a resource can be reached from public networks or networks outside the same trust boundary. A properly designed public load balancer can be a legitimate entry point. Conversely, a **`NodePort`, `LoadBalancer`, public IPv6 listener, origin IP, partner VPN/peering path, or legacy route** can create **unintended entry paths** that bypass WAFs, gateways, or authentication policies.

For instance, an enterprise wants to publish an orders API at **`https://api.example.test/orders`**. Clients send HTTPS to a public load balancer, traffic reaches the mesh ingress gateway, the gateway applies routing and configured checks, and then forwards to the Orders API. If the mesh uses mTLS between the gateway and Orders, workload identity and channel security are protected on that hop. However, that **does not prove the Internet client was authenticated** or **which orders may be viewed**. Furthermore, if the Orders API still has its own public `LoadBalancer`, clients can hit the backend directly without passing through the gateway.

Within the **Service mesh and mTLS** chapter of the **SECURITY_NETWORK_SECURITY** module, ingress gateways connect directly to TLS/PKI security, API authorization, network segmentation, firewalls/WAFs, VPNs, DNS, IDS/IPS, and cloud security. This lesson helps you **map exact paths, pinpoint real enforcement points, limit public exposure, and prove via tests that bypass flows are blocked**.

> **Core principle:** **A protected gateway does not mean all backends are reachable only via that gateway.** To make the boundary truly secure, control **exposure, routing, TLS, identity, authorization, and network reachability** across every possible path into the system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **mesh ingress gateways**, Kubernetes **`LoadBalancer`/`NodePort` Services**, **Ingress controllers**, **Gateway API**, **API gateways**, **WAFs**, and **egress gateways**.
2. Analyze trust boundaries along **`Internet/client → CDN/WAF/LB → ingress gateway → mesh workload → data`**.
3. Understand differences between **TLS termination, TLS passthrough, TLS origination/re-encryption**, and **mTLS** across hops.
4. Design **public hostnames, SNI/Host routing, certificate lifecycles**, backend protection, and host/path allowlists.
5. Apply Kubernetes Gateway API concepts—**`GatewayClass`, `Gateway`, `HTTPRoute`, `listener`, `allowedRoutes`, `backendRefs`, `ReferenceGrant`**—within their proper scope.
6. Explain **gateway-to-workload mesh mTLS** and why it cannot be equated with **client-to-gateway mTLS**.
7. Apply **authentication and authorization** at gateways/backends, JWT issuer/audience/scope, workload identity, and least privilege.
8. Preserve **client IP provenance** via trusted proxy chains and prevent spoofed forwarded headers.
9. Detect **bypasses via backend public IPs, NodePorts, alternate LoadBalancers, IPv6, DNS, or hybrid routes**.
10. Design **NetworkPolicy/cloud firewalls, WAF/DDoS, logging, HA, IaC, incident runbooks**, and positive/negative test suites.

## 2. Ingress, Egress, and Commonly Confused Gateway Types

| Term | General function | Security notes |
| --- | --- | --- |
| **Ingress gateway (mesh)** | Proxy accepting external traffic into routed mesh workloads | Can integrate mTLS, route policies, telemetry; features depend on product |
| **Egress gateway (mesh)** | Intermediary point for traffic leaving the mesh to external networks/services | Does not control all egress automatically if bypass paths exist |
| **Kubernetes Ingress resource** | Older API for HTTP(S) routing when backed by an Ingress controller | Does nothing without a controller processing it |
| **Kubernetes Gateway API** | Standardized resource family separating infra and traffic routing roles | Needs a specific Gateway controller; not automatically a service mesh |
| **Ingress controller** | Implements edge proxy/routing for Ingress or equivalents | Products vary in behaviors and custom CRDs |
| **Cloud LoadBalancer Service** | Exposes or load-balances traffic per cloud/controller mechanics | Can allocate external IPs and public listeners |
| **NodePort Service** | Exposes Service ports on node networking per implementation | Can create alternate ingress paths; check node firewalls |
| **API gateway** | Routing, rate limiting, API authentication, transformations, governance | Can stand alone or pair with a mesh gateway |
| **WAF** | Inspects HTTP(S) where requests are readable | Cannot protect arbitrary TCP/UDP or backend bypasses |

### 2.1. No mandatory one-to-one mapping

A system might run a single data-plane proxy delivering **Ingress Gateway + API Gateway + WAF-like features**, or separate components. Likewise, a Kubernetes Gateway API controller may configure a **mesh gateway proxy** in one setup and a cloud load balancer in another.

**Never infer from a Gateway resource's name that it supports JWT auth, WAF, mTLS, gRPC, IP filtering, or access logging.** Verify the controller, version, policy extensions, and enabled features.

### 2.2. Public exposure is a property of paths

A backend using Service type **`ClusterIP`** does not create an Internet endpoint like an external `LoadBalancer`, yet it may remain reachable from multiple sources via:

- Other Pods in the cluster under broad NetworkPolicies.
- Another NodePort/Ingress/LoadBalancer pointing at the backend.
- VPN, private interconnects, peering, or bastion paths.
- `port-forward` via Kubernetes API permissions.
- Host-networked workloads or internal admin ports.

Distinguish **public Internet exposure**, **private-but-broad reachability**, and **privileged administrative access**. A private endpoint is not automatically safe against compromised internal sources.

## 3. Typical Flow: From Internet Client into the Service Mesh

~~~mermaid
flowchart TB
    U["Internet client"] -->|"HTTPS / TLS"| EDGE["DNS → CDN/WAF/DDoS protection (if used)"]
    EDGE -->|"Approved LB listener"| LB["Cloud LoadBalancer / reverse proxy"]
    LB -->|"TLS passthrough or TLS from LB to gateway"| GW["Mesh Ingress Gateway"]
    GW -->|"Internal mesh transport: mTLS if configured/enforced"| ORD["Orders workload / sidecar or ambient"]
    ORD -->|"Service auth + app authorization"| DB[("Orders data")]
    GW -. "Access/route/TLS logs" .-> SIEM["Security observability"]
    ORD -. "Application policy/audit" .-> SIEM
    LB -. "Exposure/LB logs" .-> SIEM
    BY["Unapproved direct LB / NodePort / IPv6"] -. "Must block bypass path" .-> ORD
~~~

This path is a **logical model**. Exact TLS termination points and mesh mTLS mechanics vary by platform. If a CDN/LB terminates TLS, downstream hops must **authenticate upstreams with TLS or approved protection**; never label plaintext downstream hops "end-to-end encryption."

### 3.1. Decision points

| Hop | Questions to answer | Verification evidence |
| --- | --- | --- |
| DNS → public edge | Which IPs (`A`/`AAAA`) does the domain return, and do old origins exist? | DNS/asset inventory, IPv4/IPv6 reachability |
| Internet → CDN/LB | Which ports are public, and which TLS certificate is served? | Cloud listeners, certificate checks |
| CDN/LB → gateway | Where does TLS terminate, which proxies are trusted, how is source IP preserved? | Configs, TLS validation, trusted proxy settings |
| Gateway listener → route | Which Host/SNI/paths match, and are unknown routes rejected? | Gateway status, access logs, negative routes |
| Gateway → backend | Which backend, port, and TLS/mTLS identity are used? | Mesh config, workload cert identity, telemetry |
| Backend → data | Which caller/tenant/object is authorized? | API authorization, database policies/audits |
| Side paths | Are there public Services, NodePorts, IPv6, peering, or `port-forward`? | Inventory and bounded negative tests |

### 3.2. Gateways are entry points, not universal permission granters

A gateway can validate access tokens or TLS client certs, yet the Orders API still decides **whether the caller may read order 42 of tenant A**. **Network reachability**, **workload authentication**, and **business authorization** remain distinct layers.

## 4. Public Exposure: Classification and Inventory

### 4.1. Assets to review

1. **Public DNS records:** `A`/`AAAA`/`CNAME` for active hostnames and old aliases.
2. **Cloud external LoadBalancers:** public IPv4/IPv6 addresses, listeners, target groups, health endpoints.
3. **Kubernetes Services:** `LoadBalancer`, `NodePort`, `ExternalIPs`, and related annotations.
4. **Ingress/Gateway routes:** hostnames, path rules, listener ports, TLS settings.
5. **Node public interfaces:** `hostNetwork`, `hostPort`, kube-proxy/CNI NodePort paths.
6. **Origins outside CDN/WAF:** alternate hostnames, stale load balancers, direct public addresses.
7. **Cross-cluster/region:** failover, disaster recovery, and unretired test endpoints.
8. **VPN/partner/peering:** non-public sources carrying lower trust than the internal mesh.
9. **Management surfaces:** admin endpoints, dashboards, metrics, debug, and control-plane access.
10. **Cloud firewalls/NetworkPolicy:** sources, destinations, IPv4/IPv6, rule priorities, and policy attachment scope.

### 4.2. Classifying exposure by intent

| Asset | Intended access level | Conditions |
| --- | --- | --- |
| Public gateway listener TCP 443 | Published | TLS, routing, risk-appropriate WAF/DDoS, auth |
| Gateway management/admin port | Non-public | Private control plane, RBAC/MFA/PAM |
| Orders API backend port | Only from approved gateway/mesh sources | Network segmentation, mTLS, API auth |
| Database | Only from required workloads | NetworkPolicy, DB TLS/authZ, non-public |
| Health endpoint | Scoped strictly to LB/monitoring needs | Minimal data, source, and port limits |
| Staging/test gateway | Non-public unless approved | Separate auth, never cross-wired to production |
| Mesh telemetry/control plane | Protected management paths | RBAC, cert/secret governance, network policies |

**Not every listener bound to `0.0.0.0/0` or `::/0` is a bug**: a public gateway must receive external traffic. What matters is **what is exposed, on which ports, under which policies, from which sources, and whether backends have bypass paths**.

### 4.3. Why "no public IP on the Pod" is insufficient

A Pod without a public IP can still be exposed via **`Service LoadBalancer`/`NodePort`** on nodes or cloud LBs. A `ClusterIP` backend Service can also be proxied via another route. Confirming non-public status requires checking the **entire ingress graph**, not just Pod IP attributes.

## 5. TLS Boundaries: Termination, Passthrough, and Re-Encryption

TLS protects data across **a specific connection**. Multi-proxy architectures often involve **independent TLS sessions**, terminating at different points.

### 5.1. TLS termination at the ingress gateway

Clients open a TLS connection to the gateway (directly or through a passthrough LB). The gateway holds the server-name certificate/key, decrypts HTTP, applies routing/auth/rate limits per features, and opens a **separate upstream connection** to the backend.

~~~text
Internet client == HTTPS/TLS ==> Ingress gateway == TLS/mTLS or other channel ==> Backend
                       TLS session #1                   TLS session #2
~~~

These are **two independent sessions**. Design TLS/mTLS for the gateway→backend hop rather than assuming gateway TLS termination encrypts downstream segments automatically.

### 5.2. TLS passthrough

In **TLS passthrough**, the gateway/LB forwards TLS traffic without decrypting application content. Implementations may route using **SNI or available connection properties**.

Limits:

- The proxy cannot read full **HTTP paths, headers, or request bodies** inside passed-through TLS.
- You cannot rely on **JWT header checks, HTTP WAFs, or HTTP method/path rules** at a non-decrypting proxy.
- **Certificates and TLS endpoint identities** belong directly to the terminating backend.
- TLS passthrough **does not create mTLS between gateway and backend**, since the gateway is not a TLS peer of that session.
- Newer encrypted metadata extensions or protocol quirks can limit SNI-based routing depending on support.

### 5.3. TLS origination / re-encryption

A proxy may receive HTTP/TLS from a client, then **originate a fresh TLS session to the upstream**, verifying upstream certificates/identities. Inside a mesh, the internal hop can use **workload mTLS** when the gateway joins the mesh and policies align.

**Never use "TLS re-encryption" as an excuse to disable hostname/certificate verification.** Gateways must trust exact CAs/trust domains, validate names or workload identities, and rotate certificates.

### 5.4. Comparison

| Mode | Who terminates client-facing TLS? | Does gateway read HTTP? | Mandatory extra controls |
| --- | --- | --- | --- |
| **Gateway TLS termination** | Gateway | Yes, for matching protocols | Auth, WAF/L7 if used, upstream TLS/mTLS |
| **LB TLS termination → gateway HTTPS** | LB first; gateway runs separate TLS session | Gateway reads HTTP after second termination | Verify upstream LB→gateway, trusted proxy chain |
| **TLS passthrough** | Destination backend | Gateway passthrough does not read HTTP | Backend TLS/auth, limited SNI routing |
| **Client→gateway mTLS** | Gateway, verifying client cert | Yes, post-termination | Client CA/identity binding, API authZ |
| **Gateway→mesh mTLS** | Gateway and mesh endpoint/proxy are TLS peers | Gateway may have read request earlier | Separate mesh identity, policy, and authorization |

## 6. mTLS: Distinguishing Client–Gateway vs. Gateway–Workload

**Mutual TLS (mTLS)** requires both TLS peers to verify each other's certificate identity against trust policies, unlike one-way TLS where only the client verifies the server. Inside service meshes, internal mTLS usually relies on **workload certificates** and service identities managed by the mesh CA/identity plane.

### 6.1. Internet caller mTLS

When partner APIs mandate **client certificates**, the gateway can enforce **client certificate authentication** on public listeners. The gateway needs:

1. A server certificate matching the public hostname.
2. Trust anchors for authorized client certs.
3. Certificate chain, validity, profile, and client-identity mapping checks.
4. Revocation/rotation management per product and policy.
5. Mapping client identity to granular rights, rather than letting every valid cert call every API.

Many Internet apps use **TLS server auth + OAuth/OIDC/JWT** instead of client-cert mTLS. No single pattern fits all clients.

### 6.2. Gateway-to-backend mTLS

Inside a mesh, the ingress gateway sends traffic to backends over **mesh-managed mTLS**. The backend/sidecar or dataplane validates the **gateway's workload principal** or trust-domain-compatible identity.

**`STRICT` mTLS** on the backend—when supported and enforced—requires inbound mesh connections to authenticate via mTLS. Still:

- It **does not authenticate Internet end users**.
- It **does not ensure requests come solely from one specific ingress gateway** if other workloads hold valid mesh certs and policy does not restrict callers.
- It **does not grant read/write data permissions**.
- It **does not replace cloud firewalls/NetworkPolicy** on unmeshed paths or during deployment gaps.

### 6.3. Example of two distinct principals

~~~text
External client identity:
  - Partner client certificate (if used), or
  - Verified user/workload access token at gateway/API.

Internal mesh peer identity:
  - Ingress gateway mesh workload identity, e.g.:
    spiffe://cluster.example.test/ns/edge/sa/public-ingress
  - Orders API mesh workload identity, e.g.:
    spiffe://cluster.example.test/ns/payments/sa/orders-api
~~~

These two identities serve distinct purposes. **The gateway's workload identity never represents Internet users**; forward user context only via **authenticated, backend-trusted controlled mechanisms**, or have the backend validate user credentials directly.

### 6.4. Trust domains and multi-cluster

Across multiple clusters/regions, inspect **trust domains, mesh CA/cert chains, federated identities, gateway peering, and cross-cluster policies**. Identical namespace/service account names **do not automatically carry equal trust levels** across clusters.

## 7. Certificate Lifecycle and TLS Operations

An ingress gateway may depend on several certificate classes:

| Type | Used for | Owner / control point |
| --- | --- | --- |
| **Public server certificate** | Public HTTPS hostname accessed by clients | Gateway/edge operator, DNS ownership, CA issuance |
| **External client certificate** | Client→gateway mTLS where used | Partner/client CA, identity mapping/revocation |
| **Mesh workload certificate** | Gateway→mesh workload mTLS | Mesh identity plane/CA, workload identity |
| **Gateway→external backend certificate** | Upstream calls outside mesh | Backend CA/trust and hostname verification |
| **Gateway admin/control-plane certificate** | Admin or xDS/control plane per product | Mesh/platform ops, rotation, access controls |

### 7.1. Key secrecy and storage

- Permit only approved service accounts/controllers to read **TLS key material**.
- Use proper secret management/KMS/certificate controllers.
- Protect rights to **modify Secrets/certificates**: swapping them can hijack server identity.
- Enable audits on Secret/cert edits, lifetimes, and expiry alerts.
- Never print private keys in logs, CI output, or tickets.

### 7.2. Relayed TLS is not single-session end-to-end

If a CDN terminates TLS and opens a new TLS session to the gateway, data is encrypted **hop by hop**, not in one unbroken TLS session from client to backend. Document **which hop decrypts and who sees plaintext** to satisfy threat models and compliance.

### 7.3. Certificate rotation workflow

1. Inventory certificate expiration dates and hostname SANs.
2. Confirm domain/DNS ownership, issuer, Secret, and gateway listener match.
3. Issue replacements under approved CA/trust profiles.
4. Roll certificates out to the gateway through change control.
5. Test HTTPS/SNI, chains, OCSP/revocation if used, and client compatibility.
6. Monitor post-rollout handshake failures while keeping rollback ready.
7. Retire old credentials per approved lifecycle.

### 7.4. TLS version and cipher policy

Prefer **modern TLS versions** and organization-approved cipher suites, balancing real client compatibility. **Never re-enable legacy SSL/TLS or disable certificate validation** to hide hostname mismatches. HTTP Strict Transport Security (HSTS) suits certain public domains after evaluating **subdomain coverage, preload, and rollback impact** prior to broad rollout.

## 8. Kubernetes Gateway API: Separation of Responsibilities

**Kubernetes Gateway API** defines resources separating infrastructure/gateway operators from route authors. Core objects include:

| Resource | Role | Control point |
| --- | --- | --- |
| **`GatewayClass`** | Picks the controller/implementation providing Gateways | Who can create/approve `GatewayClass`, controller capabilities |
| **`Gateway`** | Declares listeners, ports/protocols/hostnames, cert refs, route attachment | Public exposure, TLS listeners, `allowedRoutes` |
| **`HTTPRoute`** | HTTP routing rules by hostname/matches/`backendRefs` | Route owners, backends, filters, match precedence |
| **`TLSRoute`/`TCPRoute`/`GRPCRoute`** | Protocol-specific route types per controller support | Do not assume all controllers support every type |
| **`ReferenceGrant`** | Permits specific cross-namespace references | Crucial for `backendRefs` pointing across namespaces |
| **`Gateway` status/conditions** | Controller reports whether resources were accepted/programmed | `Accepted`/`Programmed`/`ResolvedRefs` per version/resource |

### 8.1. `Gateway` and `Route` are separate authorization scopes

A **platform** team can own `Gateway`/listeners/TLS, while **app** teams manage `HTTPRoute`s within granted namespaces/hostnames. **`allowedRoutes`** lets `Gateway` owners limit which routes attach to listeners.

**`allowedRoutes` does not replace HTTP request authentication/authorization.** It is a **control-plane configuration boundary**.

### 8.2. Cross-namespace backend references

When an `HTTPRoute` targets a Service in **another namespace**, many setups require a **`ReferenceGrant` in the target namespace** allowing that exact reference. Never treat cross-namespace references as an implicit right for every route author.

**`ReferenceGrant` is not a firewall and grants no user permission to read data.** It permits only a configuration reference between resources under Gateway API rules.

### 8.3. Gateway API does not automatically enable mesh mTLS

A `Gateway` with an **HTTPS listener** defines only the client-facing side. Whether **Gateway→backend** uses TLS/mTLS depends on the controller, backend TLS settings, mesh enrollment, and policies. **Never assume Gateway API HTTPS automatically enforces mTLS to backend Pods.**

## 9. Gateway API Example: HTTPS Listener and Cross-Namespace Route

Suppose the platform team owns `Gateway`s in namespace **`edge`**, while Orders API is Kubernetes Service **`orders-api`** in namespace **`payments`**, serving HTTP on Service port 8080. The Gateway controller is installed and supports **HTTPS listeners, `HTTPRoute`, and cross-namespace backend refs**. These three manifests illustrate **Gateway API structure**, not a complete production config guaranteed on all controllers.

~~~yaml
# 1) Gateway in edge namespace. GatewayClass and Secret must exist.
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-api-gateway
  namespace: edge
spec:
  gatewayClassName: approved-gateway-class
  listeners:
    - name: public-https
      hostname: api.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: public-api-tls
      allowedRoutes:
        namespaces:
          from: Same
---
# 2) HTTPRoute in the same edge namespace as the Gateway.
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-public-route
  namespace: edge
spec:
  parentRefs:
    - name: public-api-gateway
      sectionName: public-https
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
      backendRefs:
        - name: orders-api
          namespace: payments
          port: 8080
---
# 3) Backend namespace permits the edge route to reference this Service.
apiVersion: gateway.networking.k8s.io/v1
kind: ReferenceGrant
metadata:
  name: permit-edge-orders-route
  namespace: payments
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: edge
  to:
    - group: ""
      kind: Service
      name: orders-api
~~~

### 9.1. Security meaning of each part

- **`GatewayClass`** selects the approved controller; **`approved-gateway-class`** is a placeholder.
- **`Gateway` listener** accepts HTTPS on 443 for **`api.example.test`**, referencing the TLS Secret in **`edge`**.
- **`allowedRoutes.namespaces.from: Same`** allows only routes in **`edge`** to attach to this listener in this example.
- **`HTTPRoute`** constrains host and PathPrefix **`/orders`**, forwarding to the Service in `payments`.
- **`ReferenceGrant`** in **`payments`** lets `HTTPRoute`s from `edge` reference Service **`orders-api`**; **it does not authenticate HTTP clients**.
- **`HTTPRoute`** does not rewrite paths automatically; backends still receive **`/orders`** unless explicit rewrite filters/controller features are added.

### 9.2. What is still missing before deployment

1. Operational **`GatewayClass`/controller** provisioning and routing the load balancer properly.
2. Valid **`public-api-tls` Secret** for the hostname with protected private keys.
3. **`orders-api` Service** in `payments` actively serving port 8080 with ready endpoints.
4. **Routing/firewalls/NetworkPolicy** permitting the exact Gateway workload to reach backends.
5. **Mesh enrollment and mTLS** on the backend hop if required; the Gateway API manifests above **do not configure backend mTLS**.
6. **Authentication/authorization, rate limiting, WAF, and logging** per product and threat model.
7. Verification of **`Gateway`/`HTTPRoute`/`ReferenceGrant` status conditions**, not merely `apply` success.
8. **Cloud network exposure** restricted to intended listeners, eliminating public backends/alternate LBs.

### 9.3. Cross-namespace route attachment vs. backend reference

In the example, the `HTTPRoute` lives in **`edge`**, matching the Gateway listener's **`Same` namespace** attachment rule. Even after attaching successfully, its backend Service sits in **`payments`**, requiring a **`ReferenceGrant` in `payments`**. These are **two distinct governance decisions**:

| Decision | Who controls it? | Relevant fields |
| --- | --- | --- |
| May the route attach to the gateway listener? | Gateway owner via `allowedRoutes` | `HTTPRoute` namespace/kind/hostname/listener |
| May the route reference a cross-namespace Service? | Target resource owner via `ReferenceGrant` | Source kind/namespace, target kind/name |
| Is the HTTP client allowed to call the operation? | Gateway/API auth policy | JWT, client cert, user/workload context |
| May the gateway connect to the backend? | NetworkPolicy + mesh policy | Gateway workload identity, port, mTLS |
| Does the caller have rights to the object? | Application/backend | Tenant, owner, business rules |

### 9.4. `ReferenceGrant` does not imply permanent privilege transfer

A valid `ReferenceGrant` lets the controller accept the scoped reference, while rights to **edit `Route`, `Gateway`, `Service`, and `Secret` objects** still rely on RBAC/admission. If a route author can freely alter hosts/paths on a shared Gateway, they can collide with or hijack another team's routes. Enforce **route ownership, hostname policies, and code reviews**.

## 10. Mesh mTLS and Backend Workload Authorization

When the gateway participates in a service mesh, mTLS and service-to-service policies apply. Still, **the gateway's mesh identity, external user identity, and network source IP** are three separate signals.

### 10.1. Istio example enforcing mTLS at the backend

In a properly installed **Istio** environment, backend **`orders-api`** in `payments` can require **`STRICT` mTLS** and restrict peer principals. These manifests are **Istio-specific examples**, non-portable to other meshes and requiring checks against CRD/version, mesh enrollment, and real workload identities.

~~~yaml
# Precondition: selected Orders Pods are enrolled in mesh and policy is supported.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-require-mtls
  namespace: payments
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: STRICT
---
# Allow only the verified ingress gateway principal to call app port.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-from-approved-gateway
  namespace: payments
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/edge/sa/approved-ingress-gateway
      to:
        - operation:
            ports:
              - "8080"
~~~

**Verify before using:**

- Replace **`cluster.local`**, namespace, and service account with the **real principal** for your mesh trust domain; never guess from Pod names.
- The gateway workload must genuinely **participate in the mesh** and establish mTLS with Orders; otherwise policy blocks valid flows.
- **`PeerAuthentication STRICT`** and **`AuthorizationPolicy ALLOW`** have Istio-specific scopes, precedence, exceptions, and interactions; audit **all policies** at the backend, not one manifest alone.
- `ALLOW` on port 8080 **does not verify Internet users or object ownership**; Orders must still enforce JWT/API authorization.
- **Istio APIs and enforcement differ across sidecar/ambient modes**; test the live gateway→workload path.

### 10.2. `STRICT` mTLS protects only one layer

When a mesh mandates `STRICT` mTLS yet hosts both **a public API gateway and other meshed workloads** with valid certs, requiring mTLS alone cannot restrict which callers connect. **Workload-principal `AuthorizationPolicy`** or equivalent dictates **which gateways/services** may invoke the backend.

To curb lateral movement, combine:

1. **NetworkPolicy** allowing only intended network paths.
2. **mTLS** authenticating workload peers.
3. **Mesh `AuthorizationPolicy`** restricting supported workload principals/ports/operations.
4. **API authorization** validating external tokens and resource rights.

### 10.3. Gateway→backend mTLS may not engage automatically

Some meshes provide **auto-mTLS** between enrolled workloads. Never assume every gateway proxy or Gateway API controller **always** uses mesh mTLS automatically. Verify:

- Does the gateway Pod/ServiceAccount hold a mesh identity?
- Is the destination workload protected by the mesh data plane?
- What is the effective inbound mTLS state (`STRICT`/`PERMISSIVE`/`DISABLE`)?
- Does outbound traffic from the gateway set up the expected TLS peer and upstream checks?
- Does flow/telemetry evidence confirm **actual mTLS**, not merely TCP 200?

## 11. Host, SNI, `:authority`, and Request Routing

Public gateways commonly route by hostname and path. These arrive across protocol layers:

- **TLS SNI**: server name announced by the client during handshake, when sent and visible.
- **HTTP/1.1 `Host`**: target hostname in the HTTP request.
- **HTTP/2/3 `:authority`**: pseudo-header holding the HTTP request's authority.
- **Gateway listener `hostname`/`HTTPRoute hostnames`**: configured allowlists.

### 11.1. SNI and `Host` do not always match

A client can craft requests where TLS SNI, HTTP `Host`, and URL authority disagree. **Gateways need mismatch policies** per product capability: reject unapproved hosts, route accurately, and never send traffic to over-privileged default backends.

**A client-supplied hostname is never proof of tenant authorization.** Having `Host: tenant-a` never permits an API to skip authentication/tenant membership checks.

### 11.2. Broad default routes are dangerous

A gateway permitting **wildcard hosts** or catch-all paths forwarding to admin backends can expose unapproved endpoints. Enforce:

- Explicit **approved hostnames**.
- Constrained **route matches** and authorized backends.
- Safe rejection for **no-route/unknown-host** cases.
- No **catch-all routes** reaching sensitive management/backends.
- Checking route precedence and wildcard rules on your actual controller.

### 11.3. Path normalization and rewrites

Proxies and backends may parse URL encoding, slashes, dot segments, case, or HTTP syntax differently. If a gateway permits one path form while the backend normalizes differently, **authorization/path confusion** arises.

Controls:

1. Enable supported **canonical routing behavior**.
2. Audit path rewrite/redirect filters alongside backend routes.
3. Reject malformed requests or parser ambiguities per policy.
4. Never rely solely on gateway routes to block **admin operations**; backends must still enforce permissions.
5. Test valid path variants in **authorized labs**, never probing production aggressively.

### 11.4. Wildcard certificates do not authorize wildcard routes

A **`*.example.test`** cert (properly issued and trusted) can serve matching subdomains, yet does not grant every `HTTPRoute` attachment to the Gateway or let tenants share backends. Route ownership, cert ownership, secrets access, and backend authorization stay independent.

## 12. Authentication/Authorization at Gateway and Backend

### 12.1. External authentication

A gateway or API gateway can validate:

- OAuth 2.0 **access tokens** (JWT or opaque) for exact issuer and audience.
- Rejecting ID tokens/refresh tokens when misused as access tokens.
- Partner client certificates when mTLS is used.
- API keys under proper key management policies if supported.
- Web app sessions/cookies with CSRF, `SameSite`, and origin protections.

**Never equate a successful TLS handshake with "user logged in."** Server-auth TLS verifies only the destination to the client; client mTLS verifies client certs yet still requires endpoint/permission authorization.

### 12.2. JWT: audience and scope must be verified

Simulated access token example:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "https://orders.api.example.test",
  "sub": "user-0042",
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "exp": 1795863000
}
~~~

This is **not a signed JWT**. For JWTs, gateways/backends must use validation libraries verifying signatures, allowed algorithms/keys, issuer, token type/profile, audience, and timestamps per standards; opaque tokens require trusted AS introspection.

Even a token with **`aud=Orders`** and **`orders.read`** does not let `user-0042` read another tenant's orders. **Application object-level authorization** remains mandatory.

### 12.3. Multi-layer authorization logic

~~~text
allow_request =
    allowed_public_listener_and_host_route
    AND trusted_client_authentication_if_required
    AND valid_access_token_for_target_api_if_required
    AND required_scope_or_operation_permission
    AND gateway_is_allowed_to_reach_backend
    AND backend_authenticates_or_trusts_user_context_safely
    AND user_or_workload_has_resource_and_tenant_permission
~~~

This is **defensive logic**, not a concrete rule engine. Public endpoints requiring no user token still need explicit policy scoping so exceptions never bleed into admin/data operations.

### 12.4. Gateway authentication does not replace backend checks

Typical responsibility split:

| Layer | Responsibility |
| --- | --- |
| **Edge/gateway** | Route checks, coarse-grained authN, rate limits, routing |
| **Mesh/workload** | Service peer authN, restricting backend callers |
| **Application/backend** | Operations, user/tenant, object ownership, state, business rules |

If the backend receives auth context via headers like **`X-Verified-User`** or **`X-Verified-Scopes`**, the gateway must **strip untrusted client headers and overwrite them from verified data**; backends must accept those headers only over authenticated gateway channels—or better yet, verify credentials/signed context directly.

### 12.5. JWTs at the gateway vs. inside the mesh

Meshes can attach JWT validation to workload or gateway proxies, yet where validation occurs and which policies apply must be explicit. Never enable JWT validation without a pairing **authorization policy**, or assume a **JWT valid for API A** works on API B.

## 13. Trusted Proxy Chains and Client IP Provenance

When traffic flows **`CDN → cloud LB → ingress gateway → backend`**, the IP observed at each hop may be the preceding proxy rather than the Internet client.

### 13.1. Relevant headers and mechanisms

- **`X-Forwarded-For`**: address list appended by proxies.
- **`Forwarded`**: standardized HTTP header carrying client/proxy metadata per spec.
- **`X-Forwarded-Proto`/`Host`**: scheme/host asserted by proxies.
- **PROXY protocol**: pre-application mechanism carrying connection metadata across supporting hops.

**Any client-sent header can be spoofed** unless trusted edge points strip or sanitize it properly.

### 13.2. Establishing trust boundaries

1. Identify **trusted proxy/LB CIDRs and identities**.
2. Configure the gateway to trust forwarded metadata **only from valid downstream proxy hops**.
3. Strip/overwrite untrusted source headers at the approved edge.
4. Configure exact trusted hop counts and header parsing order per proxy implementation.
5. Block clients from sending spoofed gateway metadata directly to backends.
6. With PROXY protocol, both listener and upstream must agree; never expose PROXY protocol listeners openly to the Internet.

### 13.3. Never treat IP as user identity

A public IP may belong to NAT/corporate proxies serving many users. IP allowlists and geo/rate controls help manage risk, yet **never replace JWTs, client mTLS, or user/tenant authorization**.

### 13.4. Spoofed scheme/host risks

If a backend trusts client-supplied **`X-Forwarded-Proto=https`** or **`X-Forwarded-Host`**, it can generate malicious redirects/callback URLs, misconfigure cookie flags, or make unsafe tenant decisions. Trust forwarded headers **only when normalized by authoritative proxies**, paired with hostname/callback allowlists.

## 14. WAF, DDoS, Rate Limiting, and Gateway Capacity

### 14.1. Defensive layers are not interchangeable

| Risk | Appropriate layer | Limitation |
| --- | --- | --- |
| Volumetric DDoS on public IP | Cloud/edge DDoS mitigation, upstream capacity | Does not fix business logic flaws |
| Anomalous HTTP requests | WAF where HTTP is readable | Blind to payloads under TLS passthrough |
| API request spikes | Rate limits/quotas by identity/client/route | Does not replace object authorization |
| Bots/scraping | Edge/app abuse controls, identity/risk scoring | False positives possible |
| TLS handshake exhaustion | TLS limits, L4/edge capacity, DDoS defense | Must account for valid client traffic |
| Gateway compromise | Hardening, least privilege, patching, secret custody | One proxy is never the sole trust boundary |
| Direct database exposure | Cloud firewalls, private endpoints, NetworkPolicy | Public WAFs do not protect DB paths |

### 14.2. WAFs see HTTP only when able to inspect

A CDN WAF inspects HTTP if TLS terminates at the CDN. A mesh gateway running **TLS passthrough** generally cannot read URLs/bodies for L7 policies. If traffic reaches backends **around the WAF/CDN**, those WAF rules never inspect it.

### 14.3. Key rate limiting accurately

Rate limits can key off client ID/JWT subject, API route, verified source IP, or combinations. Relying on **unsanitized `X-Forwarded-For`** lets attackers manipulate bucketing. Relying solely on IP behind corporate NAT unfairly throttles multiple legitimate users together.

For sensitive quotas, distinguish **per-gateway-instance** limits from **distributed/global limits**. Local counters do not hold exact global totals across autoscaled replicas or multiple regions.

### 14.4. Availability and fail modes

Explicitly define:

- If external auth or JWT JWKS caches fail: **fail closed or use bounded valid cached data per policy**, never auto-allowing all.
- If rate-limit services fail: choose fail-open or fail-closed based on sensitivity and customer impact.
- If new WAF/IPS rules cause false positives: keep canarying, alert-only modes, and approved rollbacks.
- If gateway replicas saturate: use HPA/capacity budgets, connection limits, and readiness probes.
- If the control plane pauses briefly: confirm how dataplanes retain verified configs and cert validity.

No single fail mode fits all APIs; **admin/financial endpoints demand stricter failure behavior than public read-only pages**.

## 15. Backend Bypass: Risk When the Mesh Gateway Is Not the Only Path

**Bypass** happens when a caller reaches a backend without traversing intended checkpoints (WAF, API gateway, ingress proxy, or identity layers).

### 15.1. Paths to inspect regularly

1. **`Service` type `LoadBalancer`** created directly for a backend.
2. **`NodePort`** existing where node/cloud firewalls allow unintended sources.
3. **VM/node/Pod external IPs**, `hostPort`, or `hostNetwork`.
4. **Public IPv6 listeners** left open while only IPv4 was locked down.
5. **Legacy/origin LoadBalancers** still active after CDN/gateway migration.
6. **Alternate Ingresses/Gateways** targeting the same Service or endpoints.
7. **Overbroad cross-namespace routes/`ReferenceGrant`s** created out of band.
8. **VPN/peering/partner networks** reaching workloads directly under weak policies.
9. **Pod-to-Pod east–west** calls from compromised reachable workloads.
10. **Kubernetes `port-forward`/exec/debug tunnels** via admin accounts, requiring separate RBAC/admission governance.

### 15.2. Does mesh mTLS stop bypasses?

When a backend enforces **`STRICT` mTLS**, direct external clients lacking valid mesh certificates can be rejected at the mesh dataplane. However, **never rely solely on mTLS** because:

- Backends may expose uncaptured ports or unmeshed Pods.
- Another **in-mesh workload** holds a valid cert yet lacks permission to call this endpoint.
- `hostNetwork`/ambient/sidecar enrollment nuances change dataplane coverage.
- Internet clients might hit another public proxy holding a valid mesh identity and get misrouted.
- Gateway/app-level user authorization remains separately required.

**Verify `STRICT` mTLS + identity allowlists + firewalls/NetworkPolicy + backend authorization**, and test alternate paths.

### 15.3. Defense in depth

| Layer | Control |
| --- | --- |
| Cloud | Allow only public LB/ingress, keep backends private, check IPv4/IPv6 rules |
| Kubernetes | Restrict `NodePort`/`LoadBalancer`/`hostNetwork` Services via admission/policies |
| NetworkPolicy | Only gateway workloads/approved services connect to backends |
| Mesh | `STRICT` mTLS, peer workload identity, and `AuthorizationPolicy` |
| Application | Token validation, scopes/audiences, object/tenant authorization |
| Observability | Route inventory, policy verdicts, backend source identities, API logs |

### 15.4. "Hiding DNS" is not blocking direct access

Omitting public DNS records for a backend lowers casual discovery, yet **never blocks connections by IP, spoofed `Host` header, or public listeners**. Security boundaries belong in **routing/filtering/identity/auth**, never DNS obscurity.

## 16. NetworkPolicy and Firewalls Around the Ingress Gateway

Standard NetworkPolicy restricts traffic **to gateway Pods** and **from the gateway to approved backends** where enforced by the CNI. Cloud firewalls control **public LB/node paths** before traffic hits Pods.

### 16.1. Backend ingress policy example

Assuming the mesh ingress workload carries **`app=public-ingress`** in namespace **`edge`**, and Orders carries **`app=orders-api`** in **`payments`**. An illustrative NetworkPolicy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-only-from-approved-ingress
  namespace: payments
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
              app: public-ingress
      ports:
        - protocol: TCP
          port: 8080
~~~

Both selectors in **the same `from` item** combine with **AND**. Splitting them into two list items makes the rule broader (**OR**). Before applying, verify:

- Does the gateway actually have those Pod labels and namespace?
- Which **source Pod identity/IP** does the sidecar/ambient dataplane present at enforcement?
- Which port do backends/Services use after port translation and sidecar interception?
- Do other NetworkPolicies permit other sources?
- Does the CNI enforce NetworkPolicy across `NodePort`/host/IPv6 paths?
- Are legitimate health checks and telemetry preserved?

**Standard Kubernetes NetworkPolicy is additive allow-based; applicable policies union together.** A narrow policy does not override a broader allow in another policy.

### 16.2. Gateway egress policy

A gateway typically needs to reach:

- Approved backend workloads.
- Cluster DNS if resolving service discovery.
- Mesh control plane or discovery/config services as required.
- Certificate issuance/rotation, telemetry, external auth, and rate-limit services per policy.

**A default-deny egress missing dependencies** lets the gateway complete client TLS while failing backend calls, or breaks cert/config updates. Inventory exact destinations/ports and canary rollouts rather than leaving all-egress open forever.

### 16.3. Cloud firewalls and entry paths

Even with Pod-level NetworkPolicies:

1. Allow only **public LB listener 443** on approved IPs/FQDNs.
2. Lock down node security groups/NSGs on `NodePort`/`hostPort` and admin ports.
3. Confirm origins/backends lack public IPs or alternate non-gateway paths when policy forbids.
4. Verify **IPv6** alongside IPv4.
5. Alert on newly created public Services/LBs and route/firewall edits.

### 16.4. NetworkPolicy scope does not equal mesh policy

NetworkPolicy filters by Pod/namespace/CIDR/port; mesh `AuthorizationPolicy` uses **mTLS service principals** and richer conditions. A Pod keeping matching labels yet running under a different service account might satisfy NetworkPolicy; mTLS principal policies add peer authentication.

## 17. Sidecar Mesh, Ambient Mesh, and Ingress Gateways

Not all service meshes run the same data plane architecture.

### 17.1. Sidecar-based mesh

In the **sidecar** model, apps pair with in-Pod proxies intercepting inbound/outbound traffic per mesh setup. Kubernetes/host networking still delivers reachability, while proxies handle **mTLS, routing, authorization, and telemetry**.

Implications:

- The gateway acts as a **separate proxy workload** managed by the mesh control plane.
- Backend sidecars accept **mTLS from the gateway proxy** per policy.
- If a Pod **lacks a sidecar or skips interception**, mTLS/policy behavior diverges from baseline.
- If apps bind unusual ports or bypass interception, audit **policy coverage**.

### 17.2. Ambient mesh

In **ambient** or sidecarless models, node-level L4 layers handle secure transport and **waypoint proxies** handle L7 features when configured. The ingress gateway remains a separate boundary component receiving external traffic.

Key distinctions:

1. **L4 mesh identity/mTLS** may run in node dataplane components.
2. **HTTP request-level authorization/routing** may require a waypoint or matching L7 proxy.
3. **Peer identities at policy hooks** may differ when gateways route via waypoints vs. node dataplanes.
4. Never assume sidecar-mode policies behave identically in ambient mode.
5. Workload enrollment must show real **enrollment and enforcement** on your deployed version.

### 17.3. Questions to answer before treating the gateway as mesh-integrated

| Question | Evidence |
| --- | --- |
| Under which mode is the gateway mesh-managed? | Deployments, labels, configs, policy status |
| Does the gateway hold a mesh workload identity? | Valid certificates/peer identity telemetry |
| Where do backends enforce mTLS (sidecar/ambient/waypoint)? | Mesh dataplane config and handshake/verdicts |
| Are L4 or L7 policies executing? | Policy attachments, proxy/waypoint telemetry |
| Can traffic bypass interception? | Negative tests via direct Pod IP, Service, host/network paths |
| Are admin/health ports outside the mesh? | Listener inventory and firewall policies |

### 17.4. Never mix external client principals with gateway service principals

When the gateway receives a request from `user A`, the backend may see **mTLS peer = gateway**. To authorize `user A`, the backend needs **separate trustworthy user info**—typically validating an API-scoped access token directly or receiving signed/bound context over a verified channel, never trusting raw client **`X-User-Id`** headers.

## 18. HTTP/1.1, HTTP/2, gRPC, WebSocket, and TCP Ingress

### 18.1. Protocols have distinct capabilities and limits

| Protocol / traffic type | Key gateway considerations |
| --- | --- |
| **HTTP/1.1** | `Host`, path/method, keep-alive, forwarded headers, proxy parser normalization |
| **HTTP/2** | `:authority`, stream multiplexing, per-stream controls, TLS/ALPN usage |
| **gRPC** | HTTP/2 routing, method/service authorization, deadlines, stream handling |
| **WebSocket** | Upgrades/long-lived connections, handshake auth vs. ongoing session auth |
| **HTTP/3/QUIC** | UDP/TLS 1.3 and specific edge/gateway/controller support |
| **Raw TCP** | L4 routing/port controls; blind to HTTP/JWT headers |
| **TLS passthrough** | Routes by SNI or L4 where supported; HTTP auth/WAF disabled at non-terminating proxies |

### 18.2. gRPC authorization

A `Gateway`/`HTTPRoute` may support gRPC or **`GRPCRoute`** depending on controller. For streaming RPCs, examine **per-request vs. per-stream authorization**, deadlines, retries, and terminating long streams if credentials/roles are revoked.

Do not assume HTTP method/path policies map verbatim onto gRPC services/methods. gRPC backends still need business identity and permission checks.

### 18.3. WebSockets and long-lived connections

Gateways can inspect the initial upgrade handshake, yet once open, streams carry many messages with varying privileges. For sensitive WebSocket commands, design **per-message/per-operation authorization** in the application. TLS and gateway handshakes do not suffice.

### 18.4. TCP passthrough and mTLS

With raw TCP or TLS passthrough, gateways typically route/filter on observable L4/SNI fields; **the destination service must handle TLS/client auth directly or rely on proper mesh transport**. Never turn on an HTTP WAF rule assuming it inspects opaque TCP/gRPC streams.

### 18.5. Resource protection

HTTP/2 streams, slow clients, long WebSocket sessions, and large bodies consume gateway/backend resources. Set **connection limits, per-route timeouts, body size caps, idle timeouts, concurrency, circuit breakers, and rate limits** tailored to legitimate app traffic rather than arbitrary global constants.

## 19. Multi-Tenant / Multi-Team Ingress Gateways

One ingress gateway often serves **many apps, teams, tenants, and domains**, making it a **shared security boundary**: teams managing routes must not alter another team's certificates or backends.

### 19.1. Operational roles

| Role | Can own | Must be restricted from |
| --- | --- | --- |
| **Platform/network team** | `GatewayClass`, `Gateway` listeners, public LBs, TLS control plane | Only exposing approved ports/hostnames |
| **Application team** | Granted `HTTPRoute`s, Services, backends | Hijacking other teams' domains/routes or backends |
| **Security/IAM team** | Auth policies, WAF/DDoS, JWT issuers, mesh identities | Leaving silent exceptions in policies |
| **PKI/certificate team** | Certificate issuance, trust anchors, Secret lifecycles | Leaking private keys or issuing certs for wrong domains |
| **SOC/SRE** | Telemetry, incident response, canaries/rollbacks | Uncontrolled access to production logs/secrets |

### 19.2. `allowedRoutes` and namespace boundaries

Opening **`allowedRoutes.namespaces.from: All`** can suit multi-tenant routing clusters if bound with **hostname ownership, RBAC, admission, and approvals**. Without those, teams can attach unauthorized routes.

Choosing **`Same`** or **`Selector`** restricts which namespaces attach per policy. Still, **route attachment** does not allow **referencing cross-namespace Services**; `ReferenceGrant` and equivalent controls still apply.

### 19.3. Route conflicts

Two `HTTPRoute`s can claim overlapping hosts/paths with precedence rules differing by Gateway API and controller. Ensure:

- Clear **ownership of hostnames and path prefixes**.
- Inspection of `Gateway`/`HTTPRoute` **status conditions**.
- Testing route precedence, unknown hosts, and no-match behavior.
- Never pointing default backends at admin routes.
- Auditing stale routes during domain migrations or version rollouts.

### 19.4. Secret and certificate delegation

An app permitted to edit a **TLS Secret** used by the gateway can alter server identity or leak keys if Secret read access is loose. **Never let every route author modify shared gateway Secrets**; separate automated cert management and control cross-namespace references.

### 19.5. Separating gateways by trust level

Not every API belongs on **one shared gateway**. Systems often separate:

- **Public customer API gateway**.
- **Partner API gateway** enforcing client mTLS.
- **Internal-only gateway** over VPN/private LB.
- **Admin gateway** behind strict mTLS/MFA/PAM/allowlists.

Splitting gateways shrinks blast radius while adding configuration and operational overhead. Decide based on trust boundaries, tenant isolation, cert ownership, and capacity.

## 20. DNS, Public Hostnames, and Certificate Identity

### 20.1. Public DNS finds IPs; it does not grant permissions

DNS returns **`A`/`AAAA`/`CNAME`** records for **`api.example.test`**; clients must still validate TLS certs and gateways/backends must enforce authZ. **Lacking a DNS record for an origin does not prevent connecting by IP or alternate hostname.**

### 20.2. Certificates must match the expected hostname

When clients visit **`https://api.example.test`**, the TLS server cert must validate against that hostname per TLS/PKI rules. If DNS points to another LB serving a mismatched cert, clients must reject rather than disabling verification.

### 20.3. DNS cutover and TTL

When migrating public gateways:

1. Inventory domains, `A`/`AAAA`/`CNAME` records, geo-routing, and CDN configs.
2. Deploy the new gateway with tested certs/routes.
3. Verify hostname/TLS and backend identity at the new IP in lab/staging or canary.
4. Account for DNS TTLs, client caching, and long-lived connections.
5. Monitor traffic on both old and new gateways during cutover.
6. Retire the old gateway/origin **after confirming zero valid traffic remains**.

**Lowering TTL does not force all clients off old IPs immediately**; connection pools, DNS caches, and intermediate resolvers retain old addresses longer.

### 20.4. IPv6 must be checked independently

An `A` record pointing cleanly to CDN/WAF alongside an **`AAAA` record** pointing to an old origin exposes an IPv6 bypass path. Check **dual-stack listeners, security groups, `::/0` routes, IPv6 WAF coverage, and `HTTPRoute`/gateway behavior**.

### 20.5. Private DNS and split-horizon

Internal gateways often use **private DNS** so VPN/on-prem clients resolve private LBs. Private DNS manages only **names/addresses**; cloud firewalls, TLS, and identity determine who can connect and act.

## 21. Vendor-Neutral Policy Model

This example **expresses security intent and operational evidence**. It is **not an apply-ready config** for Istio, Linkerd, Envoy, Gateway API, cloud API gateways, or WAFs:

~~~yaml
meshIngressSecurityRequirements:
  name: public-api-protected-entry
  environment: isolated-training
  ownership:
    gatewayOwner: platform-network-team
    securityOwner: security-operations
    applicationOwner: orders-team
    certificateOwner: pki-team
  publicExposure:
    publicHostnames:
      - api.example.test
    publicListeners:
      - protocol: HTTPS
        port: 443
    prohibitDirectPublicBackend: true
    prohibitUnapprovedNodePortAndHostPort: true
    coverIpv4AndIpv6: true
    inventoryAlternateLoadBalancers: true
    requireReviewedDnsChanges: true
  ingressGateway:
    approvedGatewayClass: organization-approved
    routeOwnershipProtected: true
    listenerHostnamesRestricted: true
    unknownHostDecision: reject
    crossNamespaceReferences: owner-approved-and-reviewed
    tlsTerminationMode: explicitly-documented
    tlsServerCertificate:
      validateHostnameAndChain: true
      rotateBeforeExpiry: true
      restrictPrivateKeyAccess: true
    forwardedHeaders:
      trustOnlyApprovedProxies: true
      stripExternalUntrustedIdentityHeaders: true
      verifyOriginalSchemeAndHostContext: true
  edgeControls:
    ddosProtection: according-to-public-risk
    httpWaf: where-decrypted-traffic-is-observable
    rateLimiting: identity-and-route-based-when-appropriate
    safeLimitsForStreamsAndBodySize: true
    redactCredentialsInLogs: true
  mesh:
    requireVerifiedGatewayWorkloadIdentity: true
    gatewayToBackendTransport: verified-mtls-when-enrolled
    backendPolicy:
      restrictSourcePrincipals: true
      restrictDestinationPorts: true
      protectHostAndUnmeshedPaths: separately
    validateSidecarOrAmbientEnrollment: true
  apiAuthorization:
    requireValidIssuerAndAudience: on-protected-routes
    requireScopesAndObjectPermissions: according-to-api-policy
    propagateTrustedUserContextOnly: true
    prohibitBlindTrustInXVerifiedUser: true
  networkControls:
    cloudFirewall: public-edge-only-as-designed
    kubernetesNetworkPolicy: enforce-and-test
    denyBackendDirectExposure: true
    protectManagementListeners: true
  observability:
    logGatewayRouteAndTlsDecision: true
    logMeshPeerAndPolicyOutcome: true
    correlateRequestIdAcrossHops: true
    collectCloudLoadBalancerAndWafEvents: true
    detectRouteAndExposureDrift: true
  governance:
    requireReviewedIacAndChangeTickets: true
    requirePositiveAndNegativeTests: true
    expireTemporaryExposureExceptions: true
    maintainCanaryAndRollback: true
~~~

### 21.1. Limitations of the template

A line like **`gatewayToBackendTransport: verified-mtls-when-enrolled`** does not turn on mTLS. Translate intent into **mesh identities/certificates, proxy policies, traffic flows, enrollment, and handshake/log checks** for your platform.

### 21.2. Risk of "substituting labels for identity"

If mesh or NetworkPolicy relies on **`app=public-ingress`**, lock down labeling and Pod deployment permissions. **Pod labels do not replace service account/workload mTLS principals**; never treat labels as cryptographic proof of a trusted gateway.

### 21.3. Default deny and exceptions

**Deny-by-default** policies apply across route, network, and authorization layers per **product-specific semantics**. Some policies are allowlists; others have priority/deny actions. Temporary exceptions require **owners, tickets, expiry dates, audits, and revocation plans**.

## 22. Logs, Metrics, and Observing Ingress Paths

An Internet request to Orders may appear in **CDN/WAF logs, cloud LB logs, gateway access logs, mesh proxy/authZ logs, backend logs, and database audit logs**. None replaces the others.

### 22.1. Log sources and limitations

| Source | Available data | Does not prove alone |
| --- | --- | --- |
| **Cloud LB/edge logs** | Client connections, listeners, targets, TLS/network metadata | Backend authenticated user and object properly |
| **CDN/WAF logs** | Edge HTTP request/route/rule verdicts | Every request went through CDN/WAF |
| **Gateway access logs** | Host, path, route, upstream, response flags, mTLS/tracing per product | Absence of backend bypasses |
| **Gateway/controller status** | Listener/route accepted, programmed, invalid refs | Runtime network allow/deny on all paths |
| **Mesh proxy/policy telemetry** | Source/destination workload principals, TLS mode, allow/deny, service | User API holds business permission |
| **Kubernetes audit** | Who edited `Gateway`, `HTTPRoute`, `Service`, `Secret`, `NetworkPolicy` | Live traffic was actually blocked |
| **Cloud firewall/flow logs** | IPs/ports, NAT, allow/deny at cloud network point | HTTP content or JWT validity |
| **Application/database logs** | Request ID, user/tenant, operation, object-level outcome | Network packets dropped prior to app |
| **DNS logs** | Name resolution and public/private views | Client connected to the returned IP |

### 22.2. Recommended fields in gateway access events

- Timestamp, gateway/route ID, listener, hostname, and path category.
- Cross-hop request/trace ID.
- Client IP **derived from trusted proxy chain** plus proxy source info.
- TLS version/SNI/handshake status where supported.
- External client cert identity or **token validation outcome** if used and safe to log.
- Upstream service/namespace, mesh workload principal where present.
- HTTP status, response flags, latency, and retries.
- Policy version, deployment revision, zone/region.
- Exact-layer denial reason, e.g., **`unknown_host`, `invalid_token`, `insufficient_scope`, `peer_not_authorized`, `backend_unreachable`**.

**Never log full `Authorization` headers, bearer tokens, refresh tokens, cookies, TLS private keys, client secrets, or unneeded PII.** Use request IDs and managed opaque identity references for correlation.

### 22.3. Simulated log: gateway rejects unknown hostname

~~~json
{
  "timestamp": "2026-11-28T20:15:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "ingress_gateway_route_rejected",
  "gateway": "edge/public-api-gateway",
  "listener": "public-https",
  "requested_hostname": "unknown.example.test",
  "accepted_hostnames": ["api.example.test"],
  "route_match": false,
  "decision": "reject",
  "http_status": 404,
  "upstream_request_sent": false,
  "policy_version": "lab-gateway-12",
  "request_id": "req-lab-001"
}
~~~

Status **404** illustrates one no-route policy, not the only status every controller returns for unknown hosts. TLS handshakes may fail **before HTTP** depending on SNI/listener/TLS settings.

### 22.4. Simulated log: mTLS peer authenticated yet unauthorized

~~~json
{
  "timestamp": "2026-11-28T20:16:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "mesh_authorization_denied",
  "destination_service": "orders-api.payments.svc.cluster.local",
  "destination_port": 8080,
  "peer_mtls": "verified",
  "peer_principal": "cluster.local/ns/tools/sa/debug-client",
  "expected_principals": [
    "cluster.local/ns/edge/sa/approved-ingress-gateway"
  ],
  "decision": "deny",
  "reason": "source_principal_not_allowed",
  "application_received_request": false,
  "request_id": "req-lab-002"
}
~~~

Key point: **mTLS can succeed while mesh `AuthorizationPolicy` denies the principal**. Holding a valid mesh cert does not authorize calling Orders API. Nor is this real Istio log format; the schema is illustrative.

### 22.5. Simulated log: network/mTLS allows, API denies object

~~~json
{
  "timestamp": "2026-11-28T20:17:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "orders_api_authz_denied",
  "gateway_route": "edge/orders-public-route",
  "peer_principal": "cluster.local/ns/edge/sa/approved-ingress-gateway",
  "peer_mtls": "verified",
  "api_audience_check": "pass",
  "api_scope_check": "orders.read:pass",
  "subject_ref": "user-0042",
  "verified_tenant": "tenant-a",
  "requested_resource_tenant": "tenant-b",
  "decision": "deny",
  "http_status": 403,
  "reason": "cross_tenant_access",
  "request_id": "req-lab-003",
  "token_recorded": false
}
~~~

An **application authorization `403`** does not mean NetworkPolicy or mesh mTLS blocked the request; here the **backend API** denied access after gateway/mesh admitted the connection.

### 22.6. Key metrics

| Metric | How to use |
| --- | --- |
| Public listeners/domains/LBs by environment | Spot public exposure growth |
| Gateway TLS handshake failures/expiry | Catch cert/trust/client compatibility faults |
| Route 4xx/5xx and no-route counts | Track routing/auth shifts without attributing all to attacks |
| JWT invalid audience/scope/auth failures | Spot client, issuer, or access policy drift |
| Negotiated mTLS vs. plaintext/unknown | Verify transport per mesh enrollment |
| Mesh policy allow/deny by principal | Detect unapproved sources and lateral attempts |
| Gateway-to-backend latency/upstream resets | Catch network/backend availability faults |
| WAF/rate-limit outcomes | Tune false positives and capacity |
| Direct-backend reachability checks | Catch gateway bypasses |
| `NodePort`/`LoadBalancer`/IPv6 asset drift | Track newly exposed public paths |
| Config/cert/route reconcile errors | Detect controllers failing to apply changes |
| Resource saturation/HPA/restart trends | Prevent outages and shield gateways under spikes |

### 22.7. When requests are absent from gateway logs

If the backend logs a request that the gateway did not log, causes may include:

- Traffic arrived via **another path**.
- Gateway logging is disabled, sampled, or lost data.
- Request IDs were not propagated/managed consistently.
- A legitimate internal client connected directly to the backend.

**Do not conclude bypass from one missing log**, yet inspect mesh identities, network paths, alternate LBs, and access log coverage.

## 23. Troubleshooting: Which Layer Failed?

A client reporting API access failure could face DNS/TLS, Gateway API routes, Service endpoints, mesh mTLS, NetworkPolicy, or app 401/403 errors. Investigate via an **outside-in evidence chain**.

### 23.1. Symptoms and priority layers

| Symptom | Suspected layer | Evidence to gather |
| --- | --- | --- |
| DNS NXDOMAIN | Public/private DNS or wrong hostname | `A`/`AAAA`/`CNAME`, authoritative resolvers |
| TCP connection timeout | Route/firewall/LB, listener down | Cloud listener/flow logs, effective routes |
| TLS hostname/cert mismatch | Certificate/SNI/trust | SAN/chain, TLS listener, client verification |
| TLS alert on client cert | Client mTLS trust/identity | Gateway TLS auth logs, CA policy |
| HTTPS 404/No route | Gateway listener/`HTTPRoute` host/path | Route status, host/path match, gateway logs |
| HTTP 502/503 | Backend unavailable, endpoints, upstream TLS | `EndpointSlice`, proxy response flags, backend readiness |
| gRPC `UNAVAILABLE` | Protocol route, upstream transport/health | gRPC proxy/backend logs, HTTP/2 support |
| Gateway→backend mTLS handshake failure | Mesh trust/`STRICT`, enrollment, cert | Gateway and workload mesh telemetry |
| Mesh policy denied | Service account/workload principal | Auth policy verdict, identity/trust domain |
| HTTP 401 invalid token | API gateway/backend authN | Token type/issuer/audience/validity |
| HTTP 403 insufficient scope | API authorization | Scope requirements, auth policy |
| HTTP 403 object access | Backend business policy | Verified principal, tenant, and resource |
| IPv6-only bypass or failure | IPv6 DNS/listener/route/security group | `AAAA`, `::/0`, IPv6 LB and firewalls |
| Only one AZ/region fails | Gateway replicas/LB targets/routes | Placement, health, failover configs |

### 23.2. Step 1 – Confirm authorized request and hostname

Record request path and method, **never recording Bearer tokens**:

~~~text
Client source:        Authorized lab client
Public hostname:      api.example.test
Protocol/port:        HTTPS / TCP 443
Operation:            GET /orders/42
Expected route:       edge/orders-public-route
Expected backend:     payments/orders-api:8080
Expected upstream:    verified mesh mTLS
Observed:             503 upstream unavailable
Request ID:           req-lab-debug-101
Scope:                Lab or authorized system
~~~

### 23.3. Step 2 – Check Kubernetes Gateway/Route/Service

Example **read-only observation commands** on an authorized cluster:

~~~bash
# Inspect Gateway and route; replace names with real resources.
kubectl -n edge get gateway public-api-gateway -o yaml
kubectl -n edge get httproute orders-public-route -o yaml
kubectl -n payments get referencegrant permit-edge-orders-route -o yaml

# Verify Service and EndpointSlices.
kubectl -n payments get service orders-api -o wide
kubectl -n payments get endpointslice -l kubernetes.io/service-name=orders-api

# Check labels, nodes, and backend Pod status.
kubectl -n payments get pods -o wide --show-labels
~~~

Check **`Accepted`, `Programmed`, `ResolvedRefs`, listener/route parents**, or exact controller conditions. **Resource existence does not guarantee the controller programmed the listener/route.**

### 23.4. Step 3 – Inspect public exposure and TLS

Verify via authorized admin/cloud sources:

- Public LB addresses and listeners, IPv4/IPv6.
- TLS certificate hostname, issuer, expiry, and chain served by the gateway.
- Whether **LB→gateway** uses TLS passthrough, termination, or re-encryption.
- CDN/WAF hostname/route coverage and origin restrictions.
- Alternate public Services/LBs or node ports.

Never use **TLS insecure/skip-verify** to claim a fix. When inspecting certificates, use safe read-only diagnostics on authorized endpoints.

### 23.5. Step 4 – Verify network and mesh policies

~~~bash
# Kubernetes NetworkPolicies in relevant namespaces.
kubectl -n edge get networkpolicy -o yaml
kubectl -n payments get networkpolicy -o yaml

# If the cluster has matching Istio CRDs and read permissions:
kubectl -n payments get peerauthentication -o yaml
kubectl -n payments get authorizationpolicy -o yaml
~~~

Not every cluster runs Istio CRDs or these policy names. Where absent, inspect your actual mesh implementation. Check **source/destination principals, mTLS mode, CNI policy coverage, and Gateway→Backend ports**, including host/ambient paths if used.

### 23.6. Step 5 – Check API application

If network/TLS work yet the API returns 401/403, inspect **JWT issuer/audience/scope, client identity, and resource-level policies**. Never relax cloud firewalls or turn off mTLS to "fix 403" when facing a legitimate authorization denial.

### 23.7. Step 6 – Compare positive and negative cases

A valid flow via the gateway **must succeed**, while direct backend access from an unapproved source **must be blocked**. Pinpoint **which layer blocked** using flow logs, mesh authZ logs, and backend telemetry rather than guessing from a TCP timeout.

## 24. Runbook: Detecting a Public Backend Bypassing the Ingress Gateway

**Scenario:** SOC discovers a public Kubernetes `LoadBalancer` Service pointing directly to Orders API, whereas official public API traffic must traverse `CDN/WAF → mesh ingress gateway`. The new path lets requests **bypass** gateway WAF/auth/rate-limit rules.

### 24.1. Phase 1 – Verify exposure

1. Identify **Service name/namespace/type, cloud LB resource, listeners/IPs (IPv4/IPv6), and creator principal**.
2. Inspect **Kubernetes/cloud audit logs** for change tickets or automation sources.
3. Inspect **Service selectors, target ports, EndpointSlices**, and real backends.
4. Check cloud firewalls/security groups, public routes, and listeners—not just DNS records.
5. Verify backend mesh enrollment, `STRICT` mTLS, and workload `AuthorizationPolicy`.
6. Check **backend/application access logs**: did non-gateway requests arrive? Did evidence show data returned?
7. Inventory other resources sharing labels, service templates, or broad rules.

**An exposed public LB does not prove data was read.** Reachability, authentication, and data-access impact require separate evidence.

### 24.2. Phase 2 – Safe containment

- Block unintended sources/routes at **cloud LB/firewall/Service exposure** under change control.
- Keep **legitimate gateway traffic** flowing to the backend; avoid deleting Services used internally without checking dependencies.
- Tighten **NetworkPolicy** to approved gateway/workload sources where enforced.
- Verify `STRICT` mTLS, mesh `AuthorizationPolicy`, and app authorization are active.
- Preserve logs and audits; if tokens/secrets may have leaked, trigger revocation/rotation.
- Never merely add a WAF rule and declare victory if another backend bypass remains.

### 24.3. Phase 3 – Post-containment verification

| Check | Expected outcome |
| --- | --- |
| Valid client → **`api.example.test/orders`** | HTTPS/TLS, route, and API access work per permissions |
| Client calls old backend public LB | Blocked or endpoint removed per design |
| IPv6 client calls old origin | Blocked, zero alternate paths |
| Unapproved Pod calls Orders via cluster Service | Denied by NetworkPolicy/mesh authZ |
| Gateway workload calls Orders via mesh | mTLS and principal authorization succeed |
| User lacking scope/tenant access | API denies per policy |
| WAF/gateway and backend logs | Full correlation, zero leaked credentials |
| Backend health, TLS, and cert rotation | Normal operations preserved |

### 24.4. Phase 4 – Root cause

Investigate:

- Why the **public `LoadBalancer`** was created: default Helm chart value, manual edit, or automation?
- Do **admission/policy-as-code guardrails** forbid public Services in backend namespaces?
- Who can alter **Service types, Gateway listeners, routes, `ReferenceGrant`s, and cloud firewalls**?
- Why did inventory/continuous scanning miss it earlier?
- Did the backend hold strong enough **mTLS/authorization** to limit impact when edge layers were bypassed?
- Do similar gaps exist in IPv6, staging, disaster recovery, or other clusters?

### 24.5. Incident report must separate conclusions

1. **Unintended public exposure existed.**
2. **Actual network reachability to backend existed.**
3. **Authentication/authorization bypass occurred.**
4. **Unauthorized data access or modification occurred.**

Each claim requires independent evidence; never jump straight from (1) to (4), nor dismiss (1) as harmless uninvestigated.

## 25. Ingress Gateway and Public Exposure Testing Matrix

Execute tests only on **lab environments or assets you are authorized to test**. Never scan third-party IPs/ports, attempt DDoS, bypass production auth, or use other people's tokens or client certs. Use **synthetic logs and simulated results** for scenarios unsafe to trigger live.

### 25.1. Positive and negative tests

| Code | Scenario | Expected outcome |
| --- | --- | --- |
| T-01 | Client hits approved public HTTPS hostname | Valid TLS certificate, listener accepts request |
| T-02 | Request to unknown hostname outside allowlist | No-route/TLS reject per policy; never reaches backend |
| T-03 | IPv4 via CDN/WAF and public LB | Gateway routes request properly |
| T-04 | IPv6 to same hostname | Identical protection; no origin bypass |
| T-05 | Provisioned HTTPS listener on Gateway API | Healthy `Gateway`/`HTTPRoute` conditions, end-to-end test passes |
| T-06 | `HTTPRoute` references cross-namespace Service with valid `ReferenceGrant` | Controller resolves backend per approved rule |
| T-07 | Remove `ReferenceGrant` in isolated lab | Backend reference rejected per Gateway API semantics |
| T-08 | `HTTPRoute` outside `allowedRoutes` namespace | Cannot attach to listener unless policy permits |
| T-09 | Route with wrong Host or unapproved path | Never forwarded to sensitive backend |
| T-10 | Mismatched/untrusted TLS server cert | Client TLS verification fails |
| T-11 | Gateway TLS certificate rotates cleanly | Clients avoid trust errors; expiry/rollout tracked |
| T-12 | TLS passthrough across gateway | Backend terminates TLS; gateway not assumed to read HTTP/JWT |
| T-13 | Gateway terminates client TLS and calls backend via verified mTLS | Proves two configured TLS hops |
| T-14 | Misconfigured gateway mesh enrollment in lab | `STRICT` mTLS/policy catches/blocks per implementation |
| T-15 | Backend enforces `STRICT` mTLS, direct plaintext client | Rejected at mesh dataplane per capability |
| T-16 | Other meshed workload has valid mTLS yet unlisted principal | Mesh `AuthorizationPolicy` denies |
| T-17 | Valid gateway workload principal calls Orders | Mesh authZ allows; backend still checks app auth |
| T-18 | Valid Bearer token with `aud` for another API | Gateway/backend rejects invalid token/audience |
| T-19 | Token with right `aud` yet lacking scope | Denied by API scope policy |
| T-20 | Token with right `aud`/scope yet wrong tenant's object | Backend object authorization denies |
| T-21 | Client spoofs `X-Verified-User` or `X-Forwarded-For` | Gateway sanitizes; backend distrusts client headers |
| T-22 | Request via approved proxy | Source IP derived from trusted hop, not arbitrary headers |
| T-23 | Request hits legacy backend public LB in lab | Denied or endpoint absent per design |
| T-24 | `NodePort`/`hostPort`/backend alternate origin exists | Inventory/controls detect and block unapproved sources |
| T-25 | Unauthorized Pod calls backend `ClusterIP` | Denied by NetworkPolicy or mesh authZ |
| T-26 | Gateway HTTP/2 or gRPC route per controller support | End-to-end protocol and auth work |
| T-27 | Long-lived WebSocket connection with sensitive ops | Per-message/app authorization remains enforced |
| T-28 | Edge WAF blocks lab payload per approved rule | Blocked at edge; backend never sees request |
| T-29 | Direct origin request bypassing WAF | Unreachable per policy |
| T-30 | Rate limiting across multiple gateway replicas | Semantics/aggregation match expectations without loosening caps |
| T-31 | Gateway autoscale/rollout | Public listener and upstream auth stay operational |
| T-32 | One AZ/backend endpoint fails in lab | Designed HA/failover triggers without fail-open |
| T-33 | External auth/JWKS temporarily unavailable in lab | Safe cache/fail policy holds; never auto-allows all |
| T-34 | Sidecar ↔ ambient mode or differing principal path | Mesh identity/enforcement tested in exact mode |
| T-35 | Unauthorized cert/key Secret edit in lab | Caught by RBAC/admission/audits/alerts |
| T-36 | `HTTPRoute`/`Gateway`/`Service` type edited outside IaC | Drift detection and owner review catch it |
| T-37 | CDN/edge DNS cutover with differing `A`/`AAAA` | Both address families carry new protections |
| T-38 | Reaching admin/health/metrics listeners from Internet | Denied or exposes minimal non-sensitive status per policy |
| T-39 | Hybrid/VPN partner reaches internal gateway | Restricted to approved hosts/ports/API scopes |
| T-40 | Client times out at backend while gateway route looks valid | Isolated to endpoints/TLS/NetworkPolicy instead of blaming DNS |

### 25.2. Mandatory evidence per test

1. **Environment, authorization**, source location, and request ID.
2. **Public DNS/hostname, `A`/`AAAA`, listener/LB**, TLS mode, and cert identity.
3. **`GatewayClass`/`Gateway`/`HTTPRoute` status**, route/`ReferenceGrant`, and config version.
4. **Mesh mode**, gateway/backend workload principals, and mTLS policies.
5. **Kubernetes NetworkPolicy, cloud firewall, WAF** responsible for allow/deny.
6. **API auth outcome** including audience/scope/object/tenant where relevant.
7. **Flow/route/backend logs** at exact checkpoints without credentials.
8. **Expected vs. observed results**, impact on valid clients, and rollback plan.

### 25.3. Never confuse which layer blocked

HTTP 404 may come from a route mismatch, missing app resource, or resource-hiding policy. HTTP 403 may come from gateway, mesh AuthZ, or backend. **Status code alone never proves which rule protects.** Check **policy verdicts and request paths**.

### 25.4. Test across both IPv4 and IPv6

In dual-stack setups, run key exposure checks over **both `A`/IPv4 and `AAAA`/IPv6** where possible. Locking down IPv4 while leaving IPv6 open invalidates any "gateway-only" claim.

### 25.5. Never run disruptive tests

To validate DDoS defense/capacity, prefer **certification docs, low-rate synthetic traffic, canaries, and provider-approved tests**. Never launch volumetric floods, TLS handshake exhaustion, or pool starvation against public production endpoints.

## 26. Case Study: Gateway Has mTLS Yet Data Remains Vulnerable to Improper Access

**Context:** A platform exposes **`api.example.test/orders`** through CDN/WAF and a mesh ingress gateway. Orders API sits in `payments` with `STRICT` mTLS enabled. Observing a 200 through the Gateway, developers assert **no direct path to Orders exists**.

A review uncovers two flaws:

1. **Orders API still has a legacy `LoadBalancer` Service**, taking traffic straight from a partner range outside WAF paths.
2. Backend mesh `AuthorizationPolicy` permits **all workloads in an `internal-tools` namespace** left over from temporary testing, while the app checks only **`orders.read` scope** without checking **order tenant**.

### 26.1. Analyzing issue 1: exposure

An old public LB lets clients hit the backend outside WAF/gateway. If the backend proxy mandates mTLS, non-mesh clients fail; yet **that is mitigation, not approved exposure**. Check:

- Do LB listeners/routes actually reach the backend?
- Are any backend ports/Pods **unmeshed** or outside `STRICT` mTLS?
- Is there an alternate public IPv6 listener?
- Do auth policies cover the same workloads/ports?

**Never deduce "public LoadBalancer exists ⇒ data leaked"** without access evidence—nor ignore the risk because one probe failed.

### 26.2. Analyzing issue 2: workload identity

An `internal-tools` Pod holding a valid mesh cert **does not mean** it should call `payments` APIs. Overbroad namespace-wide mesh AuthZ enables lateral movement, especially if teams there can alter labels or launch Pods.

Restrict principals to **exact service accounts/workload identities**, approved operations/ports, and internal connection models—never private IPs or namespace names alone.

### 26.3. Analyzing issue 3: data authorization

Suppose user A holds a token with **`aud=Orders`** and **`scope=orders.read`**, yet **`GET /orders/{id}`** skips owner/tenant checks. Even with flawless network and mTLS controls, user A reads user B's order if the backend serves by ID without resource authorization.

**Gateways validate coarse-grained tokens; backends must enforce object/tenant/business policies.**

### 26.4. Architecture after remediation

~~~mermaid
flowchart LR
    U["Public client"] -->|"HTTPS only"| EDGE["Approved CDN/WAF"]
    EDGE -->|"Approved LB route"| GW["Mesh ingress gateway"]
    GW -->|"Verified mesh mTLS + allowed principal"| API["Orders API"]
    API -->|"Object/tenant authorization"| DB[("Orders database")]
    LEGACY["Legacy public LB"] -. "Removed/blocked by exposure policy" .-> API
    TOOLS["Unapproved tools workload"] -. "Mesh AuthZ/NetworkPolicy deny" .-> API
    U -. "Wrong audience/scope/tenant denied" .-> API
~~~

### 26.5. Acceptance criteria

- Only approved public listeners remain active.
- Zero **public backend bypasses**, including IPv6 and legacy LBs.
- Mesh mTLS verifies gateway identity; **only approved principals** call Orders.
- External tokens validate issuer/audience/scope; users cannot reach other tenants' objects.
- Gateway, mesh, app, and cloud logs correlate via request ID.
- Both allow and deny tests pass, never relying solely on happy-path requests.

## 27. Rollout, High Availability, and Governance

### 27.1. Configuration change governance

Public gateway risks stem not just from packet paths, but also permissions over **`Gateway`, `HTTPRoute`, `Service`, `Secret`, mesh policies, and cloud firewalls**. A public path can appear from one Helm value or a new `LoadBalancer` controller.

Follow this lifecycle:

1. **Asset inventory:** hostnames, certs, public LBs/IPs, Services, routes, owners.
2. **Threat modeling:** Internet/partner/internal sources and sensitive data/ops.
3. **Policy specification:** host/path/listener/mTLS/client auth rules.
4. **GitOps/IaC review:** `Gateway`/`HTTPRoute`/`ReferenceGrant`, TLS secrets, mesh AuthZ, and firewalls.
5. **Admission/guardrails:** flag backend `LoadBalancer` Services, wildcard routes, and unlisted TLS Secrets.
6. **Staging/canary:** test routing/handshakes/auth and negative public exposure.
7. **Production rollout:** watch 4xx/5xx, TLS errors, WAF hits, mTLS, and origin traffic.
8. **Rollback:** revert safely without creating alternate public paths.
9. **Continuous audit:** detect route/cert/exposure drift and expire temporary exceptions.

### 27.2. Multiple gateway replicas and multi-zone

A single gateway is a single point of failure. Verify:

- Replica counts, PodDisruptionBudgets, readiness/liveness/startup probes.
- LB target health, node/zone spread, and autoscaling.
- Config/Secret/certificate parity across replicas.
- Backend endpoint health, bounded circuit breaking/retries.
- Shared rate-limit state across replicas for global quotas.
- Failover routes preserving **WAF, TLS, and authorization**.

### 27.3. Health checks must not become admin paths

LBs need health probes, yet endpoints like **`/healthz`** must never return secrets, cluster inventories, or user data. Metrics/admin interfaces like **`/metrics`, `/debug`, or admin dashboards** require separate protection rather than riding on public port 443.

### 27.4. Rollbacks can weaken security

If a new route adds JWT/mTLS checks, rolling back to an older revision may drop them. **Rollback plans** must preserve **authorization and exposure invariants**, not merely restore HTTP 200. Re-run negative tests for unknown hosts, missing scopes, and direct backend paths after any rollback.

### 27.5. Assessing structural mesh changes

When upgrading controllers, changing `GatewayClass`, switching sidecar/ambient, or changing trust domains/cert issuers, re-verify:

- HTTPS/SNI/Host routing and certificate rotation.
- Route/`ReferenceGrant`/`allowedRoutes` acceptance.
- Upstream mTLS trust and workload principals.
- Backend policy enforcement in the new mode.
- WAF/forwarded headers and public LB coverage.
- Cross-node, multi-zone, IPv4/IPv6, and gateway failover.

## 28. Common Mistakes

| Mistake | Consequence | Correct view and control |
| --- | --- | --- |
| "Having an ingress gateway means backends are reachable only via gateway" | `NodePort`, public LB, VPN, or Pod-to-Pod bypasses | Inventory all paths; cloud firewall + NetworkPolicy |
| "`Service` type `ClusterIP` means strictly private" | Still reachable via proxies/forwards from other sources | Inspect Service graph, RBAC, and network reachability |
| "Gateway→backend mTLS proves end-user authentication" | Confuses service identity with external clients/users | Authenticate external tokens/client certs separately |
| "Mesh mTLS grants permission to call every API" | Lateral movement across cert-holding workloads | Mesh principal authorization and API authorization |
| "`STRICT` mTLS blocks every bypass path automatically" | Unenrolled workloads/alternate ports/other mesh principals | Enforce coverage and test per path |
| "Gateway TLS termination gives single-session end-to-end encryption" | Gateway→backend hop may be plaintext | Verify transport and upstream TLS separately |
| "TLS passthrough still enforces HTTP JWT/WAF at gateway" | Proxy never sees HTTP payloads | Terminate TLS at L7 point or enforce auth at backend |
| "Gateway API HTTPS automatically turns on mesh mTLS" | Backend connections stay unprotected | Verify mesh enrollment/upstream policies |
| "Having a `Gateway` object means the controller programmed routes" | Config unaccepted or broken refs | Inspect status conditions and live tests |
| "`allowedRoutes` authorizes users to call APIs" | Confuses route attachment with request authZ | Separate Gateway config policy from API auth |
| "`ReferenceGrant` is a firewall" | Authorizes config references only, not packets | NetworkPolicy/cloud firewall/mTLS/AuthZ |
| "All teams can attach routes to a shared gateway" | Route conflicts / domain hijacks | `allowedRoutes`, hostname ownership, RBAC/admission |
| "Wildcard cert authorizes routing any hostname" | Overbroad host/tenant routing | Hostname allowlists, tenant auth, route ownership |
| "`X-Forwarded-For` is always the real client IP" | Spoofed client identities/rate-limit keys | Trusted proxy chains and sanitization |
| "No public DNS record means backend isn't public" | Reachable via IP/alternate host/IPv6 | Cloud listener/route inventory, negative tests |
| "WAF protects direct backend hits too" | Origin bypasses evade WAF | Origin restrictions/mesh/network controls |
| "CORS replaces API authorization" | Non-browser clients bypass CORS | Server-side auth and resource-level checks |
| "Rate limiting replaces object authorization" | Low-rate requests still read wrong tenants | API resource authorization |
| "Valid JWT signature is enough" | Wrong audience/scope tokens accepted | Verify issuer, token type, audience, time, scopes |
| "HTTP 403 proves the gateway blocked it" | Backend may have received and rejected it | Check proxy/app verdicts and request IDs |
| "HTTP 200 proves the public route is secure" | Unauthorized paths go untested | Negative tests on direct backends/unknown hosts |
| "Pod label is verified service identity" | Labels can be altered or abused | RBAC/admission, mTLS workload principals |
| "Private IPv4 means IPv6 is private too" | Open `AAAA`/public IPv6 paths | Test dual-stack DNS/LBs/firewalls |
| "Route rollbacks are always safe" | Older revisions may hold weaker policies | Rollback acceptance tests and security invariants |
| "One gateway replica suffices since cloud LB has HA" | Single Pod replica can still fail | Multi-replica/multi-zone plans, health checks |
| "Ingress gateway and egress gateway play the same role" | Wrong traffic direction and policy scope | Separate north–south ingress from outbound egress |

## 29. Review Questions and Design Exercise

### Question 1 – How does an ingress gateway differ from a `LoadBalancer` Service?

**Hint:** A `LoadBalancer` Service exposes/routes external connections per controller; a gateway enforces routing/TLS/auth and integrates with the mesh. The two cooperate rather than substituting for each other.

### Question 2 – Why must a backend without a public IP still be checked for bypasses?

**Hint:** `NodePort`, alternate LoadBalancers, other Ingresses/Gateways, VPN/peering, or internal network paths can still deliver traffic directly to the backend.

### Question 3 – How do TLS termination and TLS passthrough impact an HTTP WAF?

**Hint:** Proxies must inspect HTTP after decryption to enforce payload/path/header rules; passthrough leaves HTTP unreadable.

### Question 4 – Which two entities do client→gateway mTLS and gateway→backend mTLS authenticate?

**Hint:** The outer hop verifies partner/client certificates; the mesh hop verifies workload peers. Never confuse the gateway principal with end users.

### Question 5 – Why does a backend requiring `STRICT` mTLS still need mesh `AuthorizationPolicy`?

**Hint:** Not every workload holding a valid mesh certificate should be allowed to call sensitive backends.

### Question 6 – How do Gateway API `allowedRoutes` and `ReferenceGrant` differ?

**Hint:** `allowedRoutes` governs Route attachment to a Gateway listener; `ReferenceGrant` governs cross-namespace resource references.

### Question 7 – Why does an HTTPS `HTTPRoute` on a public Gateway not automatically encrypt backend calls with mTLS?

**Hint:** HTTPS listeners define client-facing TLS; backend TLS/mTLS requires separate mesh config/enrollment and verification.

### Question 8 – Can SNI and HTTP `Host` disagree?

**Hint:** Yes; listener routing/hostname policies must handle mismatches and never route unknown hosts to admin backends.

### Question 9 – Why cannot `X-Forwarded-For` be trusted unconditionally?

**Hint:** Clients can inject headers; trust metadata only after normalization along verified trusted proxy chains.

### Question 10 – When can a public IPv6 listener break a "WAF-only" policy?

**Hint:** When `A` points via WAF while `AAAA` or IPv6 routing points directly at the origin/backend.

### Question 11 – When a request returns HTTP 403, what evidence identifies which layer rejected it?

**Hint:** Request ID, gateway/mesh policy verdicts, JWT validation outcome, and backend business authorization logs.

### Question 12 – Why does a NetworkPolicy allowing only gateway Pods not replace API authorization?

**Hint:** Requests traversing the gateway carry diverse users/permissions; backends must still verify user, tenant, and object rights.

### Question 13 – How must `hostPort`/`NodePort` and `hostNetwork` be verified?

**Hint:** Inventory cloud/node listeners and host-path policies; never assume Pod-based NetworkPolicy stops all host packets.

### Question 14 – How does ambient mesh alter reasoning about Gateway→backend policies?

**Hint:** L4 dataplanes, L7 waypoints, and peer identities at policy hooks differ from sidecars; check configs and effective enforcement.

### Question 15 – If backend logs show a request absent from gateway logs, is bypass proven?

**Hint:** Not yet. It could be sampling, missing correlation, or valid internal calls; correlate identity, path, and log coverage.

### Question 16 – Why should every `HTTPRoute` author not be granted rights to edit gateway TLS Secrets?

**Hint:** They could alter server identity, leak private keys, or cause outages; separate cert operations from route ownership.

### Architecture design exercise

An e-commerce platform runs **public checkout**, **Orders API**, **Billing API**, **PostgreSQL**, a **service mesh**, Kubernetes **Gateway API**, a public cloud load balancer, CDN/WAF, and partner VPN connectivity. The gateway serves Internet customers plus a separate partner-API listener requiring client certificates.

Deliver:

1. Diagram **`client → DNS/CDN/WAF/LB → ingress gateway → mesh workload → data`**, marking TLS termination/passthrough at every hop.
2. List the **public exposure inventory**: hostnames, IPv4/IPv6, listeners, Services, NodePorts, origins, private VPN routes.
3. Design **`GatewayClass`/`Gateway`/`HTTPRoute`**, restricting hostnames/listeners and route attachment.
4. Describe **`ReferenceGrant`** when a Route in `edge` targets a backend in `payments`.
5. Design **mTLS for gateway→Orders/Billing**, covering workload identities, trust domain, and policies allowing only the gateway to reach backends.
6. Describe **client→partner gateway mTLS**: client CA, cert mapping, and revocation strategy.
7. Separate **TLS, mesh mTLS, JWT audience/scope, and resource-level authorization** in Orders/Billing.
8. Design **NetworkPolicy/cloud firewalls** to block direct backend origins and guard node/host/public LB paths.
9. Define the **trusted proxy chain** and safe handling of `X-Forwarded-For`/`Forwarded`/PROXY protocol.
10. Account for gRPC/WebSockets if used: connection lifetimes, method authorization, request limits.
11. Propose RBAC boundaries across **platform, security, and application** teams for Gateways, routes, TLS Secrets, mesh policies, and IAM.
12. Create at least **ten positive/negative tests** covering unknown hosts, wrong audiences, missing scopes, wrong principals, IPv6 bypasses, NodePorts, and cert expiry.
13. Design log correlation across **cloud LB, WAF, gateway, mesh policy, and API/database logs**.
14. Write a runbook for discovering a new `LoadBalancer` Service exposing Orders API outside the WAF.
15. Define rollout/rollback criteria and security gates before switching gateway controllers, mesh modes, or trust domains.

**Passing criteria:** **one and only approved public paths are served**, gateway/backends guarantee right TLS and identities, callers pass right authorization checks, and **unauthorized backend alternate paths are blocked with telemetry proof**.

## 30. Key Takeaways

- **An ingress gateway is a logical entry point**, whereas public exposure belongs to **every path able to reach a resource**; inventory LoadBalancers, NodePorts, origins, IPv6, and hybrid routes.
- **Cloud LoadBalancers, Kubernetes Ingress/Gateway API, mesh gateways, and WAFs carry distinct duties**; declaring one resource does not enforce every layer.
- **TLS termination, passthrough, and re-encryption define different boundaries**; never assume HTTP WAF/JWT L7 policies execute on proxies that do not decrypt HTTP.
- **Client→gateway mTLS and gateway→workload mTLS authenticate different peers**; the gateway's mesh identity is never the Internet user's identity.
- **`STRICT` mTLS alone is insufficient** if other mesh workloads can reach backends; enforce authorization by **principal and operation**.
- **Gateway API `allowedRoutes` governs route attachment; `ReferenceGrant` governs cross-namespace references**—neither replaces application authorization.
- **Route hosts/SNI/paths, TLS Secrets, and forwarded headers must stay inside configured trust boundaries**; never trust client-supplied metadata.
- **Backends must still validate token audiences/scopes and resource/tenant rights**, even after gateway authentication.
- **NetworkPolicy/cloud firewalls, WAF/DDoS, rate limiting, mesh policies, and TLS** complement one another; none fully replaces the others.
- **Public IPv4/IPv6, alternate origins, and host/NodePort paths** require independent testing to eliminate gateway bypasses.
- **Gateway API/controllers, sidecar/ambient meshes, and policy extensions have implementation-dependent semantics**; verify status, enrollment, policy verdicts, and live paths.
- **Certificates, `Gateway`/`HTTPRoute`/`ReferenceGrant`, mesh policies, and public LBs** require owners, RBAC, IaC reviews, drift detection, and rollback plans.
- **HTTP 200, HTTP 403, or a single missing log never proves security state alone**; combine evidence from networking, TLS, gateways, meshes, and applications.
- **Positive and negative test suites in authorized environments** form the bedrock proving valid traffic works while unauthorized flows fail at the exact right layer.
