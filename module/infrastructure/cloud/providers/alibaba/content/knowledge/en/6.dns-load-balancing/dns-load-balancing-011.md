# Designing Multi-Availability Zone Application Ingress on Alibaba Cloud

## 1. Problem Statement: Ingress Must Survive an AZ Outage

An ordering application served via `https://orders.example.com` runs on three ECS servers behind a load balancer. If all three ECS instances, the load balancer, or critical data depend on the same Availability Zone (AZ), an outage in that AZ can take the entire website offline. Simply adding ECS instances in a second AZ solves only part of the problem: you must ensure the **entry path from domain name, HTTPS endpoint, load balancing, backends, and data** is intentionally designed and operated for fault tolerance.

In the **DNS and Load Balancing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson focuses on designing **multi-AZ ingress** for applications on Alibaba Cloud. The architecture can combine Alibaba Cloud DNS, Application Load Balancer (ALB), Network Load Balancer (NLB), or Classic Load Balancer (CLB) depending on protocols, along with ECS/ACK, VPC/vSwitches, RDS, monitoring, security, and cost governance.

After this lesson, learners can:

- Describe the complete flow `DNS → public entry point → load balancer → multi-AZ backends → data`.
- Choose ALB, NLB, or CLB based on protocol layer, application type, and required features.
- Select at least two AZs and size vSwitches and IP reserves for load balancers and backends.
- Configure listeners, server groups, health checks, TLS, routing, and access controls.
- Calculate surviving-AZ capacity when one AZ goes down, rather than merely counting replicas.
- Design tests for backend failures, single-AZ loss, DNS caching, long-lived connections, and rollbacks.
- Identify key metrics to track for availability, latency, performance, and cost.

### 1.1. Three Concepts That Must Stay Separate

**Entry-point availability** is the load balancer's ability to keep accepting connections when one component or AZ fails. **Application availability** is having enough healthy backends with capacity to process requests. **Data availability** is accessing consistent data within recovery objectives. These three requirements interact but never substitute for one another.

An architecture with a dual-AZ ALB where all ECS and RDS live in AZ A **still fails an AZ A outage**. Conversely, two multi-AZ ECS groups behind a self-managed single-ECS proxy still create a single point of failure.

## 2. Network Scope: Region, AZ, VPC, and vSwitch

An Alibaba Cloud Region can contain multiple Availability Zones. A **VPC** spans a Region; a **vSwitch** belongs to one VPC and one AZ. Resources consuming vSwitches, such as ECS or ALB networking endpoints, deploy according to service-specific AZ requirements.

```text
Region R — VPC orders-prod 10.42.0.0/16
|
+-- AZ A
|   +-- vSwitch-ingress-a   10.42.20.0/24
|   +-- vSwitch-app-a       10.42.0.0/24
|   +-- vSwitch-data-a      10.42.10.0/24
|
+-- AZ B
    +-- vSwitch-ingress-b   10.42.21.0/24
    +-- vSwitch-app-b       10.42.1.0/24
    +-- vSwitch-data-b      10.42.11.0/24
```

| Component | Role in design | Common mistake |
| --- | --- | --- |
| Region | Geographic and deployment boundary for VPC, ALB, and workloads | Treating two AZs like two independent Regions |
| AZ | Fault-isolation unit reducing infrastructure blast radius | Creating two vSwitches both inside the same AZ |
| VPC | Private network containing workloads and vSwitches | Assuming VPC creates application HA automatically |
| vSwitch | IP range bound to a single AZ | Sizing subnets too small so ALB/ENI/ECS run out of IPs |
| ALB/NLB | Provides multi-AZ capable entry point | Enabling two AZs on LB while backends sit in one AZ |
| ECS/ACK | Runs application replicas | Failing to guarantee at least one replica per AZ |
| RDS/data | Persists business state | Using a single-AZ database expecting a multi-AZ app to self-heal |

In this lesson, `AZ A`, `AZ B`, and CIDRs are examples. When creating real resources, choose Zone IDs actively supporting your instance types, ALB/NLB, ACK, RDS, and available capacity in that Region.

### 2.1. Reserved Subnet Space for Load Balancers

Current Alibaba Cloud ALB docs state that upgraded ALBs consume **three IPs per selected vSwitch**: one VIP serving clients and two local addresses for backend communication and health checks. Alibaba Cloud recommends reserving **at least eight available IPs in each vSwitch hosting ALB** to support elasticity; NLB similarly needs reserved space per its service docs.

Never take a `/28` CIDR's theoretical IP count and assume all addresses belong to the load balancer: Alibaba Cloud reserves system IPs, alongside quotas, ENIs, and other resources. Using dedicated `/24` ingress vSwitches per AZ simplifies scaling plans, though you still verify actual IP budgets and service constraints.

**Checkpoint:** during planning, record available IPs in `ingress-a` and `ingress-b`, size for expected LB growth, and avoid placing LBs in nearly full vSwitches.

## 3. Selecting the Right Load Balancing Service for the Protocol

Alibaba Cloud offers multiple traffic ingress options; choose by protocol layer and features rather than product name.

| Service | Layer and primary focus | Suitable scenarios | What to verify |
| --- | --- | --- | --- |
| **Application Load Balancer (ALB)** | Layer 7, HTTP/HTTPS/QUIC per support | Websites, REST APIs, host/path routing, TLS, app backend groups | Listeners, rules, certificates, health checks, edition, and multi-AZ |
| **Network Load Balancer (NLB)** | Layer 4, TCP/UDP/TCPSSL per features | TCP services, gaming, MQTT, non-HTTP protocols, high connection throughput | Listeners, client IP, idle timeouts, health checks, multi-AZ |
| **Classic Load Balancer (CLB)** | Legacy load balancer supporting L4/L7 per config | Operating legacy systems or compatibility needs | Instance/edition capacity, zones, rule limits, and ALB/NLB migration path |
| **Global Traffic Manager (GTM)** | DNS traffic steering and multi-endpoint health checks | Multi-Region ingress or multi-cluster endpoint pools | DNS TTL, convergence latency, failover configs, and health checks |
| **Web Application Firewall (WAF)** | Web app protection layer per supported integrations | Blocking web attacks and reducing HTTP(S) exposure risks | Integration mode, policies, logs, and latency impact |

**Sample decision:** since Orders is a REST/HTTPS app needing hostname and path routing, pick an **Internet-facing ALB** across two AZs. If backends were raw TCP services, evaluate **NLB**. If maintaining an existing CLB, verify multi-zone support and upgrade requirements before migrating.

ALB, NLB, and CLB support distinct public/private address exposure modes per configuration. An **internal-facing** load balancer serves only private scopes per architecture; an **Internet-facing** load balancer needs public endpoints and properly configured defense layers. Naming a vSwitch `public` does not automatically make an endpoint public.

## 4. Reference Architecture: DNS, ALB, and Dual-AZ Applications

Objective: expose `orders.example.com` to an HTTP(S) app running multiple replicas across AZ A and AZ B without giving backends individual public IPs. If one AZ stops serving, the surviving AZ handles traffic within designed capacity limits.

```mermaid
flowchart TB
    C["Internet Client"] --> DNS["Recursive DNS / Alibaba Cloud DNS"]
    DNS --> ALBDNS["orders.example.com CNAME\n→ ALB DNS name"]
    C -->|HTTPS to resolved target| ALB["Internet-facing ALB\nlistener 443 + TLS"]
    subgraph VPC["Region R — VPC 10.42.0.0/16"]
      subgraph ZA["AZ A"]
        IA["vSwitch ingress-a"]
        AA["vSwitch app-a\nECS/ACK replica A"]
        DA["Data subnet A"]
      end
      subgraph ZB["AZ B"]
        IB["vSwitch ingress-b"]
        AB["vSwitch app-b\nECS/ACK replica B"]
        DB["Data subnet B"]
      end
      SG["ALB server group\nhealth check / forwarding"]
      DB["RDS HA / data tier\nmode per supported service"]
      IA --- ALB
      IB --- ALB
      ALB --> SG
      SG --> AA
      SG --> AB
      AA --> DB
      AB --> DB
      DA -. "Placement/HA per RDS edition" .- DB
    end
```

**Reading the diagram:** ALB places networking resources inside selected AZs/vSwitches, accepts requests, and forwards to healthy backend pools. Arrows from the server group to both app groups show distribution intent, not a promise that each request stays confined to the AZ where the client entered. Actual forwarding and source addresses depend on configured ALB features.

HTTPS flow steps:

1. A recursive resolver resolves `orders.example.com` via CNAME to the **ALB-provided DNS name**. DNS caches hold the answer per TTL.
2. The client opens an HTTPS connection to the resolved address; ALB's port `443` listener presents a hostname-matching certificate and routes via forwarding rules.
3. ALB forwards the request to an eligible backend in the server group. Backends can be ECS/ENI/IP or other types supported by your ALB edition; on ACK, ALB Ingress Controller can manage them.
4. The backend executes Orders logic and accesses RDS/OSS/cache via valid endpoints, RAM roles, and network policies.
5. Systems emit access logs/metrics and server-group health checks; operations monitors live request quality.

Client-to-ALB HTTPS **does not mean** ALB-to-backend is automatically encrypted. If end-to-end TLS is mandatory, configure backend HTTPS per supported listener/server group features and manage internal certificates.

### 4.1. DNS Is Service Discovery, Not a Substitute for ALB HA

With a multi-AZ ALB, websites normally CNAME to the ALB's DNS name so Alibaba Cloud manages active service addresses per configuration. Never grab a temporary ALB VIP/IP and hardcode it into an `A` record expecting immutability when the product recommends CNAME.

DNS resolvers and clients cache answers; updating DNS records or moving to another ALB never switches every user instantaneously. When swapping backends behind the same ALB without changing hostnames, backend failure recovery depends mainly on ALB health checks and forwarding rather than public DNS TTL.

## 5. Placing Load Balancers and Backends Across Multiple AZs

### 5.1. Minimum Requirements for Multi-AZ ALB

Alibaba Cloud **Create and manage ALB instances** documentation directs choosing **at least two Availability Zones** when a Region supports multiple AZs, with one **vSwitch in each AZ** for ALB deployment. Confirm ALB support for each Zone ID and adequate free IPs in both vSwitches. For Internet-facing ALBs, manage EIPs/public network settings per supported mechanics, as changing AZs can alter EIPs and billing.

Reference plan:

| Component | AZ A | AZ B | Acceptance criteria |
| --- | --- | --- | --- |
| ALB placement | `ingress-a 10.42.20.0/24` | `ingress-b 10.42.21.0/24` | Single ALB instance, two distinct AZs, adequate IPs |
| Backend ECS/ACK | `app-a 10.42.0.0/24` | `app-b 10.42.1.0/24` | At least one healthy replica in each AZ |
| Application | Replica A, no sole session state on local disk | Replica B with matching/compatible version & config | Requests succeed consistently on any replica |
| Data | Per chosen RDS/DB primary/standby placement | Per live DB HA config | Meets RTO/RPO; failover tested |
| Monitoring | Logs, metrics, and synthetic checks | Logs, metrics, and synthetic checks | Alerts fire when one AZ fails |

Multi-zone ALB improves availability of the **load balancer tier**; it does not spread ECS or databases across AZs automatically. You must populate server groups with actual backends and verify they run across the intended AZs.

### 5.2. Balancing Backends Across Two AZs

For ECS with Auto Scaling, configure app vSwitches in both AZs, balanced distribution policies, and scaling bounds. For ACK, place worker nodes across multiple AZs as supported by the cluster, and use replicas, topology spread constraints, or pod anti-affinity to avoid packing all pods into one AZ; use ALB Ingress where appropriate.

Merely setting `replicas: 4` **does not guarantee** Kubernetes places two pods in each AZ. Configure `topology.kubernetes.io/zone`, affinity/anti-affinity or topology spread constraints, and verify node capacity per AZ.

Illustrative scheduling snippet for an ACK workload:

```yaml
# Kubernetes Deployment excerpt; requires metadata/template/container fields.
spec:
  replicas: 4
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
```

For this rule to work, pods must carry label `app: orders-api`, nodes must carry valid zone labels, and the cluster needs schedulable capacity across multiple AZs. This is a **placement strategy snippet**, not a standalone apply-ready manifest.

### 5.3. How Many Replicas Are Enough?

Suppose peak traffic is **1,200 requests/second** and load testing shows each replica sustains **300 requests/second** at target latency. To survive an entire AZ outage without degrading throughput, the surviving AZ must handle all 1,200 rps—requiring **at least four equivalent replicas**, plus headroom based on measured data and real limits. A layout of 4 replicas in AZ A and 4 in AZ B is an intuitive baseline, not a universal prescription for every system.

```text
Target peak load                       = 1,200 rps
Measured capacity/replica              =   300 rps
Min replicas in surviving AZ           = ceil(1,200 / 300) = 4
Example layout                         = 4 in A + 4 in B
```

**Important:** numbers above are hypothetical. If each replica hits 300 rps when DB/Redis are healthy, yet an AZ A outage triggers DB failover that raises latency, effective capacity drops. Audit ALB capacity, EIP/bandwidth, instance quotas, database connections, rate limits, and downstream bottlenecks. You can adopt **N+1**, active-active, or active-standby models per business goals, provided surviving capacity after losing one AZ is explicitly verified.

## 6. Listeners, Server Groups, and Scheduling Algorithms

### 6.1. Listeners

Listeners define protocols, ports, and connection policies on ALB/NLB. For HTTP(S) Orders, configure:

- `443/HTTPS`: certificate covering `orders.example.com`, appropriate TLS policy, and routing to server groups.
- `80/HTTP`: if HTTP access must be supported, redirect to HTTPS per listener/rule features instead of exposing unprotected backends needlessly.
- Host/path rules: e.g., `orders.example.com/api/*` goes to `orders-api`; `orders.example.com/static/*` can route to an appropriate serving path if supported.

TLS certificates need exact SAN domains, renewal tracking, and deployment/rollback plans. Verify SNI, redirects, HSTS, and ensure apps do not loop redirects behind proxies.

### 6.2. Server Groups and Backends

Server groups hold target endpoints, ports, weights, health checks, and traits like session persistence. To spread across AZs, place backends from **both AZs** into the group (or design groups/rules per routing goals) and always verify live distribution via logs.

| Parameter | Impact | Misconfiguration risk |
| --- | --- | --- |
| Backend port | Port the application actually listens on | Health checks and requests fail |
| Weight | Tunes traffic proportion among healthy backends | Load skew; `weight=0` receives no new requests |
| Scheduling algorithm | Picks backends per supported algorithm | Traffic may not balance as naively expected |
| Session persistence | Tries to pin clients to familiar backends | Skew, local session coupling, impact during AZ loss |
| Health check | Removes failing backends per configured signal | Too shallow or too sensitive causes 503s / erratic switching |
| Connection draining | Keeps/closes connections upon backend removal per support | In-flight requests severed abruptly on deploy or failover |

For stateless web apps, keep sessions in shared stores (or properly designed tokens), avoiding reliance on a single ECS's RAM/local disk. For WebSockets, gRPC, or long-lived connections, verify listener/protocol behavior, idle timeouts, draining, and AZ-loss recovery; health checks shifting **new connections** does not automatically heal existing broken connections without disruption.

## 7. Health Checks and Automated Failover Limits

### 7.1. Configuring Health Checks

ALB runs health checks per server group, typically over HTTP/HTTPS or TCP as supported. For REST APIs, expose a `/ready` endpoint returning consistent status indicating request readiness.

Example response:

```http
GET /ready HTTP/1.1
Host: orders.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"status":"ready"}
```

In real apps, never leak secrets, internal topology, or customer data from readiness endpoints. If the app checks `Host`, paths, status codes, or protocols strictly, configure matching probe settings so healthy instances are not flagged unhealthy due to probe differences from user traffic.

**Liveness vs. readiness:** liveness determines when a process needs restarting; readiness determines whether it should accept new requests. A too-shallow endpoint can return `200` even when DB connectivity is dead; an overly deep endpoint tied to a shared failing service can mark every backend unhealthy simultaneously. Choose check depth matching request handling and failover goals.

### 7.2. Parameters Affecting Failure Detection Time

| Parameter | Meaning | Trade-off |
| --- | --- | --- |
| Health check interval | Time between probes | Shorter detects faults faster at higher probe load |
| Timeout | Wait window for probe reply | Too short causes false negatives during network/GC spikes |
| Unhealthy threshold | Consecutive failures to mark unhealthy | Lower reacts faster, risks flapping |
| Healthy threshold | Consecutive passes to resume traffic | Higher reduces flapping, delays recovery |
| HTTP status/path | Signal defining healthy behavior | Wrong path/Host knocks out every backend |

For instance, a 5-second interval, unhealthy threshold 3, and 2-second timeout **does not mean switchover completes in exactly 15 seconds**. Probe start timing, state evaluation, open connections, client timeouts, and other layers all contribute. Measure actual recovery via testing instead of treating `interval × threshold` as an SLA.

### 7.3. Special Case: Entire Server Group Unhealthy

Alibaba Cloud ALB health check docs describe **fail-open** behavior: if every backend in a server group becomes unhealthy simultaneously, ALB may continue distributing traffic across all backends per algorithm instead of rejecting all requests outright. This prevents total outages from overly strict health checks, yet **does not guarantee requests succeed**.

Suppose a shared DB outage makes all four AZ A backends and all four AZ B backends return `503` on readiness. All backends turn unhealthy, leaving ALB no healthy pool to shift to. Set alerts at both ALB and application layers, fix dependencies/health policies, and never mistake fail-open for AZ redundancy.

**How to test:** intentionally fail one backend in a lab and confirm new requests shift to healthy backends. Then simulate an entire server group turning unhealthy in the lab to inspect error codes, latency, and alerts; never do this in Production.

### 7.4. Permitting Health Check Traffic Through Security Controls

ALB uses dedicated source addresses for backend traffic and probes; ranges can differ between **upgraded ALBs** and **older ALBs**. Per current ALB docs, upgraded ALBs use local IPs from ALB's vSwitches, whereas non-upgraded ALBs may use `100.64.0.0/10` for health checks. Never hardcode a CIDR into security groups from memory; verify your instance status and source addresses in the console.

If Security Groups, Network ACLs, iptables, or host security agents block health checks, ALB marks backends unhealthy even though apps serve fine. Build allowlists matching actual ALB sources, backend ports, VPC scopes, and LB types.

## 8. Securing Ingress and Client Source Addresses

Internet-facing ingress is a high-trust boundary:

```text
Internet client
      |
  DNS / HTTPS
      |
  Anti-DDoS / WAF (if integrated)
      |
  ALB listener 443 + TLS
      |
  Backend allowlist / Security Group
      |
  ECS / ACK private subnet
      |
  RDS / OSS / downstream services (IAM + network policy)
```

| Layer | Suggested control | Verification point |
| --- | --- | --- |
| DNS | Zone governance, record edit rights, sensible TTL | CNAME points to exact ALB DNS name |
| Internet exposure | Expose only needed public endpoints | Backend ECS instances lack unneeded public endpoints |
| TLS | Valid certificates, TLS policies, renewal | SNI/SAN and HTTPS pass with real domains |
| WAF/Anti-DDoS | Enable per architecture and supported integrations | Policies do not block legitimate traffic; logs are actionable |
| ALB listener/routing | Restrict ports/rules, tighten default catch-all | Unknown Host/path never lands on sensitive backends |
| Network | SG/NACL allowing LB→app and app→DB only | Internet cannot connect straight to ECS/DB |
| Identity and data | RAM Roles, OSS/RDS permissions, encryption, secrets | Backends hold least-privilege service permissions |
| Audit | Access logs, config changes, metrics, alerts | Full traceability of requests and config edits |

**Client IP addresses:** when traffic flows through ALB/proxies, backends may see the proxy's IP alongside forwarded headers like `X-Forwarded-For` per config. Trust forwarded headers only from **verified trusted proxies**; leaving backends open to the Internet while trusting client headers allows IP spoofing. Define proxy/forwarded-header boundaries clearly in the app and test with live requests.

When combining ALB with WAF, CDN, or stacked proxies, distinguish the edge user IP, backend-observed IP, and header chains—especially for rate limits, auditing, and allowlists.

## 9. Data Tier and Dependencies During an AZ Outage

Ingress survives only if backends can still complete business operations. Consider:

- **RDS:** select HA editions/engines/AZs; measure failover duration and connection pool reconnect behavior.
- **Redis/cache:** use redundant modes; implement app retry/backoff and never treat caches as the sole source of truth.
- **Message queues/events:** verify durability, retries, and idempotency when consumers shift AZs.
- **OSS:** use proper endpoints and policies; do not infer OSS placement or replication from ECS AZs.
- **Sessions:** avoid pinning sole state to one replica's memory; design cookies/sessions/tokens to survive backend replacement.
- **Internal DNS:** use VPC service names/endpoints; never hardcode one ECS or one primary DB IP.

If a database failover drops active connections, apps must retry safely and re-establish pools; a multi-AZ HTTP frontend cannot magically finish broken mid-flight DB transactions.

### 9.1. Distinguishing Multi-AZ from Multi-Region

Multi-AZ ALB operates within **one Region** per instance setup. It mitigates AZ-level failures, not Region-wide disasters. If Regional DR is required, design multi-Region architectures with per-Region LBs/endpoints, data replication, DNS/GTM steering, and failover/rollback runbooks.

Never point all traffic at one Region and call it multi-Region simply because DNS is hosted on a global provider.

## 10. Using ALB Ingress in ACK

For workloads on **Container Service for Kubernetes (ACK)**, **ALB Ingress** can manage exposing Kubernetes Services externally via ALB. Configure the ingress controller/`AlbConfig` per your supported version, picking two vSwitches in two AZs for ALB, listeners, and rules. Server groups and backend registrations are reconciled by the controller per deployment mode.

Logical flow:

```text
orders.example.com
       |
    Public ALB (AZ A + AZ B)
       |
    Ingress Rule: host=orders.example.com, path=/api
       |
    Kubernetes Service: orders-api
       |
    Pods on nodes in AZ A and AZ B
```

Generic Kubernetes Ingress snippet, **omitting** specific controller, certificate, class, and ALB instance settings:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-ingress
  namespace: orders
spec:
  ingressClassName: alb
  rules:
    - host: orders.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
```

This snippet illustrates **hostname → path → Kubernetes Service** mapping only, not a complete production HTTPS release manifest. `AlbConfig`, classes, HTTPS listeners, certificates, service types, and annotations depend on ACK/ALB Ingress Controller versions. Follow docs for your exact running version.

**Checkpoint:** verify both **ALB placement** and **pod placement**. A multi-AZ ALB fronting pods packed into a single AZ still leaves an application single point of failure. Verify topology spread, node capacity, endpoint readiness, vSwitch IPs/ENIs, and node drain behavior.

## 11. Controlled Rollouts and Rollbacks

### 11.1. Updating Backends While Preserving the Entry Point

Once a multi-AZ production ALB is live, a less DNS-dependent pattern keeps `orders.example.com` pointed to the same ALB while modifying server groups/routing/backends safely.

Strategies include:

1. **Rolling deployment:** gradually replace ECS/pods while maintaining minimum healthy replicas across both AZs.
2. **Blue/green:** build a new server group passing health checks; switch rules to the new group while keeping the old group for rollback.
3. **Canary:** split traffic proportionally via weighted forwarding supported by your ALB edition/listener; measure actual HTTP traffic rather than relying on DNS weights.

All strategies must account for session persistence, connection draining, timeouts, and data schema changes. If the old app cannot read the new schema, flipping ALB rules back to the old server group will not achieve a clean business rollback.

### 11.2. Replacing the ALB Itself

If provisioning a new ALB to replace an old one, prepare listeners/TLS/server groups/health checks and test via the real hostname without touching public DNS first. Then lower DNS TTL **at least one old TTL in advance** before changing CNAME, mark T0, keep both old and new ALBs running until caches drain, and document rollback records.

DNS caching prevents switching every client in one second. Multi-AZ HA on the new ALB does not clear old DNS TTLs. Never tear down the old ALB immediately after updating DNS.

### 11.3. Go/No-Go Conditions

Before any rollout, confirm:

- Both AZs hold healthy backends, capacity, and spare IPs.
- ALB listeners, TLS/Host/path routing, and health checks pass against live endpoints.
- Storage/data tiers and auth tokens serve both old and new versions cleanly during overlap.
- Dashboards and alerts are active, with on-call owners and rollback thresholds defined.
- Recovery paths for routing, DNS, or deployments exist with realistic timings derived from drills.

## 12. Observability, Measuring Availability, and Fault Tolerance

To know whether ingress is truly healthy, measure **user experience** rather than glancing only at ALB's `Healthy` status:

| Metric | Signal | Application |
| --- | --- | --- |
| Request rate/QPS | Traffic through LB and per AZ/backend | Detect traffic shifts and zonal skew |
| HTTP 4xx/5xx | Client, auth, backend, or LB errors | Separate app bugs from network faults |
| p95/p99 latency | Tail request latency | Catch under-provisioned backends or slow DB failovers |
| Healthy backend count | Eligible backends per AZ | Catch loss of zonal redundancy |
| New/active connections | Connection load and keep-alive behavior | Tune limits and connection draining |
| TLS/handshake failures | Cert, protocol, or resource failures | Validate HTTPS and TLS upgrades |
| ALB access logs | Host/path/status/source IP/latency per supported fields | Incident forensics and routing verification |
| Synthetic transactions | Simulated login/checkout across networks | End-to-end check spanning DNS, TLS, ALB, app, and data |
| DNS resolution | CNAME record, TTL, resolver answers | Catch mispointing or stalled cutovers |
| Cost metrics | LB CU/LCU, EIP/bandwidth, traffic, backends | Track cost impact across zones/loads |

Specific metrics and billing formulas vary by service, edition, and time. Integrate **CloudMonitor**, access logs (e.g., Log Service/SLS where supported), and application monitoring. Trigger alerts on business impact: checkout failure rates, healthy backends below floor, zero replicas in an AZ, and tail latency breaches.

### 12.1. Illustrative SLO Targets

Suppose the business sets a `99.9%` monthly API SLO alongside p95 latency and error-rate bounds. That target is an **internal operational commitment** set by the team, not a default Alibaba Cloud SLA. When computing availability, specify the measurement scope: end-to-end external client calls to the real API vs. listener TCP/HTTP responses alone.

If ALB stays healthy while the app cannot query RDS, end-to-end SLOs still fail. Thus LB dashboards are necessary, yet insufficient on their own.

## 13. Practice Lab: Building a Dual-AZ HTTPS Path for Orders

**Context:** A company wants to deploy the Orders app on ECS/ACK on Alibaba Cloud. The target Region has two AZs supporting ALB and needed instance types. The app accepts HTTPS on `orders.example.com`, talks internal HTTP `:8080` to backends, stores data in RDS, and must survive an AZ failure.

### 13.1. Tasks

1. **Network design:** pick VPC `10.42.0.0/16`, create two ingress vSwitches `10.42.20.0/24` (AZ A), `10.42.21.0/24` (AZ B), and two app vSwitches `10.42.0.0/24` and `10.42.1.0/24`. Calculate usable IPs and explain non-overlapping CIDRs.
2. **Choose LB:** explain picking ALB over NLB for HTTPS/Host/path routing; state when NLB would be chosen instead.
3. **Create multi-AZ ALB:** pick exact Region/VPC/two Zone IDs/vSwitches, configure Internet-facing per requirements, and verify spare IPs in both vSwitches.
4. **Create server group:** register backends across both AZs, port 8080, readiness `/ready`, tuned health check thresholds. Ensure traffic does not funnel solely into one AZ.
5. **HTTPS and DNS:** configure listener 443, valid lab domain certificate, host/path rules, and CNAME to ALB DNS name. Test end-to-end with right SNI/Host.
6. **Security:** block direct Internet access to ECS/RDS; permit only ALB/health probes on backend ports, restrict app→DB, and add WAF/defenses where appropriate.
7. **Capacity:** assume 1,200 rps peak and 300 rps measured per replica; compute minimum surviving-AZ replicas and validate under appropriate load.
8. **Failover:** disable one backend, then an entire AZ A backend group in the lab; record request success rate, latency, health checks, and connection resets.
9. **Rollback:** perform canary/blue-green traffic shifts across two server groups if supported by edition and document rollback to the old group.
10. **Operations:** build dashboards, alerts, ALB/EIP/ECS/RDS cost tables, and ownership maps.

**Note:** If completing this as a design exercise, simulate placement and capacity math without creating paid resources. If using a live lab, obtain permissions and clean up resources properly afterward.

### 13.2. Acceptance Test Matrix

| ID | Scenario | Expected result and evidence |
| --- | --- | --- |
| T01 | Resolve `orders.example.com` | CNAME to ALB DNS name; HTTPS valid certificate |
| T02 | Verify placement | ALB spans two distinct AZs/vSwitches; healthy replicas in both AZs |
| T03 | Normal API calls | HTTP 200 and valid payload; latency within threshold |
| T04 | Disable one AZ A ECS/pod | ALB stops routing new requests to unhealthy backend after probe detection |
| T05 | Stop AZ A backend group (in lab) | AZ B absorbs traffic cleanly within defined capacity bounds |
| T06 | Call backend port directly from Internet | Connection blocked by security controls |
| T07 | Query DB from valid backend | Succeeds, while external sources remain blocked |
| T08 | Remove/isolate active backend mid-request | Record draining/timeouts/connection errors and impact |
| T09 | Force entire group unhealthy in lab | Record live fail-open behavior, alerts, and recovery steps |
| T10 | Shift traffic across blue/green groups | Live HTTP split matches expectation; rollback works |

**Required evidence:** topology diagram, CIDR/AZ table, ALB backend health screenshots/metrics, TLS/host routing config, client `curl` results, before/after fault metrics and logs, actual measured RTO, and observation caveats.

### 13.3. Client Verification Command Examples

```bash
# Verify DNS CNAME and resolved targets
dig orders.example.com CNAME +noall +answer
dig orders.example.com A +noall +answer

# Verify TLS, redirects, headers, and response
curl -v https://orders.example.com/health

# Loop requests to inspect status; still verify via LB metrics/logs
for n in 1 2 3 4 5; do
  curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" \
    https://orders.example.com/api/orders/health
done
```

Domain names are placeholders. `curl` alone cannot prove which AZ handled a request unless the app emits test identifiers or you check access logs; never expose sensitive internal topology in production responses just for lab testing.

## 14. Handling Typical Incidents

| Symptom | Hypotheses to check | Remediation |
| --- | --- | --- |
| Cannot create multi-AZ ALB | Wrong Zone ID, missing vSwitch, or insufficient free IPs | Verify supported AZs, available CIDRs/IPs, quotas |
| CNAME points to ALB yet HTTPS fails | Certificate hostname mismatch, wrong listener/SNI | Check TLS/SAN, Host rules, and certificate lifecycle |
| All backends marked unhealthy | Probe source blocked, wrong path/Host/port, readiness tied to failed DB | Check health checks and SG/NACL/firewall/app layers |
| API returns frequent 502/503 while LB runs | Backend timeouts, exceptions, exhausted connection pools, zero healthy backends | Inspect access logs, backend metrics, and dependencies |
| Losing AZ A takes down whole app | Replicas only in A; single-AZ DB or dependency; AZ B under-sized | Audit placement, data tiers, and end-to-end failover drills |
| Backends in AZ B receive no traffic | `weight=0`, failing health checks, wrong server group/rule | Check weights, health status, and target rules |
| Clients see errors during deploys | Backends removed abruptly, misaligned draining/timeouts | Tune lifecycle hooks, graceful shutdown, and readiness |
| DNS queries still return old ALB | Recursive resolvers caching old CNAME | Check authoritative and TTL; keep old ALB up during cutover |
| Traffic skew across AZs | Session stickiness, weights, capacity, or scheduling algorithm | Inspect request logs, metrics, and server group settings |
| Only IPv6 users fail | AAAA/dual-stack, public IPv6 config, gateway, or TLS | Check record types and live dual-stack behavior |

**Request-path diagnostic flow:** identify client hostname → returned DNS record → connection to ALB public/private endpoint → listener/TLS/rules → server group → backend health/weights → SG/NACL → application → DB/OSS/queues. Record account, VPC, AZ, backend ID, timestamp, request ID, and blast radius, then retest the exact failing path.

## 15. Costs and Operational Limits

Multi-AZ deployments boost availability while altering cost profiles:

- **ALB/NLB:** instance usage and capacity/traffic units per pricing model, edition, and Region.
- **EIP/Internet bandwidth:** address fees, bandwidth, or public transfer fees by package.
- **ECS/ACK:** redundant replicas, nodes, and IPs/ENIs; must maintain headroom for surviving an AZ loss.
- **RDS/cache/queues:** HA topologies or read replicas per application requirements.
- **Cross-AZ traffic:** cross-AZ flows may incur differing fees or latencies depending on service and traffic direction.
- **Observability/WAF:** log storage, monitoring, security inspections, and retention.

Never apply a static sample price across every environment. When budgeting, document Region, AZ count, edition, peak rps/connections, data transfer, backend sizing, EIP mode, cross-AZ traffic ratios, and active tariffs. Optimize via right-sizing and Auto Scaling while preserving minimum failover capacity instead of turning off all standby headroom.

## 16. Pre-Production Design Checklist

- [ ] Selected a Region with at least two AZs supporting all required services.
- [ ] ALB or NLB uses vSwitches in two distinct AZs with spare IPs for scaling and health checks.
- [ ] Backend ECS/ACK maintains healthy replicas across both AZs with enforced placement.
- [ ] Surviving AZ holds enough capacity for peak/critical traffic verified by load tests.
- [ ] HTTPS listener, valid certificate, SNI/Host/path routing, and CNAME to target configured.
- [ ] Health checks use proper endpoint, thresholds, and source allowlists; alerts exist for all-unhealthy groups.
- [ ] Internet→LB→app→data path secured by network policies, TLS/IAM, and logs.
- [ ] Sessions, queues, databases, and caches have HA/recovery plans aligned with RTO/RPO.
- [ ] Canary/rollback workflows and old-endpoint retention plans ready for DNS changes.
- [ ] Lab drills run for backend loss, AZ loss, and data recovery with captured evidence.
- [ ] Dashboards track live requests, per-AZ backends, latency, 5xx, and operational costs.

## 17. Alibaba Cloud Reference Documentation

- [Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances) — selecting AZs/vSwitches, reserving IPs, and network types.
- [What is Application Load Balancer (ALB)?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb) — L7 features, architecture, and performance.
- [Configure and manage ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — thresholds, probe IP sources, and fail-open.
- [Create and manage ALB server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backends, weights, persistence, and health checks.
- [Listener forwarding rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-forwarding-rules-for-a-listener) — host/path routing and server group dispatch.
- [Create and manage NLB instances](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-an-nlb-instance) — multi-zone L4 and IP requirements.
- [ALB Ingress in ACK](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-an-alb-ingress-to-expose-services-in-an-ack-cluster) — `AlbConfig`, ingress, and multi-AZ vSwitches.
- [Cloud Config: SLB multi-zone](https://www.alibabacloud.com/help/en/cloud-config/latest/slb-instance-multi-zone) — checking multi-zone compliance of supported SLB instances.

**Deployment note:** Addresses, load figures, ports, hostnames, and diagrams in this lesson are illustrative examples. Multi-zone capabilities, IP sizing, server group types, fees, probe source ranges, performance formulas, and ingress features vary by Region, edition, and Alibaba Cloud version. Verify documentation for the exact product in use and validate via tests in an authorized environment before promoting to Production.
