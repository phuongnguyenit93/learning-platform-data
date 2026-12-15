# Egress Gateways and Outbound Boundaries: Controlling Traffic Leaving a Service Mesh with mTLS and Network Policies

Within the **Service mesh and mTLS** chapter of the **SECURITY_NETWORK_SECURITY** module, an **egress gateway** is a forwarding point designed to centralize and observe connections from workloads inside the mesh to systems **outside the mesh's administrative domain**. Destinations may include Internet partner APIs, payment processors, SaaS platforms, external databases, on-premises systems over VPN, or internal systems in another trust domain.

The goal goes far beyond simply "letting apps reach the Internet": the architecture must define **who may send, where they may send, using which protocol and identity, whether traffic is forced through the gateway, how the gateway and final target authenticate, and whether logs prove policy enforcement**. Deploying an egress proxy while workloads retain direct outbound paths **does not automatically create a security boundary**. Likewise, mTLS between a sidecar and the gateway does not prove the connection from the gateway to the external service is encrypted or properly validates destination identity.

This lesson focuses on **Kubernetes-based service mesh** architectures, using familiar **Istio/Envoy** terminology for illustration while noting dependencies on **sidecars, ambient mode, Gateway API, CNIs, and versions**. Linkerd or other meshes do not necessarily share identical configuration resources or gateway semantics; therefore, **never apply Istio examples directly across all service meshes**.

After this lesson, you will be able to:

- Distinguish **outbound boundary, egress gateway, ingress gateway, Internet gateway, NAT gateway, firewall, forward proxy, and API gateway**.
- Diagram **workload → sidecar/ztunnel/waypoint → egress gateway → external service**, separating logical paths from actual data planes.
- Distinguish **internal mesh mTLS, TLS passthrough, TLS origination, end-to-end TLS, and HTTPS proxying**; identify where HTTP payloads are visible.
- Understand the roles of **`ServiceEntry`, `VirtualService`, `DestinationRule`, `Gateway`, `AuthorizationPolicy`, `PeerAuthentication`, and `outboundTrafficPolicy`** in Istio along with version caveats.
- Explain why **`REGISTRY_ONLY`, DNS/SNI allowlists, or gateway routing alone cannot stop direct egress bypass**.
- Design multi-layer controls combining **Kubernetes NetworkPolicy/CNI, host/cloud firewalls, IAM, NAT, DNS policies, workload identity, mTLS, and egress gateway authorization**.
- Troubleshoot **TLS errors, DNS drift, gateway 503/504s, upstream retries, policy rejections, shifting SNAT source IPs, missing sidecar injection, and gateway failover**.
- Build **positive/negative/bypass tests**, resilience, observability, and safe change/incident playbooks.

## 1. What Is an Egress Gateway, and Where Does the Outbound Boundary Sit?

### 1.1. Egress vs. ingress

**Ingress** typically brings external requests into a cluster/mesh service. **Egress** carries requests initiated by internal workloads out to another network or trust domain.

~~~mermaid
flowchart LR
    U["External user"] --> I["Ingress gateway"]
    I --> A["Service A in mesh"]
    A --> B["Service B in mesh"]
    B --> E["Egress gateway"]
    E --> X["Partner API / SaaS / on-prem"]
    A -. "Telemetry and identity" .-> O["SOC / SRE"]
    E -. "Egress policy and logs" .-> O
~~~

This is an **intended flow diagram**, not proof packets are forced through the gateway. Direct **B → X** paths must be blocked at effective layers if policy requires all external traffic to funnel centrally.

### 1.2. Components that are not synonymous

| Component | Primary function | Limits to remember |
| --- | --- | --- |
| **Mesh egress gateway** | Envoy/proxy point forwarding external traffic per mesh routing/policy | Does not automatically block bypasses at kernel, Pod, node, or cloud layers |
| **Ingress gateway** | Accepts external client requests into internal services | Does not automatically control Pod outbound traffic |
| **Internet gateway / route gateway** | Connects VPC/subnets to external networks per cloud provider | Does not understand workload SPIFFE identities or HTTP methods by default |
| **NAT gateway / SNAT** | Translates source addresses for outbound connections | Does not authenticate destinations; not equivalent to a firewall |
| **Network firewall / NVA** | L3/L4 or L7 filtering at routing/enforcement points | Protects only packets traversing it |
| **Forward proxy** | Client-configured proxy for external resources, e.g., HTTP CONNECT | AuthN/authZ, TLS, and app integration differ from mesh egress |
| **API gateway** | Enforces client-to-API policies, usually at API edges | Does not replace node-wide route policies or Egress NAT |
| **DNS resolver / DNS firewall** | Resolves and filters domain names when clients use that resolver | Cannot stop direct-IP connections or DoH |

### 1.3. An outbound boundary is a set of controls, not a single Pod

Suppose policy mandates only workloads in namespace **`payments`** may call payment API **`api.partner.example`**. The boundary must answer at least five questions:

1. **Identity:** which app/ServiceAccount has permission to go outbound?
2. **Destination:** which domains, IPs, ports, protocols, and endpoint verification levels are permitted?
3. **Path:** is traffic genuinely forced through the approved gateway/NAT/firewall?
4. **Data protection:** are workload-to-gateway and gateway-to-partner encrypted and authenticating identities properly?
5. **Evidence:** can you correlate workload identity, policy decision, gateway flow, and partner receipt?

If any layer is missing, the boundary may have gaps even while the egress gateway appears healthy.

## 2. Defining the Mesh Trust Boundary

Inside a mesh, workloads can receive **workload identities** and short-lived certificates under a **trust domain**. External partners outside the mesh, however, typically lack mesh-CA certificates and do not understand internal SPIFFE identities.

~~~text
Trust Domain A: Internal service mesh
  Namespace payments
    invoice-service (identity: cluster.local/ns/payments/sa/invoice)
      -> local data-plane proxy
      -> egress gateway inside mesh management domain

Boundary A -> B:
  Egress gateway
      -> External API: api.partner.example:443
         (TLS trust per external service's CA/certificate policy)

Trust Domain B: Partner service
  Does not automatically accept internal SPIFFE identity as a partner account.
~~~

### 2.1. Trust domains differ from network namespaces

- **Kubernetes namespaces** organize workloads and RBAC/policy scopes.
- **Mesh trust domains** define PKI/identity scopes for workload authentication.
- **Network zones/VPCs/subnets** define routing paths and L3/L4 enforcement points.
- **External application identity** may use OAuth, API keys, partner-issued client certs, or other mechanisms.

These four concepts are not interchangeable. A Pod's ServiceAccount feeds workload identity; it **does not automatically become a valid account on a partner API**.

### 2.2. An outbound request requires identity and destination controls

| Item | Example | What to control |
| --- | --- | --- |
| **Source workload** | `payments/invoice` | ServiceAccount, Pod labels, mesh identity, mesh enrollment rights |
| **Logical target** | `api.partner.example` | `ServiceEntry`/route/allowed destinations and TLS identity |
| **Real network target** | One or more IP/CDN addresses | DNS answers, routing, firewalls/NAT, IPv4/IPv6 |
| **Port/protocol** | TCP 443, HTTPS | Protocol detection, TLS mode, SNI, TCP/HTTP policies |
| **Partner credential** | OAuth token or client mTLS cert | Secret storage, credential audience, rotation, least privilege |
| **Policy outcome** | Allow or deny | Where enforced, under which identity, and what is logged |
| **External operation** | `POST /v1/payments` | Partner API authorization, idempotency, request logging |

Allowing **TCP 443** to the Internet is **far too broad** when the goal is "only call partner API." Conversely, putting an FQDN allowlist inside a proxy that Pods can bypass is also insufficient.

## 3. Data Plane Flows: Direct Egress vs. Egress via Gateway

### 3.1. Model without a mandatory egress gateway

~~~mermaid
flowchart LR
    A["App container"] --> P["Sidecar / proxy"]
    P -->|Direct external route| N["Node / VPC NAT"]
    N --> X["External service"]
    P -. "Mesh observability" .-> O["Monitoring"]
~~~

This suits lower-risk workloads where **network firewalls and workload identity** suffice. It does not, however, funnel traffic through a central egress point offering **fixed source IPs, centralized certificates, or per-partner policies**.

### 3.2. Egress gateway model

~~~mermaid
flowchart LR
    A["App container"] --> S["Workload data-plane proxy"]
    S -->|Inner mesh identity/mTLS| G["Egress gateway"]
    G -->|External TLS/TCP per policy| F["Cloud firewall / NAT"]
    F --> X["Partner API"]
    G -. "Gateway logs/metrics" .-> O["SIEM / SRE"]
    F -. "Egress IP/flow logs" .-> O
~~~

Depending on mesh and configuration, workload–gateway traffic can use **mesh-managed mTLS**; gateway–external service traffic may use **TLS passthrough, TLS origination, or unencrypted TCP**. Never assume that because the first hop uses mTLS, **the entire end-to-end path** is secured.

### 3.3. Hops to verify

1. **Application initiates request** to hostname/port.
2. **Outbound traffic capture** diverts connections through the data-plane proxy if enrolled and within interception scope.
3. **Service discovery/routing policy** directs traffic to the gateway instead of directly to external IPs.
4. **Gateway inbound policy** authenticates the workload/proxy identity and permits only authorized sources.
5. **Gateway outbound route/cluster** selects the external service and sets up TLS/transport per policy.
6. **Node firewall/NAT/VPC routing** forwards packets to external IPs; source addresses may undergo SNAT.
7. **External service** validates credentials/application identity and responds.
8. **Return path** traverses stateful devices, timeouts, and proxies cleanly.

Failures at any hop can surface as **timeouts/503/504/TLS errors** at the client. Never blame every outbound error on "the mesh blocked it."

### 3.4. Control plane does not carry data plane traffic

In architectures like Istio, the control plane distributes configs/identities and Envoy processes requests. The control plane **does not sit on the data path of every request**.

Inspecting Kubernetes config resources alone is therefore insufficient; examine **actual distributed proxy configs**, listeners/clusters/routes, and **gateway flows/logs**.

## 4. Key Decisions: What Does the Gateway Do vs. Not Do?

**A gateway can help by:**

- Centralizing **external destination routes** and **policy evidence**.
- Enforcing gateway-level **client identity authorization** and controlling which partners are reachable.
- Acting as a **TLS origination** point or handling proxy protocols where configured.
- Providing **inbound mTLS between mesh proxies** and the gateway.
- Egressing traffic through a **designated NAT/firewall/EIP zone**.
- Applying **circuit breakers, timeouts, retries, connection pools, access logs, and metrics**.
- Supporting **credential/secret custody** at an isolated point separated from apps in appropriate models.

**A gateway does not automatically ensure:**

- Every Pod has a sidecar or outbound interception.
- **`hostNetwork`, privileged workloads, unmeshed Pods, raw sockets, direct IPs, alternate DNS, HTTP CONNECT/DoH** are blocked.
- Node/VPC firewalls prevent Internet egress outside the gateway.
- An FQDN in `ServiceEntry` always maps to approved IPs and the expected TLS peer identity.
- The gateway itself cannot be abused to call arbitrary targets.
- Partners see a fixed IP solely because a gateway Pod exists.
- External requests avoid leaking sensitive data, duplicate retries, or API quota overruns.

**Principle:** an egress gateway is an **auditable enforcement point**, yet becoming a **mandatory outbound boundary** requires **an independent enforcement layer below the Pod/mesh** prohibiting bypasses whenever security needs are high.

## 5. Istio: Relevant Resources and Policies

A sidecar-based Istio architecture may use the following resources. Exact names, CRD API versions, Gateway API support, and behaviors depend on version/installation mode.

| Mechanism | Primary role | Do not misunderstand as |
| --- | --- | --- |
| **`ServiceEntry`** | Registers external host/ports/resolution in mesh service registry | Not a network firewall or proof of external identity |
| **`VirtualService`** | Routes HTTP/TLS/TCP traffic per matching host/gateway | Configured routes do not stop Pods from bypassing proxies |
| **`DestinationRule`** | Outbound cluster policy: mTLS, subsets, pools, TLS, resilience | TLS mode on one hop does not protect other hops |
| **`Gateway`** | Configures listeners/servers at selected proxy gateways | Resource alone does not deploy Pods/firewalls or force routing |
| **`AuthorizationPolicy`** | L7/L4 authorization per proxy capability, identity, action, match | Does not block raw traffic outside data-plane proxies |
| **`PeerAuthentication`** | Sets mTLS mode between workloads/proxies per scope | `STRICT` does not validate TLS out to external SaaS |
| **`Sidecar` resource** | Restricts service visibility and proxy config scope | Not equivalent to an egress firewall |
| **`outboundTrafficPolicy`** | How proxies handle unlisted hosts: `ALLOW_ANY` or `REGISTRY_ONLY` | **`REGISTRY_ONLY` is not a security firewall** and cannot prevent data-plane bypass |
| **Kubernetes `NetworkPolicy`** | L3/L4 Pod egress/ingress when enforced by CNI | Standard NetworkPolicy lacks native FQDN allowlists |
| **Cloud/host firewall** | L3/L4 egress, NAT, and routing security at network boundary | Does not understand SPIFFE/ServiceAccount identities without extra tooling |

### 5.1. `ServiceEntry` only registers destinations

Example registering an external HTTPS service in Istio:

~~~yaml
# Illustrative Istio API; check installed CRD version.
apiVersion: networking.istio.io/v1
kind: ServiceEntry
metadata:
  name: approved-partner-api
  namespace: payments
spec:
  hosts:
    - api.partner.example
  location: MESH_EXTERNAL
  ports:
    - number: 443
      name: tls-partner
      protocol: TLS
  resolution: DNS
~~~

**`api.partner.example`** is a documentation hostname, not a live endpoint. This config registers a hostname/port in mesh service discovery. It **does not** automatically:

- Force all traffic to that hostname through the egress gateway.
- Block other hostnames at node/cloud networks.
- Prove Pods can connect only by hostname rather than direct IP.
- Configure application certificate validation or partner credentials.
- Create Kubernetes NetworkPolicies or firewall rules.

Enforcing gateway traversal requires **active routing rules**, gateway listeners, and layers blocking direct egress.

### 5.2. `ALLOW_ANY` and `REGISTRY_ONLY`

In Istio, outbound mesh policy supports modes like **`ALLOW_ANY`** and **`REGISTRY_ONLY`** per capability/version:

- **`ALLOW_ANY`:** proxies pass traffic for unlisted external destinations via corresponding passthrough/unknown-external handling.
- **`REGISTRY_ONLY`:** proxies reject unknown external destinations absent from the mesh service registry.

**Important warning:** `REGISTRY_ONLY` is not a complete security boundary. Unintercepted workloads, privileged Pods, or non-proxy network paths can still go direct if host/CNI/firewalls allow. Nor does `ServiceEntry` verify application identity or prove a domain/IP is trustworthy.

### 5.3. Routing rules and `Gateway` resources alone are not enough

To route HTTPS traffic through an egress gateway, examine:

1. **Port/protocol detection** at the workload sidecar.
2. **Outbound `VirtualService`** matching exact host/port and HTTP or TLS/SNI.
3. **Egress `Gateway` resource** with selectors matching the real proxy workload and right port/listener.
4. **`DestinationRule`** and mesh mTLS to the gateway if required by design.
5. **Onward routing at the gateway** to the external host/cluster.
6. **Gateway egress permissions**, DNS resolution, external TLS semantics, and network SNAT/firewalls.
7. **Negative bypass tests** after deployment.

Never copy a sample egress gateway manifest from another version assuming mTLS, TLS origination, listener filter chains, and routing align. In particular, **TLS passthrough** and **gateway TLS termination/`ISTIO_MUTUAL`** must match cleanly across hops.

### 5.4. A complete policy specification goes beyond CRDs

~~~yaml
# PSEUDOCONFIG for architecture review; NOT an Istio CRD.
policy_id: MESH-EGRESS-008
source:
  namespace: payments
  service_account: invoice
  workload_identity: cluster.local/ns/payments/sa/invoice
destination:
  hostname: api.partner.example
  port: 443
  protocol: HTTPS
  require_valid_tls_server_identity: true
path:
  local_proxy: required
  approved_egress_gateway: payments-egress
  gateway_mesh_mtls: required
  direct_egress_from_workload: denied_at_network_layer
  external_egress_via_approved_firewall_nat: true
authorization:
  source_identity_allowlist: ["payments/invoice"]
  partner_application_credentials: scoped_and_rotated
observability:
  workload_id: recorded
  gateway_policy_decision: recorded
  destination_and_tls_outcome: recorded
  external_source_ip: verified
~~~

This is a **target specification**; teams must translate each field into **Istio/Envoy policies, Kubernetes CNI rules, cloud firewalls/NAT, certificate management, and logging**.

## 6. TLS Passthrough, TLS Origination, and Hop-by-Hop mTLS

This is one of the most confusing areas. An outbound connection can involve multiple TLS layers or split trust across hops.

### 6.1. TLS passthrough to an external service

~~~text
Application client:
  Initiates HTTPS/TLS toward api.partner.example
         |
         v
Local sidecar:
  Routes by observable host/SNI/metadata
         |
         | mesh-to-egress mTLS (if configured)
         v
Egress gateway:
  Forwards outer/inner stream per route without decrypting HTTP
         |
         | Application's end-to-end TLS continues to partner
         v
External HTTPS server:
  Terminates application TLS session; client checks certificate
~~~

In **TLS passthrough**, the gateway typically sees **transport metadata, addresses, ports, and SNI when present**, yet cannot read **HTTP paths, headers, or bodies inside TLS**. Thus, never assume the gateway enforces HTTP method/path authorization on undecrypted content.

### 6.2. TLS origination at the gateway

~~~text
Application -> Mesh proxy -> Egress gateway -> HTTPS partner

Application/gateway-side protocol:
  May be internal HTTP or another design-specified protocol

Gateway:
  Actively initiates TLS to external partner
  Validates server cert chain, hostname, and trust anchors
~~~

**TLS origination** lets the gateway centrally manage certificate validation, SNI, partner mTLS client certs, or proxy policies. However, wherever TLS terminates and re-originates becomes an **authorized plaintext inspection point** and **trust boundary**. Crucially, **never leave the application–gateway segment unencrypted over untrusted networks** just because gateway–partner uses HTTPS; protect internal hops with mesh mTLS within scope.

### 6.3. TLS termination + re-encryption

Some architectures need the gateway to **see HTTP** to inspect methods/paths/headers and enforce audits. The gateway can terminate an authorized TLS session, enforce policies, and originate another TLS session to the partner.

Benefits include enforcing **application-layer controls**; trade-offs include:

- The gateway processes plaintext, creating data exposure risk in logs/memory.
- **Certificate/private key** governance and rotation grow more complex.
- End-to-end authenticity semantics shift unless clients explicitly trust the proxy model.
- Advanced protocols like HTTP/2/gRPC, WebSockets, and streaming require compatibility testing.

Never enable TLS interception solely out of curiosity to read URLs; require **business justification, threat modeling, appropriate consent/compliance, and PKI design**.

### 6.4. Comparison table

| Pattern | Who terminates external app TLS? | Does gateway read HTTP content? | Which identities are verified? |
| --- | --- | --- | --- |
| **TLS passthrough** | External server, with client app | Usually no | Client app must verify external server; mesh may verify identity up to gateway |
| **Gateway TLS origination** | Gateway creates new TLS to external server | Possibly, if prior request is understandable HTTP | Gateway verifies external cert/SAN; internal path protected by authN/mTLS |
| **Gateway TLS termination + re-encrypt** | Gateway terminates inbound TLS then initiates outbound TLS | Yes, per protocol/policy | Both inbound client/gateway TLS identity and outbound partner identity needed |
| **Plain TCP forwarding** | Potentially no TLS | Protocol-dependent | No automatic confidentiality/integrity |

### 6.5. Istio mTLS is not partner mTLS

A workload identity like **`cluster.local/ns/payments/sa/invoice`** works within mesh mTLS. External partner services may require a **client mTLS certificate signed by a partner-trusted PKI**, rejecting the mesh CA.

Distinguish clearly:

- **Mesh mTLS:** workload/sidecar ↔ egress gateway, proving the caller inside the mesh trust domain.
- **External TLS:** egress gateway or app ↔ partner, verifying partner hostname/certificate.
- **External mutual TLS:** adds a partner-specific client certificate with its own secret custody and rotation.
- **Application authorization:** OAuth/API keys/scopes/business permissions—never granted automatically by mTLS success.

## 7. Workload Identity and Gateway Access Control

### 7.1. Use identity rather than just source IP

NATed Pod IPs are ephemeral and reused. In a mesh, workload identity typically binds to a **Kubernetes ServiceAccount** and certificate via mesh CA/SDS/xDS or equivalent.

For example, policy permits **`payments/invoice`** to use the egress gateway toward a partner while blocking **`analytics`** services from calling that partner.

**Gateway inbound authorization** can check **`source.principals`** when mTLS is genuinely established and the proxy obtains trusted identity. Never base policies on a client-supplied **`X-Service-Account`** header unless a verified trusted proxy layer set it after authentication.

### 7.2. Conditional `AuthorizationPolicy` example

~~~yaml
# Istio AuthorizationPolicy example. DO NOT apply blindly to a shared production gateway.
# Selector 'istio: egressgateway' and identities depend on your cluster.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-invoice-egress-gateway
  namespace: istio-system
spec:
  selector:
    matchLabels:
      istio: egressgateway
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/payments/sa/invoice"
~~~

Key conditions:

- Policy **`selector` must match exact gateway Pods**, never accidentally matching ingress/other gateways.
- This rule applies at **gateway inbound** and **does not restrict external destinations** yet; matching routing/destination policies are required.
- Once an **`ALLOW` policy applies to a workload**, unmatched requests are denied per Istio semantics; copying this onto a shared gateway serving many namespaces **breaks all other legitimate clients**.
- **`source.principals`** relies on authenticated mesh identity; if mTLS is absent, principals will not populate as expected.
- Pair with **port/host/destination-specific policies** per product/protocol capabilities, and test required internal health/control-plane flows.
- **ServiceAccount/RBAC permissions to edit `AuthorizationPolicy`** are part of security: actors able to modify policies can reopen the gateway.

### 7.3. When source identity is lost

If the gateway sees only a node IP, a non-mTLS TCP peer, or self-declared client headers, it cannot reliably infer **`payments/invoice`**.

Verify:

1. Does a **sidecar/ambient data plane** genuinely manage the workload?
2. Is mTLS established between source and gateway with matching cert chain/trust domain?
3. Does the gateway extract identity from the **TLS peer** rather than an unprotected header?
4. Do ServiceAccount, Pod, and namespace match?
5. Are cert distribution, rotation, and node clocks healthy?
6. Is there unidentified **`hostNetwork`/DaemonSet or sidecar bypass** traffic?

### 7.4. External application credentials

A mesh identity does not replace partner **API tokens/OAuth/client certs**. Restrict:

- **Scopes/permissions** at the partner side.
- **Secret distribution** solely to the point terminating/originating app TLS.
- Rotation, secret access audits, and blocking raw `Authorization` header logs.
- **Retries/idempotency** on side-effecting operations.
- Credential separation across **dev, staging, production**, and tenants.

## 8. DNS, FQDN, IP, SNI, and Hostname Validation

### 8.1. A hostname is not a static IP address

External host **`api.partner.example`** may resolve to multiple IPv4/IPv6 addresses shifting via CDN/load balancing. FQDN-based gateway policies must coordinate:

- **DNS resolution** inside mesh/gateway and proxy resolvers.
- **Cloud firewalls** if supporting domain policies or updated IP feeds.
- **TLS server certificate hostname validation**; certificate names must match expected identities.
- **SNI/TLS handling** per protocol/version; never assume SNI always stays plaintext (e.g., future ECH).
- **DNS TTL/caching/failover**; never hardcode IPs from a single `nslookup`.

### 8.2. SNI is not trusted endpoint proof

**SNI** in ClientHello tells a TLS endpoint which hostname the client aims to reach; proxies often route based on SNI. However:

- SNI is client-chosen and **does not authenticate the destination**.
- SNI host, DNS hostname, cert SAN, and HTTP Host/`:authority` may disagree under misconfiguration or abuse.
- With **TLS passthrough**, the gateway cannot read HTTP Host/path for further checks.
- With **ECH**, hostname metadata may no longer be visible in classic plaintext TLS; SNI-dependent policies require compatibility review.
- Certificate verification must run properly at the TLS-originating client/gateway; **SNI routing does not replace certificate validation**.

Therefore, using SNI as a **routing hint/policy condition** must combine with **TLS identity validation, source authorization, network controls, and upstream identity**.

### 8.3. DNS bypass and direct IP

A Pod can evade approved DNS by:

- Connecting directly to an **external IP** if L3/L4 paths allow.
- Querying a **custom resolver, DoH/DoT, or hardcoded IPs**.
- Reaching an **external proxy** to fetch banned hosts indirectly.
- Using **IPv6** when policies govern only IPv4.

If policy requires **all external traffic via the gateway**, block these paths at **CNI/host/cloud routing/firewalls**, not merely with a DNS allowlist.

### 8.4. Warning on TLS origination

When the gateway originates TLS, verify:

1. **SNI/server hostname** sent to the external peer.
2. **CA trust store** used by the gateway.
3. Whether **SAN/hostname verification** is enabled with proper semantics for that proxy version.
4. No accidental **`insecureSkipVerify`** or disabled chain checks exist.
5. Any **client certificate** for external mTLS belongs to that partner and scope.
6. Trust anchors, expiry, OCSP/CRL, or certificate status checks per capabilities/requirements.

Encryption **without verifying exact peer identity** fails to stop connections to spoofed servers.

## 9. Forcing Outbound Traffic Through the Gateway

### 9.1. Why configuring `VirtualService` alone is insufficient

Even with egress gateway routing rules, a Pod may still:

- Run **without a proxy** if injection is disabled on the namespace or bootstrapping fails.
- Run **ambient** without traffic passing the assumed policy layer.
- Use **`hostNetwork`/privileged mode, alternate CNI interfaces, or capabilities** bypassing standard interception.
- Use uncaptured ports/protocols or **`excludeOutboundPorts`/`IPRanges`**.
- Connect straight to external IPs or use external tunnels/proxies.
- Deploy in a **namespace/cluster/zone** missing those policies.

Proxy traffic policies govern only traffic **handled by the proxy**. Network security must block **direct egress** where sources cannot alter it—typically at CNI/host/VPC/firewalls.

### 9.2. Two enforcement rings

~~~mermaid
flowchart TD
    A["Workload Pod"] --> P{"Has mesh proxy/capture?"}
    P -->|Yes| R["Mesh route/policy: to egress gateway"]
    P -->|No/bypass| N{"CNI/host/cloud egress enforcement"}
    R --> G["Egress gateway"]
    N -->|Deny direct Internet| D["Drop + audit"]
    N -->|Approved exception policy| X["Explicit exception path"]
    G --> F["Approved firewall/NAT"]
    F --> E["Partner service"]
~~~

The **primary path** routes through the gateway via the mesh. The **guardrail ring** is network firewalls/policies allowing workloads to reach only essential internal targets and the egress gateway, denying direct Internet. Depending on CNI, sidecar/Pod traffic may traverse Service IPs or node paths with different NAT ordering; test **real enforcement**.

### 9.3. Legitimate exceptions you must retain

You cannot blindly block **all Pod egress except the gateway** without accounting for:

- **DNS** to approved resolvers.
- **Mesh control plane** for xDS/SDS/certificates, often on dedicated ports/Services.
- **Kubernetes API** for workloads/controllers that genuinely need it.
- Authorized **internal service-to-service traffic**.
- **Metrics/logging/telemetry** and runtime/identity dependencies.
- Platform **node-level CNI/CSI, admission/controllers, and health probes**.

Blocking these bootstrap connections prevents Pods from getting configs/certs, breaking apps and tempting operators into opening "Any–Any" during outages.

### 9.4. Never enforce default deny without administrative paths

Every production egress change requires:

1. Flow inventory and role owners.
2. Exact map of Pod/CNI/host/mesh gateway/cert endpoints.
3. Staging tests plus **positive controls** for valid traffic.
4. Negative tests for direct Internet/IP/alternate DNS/IPv6.
5. Alerts on abnormal policy rejections/timeouts.
6. A **rollback strategy** that avoids leaving security boundaries open long-term.

## 10. NetworkPolicy as a Supporting Layer

Standard **Kubernetes `NetworkPolicy`** constrains Pod egress via **`ipBlock`, `namespaceSelector`, `podSelector`, and `ports`** when enforced by the CNI. It lacks a standard **FQDN allowlist primitive**, and enforcement for `hostNetwork`, node-local traffic, Service NAT, or multi-CNI varies.

### 10.1. Example NetworkPolicy restricting Pod egress

Assuming a workload **needs only DNS and the egress gateway**, with no other internal dependencies:

~~~yaml
# Educational example. Real usage must add mesh control-plane, internal APIs,
# and all valid dependencies; port 15443/labels must be verified.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-external-egress
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: istio-system
          podSelector:
            matchLabels:
              istio: egressgateway
      ports:
        - protocol: TCP
          port: 15443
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
~~~

**Never apply verbatim to production.** In a real cluster:

- The gateway may listen on **443, 15443, or another port**, and Service `port` → Pod `targetPort` may differ.
- Label **`istio: egressgateway`** is not mandatory across all gateway deployments.
- DNS service/Pod selectors may be **`kube-dns`, CoreDNS, or custom names**.
- Workload proxies likely need **`istiod`/xDS/SDS/CA** traffic, plus internal app dependencies.
- Service IP routing and policy evaluation hooks can make **Pod/namespace selectors behave unexpectedly** on specific CNIs.
- If the CNI does not enforce NetworkPolicy, YAML protects **nothing**.
- This policy does not block **`hostNetwork`/privileged**, node-originated traffic, or external egress from gateway Pods themselves.

### 10.2. Gateways also need an egress boundary

Even when app Pods reach only the gateway, the **egress gateway Pod** itself may hold a broad default Internet route. If an actor passes uncontrolled targets to the gateway or compromises it, the gateway becomes an **open proxy**.

Enforce:

- **Inbound authorization** strictly from trusted mesh identities.
- **Destination/port policies** limited to approved external services.
- Network egress controls from the **gateway namespace/Pod/node** to external targets or approved firewalls.
- **TLS identity validation** for external services and credential custody.
- Logging, rate/concurrency quotas, and alerts on unusual destinations.
- Separating **high-risk gateways** by tenant/trust zone if one shared gateway grows too broad.

### 10.3. Other clusters/namespaces must also be verified

A policy in `payments` **does not automatically apply** to:

- Pods in other namespaces.
- Node DaemonSets/`hostNetwork` components.
- Other clusters or tenants.
- External workloads outside Kubernetes.
- Untested sidecarless/ambient paths.

An outbound boundary is therefore a **cluster/network/cloud-level architecture**, not one manifest in an app namespace.

## 11. Static Egress IPs, NAT, Firewalls, and Partner Allowlists

A common reason for deploying egress gateways is partners permitting **only one or a few public source IPs**.

### 11.1. Egress gateways do not automatically provide static public IPs

~~~text
Workload Pod IP
   |
   v
Egress gateway Pod IP (usually private IP)
   |
   v
Node / VPC route
   |
   v
Cloud NAT / NAT appliance / outbound gateway
   |
   v
Public source IP observed at partner
~~~

The address observed by the partner **may be a NAT EIP or node SNAT IP**, not the egress gateway Pod's IP. Verify the **actual public source IP via organization-owned/authorized test endpoints or partner logs**, rather than guessing from gateway names.

### 11.2. Conditions for stable public IPs

- Routes from gateway Pods/nodes must traverse **approved NAT/firewalls** without shifting paths during failover.
- Public IPs/EIPs must be **infrastructure-managed**, never tied ephemerally to a single node.
- Across multiple zones/regions, maintain a **full list of every possible IP** used during HA/failover.
- IPv6 may route/address differently from IPv4 SNAT and needs separate policy.
- Partners must confirm **allowlist scope and change processes**.
- Network IP remains a network signal and never replaces **partner API authentication**.

### 11.3. Cloud firewalls and routing

| Layer | Goal | Evidence |
| --- | --- | --- |
| **Workload CNI/NetworkPolicy** | Pods cannot reach Internet directly outside approved paths | Negative direct-IP tests, policy hit counts |
| **Gateway Pod/node firewall** | Only egress gateway reaches approved destinations/ports | Network rules + flow logs |
| **VPC/VNet subnet route** | Gateway egress flows through approved NAT/NVA/firewall | Effective routes, NAT/session logs |
| **Cloud security groups/NSGs** | Constrain sources/destinations per provider primitives | Ingress/egress policy reviews |
| **External partner allowlist** | Partner admits only approved static public IPs | Partner connection logs, agreed IP inventory |
| **TLS/app auth** | Exact server, client, and credentials permitted | Cert validation, HTTP 401/403, audits |

**Routes can exist while firewalls deny, and firewalls can allow while routes fail.** Check both directions and **SNAT/return paths**.

### 11.4. Traffic splitting and failover

With multi-zone egress gateways, topologies may look like:

~~~mermaid
flowchart LR
    A["Workloads zone A/B"] --> G1["Egress GW A"]
    A --> G2["Egress GW B"]
    G1 --> N1["Approved NAT IP A"]
    G2 --> N2["Approved NAT IP B"]
    N1 --> E["Partner allowlist: A + B"]
    N2 --> E
~~~

If the partner allowlists only **IP A**, failing over to IP B breaks connections even though gateway B and the mesh are healthy. **HA must cover partners, DNS, routes, NAT, TLS, and credentials**, not just gateway Pod replicas.

## 12. Sidecar, Ambient, and Other Service Meshes

### 12.1. Sidecar-based interception

In Istio sidecar mode, Envoy typically runs inside the Pod receiving outbound traffic via capture/iptables or CNI per config. Mesh policies enforce only when traffic **actually traverses the proxy**.

Check:

- Are the namespace/Pod **injection-enabled**, and is the sidecar actually running/ready?
- Does the Pod carry **`excludeOutboundPorts`, `excludeOutboundIPRanges`**, or custom port annotations?
- Does the sidecar receive **xDS configurations, certificates, and service registry**?
- Is destination traffic **HTTP/TLS/TCP** or a protocol unsupported by the proxy as expected?
- Does the workload use **`hostNetwork`, privileged/capabilities**, or alternate host routing?

Never cite a "Pod has injection-enabled label" as proof the sidecar was injected and blocks direct egress. Inspect **runtime containers, proxy configs, and network data-plane evidence**.

### 12.2. Ambient mesh is not a renamed sidecar

In supported **Istio ambient** architectures, **ztunnel** and **waypoint proxies** differ from sidecars; policy enforcement and traffic paths depend on workload/traffic type, waypoint scope, and release capabilities.

Therefore:

- Never blindly apply **sidecar-specific iptables rules or `DestinationRule` routing** without checking ambient docs/capabilities for your cluster.
- Never assume waypoints automatically handle **every external outbound connection**.
- Evaluate **L4 identity/mTLS** and **L7 waypoint policies** separately.
- **Egress gateway constructs** evolve across Istio releases and Gateway API versions.
- When bypass prevention is critical, independent **CNI/host/cloud network enforcement** remains essential.

**Conclusion:** before designing an egress gateway, document whether the cluster uses **sidecar, ambient, mixed mode, or another service mesh**. A generic "sidecar→gateway" diagram can misrepresent the real data plane.

### 12.3. Linkerd and other meshes

Other service meshes support **outbound authorization or egress networking** differently; do not equate Istio's `ServiceEntry`/`VirtualService`/`DestinationRule`/`PeerAuthentication` CRDs with Linkerd, Consul, or other gateways.

When comparing, instead of matching resource names, ask:

1. How is workload identity issued and verified?
2. Is a **centralized outbound gateway/forward proxy** supported?
3. Is there **mandatory routing**, or proxy config only for intercepted traffic?
4. At which hop do external **TLS server validation/mTLS client auth** run?
5. Where can FQDN/IP/port filtering and **identity-based policies** be enforced?
6. Does the flow include **bypass prevention, observability, HA, and rollback**?

### 12.4. Kubernetes Gateway API vs. legacy Istio APIs

Depending on version, a mesh may use **Gateway API** resources or **Istio networking APIs**. Egress support, `TLSRoute`/`TCPRoute`/`HTTPRoute`, policy attachments, and cross-namespace references are not uniform across controllers.

A **Gateway API `Gateway`** does not inherently specify ingress vs. mandatory egress enforcement. Inspect the controller implementation, listeners/routes, `allowedRoutes`, and backend selection to confirm it governs the outbound path under review.

## 13. Protocols: HTTP, HTTPS, gRPC, TCP, and Streaming

### 13.1. HTTPS/TLS

For HTTPS to partners, distinguish:

- Routing via **SNI** from the TLS handshake when the proxy does not terminate TLS.
- Routing via **HTTP Host/`:authority`** when the gateway sees plaintext HTTP.
- Server certificate checked by the **application** under TLS passthrough.
- Server certificate checked by the **gateway** under TLS origination.
- Partner requirements for **client certificates, OAuth/API keys, or custom authorization**.

A gateway inspecting SNI **without validating the external certificate** does not prove data reached the authentic server. Conversely, a valid certificate routed under the wrong tenant/account still causes data incidents.

### 13.2. Internal HTTP and external HTTPS

An architecture may use **application HTTP from workload to local proxy**, **mTLS between proxies**, and **HTTPS from gateway to external server**. That protects designed hops, yet clarify:

- At which exact points does the request sit in **plaintext**?
- Do sidecars/gateways log headers or bodies?
- Does the gateway performing **TLS origination** verify hostnames/chains?
- Could connection pooling reuse connections across wrong identities/tenants?
- Is gateway HTTP authorization checking **parsed L7 traffic**, not a passthrough stream?

### 13.3. gRPC and HTTP/2

External gRPC commonly runs over HTTP/2 and TLS. Watch:

- **ALPN/HTTP2 negotiation** to partners.
- **gRPC deadlines/status/trailers** across termination hops.
- **Long-lived streams** and idle/read timeouts avoiding cutting valid sessions.
- **Retry semantics**: never blindly retry client/bidirectional streams or non-idempotent writes.
- Flow-control/backpressure preventing slow clients from filling proxy buffers.
- **mTLS and authorization** do not inspect protobuf message semantics automatically.

A failing external gRPC call may carry an error **`grpc-status`** even when proxy HTTP status looks normal. Monitor **transport errors, HTTP statuses, gRPC statuses, and upstream reset reasons**.

### 13.4. WebSockets, SSE, and streaming

These connections can stay **open long-term**, requiring:

| Control | Meaning |
| --- | --- |
| **Idle/read timeout** | Inactivity threshold before closing |
| **Request deadline/lifetime** | Maximum allowed duration if business requires |
| **Heartbeat/keepalive** | Detects dead peers and prevents unwanted idle drops |
| **Max concurrent streams/connections** | Prevents exhausting gateway FDs/memory |
| **Buffer/backpressure limits** | Stops slow clients holding unbounded bytes |
| **Authorization revalidation** | Re-evaluates tokens/sessions on long sessions or permission changes |
| **Per-tenant quotas** | Prevents one namespace/tenant starving the gateway |

Never stretch **every timeout to hours** just to make one SSE route work; profile per protocol/route and measure in practice.

### 13.5. Non-HTTP TCP and UDP

Some partners use **proprietary TCP protocols**; meshes must route and authorize within supported capabilities, often checking only **L4 destination/source/port**. Without protocol termination, the gateway is blind to app payloads.

**UDP** takes different paths from TCP/TLS and is not supported equally for egress across all meshes/gateways. Never assume TLS/HTTP routing automatically covers UDP DNS, QUIC/HTTP3, or custom UDP protocols.

### 13.6. Protocol sniffing and port naming

In Istio, **service port names and protocol declarations** affect traffic classification. Misdeclaring HTTPS as HTTP or mixing TLS/TCP causes:

- HTTP routes failing to match.
- Wrong mTLS filter chains selected.
- Gateway returning 404/503 or resetting connections.
- TLS origination failing or producing broken **TLS-inside-TLS**.
- Missing method/path logs despite assuming HTTP visibility.

When troubleshooting, verify **actual client protocol, `ServiceEntry` port definitions, listener filter chains, `VirtualService` matches, and TLS modes**.

## 14. Zero Trust Egress by Application/Tenant Identity

An organization-wide shared gateway reduces outbound paths yet creates a **blast radius** if policies are overbroad.

### 14.1. Policies by namespace and service account

Example:

| Workload identity | Valid destination | Protocol | Privilege level |
| --- | --- | --- | --- |
| **`payments/invoice`** | `api.partner.example` | HTTPS 443 | Only approved transactions and narrow scopes |
| **`billing/report`** | `report.vendor.example` | HTTPS 443 | Read-only/batch reports, separate quota |
| **`observability/agent`** | `collector.example` | HTTPS or approved protocol | Telemetry only; avoid sending secrets |
| **`development/debug`** | Controlled lab endpoint | HTTPS 443 | Zero production credentials |
| **`unknown/unmeshed workload`** | No default external egress | — | Network-level deny; exceptions by approval |

**`.example`** hostnames are illustrative only.

### 14.2. Never substitute DNS names for authorization

"Allowed to call `api.partner.example`" does not mean allowed to **`POST /admin`**, access every account, or upload sensitive data. Under TLS passthrough, the gateway **lacks HTTP visibility** to decide by path/method; you need:

- Scoped **application/partner-side IAM/API authorization**.
- Separate credentials per app/tenant.
- Contract/schema validation and data egress controls for sensitive payloads.
- An L7-capable gateway or explicit application proxy where endpoint-level control is mandatory.

### 14.3. Splitting shared gateways for high risk

Consider **dedicated gateways for payments, sensitive data, large tenants, or partners needing custom client mTLS** when:

- Key/certificate custody differs.
- Compliance mandates isolated audit/log retention and network zones.
- Partner allowlists demand distinct public source IPs.
- One gateway failing or saturating would impact the whole organization.
- L7 policies and request/response inspection differ.

Conversely, more gateways increase **TLS/cert rotation, HA, DNS, NAT/IPAM, monitoring, and operational overhead**. Decide from threat models and SLOs rather than blindly maximizing gateway counts.

## 15. Observability: One Gateway Log Is Insufficient Proof

### 15.1. Correlating evidence hop by hop

~~~text
APP Pod / identity / request ID
  -> Workload proxy outbound listener/cluster
  -> Gateway inbound listener + mTLS peer principal
  -> Gateway route/destination + TLS outcome
  -> Node/cloud firewall/NAT public source IP
  -> Partner server audit + application transaction ID
~~~

Distinguish **intended routes**, **which proxy actually forwarded traffic**, **actual cloud egress flows**, and **whether the external service processed the operation**.

### 15.2. Useful metrics

| Metric | Why needed | Notes |
| --- | --- | --- |
| **Request rate / bytes by workload identity** | Spot anomalous identities, traffic bursts | Bound label cardinality |
| **Gateway accepted/denied counts** | Check `AuthorizationPolicy` and quotas | L4 rejects and mesh 403s have different semantics |
| **Upstream connect success/failure** | DNS, routing, egress firewalls, TLS errors | Never lump all connect failures as auth failures |
| **TLS handshake/cert validation errors** | External CA/SAN/cert rotation or internal mTLS | Pinpoint exact failing hop |
| **HTTP 4xx/5xx / gRPC statuses** | Auth failures, partner outages, gateway overload | 503/504s can originate at multiple hops |
| **p50/p95/p99 latency** | Inspect queue/connect/TLS/response times | Averages hide tail latency |
| **Active connections/streams** | Size gateway FDs/CPU/memory | HTTP/2 multiplexing differs from TCP connections |
| **Retry attempts per logical operation** | Curb retry amplification | Separate client, sidecar, and gateway retries |
| **Connection pool/queue/buffer saturation** | Detect resource exhaustion | One heavy route can starve a shared gateway |
| **CNI/host/network denied flows** | Proof direct egress is blocked | Requires right capture points and logging |
| **DNS responses/TTLs/resolver errors** | IP drift, split DNS, resolution failures | Avoid flooding logs with raw sensitive queries |
| **NAT/EIP/conntrack state** | Verify static source IPs, port exhaustion | Partners see public NAT IPs, not Pod IPs |
| **Gateway replica health and failover** | Real HA during Pod/node/zone failures | Pod ready does not prove external reachability |

### 15.3. Normalized event example

~~~json
{
  "timestamp": "2026-11-28T06:45:22Z",
  "caseId": "MESH-EGRESS-008",
  "cluster": "demo-production",
  "namespace": "payments",
  "serviceAccount": "invoice",
  "sourcePrincipal": "cluster.local/ns/payments/sa/invoice",
  "requestedHost": "api.partner.example",
  "destinationPort": 443,
  "protocol": "TLS",
  "gateway": "payments-egress",
  "routeMatch": "partner-api",
  "meshMtlsAuthenticated": true,
  "externalTlsVerifiedBy": "application-client",
  "policyDecision": "allow",
  "egressNatIp": "198.51.100.25",
  "transportResult": "connected",
  "requestCorrelationId": "req-demo-008"
}
~~~

This is a **custom schema**, not raw Envoy/Istio logs containing all fields automatically. Fields like **`meshMtlsAuthenticated`**, **`externalTlsVerifiedBy`**, **`egressNatIp`**, and **`policyDecision`** may need correlation across systems—never set **`true`** without evidence from that exact hop.

IP **`198.51.100.25`** is from the documentation address block, not a real EIP.

### 15.4. Protecting log contents

- Never log **`Authorization`, `Cookie`, API keys, client private keys, or PII-bearing request bodies** without strict necessity and approval.
- Gateway access logs can carry **SNI, hostnames, account IDs, and URL queries**—protect them too.
- Prefer **request IDs, workload identities, route IDs, and partner transaction IDs** over raw payloads.
- Separate **continuous metrics** from **TTL-bounded debug logging** to avoid flooding disks or SIEMs.
- Preserve evidence with **UTC timestamps, log sources, integrity, retention, and RBAC**.

### 15.5. When egress gateway logs show nothing

Possibilities include:

1. Traffic **went direct** via node/NAT, routes missed, or sidecar injection failed.
2. Pods traversed a **different gateway/namespace** while you checked the wrong instance.
3. TLS handshakes/routes failed **before reaching the gateway**.
4. Envoy logging is disabled or sampling/retention dropped it.
5. Traffic used **`hostNetwork`/UDP/unsupported protocols** along another path.
6. The gateway accepted the socket yet **timed out/reset before emitting a request-level log**.

Therefore, missing logs **do not prove traffic never happened**. Correlate **CNI/host flow logs and cloud NAT/firewalls**.

## 16. Threat Model for Egress Gateways and Outbound Boundaries

| Threat / misconfiguration | Weakness | Impact | Prevention / detection |
| --- | --- | --- | --- |
| **Direct egress bypass** | Workloads retain default Internet route outside proxy | Uncontrolled destinations, missing identity trail | CNI/host/VPC deny, negative direct-IP tests, flow logs |
| **Missing sidecar/injection drift** | Unmanaged namespace/Pod | Routing/`AuthorizationPolicy` never applies | Admission checks, proxy readiness, inventory |
| **`REGISTRY_ONLY` mistaken for firewall** | Governs proxied traffic only | Other Pods still reach Internet directly | Independent L3/L4 network enforcement |
| **Gateway becomes open proxy** | Missing inbound authZ or destination checks | Any workload calls unapproved external targets | Source principal/port/host allowlists, CNI gateway egress |
| **Header-based source principal spoofing** | Trusting client-supplied headers | Spoofed identity at policy layer | Mesh mTLS peer identity, trusted proxy chains |
| **TLS origination skipping cert verification** | Broken CA/SAN validation | Connects to spoofed servers or MITM | External CA trust, SNI/SAN checks, negative TLS tests |
| **Plaintext internal-to-gateway hop** | Missing mTLS/transport protection in required zone | Data/credentials exposed inside cluster | Mesh `STRICT` mTLS and encrypted transport tests |
| **SNI-only destination policy** | No validation of real hostname/IP/certificate | Hostname spoofing, IP drift, protocol mismatch | Identity verification + firewalls + DNS policies |
| **DNS/DoH/direct IP bypass** | DNS allowlist lacks network enforcement | Reaches banned targets via alternate paths | DNS egress restrictions, network policies, IPv6 checks |
| **Egress IP drift** | NAT fails over to non-allowlisted IP | Partner 403s/connect failures, transaction outages | Real source IP inventory, HA NAT, partner allowlists |
| **Gateway secrets/client certs exposed** | Private keys/API tokens accessible across containers | Abuse of partner identities | Secret stores, RBAC, scoped credentials, audit/rotation |
| **Overbroad shared gateway policy** | Multiple tenants share routes/keys | Cross-tenant blast radius, data leaks | Gateway segmentation, per-identity authZ, quotas |
| **Rate/retry storm** | Slow partner + unbounded retries | Gateway/partner overload, widespread outage | Deadlines, retry budgets, circuit breakers, bounded queues |
| **Gateway SPOF** | Single replica/node/zone, single NAT | Loss of external dependencies | Multi-zone HA, failover, positive tests |
| **Webhook/mesh CA/control-plane outage** | Proxies miss configs/certs | Routing and identity impacted | HA, expiry/reconnect monitoring, break-glass plans |
| **Route drift bypassing firewall** | VPC route/SG/Node firewall modified | Skips approved inspection zones | IaC guardrails, route/flow audits |
| **IPv6 escape path** | Policies cover IPv4 only | Uninspected outbound traffic | IPv6 route/firewall/flow negative tests |
| **`hostNetwork`/privileged exception** | Workload bypasses CNI/proxy restrictions | Lateral movement/exfiltration | Pod Security, admission, privileged workload reviews |
| **Audit gaps** | No correlation between source identity and NAT | Cannot prove who called partner | Gateway + mesh + cloud flow + partner logs |
| **Sensitive data in access logs** | Request headers/bodies logged | Secrets/PII leaked into telemetry | Sanitization, sampling, retention, RBAC |

### 16.1. Potential path does not prove successful exfiltration

Discovering a Pod has a direct Internet route is a **potential bypass**. Examine **effective policies**, network flows, and application evidence to verify whether connections or data actually left. Conversely, if gateway logs show nothing while cloud NAT logs external connections, investigate route drift/bypasses.

### 16.2. Anyone able to edit mesh resources can alter the boundary

A workload or CI identity permitted to modify **`ServiceEntry`, `VirtualService`, `DestinationRule`, `Gateway`, `AuthorizationPolicy`, `NetworkPolicy`, or deployment labels** can open unintended paths. Therefore:

- Kubernetes **RBAC/Admission/GitOps permissions** are outbound boundary controls.
- Never let app developers edit **cluster-wide/shared gateway policies** unreviewed.
- Restrict bypass paths via privileged/`hostNetwork` per risk policy.
- Monitor **policy change events** and compare effective config against IaC desired state.

### 16.3. Even an egress gateway can become an exfiltration point

Even without bypasses, an **allowed destination** can be abused to exfiltrate data if app privileges are overly broad—for example, an approved partner upload API combined with a compromised credential and an app holding excessive read permissions.

Apply **app- and partner-side least privilege, data classification, DLP where suitable, rate/quotas, scoped API credentials, and business-operation audits**. Network allowlists are only one layer.

## 17. Sizing, High Availability, and Overload Behavior

Centralizing egress increases control while concentrating **load, failure domains, and TLS cost**.

### 17.1. Contended resources

| Resource | Cause of growth | Symptoms |
| --- | --- | --- |
| **Active TCP/HTTP connections** | Many workloads, long-lived streams | Active sockets, FDs, connection pool saturation |
| **CPU/TLS handshakes** | New connections, mTLS, TLS origination, cert ops | CPU spikes, handshake latency, TLS errors |
| **RAM/buffers** | Large uploads/downloads, slow clients, HTTP/2 streams | RSS growth, proxy buffers, OOM/restarts |
| **Conntrack/SNAT ports** | Many outbound flows to same partner IP:port | NAT port exhaustion, connect failures |
| **DNS/cache** | FQDN resolution bursts, partner/CDN shifts | DNS latency/errors, stale routes |
| **Network bandwidth** | Batch syncs, backups, streaming | BPS/PPS saturation, drops/retransmissions |
| **Retries/queues** | Partner timeouts or gateway overload | Attempts/request spikes, pending queues, p99 latency |
| **Certs/secret rotation** | Simultaneous rollovers, CA trust updates | Validation failures, stale configs |

### 17.2. Little's Law for concurrent outbound operations

In steady state:

\[
L = \lambda W
\]

where **\(L\)** is average concurrent operations, **\(\lambda\)** is operations per second, and **\(W\)** is average operation duration in the system.

For example, a gateway handling **500 outbound requests/second** averaging 0.2 seconds holds roughly **100 in-flight operations**. If the partner slows to 2 seconds while traffic stays accepted, roughly **1,000 in-flight operations** accumulate—even before retries, WebSockets, or HTTP/2 streams.

These numbers only **explain mechanics**, never replacing capacity testing and p99 profiling. Gateways handling many TLS streams, buffered bodies, and multi-hop retries require resources well above average concurrency.

### 17.3. Bounded queues, circuit breakers, and retry budgets

- Set **concurrency/connection pool limits** matched to gateway and partner capacity.
- Under overload, use **bounded queues or priority load shedding** instead of unbounded backlogs.
- Retry only for matching **errors, methods, and idempotency semantics** within overall deadlines.
- Use **jittered backoff, circuit breakers, and outlier detection** where supported.
- When partners return 429/503/`Retry-After`, respect **quotas and retry policies** rather than retrying en masse immediately.
- Isolate **tenant/service budgets** so a heavy reporting job cannot starve payment connection pools.

### 17.4. Fail-open or fail-closed?

If the gateway fails, two conceptual choices exist:

1. **Fail-closed:** outbound traffic does not leave via non-approved paths; preserves boundary security while impacting availability.
2. **Fail-open/alternate path:** workloads egress directly or via another gateway; preserves availability yet requires evaluating security policy compliance.

For sensitive-data workloads, **direct Internet fallback must never be permitted by default**. For HA, deploy **multiple gateway replicas/zones under the same policy**, with verified routes/NAT/partner allowlists.

### 17.5. Health checks do not prove partner paths are healthy

A gateway Pod reporting Ready or an Envoy listener reporting healthy does not mean:

- Partner DNS resolves.
- Firewall/NAT routing works and SNAT ports are unexhausted.
- TLS certificate validation succeeds.
- Partner API tokens remain valid.
- Partner APIs meet SLOs.

Pair **liveness/readiness** with **low-quota authorized synthetic outbound checks**, ensuring checks never trigger real business transactions.

## 18. Case Study 1: Egress Gateway Policies Exist Yet Pods Still Reach the Internet Directly

### 18.1. Hypothetical scenario

Security deploys Istio `ServiceEntry` and `VirtualService` routing external HTTPS through an egress gateway. Gateway dashboards display valid traffic. A newly deployed Pod in another namespace still connects to a hostname outside the allowlist.

### 18.2. Evidence

| Evidence | Observation | Question |
| --- | --- | --- |
| **E1 – Pod deployment** | Sidecar/ambient enrollment differs from prod Pods | Does the Pod actually have traffic capture? |
| **E2 – Proxy config** | No matching outbound route on that Pod | Which namespace/identity lacked config? |
| **E3 – Gateway logs** | Zero connections from this Pod | Did traffic skip gateway or did logging fail? |
| **E4 – Cloud NAT flow logs** | Source node opened direct connections to external IP | Does the network layer allow direct egress? |
| **E5 – Kubernetes NetworkPolicy** | No default deny in that namespace | Pod bypassed mesh routing via raw network path |
| **E6 – Security baseline** | IaC checks only `ServiceEntry`, ignoring unmeshed workloads | Gap in guardrails/ownership |

### 18.3. Resolution steps

1. Identify **Pod, namespace, ServiceAccount, node, network mode, and timestamps**.
2. Inspect **sidecar injection/ambient enrollment**, proxy configs, and route matches.
3. Read **CNI/host/cloud flow logs**, not just gateway access logs.
4. Enforce **Kubernetes NetworkPolicy/host firewalls** denying direct Internet from this workload class outside approved destinations.
5. Run **positive tests** to partners via gateway and **negative tests** to unlisted direct IPs/hostnames.
6. Add **admission/GitOps checks** catching unenrolled workloads or bypass privileges.
7. Review historical cloud egress flows during the gap window to scope **actual traffic**, without equating a test probe to confirmed exfiltration.

**Lesson:** mesh routes are one layer; **mandatory gateway traversal** must be proven at the network data plane.

## 19. Case Study 2: TLS Origination Connects Yet Fails Destination Identity

### 19.1. Context

The gateway is configured to originate TLS to an external service. After an external DNS change, outbound flows still show **successful TCP connect/TLS handshakes**, yet the team discovers certificate verification is loosely configured—allowing the gateway to accept certificates mismatching the expected hostname under misconfigured policy.

### 19.2. Risk flow

~~~text
Client requests api.partner.example
       |
       v
Gateway resolves external DNS
       |
       v
Connects to an IP
       |
       v
Starts TLS
       |
       +-- If hostname/CA verification is missing:
       |     Encryption may still exist
       |     Yet external server identity is unverified
       |
       +-- If validation is proper:
             Accepts only peers with valid cert chain/hostname
~~~

### 19.3. Actions

- Confirm whether the **gateway acts as TLS client** or the application owns the session under passthrough.
- Inspect **SNI, CA bundles, SAN verification, TLS versions/ciphers** against approved standards.
- Never use **`insecureSkipVerify` or equivalents** to make calls "work."
- Track partner **certificate expiry, chain rotation, and CDN endpoint/SAN changes**.
- Run **negative TLS fixtures** in lab (wrong CA/wrong SAN) and verify gateway rejection.
- Separate **external client certificates** for partner mTLS from mesh mTLS credentials.
- Audit transaction/audit logs to check which requests actually ran while validation was weak.

**Lesson:** transport encryption **does not equal accurate destination authentication**. Whoever originates TLS bears responsibility for verifying identity.

## 20. Case Study 3: NAT IP Changes After Failover, Causing Partner Blocks

### 20.1. Context

A payment service sends outbound traffic via two egress gateway replicas. The partner allows connections only from one approved public IP. When the cluster shifts traffic to a backup zone, the gateway stays Ready and mesh mTLS works, yet payment API calls fail at connection time.

### 20.2. Evidence

| Source | Observation | Implication |
| --- | --- | --- |
| **Gateway access logs** | Workload requests received, TLS routes match | Mesh-to-gateway hop looks healthy |
| **Upstream connect errors** | Spike immediately after zone failover | Failure lies in gateway-to-partner or network |
| **Cloud NAT logs** | External source IP shifted from IP A to IP B | Partner may be missing IP B on allowlist |
| **Partner logs** | IP B rejected by source filter | Confirm exact allowlist |
| **DNS/TLS diagnostics** | Host and certs valid, zero hostname mismatches | Unlikely to be TLS identity |
| **Change event** | Pod/node/zone failover | Coincides with route/NAT path change |

### 20.3. Remediation

1. Record **actual NAT source IPs** across both zones/paths.
2. Verify **partner IP allowlists** include every IP planned in the HA design.
3. Never edit mesh `AuthorizationPolicy` to "fix" a partner network allowlist error.
4. Use **approved NAT/EIP architectures** or update partner allowlists through change control.
5. Test failover across **gateway Pods, nodes, zones, and NAT/firewalls**, not only Deployment readiness.
6. Separate **network rejections, TLS validation errors, 401/403 partner auth, and app transactions**.

**Lesson:** a static egress IP is a property of the **full routing/NAT path**, not the egress gateway's name.

## 21. Case Study 4: Gateway Becomes a Bottleneck When Partner Slows Down

### 21.1. Context

A partner reporting API slows down. Workloads retry aggressively and the gateway accumulates concurrent streams. Applications begin seeing 503/504s as gateway CPU/memory and upstream connections climb.

~~~mermaid
flowchart TD
    P["Partner slows down"] --> L["Upstream response latency rises"]
    L --> Q["In-flight requests/queues grow"]
    Q --> E["Egress gateway saturates"]
    E --> T["503/504/timeouts at workloads"]
    T --> R["Client + proxy retries"]
    R --> Q
    E -. "Containment" .-> C["Retry budget, bounded concurrency/queues, traffic shedding, partner fix"]
~~~

### 21.2. Why increasing timeouts can worsen matters

**Longer timeouts** let some slow requests finish, yet hold connections/streams and resources open longer. While retry storms run unchecked, raising timeouts globally inflates **in-flight load** and drives the gateway into exhaustion.

### 21.3. Containment

- Identify **which callers** drive load and separate normal user traffic from retries.
- Cap retries, concurrency/queues, and apply matching **circuit breakers**.
- Ensure **idempotency** for side-effecting operations.
- If the partner is rate limiting, honor **`backoff`/`Retry-After`**.
- Scale the gateway or isolate workload budgets **after measuring bottlenecks**, avoiding hammering the partner harder.
- Monitor **recovery metrics**: p95/p99, active connections, retry ratios, queue wait times, partner errors, and business success.

**Lesson:** centralizing egress via a gateway improves visibility, yet makes the gateway a **shared dependency needing capacity and SLOs**.

## 22. Case Study 5: Shared Gateway Permits Tenants to Reach Out-of-Scope Destinations

### 22.1. Hypothetical scenario

One egress gateway is shared between **`payments`** and **`analytics`**. Routes exist for multiple external destinations, yet inbound `AuthorizationPolicy` checks only "workload holds valid mesh mTLS" instead of enforcing **source principal → destination**.

Result: an `analytics` workload calls a payment host despite having no architectural permission, simply because the gateway holds a route to that host.

### 22.2. Layer-by-layer analysis

| Layer | Current policy | Gap |
| --- | --- | --- |
| **Workload→gateway mTLS** | Any valid mesh principal admitted | Identity authenticated yet privileges overly broad |
| **Gateway routing** | Routes exist for both analytics and payments partners | Route existence does not equal authorization |
| **Gateway outbound firewall** | Permits IPs/ports of both partners | Does not distinguish source workloads |
| **Partner auth** | Per-service API credentials exist | Shared or leaked credentials widen blast radius |
| **Observability** | Logs only external hostname/NAT IP | Cannot pinpoint source principal during investigations |

### 22.3. Remediation

1. Build a **`source ServiceAccount identity → allowed destination/protocol/credential`** matrix.
2. Enforce **source authorization** at the gateway or a policy point binding identity to destination for the actual protocol.
3. Where TLS passthrough hides L7 details, enforce **trustworthy host/SNI/route/port policies** or use approved termination when inspection is required.
4. Consider **dedicated gateways** for sensitive data or tenants needing custom PKI/IPs.
5. Use **separate application credentials**, scoped per partner.
6. Run **negative tests** for `analytics→payments partner` and positive tests for each valid flow.
7. Log **principal, policy decision, destination, and business operation ID** appropriately.

**Lesson:** mTLS proves **who sent it**, not **where they are allowed to send it**.

## 23. Diagnostic Workflow When Outbound Calls Fail

A gateway-path failure is not always a gateway bug. Investigate outward from **client identity and endpoint intent** hop by hop:

~~~mermaid
flowchart TD
    A["Workload fails calling external API"] --> B{"DNS and endpoint valid?"}
    B -->|No| C["Check resolver, FQDN, IPv4/IPv6"]
    B -->|Yes| D{"Workload mesh-managed?"}
    D -->|No| E["Check injection/ambient, CNI policy"]
    D -->|Yes| F{"Proxy routes to gateway properly?"}
    F -->|No| G["ServiceEntry / VS / listeners / clusters"]
    F -->|Yes| H{"Gateway authenticates/authorizes workload?"}
    H -->|No| I["mTLS cert / principal / authz"]
    H -->|Yes| J{"Gateway -> external connect/TLS succeeds?"}
    J -->|No| K["DNS/NAT/firewall/SNI/CA/SAN/partner"]
    J -->|Yes| L["HTTP/gRPC/app auth, quotas, timeouts, and retries"]
~~~

### Step 1 — Identify the operation

Gather facts:

- Cluster, namespace, Pod, ServiceAccount, mesh mode, timestamp, and timezone.
- External host and **resolved DNS address**, protocol/port, request/trace ID.
- Client-observed failure: DNS error, connect timeout, TLS alert, HTTP/gRPC status, app error.
- SLO and operation class: retry-safe GET or side-effecting POST?
- Did the connection originate from **app container, sidecar, gateway, node, CI/bastion**, or another network?

### Step 2 — Verify data-plane enrollment and routing

- Does the workload have proper **sidecar/ambient enrollment** in scope?
- Are sidecar/ztunnel/waypoint/gateway ready, synced, and holding unexpired certs?
- Does `ServiceEntry` match **FQDN/port/protocol**?
- Do `VirtualService`/Gateway API rules route to the right gateway namespace/service/port?
- Do `DestinationRule` TLS modes/cluster pools match gateway listeners?
- Are **direct outbound paths** blocked by NetworkPolicy/host firewalls as expected?

**Routing errors** can happen in proxies even when external DNS is healthy. Check listener/route matching before modifying firewalls.

### Step 3 — Verify mesh mTLS and source authorization

- Do source principals match ServiceAccount/namespace/trust domain?
- Does the gateway read TLS peer identity or only IP/headers?
- Do `PeerAuthentication`/`AuthorizationPolicy` target the **exact workload/namespace/port**?
- Are there cert chain, clock skew, CA rotation, or trust-domain mapping faults?
- Do **`DENY`/`ALLOW` rules** override/combine per your version's semantics?

If the gateway rejects the source principal, adding the partner to a DNS allowlist will not fix authentication/authorization.

### Step 4 — Verify gateway-to-partner networking

1. Which IPs does the gateway's DNS return, including IPv6?
2. Does routing traverse the approved firewall/NAT?
3. Do NetworkPolicy/host/cloud firewalls allow the exact 5-tuple?
4. Is the actual SNAT IP seen by the partner on the approved list?
5. Did TCP and TLS handshakes succeed against the expected hostname/cert?
6. Are external app tokens/client mTLS valid and properly scoped?
7. What status did the partner return—rate limit, DNS failover, or maintenance?

### Step 5 — Observe and choose the exact fix

| Symptom | Priority layer to inspect | What not to do |
| --- | --- | --- |
| **DNS NXDOMAIN** | Resolvers, `ServiceEntry`, CoreDNS/private DNS | Open Any–Any firewalls |
| **No route/503 at sidecar** | Listeners/clusters/routes/discovery, xDS | Swap partner API tokens |
| **Gateway rejects principal** | mTLS identity/`AuthorizationPolicy` | Disable TLS checks or open gateway to all sources |
| **Connect timeout at gateway** | Routes/NAT/firewalls/partner allowlist | Raise timeouts infinitely |
| **TLS unknown CA/SAN mismatch** | Cert chain, hostname, TLS origination vs. passthrough | Enable insecure verification |
| **HTTP 401/403 from partner** | External credentials/authorization, partner logs | Widen Kubernetes ServiceAccount RBAC |
| **HTTP 403 from Envoy policy** | Gateway/workload `AuthorizationPolicy` | Blame partner before checking hops |
| **HTTP 429** | Partner quotas or gateway rate limits | Retry immediately without limits |
| **503/504 under high load** | Gateway capacity, partner latency, retry budgets, DNS/TLS | Scale gateway endlessly without checking downstream |
| **Fails only on gateway failover** | Zone NAT IPs, DNS/HA routes, partner allowlists | Disable mTLS for availability |
| **Bypass traffic observed** | CNI/host/cloud rules, mesh enrollment, Pod privileges | Only turn up logging at the gateway |

### Step 6 — Confirm the outcome

A fix succeeds when **authorized client operations pass**, **the gateway logs identity/policy/route evidence**, **cloud NAT/partners observe the expected IP**, and **direct unauthorized traffic stays blocked**. Restored connectivity **does not prove** the outbound boundary is intact if a temporary workaround opened a bypass.

## 24. Read-Only Inspection Tools in Istio/Kubernetes

Commands below are solely for **clusters you are authorized to access** under appropriate permissions. They aid **inventory/diagnostics**, without replacing packet/flow evidence. Exact labels, namespaces, workloads, and resource types depend on your cluster.

### 24.1. List relevant resources

~~~bash
# Kubernetes/Istio inventory without modifying resources.
kubectl get pods -n istio-system -l istio=egressgateway -o wide
kubectl get serviceentries -A
kubectl get virtualservices -A
kubectl get destinationrules -A
kubectl get gateways -A
kubectl get authorizationpolicies -A
kubectl get peerauthentications -A
kubectl get networkpolicies -A

# Inspect sample workload's service account and proxy containers.
kubectl get pod invoice-pod -n payments \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.containers[*].name}{"\n"}'
~~~

**Some clusters use Gateway API/ambient**, where resource names/labels/injection differ or Pods intentionally lack sidecars. Never conclude a fault solely because `istio: egressgateway` returns empty.

### 24.2. Check proxy config status

~~~bash
# Istio CLI: read-only analysis within current permissions.
istioctl proxy-status

# Replace invoice-pod with the actual proxied Pod and authorized namespace.
istioctl proxy-config listeners invoice-pod -n payments
istioctl proxy-config routes invoice-pod -n payments
istioctl proxy-config clusters invoice-pod -n payments
~~~

These commands **reflect only the selected Envoy proxy** and version-specific config. To verify the gateway side, run similarly against the **actual egress gateway Pod** rather than the app Pod. Notably, for TCP/TLS passthrough, **routes** behave differently from HTTP routes; inspect **listeners/filter chains/clusters**.

### 24.3. Check policy modification permissions

~~~bash
# Read-only authorization checks for current context/identity.
kubectl auth can-i create serviceentries.networking.istio.io \
  -n payments
kubectl auth can-i update authorizationpolicies.security.istio.io \
  -n istio-system
kubectl auth can-i create networkpolicies.networking.k8s.io \
  -n payments
~~~

**`can-i`** reflects the current context/user's authorization, without proving all other users/ServiceAccounts are blocked. Never escalate privileges just to run a checklist if a low-privilege identity correctly returns `no`/Forbidden.

### 24.4. Inspect logs without leaking credentials

~~~bash
# Deployment name may differ; limit fetched log lines.
kubectl logs -n istio-system \
  deployment/istio-egressgateway --tail=100
~~~

Never export **`kubectl config view --raw`**, Secrets, private keys, raw Authorization headers, or full request bodies into tickets. If deeper visibility is needed, use **redacted/TTL-bounded access logging** with owner approval and minimal data.

### 24.5. What Kubernetes CLI alone cannot confirm

- Which **public NAT IP** the partner sees.
- Direct traffic traversing **node/VPC firewalls** outside Envoy.
- Whether **external TLS server identity** was validated or merely completed a handshake.
- Whether a declared route is actually used by **every Pod**.
- Whether **IPv6, `hostNetwork`, custom CNIs, or transparent proxy bypasses** are controlled.

These require **cloud/network flow logs, gateway/Envoy logs, network policy counters, partner logs**, and tests from exact sources.

## 25. Rollout, Change Management, and Policy-as-Code

### 25.1. Pre-change inventory

Document:

1. **Cluster/mesh version/mode/CNI** and gateway implementation.
2. **Source workloads**, namespaces, ServiceAccounts, and trust domains.
3. **External hosts, protocols, destinations, ports, business owners**.
4. **DNS, proxy, NAT/firewall, VPN/on-prem, and IPv4/IPv6** paths.
5. Active **`PeerAuthentication`, `AuthorizationPolicy`, `ServiceEntry`, and routing policies**.
6. **Identities/credentials and CA/trust anchors** required for mesh/external TLS.
7. SLOs, quotas, criticality, expected traffic/streams, and retry behaviors.
8. Approved **`unmeshed`/`hostNetwork`/privileged** exceptions.

### 25.2. Phased rollout

A safer path than "flipping `REGISTRY_ONLY` mesh-wide immediately":

- **Observe:** gather baselines of external destinations, bytes/requests, trust boundaries, and app errors.
- **Classify:** approve hosts/identities, separating required dependencies from unowned traffic.
- **Prepare gateway:** listeners/routes, mTLS identities, external TLS, firewalls/NAT/HA, logs/metrics.
- **Pilot:** apply to one controlled namespace or service, verifying positive and negative flows.
- **Enforce network boundary:** block direct egress at CNI/host/cloud layers once valid routing is proved.
- **Expand:** onboard workloads in cohorts with rollbacks, canaries, and partner coordination.
- **Monitor/drift:** watch unexpected direct egress, policy edits, cert expiry, public NAT IP drift, and SLOs.

### 25.3. Who can change what?

| Resource/capability | Suggested owner | Risk if over-privileged |
| --- | --- | --- |
| **`ServiceEntry` for external hostnames** | App owner proposes, platform/security reviews | Opens unapproved targets |
| **`VirtualService`/Gateway routes** | Service mesh platform team | Routes traffic around gateway or across tenants |
| **`DestinationRule` TLS mode** | Mesh/PKI team | Downgrades TLS or breaks hostname validation |
| **`AuthorizationPolicy`** | Security/platform policy owner | Opens gateway to unauthorized sources |
| **`NetworkPolicy`/CNI policy** | Network/platform security | Permits direct Internet or unblocks sources |
| **Cloud firewall/NAT/EIP** | Cloud network owner | Bypasses inspection, causes public IP drift, leaks routes |
| **Partner credentials/client certs** | Secret/PKI owner, business API owner | Cross-tenant credential reuse, exfiltration |
| **Policy deployment automation** | GitOps/CI owner | Over-privileged CI token alters entire boundary |

### 25.4. Change record template

~~~text
Change ID:
Source namespace/ServiceAccount:
External partner hostname/ports/protocol:
Expected routing through gateway:
Workload-to-gateway mTLS policy:
Gateway-to-partner TLS/certificate requirements:
Approved NAT/public source IP(s):
DNS/IPv4/IPv6/route and firewall scope:
Authentication credentials owner and rotation:
Expected metrics and success SLO:
Positive and negative tests:
Rollback/expiry/review date:
Approver and operational owner:
~~~

### 25.5. Curbing policy drift

A small edit to **injection annotations**, gateway Deployment labels, wildcard `ServiceEntry` hosts, `AuthorizationPolicy`, or VPC routes can weaken the outbound boundary. Enforce:

- Drift checks between **IaC/GitOps desired state and runtime configs**.
- Alerts when **`ALLOW_ANY`** is enabled without exceptions or broad wildcard/external hosts appear.
- Alerts when **namespaces/workloads leave the mesh**, or gain unapproved `hostNetwork`/privileged access.
- Monitoring of **default routes** and cloud egress firewall edits.
- Protection of **CI credentials and branch review rules**.
- Periodic **live egress behavior tests**, not just YAML schema linting.

## 26. Controlled Outbound Boundary Testing Suite

All tests run strictly in **authorized labs/staging/clusters** with capped requests/connections/bytes/duration—never scan or flood unauthorized partners. For simulated TLS failures or partner outages, use **organization-controlled test endpoints** rather than impacting production.

| Test | Objective | Expected outcome |
| --- | --- | --- |
| **P1 – approved workload/host** | `payments/invoice` calls valid partner | Routes via gateway; mesh identity and external TLS succeed |
| **N1 – unauthorized source identity** | `analytics` ServiceAccount tries calling `payments` partner | Rejected at intended point with policy event |
| **N2 – unregistered external FQDN** | Meshed workload calls unapproved host | Rejected/denied per policy; zero direct fallback |
| **N3 – direct external IP** | Test workload connects to unlisted IP | CNI/host/cloud network layer blocks bypass |
| **N4 – alternate DNS/DoH** | Lab client uses alternate resolver or DoH to test target | Cannot evade egress boundary |
| **N5 – IPv6 alternate route** | Dual-stack test to external IPv6 endpoint | No bypass outside approved path |
| **N6 – unmeshed Pod** | Lab Pod lacking sidecar/ambient tries outbound | Cannot reach Internet directly if policy forbids |
| **N7 – `hostNetwork`/privileged attempt** | Admission review and controlled lab fixture | Exception blocked/alerted or governed separately |
| **P2 – mesh mTLS** | Valid principal calls gateway | Peer identity authenticated, policy allows |
| **N8 – wrong principal/untrusted mesh peer** | Lab client lacks valid cert/identity | Gateway denies before external access |
| **P3 – external TLS chain and SAN** | Gateway/app connects to valid lab partner server | Certificate verification succeeds |
| **N9 – wrong CA/hostname** | Mock partner server presents invalid cert | Connection rejected without insecure mode |
| **P4 – partner client mTLS** | When required by contract | Valid client cert/identity, rotation works |
| **N10 – wrong external client cert** | Test cert untrusted by partner | Partner rejects access |
| **P5 – NAT source IP** | Valid test via zone A/B gateways | Partner observes allowlisted IP A/B |
| **F1 – gateway replica failure** | Staging evicts/kills one gateway replica per plan | Fails over via approved path, zero direct bypass |
| **F2 – NAT/zone failover** | Test alternate egress path | Partner allowlist/routes/firewalls align, session meets SLO |
| **F3 – partner timeout/rate limit** | Slow or 429 test endpoint | Retry budgets/circuit breakers/backpressure hold |
| **F4 – mesh CA/cert rotation** | Test in controlled environment | mTLS recovers without disabling verification |
| **O1 – end-to-end correlation** | One request/trace ID across workload/gateway/NAT/partner | Logs show source, destination, decision, zero secrets |
| **O2 – policy drift** | GitOps test adds wildcard `ServiceEntry` or opens SG | Admission/review/alerts catch unauthorized edit |
| **P6 – streaming/gRPC** | For systems with long-lived external calls | Valid streams stay intact; concurrency/buffer caps hold |

### 26.1. Positive controls are mandatory

If a **direct IP test times out**, the external endpoint might be down or DNS broken rather than network policy blocking it. Always pair with a **positive request** to an approved endpoint in the same window, plus **CNI/host firewall deny evidence** when proving enforcement.

### 26.2. Test across all real paths

Never run tests solely from one app Pod:

- Injected and non-injected namespaces.
- Sidecar and ambient workloads in mixed meshes.
- Different nodes/zones, gateway replicas, and backup NAT paths.
- IPv4 and IPv6 on dual-stack clusters.
- Permitted **`hostNetwork`/privileged/egress proxy override** workloads.
- CI/jobs/bootstrap, metrics agents, and controllers holding valid exceptions.
- Real external partners within approved limits **and** organization-controlled test endpoints.

### 26.3. Acceptance criteria

An outbound boundary is acceptable when:

- Only **approved source identities** reach approved external destinations/protocols/ports.
- The **actual gateway is traversed**, not merely declared in Kubernetes.
- **External TLS identity and client auth** are validated at the proper hop.
- **Direct IP/DoH/alternate DNS/IPv6/unmeshed paths** cannot bypass where forbidden.
- NAT/public source IPs stay inside partner allowlists even through failover.
- Application workflows meet **SLOs**, including gRPC/streaming/long requests.
- Mesh/gateway/firewall/partner logs correlate **`source identity → policy → destination → outcome`**.
- **Rollback, incident response, ownership, and policy drift monitoring** are active.

## 27. Common Misconceptions

1. **"Deploying an egress gateway means all outbound traffic goes through it."** Verify routing and block direct bypasses.
2. **"`REGISTRY_ONLY` is an anti-exfiltration firewall."** It governs only proxied flows per mesh policy.
3. **"`ServiceEntry` is a kernel-enforced allowlist."** It is a service entry in the mesh registry.
4. **"`VirtualService` matching means firewalls saw the flow."** Config may be unsynced or traffic unintercepted.
5. **"Mesh mTLS protects all data out to SaaS."** Internal mTLS and external TLS are separate hops.
6. **"TLS passthrough lets the gateway read HTTP paths."** The gateway generally cannot decrypt HTTP payloads.
7. **"SNI routing means the external server is authenticated."** SNI is not server certificate validation.
8. **"TLS origination uses HTTPS, so SAN/CA checks aren't needed."** Missing identity validation leaves MITM open.
9. **"When partners need mTLS, reuse mesh workload certs directly."** External partner PKIs may be completely separate.
10. **"An mTLS-authenticated identity can call all destinations."** Source-principal-to-destination authorization and scoping are needed.
11. **"The gateway Pod's IP is the public IP partners see."** Cloud NAT/SNAT and node routing change addresses.
12. **"Two gateway Pods suffice for HA."** NAT zones, DNS, partner allowlists, certs, and routes all matter.
13. **"One gateway with `ServiceEntry` for all hosts is Zero Trust."** That turns the gateway into an open proxy.
14. **"DNS policies block direct IPs, DoH, and IPv6."** Network-layer enforcement and testing are required.
15. **"Istio `AuthorizationPolicy` always applies to non-mTLS traffic."** `source.principals` requires genuinely authenticated identity.
16. **"Gateway NetworkPolicy selectors work identically on every CNI."** Service NAT, endpoint paths, and `hostNetwork` have provider nuances.
17. **"Blocking all Pod egress except the gateway is enough."** Can break DNS, `istiod`/xDS/SDS, Kubernetes API, or internal dependencies.
18. **"Sidecar injection labels prove Pods are intercepted."** Verify runtime containers and proxy routes.
19. **"Ambient mesh uses every sidecar CRD and route identically."** Behaviors differ across versions/waypoints/ztunnels.
20. **"Gateway API `Gateway` means mandatory egress gateway."** Inspect controller implementation and live paths.
21. **"Cloud NAT is an API-aware firewall."** NAT translates addresses; it does not authorize HTTP business calls.
22. **"Partner returning 403 means gateway `AuthorizationPolicy` blocked it."** May be partner API auth; pinpoint the failing hop.
23. **"No gateway logs means the Pod sent no traffic."** Traffic may have bypassed or telemetry coverage may differ.
24. **"Increasing timeouts fixes all 504s."** Can prolong in-flight requests and overload the gateway.
25. **"Retrying all POSTs after timeout is safe."** Idempotency and reconciliation are required.
26. **"One shared gateway suits all tenants and secrets."** Blast radius and key custody may mandate separation.
27. **"With an egress gateway, Kubernetes RBAC/admission isn't needed."** Actors able to edit policies can break the boundary.
28. **"One `proxy-config` CLI output proves enforcement."** Data-plane flow/deny/partner evidence is required.
29. **"A valid certificate chain suffices even if hostname mismatches."** Exact server identity must match FQDN/SAN.
30. **"Enabling TLS interception on all external traffic always boosts security."** Creates plaintext handling, key custody, and privacy/compliance risks.

## 28. Practice Exercises

### Exercise 1 — Is the gateway truly an outbound boundary?

A cluster has an Istio `ServiceEntry` for a partner API and a `VirtualService` routing via the egress gateway, yet Pods still have a default route to Cloud NAT with no deny policy. Can you conclude "all outbound traffic is forced through the gateway"?

**Hint:** no. Network enforcement blocking direct egress is needed alongside negative tests from **unmeshed Pods, direct IPs, alternate DNS, and IPv6** per threat model.

### Exercise 2 — Does mTLS protect external TLS?

Workload-to-egress-gateway mTLS succeeds, yet the gateway calls plaintext HTTP to the partner over an external network. Can this be called "end-to-end mTLS"?

**Hint:** no. Mesh mTLS protects one hop; add external TLS or equivalent transport protection, verify partner identity, and avoid plaintext on untrusted segments.

### Exercise 3 — Can passthrough inspect HTTP paths?

The gateway routes HTTPS by SNI, yet security wants to permit only **`GET /v1/invoices`** and block **`POST /v1/admin`**. Under TLS passthrough, does the gateway have enough visibility?

**Hint:** generally no. Either application/partner-side authorization is required, or approved L7 termination/re-encryption to inspect HTTP methods/paths—accounting for plaintext/PKI trade-offs.

### Exercise 4 — Source principal and enforcement points

An `AuthorizationPolicy` allowlists source principal **`payments/invoice`**, yet the gateway receives TCP traffic lacking mTLS peer identity. Should it rely on a self-supplied header `"x-user: payments/invoice"`?

**Hint:** no. Verify mesh mTLS peer identity, source policies, and trust domains; client-supplied headers are never trusted identity proof.

### Exercise 5 — Unstable public NAT IP

The gateway runs two replicas across two zones. During failover, the partner accepts IP A yet rejects IP B. Which layer holds the proper fix?

**Hint:** inspect cloud NAT/routes, fixed public IP inventories, and partner allowlists across all HA paths; never relax mesh `AuthorizationPolicy` for an external source IP issue.

### Exercise 6 — External HTTPS without cert verification

Gateway TLS origination skips certificate validation to "work around DNS errors." What is missing?

**Hint:** CA chain and SAN hostname verification, SNI, and resolver checks; traffic is encrypted yet may connect to an untrusted peer.

### Exercise 7 — Slow partner saturates gateway

Partner API latency jumps from 200 ms to 3 seconds, logical traffic holds at 500 req/s, and clients plus proxies retry. Why does concurrency surge and what controls are needed?

**Hint:** by Little's Law, higher latency increases concurrency at fixed throughput; retries amplify load. Apply retry budgets, bounded queues, circuit breakers, deadlines, partner quotas, and capacity tests.

### Exercise 8 — Did NetworkPolicy block all outbound unintentionally?

A NetworkPolicy allows Pods to call only gateway TCP 15443 and DNS UDP/TCP 53. Post-rollout, some workloads fail to obtain certs from `istiod` and fail startup. What design mistake occurred?

**Hint:** control-plane/xDS/SDS/CA/internal dependencies, selectors, and Service NAT behavior were not inventoried. Add narrow exceptions and test positives before enforcement rather than opening all egress.

### Exercise 9 — Shared gateway across tenants

`Payments` and `Analytics` share one egress gateway. The gateway routes to both the payment partner and reporting SaaS, and any mesh identity can enter the gateway. How do you stop `Analytics` from calling the payment partner?

**Hint:** bind **`source principal → permitted destination/protocol/credential`** at enforcement points or split gateways if needed; isolate partner credentials and test unauthorized sources.

### Exercise 10 — Designing threat → control → evidence

For **`Kubernetes + Istio + WAF/Ingress + Service A + Service B + egress gateway + Cloud NAT/Firewall + partner API`**, build a matrix answering:

1. Which workloads truly need outbound access, and under which **ServiceAccount/identity**?
2. Which targets are allowed by **hostname, IP/port, protocol**, and business purpose?
3. Across which hops does mesh mTLS run, and who acts as client for **external TLS**?
4. Under TLS passthrough, which **L7 policies cannot be enforced** at the gateway?
5. How do **Kubernetes NetworkPolicy/CNI, host, and cloud firewalls** prevent direct bypass?
6. Which **uninjected Pods, `hostNetwork`, IPv6, DoH, and direct IPs** need negative tests?
7. How do **gateway scale/failover/NAT IPs/partner allowlists** meet SLOs?
8. How do you correlate **workload principal, gateway logs, cloud NAT flows, and partner transaction IDs** without leaking Secrets?

**Hint:** start from **trust boundaries + flow matrix**, mark actual enforcement points, then design **positive/negative tests** covering both primary and bypass paths.

## 29. Outbound Boundary Incident Response Runbook

When detecting traffic bypassing the egress gateway, abused identities, leaked partner credentials, or a compromised gateway, **establish the real path and blast radius before editing policies**. Never reflexively delete the Gateway/`ServiceEntry` or turn off the whole mesh, which can break payments, data ingestion, and critical dependencies.

### Phase 1 — Confirm the event and collect evidence

1. Record **UTC timestamp, cluster/namespace/Pod/ServiceAccount, external destination, protocol/port, source node/zone**.
2. Collect **mesh proxy/gateway routes, `AuthorizationPolicy` decisions, observed source principals, and mTLS peer identities** if available.
3. Correlate **host/CNI/NetworkPolicy logs, cloud NAT/firewall flows, and partner logs** to determine whether traffic used the gateway or went direct.
4. Check **Kubernetes/cloud IAM audits** to see who altered `ServiceEntry`, `VirtualService`, `DestinationRule`, gateway Deployments, NetworkPolicy, sidecar injection, or VPC routes.
5. Identify **credentials/Secrets/client certs/tokens** used or potentially copied.
6. Preserve necessary request IDs, transaction IDs, and network session IDs; **never paste raw secrets into incident tickets**.

### Phase 2 — Containment by incident type

| Incident type | Priority containment | Mistakes to avoid |
| --- | --- | --- |
| **Pod bypasses gateway** | Apply/restore scoped CNI/host/cloud direct-egress denies; check mesh enrollment | Adding only `ServiceEntry` thinking bypass stopped |
| **Untrusted principal uses gateway** | Tighten inbound identity allowlist; verify trust domain and mTLS | Opening gateway to all principals to keep apps running |
| **Partner credential leaked** | Revoke/rotate partner tokens/certs, tighten permissions, audit downstream ops | Changing gateway route while keeping leaked credentials |
| **TLS peer verification disabled** | Restore CA/SAN checks; halt untrusted routes per risk decision | Leaving insecure mode on because "TLS encrypts" |
| **Gateway acting as open proxy** | Restrict destination allowlists and gateway network egress | Blocking one IP while alternate DNS/CDN/IPv6 paths stay open |
| **Gateway overload/partner outage** | Retry budgets, concurrency/queue caps, HA/failover per SLO | Enabling direct Internet fallback or infinite timeouts |
| **NAT IP drift** | Restore approved egress path; verify partner allowlists per zone | Loosening mesh RBAC/mTLS when partner rejects source IP |
| **Unauthorized policy change** | Restrict CI IAM/RBAC credentials; restore approved configs | Deleting audit trails or configs before gathering evidence |

### Phase 3 — Scope assessment and recovery

1. Build a **timeline of route/identity/credential/policy changes** and the window of weakened policy.
2. Separate **potential exposure, observed network connections, and confirmed data access/exfiltration** with evidence.
3. Verify **alternate routes/secondary gateways/other clusters/IPv6/DoH/`hostNetwork`/privileged workloads** create no remaining bypasses.
4. If Secrets leaked, plan **credential rotation at external partners and downstream systems**, not merely Pod restarts.
5. Restore **approved configurations** via IaC/GitOps, testing mTLS identities and exact TLS peer verification.
6. Run **positive tests** for business operations, **negative tests** for unauthorized principals/destinations, and **failover tests** within approved scope.
7. Monitor **gateway policy rejects, direct-egress denies, partner transaction logs, API error rates, and NAT IPs** afterward.

### Phase 4 — Handoff and recurrence prevention

An incident report should capture:

~~~text
Case ID, severity, time window (UTC):
Cluster/mesh mode/version, affected namespaces/identities:
Expected egress path and enforcement points:
Observed path, source/destination/protocol:
Gateway route/policy ID and certificate/trust status:
CNI/host/cloud firewall and NAT evidence:
Partner-side source IP/auth/application evidence:
IAM/RBAC/config actor and change revision:
Containment/credential rotation/recovery steps:
Positive/negative tests and residual risks:
Owners, expiry of temporary exceptions, follow-up deadlines:
~~~

**Closure criteria:** valid outbound flows restored within SLO, zero out-of-policy bypass paths remaining, compromised credentials handled per scope, audits intact for investigation, and every temporary exception carries an owner and expiration date.

## 30. Implementation Checklist for Network, Platform, and Security

| Question | Required evidence |
| --- | --- |
| Does the chosen egress gateway match implementation/mode/version? | Mesh inventory, gateway Deployment/Pod, Istio/Gateway API capability |
| Which identities and trust domains own source workloads? | Namespace/SA/mesh cert inventory and access reviews |
| Are hostnames/ports/protocols explicitly routed to the gateway? | Effective sidecar/ztunnel/waypoint/gateway config |
| Are mesh mTLS and external TLS/mTLS separated? | Hop-by-hop TLS diagram and certificate tests |
| Who performs external server CA/SAN validation? | TLS mode config, negative wrong-CA/SAN tests |
| Is `ServiceEntry` mistaken for a firewall? | Routing/network policy design review |
| Does gateway inbound accept only approved principals? | `AuthorizationPolicy` and authN/mTLS logs |
| Can the gateway call only approved destinations? | Egress route policies, network firewalls, negative tests |
| Can unmeshed/`hostNetwork`/privileged Pods bypass? | Admission inventory, CNI/host negative tests |
| Are DNS, DoH, direct IPs, and IPv6 covered by policy? | Resolver/firewall audits, IPv4/IPv6 test evidence |
| Are DNS/xDS/SDS/CA/API/metrics needs of workload Pods accounted for? | Dependency inventory and positive bootstrap tests |
| Does Kubernetes CNI enforce NetworkPolicy on expected paths? | CNI capability matrix and flow/deny logs |
| Do gateways/nodes egress via approved firewalls/NAT? | Effective routes, NAT flow logs, public IP evidence |
| Are public NAT IPs stable across zones/failovers? | Partner allowlists and failover reports |
| Are TLS client credentials/API tokens isolated per partner/tenant? | Secret custody, scopes, rotation audits |
| Are HTTP/gRPC/streaming deadlines and retries suitable? | Latency/error/retry budget tests |
| Are gateway HA, capacity, and conntrack/SNAT ports sized? | Load tests, FD/CPU/RAM, NAT and partner SLO evidence |
| Does gateway failure prevent unintended direct fail-open? | Staging fault injection and negative tests |
| Do logs capture source identity, route, policy decision, and partner outcome? | Sanitized audit samples and trace correlation |
| Do RBAC/GitOps block unapproved policy edits? | RBAC checks, PR approvals, IaC guardrails |
| Does every exception carry owner, expiry, review, and rollback? | Change records, residual risk, monitoring |

## 31. Summary

**Egress gateways and outbound boundaries** shape and control traffic leaving workloads in a service mesh toward networks/services outside the trust domain. A well-built gateway centralizes **workload identity authorization, routing, TLS handling, logging, quotas, and external network egress**. However, **a gateway existing does not make it mandatory**: unproxied workloads, `hostNetwork`/privileged Pods, direct IPs, alternate DNS, or IPv6 create bypasses unless CNI/host/cloud firewalls enforce independent policies.

In mesh mTLS, separate **two trust layers**: mesh **mTLS between workloads/proxies and the egress gateway**, followed by **TLS/mTLS to external partners**. **TLS passthrough** preserves client-owned end-to-end TLS while hiding HTTP content from the gateway; **TLS origination** places external cert, hostname, and client-credential validation onto the gateway. **SNI, DNS, `ServiceEntry`, and `REGISTRY_ONLY` never replace peer identity verification and network-layer enforcement.**

In **SECURITY_NETWORK_SECURITY**, a trustworthy outbound boundary must prove—via **effective proxy configs, workload identity/mTLS, Kubernetes/CNI/host/cloud firewalls, NAT logs, TLS validation, partner audits, and positive/negative tests**—that **only authorized workloads call exact approved external targets along the intended path**, **direct/bypass paths outside policy are blocked**, and **gateways retain HA, capacity, rollbacks, credential rotation, and telemetry to handle partner or mesh failures**.
