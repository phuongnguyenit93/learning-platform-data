# What Problem Does a Service Mesh Solve?

An e-commerce system initially consists of a single application. When split into multiple services such as `web`, `orders`, `payments`, `inventory`, and `notifications`, each user request can generate multiple internal connections. The development team faces several questions: which service is allowed to call which service, does every connection need to be encrypted, how is identity verified between services, how are timeouts and retries handled when a backend is slow, and which services did a failed request traverse?

If each team independently implements TLS, client libraries, retries, metrics, tracing, and access policies, each service may behave differently. Some connections use HTTPS while others use HTTP; some places retry indefinitely while others have no timeout; some APIs trust IP addresses or hostnames instead of workload identity. A **service mesh** emerged to move part of these inter-service communication capabilities into a **shared infrastructure layer** controlled by policy.

**A service mesh solves the problem of traffic governance and service-to-service communication security at the scale of many workloads**, by separating the **data plane** that handles connections from the **control plane** that distributes configuration, identity, and policies. A service mesh is often associated with **mTLS**, but **mTLS is only one part**: routing, timeouts, retries, load balancing, telemetry, and authorization also play important roles.

This lesson belongs to the **Service mesh and mTLS** chapter of the **SECURITY_NETWORK_SECURITY** module. The knowledge connects with network segmentation, firewalls, VPNs, IDS/IPS, connection controls, TLS/PKI, Kubernetes NetworkPolicy, and cloud networking. The content focuses on **problems, mechanisms, scope, trade-offs, and verification methods**, without assuming every system needs to install a mesh.

> **Key takeaway:** a service mesh helps **standardize and observe communication between services**; it **does not automatically fix business logic vulnerabilities, does not automatically grant correct user permissions, does not protect every network path, and does not guarantee application availability**.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Identify the problems in microservices architectures that make a service mesh useful.
2. Distinguish between a **service mesh**, **API gateway**, **reverse proxy**, **Kubernetes Service/Ingress**, **NetworkPolicy**, and **service discovery**.
3. Explain the roles of the **data plane**, **control plane**, proxies, and the **sidecar** or **ambient/node-level** model.
4. Describe how **workload identity, PKI, and mTLS** work together to authenticate and encrypt traffic between workloads.
5. Understand **traffic management** features such as canary routing, load balancing, timeouts, retries, circuit breaking/outlier detection, and their limits.
6. Distinguish **service-to-service authorization** from **user-to-resource authorization**.
7. Understand how to use logs, metrics, traces, and topology to diagnose inter-service traffic.
8. Evaluate trade-offs in performance, operations, control-plane security, certificates, compatibility, and migration.
9. Design a small experiment with **positive/negative tests**, observable real behavior, and safe recovery when changing policies.

## 2. What Problems Does a System Face Without a Service Mesh?

Suppose an order placement request follows this path:

~~~mermaid
flowchart LR
    U["User / browser"] --> G["Ingress / API gateway"]
    G --> O["Orders service"]
    O --> P["Payment service"]
    O --> I["Inventory service"]
    O --> N["Notification service"]
    P --> DB[("Payment database")]
    I --> ST[("Inventory database")]
~~~

When there are only a few services, configuration can be managed using client libraries and a few reverse proxies. However, as the number of services and development teams grows, the number of **call relationships** grows rapidly and inconsistent configurations easily arise.

| Problem | Real-world symptoms | Possible consequences |
|---|---|---|
| **Not knowing exactly who calls whom** | Only IPs/Pods are visible, lacking clear identity | Difficult to restrict east–west paths and investigate lateral movement |
| **Uneven TLS/mTLS deployment** | Service A enables TLS, service B uses plaintext | Inconsistent data boundaries and authentication |
| **Decentralized certificate management** | Each team issues, stores, and rotates certificates independently | Expired certs, leaked keys, outages during rotation |
| **Different timeouts/retries** | One service times out in 2 seconds, another waits indefinitely | High latency, retry storms, and cascading failures |
| **Hard-to-control canary deployments** | Shifting 5% of traffic requires modifying application code | Hard to roll back, differences across client versions |
| **Lack of unified telemetry** | Request logs break across services | Slow detection of the failing hop |
| **Overly permissive network** | Any Pod can call sensitive services | Larger blast radius if a workload is compromised |
| **Difficult infrastructure changes** | Changing backend endpoints requires updating clients | Tight coupling between application code and topology |

A service mesh focuses on **the repetitive features of inter-service communication paths**. This allows the platform team to provide a unified control layer so product teams do not have to rewrite the same networking logic.

### 2.1. Not every application encounters all of the above problems

A monolith or a system with only a few services can use **standard TLS libraries + an API gateway + NetworkPolicy + observability** without needing a mesh. Adding a service mesh introduces a new complex system; it only makes sense when the specific problems are large enough to justify its cost.

**The first question is not "Choose Istio or Linkerd?" but rather "Which problem can no longer be controlled with our existing tools?"**

## 3. What Is a Service Mesh, and What Is It Not?

A service mesh is an infrastructure layer that supports managing **communication between services/workloads**. An architecture typically includes:

- **Data plane:** proxies or networking components that enforce routing, mTLS, policies, and collect telemetry on traffic.
- **Control plane:** provides configuration, service discovery/endpoint information, certificates/trust, and policies to the data plane under controlled permissions.
- **Identity plane / CA integration:** issues and manages workload identities/certificates, sometimes integrated into the control plane or a separate service.
- **Policy & observability integration:** tools to define communication permissions and record flows/metrics/traces.

Implementations may use **per-Pod sidecar** proxies, **node-level proxies**, an **ambient data plane**, or other variants. Therefore, do not define a service mesh as "every Pod must necessarily have an Envoy sidecar."

### 3.1. Service mesh and commonly confused technologies

| Technology | Primary question answered | Typical scope | Does not automatically replace |
|---|---|---|---|
| **Service mesh** | Under what identity, route, and policy does Workload A communicate with Workload B? | East–west / sometimes via mesh gateways | App AuthZ, network firewalls, and business logic |
| **API gateway** | Which APIs can a client/API consumer call, and how are rate limits/auth applied? | North–south / API edge | Mesh identity/mTLS across every service-to-service hop |
| **Ingress Controller / Gateway API** | Which backend does an HTTP(S) hostname/path/header route to? | Ingress L7 | Full internal mTLS/telemetry unless integrated |
| **Kubernetes Service** | How does a service name map to a set of Pod endpoints? | Discovery / L4 load distribution | Peer authentication and app authorization |
| **NetworkPolicy** | Which Pod can open L3/L4 connections to which Pod/IP/port? | Pod network policy enforced by the CNI | TLS identity, HTTP method/path, retries/tracing |
| **Cloud security group / firewall** | Which source/destination zones are allowed at the network layer? | VPC/VNet, VM, network interface | Workload identity and L7 policy |
| **VPN/IPsec** | How is the network path between two endpoints/sites protected? | Tunnel/site/user | Permissions between individual internal services |
| **In-app TLS library** | How does an application encrypt/authenticate a peer? | A specific connection/session | Fleet-wide configuration/discovery/telemetry unless custom-built |

These layers **complement** each other. An HTTP request from the Internet may pass through a CDN/WAF, an ingress gateway, mesh workload proxies, CNI NetworkPolicy, and the application checking JWT/tenant claims. No single layer carries the entire responsibility alone.

### 3.2. North–south and east–west

- **North–south:** traffic entering the system from outside or leaving the system, e.g., browser → ingress gateway.
- **East–west:** traffic between workloads inside the system, e.g., orders → inventory.

This is a **directional model**, not an absolute permission classification. A service mesh can support ingress/egress gateways, but **its primary focus is usually standardizing east–west communication**.

## 4. Data Plane and Control Plane Architecture

~~~mermaid
flowchart TB
    subgraph CP["Control plane / trust & policy"]
      DISC["Discovery / endpoints / routing rules"]
      PKI["Workload identity & certificate issuance"]
      AUTH["Security / authorization policy"]
    end
    subgraph DP["Data plane"]
      A["Orders application"]
      PA["Proxy / L4 tunnel for Orders"]
      PB["Proxy / L4 tunnel for Inventory"]
      B["Inventory application"]
    end
    A --> PA
    PA -->|"mTLS + traffic management"| PB
    PB --> B
    DISC -.->|"Distribute config"| PA
    DISC -.->|"Distribute config"| PB
    PKI -.->|"Identity / trust material"| PA
    PKI -.->|"Identity / trust material"| PB
    AUTH -.->|"Effective rules"| PA
    AUTH -.->|"Effective rules"| PB
    PA -.-> TELE["Metrics / traces / access logs"]
    PB -.-> TELE
~~~

**Important distinctions:**

- **The data plane processes actual requests.** Software in the data plane can terminate/originate TLS, select upstreams, enforce certain policies, and record metrics.
- **The control plane distributes desired configuration.** It does not necessarily receive every packet or every HTTP request.
- **Certificates and policies** must have a lifecycle for issuance, identity verification, rotation, and revocation; the control plane **is also a security-critical asset**.

In traditional proxy architectures, the data plane often uses dedicated proxies like Envoy, though proxy names and distribution mechanisms vary by mesh. Do not treat this generic diagram as the sole description of Istio, Linkerd, or Consul.

### 4.1. Example of changing configuration without modifying business code

Suppose the payment API has 3 replicas, and the operations team wants:

1. Only the orders service is allowed to call the payment API.
2. The orders client must use mTLS to talk to payment.
3. The maximum timeout for a call is an approved threshold.
4. Canaries receive a fraction of traffic within SLO limits.
5. Telemetry shows which upstream causes 503s or high latency.

A service mesh that supports the corresponding features can enforce **some or many of these** through data plane policies. **The application remains responsible** for checking user, tenant, order state, and financial logic.

## 5. Sidecar Proxy and Non-Sidecar Models

### 5.1. Sidecar model

In a common model on Kubernetes, each Pod participating in the mesh contains an **application container** and a **proxy sidecar**. Appropriate traffic is routed through the proxy using an appropriate redirect/datapath mechanism.

~~~mermaid
flowchart LR
    subgraph PODA["Orders Pod"]
      APPA["orders app"]
      PROXYA["sidecar proxy"]
      APPA --> PROXYA
    end
    subgraph PODB["Payments Pod"]
      PROXYB["sidecar proxy"]
      APPB["payments app"]
      PROXYB --> APPB
    end
    PROXYA -->|"mTLS over network"| PROXYB
~~~

**Benefits:** the proxy is close to the application and can enforce supported L4/L7 features; the app usually does not need to implement the corresponding mesh mechanisms itself.

**Trade-offs:** adds a container/process, CPU/RAM resources, sidecar bootstrap/upgrades, port capture, probe exceptions, and proxy/datapath failure modes. When the app connects via localhost/sidecar, traffic **between the app and proxy within the same Pod is usually not mTLS-encrypted** in the same way as "wire mTLS" between proxies; the Pod/node threat boundary must be defined.

### 5.2. Ambient or node-level dataplane

Some architectures split functions:

- **L4 secure tunnel/node proxy:** handles connection/identity protection and basic telemetry.
- **Optional L7 proxy/waypoint:** handles HTTP-level routing and authorization when needed.
- **Control plane:** manages identity, certificates, and policy distribution.

In an **Istio ambient** deployment, a conceptual example is `ztunnel` for L4 and a `waypoint proxy` for L7 when configured and enrollment/coverage conditions are met. **Do not assume ambient already provides all L7 features without a waypoint**, or that sidecar and ambient have identical policy behavior.

### 5.3. Comparison by requirements

| Criterion | Sidecar proxy | Ambient/node-level or shared proxy |
|---|---|---|
| Data plane placement | Typically per Pod | Node-level and/or shared L7 proxy |
| Per-Pod cost | Proxy per Pod incurs dedicated overhead | May reduce some per-Pod costs but creates shared components |
| L7 routing/authorization | Can run directly in the sidecar if supported | May require a separate waypoint/L7 component |
| Fault isolation | A sidecar issue stays close to that Pod | A shared component may have a larger blast radius |
| Onboarding/upgrades | Usually involves Pod injection/restarts | May touch app Pods less but requires datapath/waypoint handling |
| Security | Depends on mTLS enrollment, bypass controls, identity | Depends on L4 tunnels, route capture, and policy coverage |

**Do not choose an architecture just because of buzzwords like "sidecarless" or "automatic mTLS."** Verify real connectivity, observability, policy coverage, performance, HA, and the rollback path.

## 6. First Problem: Encryption and Authentication Between Workloads

### 6.1. Why is HTTPS at ingress not enough?

~~~text
Browser --HTTPS--> Ingress gateway --HTTP?--> Orders --HTTP?--> Payment

The browser ↔ gateway certificate only protects the first hop.
Downstream hops need a separate policy:
  - TLS/mTLS between service peers?
  - Is workload identity verified?
  - Which party is authorized to call the service?
~~~

If TLS terminates at ingress and backends use HTTP, plaintext can travel over the internal network. A private network reduces exposure, but **does not replace identity authentication and encryption** when the threat model requires them.

### 6.2. How does mTLS differ from one-way TLS?

In standard server-authenticated TLS, the client verifies **the server's certificate/identity**. With **mutual TLS (mTLS)**, each side also proves its identity via configured credentials/certificates. In a service mesh, proxies or workload endpoints use mTLS to verify **workload peers**.

~~~mermaid
sequenceDiagram
    participant O as Orders proxy
    participant P as Payments proxy
    participant I as Mesh identity / CA
    O->>I: Obtain certificate/trust material for orders
    P->>I: Obtain certificate/trust material for payments
    O->>P: TLS handshake + workload identity
    P-->>O: Verify and prove peer identity
    Note over O,P: Mutual authentication and traffic key establishment
    O->>P: Request protected by mTLS
    P-->>O: Response protected by mTLS
~~~

Simplified diagram: the certificate issuance cycle may use tokens/identity attestation and separate distribution protocols. In modern TLS, **(EC)DHE performs session key agreement**, **certificates/signatures authenticate peers**, and **symmetric AEAD protects records**. Do not interpret mTLS as encrypting the entire payload twice independently.

### 6.3. Workload identity: more than just Pod IP

A workload identity can be bound to a Kubernetes ServiceAccount, namespace, or mesh attestation mechanism. A common identifier URI format in the SPIFFE ecosystem is:

~~~text
spiffe://cluster.local/ns/orders/sa/orders-api
spiffe://cluster.local/ns/payments/sa/payments-api
~~~

This is an **identity convention example**, not a default value for every cluster. Here `cluster.local` illustrates a trust domain; in practice another trust domain may be used. A SPIFFE ID is typically represented in the **URI SAN** of an SVID certificate; **SPIRE** is a system that can issue workload identities/credentials following the SPIFFE model, though **not every mesh requires SPIRE**.

**Why is identity more useful than raw IPs?**

- Pod IPs can change on reschedule and an IP can be reused.
- A Service may have multiple replicas.
- Policies based on workload/service account align more closely with **who is communicating** than a dynamic address.
- Identity-based logs are more useful when investigating incidents across namespaces/nodes.

However, **an administrator-assigned ServiceAccount or label is not immune to spoofing**: if an attacker has permission to create a Pod using a privileged ServiceAccount or steal its credentials, mesh identity can be abused. RBAC, admission, node security, and issuer attestation remain essential.

### 6.4. Certificate lifecycle is an operational responsibility

A mesh can help automatically issue and rotate workload certificates as configured, but you must verify:

1. **The issuer/CA** is protected by governance policies, and signing keys are appropriately secured.
2. Certificates are **short-lived or short enough** for the threat model and have a reliable rotation mechanism.
3. **Trust bundles/roots** are distributed, replaced, and handled properly across CA rotation phases.
4. Revoked or deleted workloads cannot continue using credentials beyond permitted time/policy limits.
5. **Clock skew, CA outages, and control-plane disconnects** have predictable and monitored behavior.
6. Recovery procedures exist **if the mesh CA/private key or workload credentials are compromised**.

Never say "the mesh auto-rotates certificates so a certificate outage is impossible." Impact depends on secret caching, TTL, SVID issuer, proxy reload, and HA.

## 7. Second Problem: Defining Who Can Call Whom

mTLS **authenticates the peer**, but **authentication does not automatically permit every action**. A mesh needs **authorization policies** to decide which workload identity may call a service, and on which port/method/path when the engine supports it.

### 7.1. Three layers to keep separate

| Layer | Question | Example |
|---|---|---|
| **NetworkPolicy / firewall** | Which Pod/network can open TCP connections to a destination? | Web → Orders:8080, not to the database |
| **Mesh peer identity / AuthZ** | Which service with an authenticated identity may call Orders? | `orders-api` only accepts the `web` principal |
| **Application authorization** | May this user/tenant read/modify this order? | User A cannot view User B's order |

A service may be permitted by the mesh to connect while the application still returns `403` because the user lacks permissions. Conversely, a request with a valid JWT will not automatically pass the mesh if the source workload is not in the allowlist.

### 7.2. Illustrating trust boundary separation

~~~mermaid
flowchart LR
    C["Frontend app"] --> NP["L3/L4 CNI NetworkPolicy"]
    NP --> M["Mesh mTLS + service AuthZ"]
    M --> API["Orders API AuthN/AuthZ"]
    API --> DB[("Orders DB permissions")]
    USER["User JWT / session"] -.-> API
    WORK["Workload identity"] -.-> M
~~~

A secure system typically requires **network reachability, service identity, user identity, and data authorization**. Do not use `source.namespace == "orders"` as proof that a user is authorized to read all orders.

### 7.3. L7 authorization is not present in every dataplane

If a proxy only supports **L4** for a flow, it can enforce identity/port controls but cannot inspect HTTP methods/paths. Allowing only `GET /health` while blocking `POST /admin` requires an engine/hop capable of **L7 parsing** and appropriate policies.

In an ambient mesh, a flow traversing only an L4 secure tunnel **does not automatically receive L7 policy enforcement**. In a sidecar mesh, non-HTTP traffic or traffic not properly intercepted may also bypass intended L7 controls.

**The backend application still needs authorization** even when the mesh has L7 policies; avoid relying solely on the proxy or client-supplied headers.

## 8. Third Problem: Traffic Control and Safe Deployment

A service mesh can help apply consistent traffic policies without requiring each service to rewrite connection logic.

| Feature | Goal | Limits / risks |
|---|---|---|
| **Service discovery** | Locate backend instances by name/service | Does not verify peer without identity/TLS |
| **Load balancing** | Select healthy/suitable instances | Requires real readiness/health; request costs vary |
| **Timeouts** | Avoid waiting indefinitely for backends | Misconfigured timeouts can cut valid requests |
| **Retries** | Recover from transient errors | Can duplicate operations and cause retry storms |
| **Circuit breaking** | Limit resources/connections when backend is overloaded | Misconfigured thresholds can increase rejections under normal traffic |
| **Outlier detection** | Temporarily eject failing instances based on signals | Can mis-eject healthy nodes and overload others |
| **Canary/weighted routing** | Shift a portion of traffic to a new version | Weights do not always equal user ratio; check statistical sample |
| **Traffic mirroring** | Send a copy of requests for observation/testing | Can duplicate side effects or sensitive data without controls |
| **Fault injection** | Rehearse timeouts/errors in lab | Must restrict source, duration, and approval to avoid production impact |

### 8.1. Canary example without modifying the application

~~~text
Orders calls payment.internal:
  Stable route -> payment-v1
  Canary subset -> payment-v2

Target (illustrative):
  payment-v1: 95% weight
  payment-v2:  5% weight

Note:
  actual 5% traffic ratio may depend on load, retries,
  connection reuse, sticky policy, and request count.
~~~

Backend Pods, version labels, and route configurations must align with service discovery. When a canary backend uses a different database schema, **switching routes does not roll back the data schema**. Backward compatibility, monitoring, and application-level rollback strategies are required.

### 8.2. Retries do not replace application idempotency design

Suppose `POST /payments/charge` executed the transaction, but the response was lost in transit. A proxy automatically retrying the request can create a second transaction if the application lacks idempotency. Therefore:

- Retries should primarily apply to **idempotent/retry-safe** behaviors and clearly classified errors.
- Operations with side effects—payments, transfers, notifications, or writes—need **idempotency keys** and proper deduplication.
- Use **retry budgets, timeout budgets, and concurrency limits**, understanding resource bounds and attempt counts.
- Do not stack too many retry layers (client library + mesh + API gateway) without controlling total call attempts.

### 8.3. Timeout budgets across multi-hop requests

Suppose users have a 1-second SLO for `gateway → orders → inventory`. If each hop is allowed a 5-second timeout and three retries, total latency can exceed the SLO even though each service is "within config."

Good design typically starts from the **overall request deadline**, then allocates time budgets across hops and retries. A mesh can enforce some deadlines/timeouts, but the application must still handle cancellation, transaction state, and partial failures.

## 9. Fourth Problem: Observing a Request's Path

A `checkout` request may invoke several different services. If you only collect CPU/memory and ingress HTTP status, you will not know which hop caused slowness or timeouts.

A service mesh can provide consistent telemetry:

- **Metrics:** request rate, error rate, latency distribution, connection/handshake failures, policy denials, retries.
- **Access logs:** source/destination, route, response code, upstream instance, or configured workload identity.
- **Distributed traces:** tracking request spans across services when application/trace context supports it.
- **Topology/service graph:** displaying communicating services and flow changes over time.

### 9.1. Three commonly used signals

| Signal | Question | Limitation |
|---|---|---|
| **Request rate** | At which service is traffic increasing/decreasing? | Does not explain why on its own |
| **Error rate** | What is the 5xx/timeout/TLS failure rate? | Status codes can differ between proxy and app |
| **Duration/latency** | Which hop increases p95/p99? | Needs per-path measurement and sample size checks |

A good trace might show:

~~~text
Trace checkout-abc (illustrative, not real data)
  gateway            320 ms
    orders           290 ms
      inventory       40 ms
      payments       230 ms
        card-provider 200 ms
~~~

**Limitation:** proxies can generate spans at some hops, but distributed tracing usually requires the application to **propagate trace context** to link spans across requests/services. The mesh does not inherently know business meanings like `orderId` or recover unpropagated context.

### 9.2. Telemetry is data that must be protected

Traces/logs may contain service names, namespaces, IPs, headers, user identifiers, and URIs. Avoid logging:

- Authorization bearer tokens, cookies, API keys, client private keys.
- Request/response bodies containing payment information or personal data.
- Secrets or certificate private material from the proxy/control plane.

Design sampling, retention, viewer access controls, masking, and encryption. An observable mesh **does not mean you should log every payload**.

## 10. Fifth Problem: Enforcing Consistent Policies Across Multiple Teams

The platform team can provide policy templates for mTLS, trusted principals, timeouts, route ownership, and logging rather than having each team build custom security libraries.

### 10.1. Example target policy

~~~text
Namespace payments:
  - Workloads must communicate over mTLS where the mesh supports that path.
  - Only the Orders workload identity may call the Payment API.
  - No access to the payments admin API from the public namespace.
  - Metrics and audit logs exist for policy denials.
  - When a certificate expires or the control plane fails:
      behavior must be tested, with no automatic plaintext fallback.
~~~

A mesh policy can be centralized, but applying it too broadly without understanding exceptions can **break legitimate traffic**. For example, a workload not yet enrolled in the mesh or an out-of-mesh probe may fail mTLS under a `STRICT` policy.

### 10.2. Policy-as-code with clear ownership

There must be:

1. **A GitOps/IaC repo** managing policies per owner/namespace with code review.
2. **RBAC** permissions restricting who can create/modify mesh-wide authorization or trust rules.
3. **Admission/validation** to detect empty selectors, allow-all rules, wrong service accounts, and gateway exceptions.
4. **Canaries and positive/negative tests** from real sources to verify effective policy.
5. **Drift detection** between actual state and approved configuration.
6. Auditing for control plane changes, certificates, and access permissions.

Do not treat the Kubernetes API accepting a YAML manifest as proof that the policy has been enforced by the data plane.

## 11. Security Boundaries a Service Mesh Does Not Solve Alone

| Boundary | What can the mesh help with? | What must still be done outside the mesh? |
|---|---|---|
| Pod ↔ Pod on mesh-managed paths | mTLS and workload identity-based policies | Kubernetes NetworkPolicy/CNI, host security, admission |
| Service ↔ external database outside mesh | Can apply TLS/egress policies as supported | DB TLS/roles, credentials, firewalls/private endpoints |
| User ↔ API | Some mesh gateways provide L7 policies | User login, JWT/session, MFA, object/tenant AuthZ |
| Application ↔ localhost/sidecar | Proxy manages the path after capture | Container/Pod isolation, process security, secrets |
| HostNetwork/kernel/node | Only per specific datapath capabilities | Host firewalls, kubelet/CRI protection, OS patches |
| Mesh CA/control plane | Issues identities and configuration | CA key protection, IAM/RBAC, audit/HA/backup |
| Cloud VPC/subnets | Can add identity inside the network | SG/NSG, private endpoints, DNS, VPN, routing |
| HTTP business logic | Can restrict methods/paths when supported | Input validation, AuthZ, idempotency, rate/fraud logic |

### 11.1. Do not treat proxy-to-proxy mTLS as absolute end-to-end encryption

With the sidecar model, the application typically sends plaintext to the local proxy; the proxy sends mTLS over the network; the destination proxy decrypts and forwards data to the destination application. **mTLS protects the segment between TLS endpoints**, and does not automatically encrypt data in application memory, logs, volumes, or the app ↔ local proxy path.

If the proxy only handles traffic via one interface and a flow can **bypass the proxy** (direct node/host network, excluded ports, sidecar injection off, unenrolled workload), that flow may not receive mesh mTLS/policies. Test actual bypass paths and maintain independent **network policies/host firewalls**.

### 11.2. Authorization policies may not cover all traffic

For instance, an application connects to a database over a non-HTTP protocol. The mesh engine may identify the service identity and L4 port, but does not understand `SELECT` permissions on specific tables. The database still needs accounts, RBAC/roles, TLS, and auditing.

A service receiving gRPC/HTTP can use L7 authorization, but mesh permissions govern **workload API calls**, not replacing checks on **whether a user owns a resource** inside the application.

## 12. Service Mesh, NetworkPolicy, and Zero Trust

**Zero Trust** is not merely "turning on mTLS." Its goal is **explicit identity verification, least privilege, and minimizing implicit trust** on every access request.

In a cluster:

1. **NetworkPolicy** restricts which Pods can open connections to which destinations.
2. **Mesh mTLS** authenticates workload peers and protects traffic on hops within scope.
3. **Mesh authorization** restricts which service identities can call controllable ports/APIs.
4. **Application authorization** verifies user/tenant/resource permissions and business actions.
5. **Host/control-plane/IAM** prevents attackers from creating workloads, stealing tokens, or altering mesh policies.
6. **Telemetry/response** detects anomalies and handles compromised credentials.

### 12.1. Why is mTLS alone not enough?

Suppose both `web` and `debug-tool` hold valid certificates. The mesh verifies both are workloads in the trust domain. If the Payment API only requires "a client with a certificate from the mesh CA" without checking the **specific source identity**, `debug-tool` can also connect.

**Authenticated ≠ authorized.** Default-deny in mesh authorization with an appropriate allowlist of principals reduces this risk, but only when policies target the right subjects and no bypass path exists.

### 12.2. When a workload identity is compromised

If an attacker compromises an orders Pod, they can use the orders identity/credentials to call payment within its granted permissions. The mesh cannot tell that a request is being made maliciously by an otherwise valid compromised process.

Therefore, least privilege on the payment API, rate limits, transaction validation, anomaly detection, secret protection, auditing, and the ability to quickly isolate/revoke workload identities are essential.

## 13. Comparison: When Should a Mesh Be Deployed?

### 13.1. Conditions that increase value

- Dozens or hundreds of services with **complex call graphs**, multiple languages, and multiple owning teams.
- Requirements for **consistent mTLS/workload identity and authorization** across many services.
- Need for infrastructure-level **canary traffic control, retries, timeouts**, or failover policies.
- Lack of **east–west request/flow** observability, making latency or error cascades hard to analyze.
- A platform team capable of operating the **control plane, certificates, data plane versions, HA, and observability**.
- Compliance goals requiring auditable proof of **traffic policies and certificate lifecycles**.

### 13.2. Cases where you should not rush

- Only a few services, low traffic, and existing TLS/observability libraries already meet needs well.
- Lacking fundamentals in **Kubernetes RBAC, NetworkPolicy, application AuthZ, CI/CD, and monitoring**.
- No on-call team/owner, certificate rotation runbook, or mesh rollback plan.
- Workloads whose traffic mostly **does not support capture/policy**, uses host networking, or relies on highly specialized protocols.
- Very tight latency/CPU/memory budgets where overhead has not yet been measured on real workloads.
- Requirements are only **public API routing**: an API gateway/Ingress may be more suitable.

There is no **absolute service-count threshold** that mandates a mesh. Build the business case from observed problems, current complexity, acceptable cost, and evidence from a pilot.

## 14. Design Example: Orders Calling Payments Through a Service Mesh

Suppose we have the following namespaces and ServiceAccounts in a **lab** cluster:

| Workload | Namespace | Kubernetes ServiceAccount | Service port |
|---|---|---|---|
| Frontend | `edge` | `web` | Calls Orders |
| Orders API | `orders` | `orders-api` | Listens on 8080 |
| Payments API | `payments` | `payments-api` | Listens on 8080 |
| Debug tool | `sandbox` | `debug-client` | Must not call Payments |

Goals:

1. Frontend can call Orders; Orders can call Payments.
2. Payments accepts requests only from **Orders' identity**, over a mesh-controlled mTLS channel.
3. Debug tool, out-of-mesh workloads, and clients without an authorized identity **cannot call** Payments through controlled paths.
4. Payments still validates **tokens, order details, amounts, idempotency, and user permissions**.
5. Ingress TLS does not obscure **TLS termination points** and mTLS between workloads.

### 14.1. Target communication path

~~~mermaid
flowchart LR
    USER["Browser"] -->|"HTTPS"| GW["Ingress gateway"]
    GW -->|"Verified ingress policy"| O["Orders workload"]
    O -->|"Mesh mTLS + Orders identity"| P["Payments workload"]
    P --> D[("Payments database")]
    DBG["Debug workload"] -.->|"DENY mesh / network policy"| P
    O -.->|"mTLS peer ID + app JWT"| AUT["Service and user authorization"]
~~~

The diagram does not claim app → proxy within the same Pod is encrypted; mTLS is evaluated on **hops between mesh endpoints**, depending on the sidecar/ambient model and actual application.

### 14.2. Istio `PeerAuthentication`: requiring mTLS for selected workloads

Illustrative **Istio** configuration example (not a standard Kubernetes NetworkPolicy):

~~~yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: payments-mtls-strict
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments-api
  mtls:
    mode: STRICT
~~~

In an Istio environment/version supporting this resource, the configuration requires mTLS for inbound traffic to **selected workloads** per Istio semantics.

**Things to verify:**

- `app=payments-api` actually selects the intended workload Pods/routes.
- The workload participates properly in the dataplane model and certificates are provisioned.
- Traffic from legacy clients **without mesh mTLS** may be blocked, causing an outage without a migration plan.
- Port exemptions, gateways, sidecar/ambient mode, and in-app native TLS need review.
- `STRICT` is a **transport peer authentication** requirement, not a guarantee that only authorized mesh identities can call the Payment API.
- Adding the policy to the cluster **is not enough** to prove there are no direct bypass paths across the network.

In this example, do not deploy to production without canaries, ownership, and policy coverage.

### 14.3. Istio `AuthorizationPolicy`: allowing the exact service identity

Example **selecting a payments workload group** and allowing the Orders principal on port 8080:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-from-orders
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            ports:
              - "8080"
~~~

Key details to read accurately:

- `selector` targets the workload receiving traffic, **not** the source Pods.
- `source.principals` in the example expects an **mTLS-authenticated identity**, not a client-supplied HTTP header.
- `cluster.local` is an **assumed** trust domain. In real environments, replace it with the actual identity/principal and verify trust domain, SAN/SPIFFE, namespace, and ServiceAccount.
- `action: ALLOW` expresses an allow policy for that scope; **effective authorization** still depends on other policies (e.g., Istio DENY, CUSTOM, ALLOW policies), version, proxy mode, and product evaluation order.
- `ports: ["8080"]` does not specify which HTTP business endpoints are allowed; the Payments API **must still verify business permissions**.
- If the Orders ServiceAccount is compromised, an attacker can assume the permitted identity; additional app AuthZ, controls, and auditing are needed.

**Note especially:** different service mesh tools have different APIs, CRDs, and precedence rules. **Do not** copy Istio YAML expecting Linkerd, Consul, or a CNI NetworkPolicy to interpret the same fields.

### 14.4. NetworkPolicy complements, not replaces, Istio policies

A Kubernetes `NetworkPolicy` example for Payments can restrict **network reachability** from Orders Pods in namespace `orders` to Payments Pods on port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-from-orders
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
~~~

**Important warning:** this is a **logical model for the corresponding Pod-to-Pod datapath**, not a policy guaranteed to work verbatim across all mesh modes. When a mesh uses **sidecar interception, port remapping, ambient ztunnel/HBONE, waypoints, or gateways**, source/destination addresses, ports, and enforcement points may differ. **Check CNI/mesh guidance and test the real path** before applying. This policy also does not automatically grant egress from Orders if Orders is egress-isolated.

A label-based `NetworkPolicy` **is not a cryptographic identity**; users with permission to create Pods and attach trusted labels must be controlled via RBAC/admission.

### 14.5. Lessons from the example

| Control | What it protects | What it does not protect |
|---|---|---|
| NetworkPolicy Ingress | Restricts source/port at Pod network per supported datapath | Does not verify certs/users/tokens |
| Istio PeerAuthentication | Requires inbound mTLS per scope | Does not specify which service is authorized for business logic |
| Istio AuthorizationPolicy | Restricts workload identity/operations per policy engine | Does not verify business order ownership |
| Payments API AuthZ | Checks user/tenant/order/idempotency | Does not block every port/host route into the cluster |
| Firewall/IAM/PSA | Controls hosts, workload creation rights, and other trust boundaries | Does not replace application-level TLS |

## 15. Conceptual Example: Canary Traffic Routing

Suppose Service `orders-api.orders.svc.cluster.local` has two application subsets `version=v1` and `version=v2`. With an **Istio dataplane supporting L7 routing**, an **illustrative** configuration may include a `DestinationRule` defining subsets and a `VirtualService` shifting weights:

~~~yaml
# For lesson/lab use only with matching Istio CRDs and workloads.
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: orders-subsets
  namespace: orders
spec:
  host: orders-api.orders.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: v1
    - name: canary
      labels:
        version: v2
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: orders-canary
  namespace: orders
spec:
  hosts:
    - orders-api.orders.svc.cluster.local
  http:
    - route:
        - destination:
            host: orders-api.orders.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: orders-api.orders.svc.cluster.local
            subset: canary
          weight: 5
~~~

Reading the conditions accurately:

1. `DestinationRule` selects endpoint sets based on the `version` label; the Service and Pod labels must exist.
2. `VirtualService` selects route destinations for mesh-handled HTTP traffic; **it has no effect if traffic does not traverse the corresponding L7 data plane**.
3. Weights are distribution targets in policy, **not a guarantee of exactly 5% of users** in every window, especially with small samples or connection affinity/retries.
4. Canary needs **the same AuthN/AuthZ policies, Secret management, and tenant isolation** as stable.
5. This pattern cannot be applied directly to an **ambient L4-only path** expecting automatic L7 HTTP distribution.
6. Production configuration must also govern rollout, health, retries, timeouts, data, and permission to modify routing.

### 15.1. Canary patterns must not be used to escalate privileges

Do not route every request carrying header `X-Canary: true` to a backend with debug endpoints, broad DB permissions, or missing authorization; clients can spoof headers. If canarying by cohort is needed, the marker source must be **authenticated or generated at a trusted gateway**, and the backend must still enforce permissions.

### 15.2. What constitutes a successful rollback?

Rolling back traffic weight from v2 to v1 is only a **network-level traffic rollback**. True product recovery requires:

- The older application version remains compatible with the database schema.
- No irreversible data migrations occurred.
- Sessions/long-lived connections are not unintentionally pinned to the wrong version.
- Latency, 5xx errors, auth denials, and traffic distribution return to acceptable levels.

## 16. Technical Trade-Offs to Plan Ahead For

### 16.1. Performance and resources

A service mesh can add:

- **CPU/RAM** for sidecars or shared proxies, especially at high traffic.
- **Processing latency**, TLS handshakes, routing lookups, retries/tracing.
- **Network hops** or tunnel paths compared to direct Pod-to-Pod traffic.
- **Metrics/logs/traces** with significant cardinality/storage cost.
- **Control plane/CA capacity** to distribute configs and certificates.

Do not assume a mesh always adds a fixed slowdown percentage: impact depends on sidecar/ambient architecture, proxy version, workload CPU, connection reuse, TLS hardware, request size, and telemetry sampling.

Metrics to measure during a pilot:

| Metric | When to measure | Reason |
|---|---|---|
| p50/p95/p99 latency | Before/after mesh and during peak | Detect overhead or tail latency |
| CPU/RSS memory per Pod/node | Idle, normal load, high load | Capacity planning and OOM prevention |
| TCP/TLS connection churn | Cold start, rollout, reconnect | Handshake/certificate impact |
| Request success/5xx/reset | Stable/canary/error scenarios | Stability level |
| Retry rate/budget | Failing backends and normal load | Risk of traffic amplification |
| Config propagation/convergence | When changing policies/certs | Application delay and drift |
| Proxy/control-plane availability | Node failure, upgrade, CA outage | Blast radius and HA |
| Telemetry storage/cost | Over a 7–30 day sample | Cost and retention |

Do not turn an assumed benchmark into a **guaranteed product metric**. Measure on the specific cluster and workloads.

### 16.2. Application compatibility

Cases requiring thorough testing:

- gRPC, WebSockets, streaming, long-lived connections, database protocols, and raw TCP.
- Ports used for startup probes, readiness probes, or health checks.
- Applications that terminate TLS themselves or require custom client certificates.
- Traffic to localhost, loopback, hostNetwork, Unix sockets, and named ports.
- Multi-network interfaces, Pod-to-VM, on-premises, external SaaS, and custom DNS.
- HTTP/2, HTTP/3/QUIC where supported by mesh/gateway; do not assume a TCP proxy captures all UDP traffic.
- Startup/shutdown sequencing and graceful drain during Pod termination.
- Upgrade cycles, sidecar injection failures, ambient enrollment failures, and rollbacks.

A mesh may help many HTTP services without necessarily fitting every protocol or routing path.

### 16.3. Control plane and policy blast radius

The control plane can distribute policies affecting **hundreds of workloads**. A misconfiguration—such as requiring `STRICT` mTLS for legacy services not yet in the mesh, or rotating CA/trust bundles out of sync—can break many connections simultaneously.

Therefore, HA, access control, canaries, review, progressive delivery, auditing, rollback mechanisms, and a bounded **break-glass process** are required—never opening mesh-wide allow-all during an incident.

## 17. Threat Modeling: 20 Common Pitfalls

| ID | Risk | Scenario | Mitigation |
|---|---|---|---|
| M01 | **Incomplete mTLS workload coverage** | Some uncaptured Pods still use HTTP | Enrollment inventory, mesh config, negative traffic tests |
| M02 | **Confusing ingress TLS with internal mTLS** | Gateway uses HTTPS but backends use plaintext | Hop-by-hop diagram, verify actual mTLS |
| M03 | **Enabling mTLS without authorization** | Any service with a cert calls the Payment API | Default-deny identity policies, allowlist principals |
| M04 | **Missing app/tenant permissions** | Workload allowed to read another user's orders | App AuthZ, object-level checks, DB roles |
| M05 | **Compromised workload identity** | Token/ServiceAccount credentials abused | RBAC, node isolation, credential rotation, anomaly detection |
| M06 | **CA/issuer compromise** | CA key issues fraudulent identities or CA is compromised | HSM/KMS where appropriate, root protection, incident rotation |
| M07 | **Expired certificates/rotation failure** | Multiple services lose mTLS simultaneously | Alerts, CA HA, expiry/rotation tests |
| M08 | **Tampered control plane config** | Attacker alters routes/authorization | RBAC, GitOps approval, audit, admin endpoint protection |
| M09 | **L7 policy placed on L4-only path** | Thinking HTTP `/admin` is blocked without a waypoint | Coverage validation, appropriate L7 enforcement |
| M10 | **Direct proxy bypass** | HostNetwork/port exemption bypasses mesh | CNI NetworkPolicy, host firewall, admission |
| M11 | **Retry storm** | Client, gateway, and mesh retry together | Budgets, overall deadline, idempotency, load tests |
| M12 | **Duplicate side effects** | Retrying `POST /payments` creates two transactions | App idempotency keys, retry-safe policies |
| M13 | **Overly tight circuit breaking** | Proxy rejects valid requests at peak | Canary thresholds, adaptive capacity, SLOs |
| M14 | **Canary lacking AuthZ** | Test traffic hits an over-privileged backend | Policy parity, staged release checks |
| M15 | **Gateway/mesh identity confusion** | Backend trusts client-supplied headers as identity | Trusted proxy identity, overwrite headers, user AuthZ |
| M16 | **Accidental cross-namespace policy** | Broad selector affects unintended services | Ownership, selector linting, negative tests |
| M17 | **Uncontrolled mesh egress** | Workloads still call public SaaS directly | Egress gateway/firewall policies and runtime path tests |
| M18 | **Telemetry leaking sensitive data** | Traces/logs record tokens or PII | Redaction, role access, sampling, retention |
| M19 | **Conflicting CNI/service mesh policies** | NetworkPolicy blocks proxy ports/HBONE/DNS | Joint design, CNI-aware tests, flow verdicts |
| M20 | **Untested control plane upgrade/HA** | Proxies lose config/certs on node or CA failure | Upgrade canaries, failover, backups, recovery exercises |

### 17.1. A failure chain without an attacker

~~~mermaid
flowchart TD
    A["Enable mesh mTLS STRICT for Payments"] --> B["A legacy client not enrolled in the mesh"]
    B --> C["Client lacks a valid mTLS peer identity"]
    C --> D["Connections to Payments are rejected"]
    D --> E["Orders or helper jobs report 503 / timeout"]
    E --> F["Client/gateway retries"]
    F --> G["Increased load and prolonged recovery time"]
~~~

The lesson is that **a sound security policy deployed without inventory can still cause an availability incident**. Before switching to `STRICT`, know which clients lack identity or mesh enrollment; manage the transition phase and risk acceptance points.

### 17.2. During a compromise, how far does a service mesh help?

If a frontend Pod is compromised, a service mesh can limit which destinations the frontend identity is allowed to call. However:

- The attacker can still call **allowed APIs** at anomalous volumes.
- If the frontend holds user tokens, the app needs authorization and fraud controls.
- If the control plane or CA is compromised, the attacker can affect many services.
- The mesh cannot erase already-exfiltrated data or rotate stolen secrets by itself.

**Containment requires mesh authorization, NetworkPolicy/firewalls, IAM, secrets rotation, and application safeguards**.

## 18. Positive/Negative Testing Matrix

The tests below are for an **authorized lab cluster or environment**, with real workloads and reviewed policies. Do not use a lone connection failure as proof; cross-check backend state, CNI flows, mesh proxy/identity logs, and API authorization.

| ID | Scenario | Expectation | Evidence |
|---|---|---|---|
| P01 | Authorized Orders → Payments with mTLS | Succeeds via intended mesh path | Proxy peer identity, handshake, request logs |
| N01 | Unauthorized debug client → Payments | Blocked by mesh AuthZ/network policy | AuthZ deny, source principal |
| N02 | Out-of-mesh workload → Payments under mTLS STRICT | Rejected per policy | TLS peer/auth failure |
| P02 | Authorized Frontend → Orders | Succeeds with expected route/auth | CNI + mesh + app trace |
| N03 | Direct Frontend → Payments | Not permitted | Identity/network deny evidence |
| P03 | Payments returns 403 for unauthorized user | Transport may succeed, **app AuthZ denies** | App logs/tenant decision |
| N04 | Source spoofs "trusted-service" header | Cannot escalate workload identity | mTLS principal differs from header |
| P04 | Certificate rotates normally | New connections stay within SLO | Cert age/trust/handshake metrics |
| N05 | Untrusted certificate/CA in lab | TLS peer validation rejects | Proxy TLS/cert errors |
| N06 | Payment workload lacks mesh capture | Coverage gap detected before rollout | Enrollment/config/path inspection |
| N07 | Mesh policy selector matches wrong Pods | Tests/alerts catch before production | Labels, effective config, and probes |
| P05 | Canary 95/5 under sufficient sample load | Distribution near target under stated conditions | Route metrics/backend traces |
| N08 | Canary v2 errors exceed threshold | Roll back per safety criteria | SLO, config version, and rollback logs |
| N09 | Retry non-idempotent POST | Does not create duplicate transactions | App idempotency/dedup logs |
| P06 | Transient backend error on retry-safe GET | Retries within budget, no storm | Retry counts, latency, limits |
| N10 | Timeout chain exceeds global deadline | Controlled failure, no infinite retries | Distributed trace/deadline |
| P07 | Workload from authorized namespace | Policy and identity match | mTLS principal, policy verdict |
| N11 | Different ServiceAccount/namespace calls same API | Rejected per intended scope | AuthZ deny and RBAC |
| N12 | Potential sidecar/ztunnel bypass traffic | Blocked/logged by independent layer | CNI/host firewall and flow tests |
| P08 | Service mesh telemetry enabled | Captures request rate, errors, duration | Per-service metrics/traces |
| N13 | Trace contains token or PII | Logging/redaction policy strips sensitive data | Sanitized sample and privacy audit |
| N14 | Temporary control plane disconnect | Data-plane behavior matches runbook and cache/TTL | Fault-injection lab, proxy status |
| N15 | CNI default-deny applied alongside mesh | Does not block legitimate channels/proxies | Flow verdict + app success |
| P09 | Sidecar/ambient canary upgrade | No mTLS loss, within latency budget | Proxy version, error rate, SLO |
| N16 | Public direct backend bypass | Cannot bypass mesh AuthZ | Firewall/private ingress tests |
| N17 | Node/host API/CRI accessible outside policy | Blocked by host/control-plane defenses | Host ACL/audit |

**Not every test is expected to fail in the same way.** A connection dropped by NetworkPolicy differs from a `403` from application AuthZ; a TLS alert for a bad certificate differs from a `503` due to an unavailable upstream. Logs must indicate **the actual decision point**.

## 19. Read-Only Observation and Troubleshooting

### 19.1. Inspecting Kubernetes and mesh enrollment

The following examples are **read-only** and require appropriate kubeconfig/permissions:

~~~bash
# Confirm context before observing.
kubectl config current-context

# Inspect Pods and labels in hypothetical namespaces.
kubectl get pods -n orders --show-labels
kubectl get pods -n payments --show-labels
kubectl get pods -n payments -o wide

# Inspect related ServiceAccounts; do not print tokens/Secret values.
kubectl get serviceaccounts -n orders
kubectl get serviceaccounts -n payments

# If the cluster uses Istio and these CRDs are installed:
kubectl get peerauthentication -A
kubectl get authorizationpolicy -A
kubectl get virtualservice -A
kubectl get destinationrule -A

# NetworkPolicy is an independent layer.
kubectl get networkpolicy -n payments
~~~

**These commands do not confirm mTLS is actively running.** They show metadata/policies stored by the API server, possibly only partially due to RBAC. Inspect **effective proxy config, peer identity, and traffic tests** using authorized platform/tool access.

### 19.2. Inspecting real traffic from three angles

For an `orders → payments` request, correlate:

1. **Application:** Which endpoint/port did Orders call, and what are the trace/request ID and business error?
2. **Mesh data plane:** Which route was chosen, were peer identities verified, what were the TLS/authorization verdicts, and what retries/timeouts occurred?
3. **Network & service:** DNS/Service endpoints, CNI flow verdicts, Pod health, ingress/egress gateways, and cloud firewalls.

**Checking `kubectl get peerauthentication` alone does not tell you whether traffic goes through the proxy or bypasses it.** Seeing `HTTP 200` alone also does not prove the request was protected by mTLS.

### 19.3. Quick troubleshooting table

| Symptom | Possibilities to check | How to distinguish |
|---|---|---|
| After enabling `STRICT` mTLS, a client fails | Client not in mesh, TLS identity mismatch | Mesh enrollment, peer cert/handshake logs |
| mTLS succeeds but request gets `403` | Mesh AuthorizationPolicy or app AuthZ | Decision point, principal, HTTP error source |
| Increased `503` errors after canary | Unhealthy v2 backend, wrong route/subset config | Service endpoints, proxy routes, workload health |
| Service rotated Pod IP and fails to connect | Discovery lag, stale endpoints, CNI, DNS | EndpointSlice/service and proxy config |
| DNS fails after default-deny | NetworkPolicy does not allow DNS/NodeLocal | Resolver path, CNI flows |
| Canary receives traffic in only one region | Gateway/mesh config drift, traffic distribution | Region, proxy version, route metrics |
| p99 latency increases while app CPU stays flat | Proxy overhead, retries/connection queues | Tracing, proxy metrics, CPU/memory |
| A long-lived connection does not switch routes | Connection reuse or policy convergence | New vs existing sessions |
| Only `hostNetwork` Pods lack mTLS | Traffic bypasses dataplane or unsupported path | Host/CNI path, mesh capture |
| Traces break between two services | Context propagation or tracing sampling | Trace headers, SDK/proxy spans |
| Sidecar lacks certificate when CA is unhealthy | Certificate rotation/control-plane issue | CA logs, cert expiry, proxy status |
| App has native HTTPS and mesh also uses TLS | Double/nested TLS or port capture mismatch | TLS endpoint diagram, client config |
| HTTP/3/UDP connections skip policies | Data plane/gateway does not capture that protocol | Protocol/transport-specific tests |

### 19.4. Do not resolve outages with dangerous shortcuts

Do not:

- Switch the entire cluster to `PERMISSIVE` and forget to re-enable strict mTLS.
- Delete all AuthorizationPolicies or create a mesh-wide allow-all to bypass `403`.
- Disable TLS certificate verification to bypass CA/SAN errors.
- Set NetworkPolicy `egress: - {}` to bypass DNS/proxy errors without understanding blast radius.
- Log tokens/private keys to "debug mTLS."

Fix **the exact failing boundary**, use a scoped/time-bounded exception with an owner if truly needed, and run regression tests afterward.

## 20. Phased Service Mesh Deployment Process

### Step 1 — Define the problem to solve and measure a baseline

Document service-to-service paths, plaintext ratio, timeout/retry rates, p95/p99 latency, certificate-related incidents, log/trace investigability, number of teams involved, and compliance requirements. If a simpler/cheaper solution suffices, record that rather than installing a mesh out of trend-following.

### Step 2 — Inventory dependencies and trust boundaries

Map ingress gateways, services, databases, DNS, public/private cloud APIs, SaaS, on-prem, VPN, hostNetwork, egress gateways, CI/control plane, and out-of-mesh paths. Mark **TLS termination points**, CA trust domains, ServiceAccounts, namespace ownership, and who can edit labels/policies.

### Step 3 — Pilot on a small workload group

Select two or three services with representative traffic and clear owners. Enable enrollment/capture, verify peer identity, TLS behavior, timeouts/telemetry, and test performance. Do not enable mTLS STRICT across an entire namespace containing uninventoried legacy clients.

### Step 4 — Secure certificates and identity

Establish CA/trust bundles, issuer permissions, short-lived identities, RBAC/ServiceAccount ownership, TLS validation, rotation/CA outage handling, and auditing. Test both valid and unknown identities from approved lab sources.

### Step 5 — Enforce least-privilege authorization

For each sensitive service, document `source identity → destination service → allowed operation/port`. Enable mesh AuthZ in a controlled scope and run negative tests from wrong namespaces/SAs. Keep app-level JWT/tenant AuthZ and NetworkPolicy/firewalls.

### Step 6 — Govern traffic with SLOs

Set timeouts/retries after understanding idempotency and overall deadlines. Canary changes incrementally, monitoring latency, errors, retry rates, resource overhead, and backend health. Use circuit breaking/fault injection in the lab with clear scope.

### Step 7 — Roll out per namespace/service

Version configurations, require approvals/canaries, monitor CNI and mesh dataplane coverage, and roll back per service rather than bypassing mesh-wide. Check unmigrated workloads, external egress, and protocol compatibility.

### Step 8 — Long-term operations

Monitor trust root/cert expiry, control plane/proxy versions, policy changes, mTLS failures, workload identity drift, trace completeness, retries, and costs. Maintain runbooks for CA/key compromise, loss of control plane, dataplane upgrades, mesh gateway failure, and tenant isolation issues.

## 21. Case Study: A System Has mTLS Yet Remains Insecure

**Hypothetical scenario:** a Kubernetes cluster hosts `orders`, `payments`, and `analytics`. The platform team deploys a mesh, issues certificates automatically, and enables mTLS across most workloads. Two incidents then occur:

1. `analytics` holds a valid workload certificate in the same trust domain and calls the payment API despite having no business reason.
2. When the Payment API is slow, both the orders client and sidecar retry `POST /charge`; several transactions are created twice.

Management concludes "mTLS is enabled, so the mesh must be insecure." Analyze this:

| Question | What to examine |
|---|---|
| What did mTLS do correctly? | Protected transport and verified peers within scope |
| Why could analytics call payment? | Authenticated, yet missing/misconfigured authorization |
| How does NetworkPolicy help? | Blocks unnecessary network paths via CNI |
| Why were duplicate transactions created? | Stacked retry layers, missing idempotency/transaction semantics |
| Can the mesh see which user is paying? | Depends on JWT/L7 integration, but backend still needs app AuthZ |
| What if STRICT is enabled cluster-wide immediately? | Legacy/non-enrolled clients may lose connectivity |
| What if the CA/mesh control plane fails? | Cert rotation, cached config, HA, and recovery behavior |
| What if a Pod bypasses the proxy? | Enrollment/bypass inventory, NetworkPolicy/host firewall |

### 21.1. Reference solution

- mTLS **did not fail** simply because an unauthorized principal held a valid certificate. You must define **workload-identity-based ALLOW** for Orders and deny analytics under effective policy.
- Do not treat `source.namespace=orders` as authorization to process every payment record; the backend must validate user/tenant/order/amount and role.
- CNI NetworkPolicy should reduce network reachability to the Payment API, but does not replace mesh AuthZ because labels can be altered by privileged principals and do not provide cryptographic identity.
- Retrying `POST /charge` must be blocked or controlled via idempotency keys, deduplication, and explicit retry policies across client/gateway/mesh.
- Rollout must measure actual mTLS coverage, cert/trust lifecycle, overhead, and test failure/out-of-mesh paths.

**Architectural takeaway:** **mTLS answers "who is communicating over the protected channel?"**; mesh authorization answers "is that workload allowed to call this service?"; application authorization answers "does this user/business context have permission to perform this action on this resource?"

## 22. Checklist: Before Deciding On or Deploying a Service Mesh

- [ ] A concrete problem exists around east–west security, routing, resilience, or telemetry not effectively solved today.
- [ ] Service mesh is distinguished from API gateway, Ingress/HTTPRoute, Service discovery, and NetworkPolicy.
- [ ] Data flows are diagrammed with **TLS endpoints** and out-of-mesh paths.
- [ ] It is clear which data plane handles actual traffic and which control plane distributes policies/certificates.
- [ ] Sidecar and ambient/node-level models are compared for L4/L7 features, overhead, and blast radius.
- [ ] Workload enrollment/mTLS coverage is verified from live traffic, not just YAML inspection.
- [ ] Trust domain, CA issuer, SVID/certificate lifecycle, rotation, and recovery are defined.
- [ ] TLS/mTLS peer authentication, mesh AuthZ, and application AuthZ are clearly separated.
- [ ] Workload identities/ServiceAccounts follow least privilege, and Pod creation/label editing permissions are controlled.
- [ ] Sensitive services have specific principal allowlists rather than trusting the entire mesh CA.
- [ ] NetworkPolicy/CNI and cloud/host firewalls complement the mesh rather than relying solely on the mesh.
- [ ] hostNetwork, DNS, databases, external SaaS, service mesh gateways, and bypass paths are evaluated.
- [ ] L7 policies are expected only where the dataplane supports them and traffic traverses L7 enforcement.
- [ ] Retry/timeout budgets are grounded in overall deadlines and idempotent business operations.
- [ ] Canaries/routes are never used to relax permissions or send clients to debug backends.
- [ ] Metrics, traces, and logs capture source/destination identity, route, errors, and policy verdicts.
- [ ] Telemetry does not expose tokens, sensitive request bodies, private keys, or unauthorized tenant data.
- [ ] CPU/memory, p95/p99 latency, connection churn, retry rate, and telemetry costs have been measured.
- [ ] Long-lived connections, streaming, gRPC, probes, mesh upgrades, and non-HTTP protocols have been tested.
- [ ] Positive/negative tests cover trusted/untrusted identities, invalid TLS, strict mTLS, and app AuthZ.
- [ ] Gradual rollout, per-service rollback, and avoidance of mesh-wide allow-all are planned.
- [ ] Mesh control plane/CA is protected via RBAC, auditing, backups, and incident response.
- [ ] CA/control-plane unavailability, certificate rotation, and policy convergence scenarios are tested.
- [ ] Ownership, runbooks, change reviews, and policy review processes exist for new services/namespaces.
- [ ] Deployment proceeds only when measurable benefits justify operational complexity and cost.

**Remember:** **A service mesh solves the problem of managing communication across many workloads under unified policies**: authentication/encryption with mTLS, service-to-service authorization, traffic routing/resilience, and observability. However, it **does not automatically protect flows outside the dataplane's scope, does not replace CNI/firewalls/Kubernetes RBAC, and does not replace application authentication/authorization or idempotency**. Effective deployment must start from a **threat model, ownership, verification of real paths, least-privilege configuration, overhead measurement, and recoverable rollouts**.
