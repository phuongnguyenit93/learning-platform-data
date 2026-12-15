# Sidecar Proxies and Request Paths in a Service Mesh

## 1. What Is a Sidecar Proxy, and Why Do Requests Not Go Straight to the Service?

In a microservices architecture, an application may call dozens of services over HTTP, gRPC, or TCP. If every application implements its own **service discovery, TLS/mTLS, peer authentication, retries, timeouts, circuit breaking, load balancing, and telemetry**, these networking capabilities will vary across languages and versions. A **service mesh** moves part of inter-service connectivity into a **data plane** operated under centralized policies, usually managed by a **control plane**.

In the **sidecar** model, a separate proxy process (such as Envoy or a mesh-supported proxy) runs alongside the **application workload**, commonly inside the **same Kubernetes Pod**. The application still handles business logic; the proxy can handle **outbound and inbound connections**, establish mTLS to the peer proxy on the other side, enforce policies, or collect telemetry as configured. Within each Pod, the sidecar usually **shares a network namespace with the app**; thus packets leaving or entering the Pod can be routed to the proxy before reaching the application process.

For example, **orders** calls **payments**. Without a mesh, orders might open a connection directly to payments. With sidecar capture, the logical path becomes:

~~~text
Orders app -> Orders sidecar -> network -> Payments sidecar -> Payments app
~~~

**Key point:** a sidecar **does not automatically create an extra physical network hop between two Pods** if it runs in the same Pod, but it adds one or more **TCP/TLS/HTTP processing points in the data path**. Depending on configuration, the app↔sidecar connection may be **plaintext over loopback/Pod network namespace**, while proxy↔proxy is protected by **mTLS**. Therefore, do not abbreviate this as "all requests are always end-to-end TLS from app to app."

In the **SECURITY_NETWORK_SECURITY** module, understanding the request path through a sidecar is foundational for analyzing **network segmentation, firewalls, identity, TLS/mTLS, IDS/IPS, tracing, cloud VPC flow logs, and troubleshooting**. Looking only at the destination IP or an ingress access log makes it easy to miss which proxy actually enforced the policy.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between **application containers, sidecars, control plane, and data plane**.
2. Diagram the **outbound/inbound request path** for HTTP, gRPC, and TCP across two sidecars.
3. Explain **iptables REDIRECT/TPROXY, eBPF/CNI capture, proxy listeners, upstream clusters, and endpoint selection** conceptually.
4. Identify **where TLS terminates/originates, where private keys reside, where mTLS identity is verified**, and plaintext boundaries.
5. Understand how **discovery/xDS, routing, retries, timeouts, connection pooling, and policies** affect each request.
6. Analyze **source IP/NAT, DNS, DNS caching, service VIPs, IPv4/IPv6, headless services**, and bypass cases.
7. Design **telemetry, runbooks, and ALLOW/DENY matrices** to verify paths in practice.

## 2. Components Participating in the Request Path

| Component | Role | Typically contains/knows |
| --- | --- | --- |
| **Application container** | Generates/processes HTTP/gRPC/TCP requests, executes business logic | User/tenant auth, business state, application logs |
| **Local sidecar proxy** | Receives captured traffic, applies routing/TLS/policies/telemetry | Local listeners, upstream clusters, mTLS identity |
| **Remote sidecar proxy** | Receives network traffic into the Pod, verifies mTLS and forwards to app | Peer identity, inbound authorization, inbound listeners |
| **Service discovery / endpoints** | Resolves service addresses and members | Service VIP, Pod IP, DNS records, registry/EndpointSlices |
| **Mesh control plane** | Issues dynamic config and certificates/identity per design | Service graph, policies, destinations, trust information |
| **CA / identity provider** | Issues workload authentication material | Service account/workload identity, cert chain |
| **CNI/network fabric** | Routes Pod↔Pod traffic and enforces network policies | Pod/Node IP, overlay/underlay, NAT/routing state |
| **Ingress/egress gateway** | Dedicated entry/exit point for mesh traffic if used | Public endpoint, TLS termination, route/egress policy |
| **Security/observability plane** | Analyzes flows, logs, tracing, and incidents | Source/dest metadata, request ID, auth decision |

### 2.1. Control plane vs. data plane

The **control plane** configures proxies with **which services exist, which endpoints are healthy, how mTLS should be used, and what timeouts and policies apply**. The **data plane sidecar** directly receives and processes live traffic.

~~~mermaid
flowchart TB
    CP["Mesh Control Plane"] -. "Service, routes, endpoints, policy, cert config" .-> SA["Orders Sidecar"]
    CP -. "Service, routes, endpoints, policy, cert config" .-> SB["Payments Sidecar"]
    APP1["Orders App"] --> SA
    SA ==>|"Pod-to-Pod network / mTLS if configured"| SB
    SB --> APP2["Payments App"]
~~~

**Do not assume requests pass through the control plane on every call.** After receiving configuration, proxies can process traffic on the **data plane without querying the control plane per request**. If the control plane becomes temporarily unreachable, proxies may continue using previously received configuration **depending on product, certificate lifetime, restart state, and policy**. Do not assume the data plane will run indefinitely when the control plane fails.

### 2.2. Having a sidecar container does not mean the proxy is always in the path

A Pod having a proxy container does not guarantee every packet traverses the proxy: there may be **port exclusions, CIDR bypasses, hostNetwork traffic, unsupported protocols, direct loopback calls, or misconfigured capture policies**. Conversely, **ambient/sidecarless** models can place certain mesh functions in a node-level proxy without adding a sidecar to every Pod. Always verify the **actual data path**, rather than concluding from a "mesh enabled" label alone.

## 3. Full Diagram: HTTP Request from Orders to Payments

Assume two Pods are in the same cluster, calling via internal service DNS without an intermediate ingress/egress gateway. Example of an **L7 sidecar proxy on both ends**:

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders App
    participant OS as Orders Sidecar
    participant N as K8s DNS/CNI
    participant PS as Payments Sidecar
    participant P as Payments App
    O->>N: Resolve payments.prod-apps.svc.cluster.local
    N-->>O: Service IP / cluster resolution
    O->>OS: HTTP request via local capture
    OS->>OS: Match listener, route, policy, select upstream
    OS->>PS: New/reused TCP connection + mTLS if mesh policy
    PS->>PS: Validate peer identity + inbound authorization
    PS->>P: Forward local HTTP/TCP request
    P-->>PS: Application response
    PS-->>OS: Response over proxy-proxy connection
    OS-->>O: Response/application error
~~~

### 3.1. Seven steps at the data layer

1. **The application creates a request**, e.g., an HTTP/1.1 GET or gRPC unary call to a service name; the client may use DNS, cached IPs, SDK discovery, or a service VIP.
2. **Local capture** redirects outbound sockets/packets to the sidecar's listener via CNI/iptables/eBPF/TPROXY or an explicit SDK. **Not every implementation captures in the same way.**
3. **The outbound proxy** determines the original destination/service and selects the route/cluster/endpoints using config from the control plane or local config.
4. **The outbound proxy opens or reuses a connection** to the remote endpoint. When the mesh uses mTLS, the proxy verifies the remote certificate/identity against trust policy and presents its own identity.
5. **The remote inbound proxy** accepts the connection, verifies the peer, applies relevant policies such as mTLS requirements and authorization, and forwards to the app listener.
6. **The Payments app** authenticates the user/tenant or business logic per its own requirements and produces a response.
7. **The response returns** in reverse through the proxies and may be recorded in metrics/tracing/logs; proxy-generated retries or timeouts can cause the application to observe **a different outcome than a single backend call**.

### 3.2. Service IP is not necessarily the destination Pod IP

A Kubernetes Service typically provides a **ClusterIP/VIP** mapped to endpoints; many meshes **inspect service identity/host** and select a **Pod endpoint IP** from metadata without passing through kube-proxy DNAT at every step. Other clusters may use **kube-proxy, IPVS, eBPF, or CNI interception**. Do not assume an outbound packet from a sidecar always has dst=ClusterIP on every hop.

### 3.3. At which step is mTLS established?

Typically in a sidecar-to-sidecar model, the **Orders sidecar and Payments sidecar** are the two endpoints of the mTLS session. The app may see only HTTP over localhost, while proxies see application content when performing L7 processing. If the app establishes its own **application-level end-to-end TLS** across a passthrough proxy, the mesh's L7 visibility changes. Always verify **who terminates TLS and who holds the private key** at each hop.

## 4. Traffic Capture: Why Does an App Socket Enter the Sidecar?

With transparent interception, the application does not need to change URLs to a proxy address. A CNI plugin, init container, or agent configures the **network namespace and redirection rules** so eligible traffic enters the proxy. Common families of mechanisms include:

- **Netfilter/iptables REDIRECT:** rewrites destination port/address where appropriate so packets reach a local inbound/outbound listener. The proxy must have a way to infer the **original destination** or use a system-provided mapping.
- **TPROXY / policy routing:** directs traffic to the proxy while preserving original destination information in a suitable model; requires appropriate routing/sockets/capabilities and configuration.
- **eBPF/CNI-based capture:** uses hooks in the kernel/network stack to steer flows per the CNI/mesh implementation; do not assume identical semantics to REDIRECT.
- **Explicit proxy/SDK:** the app may configure `HTTP_PROXY`, a gRPC proxy/interceptor, or a library; transparent capture is not strictly needed then.

~~~mermaid
flowchart LR
    A["Orders process: connect payments:443"] --> K{"Capture rule / CNI"}
    K -->|"Proxy this traffic"| L["Local outbound listener"]
    K -->|"Excluded/bypass"| R["Original network path"]
    L --> D["Routing & mTLS origination"]
    D --> P["Remote Pod / gateway"]
    R --> P
~~~

### 4.1. Capture scope must be tested

| Traffic type | Question to answer |
| --- | --- |
| **Pod egress TCP** | Which ports/IPs are captured, and are there exclusions? |
| **Pod ingress TCP** | Does traffic to app ports enter the inbound proxy or reach the app directly? |
| **Loopback** | Does the app calling 127.0.0.1 or ::1 bypass the proxy? |
| **Pod-to-Pod direct IP** | Does calling a Pod IP go through the proxy, get denied, or pass through? |
| **Pod-to-Service VIP** | Does the proxy recognize service metadata and load balance? |
| **DNS UDP/TCP 53** | Which resolver/capture handles DNS queries, and is there a DNS proxy? |
| **UDP/QUIC/ICMP** | Does the implementation support it? Do not assume a TCP sidecar understands all UDP |
| **HostNetwork/NodeLocal** | Is it outside normal Pod capture policy? |
| **IPv6** | Do capture, service discovery, and policies cover dual-stack? |
| **Init/ephemeral containers** | Do their connections share the same network namespace/capture? |

**Do not add arbitrary iptables rules in Production to test bypass.** That change can disrupt services and security. Prefer inspecting capture configs, proxy configs, and using authorized lab/staging environments for testing.

### 4.2. Capture and authorization are different

Traffic being **redirected into the proxy** does not mean it is **allowed**. After capture, the proxy still applies mTLS, identity, L4/L7 authorization, and routing policies. Conversely, **traffic bypassing the proxy** can evade policies enforced solely at the proxy; **NetworkPolicy/cloud firewalls/backend auth** are needed as independent layers.

## 5. Outbound Path in Detail: App → Local Sidecar → Remote Endpoint

A typical L7 proxy has these concepts:

- **Listener:** address/port where the proxy accepts connections.
- **Filter chain / network filter:** processes a connection, TLS, protocol detection, TCP proxy, or HTTP connection manager.
- **HTTP route:** matches host/path/header/method and selects destination or policy.
- **Cluster:** upstream group with timeout, TLS, load balancing, and connection pool settings.
- **Endpoint:** specific address/port of a backend Pod/VM/gateway.
- **Transport socket/TLS context:** security settings for the upstream connection.

~~~text
Application socket
    |
Capture to outbound listener
    |
Original destination / SNI / HTTP authority / protocol metadata
    |
Filter chain -> route match
    |
Destination cluster -> selected endpoint -> connection pool
    |
TLS/mTLS origination (if enabled & policy valid)
    |
Cloud/CNI network -> remote sidecar/endpoint
~~~

### 5.1. L4 and L7 classification

If the proxy receives **plaintext HTTP or terminates TLS itself**, it can route by **`:authority`/Host, path, header, or gRPC method**. If it only sees an **opaque TCP stream**, it can still select an upstream via **observable IP/port/SNI**, but cannot inspect HTTP bodies or enforce application authorization from ciphertext alone.

**Protocol sniffing** can help proxies auto-detect HTTP/TCP in some environments, but can cause **timeouts, unexpected fallbacks, or misrouting** with custom protocols, HTTP-like byte prefixes, or incompatible TLS. For critical services, declare **service port names/app protocols** explicitly per the implementation and verify in practice.

### 5.2. Service discovery and endpoint selection

The control plane might advertise these endpoints for payments:

~~~text
Service identity: payments.prod-apps.svc.cluster.local
Cluster:         payments-prod
Endpoints:       10.20.0.11:8080, 10.20.0.12:8080
Traffic policy:  mTLS to peer identity payments
Route behavior:  timeout 2 s, no retries for unsafe POST by default
~~~

Addresses in the example are **simulated private IPs**. If Pod `10.20.0.11` is not ready, the control plane/proxy can remove the endpoint via health/discovery mechanisms; however, **slow endpoint updates, stale connection pools, or differing health policies** can still cause 503s. Do not assume Kubernetes readiness and proxy endpoint health have identical semantics.

### 5.3. Source identity differs from source IP

On a proxy-to-proxy connection, the receiver may see **source IP as a Pod/node/proxy address** due to CNI/NAT, while the mTLS peer certificate proves **workload identity**. For service-to-service authorization, cryptographically verified identity is typically more reliable than **IP alone**, which changes as Pods scale, NAT, or traverse gateways. Still, a valid certificate alone is insufficient; **authorization per service/method/tenant** is needed.

## 6. Inbound Path in Detail: Remote Sidecar → Local App

When a connection arrives at the Payments Pod, traffic is directed to the **inbound listener** according to that Pod's capture rules. The proxy may:

1. Determine **TLS/mTLS mode** and complete the handshake if configured.
2. Validate the **certificate chain, trust domain, expiry, and peer service identity** per policy.
3. Enforce **authorization policies** based on workload principal and HTTP/RPC info if visible.
4. Apply **rate/connection limits or telemetry** where the proxy supports them.
5. Forward the connection/request to the internal **Payments app port**.
6. Return the application response back through the proxies to the remote client.

~~~mermaid
flowchart LR
    N["Network packet to Payments Pod"] --> C["Inbound capture"]
    C --> S["Payments Sidecar"]
    S --> I{"Peer authn + authz"}
    I -->|"ALLOW"| A["Payments app: :8080"]
    I -->|"DENY"| D["Reject / policy response"]
    A --> S
~~~

### 6.1. The inbound local hop still needs evaluation

The **inbound sidecar → local app** segment may be a loopback connection to the app port; just because mTLS terminates at the sidecar does not mean every byte between proxy and app is encrypted. Within the same network namespace, sufficiently privileged processes may observe or call localhost apps depending on OS/capabilities/namespace. You should apply:

- **Pod hardening** and restrict extra containers/ephemeral debugging.
- Application-level **user and resource authorization**, rather than trusting localhost IP.
- Controls against **direct app port bypass** outside the mesh flow, based on network policies and actual capture configuration.
- Never treating client-supplied **`X-User`/`X-Role` or identity headers** as trusted principals without verifying their source.

### 6.2. Inbound mTLS rejection does not mean the backend received the request

If the inbound proxy rejects due to an **unknown CA, expired cert, wrong peer identity, or authorization deny**, the **Payments app may never see the request at all**. Client errors may appear as TLS resets, gRPC `UNAVAILABLE`/`PERMISSION_DENIED`, HTTP `403`/`503`, or other codes depending on the rejection point and protocol. Inspect **proxy logs/counters, policy revision, peer identity, and app logs** before concluding the root cause.

## 7. DNS, Service Names, and Paths to Backends

Kubernetes DNS typically resolves **`service.namespace.svc.cluster.local`** to a **ClusterIP** or a list of endpoint addresses for headless services, depending on configuration and service type. However, DNS lookups are **not necessarily performed by the sidecar**: the application, libc, SDK, DNS proxy, node resolver, or service-discovery mechanism may be involved.

| Pattern | Typical path | Notes |
| --- | --- | --- |
| **ClusterIP Service** | Client resolves service name → VIP; capture/mesh picks upstream | Kube-proxy/eBPF/mesh may participate before/after interception |
| **Headless Service** | DNS returns Pod IPs/endpoints | Client may pick IPs directly; traffic policies must still apply |
| **Direct Pod IP** | App connects to Pod address | May alter route identity; do not use to evade mesh policies |
| **External DNS hostname** | App resolves public/private IP, traverses egress sidecar/gateway per policy | DNS alone does not provide peer authentication |
| **ServiceEntry/external registry** | Control plane declares out-of-mesh endpoints per implementation | Missing config may cause unexpected passthrough/blackhole |
| **Multi-cluster service** | Routes to endpoints/other clusters via gateways or cross-network | Requires matching trust domains, DNS, reachability, and network policy |

### 7.1. DNS cache and route cache are two different things

An application may **cache a DNS answer** and use an old IP while the sidecar has received **updated endpoints** from the control plane. Conversely, the app may resolve a new DNS entry while the sidecar retains **stale cluster state** or pooled connections to old backends. When investigating "Pod deleted yet requests still hit old IP," compare **DNS TTL, SDK caching, xDS endpoint updates, connection reuse, and kube-proxy/CNI rules**.

### 7.2. TLS hostname validation and workload identity

If the proxy uses mTLS workload identity to connect to a peer, DNS returning the right IP **does not prove** the peer is the payments service. **Peer identity matching the expected service**, certificate chain, and authorization must be verified. If the app also creates end-to-end TLS concurrently, the **app's** hostname/SAN validation must also be correct. The two mechanisms can coexist or conflict if misconfigured, so map out termination points clearly.

## 8. Service Identity, mTLS Handshake, and Plaintext Visibility Points

In a sidecar service mesh, certificates are typically bound to a **workload/service account identity** rather than solely a Pod IP. **SPIFFE ID/SVID** is a common model, or the platform provides an equivalent workload identity mechanism. Identities are issued and checked against **trust domain, CA/issuer, subject, and policy**.

~~~mermaid
sequenceDiagram
    participant OA as Orders App
    participant OP as Orders Proxy
    participant PP as Payments Proxy
    participant PA as Payments App
    OA->>OP: Plaintext HTTP/gRPC on local hop in this model
    OP->>PP: TLS ClientHello
    PP-->>OP: TLS certificate chain / handshake
    OP->>OP: Verify CA/trust and expected Payments identity
    OP-->>PP: Present Orders workload certificate
    PP->>PP: Verify CA/trust, Orders identity + auth policy
    OP->>PP: Encrypted application request (mTLS channel)
    PP->>PA: Application request on local hop
    PA-->>PP: Application response
    PP-->>OP: Encrypted response
    OP-->>OA: Response to application
~~~

This diagram shows **logical relationships**, not the exact TLS packet sequence across every version. TLS 1.3 and TLS 1.2 have different handshakes/key schedules, and **connection reuse** means subsequent HTTP requests do not re-handshake every time. What matters is **who holds private keys, who verifies peer identity, and where plaintext exists**.

### 8.1. Hop-by-hop trust map

| Hop | Typical encryption/auth | Who can see the HTTP payload? |
| --- | --- | --- |
| Orders app → local sidecar | Many meshes use loopback plaintext; app TLS exceptions exist | App, proxy, and privileged processes at local boundary |
| Orders sidecar → Payments sidecar | mTLS when supported by policy and implementation, peer verification | Cannot read plaintext solely by observing packets on the wire |
| Payments sidecar → Payments app | Typically loopback plaintext; separate app TLS possible | Proxy, app, and privileged processes at local boundary |
| External client → ingress gateway | Endpoint TLS/mTLS; not necessarily mesh workload identity | Ingress termination point and downstream apps accordingly |
| Egress gateway → external service | TLS to external hostname if configured and verified properly | Egress gateway if it terminates/originates and routes at L7 |

**Proxy-to-proxy encryption is not end-to-end confidentiality against the proxies.** A proxy authorized to process HTTP can see payloads and often log request metadata; therefore proxy hardening, log redaction, and debug access controls are crucial.

### 8.2. Do not assume every connection uses mesh mTLS

Reasons:

- Pod lacks injection or **lies outside the mesh**.
- Traffic is excluded from capture by **port/IP/CIDR**.
- The mesh is in **permissive mode**, allowing plaintext or mTLS depending on the peer.
- Calls to external TCP services lack corresponding mesh identities/certificates.
- Presence of gateway/sidecarless segments or **TLS passthrough/app-owned TLS**.
- Config changes have not reached the proxy or the proxy is stale.

Prove it via **negotiated connection metadata, proxy config/logs, peer identity evidence, and policy tests**, not just seeing an "mTLS enabled" manifest in the control plane.

### 8.3. mTLS authentication differs from authorization

A TLS peer certificate proves the **Orders proxy represents the Orders workload** if verifiers/trust are configured properly. It does not prove a user is allowed to **refund someone else's payment**. Payments must verify **function-level/object-level authorization**, user delegation, and tenant boundaries. Mesh authorization can block **Orders → Payments: admin RPC** before the app, yet **app-level resource authorization** remains vital.

### 8.4. Forward secrecy and what is exposed after compromise

When proxies use TLS with **ephemeral (EC)DHE**, sessions can have forward secrecy against certain **subsequent** compromises of long-term authentication keys. However, an attacker with access **inside the proxy process** can still observe plaintext/traffic secrets during processing, or use the workload identity to call services. **Private key rotation, credential expiry, TLS key schedules, and endpoint compromise** are distinct concerns; never claim "mesh mTLS prevents all data leaks."

## 9. Dynamic Configuration/xDS and When the Proxy Learns Paths

Many proxies, especially in the **Envoy** ecosystem, receive dynamic configuration via API families such as:

- **LDS (Listener Discovery Service):** listeners/filter chains.
- **RDS (Route Discovery Service):** HTTP route configuration.
- **CDS (Cluster Discovery Service):** upstream cluster properties.
- **EDS (Endpoint Discovery Service):** cluster endpoints.
- **SDS (Secret Discovery Service):** TLS certificates/private keys/trust bundles per config.

Not every implementation uses all of these APIs, or the same server/transport. They describe the **data plane configuration channel**, not that the control plane reads or decrypts individual requests.

~~~mermaid
flowchart TB
    K["Kubernetes Services / Endpoints / Policies"] --> CP["Mesh control plane"]
    CP --> LDS["Listeners/filters"]
    CP --> RDS["Routes"]
    CP --> CDS["Clusters"]
    CP --> EDS["Endpoints"]
    CP --> SDS["Certificates / trust material"]
    LDS --> PX["Sidecar proxy"]
    RDS --> PX
    CDS --> PX
    EDS --> PX
    SDS --> PX
    PX --> APP["Actual upstream connection"]
~~~

### 9.1. Where to inspect config when routing fails?

Viewing declared **Kubernetes Services** and **mesh CRDs** is not enough. You must inspect **effective proxy configuration**: listeners, filter chains, virtual hosts, route matches, destination clusters, endpoint membership, transport TLS context, and policies. Envoy provides **admin/config dumps, stats, and dynamic config status** depending on deployment; other meshes have equivalent CLIs/diagnostics.

**Security note:** A config dump may contain **sensitive metadata, authentication secrets, or TLS configuration** depending on build and settings. Use only authorized endpoints/CLIs, store outputs in protected systems, and **redact** before attaching to tickets. Never expose proxy admin listeners to Pods/Nodes/the Internet.

### 9.2. Versions and convergence timing

Suppose the control plane pushes a routing update at 09:15 UTC. You cannot conclude **every proxy applied it immediately at 09:15**. There may be delays, rejected configurations, proxy crashes/restarts, endpoint churn, or network partitions. During triage, ask:

1. Did the control plane **accept** the new configuration?
2. Which version did the specific sidecar **receive and apply**?
3. Was the endpoint pool updated and are **old connections** still open?
4. Did trust bundle/cert updates reach proxies on both ends?
5. Do per-workload/region SLIs/metrics confirm the desired behavior?

### 9.3. When the control plane disconnects

Many data planes can continue processing with **last known good config**, though **fresh Pod endpoints, certificate renewals, dynamic policy changes, and proxy restarts** may be impacted. Assess RTO/RPO/availability per implementation—**do not equate control plane outage to immediate data plane outage** or vice versa.

## 10. HTTP/1.1, HTTP/2, gRPC, WebSocket, and TCP Passthrough

**Sidecars do not treat all protocols identically.** A TCP socket may carry multiple HTTP requests or one long-lived stream. Routing/policy decisions must consider **the unit being processed**.

| Protocol | What can the sidecar do if supported/visible? | Operational risks |
| --- | --- | --- |
| **HTTP/1.1** | Host/path/header routing, retries, request metrics | Keep-alive, proxy timeouts, request body buffering |
| **HTTP/2** | Stream/request routing, multiplexing, gRPC | One TCP connection carries many streams, GOAWAY, concurrent limits |
| **gRPC unary** | Method routing, status/trailers, deadlines | gRPC status can differ from HTTP response status |
| **gRPC streaming** | Long-lived streams, per-stream telemetry | Complex drain/idle timeout/reset/retry semantics |
| **WebSocket** | Upgrade support, long-lived connections | Cannot arbitrarily re-route individual messages to different backends |
| **Raw TCP** | Connection routing, mTLS, basic metrics/policies | Blind to HTTP path/JSON/body |
| **UDP/QUIC** | Depends on specific proxy/CNI/implementation support | Do not assume a TCP sidecar handles HTTP/3 |
| **Application TLS passthrough** | May handle as opaque TCP with limited metadata | Cannot enforce WAF/HTTP authorization without decrypting |

### 10.1. How many connections does a gRPC request traverse?

An application channel may open or reuse an **HTTP/2 connection from app → local proxy**, the sidecar may open another **HTTP/2/mTLS connection to the remote sidecar**, and the remote sidecar forwards to the app. Many unary RPCs or streams share one long-lived connection. Consequently:

- **Least connections** is not equivalent to **least active RPCs**.
- A single L4 flow log does not show how many RPCs occurred inside.
- A connection reset can impact multiple concurrent streams simultaneously.
- Automatic retries on RPCs with side effects can cause **duplicate processing**.

### 10.2. WebSockets and graceful draining

During a rollout, a remote Pod may be **drained**: the sidecar stops accepting new connections while existing WebSockets/gRPC streams remain. **Draining deadlines, server shutdown behavior, client reconnects, and auth rechecks** are needed. Never set short timeouts solely to force fast request turnover without analyzing transaction impact.

### 10.3. HTTP/2-to-HTTP/1.1 translation

When a proxy translates HTTP/2 down to an HTTP/1.1 upstream, **`:authority`, `:path`, pseudo-headers, transfer semantics, trailers, and normalization** must be handled consistently. Parser discrepancies between proxy and app can create **request desynchronization** or auth bypass. Use patched software, harden header policies, and test legitimately in staging; never send parser-breaking payloads to unauthorized systems.

## 11. L7 Routing: Host, Path, Header, Subsets, and Traffic Shifting

The control plane might define an example policy:

~~~text
IF authority = payments.prod-apps.svc.cluster.local
AND path starts with /v1/charge
THEN:
  95% requests -> payments-stable
   5% requests -> payments-canary
  Timeout = 3 seconds
  Retry = none for payment creation unless application idempotency is proven
~~~

This is **policy pseudocode**, not a valid product manifest. Some meshes use custom resources like **VirtualService, HTTPRoute, TrafficSplit**, or equivalent route APIs. Always verify **controller/mesh version and effective proxy config**.

### 11.1. Canary weight is not necessarily user ratio

**5% of requests** does not necessarily equal **5% of users, sessions, TCP connections, or traffic bytes**. One user may send many requests; a long-lived gRPC stream pins to one backend. If deploying a 5% canary where 100% of sensitive traffic belongs to one tenant, analyze **client cohorts, hash stickiness, retries, request cost, and payloads**.

### 11.2. Route retries can mask errors or cause damage

Retries help with transient connection errors for **idempotent operations**, but should not be enabled globally for **payment POSTs, resource creation, or gRPC methods with side effects**. Proxies do not know if the backend committed before a connection timeout. You need:

1. An **explicit idempotency contract** or idempotency key in the application.
2. Retry budgets/limits and exponential backoff/jitter where appropriate.
3. Overall timeouts that do not exceed the application deadline.
4. Separation of **connect failures before sending a request** from **response timeouts after sending a request**.
5. Metrics distinguishing **original requests, retries/attempts, and duplicate processing**.

### 11.3. Route fallbacks must be constrained

If a canary subset is unhealthy, falling back to stable may make sense; however, falling back from **Prod to Dev**, from an **authenticated workload to a non-mTLS backend**, or from a **sensitive API to an external endpoint** is a severe risk. Fallback policies must preserve **environment, identity, security classification, and data residency**.

### 11.4. Multi-hop timeout budgets

~~~text
Client deadline:              2,500 ms
Orders app processing budget:   300 ms
Orders outbound sidecar:        2,000 ms
Payments inbound+app target:    1,700 ms
Response/serialization margin:  200 ms
~~~

These numbers are illustrative: **you do not necessarily sum timeouts as strictly sequential phases** because overlaps occur and measurements happen at different boundaries. Track deadline propagation (validated gRPC deadlines/HTTP headers) and measure **app duration, proxy queueing, upstream connect time, and service time** to locate delays. If an outbound timeout exceeds the client deadline, retries may continue consuming resources after the client has given up.

## 12. Sidecars, Load Balancing, and Connection Pools

At the outbound proxy, a route may point to a **cluster** with multiple endpoints. Endpoint selection algorithms may be **round robin, least requests, ring hash, maglev/hash, locality-aware**, or others depending on the proxy. Distribution must account for **health, zone, capacity, and request/stream behavior**, not just algorithm names.

### 12.1. Where does load balancing happen?

A request may go through **multiple load-balancing steps**:

~~~text
Client -> Cloud L4 LB -> Ingress Gateway -> Orders Pod
                                           |
                                           v
                                      Orders Sidecar
                                           |
                            Upstream endpoint chosen by mesh
                                           |
                                      Payments Pod
~~~

The Cloud LB may pick an ingress node, the gateway picks an Orders workload, and the outbound sidecar picks a Payments endpoint. **These three balancing decisions do not automatically synchronize**, and the actual number of load-balancing steps depends on architecture.

### 12.2. Connection pools affect the request path

A proxy can **reuse TCP/TLS connections**, so a **new HTTP request does not always open a new socket** to the backend. When endpoints change, the proxy may continue using an old connection until drain/timeout. This leads to phenomena such as:

- The control plane updated endpoints, yet some streams remain bound to an old Pod.
- New mTLS certificates exist, yet **old connections** retain the previous security context.
- Flow logs show few new connections, while L7 access logs show many requests.
- When upstream connections/streams/queues saturate, the proxy rejects traffic even if the app is healthy.

### 12.3. Circuit breaking, outlier detection, and readiness

Proxies can limit **max connections, pending requests, concurrent streams, or retries**, and temporarily eject endpoints upon specific failure patterns. This differs from **Kubernetes readiness** and **application liveness**:

| Mechanism | Purpose | Risk if misconfigured |
| --- | --- | --- |
| K8s readiness | Stop sending traffic to Pods not ready per the platform | Probe returns 200 while business logic fails, or all Pods become unready |
| Mesh endpoint health | Select sufficiently healthy upstreams via discovery/health | Aggressive outlier ejection empties the pool |
| Circuit breaker | Protect proxy/backend from excessive concurrent work | Low thresholds cause 503s while app still has capacity |
| Connection draining | Stop new assignments while letting in-flight work finish | Too-short deadlines drop streams |
| Retry budget | Bound amplified load from retries | Misconfigured retries cause duplicate writes/cascading overload |

**Do not treat every 503 as a backend-returned 503.** A sidecar/gateway can generate a local reply due to **no healthy upstream, connect timeout, circuit breaker, or policy**. Distinguish response flags, upstream attempts, and application logs.

## 13. Source IP, NAT, Headers, and Client Identity

In a sidecar mesh, source IP can vary across observation points:

~~~text
Orders app socket     -> sidecar capture      (local source)
Orders sidecar socket -> Payments Pod IP      (proxy source Pod IP/NAT)
Payments sidecar      -> Payments app :8080   (loopback/local address)
~~~

If the Payments app only inspects the socket peer `127.0.0.1`, it cannot use that IP to distinguish Orders, Inventory, or unknown callers. **Workload identity** is typically authenticated at the inbound sidecar and may be forwarded via **proxy-set metadata**, but the app must trust metadata only from a **trusted sidecar channel** and enforce its own application policies.

### 13.1. `X-Forwarded-For`/`Forwarded` are not default evidence

Headers like **`X-Forwarded-For`**, **`Forwarded`**, **`X-Request-ID`**, or authenticated-principal headers can be **forged by clients** if the initial ingress does not strip or normalize them. Proxies must know **trusted hops**, preserve client IPs from valid sources, and never pass unverified Internet-client identity headers downstream as authenticated.

### 13.2. PROXY protocol and transparent source IP

Some L4 load balancers/proxies use the **PROXY protocol** to pass source/dest metadata to backends. **The PROXY protocol does not authenticate the sender by default.** If the Payments app accepts this header from arbitrary Pods, an attacker can spoof IPs. Restrict **listener sources + mTLS/workload identity and configure the data path properly**.

### 13.3. NAT/cross-node and flow logs

VPC flow logs may show **Pod IPs, node IPs, overlay/VXLAN outer IPs, or LB/NAT addresses** depending on observation point/CNI. Mesh L7 logs may contain **service principals and HTTP paths**, whereas VPC flow logs do not inherently know end-user identity. During investigations, correlate **source/dest tuples, Pod UID at that timestamp, CNI/NAT mappings, proxy access logs, and trace IDs**.

## 14. Mesh Policy: Authenticating and Authorizing in the Right Request Direction

An mTLS/authorization policy should answer:

1. **Which workload is the peer?** Authenticated via CA/issuer + SPIFFE/SVID or equivalent identity model.
2. **Which service may the peer call?** Allowlist policy by service/namespace/trust domain.
3. **Which operations may the peer perform?** HTTP method/path or gRPC service/method when the proxy has L7 visibility.
4. **What permissions does the end user/tenant inside the request have?** Application/authorization-server rules, not just mTLS.
5. **What if the peer lacks a sidecar or has an invalid cert?** Approved fail-closed/compatibility mode.

### 14.1. L4 and L7 authorization differ

| Policy | Information visibility required | Example |
| --- | --- | --- |
| **L4 identity allow** | Peer workload identity, destination port/protocol | Orders may connect to Payments:8080 |
| **L7 HTTP allow** | Method, normalized path/authority, identity | Orders may send POST /v1/charge |
| **gRPC method allow** | HTTP/2/gRPC service/method metadata | Orders may call CreatePayment, not RefundAll |
| **Application object auth** | User, tenant, order ownership, and data | Cannot charge another tenant's order |

**You cannot enforce L7 method rules on an opaque TCP stream if the proxy does not decrypt/parse the protocol.** Verify protocol classification; if unsupported, rules do not automatically translate into equivalent protection.

### 14.2. Policy-as-intent example (pseudocode)

~~~yaml
# Policy intent illustration, NOT a Kubernetes/Istio/Linkerd manifest.
target:
  workload: payments
  environment: production
transport:
  require_mtls: true
  expected_trust_domain: corp.example.org
rules:
  - caller_workload: orders
    allowed_http_methods: ["POST"]
    allowed_paths: ["/v1/charge"]
  - caller_workload: payment-auditor
    allowed_http_methods: ["GET"]
    allowed_paths: ["/v1/status"]
default: DENY
application_authorization:
  enforce_tenant_and_order_ownership: true
~~~

**Policy-as-code must be verified on the specific implementation.** For instance, some meshes support **Istio AuthorizationPolicy**, while others use **ServerAuthorization/HTTPRoute/auth policies**; some match rules depend on **protocol sniffing, port names, and selector scope**. Do not copy intent pseudocode into a manifest and assume default deny is enforced.

### 14.3. Mesh `PERMISSIVE` mode and migration phase

While onboarding legacy Pods into a mesh, some systems allow **plaintext and mTLS** concurrently (**PERMISSIVE mode**). This reduces downtime, yet requires an **end date**, an inventory of unmeshed clients, plaintext traffic metrics, and **`STRICT` mode** testing before blocking. Do not label PERMISSIVE as "all services fully protected by mTLS."

## 15. Request Paths Through Ingress and Egress Gateways

**Sidecars** typically process connections to/from the workload itself, whereas **ingress gateways** and **egress gateways** can represent network boundaries at the edge of the mesh. An architecture may use all three, though they are not mandatory together.

### 15.1. External client → ingress → service

~~~mermaid
flowchart LR
    C["Browser / Partner HTTPS"] --> W["CDN / WAF / public LB"]
    W --> IG["Ingress Gateway"]
    IG ==>|"mTLS or TLS per design"| S["Orders Sidecar"]
    S --> A["Orders Application"]
~~~

The **client → CDN/WAF → gateway → sidecar** path may involve multiple TLS terminations/originations. The gateway can authenticate user tokens/OIDC/mTLS client certs, route by hostname/path, and establish mTLS with the sidecar. However:

- If the gateway forwards unencrypted HTTP to the backend, evaluate that trust boundary.
- If the sidecar only accepts **mesh workload identities**, Internet callers do not inherently carry such an identity; the gateway itself may be the authorized principal.
- **The application must still authenticate the user/tenant/resource** or consume identity context forwarded over a trusted path.
- **Direct NodePort/LoadBalancer/Pod IP** paths exposed to the Internet can bypass WAF/gateway auth. Separate network controls are needed.

### 15.2. Internal service → egress gateway → external API

~~~mermaid
flowchart LR
    A["Orders App"] --> S["Orders Sidecar"]
    S --> G["Mesh Egress Gateway"]
    G --> F["Cloud firewall / NAT"]
    F --> X["External payments partner"]
~~~

An **egress gateway** helps centralize authorization, logging, TLS origination, and outbound restrictions. However, sidecars can still make direct egress calls if **capture/CNI/routing policies permit bypass**. Enforcing all traffic through the gateway usually requires combining **CNI NetworkPolicy, cloud SG/firewalls, routing, or mesh outbound policies** with runtime evidence.

### 15.3. External TLS origination is not necessarily mesh mTLS

The **sidecar → egress gateway** hop can be protected by mesh workload identity mTLS; the **egress gateway → Internet API** hop typically uses public TLS verifying hostname/CA, or mTLS with a partner-issued client certificate. These two sessions belong to **two different trust domains**. Never take a service mesh private key issued to orders to authenticate against a non-mesh external website.

### 15.4. Outbound policy for unknown services

When an app calls an IP/host **not registered in the mesh**, depending on the mesh it may **passthrough, block/blackhole, or route via fallback**. Safe policy should be **explicit about external destinations and default behavior**, rather than relying on "no ServiceEntry surely blocks it." Test **ALLOW for valid partners and DENY for unauthorized destination DNS/IPs** after every change.

## 16. Sidecars and Network Segmentation: Two Complementary Layers, Not Replacements

Mesh authorization operates at the **proxy/identity layer**; Kubernetes NetworkPolicy or cloud firewalls operate at the **network enforcement point**. A proxy policy is effective only if requests actually **traverse the proxy**.

| Traffic path | Where it can be controlled | Risks to verify |
| --- | --- | --- |
| Orders → Payments via sidecar | Mesh mTLS + L4/L7 authZ + NetworkPolicy | Valid peer ID yet wrong operation/tenant |
| Orders → Payments direct Pod IP | Capture, CNI policy, and app auth | Listener or route classification bypass |
| External → ingress gateway | Cloud LB/WAF/ingress auth + mesh auth | Direct origin/NodePort bypass |
| Orders → Internet | Egress gateway + firewall/SG/CNI | Unknown destination passthrough |
| App → Kubernetes API/metadata | RBAC/IAM/egress policy | Container compromise, token misuse/SSRF |
| Sidecar → control plane/CA | Mesh control communication/auth | Cert/config delivery outage, privileged debug |
| Node/hostNetwork traffic | Node firewall/cloud security controls | Outside Pod-level capture/policies |

### 16.1. Example NetworkPolicy for Orders → Payments

This is an **illustrative policy** for Payments Pods' ingress, allowing only Orders Pods in the Production namespace to call TCP/8080. This does not imply every sidecar/proxy uses this port on the wire; **select ports and selectors based on the actual data path**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-restrict
  namespace: prod-apps
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders
      ports:
        - protocol: TCP
          port: 8080
~~~

**Important warning:** NetworkPolicy evaluates packets at the **CNI** enforcement point, whereas sidecar inbound may receive traffic at a different port/interception point. Depending on CNI and mesh, analyze **original/translated destination packets, sidecar identity, and Pod selectors** to pick the right port; do not copy verbatim across clusters. **This ingress policy also does not create default-deny egress or protect other routes.** App authentication and mTLS policies remain required.

### 16.2. If the app is compromised, can the proxy save everything?

No. An attacker controlling the app process can **send valid requests through the Orders sidecar itself** to Payments within what mesh policy allows. The sidecar knows only Orders' **workload identity**, not **which user is authorized for the payment** unless validated tokens/metadata are checked. Thus **least-privilege method/resource authorization, anomaly detection, and runtime hardening** remain mandatory.

## 17. Security Limits and Common Bypass Patterns

### 17.1. Concise threat model

| Threat/failure mode | Cause | Defense and evidence |
| --- | --- | --- |
| **Plaintext traffic bypass** | Uninjected Pod, excluded port, PERMISSIVE, hostNetwork | Sidecar/capture inventory, STRICT policy, CNI/network tests |
| **Direct origin bypass** | Service exposed via NodePort/direct LB outside gateway | SG/WAF/NetworkPolicy, route inventory, DENY tests |
| **Untrusted identity headers** | Proxy passes client-spoofed XFF/X-Role | Trusted ingress stripping, peer identity, and app authorization |
| **Cross-namespace/Dev→Prod call** | Overbroad mesh allow, wildcard source principal | Least-privilege mesh authZ + namespace isolation |
| **Sidecar admin endpoint exposure** | Debug/admin port reachable uncontrolled | Bind localhost, RBAC, node/Pod firewall, protected diagnostics |
| **Proxy configuration drift** | Sidecar stale/rejects xDS updates | Version/ACK monitoring, config readback, drift alerts |
| **mTLS key compromise** | Process/sidecar/node compromised | Short-lived keys, workload identity scoping, rotation/revocation |
| **HTTP route ambiguity** | Parser/normalization/protocol sniffing differs from app | Fixed protocol, consistent canonicalization, patched proxy |
| **Retry amplification** | Excessive retry budgets, side effects | Idempotency, bounded retries, circuit breakers |
| **No healthy upstream** | Discovery/readiness/outlier ejection | EDS/endpoint readback, proper health checks |
| **Data plane overloaded** | Too many connections/streams/filters | Proxy capacity, resource limits, priority/backpressure |
| **Telemetry leakage** | Proxy logs Authorization/PII | Redaction, sampling, RBAC/retention |
| **Egress policy bypass** | Direct IP, alternative DNS, tunnels, CNI gaps | Network-level deny and verified gateway path |
| **Peer identity spoofing via compromised workload** | Stolen valid key/token | Verifier-side deny, narrow grants, incident response |

### 17.2. "Mesh with mTLS" is not enough for Zero Trust

A Zero Trust-style architecture requires **explicit verification, least privilege, and assuming breach** across multiple layers. mTLS helps proxies verify peers, but does not replace:

- End-user authentication/authorization and object ownership.
- Segmentation for **DB/admin/metadata** and non-proxied paths.
- Hardening/Kubernetes RBAC, secret key distribution, and node isolation.
- **Ingress, egress, DNS, and cloud firewall** policies.
- Application observability, secret misuse detection, and post-incident response.

### 17.3. A mesh outage must not turn into "allow all"

When the control plane, CA, or sidecars encounter errors, do not **disable mTLS, apply wildcard allows, or skip backend certificate verification** as a default fix. Approved fallbacks with bounded risk may be needed; **record expiration, owner, blast radius, and regression tests**. For sensitive systems, prefer **failing closed** on unauthorized paths even at the expense of availability.

## 18. Observability: Which Logs Does a Request Appear In?

A request traversing two sidecars may generate:

1. **Application client trace/log:** user action, request ID, deadline.
2. **Outbound proxy access log:** peer/service route, upstream cluster, status, attempts.
3. **Network flow log:** IP/port/bytes at Pod NIC/node/VPC, without HTTP paths.
4. **Inbound proxy access log:** mTLS peer principal, local authorization, upstream target.
5. **Application server log:** handler, user/tenant authZ, DB status, business outcome.
6. **Cloud/Kubernetes audit:** related config/cert/RBAC/Service/Endpoint changes, not request contents.

~~~mermaid
flowchart TB
    R["Request ID / trace context"] --> A["Orders app span"]
    A --> B["Orders outbound sidecar span/log"]
    B --> C["Network flow metadata"]
    B --> D["Payments inbound sidecar span/log"]
    D --> E["Payments application span"]
    E --> F["DB/application evidence"]
~~~

**Do not assume every mesh creates distributed tracing automatically:** some proxies only propagate or observe trace context and require **application instrumentation/tracing providers/configuration** for complete spans. Adding a sidecar does not automatically reveal database queries or business authorization.

### 18.1. Redacted correlation record example

~~~json
{
  "time_utc": "2026-10-12T10:10:02Z",
  "trace_id": "example-trace-001",
  "source_workload": "orders",
  "destination_workload": "payments",
  "source_namespace": "prod-apps",
  "destination_namespace": "prod-apps",
  "source_principal": "spiffe://corp.example.org/ns/prod-apps/sa/orders",
  "destination_principal": "spiffe://corp.example.org/ns/prod-apps/sa/payments",
  "http_method": "POST",
  "route_template": "/v1/charge",
  "proxy_decision": "ALLOW",
  "upstream_cluster": "payments-prod",
  "response_code": 200,
  "upstream_attempts": 1,
  "tls_peer_verified": true
}
~~~

**This is an illustrative schema**, not JSON guaranteed to be emitted verbatim by any mesh. Never include **Authorization headers, Cookies, payment payloads, raw client certificate private keys, or decrypted TLS secrets** in access logs. If principals contain sensitive tenant/user IDs, apply **redaction or pseudonymization** per policy.

### 18.2. Metrics to correlate together

| Location | Metric | Interpretation |
| --- | --- | --- |
| Orders app | Client-side success, latency p95/p99 | User/business perception |
| Outbound proxy | RPS, retries, response flags, upstream connect errors | Routing and upstream connectivity |
| Inbound proxy | mTLS handshakes, policy DENY, received RPS | Authentication/authorization at destination |
| Payments app | Handler success, business errors, DB pool | Business logic and dependencies |
| K8s | Readiness, EndpointSlices, Pod restarts | Endpoint health/lifecycle |
| CNI/Network | Packet drops, NAT state, flow direction | Packet path and segmentation |
| Mesh control | xDS rejects, stale proxies, CA/SDS refresh | Config/cert propagation |

**An HTTP 200 at the proxy** does not prove the payment succeeded if the app returned 200 with a business error payload. Conversely, **401/403** at an app/gateway may relate to a user token rather than a mesh peer authentication failure. Use request IDs and emission points.

### 18.3. Trace propagation and trust

Trace/request IDs may come from untrusted clients. Ingress should **validate/normalize** headers per policy, never treating a trace ID as proof of user authentication. An attacker can craft a `traceparent` to confuse correlation; logs must also record the **authenticated principal, source peer, gateway ID, and UTC timestamp**.

## 19. Performance and Capacity: What Work Does a Sidecar Add?

Sidecars bring traffic management benefits but also consume **CPU, RAM, sockets, TLS handshakes, file descriptors, and network buffers**. In Pods with multiple proxies, total resources must be sized for **app + sidecar + telemetry agent**.

### 19.1. Costs to benchmark

| Cost | Cause | Metrics |
| --- | --- | --- |
| Latency per request | Local proxy hops, filters, queuing, network | p50/p95/p99, connection/setup/TTFB |
| CPU | TLS crypto, HTTP parsing, metrics, logs, routing | CPU/throttling, handshakes per second |
| Memory | Connection pools, route configs, buffers, TLS state | RSS, OOM, per-connection memory |
| Socket/file descriptors | Both sides of proxy connections, streaming | Open FDs, concurrent connections |
| Network throughput | Proxy copies, encapsulation, retries, headers | Bps/PPS, retransmissions |
| Telemetry cardinality | Metric labels by route/peer/tenant | TSDB series, cardinality, storage cost |
| Control-plane load | Many proxies/watchers, endpoint churn | Config push latency, rejected updates |

**There is no fixed overhead across all meshes.** A proxy handling raw TCP, one using mTLS, and one adding L7 authorization/tracing have different costs. Benchmarks require equivalent workloads with matching **CPU limits, keep-alive, gRPC streams, TLS modes, and logging rates**.

### 19.2. Basic concurrency formula

If on average there are \(\lambda\) requests/second and a request stays within a measurement boundary for an average of \(W\) seconds, Little's Law gives the average number of requests in the system:

\[
L = \lambda W
\]

For example, if a service handles **400 RPC/s** and each RPC spends an average of **0.05 s** from outbound proxy receipt to completion, average concurrency across that boundary is **20 RPCs**. However, this is **not** the number of TCP connections (due to HTTP/2 multiplexing), does not replace p99 or burst capacity, and **does not prove a sidecar needs only 20 sockets**.

### 19.3. Testing with retries and tail latency

If a client receives 100 requests but the proxy retries 40 attempts, the backend may observe **140 attempts** (assuming no other transformations). Backend RPS exceeding client RPS may result from retries, fan-out, health checks, or legitimate calls; do not automatically assume an attack. Track **retry amplification ratio, per-route timeouts, queue depth, healthy upstream endpoints**, and business SLIs.

### 19.4. Graceful shutdown

During rolling deployments, the application and sidecar must coordinate **readiness=false, endpoint removal, draining, in-flight requests/streams, and termination grace period**. If the proxy shuts down before the app finishes or vice versa, connections may reset. For long-lived gRPC streams/WebSockets, plan **deadlines and client reconnect behavior**; do not wait indefinitely or kill immediately based on untested templates.

## 20. Troubleshooting Hop by Hop: Start from Symptoms, Then Gather Evidence

### 20.1. Decision diagram

~~~mermaid
flowchart TD
    A["Request fails or times out"] --> D{"Did app resolve destination?"}
    D -- "No" --> DNS["DNS, namespace, service, app cache"]
    D -- "Yes" --> C{"Outbound capture/listener?"}
    C -- "No" --> CAP["Injection, CNI, REDIRECT/TPROXY, port exclude"]
    C -- "Yes" --> R{"Route/cluster/endpoints exist?"}
    R -- "No" --> CONF["xDS/LDS/RDS/CDS/EDS, readiness"]
    R -- "Yes" --> T{"Network/mTLS to remote proxy?"}
    T -- "No" --> NET["NAT, NetworkPolicy, trust, cert/SDS, route"]
    T -- "Yes" --> I{"Inbound policy allows?"}
    I -- "No" --> AUTH["Peer identity, authZ, mode, protocol"]
    I -- "Yes" --> APP["Local app port, business auth, DB, SLO"]
~~~

**This decision flow narrows down causes**, without ruling out simultaneous multi-layer issues. For example, DNS caching and an expired cert can happen together; a request can fail from a deadline before inbound steps are logged.

### 20.2. Common symptoms and required evidence

| Symptom | Likely hypothesis | Evidence needed |
| --- | --- | --- |
| App connect timeout with no proxy logs | Traffic bypassed capture, app used different protocol/port | Pod netns/capture config, socket source/dest, CNI flows |
| Outbound proxy logs "no route" | RDS/route authority/path mismatch | Effective routes, `:authority`/SNI/protocol |
| "No healthy upstream" | Empty EDS, readiness, outlier ejection | Endpoint membership, health, route cluster |
| TLS handshake error | CA, expiry, peer SAN/SPIFFE ID, policy mismatch | Cert metadata, mTLS mode, SDS refresh, time |
| Outbound success but no inbound log | Network drop, NAT, wrong endpoint, logging scope | Flow logs on both sides and route/firewall |
| Inbound DENY, app sees no request | Mesh authZ/mTLS peer rejection | Inbound proxy decision, principal, policy revision |
| App 401/403 while proxy mTLS succeeds | User token/scopes/tenant rejected by app | Redacted app auth logs, API contract |
| 503 from sidecar while backend health OK | Circuit breaker, timeout, stale cluster, connection pool | Proxy response flags, upstream attempts |
| gRPC UNAVAILABLE after rollout | Drain, GOAWAY, mTLS, endpoint churn, deadline | gRPC status, stream metrics, Pod termination |
| Only one region or IPv6 fails | Route/trust/endpoint/capture drift | Per-region/pod config, IPv4/IPv6 checks |
| Slow response body despite fast app | Buffering, retries, network bandwidth, proxy queue | Per-hop latency and attempt metrics |
| Service fails calling external API | Egress gateway, DNS, TLS origination/peer verification | Egress route, policy, server cert, NAT |

### 20.3. Least-invasive collection workflow

1. **Confirm scope:** Source workload, destination, URI/RPC method, region/namespace/cluster, UTC event window, request ID.
2. **Inspect application SLIs:** HTTP/gRPC status, deadline, business operation, latency.
3. **Inspect sidecar outbound logs/metrics:** Chosen cluster, endpoint, attempts, response flags, route match.
4. **Inspect inbound logs/metrics:** Handshake result, peer principal, authZ decision, app forwarding.
5. **Check effective proxy config:** xDS status, listeners/filters, routes, clusters/endpoints, SDS.
6. **Cross-check Kubernetes:** Service/EndpointSlices, Pod readiness, sidecar injection, workload labels/ServiceAccount, rollout.
7. **Cross-check networking:** Pod/node CNI, NetworkPolicy, security groups/firewalls/NAT, ingress/egress gateways, IPv6/DR.
8. **Use packet capture in lab or authorized scope if needed**, never recording credentials/TLS keylogs in Production.
9. **Conclude from evidence**, deploy narrow approved changes with canary and rollback, and verify ALLOW/DENY.

### 20.4. Do not run arbitrary debug commands

Proxy admin ports, packet captures, kubelet debugging, and mesh CLIs can expose **secrets or sensitive data**. Use only on authorized assets; prefer **read-only effective config, metrics, and request logs**. When retrieving config dumps, enforce **role-based access, short retention, and redaction**, and never paste certificate private keys or raw JWTs into chat/tickets.

## 21. Sidecar Injection, Pod Lifecycle, and Ambient Mode

A service mesh typically has **two tasks**: deciding **which workloads participate** and ensuring those workloads have **proxies/traffic capture/identities** at the right time. A Deployment labeled for sidecar injection does not prove all running Pods were mutated or all traffic is captured.

### 21.1. Admission-time injection

Some meshes rely on a **mutating admission webhook** to inject proxy containers, volumes, init settings, and annotations when a Pod is **created**. Mechanisms/details vary by implementation.

~~~mermaid
sequenceDiagram
    participant D as Deployment / User
    participant K as Kubernetes API Admission
    participant M as Mesh Injector
    participant N as Scheduler/Kubelet/CNI
    participant P as Pod runtime
    D->>K: Create Pod
    K->>M: Admission review (if selector matches)
    M-->>K: Pod spec patch: proxy/volumes/config
    K->>N: Schedule and start Pod
    N->>P: Configure network capture and containers
    P->>P: Proxy receives discovery/cert and becomes ready
~~~

**Do not assume enabling a namespace label injects sidecars into already-running Pods.** Typically, Pods must be **recreated/rolled out**, and the effective spec checked. If the admission webhook or CNI setup fails, Pods may fail to create, run without a proxy, or fail closed depending on failure policy—a **security and availability** decision requiring review.

### 21.2. Sidecar and application startup

The application may start before the proxy **receives endpoints, certificates, or listeners**; early connections may fail, get captured before proxy readiness, or bypass depending on setup. Check:

- **Pod readiness probes** reflecting both **app and proxy** needed to serve traffic.
- **Startup order** and whether the proxy starts before the app per implementation.
- **DNS and certificate issuance** immediately after Pod creation.
- **Graceful termination** of app/sidecar, especially long-lived TCP streams.
- **Workload identity binding** when Pods change ServiceAccounts or nodes.

Do not equate **Pod Ready** with **successful mTLS to every upstream endpoint**. Synthetic permitted requests or mesh telemetry are needed to verify end-to-end readiness.

### 21.3. Sidecar-per-Pod vs. ambient/sidecarless

| Attribute | Sidecar model | Ambient / sidecarless model (implementation-dependent) |
| --- | --- | --- |
| Where data plane processes | Proxy alongside Pod or close to app | Partly at node/network layer, optionally adding L7 waypoint |
| Per-Pod cost | Additional container/process/resources | Shared per node/waypoint, different overhead profile |
| L4/mTLS identity | Typically in Pod sidecar | May reside in secure node tunnel/agent |
| HTTP L7 policy | Present at sidecar if inspecting HTTP | May require an L7 waypoint or separate component |
| Capture | Pod-local interception/CNI | Node-level/CNI redirection per model |
| Trust boundary | Proxy inside Pod network namespace | Shared node proxy/waypoint, different blast radius |
| Troubleshooting | Local sidecar config + app | Node/ztunnel/waypoint or corresponding architecture |

**Sidecar assumptions must not be applied mechanically to ambient.** For example, an ambient data plane may ensure **L4 mTLS** yet not enforce L7 HTTP rules without a configured **waypoint**. When a service changes modes, verify the new **policy enforcement points and trace/log sources**.

### 21.4. Sidecar injection does not fix all container security issues

A sidecar does not inherently isolate **process memory, container filesystems, kubelet sockets, ServiceAccount tokens, or Pod networking**, nor does it replace Kubernetes RBAC. If an app suffers RCE, an attacker can use **the app's permissions and legitimate requests through the sidecar**. Complementary **PodSecurity, non-root execution, capability minimization, secrets management, network egress controls, and auditing** remain essential.

## 22. Case Study A: HTTP 503 After Rollout While Service Remains Ready

**Hypothetical scenario:** Orders in Prod calls Payments over HTTP/gRPC. After scaling Payments from 2 to 5 Pods, customers experience intermittent 503s. Kubernetes shows all 5 Pods Ready, yet the outbound proxy occasionally logs **no healthy upstream** and **upstream connect failure**.

### 22.1. Hypotheses to separate

| Hypothesis | Why plausible | Evidence |
| --- | --- | --- |
| EDS/endpoint cache not yet converged | Proxies hold stale/missing endpoint lists | Effective endpoints per sidecar, xDS ACK/NACK |
| Payment sidecar not yet ready | App readiness OK but proxy/cert not ready | Proxy readiness, SDS, mTLS handshake |
| Mesh ejection/circuit breaker | Backends ejected due to errors or connection limits | Outlier counters, pending requests, healthy host count |
| Route points to wrong subset label | Canary route targets subset with no endpoints | Route/cluster/subset selectors, Pod labels |
| NetworkPolicy/CNI blocks new Pods | IP/node/namespace changed | Flow logs/CNI DENY, return routing |
| Application itself returns 503 | DB dependency or payment processing error | Payments app logs, upstream response correlation |

### 22.2. Investigation procedure

1. Collect **trace ID, route, user operation, UTC timestamp, workload/Pod name, and gRPC status**.
2. At the **Orders outbound proxy**, inspect cluster name, selected endpoint, retries, and response flags.
3. At the **Payments inbound proxy**, verify whether requests arrived, mTLS peer identity, and authZ decisions.
4. Compare **effective EDS** against Kubernetes EndpointSlices at the same timestamp; verify endpoint health, Pod labels, and zones.
5. If the upstream never saw the request, inspect **CNI/NetworkPolicy/routing/mTLS**; if the app saw it, investigate Payments and the DB.
6. Apply a narrowly scoped **config/routing/health** fix, canary it, and verify both **ALLOW Orders→Payments** and **DENY Dev→Payments**.

### 22.3. What not to do

Do not switch all upstreams to **plaintext passthrough**, disable mTLS STRICT, open ANY/ANY firewalls, or increase retries indefinitely to mask 503s. Those changes can **open unauthorized access** or overload the DB/Payments.

**Lesson:** Service discovery in a mesh involves **multiple readiness layers**: Kubernetes Pod readiness, route config, endpoint availability, proxy connectivity, TLS identity, and application dependencies. Each layer yields different evidence.

## 23. Case Study B: mTLS Peer Identity DENY Even Though Pod IP Is Reachable

**Hypothetical scenario:** The Orders team migrates a workload to a new ServiceAccount **`orders-v2`**, while Payments' inbound policy still permits only the old **`orders`** principal. Ping/port reachability may still work depending on policy, but requests to `/v1/charge` are denied at the inbound sidecar.

### 23.1. Summary of hypothetical data

~~~text
Orders Pod:
  namespace = prod-apps
  serviceAccount = orders-v2
  sidecar injected = true
  outbound mTLS = enabled

Payments inbound policy:
  allowed principal = spiffe://corp.example.org/ns/prod-apps/sa/orders
  current peer = spiffe://corp.example.org/ns/prod-apps/sa/orders-v2
  result = DENY

Payments app:
  request not observed
~~~

### 23.2. Proper resolution

- Confirm certificate **issuer/trust domain, subject/SPIFFE ID, expiry**, and service account mapping.
- Inspect actual **inbound authZ** (effective policy); do not alter mTLS certificate validation if certs are valid.
- Evaluate business authorization for **`orders-v2`**, rather than allowing a new principal solely because the name looks similar.
- Update the **explicit identity** policy after review, roll out narrowly, and verify **`orders-v2` ALLOW** and **unauthorized-principal DENY**.
- Monitor **proxy DENYs, application requests, and Pod identities** after the change.

### 23.3. Lesson

**Network reachability and valid TLS identity do not equate to application authorization ALLOW.** Changing a ServiceAccount name directly impacts **mTLS principals and mesh authorization** even if IP addresses, DNS, and application code remain unchanged.

## 24. Case Study C: Egress Gateway Bypassed When Calling External API

**Hypothetical scenario:** The organization mandates that Orders call an external fraud API through an egress gateway to control TLS/traffic and log metadata. The gateway dashboard shows almost no traffic, yet the NAT gateway shows outbound TCP/443 from several Orders Pod IPs to external IPs.

### 24.1. Scope of investigation

| Observation | Hypothesis | Additional evidence |
| --- | --- | --- |
| Sidecar outbound sends few requests via gateway | Route/ServiceEntry mismatch, passthrough | Effective outbound clusters and routes |
| NAT still sees egress | Pod or node has a direct route | CNI/SG/firewall, source Pod UID/time |
| Application works normally | External API reachable, does not prove gateway policy | Gateway logs and TLS endpoint metadata |
| A group of Pods lacks proxies | Injection label/webhook failure or old Pods | Effective Pod spec, proxy readiness |
| External hostname has multiple IPs | DNS/caching, differing route classification | DNS logs, SNI, destination IP mapping |

### 24.2. Remediation plan

1. Map **app→sidecar→egress gateway→NAT/firewall→external** at every network hop.
2. Inspect **mesh routes/service registration, proxy capture, sidecar mode, protocols, and exclusions**.
3. Enforce **network egress deny** outside the gateway per approved policy and CNI/cloud capabilities.
4. Ensure the gateway **verifies TLS peer identity** of the external service without disabling hostname verification.
5. Add **metrics for direct egress vs. gateway egress**, canary one workload, and monitor false positives.
6. Test **ALLOW fraud API via gateway**, **DENY direct IP bypass**, and **DENY other endpoints**; check IPv4/IPv6 if dual-stack.

### 24.3. Lesson

**Mesh egress policies only apply on the data path they control.** If the sidecar or gateway is bypassed, independent **NetworkPolicy/cloud firewall/route enforcement** is required—not merely adding a route and hoping the app uses it.

## 25. Offline Python Lab: Interpreting a Request's Journey and Failure Point

The goal is to classify **simulated** events across stages: app source, outbound sidecar, network, inbound sidecar, and app destination. The code operates strictly in memory; **it opens no sockets, accesses no Kubernetes API, creates no certs/secrets, runs no proxies, and sends no requests**.

### 25.1. Data and rules

- A request may have **insufficient evidence** due to disabled/delayed logging, so conclusions are labeled **unknown** instead of guessing.
- If the remote inbound proxy logs **DENY**, the request was blocked by the proxy's policy; do not assume the Payments app processed it.
- If outbound logs **`no_healthy_upstream`**, the request may never have reached the network/remote sidecar; do not immediately blame the application.
- If both proxies log **ALLOW** yet the app returns **403**, it may be business authorization rather than an mTLS failure.
- Status labels in this lab are **custom normalized labels**, not official Envoy stats/response flags.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Evidence:
    request_id: str
    source_app_sent: bool
    outbound_decision: str | None
    outbound_upstream: str | None
    remote_inbound_decision: str | None
    remote_peer: str | None
    destination_app_status: int | None


def assess_path(e: Evidence) -> tuple[str, str]:
    """Classify checkpoint, without claiming an absolute root cause."""
    if not e.source_app_sent:
        return ("SOURCE_APP", "No request emitted in the simulated evidence")

    if e.outbound_decision is None:
        return ("UNKNOWN", "Missing outbound proxy evidence")

    if e.outbound_decision == "NO_HEALTHY_UPSTREAM":
        return ("OUTBOUND_DISCOVERY", "Check route, cluster and endpoints")

    if e.outbound_decision == "DENY":
        return ("OUTBOUND_POLICY", "Check outbound authorization")

    if e.outbound_decision != "ALLOW":
        return ("UNKNOWN", "Unrecognized outbound status")

    if e.remote_inbound_decision is None:
        return ("UNKNOWN", "Check network, mTLS or missing inbound logs")

    if e.remote_inbound_decision == "DENY":
        return ("INBOUND_POLICY", "Check authenticated peer and policy")

    if e.remote_inbound_decision != "ALLOW":
        return ("UNKNOWN", "Unrecognized inbound status")

    if e.destination_app_status is None:
        return ("UNKNOWN", "Check app evidence and response telemetry")

    if e.destination_app_status >= 500:
        return ("APP_OR_DEPENDENCY", "Investigate application response")

    if e.destination_app_status in (401, 403):
        return ("APP_AUTHORIZATION", "Investigate user/tenant access")

    return ("END_TO_END_OBSERVED", "Observed app status; inspect semantics")


samples = [
    Evidence("req-1", True, "NO_HEALTHY_UPSTREAM", None, None, None, None),
    Evidence("req-2", True, "ALLOW", "payments-1", "DENY",
             "spiffe://corp.example.org/ns/prod-apps/sa/orders-v2", None),
    Evidence("req-3", True, "ALLOW", "payments-1", "ALLOW",
             "spiffe://corp.example.org/ns/prod-apps/sa/orders", 403),
    Evidence("req-4", True, "ALLOW", "payments-2", None, None, None),
    Evidence("req-5", True, "ALLOW", "payments-2", "ALLOW",
             "spiffe://corp.example.org/ns/prod-apps/sa/orders", 200),
]

for e in samples:
    print(e.request_id, assess_path(e)[0])

assert assess_path(samples[0])[0] == "OUTBOUND_DISCOVERY"
assert assess_path(samples[1])[0] == "INBOUND_POLICY"
assert assess_path(samples[2])[0] == "APP_AUTHORIZATION"
assert assess_path(samples[3])[0] == "UNKNOWN"
assert assess_path(samples[4])[0] == "END_TO_END_OBSERVED"
~~~

Expected output:

~~~text
req-1 OUTBOUND_DISCOVERY
req-2 INBOUND_POLICY
req-3 APP_AUTHORIZATION
req-4 UNKNOWN
req-5 END_TO_END_OBSERVED
~~~

### 25.2. What the lab cannot prove

1. It does not verify **JWT/certificate signatures**, SPIFFE IDs, TLS negotiation, IAM, or Kubernetes RBAC.
2. It does not know **which NICs** or ingress/egress gateways an actual request traversed.
3. It does not simulate **retries, HTTP/2 multiplexing, NAT, route reconfiguration, or endpoint churn**.
4. The label **`END_TO_END_OBSERVED`** only indicates an app status was present in the record; **it does not prove the payment succeeded in business terms**.
5. Missing inbound logs could stem from **network drops, sidecar crashes, sampling, disabled logging, or mismatched correlation IDs**, not necessarily a network fault.
6. No admin/debug endpoints are queried, and no real logs or production configs are read.

### 25.3. Extension exercises

1. Add UTC **`event_time`/`ingest_time`** fields to detect logs arriving late relative to the request.
2. Add **source/destination Pod UID** and historical IP mapping to avoid misattributing replaced Pods.
3. Add **route/cluster config revision** and compare control plane vs. effective proxy state.
4. Add **`attempt_count`/`retry_status`**, explaining impact on non-idempotent POSTs.
5. Add **`mTLS peer verified`** as true/false/unknown; do not default to true when logs are missing.
6. Distinguish **application 403** from **sidecar policy DENY** via the response origin.
7. Add one **authorized egress gateway path** test and one **direct egress bypass** test using simulated data only.
8. Build a summary with **evidence confidence**, avoiding labeling something an attack from a single symptom.

## 26. Operations Runbook: From Configuration Change to Safe Rollback

When deploying a new mesh policy or route, incidents often involve **who had permission to edit the control plane, which proxies received the config, and which endpoints were actually selected**. A safe runbook must verify **both availability and security ALLOW/DENY**, not just seeing "errors stopped."

### 26.1. Before making changes

1. **State the objective clearly:** Adding mTLS STRICT, changing a service account principal, shifting a canary, adding an egress gateway, or rotating a CA?
2. **Diagram current and target request paths** across app/outbound proxy/network/inbound proxy/app; mark ingress/egress gateways if present.
3. **Inventory workloads and capture:** Namespaces, sidecar injection status, outbound/inbound listeners, excluded ports, ambient segments.
4. **Lock down policy details:** Workload identity, trust domain, app methods/routes, external destinations, fallback, and default-deny semantics.
5. **Take authorized config snapshots:** Mesh resources, effective xDS, healthy endpoints, certificate expiry, Cloud SG/CNI/NetworkPolicy.
6. **Measure baseline:** Success rate, HTTP/gRPC statuses, p95/p99, retries, connection/stream counts, proxy CPU/memory.
7. **Plan rollback:** Who approves, which changes are reversible, and scenarios where reverting to insecure/plaintext is prohibited.

### 26.2. Canary rollout and verification

~~~mermaid
flowchart TD
    A["Approve plan + immutable change record"] --> B["Deploy staging / canary slice"]
    B --> C["Read effective proxy route, endpoint and mTLS policy"]
    C --> D["Run ALLOW and DENY tests from authorized workloads"]
    D --> E{"SLI and security checks pass?"}
    E -- "No" --> F["Safe rollback or fix-forward"]
    E -- "Yes" --> G["Gradually increase coverage"]
    G --> H["Check control/data plane convergence"]
    H --> I["Audit, post-change diagrams and handoff"]
~~~

**Canary traffic** should be selected by appropriate identity/session/tenant rather than a raw request percentage if the application is stateful. For payments, POST operations, and streaming RPCs, avoid **mirroring/duplicating real transactions** to compare two backends.

### 26.3. Rollback does not mean opening ANY/ANY

If mTLS STRICT causes an outage due to uninjected Pods, options include **fixing injection/certs/trust/bindings** or rolling back the policy per an approach **approved by the security owner**. Never flip the whole mesh to **PERMISSIVE**, disable authorization, trust unknown CAs, or enable open external passthrough. Distinguish a **technical outage** from a **time-bounded security exception**.

### 26.4. Change/incident ticket template

~~~text
CHANGE / INCIDENT ID:
Owner / security reviewer / UTC window:
Source workload, namespace, ServiceAccount, cluster:
Destination workload/endpoint and route:
Expected app flow / network and TLS hops:
Expected peer principal / trust domain / auth policy:
Current proxy config revision, inbound/outbound listeners:
Routing: host/path, cluster, endpoints, retries, timeouts:
Capture: CNI, excluded ports, inbound/outbound mode:
Network: CNI policy, SG/firewall, LB/NAT, IPv4/IPv6:
Evidence: proxy logs, xDS, SDS, application, flow logs:
Security tests: ALLOW caller, DENY unauthorized/bypass:
App SLI / p95/p99 / streaming behavior:
Rollback criteria and owner:
Readback / remaining risk / postmortem:
~~~

### 26.5. When sidecar compromise or private key leak is suspected

1. Identify the **scope/identity** of the affected proxy, Pod/node, and all services it is authorized to call.
2. Isolate the workload or block its peer principal **at the verifier** per the incident plan, rather than just deleting the Pod.
3. Rotate/replace the **workload certificate/private key** and review CA/trust; a leaf key leak **does not automatically mean** the CA private key is compromised.
4. Correlate **mTLS peer auth, application authorization, cloud IAM, CNI flows, and Kubernetes audit** for misuse.
5. Protect **proxy config dumps, heap/core dumps, keylogs, and raw access logs** from further secret exposure.
6. Recover from trusted immutable/deployed images, verify the old identity is no longer accepted under policy, and confirm legitimate service SLOs stabilize.

## 27. Sidecar and Request Path Testing Matrix

All active tests must run only on **lab, staging, or authorized assets**, with an **owner, time window, and canary/rollback**. Do not scan or attempt network bypasses outside authorized scope; do not extract real mTLS private keys/TLS keylogs to prove the mesh works.

| Test ID | Scenario | Expected outcome/evidence |
| --- | --- | --- |
| SM-01 | Orders Pod has sidecar injection | Effective Pod spec/containers/volumes match, proxy ready |
| SM-02 | New Pod with injection label enabled | Pod created with proxy; older Pods evaluated separately |
| SM-03 | Admission webhook/CNI setup failure in lab | Failure policy understood; no unintended unmeshed execution |
| SM-04 | Outbound HTTP from Orders → Payments | Local capture, outbound route, upstream endpoint correct |
| SM-05 | Inbound Payments from peer Orders | mTLS peer ID verified, inbound route reaches app correctly |
| SM-06 | App calls localhost | Capture/bypass behavior matches design and policy |
| SM-07 | App calls direct Pod IP | Does not bypass mandatory policy; DENY if against objective |
| SM-08 | Service DNS name | Records/TTL, route/cluster, and effective endpoints align |
| SM-09 | Headless service/direct endpoints | Traffic capture and identity mapping correct |
| SM-10 | Kubernetes EndpointSlice changes on scale | Proxy endpoint membership updates, no unintended stale routing |
| SM-11 | Empty upstream endpoint pool | Sidecar does not silently route to Dev/unknown destination |
| SM-12 | mTLS with valid Orders identity | TLS peer verification and authZ ALLOW within scope |
| SM-13 | mTLS cert wrong CA/trust domain | Inbound/outbound DENY, no automatic plaintext fallback |
| SM-14 | Expired mTLS cert | Handshake rejected, alerts fire, rotate/reload works |
| SM-15 | Permissive vs. Strict migration | Plaintext clients detected, cutoff/STRICT test clear |
| SM-16 | Unauthorized workload principal | Inbound authZ DENY; app receives no request per policy |
| SM-17 | Connected workload calls admin operation | L7/app authorization DENY at the proper layer |
| SM-18 | Tenant A user accesses Tenant B payment | App object-level authorization DENYs despite valid mTLS |
| SM-19 | Proxy routes by HTTP Host/path | Upstream cluster correct; unknown route safely rejected |
| SM-20 | Opaque TCP through proxy | Do not treat L7 method rules as enforced on ciphertext |
| SM-21 | HTTP/2/gRPC unary | HTTP/2 semantics, trailers, gRPC status, and timeouts correct |
| SM-22 | gRPC streaming/WebSocket | Safe connection lifecycle, drain, and reconnect |
| SM-23 | Retry POST with side effects | No duplicate transactions without idempotency contract |
| SM-24 | Proxy circuit breaker/pending queue | Local rejections distinguished from app 503s, capacity measured |
| SM-25 | Client-facing ingress gateway | Public auth/WAF/TLS and gateway→service policy correct |
| SM-26 | Direct origin/NodePort bypass | Network ingress DENYs when bypassing valid gateway |
| SM-27 | Egress gateway for external API | Outbound traverses gateway, TLS peer verified |
| SM-28 | Direct external IP path from Pod | DENY outside egress policy, including IPv6 if applicable |
| SM-29 | Sidecar exclusions | Only ports/IPs with approved exceptions bypass |
| SM-30 | HostNetwork/NodeLocal workloads | Protected by separate enforcement, not assumed Pod capture |
| SM-31 | IPv4 and IPv6 dual-stack | Endpoint discovery, capture, TLS, network policy aligned |
| SM-32 | Sidecar configuration update | xDS/config version readback, convergence as expected |
| SM-33 | Control-plane outage tabletop | Last-known config behavior/cert renewal gaps documented |
| SM-34 | SDS/certificate rotation | New handshakes use new cert, old identity rejected per policy |
| SM-35 | ServiceAccount rename | Peer identity and inbound allowlist updated in controlled fashion |
| SM-36 | App rollback/termination | Proxy drain and app shutdown preserve in-flight data per goals |
| SM-37 | Tracing/request ID | App/outbound/inbound/app logs correlated without leaking tokens |
| SM-38 | VPC flow vs. proxy access logs | Do not equate one TCP flow with one HTTP request |
| SM-39 | Proxy config dump/debug endpoint | Authorized admins only, secrets redacted |
| SM-40 | Proxy resource saturation | CPU/memory/FD/queue and app SLIs measured |
| SM-41 | Bounded retry on upstream error | No retry amplification exceeding policy |
| SM-42 | Wrong service port protocol | Sniffing/route mismatch detected, protocol declared explicitly |
| SM-43 | Mesh traffic across clusters/DR | Trust, routes, gateways, policies, and identities stay aligned |
| SM-44 | NetworkPolicy when proxy capture remaps ports | Expected traffic ALLOWED, bypass DENIED after verification |
| SM-45 | Suspected sidecar compromise tabletop | Peer identity revoked, evidence preserved, valid app restored |

### 27.1. Test record template

~~~text
TEST / CHANGE ID:
Environment / namespace / cluster / IP family:
Source app, Pod UID, ServiceAccount, proxy version:
Destination service, Pod UID, ServiceAccount, app port:
Time (UTC), request ID, protocol (HTTP/gRPC/TCP):
Expected capture: inbound/outbound, exclusions:
Expected route/cluster/endpoint:
Expected mTLS peer subject/trust and authorization:
App request and response expected:
Observed outbound and inbound proxy evidence:
Observed CNI/network/flow evidence:
Observed application/auth evidence:
Expected ALLOW/DENY vs actual:
Config revision, retries, timeout, cert expiry:
Quality gaps / owner / rollback:
~~~

### 27.2. Testing both right and wrong paths

An **Orders→Payments success** test does not prove **Dev→Payments** is blocked; **DENY for wrong principals** must be tested. A **successful mTLS handshake** test does not prove **user tenant authorization** is right. At least three layers are needed:

1. **Connectivity:** Packets/connections reach the right remote endpoint; no bypass.
2. **Identity/security:** mTLS peer identity, L4/L7 authZ, WAF/ingress/egress, network segmentation.
3. **Business:** Payment/user/tenant authorization, response semantics, and idempotency.

If evidence is missing for any layer, record **UNKNOWN/NOT VERIFIED**, rather than assuming the entire protection chain succeeded.

## 28. Common Misconceptions About Sidecars and Request Paths

| Misconception | Accurate understanding |
| --- | --- |
| "A sidecar is a server sitting between two Pods." | Usually a proxy running in the same Pod; adds processing points, not necessarily a separate physical network hop. |
| "Every Pod request automatically goes through the sidecar once injected." | Capture depends on CNI/iptables, port/IP exclusions, protocol, and network namespace. |
| "The control plane processes HTTP on every app call." | Data plane proxies handle traffic after receiving config; the control plane is not on the per-request path. |
| "A Pod with a sidecar definitely has mTLS enabled." | Could be PERMISSIVE, passthrough, out-of-mesh peer, or missing mTLS policy. |
| "mTLS is end-to-end encryption from app process to app process." | Many models terminate TLS at sidecars; local hops may be plaintext. |
| "An mTLS certificate from the right CA lets the client call every API." | Peer identity authorization and user/resource authorization are still required. |
| "Pod IP is a stable service identity." | Pod IPs change/get reused; workload identity is better suited for auth. |
| "Service DNS returning ClusterIP means the sidecar always sends to ClusterIP." | The mesh may select backend endpoints directly from discovery. |
| "Deleting a Pod immediately moves all connections to another backend." | Connection pools, streams, and draining may retain old endpoints temporarily. |
| "Readiness OK means every upstream is callable." | Proxy routes, endpoints, TLS, CNI, authorization, and dependencies also matter. |
| "503 is always returned by the backend application." | Sidecars/gateways can return 503 due to upstreams, circuits, or timeouts. |
| "One HTTP/2 connection means only one RPC." | HTTP/2 multiplexes many streams/requests over one connection. |
| "Mesh HTTP retries always make the system more reliable." | Wrong retries can duplicate side effects and amplify load. |
| "5% canary traffic means 5% of users." | May be a ratio of requests/streams, not equivalent to users. |
| "L4 mTLS can inspect HTTP paths inside TLS ciphertext." | L7 rules require the proxy to see/parse HTTP; opaque TCP lacks that visibility. |
| "A successful `curl` from a Pod proves there is no mesh bypass." | It may succeed via a direct path; verify proxy logs and policies. |
| "A sidecar protects `hostNetwork` traffic the same way as normal Pods." | Host networking has different capture/segmentation and needs separate enforcement. |
| "DNS policy is also identity authentication." | DNS returns addresses; peer identity still requires TLS/certs/app auth. |
| "Having an egress gateway means Pods cannot call the Internet directly." | CNI/firewall/route DENY and bypass testing are required. |
| "NetworkPolicy YAML is guaranteed to be enforced." | CNI must support it; selectors and post-capture ports must be checked carefully. |
| "Sidecar proxies cannot read HTTP because wire traffic uses mTLS." | Proxies are usually the TLS endpoints and inspect HTTP for routing. |
| "Proxy log ALLOW proves the user has business permissions." | Mesh workload authorization differs from tenant/order authorization. |
| "`X-Forwarded-For` is the authenticated real client IP." | Headers can be spoofed by clients; trusted ingress must normalize them. |
| "One TCP flow log equals one request." | Keep-alive/HTTP2/gRPC multiplexing puts many requests on one flow. |
| "Changing control-plane config means all proxies have updated." | Verify xDS ACKs, effective config, and convergence. |
| "Exposing the proxy admin endpoint makes debugging convenient." | Can leak config/secrets and control access; must be restricted. |
| "When the control plane fails, data always stops or always keeps running." | Depends on last-known config, cert expiry, proxy restarts, and implementation. |
| "Ambient mode is just a sidecar without a visible container." | Data paths and L4/L7 enforcement points differ; waypoints typically need verification. |
| "Switching STRICT to PERMISSIVE to fix 503s is harmless." | Can open plaintext/unauthorized paths; requires approval and limits. |
| "Proxy-to-proxy mTLS fully protects against a compromised app process." | A compromised app can call APIs using its own workload identity; least privilege/monitoring are needed. |

## 29. Self-Check Questions and Architecture Exercise

1. **What is a sidecar proxy?** A proxy handling traffic alongside a workload, typically inside the Pod, belonging to the mesh data plane.
2. **How does the control plane differ from the data plane?** The control plane distributes discovery/policy/cert configs; data plane proxies handle live traffic.
3. **Why does an app not need to change URLs to use a sidecar?** Transparent interception redirects traffic to the proxy via CNI/netfilter or an equivalent mechanism.
4. **What do REDIRECT and TPROXY have in common?** Both are traffic redirection techniques into a proxy; they differ in preserving original destination and routing/socket semantics.
5. **Can traffic still bypass a sidecar when one is present?** Yes, due to exclusions, protocols, host networking, or inactive capture.
6. **What does an outbound listener do?** Receives traffic from the app, determines route/cluster/endpoints, and typically initiates upstream connections.
7. **What does an inbound listener do?** Receives traffic arriving at the Pod, checks peer mTLS/policies, and forwards to the app.
8. **Once DNS returns a ClusterIP, is the route fully decided?** No; mesh/kube-proxy/CNI may still select the actual endpoint.
9. **When a Pod endpoint changes, do old connections terminate immediately?** Not necessarily, due to connection pooling and draining.
10. **Which segments does sidecar-to-sidecar mTLS encrypt?** Usually between the two proxies; local app↔proxy hops may be plaintext.
11. **Why does peer identity differ from TCP source IP?** Source IP can change across NAT/proxies; mTLS identity is based on verified credentials.
12. **What is a SPIFFE ID useful for?** Identifying workloads for peer authentication/authorization within a trust domain.
13. **How do LDS/RDS/CDS/EDS/SDS differ?** Listeners, routes, clusters, endpoints, and TLS secrets.
14. **Why is effective proxy config needed?** Declared CRDs/control-plane policies do not prove the proxy received and applied them.
15. **Why can a sidecar return 503 even when the backend app is healthy?** Empty pools, connect errors, circuit breaking, timeouts, or stale configs.
16. **How does HTTP/2 multiplexing affect load balancing?** Many RPCs share one TCP connection, so balancing solely by connection count is flawed.
17. **Why not retry every payment POST?** The backend may have committed while the response was lost, so retries create duplicate transactions.
18. **How does Permissive mTLS differ from Strict?** Permissive may accept plaintext during migration; Strict requires mTLS per policy.
19. **If a workload knows the peer is Orders, can it skip user authorization?** No; object/tenant/function permissions are still needed.
20. **Do ingress gateways and sidecars perform the same role on every hop?** No; gateways sit at boundaries while sidecars sit at workloads, and TLS/policies vary per hop.
21. **If the egress gateway shows no traffic, does that mean no outbound traffic exists?** No; there could be direct bypass/NAT, capture issues, or misrouting.
22. **Can NetworkPolicy prevent Pods from bypassing the mesh?** It can be an important layer if the CNI enforces it properly, though architecture and exceptions must be checked.
23. **Does a client-supplied Trace ID authenticate the source?** No; ingress must normalize it and logs should bind verified identities.
24. **Why do flow logs not reveal HTTP methods?** L3/L4 metadata cannot inspect L7 payloads inside TLS.
25. **When node-level ambient data plane replaces sidecars, what must be done?** Redraw hops/identity/L7 waypoints and verify actual policies/telemetry/capture.
26. **When an mTLS cert rotates, are old sessions terminated immediately?** Not by default; connection caches and session lifetimes must be managed.
27. **When a client fails after a rollback, what evidence should be checked?** App/sidecar logs, effective route/endpoint/cert, CNI/NetworkPolicy, and UTC change timeline.
28. **What is the goal of ALLOW/DENY regression testing?** Legitimate services continue working while unauthorized paths and bypasses remain denied.

### End-of-chapter exercise

An organization runs Kubernetes with three namespaces—**dev, staging, prod**—deploying **orders → payments → inventory** over HTTP/gRPC. There is a cloud L4 load balancer, public API ingress, an external fraud API, TCP Kafka, mTLS service mesh sidecars, an egress gateway, and NetworkPolicy. Payments is testing a 10% canary; after rollout, 503 and gRPC UNAVAILABLE rates rise. Meanwhile, the security team observes several Pods making direct egress connections to public IPs without traversing the gateway.

Design documentation covering:

1. **Request path diagram** from mobile client → CDN/WAF → ingress gateway → Orders sidecar/app → Payments sidecar/app → Inventory, annotating TLS termination.
2. **Inbound/outbound capture points** per Pod/CNI; distinguishing loopback, Pod IP, Service VIP, UDP, and hostNetwork.
3. **Identity/trust table:** CA/trust domain, ServiceAccount/SPIFFE ID, source principals, and policies per RPC.
4. **Topology and routing:** Gateway, clusters/endpoints, VirtualService/HTTPRoute pseudocode, 10% canary, and timeout/retry limits.
5. **Connection reuse model:** HTTP/2, gRPC streaming, graceful draining, connection pools, and endpoint update lag.
6. **Network segmentation:** Allow only genuinely needed flows, blocking direct origin, Dev→Prod, and unknown egress.
7. **Threat model:** Sidecar bypass, route/header confusion, mTLS key compromise, external TLS origination, SSRF/metadata.
8. **503 triage:** Collecting proxy routes/clusters/response flags, EndpointSlice/readiness, inbound authZ, app DB status, and xDS/SDS.
9. **Telemetry/SLI:** Normalized request IDs, p95/p99, app vs. proxy responses, retry attempts, and flow logs.
10. **Matrix of at least 12 tests:** Authorized ALLOW, wrong principal DENY, unknown route DENY, direct egress DENY, mTLS CA mismatch, DR/IPv6, stream drain, and safe rollback.

**Grading criteria:** The design must clearly show **each request's path at both network and application layers**, who decides routing, **where peer identity is verified**, which hops see plaintext, why policies cannot be bypassed, and how to prove the system serves validly after failover.

## 30. Checklist for Verifying Sidecars and Request Paths in a Service Mesh

- [ ] Have **workloads, ServiceAccounts, Pod UIDs, namespaces, clusters, and owners** been identified?
- [ ] Is there an **app → outbound proxy → network → inbound proxy → app** diagram, including gateways if any?
- [ ] Have **control plane vs. data plane** and policy/config distribution points been verified?
- [ ] Do all Pods intended for mesh management actually have **sidecar injection and ready proxies**?
- [ ] Were existing Pods rolled out/recreated as planned after enabling injection policies?
- [ ] Have capture modes (**REDIRECT/TPROXY/eBPF/CNI**) and excluded ports/CIDRs been reviewed?
- [ ] Have **loopback, direct Pod IP, Service VIP, hostNetwork, and init/ephemeral Pods** been tested within scope?
- [ ] Are **HTTP/1.1, HTTP/2, gRPC, raw TCP, and UDP/QUIC** supported as required?
- [ ] Have **DNS resolution, caching, EndpointSlices, service registries, and effective clusters** been checked?
- [ ] Do route matches (**Host/:authority, path, method**) avoid sending unknown traffic to wrong backends?
- [ ] Are endpoint selection, locality, canary, connection pooling, and readiness aligned with goals?
- [ ] Is it clear whether the proxy operates per **full connection or HTTP request/stream**, avoiding equating a TCP flow with one request?
- [ ] Are **bounded retries, per-route timeouts, circuit breaking, and backpressure** configured?
- [ ] Are **payments/POSTs with side effects** excluded from retries unless idempotency is proven?
- [ ] Are **mTLS identities and expected peer principals** verified against the proper trust domain?
- [ ] Are **PERMISSIVE/STRICT**, plaintext traffic, and time-bounded migration exceptions distinguished?
- [ ] Do **SDS/certificates/private keys** have owners, TTLs, refresh/reload, and revocation plans?
- [ ] Is it clear exactly **where TLS terminates/originates** and whether local hops carry plaintext?
- [ ] Does mesh L4/L7 authZ permit only **exact source workloads and operations** with safe defaults?
- [ ] Do Payments/apps still verify **end-user, tenant, and object/resource permissions**?
- [ ] Are ingress gateway auth/WAF/TLS enforced and **direct origin/NodePort bypasses** blocked?
- [ ] Is the egress gateway mandatory or backed by **network DENY on direct egress** outside allowlists?
- [ ] Have **NetworkPolicy/CNI, cloud SG/firewalls, and service mesh authZ** been reconciled along the data path?
- [ ] Do **IPv4/IPv6, multi-cluster, trust domains, and DR regions** share the intended policies?
- [ ] Are HTTP headers like **XFF, user principals, and trace IDs** trusted only from valid ingress/proxies?
- [ ] Is effective config—**listeners, routes, clusters, endpoints, TLS/policies**—read back after changes?
- [ ] Are **xDS ACK/NACK/config staleness, certificate expiry, and control-plane availability** monitored?
- [ ] Do **app/proxy/network logs** carry request correlation and accurate source/peer identities?
- [ ] Are logs/traces **free of credentials, cookies, PII, or TLS keylogs** outside controlled scope?
- [ ] Are sidecar admin/debug endpoints protected by **RBAC/network access controls**?
- [ ] Is capacity sized for **app + sidecar CPU/RAM/FD/TLS/telemetry** and N+1 requirements?
- [ ] Is there a **readiness/drain/rollout plan** for gRPC streams/WebSockets/long-lived TCP?
- [ ] Have **ALLOW authorized + DENY unauthorized/bypass** tests run across key ingress/egress paths?
- [ ] On failure, is there a **DNS → capture → proxy route → network/mTLS → inbound policy → app** runbook?
- [ ] Are **change owner, approval, canary, safe rollback, and post-change readback** in place?

**Conclusion:** **Sidecar proxies** place routing, TLS/mTLS, policy, and telemetry into a **data plane close to workloads**, causing inter-service requests to typically follow **source app → outbound proxy → network → inbound proxy → destination app**. Yet real architecture still depends on **traffic interception, DNS/CNI, service discovery, proxy configuration, endpoint health, connection reuse, gateways, and bypass paths**. mTLS authenticates workloads on **configured hops**, without replacing application authorization or network segmentation. When designing and troubleshooting, verify that **the sidecar actually sees the request, the proxy selects the right destination, the TLS peer is verified, the application returns the right outcome, and unauthorized paths remain DENIED**.
