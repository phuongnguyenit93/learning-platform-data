# Choosing CLB, ALB, and NLB on Alibaba Cloud

## 1. Objectives and Context

In the **DNS and Load Balancing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners need to choose the right traffic entry point for applications on Alibaba Cloud. Those applications may run on ECS, containers (ACK), serverless, or backends using TCP/UDP protocols. Simply adding more servers is not enough to achieve availability: you also need traffic distribution, failed backend detection, connection protection, and a stable endpoint for users.

The **Server Load Balancer (SLB)** service family consists of three products:

- **Application Load Balancer (ALB):** **Layer 7 (L7)** load balancer for HTTP, HTTPS, and supported application protocols; strong at routing based on request content.
- **Network Load Balancer (NLB):** **Layer 4 (L4)** load balancer for TCP, UDP, and TLS offloading via TCPSSL; suited for high connection volumes or non-HTTP protocols.
- **Classic Load Balancer (CLB):** traditional load balancing product supporting TCP, UDP, HTTP, and HTTPS, with L4 and basic L7 capabilities; typically maintained for legacy applications or when evaluating migration.

After this lesson, you can:

1. Explain the differences between L4 and L7 load balancing, and the components: listeners, server groups, and health checks.
2. Choose CLB, ALB, or NLB based on protocol, routing, TLS, backend type, availability, and performance.
3. Design DNS/CNAME, health checks, security, and multi-Availability Zone (AZ) deployments.
4. Analyze the impact of TLS termination, backend connectivity, client IP addresses, and Proxy Protocol.
5. Build a requirements matrix for web/API, TCP/IoT, UDP, Kubernetes, and existing CLB systems.
6. Plan safe testing and migration with monitoring and cost control.

Examples are **instructional samples**, not ready-to-use production configurations. Specific features also depend on **region, edition, listener/server group types, and availability at the time**; consult official documentation when deploying.

## 2. Layer 4 and Layer 7 Solve Two Different Problems

**Layer 4** primarily operates on transport protocols, IP addresses, ports, and TCP/UDP connection states. It can distribute connections across multiple servers without inspecting HTTP paths or cookies. This is the core focus of **NLB**.

**Layer 7** understands HTTP structure: hostname, URL path, headers, and certain request attributes. It can send `/api/*` to one backend group and `/static/*` to another, perform redirects, or rewrite headers where supported. This is the core focus of **ALB**.

Suppose a website receives two requests:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.com

GET /static/logo.png HTTP/1.1
Host: shop.example.com
~~~

ALB can route by path or host. NLB can forward TCP/443 to a reverse proxy/backend, but **cannot select a server group based on `/api/orders` or `/static/logo.png`**.

**Note:** A service using TCP/443 is not necessarily HTTP. It might be a binary protocol over TLS. Conversely, NLB's ability to serve a website over TCP does not mean it has ALB's HTTP processing capabilities.

| Question | If L7 is needed | If L4 is needed |
| --- | --- | --- |
| What are decisions based on? | HTTP Host, path, headers, query, or supported app rules | Protocol, port, IP, connections, and scheduling algorithms |
| What are the primary clients? | Browsers, mobile APIs, HTTP microservices | IoT devices, TCP clients, games/UDP, custom TCP |
| Need rewrite/redirect? | Evaluate ALB and edition | NLB does not handle HTTP routing/rewrite |
| Need to carry a custom TCP/UDP protocol? | ALB is not the default choice | Evaluate NLB |

## 3. Components of a Load Balancer

| Component | Function | Example |
| --- | --- | --- |
| **Instance** | LB resource in Alibaba Cloud | Production website ALB |
| **Network type** | Internet-facing or internal-facing | Public website or private API inside VPC |
| **Listener** | Accepts protocol/port | HTTPS/443, TCP/1883, UDP/5000 |
| **Forwarding rule** | Selects target group based on supported conditions | Host `shop.example.com`, path `/api/*` |
| **Server group** | Set of backends and associated health check | Group of ECS instances running API |
| **Backend** | ECS, IP, or product-supported target type | ECS private IP:8080 |
| **Health check** | Detects whether a backend can receive traffic | `GET /health/ready` or TCP connect |
| **DNS record** | Points organization hostname to LB endpoint | CNAME for `api.example.com` |
| **Security controls** | Restricts sources, ports, TLS, and access permissions | Security Group, ACL, WAF, authentication |

Diagram using ALB for web and API:

~~~mermaid
flowchart TD
    U["Browser"] --> DNS["DNS shop.example.com"]
    DNS --> ALB["ALB HTTPS listener :443"]
    ALB --> Rule{"Host / path"}
    Rule -->|"/api/*"| API["API server group"]
    Rule -->|"/static/*"| WEB["Web server group"]
    API --> A["ECS A in AZ-1"]
    API --> B["ECS B in AZ-2"]
    WEB --> C["Web Backend"]
~~~

Diagram using NLB for devices:

~~~mermaid
flowchart LR
    Client["TCP/UDP Devices"] --> NLB["NLB Layer 4"]
    NLB --> SG["Server group"]
    SG --> GW1["Gateway A"]
    SG --> GW2["Gateway B"]
~~~

**DNS picks the endpoint; the load balancer picks the backend.** Standard DNS does not inspect HTTP paths to choose specific ECS instances; routing inside an LB does not replace domain name resolution.

## 4. ALB: Preferred for Websites, APIs, and HTTP Ingress

**Application Load Balancer** handles **HTTP, HTTPS, and QUIC** traffic on supported listeners. It provides L7 routing, TLS offloading, and integration with the cloud-native ecosystem. Alibaba Cloud positions ALB as the official Ingress component suited for Kubernetes/ACK applications.

### 4.1. When Does ALB Make Sense?

- Websites requiring routing by hostname or path: `/api/*`, `/admin/*`, `/web/*`.
- APIs with multiple backend groups sharing a hostname, needing HTTP→HTTPS redirects, rewrites, or advanced HTTP conditions.
- Applications needing centralized frontend certificates, HTTPS/TLS policies, and WAF integration per edition.
- gRPC/HTTP2, WebSocket, SSE, or QUIC systems with supported listeners/editions.
- Kubernetes Ingress needing HTTP routing management without self-operating an external reverse proxy.
- Requiring observability into HTTP codes, latency, backend health, and request volume at the application layer.

Example rule matrix:

| ALB condition | Server group | Meaning |
| --- | --- | --- |
| Host `shop.example.com` and path `/api/*` | `api-backends` | API independent of frontend |
| Host `shop.example.com` and path `/catalog/*` | `catalog-backends` | Catalog module |
| Host `admin.example.com` and path `/*` | `admin-backends` | Dedicated backoffice |
| No rule match | `default-backends` | Verified default handling |

Do not assume every advanced condition exists in every ALB edition. Rules by cookie, query string, method, or source IP must be checked against the product version and corresponding edition feature table.

### 4.2. What Editions Does ALB Have?

Per 2026 Alibaba Cloud documentation, ALB editions described include **Basic**, **Standard**, **WAF-enabled**, and **Extensible**; offerings may vary by time or region.

| Requirement | What to verify |
| --- | --- |
| Basic Host/Path routing | Does the current edition support those exact rules? |
| Query/cookie/method and complex conditions | Which edition is needed, and what are rule limits? |
| Integrated WAF | Is a suitable edition/WAF 3.0 available and how is it billed? |
| gRPC, QUIC, HTTP/3, WebSocket | Are listener/backend protocols supported in this edition? |
| Advanced auth or extensions | Capabilities and dependencies of Extensible edition or corresponding features |

Do not pick the highest edition out of habit. Document the exact features needed first and then select the edition, as feature differences impact both security and cost.

### 4.3. Frontend TLS and Backend Protocol Are Two Separate Decisions

A common setup:

~~~text
Browser -- HTTPS/TLS :443 --> ALB -- HTTP :8080 --> ECS API
~~~

TLS terminates at ALB (**TLS termination/offloading**). That does not automatically encrypt the ALB→ECS segment. If encryption to the backend is required, choose HTTPS backend protocol if supported by the edition/server group, manage certificates, and verify mutual handshakes.

For gRPC, verify whether the HTTPS listener has HTTP/2 enabled and whether the gRPC backend protocol is supported by the edition/server group. For instance, current docs note that **ALB Extensible Edition does not support certain backend protocols/QUIC supported by other editions**; never infer from an edition's name that all features are included.

### 4.4. ALB with ACK and Serverless

In ACK, Ingress/controllers can create or manage ALB configurations based on integration capabilities. Distinguish **Ingress rules** (Kubernetes intent), **ALB listeners/forwarding rules** (actual configuration), and **backend services/pods** (applications receiving requests).

For Function Compute or serverless services, compatible server group and listener types must be verified. Do not assume every function can serve as a backend for every listener.

## 5. NLB: Preferred for TCP/UDP and High Connection Volumes

**Network Load Balancer** provides Layer 4 forwarding for **TCP**, **UDP**, and **TCPSSL** listeners. It is optimized for high concurrent connections, TCP/UDP traffic, and elastic scaling with load, without using HTTP paths to select backends.

### 5.1. Prominent Scenarios

- IoT/MQTT gateways with many long-lived TCP sessions.
- UDP services such as gaming, voice, or appropriately designed datagram protocols.
- Data transfer systems or custom binary TCP protocols.
- Needing TLS offloading for TCP via a TCPSSL listener.
- Backend IPs with valid network paths, including supported hybrid or cross-region cases.
- Needing high new-connection rates, all-port listening, or specialized L4 features where supported by listener type/region.

NLB can handle very large scale per product docs, but advertised concurrency or bandwidth numbers **are not performance SLAs for every instance/workload**. Check quotas and load-test on a realistic model.

### 5.2. TCP, UDP, and TCPSSL Listeners

| Listener | Function | Example |
| --- | --- | --- |
| TCP | Layer 4 TCP load balancing | MQTT/TCP or custom sockets |
| UDP | Forwards UDP packets per supported features | Game gateway or UDP telemetry |
| TCPSSL | Offloads frontend TLS for TCP | Encrypted TCP connections client→NLB |

NLB TCPSSL **differs from ALB HTTPS**: both handle TLS, yet NLB does not inspect HTTP content to route by URI/cookie. When using TCPSSL offloading, the **NLB→backend** leg can be plaintext per configuration; end-to-end encryption must be designed separately using supported features.

### 5.3. Client IP Preservation and Proxy Protocol v2

Some applications need the real client IP for logging or access control. The IP seen by the backend depends on the listener, server group, and network path.

Per NLB documentation:

- **Client IP Preservation** can retain the source IP when the server group type/path is supported.
- **Proxy Protocol v2** passes client metadata when configuration requires it, such as with TCPSSL, IP-type targets, or IPv6 clients connecting to IPv4 backends.
- The backend or a proxy in front of the backend must **be able to parse Proxy Protocol v2**. Otherwise, the PROXY header will corrupt application data and break connections.

Example:

~~~text
Client 198.51.100.42:43000
    -> NLB TCP listener
    -> TCP Gateway 10.20.30.11:1883

Backend needs the real IP:
- Use Client IP Preservation when supported.
- Or enable Proxy Protocol v2 if the backend is compatible.
~~~

Illustrative IPs are not real system addresses. Never enable Proxy Protocol just to "increase security" when the broker, database, or application cannot understand this header format.

### 5.4. IP-Type Backends Do Not Create Cross-Network Connectivity Automatically

If an NLB server group uses IP targets in a remote network, a path via VPC, CEN/Transit Router, VPN, or Express Connect is still required. Verify routes, return paths, Security Groups/firewalls, health check reachability, latency, and data transfer costs.

Being able to enter an IP into the target field does not prove NLB can reach that IP. For multi-region workloads, check supported remote backend IP types and routing capabilities.

## 6. CLB: Understanding Its Role and Roadmap

**Classic Load Balancer** supports **TCP, UDP, HTTP, and HTTPS** listeners and basic L4/L7 load balancing features. It can remain a valid component in stable legacy systems, especially when ECS apps do not need advanced HTTP routing.

CLB is worth evaluating when:

- Maintaining an existing CLB-based system with suitable monitoring, runbooks, and SLAs.
- Simple applications have no new requirements for L7 routing, TCPSSL, cloud-native Ingress, or massive connection scale.
- Preserving compatibility while planning migration, benchmarking, and change approvals.

However, current Alibaba Cloud documentation recommends considering **ALB or NLB** for multi-AZ scenarios and higher feature/elasticity needs. Some CLB purchasing policies by specification and billing have also changed. Do not assume an existing CLB configuration can be newly purchased under identical terms or specs.

### 6.1. CLB HTTP Is Not Equivalent to ALB HTTP

CLB offers basic L7, whereas ALB provides rich content-based routing and dedicated cloud-native integrations. If you need HTTP header/cookie/query rules, integrated WAF, or modern Kubernetes Ingress, review ALB edition docs rather than assuming CLB suffices.

### 6.2. Choosing a CLB Upgrade Path by Need

| Existing system | New requirement | Product to evaluate |
| --- | --- | --- |
| Basic CLB HTTPS | Hostname/path routing, complex HTTP rules | ALB |
| CLB TCP | High concurrent connections, TCPSSL, or IP backends | NLB |
| CLB UDP | Higher elasticity, new L4 features | NLB |
| Stable CLB, no new requirements | Keep running and minimize churn | Maintain CLB under control, review periodically |

Migrating CLB→ALB/NLB is not just renaming. Listeners, server groups, DNS/IPs, TLS, sessions, health checks, logs, quotas, and billing can differ substantially.

## 7. Practical Comparison Table

| Criterion | CLB | ALB | NLB |
| --- | --- | --- | --- |
| Role | Legacy L4 + basic L7 | Advanced L7 HTTP | Elastic L4 TCP/UDP |
| Primary listeners | TCP/UDP/HTTP/HTTPS | HTTP/HTTPS/QUIC | TCP/UDP/TCPSSL |
| Host/Path routing | Some basic capabilities | **Standout** | Not based on HTTP content |
| Header/Cookie/Query routing | More limited than ALB | Per edition | No |
| Custom raw TCP | Yes | Not the target use case | **Well-suited** |
| UDP | Yes | Not a general UDP listener | **Well-suited** |
| TLS offloading | HTTPS | HTTPS/QUIC per features | TCPSSL per features |
| Cloud-native HTTP Ingress | More limited | **Preferred** | Suited for L4 services, does not replace L7 |
| Cross-network IP backends | Per CLB support | Per server group/remote IP | IP-type target per support |
| Source IP at backend | Per listener and headers | Per HTTP proxy headers | Preservation / Proxy Protocol v2 |
| Health checks | Yes | Yes, rich L7 options | TCP/HTTP/UDP per group |
| HA/scale | Within CLB limits | Elastic, multi-AZ | Elastic, multi-AZ |
| HTTP/WAF controls | Basic | Integrated/edition-appropriate | Requires another L7 layer if HTTP processing is needed |
| Positioning | Existing legacy systems | Web/API/HTTP routing | TCP/UDP/IoT/long-lived connections |

**This table is for guidance**, not a certification of features in every region/edition. When making real decisions, verify current service versions and server group/attachment capabilities.

## 8. Product Selection Workflow

~~~mermaid
flowchart TD
    Start["Identify actual protocol"] --> A{"Need HTTP Host/Path/Header routing,\nWAF, or L7 Ingress?"}
    A -->|Yes| ALB["Evaluate ALB and edition"]
    A -->|No| B{"Need custom TCP/UDP,\nhigh connections, or specialized L4?"}
    B -->|Yes| NLB["Evaluate NLB listeners/server groups"]
    B -->|No| C{"Maintaining a stable CLB?"}
    C -->|Yes| CLB["Keep CLB with a review plan"]
    C -->|No| Review["Clarify protocols and constraints"]
    ALB --> Checks["Verify region, HA, TLS, DNS, quotas, cost"]
    NLB --> Checks
    CLB --> Checks
    Review --> Checks
~~~

Questions to answer before creating an instance:

1. **Protocol:** HTTP(S), gRPC, QUIC, TCP, or UDP?
2. **Routing rules:** Are host/path/header/cookie rules needed?
3. **TLS:** How are Client→LB and LB→backend encrypted?
4. **Backend:** ECS, ACK, Function Compute, on-premises IP, or another target type?
5. **Traffic:** QPS, CPS, concurrent connections, throughput, long-lived sessions?
6. **Client IP:** Do you need `X-Forwarded-For`, Client IP Preservation, or Proxy Protocol?
7. **Endpoint:** Internet-facing, internal-facing, private DNS, and multi-AZ?
8. **Operations:** Monitoring, health checks, cost, deployment, and rollback?

Do not pick NLB simply because of high advertised concurrency numbers, or pick ALB simply because the word "Application" sounds like it covers every app.

## 9. DNS: Hostname, CNAME, and Access Path

In production applications, users should access **a domain owned and managed by your organization**. DNS resolves the domain to the LB endpoint, and the LB selects backends via listeners/rules.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant D as DNS Resolver
    participant L as ALB / NLB
    participant B as Backend
    C->>D: Resolve api.example.com
    D-->>C: DNS response per config
    C->>L: Connect to endpoint
    L->>B: Forward per listener and routing
    B-->>L: Response
    L-->>C: Response
~~~

### 9.1. New ALB/NLB and CNAME

Per Alibaba Cloud documentation updated in 2026, **new ALB/NLB instances have DNS names intended as CNAME targets**, and users **should not access the service-assigned DNS name directly**. Direct access may be rejected or redirected depending on protection mechanisms.

**Illustrative** record example; replace targets with Console values:

~~~dns
api.example.com.   300   IN   CNAME   alb-xxxx.alb.aliyuncsslb.com.
tcp.example.com.   300   IN   CNAME   nlb-xxxx.nlb.aliyuncsslb.com.
~~~

The names `alb-xxxx` and `nlb-xxxx` are placeholders. Some DNS providers do not support standard CNAMEs at the **zone apex**; check alias/flattening features when using the root domain.

### 9.2. Public DNS and Private DNS

Public websites can use Internet-facing ALB/NLB and public DNS. APIs used inside a VPC should consider internal-facing LBs and private DNS/PrivateZone per supported network configs.

A domain resolving to a private IP **does not automatically create routes** across VPCs, regions, or on-premises. Network connectivity, routes, SG/ACL, and responsive backends are still required.

### 9.3. TTL, Caching, and Failover

**TTL** is DNS cache info, not a guarantee that every client switches endpoints right when TTL ends. Resolvers, OSes, and connection pools can cache data or hold TCP sessions longer.

When migrating traffic CLB→ALB/NLB, configure the new hostname first, consider lowering TTL early, monitor clients still hitting the old path, and keep rollback ready. Never assume swapping a CNAME instantly terminates existing TCP sessions.

### 9.4. Host, SNI, and Certificates

HTTPS clients require a valid certificate for **the hostname they access**. Testing directly via IP or LB-assigned DNS name may fail to send the right HTTP Host and TLS SNI; certificate/routing errors in that case do not prove backends are broken. Always test using the configured custom domain.

## 10. Health Checks, Backend Readiness, and Failure Handling

Health checks determine which backends are eligible to receive traffic. This is a check within configured bounds, **not** a guarantee the app passes every external dependency.

| Method | What it checks | Key consideration |
| --- | --- | --- |
| TCP | Whether port accepts connection setup | App may open the port while business logic is failing |
| HTTP | Endpoint returns a valid status code | Host, path, GET/HEAD method, and expected codes must match |
| HTTPS | Endpoint over TLS as supported | Check TLS and listener/server group compatibility |
| UDP | Probe per product-supported mechanism | UDP has no handshake like TCP; understand how healthy is determined |

NLB supports TCP, HTTP, and UDP health checks depending on configuration. ALB provides mechanisms suited for HTTP/HTTPS/gRPC or TCP backends per server group features; CLB also has per-listener health checks. Do not assume the exact same method applies across every backend type.

### 10.1. HTTP Readiness Example

~~~http
GET /health/ready HTTP/1.1
Host: api.example.com
~~~

If the service is ready, it can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"ready"}
~~~

If the health check uses `HEAD` while the backend only supports `GET`, or the server requires a specific `Host` that the probe omits, the backend may be marked Unhealthy. Health check settings must reflect how the server actually responds.

### 10.2. Liveness and Readiness Are Not the Same

- **Liveness:** the process is still running.
- **Readiness:** the instance is ready to accept new requests.
- **Dependency health:** whether databases/caches/queues are healthy enough for required operations.

Checks that are too shallow can allow broken backends to receive traffic. Checks that are too deep can mark all backends Unhealthy simultaneously when a shared dependency fails. Tune probes to balance serving readiness and stability.

### 10.3. Connection Draining and Long-Lived Sessions

During maintenance or scale-in, evaluate **connection draining / graceful removal** per product capabilities. WebSocket, SSE, large transfers, TCP streams, and long-lived MQTT sessions may need tailored timeouts and closing workflows.

Draining does not guarantee clients hold connections forever. Applications need retry/backoff, idempotency, or reconnect logic when allowed, avoiding retry storms that overload remaining backends.

### 10.4. Multi-AZ Is Not Multi-Region

ALB and NLB are designed to support multi-AZ deployments per region and product conditions. Having backends across two AZs helps survive an availability zone failure when health checks and network paths shift traffic properly. However, **a single multi-AZ instance in one region is not cross-region DR**.

For NLB, do not use a single AZ's VIP as a production address and assume DNS-based zone failover works. Verify hostname/CNAME, failed-AZ endpoint removal, and DNS behavior per product docs.

## 11. Security on Both Frontend and Backend

Load balancers centralize traffic, so a single misconfigured rule can expose multiple backends at once. Security design must span from client through LB to backends, plus downstream services.

### 11.1. Public LB and Private Backends

A common web pattern:

~~~mermaid
flowchart LR
    Internet["Internet"] --> LB["Public ALB, HTTPS :443"]
    LB --> APP1["Private ECS AZ-1 :8080"]
    LB --> APP2["Private ECS AZ-2 :8080"]
    APP1 --> DB["Private database"]
    APP2 --> DB
~~~

Backend ECS instances do not need EIPs just to receive traffic from the LB. Security Groups, network ACLs, OS firewalls, and route tables must permit **only necessary flows**. Never open port 8080 from `0.0.0.0/0` on backends just because a public ALB serves the Internet.

Source IPs for health checks or forwarded traffic may be LB/vSwitch local IPs or specific ranges depending on the product. Read current docs and inspect the IP seen by the backend rather than guessing health checks use browser IPs.

### 11.2. ALB/WAF and NLB Do Not Share HTTP Filtering Capabilities

For websites/APIs, ALB offers WAF integration or WAF-enabled editions per service capabilities, plus L7 access rules. WAF is an extra protective layer; it **does not** replace authentication, authorization, input validation, and application patching.

NLB primarily handles L4. If you need URL/cookie filtering, HTTP payload inspection, HTTP-level policies, or per-tenant routing, place an L7 layer behind it or choose ALB.

### 11.3. Source IP Addresses Do Not Always Reach Backends as Expected

With ALB or CLB HTTP listeners, client addresses can be passed via **X-Forwarded-For** or related headers per config. Backends need **trusted proxy configuration**, because clients can forge `X-Forwarded-For` headers directly.

With NLB, the mechanism is typically Client IP Preservation or Proxy Protocol. Distinguish **network-layer source IP** from **IP passed in headers/protocol packets**. Relying blindly on a client-controlled value to grant privileges is a security risk.

### 11.4. End-to-End TLS Must Be Mapped Hop by Hop

~~~text
Client -- TLS --> ALB/NLB -- TLS or plaintext per config --> Backend
~~~

Frontend HTTPS/TCPSSL does not automatically mean TLS to the backend. Verify listener protocol, certificates, security policies, TLS versions, backend protocol, trust chains, SNI, and compliance rules. If mTLS is required, verify actual support and deploy appropriate authentication layers.

### 11.5. RAM Permissions and Change Processes

Operators must hold proper RAM permissions to view/create/edit LBs, server groups, listeners, certificates, DNS, and related rules. Never use the Alibaba Cloud root account's AccessKey in CI/CD. LB changes can impact all traffic; enforce peer review, auditing, IaC where appropriate, and rollback plans.

## 12. Evaluating Performance with the Right Metrics

Do not take a single advertised QPS figure to conclude every workload will perform well. Measure actual load by protocol.

| Metric | Meaning | Why it matters |
| --- | --- | --- |
| **QPS/RPS** | HTTP requests per second | Websites/APIs, ALB or CLB HTTP |
| **CPS** | New TCP connections per second | NLB, systems where clients frequently open/close connections |
| **Concurrent connections** | Simultaneously open connections | IoT, MQTT, WebSocket, TCP streams |
| **Throughput/Bandwidth** | Data volume transferred per second | Video/audio, upload/download, large payloads |
| **Latency p50/p95/p99** | Request completion time at percentiles | API quality, latency-sensitive apps |
| **TLS handshakes** | TLS session establishment load | HTTPS, TCPSSL, many short-lived connections |
| **Rule evaluations** | Processing load for forwarding rules | Complex ALB routing; can affect LCU |

Examples:

- A web API handling **10,000 requests/second** over HTTP keep-alive but only opening 1,000 new connections/second: QPS is much higher than CPS.
- A system with **500,000 devices holding long-lived TCP connections** sending few messages per minute: concurrent connections matter far more than RPS.
- A file transfer service with few clients but huge files: throughput drives sizing more than request count.

These figures illustrate workload profiles, **not benchmarks or SLAs** of any LB type. Measure from real data and inspect regional quotas/limits.

### 12.1. LB Does Not Replace Backend Capacity

You can scale an LB to accept more requests while ECS or databases remain the bottleneck. Monitor CPU, RAM, thread pools, database connection pools, autoscaling, port limits, and backend health.

Round-robin may split request counts evenly without splitting resource consumption evenly if requests vary in cost. Pick scheduling algorithms matching the workload and server group support, considering weighted least connections or hashing when appropriate.

### 12.2. Is Sticky Session Truly Necessary?

If an app stores sessions in each ECS's local memory and expects a user to always return to the same ECS, load balancing may need session persistence. Yet sticky sessions complicate scaling and failover. Whenever possible, manage session state in a shared store or design stateless services. When unavoidable, verify session persistence support per listener/edition and test backend failure behavior.

## 13. Costs: Instance, LCU, Internet, and Supporting Services

Total cost is more than just the LB count. For ALB/NLB under current billing models, check:

1. **Instance fee** by duration or applicable plan.
2. **LCU fee** by load balancer resource consumption.
3. **Internet data transfer** when the load balancer has public access via EIP or supported Internet methods.
4. **Associated costs** such as WAF, logs, paid certificates if any, DNS, backend ECS, NAT, CEN, and cross-network data transfer.

**Load Balancer Capacity Unit (LCU)** quantifies load consumption. The metrics converted to LCUs **differ across ALB, NLB, and CLB**, and can vary by protocol. Never apply an NLB TCP LCU formula to ALB HTTPS. Many services bill LCUs based on the highest usage across metric dimensions during a billing period, so consult the official formula for the exact LB type and billing mode.

### 13.1. Sample Budget Table

| Item | Data to collect | Where to check |
| --- | --- | --- |
| Instance count and runtime | Instance-hours | Billing/Console |
| LCU | CPS, concurrent connections, throughput, or rule evaluations per product | Monitoring/LCU calculator |
| EIP/Internet transfer | Inbound/outbound GB under applicable billing model | EIP and Billing |
| WAF/TLS | Edition, features, SSL offloading volume | Product/billing docs |
| Logs | Volume, retention, queries | Logging service |
| Backends | ECS/ACK/Function Compute/RDS and storage | Per-resource billing |

Do not conclude **NLB is cheaper than ALB** or vice versa without comparing identical workloads and features. Self-operating a reverse proxy layer might reduce one service's fee while raising ECS and operational costs. Factor those costs into your decision.

### 13.2. Indirect Cost Drivers

- Overly verbose logging increases storage costs.
- Spikes in TLS handshakes or new connections can raise LCU consumption.
- Public egress and paths through NAT/CEN create charges outside the LB.
- Multi-AZ also involves cross-AZ traffic and backend sizing.
- Spinning up temporary sandbox instances and forgetting to delete them leads to ongoing bills.

Pricing, quotas, billing options, and resource plans change by time/region. Check the **buy page/Billing** before committing budgets rather than relying on static numbers in a lesson.

## 14. Case Study 1: E-Commerce Website

**Requirements:** Website `shop.example.com` uses HTTPS; `/api/*` must route to the API group, `/web/*` to frontend, centralized certificate management, HTTP→HTTPS redirect, readiness health checks, deployed across two AZs.

**Recommendation: ALB.** L7 routing based on Host/Path is the deciding criterion.

~~~mermaid
flowchart TD
    C["Browser"] --> DNS["DNS shop.example.com"]
    DNS --> ALB["Public ALB HTTPS :443"]
    ALB -->|"/api/*"| API["API server group"]
    ALB -->|"/web/*"| WEB["Web server group"]
    API --> A1["API ECS AZ-1"]
    API --> A2["API ECS AZ-2"]
    WEB --> W1["Web ECS AZ-1"]
    WEB --> W2["Web ECS AZ-2"]
    A1 --> DB["Private database"]
    A2 --> DB
~~~

**Requirement specification** example, not a direct Alibaba Cloud input YAML:

~~~yaml
load_balancer:
  product: ALB
  network_type: internet-facing
  domain: shop.example.com
  zones: [az-a, az-b]
  listener:
    protocol: HTTPS
    port: 443
    certificate_ref: company-cert
  rules:
    - path: /api/*
      server_group: api-backends
    - path: /web/*
      server_group: web-backends
  health_check:
    protocol: HTTP
    path: /health/ready
    expected_status: 200
~~~

If NLB TCP/443 were chosen, the website could still run if backends were self-managed HTTP proxies. However, NLB itself lacks `/api` and `/web` rules; the architecture would have to operate an extra L7 layer. Therefore ALB is usually a better fit for this requirement.

**Checks needed:** ALB edition, Host/Path handling, backend HTTPS if required, health check source, vSwitch IPs, custom CNAME, TLS certificate, and LCU cost.

## 15. Case Study 2: MQTT/IoT and UDP Telemetry

**Requirements:** Many devices hold long-lived TCP connections to an MQTT gateway, potentially alongside UDP telemetry streams. The system needs multiple backends, health checks, TLS protection, and source IP logging.

**Recommendation: NLB** with TCP/TCPSSL or UDP listeners matching the actual protocols.

~~~mermaid
flowchart LR
    IoT["IoT Devices"] --> DNS["iot.example.com"]
    DNS --> NLB["NLB L4 TCP/TCPSSL/UDP"]
    NLB --> SG["Gateway server group"]
    SG --> A["Gateway AZ-1"]
    SG --> B["Gateway AZ-2"]
    A --> P["Message processing"]
    B --> P
~~~

When designing, evaluate:

- **Protocol:** Standard MQTT uses TCP; MQTTS is MQTT protected by TLS. UDP telemetry is a distinct protocol, not MQTT/TCP.
- **Connection duration:** long-lived sessions, timeouts, reconnect/backoff, sticky session needs.
- **Health checks:** is an open TCP port enough to prove the gateway can serve, or is an HTTP readiness endpoint needed?
- **Client IP:** preservation or Proxy Protocol v2, and whether the backend can parse the header.
- **TLS:** where encryption terminates and end-to-end requirements.
- **Security:** device authentication, allowing exact sources/ports, abuse prevention.
- **Cost:** CPS, concurrent connections, throughput, and public traffic.

ALB is unsuitable for arbitrary UDP or non-HTTP TCP binary protocols. If devices actually switched to HTTPS APIs instead of MQTT/TCP, you could re-evaluate ALB based on the new protocol.

## 16. Case Study 3: Keep CLB or Upgrade?

An ERP system running on three ECS instances has used **CLB HTTPS** for years. The site has no complex routing; the system is stable but needs to support higher future traffic.

| Question | Recommended action |
| --- | --- |
| Are there CPS/QPS/HA or feature bottlenecks? | Measure a baseline first; do not decide on intuition |
| Need advanced HTTP routing, Ingress/WAF? | Evaluate ALB, edition, and dependencies |
| Primarily TCP/UDP needing high scale? | Evaluate NLB |
| Does CLB still meet all needs? | Keep CLB under control while preparing |
| Is there a change plan with rollback? | Cut over only after protocol and app tests pass |

Keeping a valid CLB does not mean ignoring product lifecycle reviews. Organizations must track new-purchase availability, billing policies, HA differences, and current CLB features.

## 17. Hands-On ALB/NLB Setup in a Sandbox

**Prerequisites:** An authorized Alibaba Cloud environment, suitable VPC/vSwitches, test backends, and budget for LB/EIP. You may substitute diagrams and simulations for live steps if you lack permissions to provision resources.

### Part A — Path-Based ALB HTTPS

1. Prepare two server groups `api-backends` and `web-backends`, each with valid backends.
2. Create an Internet-facing or internal-facing ALB per scenario; pick at least two AZs if supported/required by region and ensure suitable vSwitches.
3. Create an HTTPS/443 listener and attach a certificate for the test domain.
4. Create rules for `/api/*` and `/web/*`; configure a default rule matching design intent.
5. Configure health checks with the right method, path, Host, and expected status codes.
6. Configure a **custom domain CNAME to the ALB DNS name**.
7. Test routing to each server group, backend health, HTTP/TLS status, latency, and negative tests.
8. Record estimated costs and delete test resources when done.

Example verification in an environment with real DNS configured:

~~~bash
dig api.example.com
curl --connect-timeout 5 -i https://api.example.com/api/health
curl --connect-timeout 5 -i https://api.example.com/web/index.html
~~~

Never use flags that skip TLS verification to claim "security success." If hostname and certificate do not match, fix the configuration properly.

### Part B — NLB TCP for a Gateway

1. Prepare two TCP backends able to accept connections and reply in a test protocol.
2. Create an NLB with a TCP listener on the target port, linked to a server group.
3. Choose TCP or HTTP health checks per backend capabilities and confirm all backends are Healthy.
4. Create a custom domain CNAME per NLB documentation.
5. Test TCP connectivity from an allowed client and observe load distribution.
6. If client IP is required, check preservation/Proxy Protocol config and verify backend compatibility before enabling.
7. In the sandbox, simulate a backend failure by toggling readiness or stopping an approved server; observe health status and new sessions.
8. Inspect concurrent connections, CPS, throughput, and projected costs.

Example:

~~~bash
nslookup tcp.example.com
nc -vz -w 3 tcp.example.com 1883
~~~

A successful TCP connect proves only port reachability. It does not prove MQTT authentication, payload handling, or TLS works properly.

### Part C — Test Matrix

| Test | ALB | NLB |
| --- | --- | --- |
| Client hits right hostname | Valid CNAME/TLS | Valid CNAME and TCP port |
| Healthy backends | Readiness returns right code | Appropriate TCP/HTTP check |
| Routing | `/api` and `/web` hit right groups | Connections distributed to gateways |
| Negative test | Invalid Path/Host does not reach wrong group | Closed ports refuse connections |
| Backend failure | New requests shift to healthy backend | New sessions avoid failed backend after detection |
| Security boundaries | Backends do not expose unneeded public ports | Client IP/Proxy Protocol works as designed |
| Observability | HTTP status/latency/healthy count | CPS/connections/throughput/healthy count |
| Cost | Instance/LCU/EIP | Instance/LCU/EIP |

## 18. Migrating CLB to ALB or NLB

Switching products alters the **endpoint and operational behavior** even when backends stay the same. Therefore you need a DNS/traffic cutover and rollback plan.

1. **Inventory CLB:** listeners, ports, protocols, source IP handling, backends, health checks, certificates, cookie/session persistence, SG/ACL, DNS/IP, metrics, and cost.
2. **Choose target:** CLB HTTP/HTTPS needing rich L7 → ALB; CLB TCP/UDP needing scale/modern features → NLB.
3. **Compare behaviors:** headers, TLS, backend encryption, source IP, Proxy Protocol, health checks, listener timeouts, sticky sessions, connection draining.
4. **Build new LB in parallel:** set up listeners and server groups, verify quotas/editions/region.
5. **Test application:** HTTP status and Host/Path, login, cookies, gRPC/WebSocket if used; TCP protocol, UDP, reconnect, and TLS if used.
6. **Measure before/after:** QPS/CPS, concurrent connections, bandwidth, latency, 4xx/5xx, healthy hosts, and LCU.
7. **DNS cutover:** use organization hostname; lower TTL per procedure before switching, monitor client caching, and keep a path back to CLB.
8. **Monitor sufficiently long:** covering long-lived sessions, peak hours, and at least one deployment/health transition cycle.
9. **Decommission old CLB once approved:** update IaC, runbooks, and Billing after confirming stability.

Common pitfalls:

- Backends receive unexpected **X-Forwarded-For** or **Host/X-Forwarded-Proto**.
- Different health check source or method marks all backends Unhealthy.
- Frontend TLS succeeds but backend HTTP/HTTPS protocol mismatches.
- NLB TCPSSL enables Proxy Protocol while the server cannot parse the header.
- NLB DNS name is used directly instead of a custom CNAME hostname.
- Changed sticky session or timeout behavior drops sessions.
- CNAME updated yet some clients hold onto old TCP connections.
- Instance/LCU/EIP costs exceed forecasts.

**A successful DNS cutover does not prove migration is finished.** Verify behavior during an AZ loss, backend unavailability, and sudden traffic spikes.

## 19. Troubleshooting: Identifying Faults by Symptom

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| DNS does not resolve | Missing/wrong CNAME, wrong zone, un-expired cache | `dig`/`nslookup`, authoritative DNS, TTL |
| Direct access to ALB/NLB default DNS name gives 403/redirect | Default endpoint not meant for direct access on newer instances | Use a custom domain CNAME |
| HTTPS certificate mismatch | Host/SNI/certificate differ | Check DNS, certificate, and listener |
| ALB returns 404 | Path/host mismatch or default rule | Check URI, Host, priority, and rules |
| ALB returns 502 | Backend protocol mismatch, backend error, TLS, or timeout | Test backend directly, check logs and protocol |
| ALB returns 503 or backends Unhealthy | No eligible backends or wrong health check | Inspect health check method/path/port/status |
| NLB TCP connects but protocol fails | Wrong TCPSSL/backend mode, incompatible Proxy Protocol | Align listener/backend and PROXY header |
| UDP packet loss | Route/ACL/port, backend not listening, or wrong probe rule | Test with proper UDP payloads and logs |
| Only one AZ fails | vSwitch/IP capacity, SG, route, backend health | Compare configurations per AZ |
| Backend logs LB IP instead of client | Preservation/XFF/Proxy Protocol not configured properly | Check listener/server group type |
| Switched DNS yet clients still reach old CLB | DNS caching or persistent old connections | Monitor TTL, resolvers, and connection pools |
| Cost increases | LCU, data volume, EIP, WAF/logs, or hairpin traffic | Audit hourly Billing and metrics |

**Separate fault layers:** DNS errors occur before connections start; TCP timeouts differ from TLS handshakes; application HTTP 401/403 can happen while the LB works properly. Never blame ALB for every 403 or blame network failures for every 502.

## 20. Product Selection Exercises

### Exercise 1 — Multi-service HTTPS

An app needs `/v1/*` routed to the old version and `/v2/*` to the new API group, sharing an HTTPS domain across multiple AZs.

**Hint:** ALB. Pick an edition supporting path routing, configure listeners, rules, default action, certificate, CNAME, and health checks properly.

### Exercise 2 — UDP Telemetry

Thousands of gateways send UDP datagrams over the Internet, needing a multi-AZ server group with no HTTP involved.

**Hint:** NLB UDP. Verify backend types, UDP health checks, Security Groups/ACLs, protocol reliability, and throughput monitoring.

### Exercise 3 — Legacy CLB Still Stable

An ERP system uses CLB HTTPS, has no advanced routing needs, and has no load measurements yet.

**Hint:** Continue controlled operations, collect a baseline, and build an ALB comparison plan. Do not migrate prematurely without data and rollback.

### Exercise 4 — Healthy Yet API Fails

NLB TCP health checks pass while the application returns business errors because it cannot connect to the database.

**Hint:** TCP health checks only verify port/connection setup. Evaluate HTTP readiness if the gateway supports it, while avoiding shared dependencies that unnecessarily knock out all backends at once.

### Exercise 5 — Lost Client IP After Enabling TCPSSL

The backend only sees the load balancer's IP and needs to log real source IPs.

**Hint:** Consult NLB documentation on Proxy Protocol v2 / Client IP Preservation by listener and server group. Do not enable Proxy Protocol if the backend cannot parse it.

### Exercise 6 — Two Different Protocols

A company has an HTTPS website needing WAF and an MQTT/TCP broker serving a vast fleet of devices.

**Hint:** Consider **ALB for the website** and **NLB for MQTT**, each dedicated to its workload. Evaluate separate instance costs alongside logging and operational pipelines.

## 21. Pre-Production Checklist

- [ ] Identified actual protocols and L4/L7 routing requirements.
- [ ] Selected product by capability and verified edition/region.
- [ ] Aligned listener with backend protocol and target type.
- [ ] Defined TLS termination point, certificates, SNI, and backend encryption.
- [ ] Configured organization hostname and CNAME per product rules.
- [ ] Verified public/private network type and VPC connectivity paths.
- [ ] Designed appropriate multi-AZ layout with enough healthy backends per AZ.
- [ ] Configured meaningful health checks with right method, path, Host, and expected status.
- [ ] Restricted backends via SG/ACL/firewall without exposing unnecessary public ports.
- [ ] Handled client IP and trusted headers/Proxy Protocol per listener type.
- [ ] Defined timeouts, draining, session persistence, and reconnect behavior.
- [ ] Tested positive/negative cases and backend/zone failures.
- [ ] Built dashboards for latency, errors, backend health, and QPS/CPS/throughput.
- [ ] Estimated instance + LCU + Internet transfer + logs/WAF and set budget alerts.
- [ ] Saved IaC/runbooks, owners, cutover plan, and rollback plan.

To choose correctly, start from **the application's actual protocol and routing requirements**, then verify backends, security, scalability, DNS, and cost. **ALB** is typically the primary choice for HTTP/HTTPS with content routing; **NLB** excels at TCP/UDP and high-scale connections; **CLB** should be evaluated in light of compatibility and existing-system roadmaps.

## 22. Official Reference Documentation

The Alibaba Cloud documents below are used to verify features, editions, limits, and pricing at deployment time:

1. [Server Load Balancer product family overview](https://www.alibabacloud.com/help/en/slb/product-overview/slb-overview) — positioning CLB, ALB, and NLB.
2. [What is Application Load Balancer?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb) — HTTP/HTTPS/QUIC and cloud-native use cases.
3. [ALB Edition Feature Comparison](https://www.alibabacloud.com/help/en/slb/application-load-balancer/functional-characteristics) — features by edition.
4. [Create and manage ALB listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners) — listeners and protocols.
5. [ALB server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backend protocols and health checks.
6. [What is Network Load Balancer?](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/what-is-nlb/) — listeners and backends.
7. [NLB versus CLB features](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/functions-and-features/) — L4 comparison.
8. [CLB listeners](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/listener-overview/) — TCP, UDP, HTTP, HTTPS.
9. [Configure CNAME for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb) and [NLB instance DNS](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-instance/) — domain design.
10. [NLB health checks](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/) — TCP/HTTP/UDP checks.
11. [Client IP through NLB](https://www.alibabacloud.com/help/en/slb/network-load-balancer/use-cases/obtain-client-ip-addresses) — IP preservation and Proxy Protocol.
12. [ALB billing](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules) and [NLB billing](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items) — billing units.

Links describe products as of publication. Before deploying a real system onto Alibaba Cloud, confirm supported features in your **region, edition, and account**, along with the latest pricing and quotas.
