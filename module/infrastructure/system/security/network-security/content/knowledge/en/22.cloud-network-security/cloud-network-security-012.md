# Cloud Load Balancers and Accompanying Protection Layers: Designing Secure Entry Points for Cloud Applications

## 1. Context and learning objectives

A **cloud load balancer** is a cloud-hosted load-balancing service or component that accepts client connections/requests and distributes them across **backends** such as virtual machines, containers, Kubernetes services, serverless endpoints, or other targets. Beyond load distribution, depending on the load balancer (LB) type, it may perform **TLS termination**, hostname/path routing, health checks, connection control, and integrations with CDNs, WAFs, DDoS mitigation, or observability services.

Within the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, the goal is not merely handling high traffic. An LB often sits directly on the **trust boundary between the Internet, private cloud networks, application clusters, and internal services**. A misconfiguration here can trigger unauthorized access, service outages, leaked backend addresses, or WAF bypasses. Securing an LB demands coordinating multiple layers: **network segmentation, firewalls/security groups, TLS/certificate management, connection authentication, WAF, DNS security, DDoS protection, IDS/IPS, and traffic monitoring**.

**Opening scenario:** a company deploys an API across two Availability Zones (AZs) behind a public HTTP load balancer attached to a WAF. If the backends retain public IPs allowing direct Internet connections, attackers can bypass the WAF policy via **direct-to-origin** access. Enabling WAF on an LB never proves the app is protected if another entry path stays open.

After this lesson, you will be able to:

1. Distinguish Layer 4 and Layer 7 cloud LBs, public/Internet-facing vs. internal/private, and proxying vs. passthrough.
2. Identify security boundaries across **CDN/edge, LB listeners, gateways, backends, and the control plane**.
3. Design defense in depth using **WAF, upstream DDoS protection, security groups/NSGs, network firewalls, TLS/mTLS, authentication, and authorization**.
4. Accurately analyze **source IPs, `X-Forwarded-For`/`Forwarded`, PROXY protocol, Host/SNI, health checks, and origin bypasses**.
5. Deploy securely across multi-AZ topologies, autoscaling, IPv4/IPv6, Kubernetes, and hybrid environments.
6. Select monitoring metrics, build safe test scenarios, diagnose 4xx/5xx errors, and verify policies with concrete evidence.

## 2. What does a load balancer do, and what does it not do?

An LB accepts traffic on one or more **frontends/listeners**, selects a **backend pool/target group**, and forwards traffic based on an algorithm and health state. Common algorithms include round robin, weighted distribution, least connections, or hash-based routing, though actual options vary by product.

~~~mermaid
flowchart LR
    C["Client / Internet"] --> FE["Frontend listener<br/>IP + port + protocol"]
    FE --> R["Routing / policy / TLS if supported"]
    R --> T["Backend pool / target group"]
    T --> A["Backend A - AZ 1"]
    T --> B["Backend B - AZ 2"]
    T --> D["Backend C - AZ 2"]
    H["Health checks"] -.-> A
    H -.-> B
    H -.-> D
~~~

Roles to distinguish:

| Component | Primary function | Do not assume |
|---|---|---|
| **DNS** | Resolves hostnames to LB/CDN endpoints | DNS acts as authentication or complete DDoS defense |
| **CDN/edge** | Serves cached content, absorbs traffic, can enforce edge blocks | Every request hits WAF without explicit policy attachment |
| **Cloud LB** | Distributes and manages connections/requests by type | Always includes WAF, user auth, or payload inspection |
| **WAF** | Inspects HTTP(S) against configured rules | Replaces L3/L4 firewalls or inspects arbitrarily large payloads |
| **DDoS protection** | Absorbs floods per provider capability | Stops valid-syntax requests that exhaust CPU/DB |
| **Security group/NSG** | Allows/blocks network flows by attachment and rules | Inspects JSON bodies, URLs, or account roles |
| **Network firewall** | Segments, filters, and optionally inspects per features | Sees TLS payloads unless placed at a decryption point |
| **Application** | Authentication, authorization, input validation, business logic | Can skip auth merely because it sits behind an LB |
| **Observability** | Telemetry, logs, anomaly detection | Having logs means an attack was blocked |

**An LB is not an absolute shield.** An API behind an LB can still suffer BOLA/IDOR, SQL injection, credential stuffing, or heavy read queries that exhaust the database. The LB is an effective place for select controls, yet backends still require **authorization, input validation, resource limits, and auditing**.

## 3. Classifying cloud load balancers

### 3.1. Network Load Balancer (L4)

An **L4 LB** handles flows based on network/transport attributes—IP, TCP or UDP, and connection state. Depending on the platform, it may support TLS listeners/offloading, client IP preservation, and health checks; however, **never assume** an L4 listener understands URL paths, JSON bodies, or HTTP headers.

Best suited for:

- TCP/UDP services or non-HTTP protocols.
- Systems preserving connection characteristics, low latency, and high throughput.
- TLS passthrough architectures keeping encryption end-to-end to backends.
- Frontends for network services needing Layer 4 connection balancing.

**Security boundary:** if TLS passes straight through the LB to backends (passthrough), an HTTP WAF on that LB cannot inspect application payloads it does not decrypt or parse. Rather than "enabling WAF" by product name alone, verify that an actual **L7 HTTP inspection point** sits in the data path.

### 3.2. Application Load Balancer (L7)

An **L7 LB** understands HTTP(S) and can route using host, path, method, or headers per product capabilities. It typically provides TLS termination, HTTP/2 or HTTP/3 depending on platform, rewrites/redirects, health checks, and WAF/identity integrations.

Best suited for:

- Websites, REST/GraphQL APIs, and select gRPC/web workloads.
- Routing multiple hosts or services behind one endpoint.
- Applying common HTTP rules ahead of backends.
- Attaching WAFs or supported application-protection services.

**Never assume every L7 LB inspects entire request bodies** or supports identical HTTP/3, WebSocket, or gRPC features across products. Some capabilities require specific profiles/listeners or sit on separate gateways/WAFs.

### 3.3. Public/Internet-facing vs. internal/private

| Type | Reachability | Common use | Priority controls |
|---|---|---|---|
| **Public / Internet-facing** | Endpoint reachable from Internet per routes, listeners, policies | Public web/apps/APIs | Upstream DDoS, WAF, TLS, ingress rules, auth, logging |
| **Internal / private** | Endpoint routable inside authorized VPCs/VNets/linked networks | Internal APIs, microservices, tier-2 backends | Segmentation, mTLS, IAM, route constraints, careful peering/VPN scoping |
| **Hybrid-facing** | Frontends/targets spanning VPNs, private links, on-prem, or peered nets | Cross-cloud / cloud–on-prem apps | Trust boundaries, routing, identity, DNS checks |

**Private does not automatically mean safe.** An internal LB can be reached from another cloud account, peered/VPN networks, compromised workstations, or co-located VPC workloads if configs permit. Policies must enforce **authorized sources and identities**, not just an "internal" label.

### 3.4. Examples across cloud ecosystems

| Ecosystem | Example service families | Architectural implications |
|---|---|---|
| **AWS** | Application Load Balancer, Network Load Balancer, Gateway Load Balancer | Distinguish L7 HTTP, L4 TCP/UDP, and inline appliance insertion |
| **Microsoft Azure** | Azure Load Balancer, Application Gateway, Azure Front Door | Distinguish L4 LB, web app delivery/WAF, and global edge |
| **Google Cloud** | Application Load Balancers and Network Load Balancers across deployment modes | Global/regional scope, proxy/passthrough, and WAF/DDoS attachments differ |
| **Kubernetes on cloud** | `Service: LoadBalancer`, Ingress, Gateway API controllers | Kubernetes APIs do not map to one fixed LB type or feature set |

This is a **conceptual map**, not an immutable feature matrix or naming table. Verify WAF support, IPv6, client IP preservation, mTLS, private endpoints, gRPC, HTTP/3, timeouts, quotas, and pricing against **exact region, tier, controller version, and provider docs** during implementation.

## 4. Data plane, control plane, and shared responsibility

In the cloud, an LB has two security planes:

1. **Data plane:** accepts, processes, and forwards client traffic to backends per configuration.
2. **Control plane:** APIs/consoles/IaC where authorized actors create listeners, swap TLS certs, edit WAF attachments, modify backend pools, or change firewall rules.

Even a hardened data plane fails if control-plane IAM is compromised. An attacker able to edit listeners can add a new route bypassing WAF or attach an unapproved backend.

### 4.1. Shared responsibility boundary

Cloud providers operate underlying managed infrastructure within service scope. **Customers remain responsible for configuring** endpoints, routing, TLS policies, access controls, firewalls, backend exposure, WAF policies, secret/certificate lifecycles, logging, and IAM controls.

Specifically:

- **Managed service** does not mean default policies fit your threat model.
- **Auto-scaling** does not prevent runaway costs or DB-exhaustion attacks.
- **Cloud-native baseline DDoS** may not stop application-layer business-logic abuse.
- **In-transit encryption** does not automatically validate backend hostnames or trust anchors.

### 4.2. Protecting the control plane

Scope IAM permissions by role and duty:

| Edit permission | Abuse impact | Recommended protection |
|---|---|---|
| Modify listeners/routing rules | Redirects traffic to unintended apps | Least privilege, approvals, IaC review, auditing |
| Detach or alter WAF policy | Strips HTTP protection layer | Guardrails/policy-as-code, approved changes |
| Register new backend targets | Sends data to untrusted systems | Tag/role constraints, inventory, reviews |
| Upload/swap TLS certificates | Outages, spoofing, or key leaks | PKI lifecycle, minimal secret-read rights |
| Edit security groups/NSGs | Exposes private backends or admin ports | Route/network policy reviews, drift alerts |
| Delete logs/metrics or alter retention | Blinds incident investigations | Immutable/centralized audits, split ops duties |

Never grant **full cloud admin rights** merely so a team can tweak an LB health check. Critical edits require an **owner, justification, blast-radius assessment, and rollback plan**.

## 5. Secure public web/API reference architecture

~~~mermaid
flowchart LR
    U["Internet users"] --> DNS["DNS + edge routing"]
    DNS --> EDGE["CDN / DDoS mitigation<br/>WAF where supported"]
    EDGE --> PUB["Public HTTPS L7 LB"]
    PUB --> FW["Backend ingress policies<br/>Security group / NSG"]
    FW --> APPS["Private application targets<br/>AZ A and AZ B"]
    APPS --> DATA["Private DB / cache"]
    PUB -. "Metrics + access logs" .-> SOC["SIEM / monitoring"]
    EDGE -. "WAF + edge telemetry" .-> SOC
    FW -. "Flow / deny logs" .-> SOC
    APPS -. "App auth/audit" .-> SOC
    BAD["Internet direct-to-origin"] -. "Deny" .-> FW
~~~

**Design goal:** Internet traffic enters solely via **approved frontends**. Backends **lack uncontrolled public access**, reside in segmented subnets, restrict SGs/NSGs strictly to expected sources, and enforce service auth/authorization inside the application.

### 5.1. Example zone breakdown

| Zone | Assets | Permitted flows |
|---|---|---|
| **EDGE** | CDN/WAF/DDoS services | Internet → edge; edge → official frontends |
| **PUBLIC-INGRESS** | Public LB frontends | Only necessary public listeners |
| **APP-PRIVATE** | VMs/containers or serverless connectors | LB/gateway → app ports and health checks |
| **DATA-PRIVATE** | Databases/caches/queues | Approved application identities and ports only |
| **MGMT** | Administration, CI/CD, observability | IdP/IAM, bastions/private access per policy |
| **EGRESS** | NAT/egress gateways/proxies/firewalls | Approved outbound paths only |

**Not every topology puts managed LBs in a public subnet**: providers vary in how frontends attach and route. What must always be verified is **entry points, traffic paths, policies, and identities**, rather than assuming all clouds match one VPC blueprint.

### 5.2. Minimum access matrix

| Source → Destination | Service | Sample decision |
|---|---|---|
| Internet → Public HTTPS LB | 443/TCP or approved client protocol | **Allow** |
| Internet → App private IP | Any connection bypassing LB | **Deny / no route** |
| LB → App targets | Specific application port | **Allow** per policy |
| Health checker → health endpoint | Required port/path | **Allow** exact provider/infra sources |
| App → Database | Dedicated port and identity | **Allow** per authorization |
| Public LB → DB | Direct DB connection | **Deny** unless explicitly justified |
| Internet → Management endpoints | Unexposed SSH/RDP/admin/APIs | **Deny** |
| App → Outbound Internet | Approved service allowlist | **Controlled allow** |
| Peering/VPN → Internal LB | Authorized workloads only | **Allow per explicit policy** |

This is a **requirements matrix**, not copy-paste firewall rules for every cloud. SGs/NSGs, route tables, NACLs, and provider-managed frontend IPs differ in semantics. Several health-check systems originate from provider-defined ranges; never blindly block them with guessed IPs.

## 6. TLS termination, end-to-end TLS, and mTLS

### 6.1. Three common encryption models

| Model | Path | Advantages | Protection focus |
|---|---|---|---|
| **TLS termination at LB** | Client → HTTPS LB → HTTP backend | LB parses HTTP, handles routing and L7 WAF | Unencrypted backend hop; evaluate trust boundary |
| **TLS re-encryption** | Client → HTTPS LB → HTTPS backend | Encrypts both legs while enabling L7 LB inspection | Configure genuine **backend cert verification** |
| **TLS passthrough** | Client → L4 LB → TLS backend | Backend owns TLS sessions/keys directly | LB cannot read HTTP headers/bodies for L7 WAF |

Never call the first model **end-to-end encrypted** if the LB → backend leg carries plaintext HTTP. Likewise, re-encryption does not guarantee backend authentication if the LB accepts any backend certificate without identity verification.

~~~mermaid
flowchart LR
    C["Browser / API client"] -->|"TLS #1: verify public hostname"| LB["L7 Load Balancer<br/>Terminate client TLS"]
    LB -->|"TLS #2: verify backend identity"| A["Private app service"]
    A -->|"TLS #3 + DB authentication"| DB["Database"]
    CA["PKI / certificate lifecycle"] -. "Cert / trust policy" .-> LB
    CA -. "Cert / trust policy" .-> A
~~~

### 6.2. Frontend certificates

Cloud LB/edge listeners require:

- Certificates **matching client-accessed hostnames** with complete SAN/DNS names and chains.
- Lifecycle management covering issuance, automated renewal where supported, deployment, and checks across all listeners/regions.
- Organizational TLS versions and cipher policies, disabling deprecated insecure protocols.
- Private key protection, strict IAM on cert/secret stores, and audit logging on updates.
- Verification of **SNI**, HTTP **`Host`**, and route mappings when one frontend IP serves multiple domains.
- Monitoring handshake failures, cert expirations, chains, and legacy client edge cases.

With TCP/TLS passthrough LBs, certificates sit on the **backend**, not the LB frontend. Confirm the exact **TLS termination point** before rotating certs or debugging failures.

### 6.3. Securing the LB → backend leg

Backend encryption policies must answer:

1. Does the LB genuinely speak **TLS to backends**, or plain TCP/HTTP?
2. Does the LB validate **issuer chains**, hostnames/SANs, or backend identity per supported features?
3. Do backends share one certificate or carry distinct identities, and how does rotation work?
4. Do newly autoscaled VMs/Pods receive valid certificates automatically?
5. If backend identity is invalid or trust stores are missing, does the LB **reject** or silently connect anyway?

Some managed LBs support backend TLS with **limited backend certificate verification or unique semantics**. Check exact docs and run negative tests; if verification is insufficient, consider mTLS proxies, service meshes, or compensating controls.

### 6.4. mTLS and workload identity

**Mutual TLS (mTLS)** authenticates both ends with certificates when configured cleanly. Designs may require **client → LB mTLS** or **LB/proxy → backend mTLS**, depending on product features.

**Distinguish:**

- Client CA trust used to verify the **LB/server certificate**.
- LB/server CA trust used to verify **client certificates**.
- Identity/authorization mappings from certificates to users, devices, services, or tenants.

A valid client certificate **does not grant unrestricted access** to every API; backends still enforce operation, resource, and tenant authorization. Never assume every cloud LB supports mTLS identically in both directions, with identical CRL/OCSP handling across all listeners.

### 6.5. TLS 1.3, HTTP/2, HTTP/3, and request replay

Depending on platform, frontends may support **TLS 1.3, HTTP/2, and HTTP/3 over QUIC**. When reviewing:

- Confirm exact enabled listeners, protocols, and ports plus WAF compatibility.
- Verify header, body, concurrent stream, and timeout limits.
- Never conflate HTTP/3 (**QUIC/UDP**) with TCP/443 in firewall or L4 listener rules.
- If **TLS 1.3 early data (0-RTT)** is enabled, assess **replay risk** on non-idempotent operations; disable or restrict 0-RTT per policy.

Swapping certificates or enabling newer TLS versions alone does not guarantee clients, edges, proxies, and backends enforce equivalent protocol security.

## 7. WAF integration with cloud load balancers

### 7.1. What is a WAF in the HTTP path?

A **Web Application Firewall (WAF)** evaluates HTTP(S) rules after payloads are decrypted and parsed at an enforcement hop. Capabilities may include:

- **Managed rulesets** for common web attack patterns.
- Rules matching URIs, methods, headers, cookies, or bodies where supported.
- **IP/geo/reputation** rules with known accuracy caveats.
- Rate-based rules and bot mitigation per platform/tier.
- Custom allow/deny/challenge rules and path/client exceptions.
- Logging, metrics, rule versioning, and safe count/log-only rollout modes.

**A WAF is not malware antivirus for file uploads**, nor does it replace app input validation, authentication, or authorization. If a WAF inspects only a bounded body prefix, bytes past that cap may pass straight through depending on mode.

### 7.2. Verify attachment architecture

A policy "created in the console" may not be **attached to the right frontend, hostname, or route**. Verify:

1. Does the WAF sit at the **CDN edge, regional L7 LB, gateway**, or a standalone proxy?
2. Is it bound to the exact **resource ID, listener, endpoint, scope, account/project/subscription, and region**?
3. Do all public paths into the service pass through this policy?
4. Are there **bypass routes**—origin hostnames, legacy LBs, IPv6, alternate ports, or secondary endpoints?
5. How are HTTP/2/3, gRPC, streaming, and large bodies inspected/enforced?
6. Is the policy set to **block**, **count**, **challenge**, or another mode?

### 7.3. WAF false positives and rollback safety

WAF rules can block legitimate calls featuring complex JSON, encoded query parameters, or unusual payloads. Safe change workflow:

- Run **count/log-only** across a representative window when supported.
- Trace impact via **rule ID, URI, action, and trace/request ID**.
- Scope **narrow exceptions** by path, parameter, method, or verified authenticated source instead of disabling whole rule groups.
- Maintain owners, expiration dates, canary rollouts, and rollbacks.
- Keep **app authZ, body caps, and rate/concurrency limits** intact despite WAF exceptions.

**Avoid allowlisting an entire customer NAT IP** to bypass all WAF inspection; many unrelated users and apps can share that public IP.

### 7.4. WAF inspection limits differ from hard body limits

| Concept | Meaning | Risk if misunderstood |
|---|---|---|
| **WAF body inspection cap** | Maximum bytes the WAF inspects | Excess bytes may skip inspection yet still forward |
| **LB/proxy hard body cap** | Maximum request body size accepted/forwarded | Does not automatically bound decompressed/JSON size |
| **Application parsed/decoded limit** | Caps post-decompression size, nesting depth, field counts | Needed to prevent small compressed payloads spiking CPU |
| **Upload object limit** | File/object size and storage quotas | Distinct from total multipart request body cap |

When requests exceed inspection caps, verify exact WAF behavior: **block, pass-through, partial inspect, truncate, or log-only**. Never report "large uploads blocked" just because a WAF setting includes the word *limit*.

## 8. DDoS protection alongside LBs and edges

### 8.1. Attack layers

| Layer | Scenario | Appropriate defense point |
|---|---|---|
| **Network volumetric** | Bandwidth floods hitting public endpoints | Upstream/cloud edge/ISP and network DDoS scrubbing |
| **Transport/state exhaustion** | Connection/flow floods depleting state tables | DDoS/L4 protections, connection caps, tight timeouts |
| **HTTP L7 floods** | Request storms hitting popular endpoints | CDN/WAF/rate limits, auth, caching |
| **Expensive app requests** | Low RPS triggering costly queries or exports | App cost/concurrency/queue/quota caps and DB controls |
| **Slow clients / slow uploads** | Long-lived connections trickling data | Header/body read timeouts, concurrency, resource caps |

**Even an autoscaling LB faces hard ceilings:** quotas, backend connection limits, health probes, budgets, database pools, regional capacity, and upstream links. Cloud DDoS services absorb many floods without removing the need for **capacity planning and app-layer resilience**.

### 8.2. Global edge vs. regional origin

CDNs/edge networks distribute ingestion points, cache responses, and shield origins—valuable for static content and cacheable APIs. However:

- Uncacheable requests still traverse to the origin.
- Misconfigured cache keys cause **cross-user/cross-tenant data leaks**.
- Dynamic/private responses require strict **`Cache-Control`**, cookie, `Authorization`, and cache partitioning rules.
- Admin, login, checkout, write, and personalized endpoints demand strict cache restraint.
- Attackers may target the origin directly unless locked down.

Never enable blanket route caching purely for load shedding without checking privacy and correctness.

### 8.3. Multi-tier rate limiting

A public API can maintain independent rate budgets:

~~~text
Edge:
  coarse source/IP burst guard
  network-level abuse signals

Regional L7 gateway:
  route-based request rate, header/body limits

After authentication:
  verified user/API key/tenant budget

Backend:
  weighted cost, concurrency, queue, DB query timeout
~~~

**Source IP is not user identity**: NAT/CGNAT bundles hundreds of users behind one IP, while attackers rotate through huge IP/IPv6 pools. Post-authentication quotas tied to **verified identities/tenants** outperform pure IP throttling.

### 8.4. Never fight volumetric DDoS solely by scaling backends

When links ahead of the LB saturate, adding VMs to the target group solves nothing. Use per-layer metrics to separate **network saturation**, **LB state exhaustion**, **WAF bottlenecks**, and **backend resource exhaustion**, placing mitigation at the true bottleneck.

## 9. Network segmentation around LBs: SGs, NSGs, and firewalls

### 9.1. Minimum inbound structure

For a public web application:

1. Frontends open only required **listener ports** (e.g., HTTPS).
2. Backends accept traffic strictly from **LB/connector/health-probe sources** as supported by the provider.
3. Databases and caches accept connections strictly from the **application tier**—never public.
4. Management planes use **private administrative access**, IAM, and policy-compliant logging.
5. Egress permits only genuinely required external/service dependencies.

Depending on cloud platform, reference **security group IDs**, **network tags**, **service tags**, connector subnets, or documented health-probe sources. Avoid hardcoding LB IPs that rotate dynamically.

### 9.2. SGs/NSGs and network ACLs differ from WAFs

**Security groups/NSGs** filter by address, protocol, port, and provider-supported identity constructs. **Statefulness**, priority ordering, NIC/subnet attachment, and return handling vary by service. **Network ACLs** add subnet-level checks without replacing identity or API authorization.

Unsafe example:

~~~text
Backend private service port 8080:
  ALLOW 0.0.0.0/0 (any IPv4 source)

Just because the backend sits in a private subnet
does not make this rule safe across all topologies.
~~~

Replace it with the **actual LB/security-boundary source**; verify **IPv6 `::/0`**, peering, VPNs, internal routes, and alternate public paths. Never read SGs in isolation without checking routing and NIC public IPs.

### 9.3. Firewalls cannot enforce what they never see

If Pods on the same node, VPC, or overlay talk directly without crossing a central firewall, central deny rules **never see those packets**. Enforce controls at real traffic boundaries: SGs/NSGs, VPC firewall rules, CNI-enforced Kubernetes NetworkPolicy, microsegmentation, or service mesh authorization.

**External ingress defense** covers only one vector; **east–west service traffic** and **egress** to Internet/cloud APIs each require dedicated threat modeling.

## 10. Preventing origin bypass: WAF on the LB while backends stay exposed

### 10.1. Common bypass paths

| Bypass path | How it appears | How to check |
|---|---|---|
| **VM/backend public IP** | App node holds public interface and open port | Public endpoint inventory, SGs/NSGs, routes |
| **Legacy old LB** | Forgotten DNS record or unretired listener | Asset inventory, DNS, routing, policies |
| **Direct origin hostname** | Internal/origin name leaked or resolved publicly | DNS/cert logs, allowlists, origin firewalls |
| **IPv6 alternate path** | IPv4 blocked while global IPv6 stays open | Dual-stack ingress tests |
| **Admin/debug port** | Port 8080/8443 or admin port exposed around LB | Port inventory and ingress rules |
| **Kubernetes NodePort / extra LB Service** | Workload exposes second entry outside Ingress/WAF | Service/controller inventory, cluster policies |
| **VPN/peering/private endpoints** | Overly broad internal allowed sources | Route tables, firewalls, workload identities |
| **Cross-account / shared network** | Misbound peering/TGW/private links | Account/network boundary reviews |

Strong proof includes **negative tests from unauthorized lab sources** plus **deny logs at the actual enforcement hop**, rather than trusting a "WAF enabled" UI badge.

### 10.2. Origin lock-down

Combine controls matched to architecture:

- Backends hold **no public IPs** and zero public inbound routes.
- SGs/NSGs allow strictly the **LB or edge connector** using provider-supported selectors.
- Block direct-to-origin attempts even when callers know the IP and send valid HTTP `Host` headers.
- Use private edge-to-origin links or provider-supported origin authentication.
- Enforce **mTLS or application-layer origin authentication** where designs require validating the upstream hop.
- Audit both IPv4/IPv6 plus legacy listeners/resources.

When CDNs rotate IP ranges, update allowlists through automated, trustworthy pipelines; **stale manual allowlists** either break valid traffic or force overly broad workarounds.

### 10.3. Checking a "secret" CDN header alone is insufficient

An edge-injected custom header adds a useful hint, yet provides a weak boundary if leaked or if callers connect directly to the origin and forge it.

Prefer **network restrictions + authenticated origin links + least-privilege IAM** where supported. If using shared-secret headers, rotate and scope them strictly, omit them from logs, and never treat them as equivalent to mTLS.

## 11. Client IPs and headers across cloud proxy chains

### 11.1. The remote socket peer is not always the user IP

In **`client → CDN → LB → API gateway → backend`**, the backend sees the gateway/LB as the remote peer. Rate-limiting on remote peer IP lumps all users into one bucket; logging it obscures incident attribution.

Conversely, **blindly trusting client-supplied `X-Forwarded-For` headers** lets callers spoof IPs, bypass limits, and poison logs.

~~~mermaid
flowchart LR
    C["Real client"] --> EDGE["Trusted edge / CDN"]
    EDGE --> LB["Cloud LB / proxy"]
    LB --> APP["Application"]
    FAKE["Untrusted client-supplied\nX-Forwarded-For"] -. "Never trust directly" .-> APP
    EDGE -. "Verified source\nper policy" .-> APP
~~~

### 11.2. Mechanisms carrying source IP metadata

| Mechanism | Where used | Warning |
|---|---|---|
| **Remote source address** | Peer seen by backend socket | Often a proxy or NAT, not end user |
| **`X-Forwarded-For` (XFF)** | HTTP chains across proxies | Multi-IP list; may retain client-forged prefixes |
| **`Forwarded`** | RFC 7239 HTTP header | Trustworthy only when parsed per ingress trust policy |
| **`X-Forwarded-Proto`** | External protocol scheme | Never rely on raw untrusted client values for HTTPS checks |
| **`X-Forwarded-Host`** | External requested host | Requires allowlist/validation against host-header poisoning |
| **PROXY protocol** | L4 connection metadata between compatible hops | Not HTTP; enable strictly between configured trusted peers |
| **Client IP preservation** | Supported LB/target feature | Depends on LB type, target mode, NAT, and routing |

**PROXY protocol** carries connection metadata without authenticating who sent it. Backends must accept PROXY headers strictly from **trusted peers**—otherwise clients inject spoofed metadata or crash parsers.

### 11.3. Proxy-chain trust rules

1. Identify **which ingresses are truly trusted** to connect to backends.
2. Edge hops **strip or overwrite** untrusted client-supplied identity headers.
3. Each hop verifies the remote socket peer belongs to its trusted proxy list before reading upstream headers.
4. Apps extract **`verified_client_ip`** from the controlled parser, logging **`remote_peer_ip`** and chain context separately as needed.
5. Apply pre-auth rate limits by trusted source IP, and post-auth budgets by **verified user/API client/tenant**.
6. Test IPv4, IPv6, multi-entry XFF, malformed headers, and secondary ingress paths.

No universal rule like "take the first IP in XFF" fits all stacks. Parsing order must match **how your specific proxies strip/append headers** and the exact count of trusted hops.

### 11.4. `Host` and SNI do not prove authorization

**TLS SNI** selects certificates/virtual hosts during handshakes; **HTTP `Host` / `:authority`** identifies the target application. Clients can submit arbitrary hostnames within protocol limits.

Therefore:

- Maintain explicit allowlists of served hostnames at LBs/routers.
- Never trust unvalidated `Host` headers to build password-reset links, pick tenants, or authorize access.
- Check consistency across **SNI, HTTP `Host`/`:authority`, backend TLS names, and routing policies**.
- Configure safe default actions for unmatched hostnames so unknown hosts never fall through to admin apps.

### 11.5. HTTP framing and request smuggling

Across multi-proxy HTTP chains, mismatched handling of **`Content-Length`, `Transfer-Encoding`, header normalization, or HTTP/2 → HTTP/1.1 downgrades** can enable **HTTP desynchronization / request smuggling**.

Because rate limits and WAFs sit upstream, differing message boundaries between hops let payloads evade outer checks. Mitigate by:

- Running patched, standards-compliant proxy/LB stacks.
- Rejecting requests with ambiguous framing or conflicting headers.
- Enforcing consistent header normalization and stripping invalid hop-by-hop headers.
- Testing integrations **strictly in authorized isolated labs**, never against out-of-scope public targets.

**WAFs do not replace strict protocol parsers.** Path/body rules fail if upstream and downstream hops disagree on where one HTTP message ends and the next begins.

## 12. Health checks, readiness, and avoiding traffic to broken backends

### 12.1. Health checks serve both availability and security

Load balancers rely on **active health probes** or passive health telemetry to decide target eligibility. Misconfigured health checks can:

- Route users to backends whose auth/authorization modules aren't initialized yet.
- Pull all healthy backends out of rotation by blocking probes.
- Keep broken instances alive because a shallow health endpoint always returns 200.
- Trigger autoscaling/restart storms during transient dependency hiccups.
- Leak debug/metrics details if health paths sit publicly exposed.

### 12.2. Liveness, readiness, and deep dependency checks

| Check | Goal | Common mistake |
|---|---|---|
| **Transport/connectivity** | Port/socket accepts connections | TCP connect does not prove API handles auth or logic |
| **Liveness** | Process is alive; restart if stuck | Coupling liveness to transient DB blips causes mass restarts |
| **Readiness** | Instance is ready to serve requests | Reporting ready before secrets, routes, or critical deps load |
| **Deep dependency health** | DB/cache/downstream health check | Over-frequent deep probing causes overload or circular failures |
| **End-to-end synthetic** | Valid client succeeds end-to-end | Testing only `/health` while missing auth/TLS/WAF breaks |

Keep health endpoints **lightweight, stable, and free of secrets**, exposing minimal output. Keep detailed operator diagnostics off the LB health URL.

### 12.3. Allowlisting exact health-checker sources

In many clouds, probes originate from platform IP ranges distinct from user traffic. Blocking probes in SGs/firewalls marks targets **unhealthy** and causes outages.

Never open backends to the whole Internet just to fix health checks. Permit **documented provider probe ranges or service identities**, matching both IPv4 and IPv6 policies.

### 12.4. Connection draining and graceful shutdown

During deploys or scale-in:

1. Stop sending **new requests** to the draining target.
2. Let active requests finish within a bounded drain timeout.
3. Close long-lived WebSocket/gRPC streams cleanly per policy.
4. Ensure processes stay up until the LB stops routing to them.
5. Handle retries and idempotency so dropped responses do not cause duplicate non-idempotent writes.

**Connection draining cannot save in-flight work** if a node crashes abruptly; applications still need timeouts, idempotency keys, and safe partial-failure recovery.

## 13. Load balancing, sticky sessions, and isolation

### 13.1. Routing algorithms and backend utilization

Even distribution algorithms still require checking security posture:

- Do backends enforce appropriate **resource limits**, quotas, and autoscale caps?
- Can heavy endpoints starve instances even under equal RPS?
- Does IP-hash routing pin thousands of behind-NAT users onto one hot instance?
- Are **unhealthy** backends ejected rapidly?
- Are WAF/SG/cert policies identical across every backend node?

**Round robin does not equalize cost** when one export request burns 30 seconds of CPU while a health check takes milliseconds.

### 13.2. Session affinity / stickiness

Sticky sessions (cookies or IP hash) help legacy stateful apps yet introduce risks:

- Hot-spotting single backends.
- Losing sessions when an instance terminates if state lives only in RAM.
- Misconfigured LB cookies regarding `Domain`, `Path`, `SameSite`, `Secure`, or lifetime.
- NAT aggregation pinning corporate/carrier users onto one target.

**An LB stickiness cookie is never an authentication cookie.** It handles routing affinity only; apps must still validate sessions/tokens and protect against CSRF and session fixation.

Prefer **stateless app nodes** backed by secured shared session stores where latency, consistency, and ops allow.

### 13.3. Backend pools and blast radius

Never mix backends of differing sensitivity inside one target group simply because they share port 443. Partition by **application purpose, tenant boundary, prod vs. lab, IAM scope, and network zone**.

A single bad hostname routing rule can send Tenant A's tokens to App B. Verify:

- Listener default actions.
- Host/path rule priority and wildcard behavior.
- Redirect/rewrite alignment with authorization.
- Gateway and backend rate limits.
- 4xx/5xx error metrics per **target group/service**, not solely LB-wide aggregates.

## 14. High availability, multi-AZ, and cross-region design

### 14.1. Multi-AZ LB does not guarantee end-to-end resilience

A cloud LB can span multiple Availability Zones while the app still shares **single points of failure** such as one database, secret store, shared rate limiter, or egress NAT gateway.

~~~mermaid
flowchart TD
    U["Internet client"] --> L["Cloud LB / Public endpoint"]
    L --> A["App targets - AZ A"]
    L --> B["App targets - AZ B"]
    A --> D["Shared data / dependency"]
    B --> D
    M["Observability + health policies"] -.-> L
    M -.-> A
    M -.-> B
    M -.-> D
~~~

**LB HA** does not equal **end-to-end HA** if both app AZs rely on one failing cache, DB, or Identity Provider.

### 14.2. Cross-zone and cross-region traffic

Evaluate:

- Can the LB route across zones/regions, and under what constraints?
- Are firewalls, SGs/NSGs, service tags, and routes consistent across regions?
- Does cross-region traffic impact cost, latency, or data residency rules?
- Do health checks / circuit breakers cleanly isolate unhealthy regions?
- Do DNS / global traffic manager TTLs delay failover?
- Do all regions enforce identical WAF policies, TLS certs, access logs, secrets, and IAM guardrails?

A DR region launched **without equivalent WAF or origin restrictions** creates a weaker entry point than primary production.

### 14.3. Failover and failback

Strong failover plans define **triggers, decisions, authorized operators, validation checkpoints, and rollback**.

Example:

~~~text
Normal:
  Region A serves primary traffic.
  Region B stands ready per design.

Incident:
  Health checks + synthetic tests confirm Region A degradation.
  Traffic orchestration shifts load per policy.
  Verify WAF, TLS, IAM, and origin rules in Region B.

Recovery:
  Data and dependencies satisfy failback preconditions.
  Shift traffic incrementally while tracking errors/latency.
~~~

Never treat **DNS TTL** as a promise that every client switches regions instantly on expiry. Recursive resolvers, client caches, persistent connections, and global LB mechanics all shape real failover time.

## 15. DNS, IPv4/IPv6, and hybrid connectivity

### 15.1. Load balancer DNS names

Clients usually access public LBs via hostnames backed by A/AAAA, CNAME/alias, or provider routing records. Monitor:

- Domain ownership and DNS change permissions.
- TTLs and endpoint transitions during failover.
- Certificate SAN/SNI alignment with hostnames.
- Official CDN/WAF records vs. leaked origin hostnames.
- DNSSEC validation (where enabled) and resolver hygiene.

**DNSSEC validates DNS record integrity** when properly deployed, yet **never guarantees valid HTTPS certificates** or replaces origin firewalls/WAFs.

### 15.2. Dual-stack

For endpoints supporting both IPv4 and IPv6, audit **every layer**:

| Layer | IPv4 | IPv6 |
|---|---|---|
| DNS | `A` record | `AAAA` record |
| Edge/WAF | IPv4 ingress policy | IPv6 ingress policy |
| LB listeners/frontends | IPv4 endpoint | IPv6 endpoint as supported |
| SGs/NSGs/firewalls | IPv4 source/destination | IPv6 source/destination |
| Rate limits | IPv4 source/identity | IPv6 address/prefix/identity |
| Backends | May be IPv4-only | Native IPv6 or proxy translation at LB |

**Backends do not have to be dual-stack** just because the LB frontend accepts IPv6: L7 proxies commonly terminate IPv6 at the edge and speak IPv4 to targets. Still, IPv6 inbound controls must match IPv4 parity—blocking **`0.0.0.0/0`** never blocks **`::/0`**.

### 15.3. Internal LBs over peering, VPN, and private connectivity

Internal LBs may receive callers from:

- Same VPC/VNet or routed subnets.
- Peering, hub-and-spoke, transit gateways, or virtual WANs.
- Site-to-site VPNs, remote-access VPNs, or dedicated private circuits.
- Cross-account/project private endpoints where supported.
- On-premises hybrid workloads.

**Private routes grant network reachability, not application permission.** Verify caller networks, service identities, mTLS/auth, firewalls, and policies per trust domain—avoid building an "allow-all internal LB" exposed to every peered network.

### 15.4. Egress also needs control

Backends behind an LB still call databases, storage, third-party APIs, and identity providers. Broad outbound Internet rights let a compromised backend exfiltrate data even behind a tight ingress LB.

Enforce **egress firewalls/NAT/private endpoints, DNS policies, workload identities, and logging**, taking care not to break health telemetry or cert renewals.

## 16. Cloud load balancers in Kubernetes

### 16.1. `Service: LoadBalancer`, Ingress, and Gateway API

In Kubernetes, different resources express routing intent:

| Kubernetes resource | Purpose | Boundary to inspect |
|---|---|---|
| **`Service` type `LoadBalancer`** | Requests cloud LB endpoint for a Service | May provision public or internal LB depending on controller/annotations |
| **Ingress** | HTTP(S) host/path routing via ingress controller | TLS/WAF and LB behavior depend on active controller |
| **Gateway API** | Separates gateway, listener, route, and policy roles | Does not guarantee backend isolation or WAF unless configured |
| **`NetworkPolicy`** | Pod-level traffic rules enforced by CNI | Varies by CNI/cluster; never replaces external SGs |
| **Pod readiness probe** | Signals pod readiness to receive LB traffic | Does not verify authZ or full business correctness |

**Resource names alone do not guarantee private vs. public scope.** `Service: LoadBalancer` often defaults to a public IP depending on cloud/controller defaults. Use policy-as-code, admission guardrails, and careful annotation reviews.

### 16.2. Three commonly overlooked layers

1. **Cloud LB / SG / node ingress:** which external IPs and ports reach the cluster?
2. **Kubernetes Ingress/Gateway/controller:** where are TLS, host/path routing, rewrites, headers, WAF, and rate limits applied?
3. **Service/pod network:** do `NetworkPolicy` and service auth block direct pod-to-pod bypasses?

A WAF-protected Ingress does not protect Pods if a **NodePort, second `LoadBalancer` Service, or internal pod path** allows direct access.

### 16.3. Example Kubernetes NetworkPolicy expressing intent (not public LB config)

Suppose namespace **`app-lab`** runs Pods labeled **`app: web`**, and the ingress controller runs in **`ingress-lab`** labeled **`app: ingress-gateway`**. A policy can restrict `web` ingress strictly to that controller:

~~~yaml
# Lab example requiring a NetworkPolicy-enforcing CNI.
# Verify exact namespace/pod labels and CNI support before applying.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-ingress-to-web
  namespace: app-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-lab
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

**Critical limitation:** `NetworkPolicy` operates under CNI semantics at pod/namespace scope—**not** on cloud LB frontends, SGs, or WAFs. Depending on forwarding/NAT modes, `NetworkPolicy` may see translated IPs rather than original pod IPs. Always **test traffic from the real ingress controller** rather than assuming `kubectl apply` suffices.

Depending on ingress-nginx, Gateway API, service mesh, or cloud-native controllers, extra cloud/controller policies may be needed—alongside **backend TLS (if required), auth/authZ, and resource caps**.

### 16.4. Certificate management and automation

Kubernetes workloads often use certificate controllers or service mesh workload CAs. Control:

- Access to Secrets and external secret managers.
- Issuance permissions, SAN/hostname allowlists, and lifetimes.
- Exact TLS termination hops: edge LB, ingress gateway, mesh proxy, or app.
- Rotation/reload behavior across Pods and controllers.
- Keeping private keys, JWTs, and raw Secrets out of CI/CD logs.
- Trust-bundle updates without breaking active connections abruptly.

### 16.5. Avoid split-responsibility gaps where neither layer enforces

A cloud LB might forward all HTTP requests assuming the ingress controller runs WAF, the ingress controller assumes cloud edge handles WAF, and the app assumes the ingress authenticated users—leaving **authentication, WAF, and size caps completely absent**.

Publish a clear ownership table: **control → enforcement point → owner → test evidence**. Writing "uses cloud LB + Kubernetes Ingress" explains nothing about actual security.

## 17. Cloud-native observability and LB monitoring

### 17.1. What to log at each layer?

| Source | Typical data | Value |
|---|---|---|
| **CDN/edge** | Edge status, cache status, WAF actions, source metadata | Separates edge blocks from origin hits |
| **LB access logs** | Listener, frontend/backend info, request/conn, status, latency, target | Pinpoints load balancing and error hops |
| **WAF logs** | Matched rule, action, bot/rate signals, request metadata | Identifies triggered rules and false positives |
| **Cloud flow logs** | IP/port/protocol, allow/deny per platform | Spots direct-access paths and L3/L4 issues |
| **Health/target metrics** | Healthy/unhealthy target counts, response times | Spots ejected backends and failovers |
| **Application logs** | Authenticated principal, route ID, app status, business action | Confirms authorization and root error cause |
| **Control-plane audit** | Who edited LBs, listeners, WAFs, SGs, or DNS | Detects drift and unauthorized edits |
| **PKI/cert monitoring** | Certificate expirations, TLS handshake failures | Prevents cert-induced outages |

**Never assume** cloud LB access logs capture full HTTP bodies, all TCP packets, or encrypted internals. Field meanings depend on LB type and vendor. Protect privacy by excluding raw `Authorization` headers, cookies, and tokens.

### 17.2. Simulated event example

~~~json
{
  "time_utc": "2026-11-28T08:00:00Z",
  "request_id": "req-cloud-lab-0042",
  "component": "public-l7-lb-lab",
  "listener": "https-443",
  "host": "app.lab.example",
  "route_id": "GET:/api/items",
  "client_ip_verified": "198.51.100.42",
  "target_pool": "app-private-a",
  "lb_status": 502,
  "target_status": null,
  "waf_action": "allow",
  "target_connect_ms": 5000,
  "policy_version": "lab-policy-v3"
}
~~~

This is **illustrative JSON**, not a provider schema. `198.51.100.42` is RFC 5737 documentation space; timestamps and names are synthetic. **`target_status: null`** supports a hypothesis that no HTTP response arrived from the backend, yet **is insufficient** to pinpoint why 502 happened without network/health/app logs.

### 17.3. Dashboards and key metrics

| Metric | Question answered | Interpretation limit |
|---|---|---|
| **Frontend requests / connections** | Where is LB load rising? | Connection counts do not equal user or request counts |
| **Status codes by listener/path** | Which routes return 4xx/5xx? | Separate LB-generated vs. target-generated errors |
| **Healthy target count** | Are enough targets serving? | Health endpoints may misrepresent full app health |
| **Target response latency** | Is upstream slow or the proxy slow? | Skewed by caching, queues, retries, and tracing |
| **TLS handshake errors** | Cipher, cert, SNI, or protocol issues? | Not all errors indicate attacks |
| **WAF blocks/challenges/counts** | Which rules fire? | A block alone does not prove malicious intent |
| **DDoS mitigation events** | Network or L7 flood underway? | Depends on coverage; not absolute ground truth |
| **Active connections/streams** | Risk of state exhaustion? | HTTP/2 multiplexing decouples connections from RPS |
| **Byte/packet throughput** | How much traffic traverses LB? | Cannot distinguish floods from valid surges alone |
| **Backend CPU/memory/DB pool** | Are backends healthy under load? | Healthy LB does not mean healthy DB |
| **Autoscaling/capacity/quotas** | Approaching regional/cloud caps? | Scaling incurs startup lag and hard limits |
| **Cost / egress / WAF spend** | Unusual billing or denial-of-wallet? | Billing metrics lag real time |
| **Config changes / drift** | Who modified policies and when? | Requires reliable control-plane audit logs |

### 17.4. Correlation IDs across hops

A single request may pick up IDs at CDN, LB, gateway, or application layers. Establish **request correlation**:

1. Edge generates or normalizes a request ID without trusting caller-supplied IDs as proof of identity.
2. Intermediate hops record local IDs linked via approved trace context.
3. Log **exact 4xx/5xx emitter**, target ID, latency, and WAF action where supported.
4. Backends log **verified authenticated principals/tenants**, never unvalidated headers.
5. Guard log contents so trace headers/baggage never leak secrets.

**Even without one global request ID**, incidents remain investigable by correlating timestamps, hostnames, paths, verified client IPs, trace IDs, and target logs across synchronized clocks.

### 17.5. Detecting suspicious behavior

Evaluate signals in context:

- Sharp jump in WAF blocks following a rule change.
- Spikes in 401/403 responses hitting login or admin routes.
- Single source opening many connections to unused listeners.
- Healthy target counts dropping abruptly as traffic rises.
- Spikes in TLS handshake errors from unusual client/ASN groups.
- Direct-to-origin attempts denied by backend network policies.
- One backend showing divergent status codes or latency.
- Logging or WAF attachments removed right before traffic spikes.

No single metric proves intrusion alone. Correlate with **change records, deployments, app logs, baselines, vetted threat intel, and incident triage**.

## 18. Specific design risks requiring threat modeling

### 18.1. Threat scenario table

| Risk | Impact | Mitigation layers |
|---|---|---|
| **Direct origin bypass** | Evades edge WAF and rate limits | Private backends, origin ACLs, mTLS, ingress inventories |
| **L7 flood against heavy endpoints** | Exhausts CPU/DB even while LB runs fine | WAF/rate limits, cost/concurrency/timeouts, queues |
| **Client IP spoofing via proxy headers** | Evades limits, corrupts audits, bypasses IP checks | Trusted proxy chain, header scrubbing, network locks |
| **Unverified backend TLS** | Encrypted wire yet zero target identity guarantee | Backend trust policies, cert validation, mTLS |
| **Count-only WAF mistaken for Block** | Malicious payloads pass straight through | Verify action/mode and run block tests |
| **Body inspection truncation** | Payloads beyond cap reach backend unchecked | Hard body/decoded limits and app validation |
| **Health checker blocked** | Targets drop unhealthy, causing outage | Allow documented probe ranges cleanly |
| **Shallow health endpoint returns 200** | LB routes users to broken instances | Readiness checks and synthetic tests |
| **Wrong listener default route** | Exposes admin panels or wrong tenants | Host allowlists, rule priorities, backend authZ |
| **SNI/Host confusion** | Requests hit unintended backends | Header/SNI validation, route parity, TLS tests |
| **Misconfigured edge cache** | Leaks private responses across users | Tenant/auth-aware cache keys and `Cache-Control` |
| **Faulty session affinity** | Skewed load, lost sessions on node loss | Stateless apps or shared session stores |
| **Multi-region policy drift** | DR region runs weaker security than primary | IaC guardrails, parity tests, canaries |
| **Control-plane IAM compromise** | Strips WAF, hijacks routes or targets | Least privilege, MFA/approvals, audit, drift alerts |
| **Runaway autoscaling** | Denial-of-wallet cloud bills | Budgets, rate limits, autoscale caps, billing alerts |
| **Logging/telemetry gaps** | Blind to outages or active bypasses | Pipeline health checks, retention, multi-source correlation |

### 18.2. Defense in depth is not simply enabling every toggle

Multiple layers help only when **each layer owns clear boundaries**:

- CDN absorbs origin load—yet never decides whether User A may read User B's order.
- WAF filters HTTP patterns—yet never stops expensive DB queries.
- SGs/NSGs lock down sources/ports—yet never validate OAuth tokens.
- mTLS authenticates workloads—yet never authorizes every API action.
- API rate limits curb RPS floods—yet never prevent upstream network saturation.
- IDS/IPS/NDR cannot inspect TLS payloads unless explicitly architected for decryption.

The goal is **closing exploitable paths**, not piling extra icons onto a slide.

## 19. Safe deployment and change design

### Step 1 — Define service purpose and trust boundaries

Document upfront:

- Is the service **public, internal, or hybrid**?
- Which protocols: HTTP(S), TCP, UDP, gRPC, WebSocket, HTTP/3, or mixed?
- Who are the callers: public users, VPN staff, B2B partners, internal workloads, IoT?
- Which zones, tenants, or resources **must remain unreachable**?
- What are availability, RTO/RPO, latency, data residency, and budget targets?

Never pick **L4 vs. L7** solely out of habit; match the LB to required protocols, enforcement rules, and traffic paths.

### Step 2 — Map ingress and backend inventory

Catalog within authorized admin scope:

- DNS names, frontend IPs, listeners, and public/private tags.
- CDNs/edges, WAF policies, L4/L7 LBs, gateways, and ingress controllers.
- Target groups, backends, subnets/zones, SGs/NSGs, and routes.
- TLS termination points, certs, trust stores, and backend encryption.
- Health checks, autoscale groups, Kubernetes Services/Ingresses/Gateways.
- Side paths: IPv6, origin IPs, legacy LBs, private endpoints, VPNs/peering.

Because cloud IPs churn, anchor inventory on **control-plane resource IDs, tags, and policy attachments**, not static IP spreadsheets.

### Step 3 — Define security controls per hop

Example responsibility matrix:

| Hop | Owner | Control | How to verify |
|---|---|---|---|
| Internet → CDN | Edge/security | DDoS protection, WAF, request limits | Edge logs, blocked test probe |
| CDN → Public LB | Platform/network | Origin restrictions, TLS, allowed sources | Direct-to-origin denied |
| LB → App | Network/platform | SG/NSG, backend TLS, health checks | Allow/deny and TLS identity tests |
| App → Data | App/data/network | DB auth, network isolation, encryption | Unauthorized app path denied |
| Control plane | Cloud platform | Least-privilege IAM, approvals, auditing | Change audits and drift alerts |
| All hops | Observability/SOC | Request correlation, telemetry | End-to-end synthetic + logs |

**Verification criteria must test live behavior**, not "WAF exists" or "SG declared".

### Step 4 — Set resource caps

Define **body/header caps, rate/concurrency limits, timeouts, max connections, queuing, retries, and circuit breakers**, distinguishing:

- Global edge limits vs. post-auth per-user/tenant budgets.
- Health probes vs. user calls.
- Single HTTP calls triggering heavy CPU/DB operations.
- Request timeouts vs. idle connection and drain timeouts.
- Streaming/gRPC/WebSocket connections vs. per-stream concurrency.

Base numbers on **real load profiles and service capacity**, not arbitrary defaults.

### Step 5 — Infrastructure as Code and guardrails

Manage LBs, listeners, target pools, firewalls, WAF bindings, and logging via **reviewed IaC**. Add policy-as-code checks:

- Reject non-compliant public backend ingress.
- Require valid TLS policies/certs on public LBs.
- Require WAF attachments on mandatory public apps.
- Block secrets/private keys from unencrypted repos/state.
- Require owner, environment, classification, and ticket metadata.
- Track drift between live infrastructure and source of truth.

**`apply` succeeding does not prove security controls work.** Run end-to-end validation against real targets post-deploy.

### Step 6 — Phased rollout

1. Provision private backends; verify health/readiness and internal access.
2. Deploy internal/public listeners with proper certs and routing.
3. Enforce SGs/NSGs/firewalls and lock down side paths to the origin.
4. Attach WAF/DDoS/edge policies—start in count/log-only when appropriate.
5. Enable access/audit logs, metrics, alerts, request IDs, and retention.
6. Test from lab clients across AZs/regions, IPv4/IPv6, and differing permissions.
7. Shift traffic via canary while watching 4xx/5xx, health, and business metrics.
8. Verify failover, scaling, cert renewal, and rollback before full expansion.

### Step 7 — Rollback and incident readiness

Safe rollbacks revert **faulty WAF rules**, restore stable backend pools, or revert listener/SG edits. Never "roll back" by **opening entire backends to the Internet** when narrower fixes exist.

Runbooks must specify **approvers, pre/post state, log locations, alert thresholds, exact recovery procedures, and post-change verification**.

## 20. Safe testing in authorized cloud/lab environments

**Safety rule:** test strictly endpoints inside accounts or labs you own/administer. Never generate traffic floods, Internet scans, real DDoS tests, or exploit payloads against unauthorized targets. Managed cloud testing must follow provider and organizational rules.

### 20.1. Illustrative lab topology

~~~text
Public hostname:   app.lab.example
Public HTTPS LB:   listener TCP/443
WAF:               attached to public frontend
App backend:       private subnet, service port 8080
Health route:      GET /health
Admin endpoint:    private only
DB:                private, inaccessible directly from LB
Sources:
  Client A:        authorized test client
  Client B:        external/non-allowlisted test client

Illustrative addresses (documentation only):
  Client A:        198.51.100.10
  Client B:        203.0.113.20
  Backend:         192.0.2.50
~~~

`192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are RFC 5737 documentation blocks—never live cloud IPs. Replace hostnames with your administered lab addresses.

### 20.2. Allow/deny and resilience test matrix

| Test | Source → Target | Expected | Evidence |
|---|---|---|---|
| Valid HTTPS | Client A → public LB | Hostname-verified TLS, app responds cleanly | TLS check, access/app logs |
| Wrong hostname | Client A → frontend with unserved host | Safely rejected / default drop | Listener routing and logs |
| Direct backend | Client B → backend public/side path | Unreachable | Route/SG deny and inventory |
| LB to backend | LB → app port | Permitted per exact rule | Health/target logs |
| App → DB | Authorized app → DB | Permitted by identity | DB auth and network logs |
| LB → DB | LB → DB | Denied / no path | Firewall/service policies |
| Health check | Approved probe source → `/health` | Accurate target health state | Health metrics |
| WAF block sample | Lab client → approved test rule | Blocked at expected WAF hop | WAF rule ID/action log |
| WAF count mode | Lab client → count-mode rule | Logged without blocking | WAF action logs |
| Authentication | Anonymous → protected API | Denied; never bypassed via LB | App auth logs |
| Spoofed source header | Client sends forged XFF | Verified client IP stays accurate | Gateway/app logs |
| IPv6 | IPv6 client → AAAA hostname if supported | Parity with IPv4 policies | DNS, listener, firewall logs |
| Multi-AZ | Controlled disable of one test target | Traffic routes solely to healthy targets | Health and target logs |
| Certificate mismatch | Bad SNI/SAN on lab endpoint | Client TLS check fails cleanly | Client diagnostics |
| WAF/SG drift | Simulated staging edit | Drift alert and policy check fire | IaC policy, audits |
| Backend load | Bounded valid request burst | Minimal timeouts/queuing | p95 latency, backend metrics |

**Never test only positive paths.** An app may appear fully functional while leaking direct backend access. Security sign-off requires **both positive and negative tests**.

### 20.3. Safe HTTP/TLS inspection commands

These send a single request to an authorized lab hostname:

~~~bash
# Check status and headers from the lab frontend.
curl --head --max-time 10 https://app.lab.example/health

# Inspect TLS certificate and chain presented by the server.
# Use strictly with real lab DNS and endpoints.
openssl s_client \
  -connect app.lab.example:443 \
  -servername app.lab.example \
  -verify_hostname app.lab.example \
  -verify_return_error \
  < /dev/null
~~~

**Never disable TLS verification** to force a test to pass. When certificates fail, inspect hostname/SNI, chain, trust store, and system clock. Passing against one hostname does not prove all backends and regions are healthy.

### 20.4. Scoped DNS verification

~~~bash
# Read-only DNS lookup; sends zero application traffic.
nslookup app.lab.example

# Where dig is available:
dig app.lab.example A
dig app.lab.example AAAA
~~~

When both A and AAAA exist, evaluate **routing and security policies across both address families**. Absence of AAAA does not prove IPv6 isn't exposed elsewhere on another hostname or endpoint.

### 20.5. Never rely blindly on a single HTTP status code

| Status | Initial hypothesis | Verify further |
|---|---|---|
| **200/2xx** | Endpoint responded OK | Right backend, identity, route, and policy? |
| **301/302/308** | Redirect | Any open redirect or downgrade to HTTP? |
| **400** | Malformed request/headers | Which hop rejected; `Host`/SNI/framing? |
| **401/403** | AuthN/AuthZ or WAF deny | App auth logs or WAF action? |
| **404** | Missing route or default fallback | Misrouted to another service? |
| **413** | Payload exceeded cap | Edge, LB, gateway, or app cap? |
| **429** | Rate limited | Which policy/key; `Retry-After` present? |
| **502** | Bad Gateway | Upstream failed, TLS mismatch, backend drop? |
| **503** | Service unavailable | Unhealthy pool, dependency outage, quota, policy? |
| **504** | Gateway timeout | Slow upstream; which timeout fired? |

Applications themselves return these same codes; never blame every 403 on WAF or every 502 on the backend solely from status codes. Trace **per-hop logs** and correlation IDs.

### 20.6. Negative test for TLS/backend identity

In an isolated staging lab, present a **backend test cert with a mismatched SAN** and verify whether the LB rejects the backend connection when strict verification is required. Never run MitM interception or break live production certs for tests.

The goal is verifying **your platform's real backend identity validation**, beyond a checkbox labeled "Use HTTPS backend".

## 21. Troubleshooting cloud LBs and protection layers

~~~mermaid
flowchart TD
    A["App behind Cloud LB fails"] --> B{"Do DNS/Frontend and TLS work?"}
    B -->|No| C["DNS, public/private LB, listener, cert, SNI"]
    B -->|Yes| D{"Did WAF/edge block request?"}
    D -->|Yes| E["Check rule ID, mode, scope, false positive"]
    D -->|No| F{"Are backends healthy?"}
    F -->|No| G["Probe sources, readiness, routes, SGs/NSGs"]
    F -->|Yes| H{"Does LB connect and get backend response?"}
    H -->|No| I["Target port, backend TLS, timeouts, connections"]
    H -->|Yes| J["AuthN/AuthZ/app/DB/cost/limits"]
    C --> K["Retest via proper hostname/region"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

### 21.1. Cannot connect to frontend

Check DNS hostname, public vs. internal LB type, enabled listeners, routing, inbound SGs/NSGs, HTTP vs. HTTPS, certificate chain, and deployment state. If an Internet client fails against an **internal** LB, that is policy working—not downtime.

### 21.2. LB listener is up yet backends stay unhealthy

Verify:

- Backend process listens on expected IP/port/protocol.
- Health path, expected status code, and matcher align with the app.
- SGs/NSGs/firewalls allow **health-checker sources**.
- Health routes do not demand login or specific `Host` headers probes omit.
- Backend dependencies and readiness pass cleanly.
- No AZ/region lacks routes, DNS, or secrets.

**Never open backends to the entire Internet** just to make health checks pass.

### 21.3. TLS failures on frontend or backend

Frontend: wrong cert/SAN/SNI, expired cert, missing intermediates, or incompatible TLS policy. Backend: LB untrusted CA, hostname mismatch, wrong client cert, protocol mismatch, or security block. Both can fail simultaneously on **two distinct TLS edges**.

### 21.4. Surge of HTTP 403 after enabling WAF

Inspect WAF rule IDs and actions; distinguish **block/challenge/count**, payloads, routes, caller identities, and policy timestamps. Tune rules **narrowly and verify**, rather than disabling WAF wholesale or allowlisting a customer NAT IP.

### 21.5. Sudden spike in HTTP 502/503/504

Check **healthy target counts, target connection errors, upstream latency, backend logs, autoscaling, and deploy timelines**. 502 often signals protocol/TLS mismatch or target reset; 503 signals zero healthy targets or saturation; 504 usually points to upstream timeouts. **Exact meanings vary by proxy/provider**, so check specific logs.

### 21.6. App works yet backends receive direct traffic

Treat as a **segmentation incident**. Audit public IPs, secondary listeners, IPv6, stale DNS, Kubernetes `NodePort`/extra Services, SGs/NSGs, peering/VPNs, and routes. Close unauthorized paths carefully to protect live prod, and re-verify WAF coverage on the main flow.

### 21.7. Latency rises while WAF/DDoS/rate limits run

Measure **edge latency, LB processing time, target time, queuing/concurrency, and DB latency**. WAF is not automatically to blame; cache misses, autoscale lag, or slow DB queries look identical at high level. Align deploy timestamps and per-hop metrics before editing policies.

### 21.8. Only one AZ or node fails

Check target registration, route/security policies, TLS certs, container versions, health endpoints, and AZ deploy state. While WAF sits on shared frontends, **secondary ingress paths or backup stacks** may lack matching policies. Verify exact attachment points rather than guessing from backend AZs.

### 21.9. Zero WAF logs while clients still connect

Possible causes: WAF unattached, logging mode off, broken log pipeline, bypass path, or uninspected route. Inspect the **real data path**, attachment/action state, metrics, and log delivery health. Never assume "no attacks" from empty WAF logs.

## 22. Comprehensive scenario: Multi-region public API with LB, WAF, and private backends

### 22.1. Context

An organization operates **Orders API** in the cloud serving web and mobile apps:

- Public DNS hostname **`orders.lab.example`**.
- Edge CDN/WAF.
- Regional HTTPS L7 LB in **Region A**.
- Two app backend pools in **AZ A** and **AZ B**.
- Private DB, reporting worker, and internal API.
- Identity via OAuth/OIDC plus partner API keys.
- Standby cluster in **Region B**.

Initial state:

~~~text
Internet -> CDN/WAF -> Public HTTPS LB -> App targets -> DB
                         |
                         +--> /api/orders
                         +--> /api/reports
                         +--> /admin   (intended private)

Observed issues:
  1. App VM in AZ B holds a public IP and open port 8080.
  2. Edge WAF is set to Count while ops believes it is in Block mode.
  3. LB -> App uses HTTPS yet backend SAN verification is unknown.
  4. API rate limits track remote socket IP at the App—mostly LB IP.
  5. Health probes fail after tightening SGs.
  6. Region B lacks full policy parity and audit logs.
~~~

### 22.2. Gap analysis

| Issue | Risk | Architectural fix |
|---|---|---|
| AZ B VM has public IP / port 8080 | Callers bypass WAF and LB | Remove unnecessary public path; keep targets private with scoped ingress |
| WAF Count mistaken for Block | Matching payloads pass through | Verify WAF mode; canary then switch critical rules to Block |
| Backend HTTPS without confirmed validation | Encryption lacks target identity assurance | Verify backend cert trust/SAN; add mTLS/proxy if required |
| Rate limiter sees only LB IP | All users share one bucket or face false blocks | Define trusted proxy chain and post-auth identity budgets |
| Health probes blocked | Healthy targets dropped from pool | Allow exact provider probe sources while keeping backends private |
| Region B lacks WAF/audits | Failover drops security posture | Run IaC parity checks, audits, certs, and WAF bindings pre-DR |
| `/admin` exposed on public listener | Public admin surface | Move behind internal LB / identity-aware admin access with strict authZ |

### 22.3. Improved architecture diagram

~~~mermaid
flowchart LR
    C["Clients"] --> EDGE["CDN + WAF block policy<br/>DDoS mitigation"]
    EDGE --> LB["HTTPS Public L7 LB"]
    LB --> APP["Private app targets<br/>AZ A + AZ B"]
    APP --> DB["Private DB"]
    ADMIN["Approved admins + IdP / VPN"] --> ILB["Internal LB"]
    ILB --> MGMT["Admin service"]
    AUDIT["Audit / SIEM"] -. "Edge + LB + App + IAM logs" .-> LB
    AUDIT -. "Policy/config monitoring" .-> ILB
    B["Region B DR"] -. "Equivalent ingress/security policy" .-> EDGE
~~~

This is a general architectural proposal, not a commitment to a single DR product or global routing mode. Regional failover, private endpoints, and health monitors have provider-specific components.

### 22.4. Pre-production verification matrix

1. **Valid clients** reach Orders API via public hostname with verified TLS and app authorization.
2. **Unauthorized clients** cannot read/write another tenant's orders even after passing WAF.
3. **Internet direct-to-backend probes** fail across IPv4, IPv6, and alternate ports.
4. **Approved WAF test probes** trigger matching Block rules in scope.
5. **Forged external XFF headers** never override verified client identity at gateway/app.
6. **Health probes** succeed; an intentionally unhealthy target leaves the pool cleanly.
7. **Mismatched backend cert SAN** in lab is rejected when policy enforces backend identity.
8. **`/admin`** is unreachable publicly; via internal paths it still requires identity and authorization.
9. **Region B** demonstrates matching security baselines and telemetry during DR tests.
10. **Controlled target removal** avoids silent duplicate execution of non-idempotent requests.
11. **Large/expensive calls** stay bounded by body, cost, and concurrency caps.
12. **Logs** correlate edge requests, WAF actions, LB status, and application traces.

## 23. Self-check questions

### 23.1. Questions

1. What is the key difference between an **L4 LB** and an **L7 HTTP LB** when attaching a WAF?
2. Is an **internal LB** automatically safe when its VPC connects to branches over VPN?
3. Why can a CDN with WAF still fail to protect an app whose origin is public?
4. With TLS termination at the LB and HTTP to backends, is "end-to-end encryption" accurate?
5. Does HTTPS to the backend prove the LB verifies the backend certificate?
6. Why must `Host` and SNI be evaluated separately in multi-tenant virtual hosting?
7. Does a WAF in **Count** mode block matching requests?
8. Why does a **WAF inspection cap** differ from a **hard body cap**?
9. If the app sees the LB IP as remote peer, what breaks in IP-based rate limiting?
10. Why shouldn't you blindly extract the first IP in `X-Forwarded-For`?
11. When health probes are blocked by a firewall, how does the LB respond?
12. Why shouldn't app readiness rely solely on a TCP connect check?
13. Does a multi-AZ LB guarantee the DB and IdP stay highly available?
14. When adding CDN caching, what prevents cross-tenant response leaks?
15. Does Kubernetes `Service: LoadBalancer` automatically attach WAF and `NetworkPolicy`?
16. Does an SG/NSG rule permitting LB → app replace per-user authorization?
17. Why check **IPv6 alternate paths** even after locking down IPv4 on an origin?
18. If a client sees HTTP 503, does that immediately prove WAF blocked it?
19. Why isolate `/admin` routes instead of hosting them on the main public listener?
20. Can adding backend VMs mitigate an upstream volumetric DDoS flood?
21. Why test **WAF and IAM parity** in DR Region B rather than just DNS failover?
22. During an origin bypass incident, what two primary pieces of evidence should you look for?

### 23.2. Suggested answers

**(1)** L4 operates on connections/transport without parsing HTTP; WAF requires an L7 hop inspecting decrypted HTTP. **(2)** No: internal LBs remain reachable from routed/peered/VPN sources unless scoped. **(3)** Clients hit the origin directly, skirting the WAF. **(4)** No, because LB→backend carries plaintext HTTP. **(5)** No; check backend trust validation and hostname checks on that specific product.

**(6)** SNI selects TLS identity while HTTP `Host`/`:authority` drives HTTP routing; mismatches can serve wrong certs or routes. **(7)** Count generally logs without blocking on that rule. **(8)** Inspection caps limit analyzed bytes; hard caps limit total accepted body size. **(9)** Users merge into one bucket, causing false blocks or skewed enforcement. **(10)** Headers can hold client-injected prefixes; parse using a verified trusted proxy chain.

**(11)** Targets flip unhealthy, halting traffic and causing outages. **(12)** Processes can open TCP sockets before auth, routes, or dependencies initialize. **(13)** No; shared dependencies can still be single points of failure. **(14)** Partition cache keys by user/tenant alongside `Cache-Control`, `Authorization`, and cookies. **(15)** No; controllers, cloud integrations, and policies require explicit setup. **(16)** No; SGs/NSGs filter network flows while apps still verify identity and permissions.

**(17)** IPv4 rules do not stop IPv6 paths. **(18)** No; 503 often stems from unhealthy pools, outages, capacity, or app faults. **(19)** Admin endpoints demand stronger trust/identity and rarely belong on public listeners. **(20)** No; upstream/edge scrubbing is required ahead of saturated links. **(21)** Region B may have drifted ingress routes, certs, WAF rules, secrets, or logging. **(22)** Proof that direct traffic reaches the backend plus SG/NSG/route/target configs missing the required deny.

## 24. Common misconceptions

| Misconception | Reality |
|---|---|
| "A cloud LB blocks all DDoS automatically." | Depends on attack type, provider tier, and backend design. |
| "An L4 LB applies WAF to HTTP bodies like L7." | Passthrough provides no HTTP payload inspection. |
| "Internal LBs need no authentication." | Internal paths still bridge trust domains and compromised workloads. |
| "Managed services pre-configure safe WAF, IAM, and TLS." | Configuration remains customer responsibility under shared responsibility. |
| "Attaching WAF to one LB protects every hostname/ingress." | Verify attachments, listeners, regions, resources, and alternate routes. |
| "WAF Count mode blocks attacks." | Count only logs per mode semantics; Block enforces. |
| "WAF reading 16 KiB means larger bodies are blocked." | Inspection cap differs from hard reject cap; check overflow handling. |
| "A public backend behind WAF is safe." | Direct-to-origin paths bypass WAF unless blocked. |
| "HTTPS LB → HTTPS backend guarantees backend auth." | Verify chains, SANs/identities, and backend TLS enforcement. |
| "Backend remote peer is always the client IP." | Often an edge, LB, proxy, or NAT. |
| "`X-Forwarded-For` is trusted client identity." | Requires trusted proxy scrubbing; IP never equals user identity. |
| "HTTP `Host` proves tenant permission." | `Host` is untrusted input needing validation and AuthZ. |
| "Healthy TCP port means healthy application." | Readiness and synthetics require real app/dependency checks. |
| "LB stickiness cookies equal login sessions." | Affinity cookies steer routing, never replacing auth sessions. |
| "Multi-AZ LB makes all dependencies HA." | Databases, secrets, IdPs, caches, and quota stores can still fail. |
| "DNS TTL guarantees instant cutover." | Resolvers, client caches, and persistent sockets delay switches. |
| "Kubernetes `Service: LoadBalancer` is always private." | Scope depends on controller defaults and cloud annotations. |
| "Kubernetes `NetworkPolicy` replaces SGs/NSGs and WAF." | Each enforces at a distinct layer. |
| "No WAF logs means zero attacks." | May reflect missing attachment, broken pipeline, or bypasses. |
| "HTTP 403 is always WAF; 502 is always app." | Any hop can emit codes; trace logs with request IDs. |
| "Locking down IPv4 secures origin against IPv6." | IPv6 maintains separate routing, firewalls, and listeners. |
| "Opening backends wide fixes health checks safely." | Permit exact documented probe ranges instead. |
| "Infinite autoscaling replaces DDoS defense." | Uplinks, quotas, budgets, and DB pools remain bounded. |

## 25. Cloud LB and protection layers acceptance checklist

| Item | Acceptance question | Expected evidence |
|---|---|---|
| Public/private scope | Which LBs are Internet-facing and why? | Frontend/listener inventory and approvals |
| LB type | Does L4/L7 match protocol and WAF needs? | Traffic path diagrams and tests |
| Frontend TLS | Do clients validate hostname, chain, and TLS policy? | TLS validation outputs and cert inventory |
| Backend TLS | Is backend leg encrypted and identity-verified? | Negative backend identity tests |
| WAF attachment | Bound to right resources/regions in Block mode? | Rule IDs, test events, WAF logs |
| DDoS defense | Are upstream mitigation and runbooks ready? | Provider/config docs and tabletop exercises |
| Origin lock-down | Zero direct public paths to origin? | IPv4/IPv6 negative tests, SGs/NSGs/routes |
| Source IP chain | Is verified client IP immune to XFF spoofing? | Ingress configs and log comparisons |
| Host/SNI | Do invalid hostnames avoid admin/other tenants? | Listener/default-route tests |
| Backend segmentation | Allowed strictly from LB/gateway/probes? | SGs/NSGs/`NetworkPolicy` and deny logs |
| Data isolation | Cannot reach DB directly from LB needlessly? | Network/DB authZ tests |
| Health checks | Exact probe sources, lightweight path, accurate readiness? | Health logs and controlled outage tests |
| HA | Target/AZ failure handled cleanly? | Draining/failover tests and metrics |
| DR region | WAF, TLS, IAM, origin ACL, and log parity? | Region B parity validation |
| Kubernetes ingress | No NodePort/Service/side-ingress bypasses? | Controller inventory and policy tests |
| Rate/resource limits | RPS, cost, body, concurrency, timeout caps set? | Boundary tests and backend utilization |
| Logs | Separates edge, LB, target, WAF, and app errors? | Correlated request IDs and SIEM dashboards |
| IAM / control plane | Least privilege for LB/WAF/SG edits with audits? | Role reviews and change logs |
| Privacy | Credentials/tokens/sensitive payloads excluded from logs? | Data handling review and retention policy |
| Rollback | Versioned policies, owners, recovery triggers ready? | Approved runbooks and canary results |

**Acceptance principle:** never mark PASS merely because a toggle is active in the control plane. Prove **valid requests follow intended routes** and **unauthorized requests stop at the right boundaries**, corroborating logs, metrics, and backend states.

## 26. Summary

**Cloud load balancers** provide entry points and traffic distribution for cloud services, yet are only **one piece of a network security architecture**. Keeping applications both available and secure requires defining **L4 vs. L7, public vs. private, TLS termination hops, WAF/DDoS placement, permitted backend callers, and control-plane protections**.

Key points:

- **CDNs/WAFs and DDoS mitigation** harden the edge without replacing API authorization or backend resource caps.
- **Origin isolation** is foundational: backends must never expose WAF-bypass paths via public IPs, IPv6, legacy listeners, or extra Kubernetes Services.
- **Both TLS hops** require independent verification; backend encryption alone is incomplete without backend identity checks.
- **Client IP, `Host`, and XFF** are never trusted identities on their own; normalize across trusted proxy chains and authorize by verified identity.
- **SGs/NSGs/firewalls, `NetworkPolicy`, and IAM** enforce across distinct layers that reinforce each other.
- **Health checks, draining, multi-AZ/DR, logging, and resource caps** belong directly to operational security, not solely performance.
- Policies must be validated with **allow/deny tests, negative probes, failure drills, and log correlation** after every material change.

Within **SECURITY_NETWORK_SECURITY**, this lesson ties **segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless, connection auth, and cloud defense** into a cohesive **defense-in-depth** architecture—focused not on stacking product icons, but on **precise enforcement points, clear trust boundaries, least privilege, and verifiable operational evidence**.

### References and further reading

- **AWS Elastic Load Balancing Documentation:** Application Load Balancer, Network Load Balancer, Gateway Load Balancer, listeners, target groups, health checks, and security.
- **AWS WAF and AWS Shield Documentation:** WAF policy associations, rate-based rules, DDoS protection, and support boundaries.
- **Microsoft Azure Load Balancer, Application Gateway, and Azure Front Door Documentation:** L4/L7 balancing, WAF, network security, health probes, and edge setups.
- **Google Cloud Load Balancing and Cloud Armor Documentation:** application/network LB modes, health checks, edge security policies, and deployment models.
- **Kubernetes Documentation — Service, Ingress, Gateway API, and NetworkPolicy:** API scopes and network/access enforcement mechanisms.
- **RFC 9110 — HTTP Semantics:** Host/authority semantics, HTTP status codes, and request/response rules.
- **RFC 9112 / RFC 9113 / RFC 9114:** HTTP/1.1, HTTP/2, and HTTP/3 framing and protocol semantics.
- **RFC 7239 — Forwarded HTTP Extension:** proxy forwarding metadata (not inherently trusted).
- **RFC 8446 — TLS 1.3:** transport channel security, handshakes, and properties like early data.
- **RFC 5280 — PKIX X.509 Certificate and CRL Profile:** certificate chains and trust verification.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** ranges reserved for examples and labs.
- **NIST SP 800-207 — Zero Trust Architecture:** resource-focused authN/authZ and boundaries.
- **OWASP API Security Top 10 (2023):** authorization risks, resource protection, and API configuration.
- **OWASP HTTP Request Smuggling / File Upload / Denial of Service Cheat Sheets:** HTTP framing, upload safety, and application resource controls.
- **Active provider/controller documentation:** verify exact WAF attachment behavior, backend TLS, IPv6, rate limits, quotas, log fields, and pricing per region/version.
