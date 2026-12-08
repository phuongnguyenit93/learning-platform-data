# Designing an ECS Fleet Behind a Load Balancer

## 1. Context and Lesson Objectives

A web application running on **a single Elastic Compute Service (ECS)** instance may work fine during testing. However, as user traffic grows, maintenance, CPU saturation, disk failure, or an Availability Zone (AZ) outage can bring the service down. The fix is not merely scaling up one bigger machine: you need **multiple ECS instances serving the application together** behind a stable entry point that automatically excludes faulty backends and adjusts server count as traffic fluctuates.

On **Alibaba Cloud**, a typical architecture places an **Application Load Balancer (ALB)** in front of a **server group** of ECS instances, paired with **Auto Scaling (ESS)** to manage fleet size. The ECS instances live in private VPC/vSwitches, use appropriate RAM roles, connect to RDS/Redis/OSS for data, and are monitored with CloudMonitor, Simple Log Service (SLS), and ActionTrail.

This lesson belongs to the **ECS Virtual Machines** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within the broader picture of building and operating applications on Alibaba Cloud—from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, events, security, scaling, monitoring, and cost control—an ECS group behind a load balancer is the foundational architecture for many HTTP/HTTPS applications.

After this lesson, you can:

- Diagram **ALB → server group → multiple ECS across AZs** alongside data-tier components.
- Distinguish **ALB**, **NLB**, **CLB**, DNS, server groups, and Auto Scaling.
- Plan consistent VPC/vSwitches, security groups, RAM roles, images, bootstrap scripts, and application configs.
- Design **health checks**, readiness, slow start, weights, connection draining, and failover when a backend fails.
- Create an ECS Auto Scaling group with scaling configuration, min/desired/max, scaling rules, warmup, and lifecycle hooks.
- Perform zero-downtime deployments using *rolling replacement* or controlled blue-green backend groups.
- Test ECS failures, overload, AZ loss, scale-out/scale-in; analyze logs, costs, and architectural limits.

**Scope:** this lesson prioritizes HTTP/HTTPS applications on ECS behind ALB. Any IP addresses, CPU specs, thresholds, and costs shown are **hypothetical values for learning**, not measurements or quotes from a live Alibaba Cloud account.

## 2. Why Do You Need Multiple ECS Instances and a Load Balancer?

**Scale up (vertical scaling)** increases one ECS's vCPU/RAM; it hits hardware ceilings, may require maintenance downtime, and leaves a single point of failure at the instance level. **Scale out (horizontal scaling)** adds functionally identical ECS instances to share requests; this suits many concurrent web/API workloads.

| Criterion | Single Public ECS | Multiple ECS Behind ALB |
| --- | --- | --- |
| Entry point | EIP/IP or domain pointing to host | Domain CNAME pointing to ALB DNS name; backend ECS use private IPs |
| When ECS fails | Application stops serving | ALB shifts new requests to healthy ECS if spare capacity exists |
| Under traffic growth | Upgrade a single machine | Add ECS manually or via Auto Scaling |
| Version upgrades | Easy downtime when restarting process | Replace instances sequentially or shift traffic by group |
| Blast radius | One machine, possibly one AZ | Spread ECS across multiple AZs |
| State management | Data/sessions often stored locally | Externalize shared state to RDS/Redis/OSS or suitable services |
| Operations | Fewer parts, yet SPOF risk | More moving parts; requires observability and cost control |

**ALB does not create ECS instances or fix broken apps.** It routes requests to backends using listeners, rules, server groups, and health checks. **Auto Scaling does not replace ALB**: ESS creates/terminates ECS instances and registers/deregisters them in linked server groups per policy; ALB decides where each request goes.

~~~mermaid
flowchart TB
    U["Users / clients"] --> DNS["DNS CNAME: app.example.com"]
    DNS --> ALB["Application Load Balancer: HTTPS 443"]
    ALB --> SG["ALB Server Group: web-api"]
    SG --> A["ECS A: AZ-1, private IP"]
    SG --> B["ECS B: AZ-2, private IP"]
    SG --> C["ECS C: AZ-2, private IP"]
    ESS["Auto Scaling (ESS)"] -. "Create/delete ECS, auto-sync server group" .-> SG
    ESS -. "Scaling configuration + lifecycle" .-> A
    A --> DB["RDS HA: transactional data"]
    B --> DB
    C --> DB
    A --> CACHE["Redis/session store"]
    B --> CACHE
    C --> CACHE
    A --> OSS["OSS: files & static assets"]
    B --> OSS
    C --> OSS
~~~

The diagram illustrates logical flow—ECS→RDS/OSS traffic does not route through ALB. In practice, ALB sits on the **client ingress path**; databases, caches, and OSS are called directly by ECS over configured endpoints and permissions.

## 3. Choosing the Right Load Balancer Type

Alibaba Cloud provides several Server Load Balancer (SLB) offerings:

| Type | Layer | Strengths | When to Use |
| --- | --- | --- | --- |
| **Application Load Balancer (ALB)** | Layer 7: HTTP/HTTPS/QUIC as supported | Host/path routing, TLS, server groups, health checks, WebSockets, HTTP features | Web apps, REST APIs, multi-host routing, Spring Boot apps |
| **Network Load Balancer (NLB)** | Layer 4 | TCP/UDP and traffic without inspecting URLs | Specialized TCP services, non-HTTP gateways/protocols |
| **Classic Load Balancer (CLB)** | Previous-generation load balancer | Layer 4/7 listeners per product specs | Legacy systems or specific compatibility needs |

For this lesson's target (**ECS serving web/API apps**), pick **ALB**. If an application speaks pure TCP like a custom service port, evaluate NLB instead of forcing everything over HTTP. A load balancer and a server group are distinct: one ALB can hold many listeners/rules forwarding to multiple server groups, while one server group holds multiple ECS backends.

**DNS** resolves where clients find the ALB. DNS does not inspect `/api/orders` URL paths; ALB performs HTTP routing. For custom domains in production, configure a **CNAME** to the ALB's DNS name with a valid certificate; never hardcode one ECS's public IP into DNS.

## 4. Reference Architecture: Multi-AZ Web Application

Suppose an e-commerce business needs a Java/Spring Boot API and web frontend across two available AZs in the same Region.

~~~mermaid
flowchart TB
    INTERNET["Internet"] --> DNS["app.example.com"]
    DNS --> LB["Internet-facing ALB: 2 AZs, HTTPS"]
    subgraph VPC["VPC: 10.20.0.0/16"]
      subgraph Z1["AZ-A / vSwitch-app-a 10.20.1.0/24"]
        ECS1["ECS app-a1: :8080"]
      end
      subgraph Z2["AZ-B / vSwitch-app-b 10.20.2.0/24"]
        ECS2["ECS app-b1: :8080"]
      end
      LB --> ECS1
      LB --> ECS2
      ECS1 --> RDS["RDS HA / private endpoint"]
      ECS2 --> RDS
      ECS1 --> REDIS["Redis: session/cache"]
      ECS2 --> REDIS
    end
    AS["ESS scaling group: min=2 desired=2 max=6"] -. "Instance lifecycle" .-> ECS1
    AS -. "Instance lifecycle" .-> ECS2
    CDN["OSS + CDN: static"] -. "Serve assets via dedicated domain if designed" .-> INTERNET
~~~

**Zone layout design:**

- **ALB** spans at least two supported AZs/vSwitches, reserving free IPs for VIPs/local IPs. Upgraded ALBs need local IPs in vSwitches to talk to backends; documentation recommends reserving at least eight IPs per ALB-attached vSwitch.
- **Backend ECS instances** reside in private VPC vSwitches spread across AZs; dedicated EIPs are unnecessary. The two AZ names in the diagram are logical labels, not fixed Region AZ IDs.
- **RDS/Redis** use private endpoints with HA/replicas; check each service's architecture and AZ limits.
- **NAT Gateway** is needed only if private ECS instances must initiate outbound Internet calls for package updates or artifacts without equivalent private endpoints. NAT is never the HTTP ingress for users.
- **ESS** links to the ALB server group and provisions ECS from an approved scaling configuration. ALB checks backend readiness before routing traffic.

**Two AZs do not guarantee zero RTO.** If one AZ fails, the surviving AZ must handle traffic while ESS provisions replacement servers. Define SLOs, measure failover times, and size spare capacity accordingly.

## 5. Network and Permission Planning

### 5.1. VPC, vSwitches, and Security Groups

Illustrative addressing table:

| Resource | Example | Notes |
| --- | --- | --- |
| VPC | `10.20.0.0/16` | Avoid CIDR overlaps with VPN/CEN or other networks |
| vSwitch AZ-A | `10.20.1.0/24` | ECS and supported resources |
| vSwitch AZ-B | `10.20.2.0/24` | Corresponding ECS in another AZ |
| Backend service | `TCP 8080` | Never open publicly to the entire Internet |
| Health endpoint | `/ready` on port 8080 | Must accept traffic from ALB probe sources |
| Admin/SSH | Via Cloud Assistant/Bastionhost or admin network | Never expose SSH 22 broadly to the Internet |
| ALB listener | `HTTPS 443` | Domain certificate and TLS policy |

**Recommended Security Groups:** ALB permits client `443` per public/internal intent; the ECS SG permits `TCP 8080` only from the **actual local IPs or vSwitch CIDRs used by ALB** depending on ALB type, plus health check probes. For older non-upgraded ALBs, documentation notes probes from `100.64.0.0/10`; check your ALB type in the console rather than copying a generic rule blindly. If using stateless NACLs, permit both request and return traffic across relevant vSwitches.

Verify real backend conditions: the app must bind `0.0.0.0:8080` or its private IP rather than only `127.0.0.1:8080`; the host firewall must not block it; and VPC route tables between ALB and ECS must match.

### 5.2. RAM Roles for ECS

Every ECS should carry an **instance RAM role** to acquire temporary credentials when calling OSS or other Alibaba Cloud APIs. Example permissions might allow `oss:GetObject` on a config prefix or shipping logs to SLS; never place AccessKey Secrets inside images, user-data, repos, or logs.

| Principal | Permissions to Consider | What Not to Grant |
| --- | --- | --- |
| Auto Scaling service role | Create/remove ECS and sync server groups per ESS mechanics | Organization-admin permissions for app operators |
| ECS instance role | Read configs/artifacts, write logs, or call app-required APIs | Unrestricted `Aliyun*FullAccess` |
| CI/CD deploy role | Build images and trigger scoped instance refresh/rolling releases | Permissions to delete whole VPCs, buckets, or RDS |
| Ops/Support | View health/status/logs and run approved maintenance | Static root AccessKeys on ECS |

RAM permissions govern who can **control Alibaba Cloud services**; security groups govern network traffic; application/RDS auth governs business access. None of the three substitutes for the others.

## 6. ECS Fleet Configuration Must Stay Uniform

Adding a new backend only helps if it runs the same application version, compatible settings, and can serve requests. A **scaling configuration** or **launch template** defines how ECS instances are built: instance type/specs, image, system disk, SG, RAM role, user data, tags, and network options.

### 6.1. Golden Images and User Data

Two ways to assemble backends:

1. **Golden image / custom image** containing updated OS, runtime, base config, and optionally versioned app artifacts. Boots fast and reproduces reliably; requires pipelines to patch and rebuild images.
2. **Public base image + user data/Cloud Assistant** installing runtimes and fetching artifacts at boot. Flexible, yet relies on repos/networks and can boot slowly or drift if pulling `latest`.

A hybrid works well: bake JDK and observability agents into the image, passing only **pinned versions** and non-sensitive runtime settings via user data. Always enforce **bootstrap timeouts**, idempotency, and failure reporting.

**Illustrative** declarative config for exercises—not an official manifest accepted directly by Alibaba Cloud:

~~~yaml
scalingConfiguration:
  name: shop-api-2026-11-r3
  image: custom-image-with-jre-and-app-r3
  vcpu: 2
  memoryGiB: 4
  systemDiskGiB: 40
  network: private-vswitch
  securityGroup: sg-shop-api
  ramRole: ecs-shop-api-role
  appPort: 8080
  healthPath: /ready
  artifactVersion: 2026.11.3
  tags:
    service: shop-api
    environment: production
~~~

**Never store DB passwords, private keys, or tokens** in YAML, images, or user data. Fetch secrets via an approved secrets system with least-privilege role access and managed rotation.

### 6.2. When a New Instance Starts

A sound readiness sequence:

~~~mermaid
sequenceDiagram
    participant E as Auto Scaling
    participant I as New ECS
    participant L as Lifecycle hook
    participant A as ALB server group
    E->>I: Launch ECS from image/scaling configuration
    E->>L: Scale-out hook: Pending Add (if configured)
    I->>I: Boot OS, fetch config, start app
    I->>I: Connect RDS/Redis and check readiness
    I-->>L: App ready, complete hook
    L->>A: Allow adding ECS to backend group
    A->>I: HTTP health check /ready
    I-->>A: HTTP 200 when ready
    A->>I: Shift requests; slow start if enabled and supported
~~~

Lifecycle hooks pause registering a new ECS into the backend during bootstrap. **Never assume the hook performs deployment itself**: you need OOS, custom automation, or agents to execute tasks and signal hook completion once ready. Set hook timeouts above real boot times yet bounded so failed scale-outs don't hang forever.

## 7. ALB Server Groups and Balancing Algorithms

For typical HTTP apps, create an **ALB Server-type server group** holding ECS instances in the **same VPC as the server group**; connect ALB and backends per supported product rules. In basic labs, ALB, server group, and ESS group share one VPC.

Backends in one group share port `8080` and health path `/ready`. The HTTPS 443 listener forwards to the group. If multiple apps or versions need different health rules, create separate server groups.

| Setting | Meaning | Starting Recommendation |
| --- | --- | --- |
| Backend type | ECS/ENI/ECI in Server group | ECS for this lab |
| Backend port | Port the app listens on | `8080`, uniform across hosts |
| Weight | Request distribution weight | Equal for identical instances |
| Scheduling algorithm | Request dispatch algorithm | Pick per request duration/load profile and test |
| Health check | Checks backend readiness | `/ready`, HTTP 200, reasonable timeout |
| Sticky session | Attempts to pin clients to one backend | Avoid unless business logic requires it |
| Slow start | Ramps traffic gradually to new backends | Consider for Java cache/JIT warm-up |
| Connection draining | Preserves active connections briefly upon removal | Enable for graceful deploys where edition supports |
| Cross-zone load balancing | Routes across backends in all AZs | Often enabled by default; check cost/latency/distribution |

ALB exhibits **fail-open** behavior when **every** backend in a server group becomes unhealthy: it can still forward requests to them rather than dropping all traffic completely. Never assume an all-Unhealthy group blocks all requests. Maintain alerts, incident response, and multi-AZ capacity. ALB prefers healthy servers whenever at least one remains healthy.

**Slow start, connection draining, and cross-zone behavior** depend on ALB edition, server group type, and settings. Current docs specify connection draining for Standard and WAF-enabled Server groups; do not assume Basic or every edition includes it.

## 8. Health Checks: The Linchpin of High Availability

An ECS in **Running** state is not necessarily **Ready**. The JVM may still be starting, DB connection pools initializing, migrations running, or the app returning HTTP 500. Thus three check levels are required:

| Layer | Question | Example |
| --- | --- | --- |
| ECS instance status | Is the VM Running and passing infrastructure checks? | Auto Scaling instance-level health check |
| ALB target health | Does the HTTP/TCP backend respond on the right port, path, and status? | `GET /ready` → 200 |
| Application end-to-end | Can users actually place orders / read data? | External synthetic checks over HTTPS/DNS |

### 8.1. Separating Liveness and Readiness

- **Liveness** (`/live`): process is alive; avoid deep dependencies on RDS/third-party APIs that cause transient blips to trigger mass restarts.
- **Readiness** (`/ready`): app is fit to receive new traffic; checks essential dependencies and maintenance flags.
- **Business health:** synthetic transactions or read-only end-to-end checks run separately with alert thresholds rather than high-frequency LB health probes.

Spring Boot Actuator lab example (intent-only; configure security and real probe URLs):

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
~~~

With Actuator probes enabled, default paths are `/actuator/health/liveness` and `/actuator/health/readiness`, **not `/ready` automatically**. For ALB to call `/ready`, expose that endpoint or configure the probe path to match. Return HTTP 200 only when the instance is genuinely ready to serve. Pick checked dependencies carefully so a minor non-critical outage doesn't mark the entire fleet unready.

### 8.2. Health Check Parameters

| Parameter | Meaning | Misconfiguration Failure |
| --- | --- | --- |
| Protocol | HTTP, HTTPS, TCP per group/edition | Sending HTTP probe to HTTPS port yields 400/timeout |
| Method | HEAD/GET | App supports only GET while ALB sends HEAD → 405 |
| Host header | Host header sent in probe | Virtual host returns 404/403 if Host is missing |
| Path | E.g. `/ready` | Wrong path → 404 |
| Port | `8080` or dedicated health port | Port not listening |
| Healthy/Unhealthy threshold | Consecutive passes/failures required | Too sensitive causes flapping; too slow delays detection |
| Interval/timeout | Probe cadence and deadline | Timeout shorter than normal startup/latency |
| Healthy status code | Usually 2xx/3xx as configured | Accepting 4xx/5xx hides app failures |

A very common bug: `curl http://127.0.0.1:8080/ready` works **on the ECS**, yet ALB reports Unhealthy because the app bound only localhost. Verify **private IP:port**, SGs, ALB local IPs, NACLs, and host firewalls.

**Mind probe sources:** upgraded ALBs use vSwitch local IPs, whereas older ALBs may use `100.64.0.0/10`. Never open `0.0.0.0/0` on ECS just to fix health checks; identify exact sources and restrict tightly.

## 9. Auto Scaling (ESS): Managing ECS Fleet Size

An **ECS scaling group** is a fleet of ECS instances managed by Auto Scaling under scaling configs and capacity limits. Attaching an **ALB server group** lets ESS automatically register/deregister managed ECS instances in the backend group without manual target registration.

A VPC-based scaling group must share the **same VPC as the ALB server group** for this integration, and the server group must be available. Verify API/console requirements for your ESS version instead of assuming arbitrary cross-VPC attachment works.

### 9.1. Three Distinct Capacity Numbers

| Parameter | Role | Lab Example |
| --- | --- | ---: |
| **Minimum instances** | Floor ECS count ESS tries to maintain | 2 |
| **Desired capacity** | Current target ECS count (when desired capacity mode is active) | 2 |
| **Maximum instances** | Ceiling preventing runaway scaling | 6 |
| **Instance configuration** | Template for image/type/SG/role/disk/user data | `shop-api-2026-11-r3` |
| **vSwitches** | Subnets/AZs selected for launching ECS | AZ-A and AZ-B |
| **Health check mode** | Instance status only or integrated with ALB/NLB health | Choose based on risk and product support |
| **Scaling rule** | Triggers changing ECS count | Target tracking CPU or ALB QPS per backend |

`desired=2` does not mean the exact same two ECS instances stay alive forever. On failure, scale-in, or refresh, ESS can replace them with new ECS instances carrying new instance IDs and private IPs. Never hardcode ECS IPs in apps, DNS, or DB whitelists; use endpoint/role-based patterns instead.

### 9.2. Load-Based Scaling Policies

Common options:

- **Scheduled scaling:** scale out before known promotional events, sales hours, or batch jobs.
- **Simple/step scaling:** add or remove fixed or stepped instance counts when CloudMonitor crosses thresholds.
- **Target tracking:** automatically adjusts size to hold a metric near target, such as average CPU or **ALB QPS per Backend Server**.
- **Predictive scaling:** useful for recurring periodic traffic once sufficient historical data exists.

**Do not rely solely on CPU** if the API bottlenecks on DB, connection pools, or I/O. An app at 25% CPU can still return 504 when the database saturates; adding more ECS instances can worsen RDS connection pressure. Measure RPS, p95 latency, error rates, DB saturation, and request queues together.

### 9.3. Warmup, Cooldown, and Lifecycle Hooks

- **Warmup:** new ECS instances need time to boot apps, fill connection pools, and warm caches. In target tracking, instance warmup prevents immature servers from skewing scaling calculations.
- **Cooldown:** quiet window after scaling actions to prevent thrashing.
- **Scale-out lifecycle hook:** pauses before a new ECS joins the backend group so bootstrap/checks finish.
- **Scale-in lifecycle hook:** pauses before terminating an ECS so active requests finish, logs flush, or tasks drain cleanly.
- **ALB connection draining:** preserves in-flight connections for a configured timeout upon backend removal; align with lifecycle hooks and app shutdown timeouts.

Never guess timeouts: measure p99 bootstrap duration and p99 request duration in testing so timeouts cover real workloads without stalling failures indefinitely.

### 9.4. Two ESS Health Check Modes

Current Auto Scaling documentation distinguishes:

1. **Instance Status Check:** detects non-Running ECS instances; cannot tell if the Java web service returns 200.
2. **Load Balancer Health Check:** when supported for ALB/NLB, uses load balancer target health to judge instances in the scaling group; **CLB is excluded from this mode** per current ECS scaling group docs.

When ESS uses load balancer health for replacements, a misconfigured health path can cause **ESS to continuously terminate healthy infrastructure instances**. Test thoroughly in labs, tune startup grace periods, and ensure health endpoints reflect true readiness.

## 10. Capacity Planning: How Many ECS Instances Are Enough?

To choose `min/desired/max`, start from **measured workload capacity**, not registered user count. A basic estimate for uniform APIs:

\[
N_{\text{needed}} =
\left\lceil
\frac{\text{peak requests/second}}
{\text{measured sustainable requests/second per ECS}\times
\text{target utilization fraction}}
\right\rceil
\]

Suppose load testing yields:

- Peak: **1,200 requests/second**.
- Each 2 vCPU/4 GiB ECS sustains **300 requests/second** while meeting SLOs in tests.
- Target running at **70%** measured capacity to preserve headroom.

Then:

\[
N=\left\lceil \frac{1200}{300\times0.70}\right\rceil
=\left\lceil 5.714...\right\rceil=6\text{ ECS}
\]

**Six ECS instances is solely the output of those assumptions**, not a universal recommendation for Spring Boot or Alibaba Cloud. Factor in per-AZ availability, N+1 redundancy, p95 latency, error rates, RDS/Redis limits, and scale-out speed.

### 10.1. Sizing Redundancy for AZ Loss

With **3 ECS in AZ-A and 3 in AZ-B**, losing AZ-A leaves 3 ECS. At 210 req/s per ECS under our headroom target, three servers handle ~**630 req/s**, below the 1,200 peak. To survive losing an entire AZ **without waiting for scale-out**, pre-provision enough capacity in the surviving AZ, or explicitly accept controlled degradation within RTO/SLO.

Balancing availability against price:

| Goal | Approach | Trade-Off |
| --- | --- | --- |
| Cost-saving, tolerates multi-minute recovery | Min 2, metric-driven scaling, multi-AZ | Provisioning lag when launching new ECS |
| Survive single-AZ loss at peak with zero slowdown | Pre-provision full peak capacity in each AZ | Higher idle cost |
| Scheduled sales traffic | Scheduled scale-out ahead of peak | Relies on accurate forecast schedules |
| Unpredictable bursts | Target tracking + warmup + capacity buffer | Risk of stock/quota limits during spikes |

**Scale-out is never instantaneous.** VM creation, image pull, bootstrap, app startup, health checks, and target registration all take measurable time during real load tests.

## 11. Configuring ALB Listeners and Request Routing

For web applications, create an **HTTPS :443 listener** with a valid certificate for `app.example.com`; if enabling HTTP :80, configure redirect to HTTPS per requirements. On the listener, set the default rule to forward to `sg-shop-api`.

If one ALB serves multiple apps:

| Example Priority | Host | Path | Server Group |
| ---: | --- | --- | --- |
| 10 | `api.example.com` | `/v2/*` | `sg-api-v2` |
| 20 | `api.example.com` | `/v1/*` | `sg-api-v1` |
| 30 | `app.example.com` | `/*` | `sg-shop-web` |
| Default | Unmatched | Any | Safe fallback |

ALB evaluates rules by priority and conditions. For a single backend ECS group, **one default server group** keeps things simple; add rules only as needed. **Never set an admin backend as the default** for unknown Host headers.

### 11.1. Client IP and Proxy Headers

When ALB terminates HTTPS and forwards HTTP to backends, backends see the ALB's IP rather than the client's original IP. For logging/auditing, use supported headers like **`X-Forwarded-For`** and **`X-Forwarded-Proto`**, trusting them only from the secured reverse-proxy chain. If an ECS remains directly reachable from the Internet, clients can spoof those headers.

### 11.2. Sessions, Cookies, and Request State

With two ECS instances A and B, if a user logs into A and the next request hits B, session state kept **in A's RAM** does not exist on B. Solutions:

- Use stateless/verifiable tokens or sessions independent of local node memory.
- Store server-side sessions in managed Redis with TTLs and HA.
- Store user files in **OSS**, never on ephemeral ECS disks.
- Use sticky sessions only if legacy code truly forces it, recognizing it **is not full HA**: if A crashes, B still needs access to session state.

For WebSockets/long polling, verify timeouts, long-lived connections, and **draining**; upgrades may close open sessions upon timeout. Design client reconnects, idempotency, and externalized state.

## 12. Zero-Downtime Version Rollouts

Having multiple ECS instances does not automatically make deploys safe. Restarting the app on **all ECS instances at once** still causes downtime. You need controlled rotation into and out of service.

### 12.1. Rolling Replacement with Auto Scaling

A practical flow:

1. Build artifact and create a **versioned custom image**; run security checks and boot tests.
2. Create a **new scaling configuration** referencing that image.
3. Run **instance refresh** on the ECS scaling group if supported.
4. Bound replacement batch size to maintain sufficient Healthy ECS capacity.
5. New ECS instances boot, pass hooks/readiness and ALB health checks; old ECS instances drain and retire gradually.
6. Monitor p95 latency, 5xx errors, and DB connectivity. If thresholds breach, halt rollout and roll back to the prior image per supported mechanism.

**Instance refresh** differs from editing code directly on running ECS instances: refresh launches fresh instances from the image/scaling configuration and replaces old nodes in batches. Documentation specifies constraints on scaling group types and reclaim modes; verify before choosing.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant ESS as ESS instance refresh
    participant OLD as ECS v1
    participant NEW as ECS v2
    participant LB as ALB
    CI->>ESS: Request refresh to image v2
    ESS->>NEW: Launch/boot new ECS
    NEW-->>ESS: Readiness passed
    ESS->>LB: Add ECS v2 to server group
    LB->>NEW: Health check → Healthy
    ESS->>LB: Remove ECS v1 per schedule
    LB->>OLD: Connection draining for in-flight requests
    ESS->>OLD: Drain/hook finished → stop and release
~~~

Exact sequencing depends on ESS/ALB settings; the diagram shows the **operational target**, not a guarantee that every edition implements identical callbacks.

### 12.2. Blue-Green or Canary

When rapid rollback is essential, maintain **two server groups** (`sg-blue` and `sg-green`) backed by two prepared ECS fleets. Switch listener forwarding rules or use **weighted forwarding** (where supported by your edition) to shift traffic gradually.

| Strategy | Usage | Risks to Evaluate |
| --- | --- | --- |
| Rolling | Replace ECS in batches within one scaling group | Mixed versions briefly; DB migrations must stay backward-compatible |
| Blue-green | Two independent ECS fleets; flip from blue to green | Double compute capacity during switch; keep state off nodes |
| Canary | Send a slice of traffic to green for observation | Needs weighted rules/versioned telemetry; measure per version |

**Never run breaking database migrations before every old instance stops using the old schema.** Use expand-and-contract migrations and proper data rollback plans.

## 13. Relationships with RDS, Redis, OSS, and Other Services

Scaling ECS counts alters pressure on downstream dependencies:

| Dependency | Risk When Adding ECS | Mitigation Design |
| --- | --- | --- |
| **RDS** | Each instance opens a new connection pool, risking `max_connections` exhaustion | Cap pool size per node, monitor query latency, scale DB intentionally |
| **Redis** | Higher concurrency, cache stampedes | TTLs, concurrency limits, HA/failover, cache-miss protection |
| **OSS** | Concurrent writes to same object key, inconsistent credentials | Tenant/request-scoped key namespaces, least-privilege RAM, idempotency |
| **External APIs** | Larger fleet trips quotas/rate limits | Circuit breakers, retries with backoff, global rate limiting |
| **Message queues** | Multiple consumers processing jobs concurrently | Consumer groups, idempotency, proper visibility timeouts |
| **Scheduled tasks** | Cron running on every ECS duplicates jobs | Centralized scheduler, distributed locks/leader election |
| **Local disk** | Files/logs lost upon ECS release | OSS, SLS, external storage, immutable replacement |

A scalable design is **stateless on the request path** or externalizes state cleanly. Also verify two versions of the application can run safely side by side during rolling deployments.

### 13.1. Readiness and Database Dependencies

Avoid running heavy SQL queries from hundreds of ECS instances every few seconds in readiness probes: health checks themselves can overload the DB. Check critical dependencies lightly, cache probe state sensibly, and keep deep end-to-end synthetic checks separate.

## 14. Securing an ECS Fleet Behind an ALB

| Risk | Countermeasure |
| --- | --- |
| ECS exposes EIP/app ports to Internet | Private backends; SG inbound restricted to required ALB sources |
| Overly broad SSH admin access | Bastionhost/Cloud Assistant, MFA, audit logs, approved admin IPs |
| Secrets in images/user data | Instance RAM role + approved secrets manager; rotation and auditing |
| Clients spoofing `X-Forwarded-For` | Trust only validated ALB/proxy chains; block direct backend bypass |
| HTTP sending passwords | HTTPS listener with proper certs/TLS policy; consider backend HTTPS |
| DDoS/bots and malicious requests | WAF, rate limiting, CloudMonitor, app validation |
| Compromised ECS holds excessive privileges | RAM least privilege, tight SG egress, OS patches, process/container isolation |
| Health endpoint leaks internal info | Return minimal status; suppress secrets/stacktraces; restrict access |
| Untrusted image rollouts | Verify provenance, scan images, patch regularly, keep rollback |
| Expired or drifted ECS | IaC/templates, immutable replacement, drift detection |

ALB does not replace **application authentication/authorization**. Admin URLs on separate hosts/paths still need logins, RBAC, and access restrictions. For RDS/OSS access, continue enforcing account-, Region-, and compliance-level data controls.

## 15. System Observability and SLOs

Measure across **three perspectives**: client → ALB, ALB → backend, and ESS/host:

| Component | Metrics | Question |
| --- | --- | --- |
| ALB | Request count, QPS, HTTP 4xx/5xx, latency, new/active connections | Can users reach the service? |
| ALB server group | Healthy/unhealthy count, backend response time, status | Are enough ECS instances serving traffic? |
| ECS | CPU, memory (agent), disk, network, OS health | Are hosts overloaded or resource-starved? |
| ESS | Current/desired/min/max, scaling activities, failed actions, warmup | Are servers scaling accurately and on time? |
| App | p50/p95/p99, error rate, queue length, GC pauses, thread pools | Why are requests slow despite low CPU? |
| RDS/Redis | DB connections, query time, CPU, locks/contention, cache hit ratio | Is app scaling breaking the data tier? |
| Cost | ECS hours, ALB LCU, EIP/traffic, SLS logs, RDS | Is cost per transaction sustainable? |

**CloudMonitor** and agents report ECS, ALB, and ESS metrics and alerts; **ALB access logs in SLS** capture HTTP Host/URI, status, upstream status, and latency as configured; **ActionTrail** records who edited security groups, server groups, or scaling configs when audited.

**Sample illustrative SLO:** during peak hours, the API achieves 99.9% successful requests and p95 latency under 500 ms. This is hypothetical; define the exact request scope, whether 4xx counts as failure, measurement windows, and error budgets before alerting on it.

### 15.1. Minimum Alerts

- **Healthy ECS count** drops below operational floor over a sustained interval.
- ALB 5xx and backend 5xx spike; p95 latency breaches SLO.
- ESS scale-out fails due to quota/IP/stock exhaustion or repeated unready instances.
- Abnormal ECS CPU/memory/disk or rising OOMs/restarts.
- RDS connection saturation or query latency jumps immediately after scale-out.
- ECS/ALB/traffic spend exceeds budget forecasts.

Never alert on high CPU alone. Combine user-impact signals with proactive leading warnings.

## 16. Cost of an ECS Fleet with Load Balancer

Cost components of this architecture:

~~~text
Monthly application infrastructure cost ≈
    Σ(ECS instance-hours × price per instance-hour)
  + disks and snapshots
  + ALB instance fee + ALB LCU fee
  + internet EIP/bandwidth or traffic fees
  + NAT / cross-zone traffic if incurred
  + RDS / Redis / OSS / CDN
  + SLS log storage and monitoring
  + deployment and operating overhead
~~~

**Never treat this formula as an exact bill predictor**; unit rates vary by Region, instance family, billing method, traffic, and commitment plans. ALB bills by instance hours and capacity units (LCUs); Auto Scaling adjusts ECS counts only and **does not automatically lower RDS, ALB, or fixed-tier service costs**.

| Option | Benefit | Trade-Off |
| --- | --- | --- |
| **Pay-as-you-go ECS** | Elastic, pay per usage | Higher unit price than commitments |
| **Subscription/Savings Plans/Reserved** (where supported) | Ideal for steady baseline | Requires commitment, utilization tracking, and eligibility checks |
| **Spot ECS** | Deep discounts for interruption-tolerant loads | Can be reclaimed; never run all critical capacity on Spot |
| **Scheduled scaling** | Pre-warmed before peak, shrunk when idle | Depends on accurate schedule forecasts |
| **Target tracking** | Reacts dynamically to load | Poor metrics cause oscillation or under-scaling |
| **Shared ALB across services** | Fewer entry points, centralized management | Shared blast radius, higher policy/quota/LCU coupling |
| **OSS/CDN for static assets** | Offloads ECS and origin bandwidth | Requires cache-control, policies, and CDN cost |

**FinOps:** tag `service`, `env`, `owner`, `cost-center` across ECS, ALB, server groups, disks, and logs. Set budgets/alerts; track cost impact when raising `maxInstances`, switching families, or extending log retention.

## 17. Lab 1: Two ECS Instances Serving One App Behind an ALB

**Objective:** launch two ECS instances in two AZs running an identical lab web service behind an ALB, and verify that when one fails, the other handles requests. Run only in an authorized account/sandbox, never in production.

### 17.1. Preparation

1. Create VPC `vpc-shop-lab` and two non-overlapping vSwitches in two ALB-supported AZs.
2. Create a backend SG allowing **TCP 8080** only from the ALB's actual local IPs/vSwitch CIDRs. Restrict admin ports.
3. Launch two private-IP ECS instances (e.g., 2 vCPU/4 GiB each, illustrative), identical image and lab app, one per AZ.
4. On each ECS, run a real web service returning `200` on `/ready` and a harmless node identifier on `/` to identify which backend served the request.
5. If testing a custom domain, use one you control with a certificate; otherwise, test within authorized limits using the ALB's endpoint for lab HTTP.

Minimal **lab backend** Nginx example (not ALB config):

~~~nginx
server {
    listen 8080;
    server_name _;

    location = /ready {
        default_type text/plain;
        return 200 "READY\n";
    }

    location / {
        default_type text/plain;
        return 200 "Hello from lab backend\n";
    }
}
~~~

To distinguish backends in responses, replace `Hello from lab backend` with `Hello from ECS-A` or `ECS-B` on each machine. In production, both should run the **same artifact version**; expose node identifiers only in labs or internal observability fields rather than leaking private topology/secrets publicly.

### 17.2. Creating the ALB

1. Open **Server Load Balancer → Application Load Balancer**, create an ALB in the lab Region/VPC across **at least two AZs/vSwitches** as supported.
2. Choose **public** for an authorized Internet-facing lab, or **internal** if testing over private networks.
3. Create Server-type server group `sg-shop-lab`, add both ECS instances on port 8080 with equal weights.
4. Configure an **HTTP health check** on `/ready` using app-supported GET/HEAD, expecting status 200 with sensible interval/timeout.
5. Create an HTTP listener on port 80 forwarding to `sg-shop-lab`. For HTTPS, configure listener 443 with a valid cert and 80→443 redirect.
6. Confirm in the server group page that **both targets are Healthy** across both AZs.
7. Add CNAME `app.lab-example.com` (placeholder domain) to the real ALB DNS name if testing domains; never use example hostnames as production URLs.

**DNS note:** do not expose the default ALB domain directly as your website domain; CNAME your own domain to it. Testing temporarily via an ALB EIP is **not** a production multi-AZ DNS design.

### 17.3. Testing Backends and Simulated Server Failure

From a client or test ECS with network reachability to the ALB:

~~~bash
# Replace with a domain under your control.
for i in 1 2 3 4 5 6; do
  curl --connect-timeout 3 --max-time 10 -sS http://app.lab-example.com/
  echo
done

# From a network allowed to reach backend ECS directly (lab example IPs):
curl -i http://10.20.1.10:8080/ready
curl -i http://10.20.2.10:8080/ready
~~~

**Expected:** ALB distributes responses across eligible ECS instances per scheduling algorithm; exact A/B alternation is not guaranteed due to connection reuse and algorithms. When **intentionally stopping the app** on lab ECS-A (authorized and recoverable), wait for health checks to turn Unhealthy; ALB routes new requests to ECS-B while Healthy. Restore ECS-A and watch it pass the healthy threshold before rejoining rotation.

**Never stop production ECS instances or intentionally trigger AZ outages** for lab testing. Log before/after states, detection latency, any 5xx during transition, and what happens if all backends become unhealthy.

## 18. Lab 2: Integrating Auto Scaling with the ALB Server Group

**Objective:** transition from two manual ECS instances to a group that auto-provisions/terminates servers without manually registering new nodes in ALB. Consider using a clean lab group rather than reusing existing manual instances to avoid unintended ownership/lifecycle shifts.

### 18.1. Creating the Scaling Group

1. Open **Auto Scaling → Scaling Groups → Create Scaling Group** of type **ECS**, selecting VPC `vpc-shop-lab`.
2. Select vSwitches in **both AZs**; confirm sufficient free subnet IPs and ECS quotas.
3. Set `min=2`, `desired=2`, `max=6` for the lab, depending on whether the console exposes desired capacity.
4. Pick the right health check mode: **Instance Status** initially in the lab, or **Load Balancer Health Check** once the health path is thoroughly verified, per product support.
5. Create a **Scaling Configuration** with matching image, port 8080, SG, RAM role, and versioned user data/golden image.
6. Enable both scaling configuration and scaling group. Confirm ESS creates the initial instances before testing scaling rules.

**Caution:** when ESS manages the lifecycle of auto-created ECS instances, verify scale-in behavior. Auto-created instances are normally **released** on scale-in. Never store irrecoverable files on their disks.

### 18.2. Attaching the ALB Server Group

1. In the scaling group settings, **Attach ALB Server Group** `sg-shop-lab` via ESS integration.
2. Confirm scaling group and server group share the same VPC, server group is available, and account/Region/permissions match.
3. If the group still holds the two manual ECS instances from Lab 1, handle **backend overlap** via a migration plan rather than mixing ESS-managed and manually registered nodes haphazardly.
4. Test **manual scale-out** from 2 to 3 in the sandbox. Confirm the new instance appears in ECS, joins the ALB server group, and becomes Healthy post-bootstrap.
5. Reduce desired back to 2 and watch removal. If connection draining/hooks are enabled, verify in-flight requests drain cleanly.

### 18.3. Adding a Target Tracking Rule

For example, configure target tracking on **55% average CPU** or **ALB QPS per Backend Server** per measured targets. When using QPS, select the exact ALB server group. Set warmup based on measured bootstrap time; keep min/max bounded for capacity and budget control.

When load-testing scale-out, send synthetic load **exclusively to your lab app** with bounded RPS and duration to avoid unexpected bills or impacting other services. Never use lab exercises to flood public targets. Afterward, stop load, observe scale-in, check billing, and clean up leftover ECS/disks/EIPs.

### 18.4. Acceptance Test Matrix

| Test | Action | Expected |
| --- | --- | --- |
| S01 | Create scaling group `min=2` | At least two active ECS instances per group rules |
| S02 | Attach ESS to ALB server group | ESS-managed ECS automatically added/removed per integration |
| S03 | New ECS booting, app not Ready | ALB sends no new requests to targets not yet Healthy |
| S04 | Scale-out to 3 instances | New backend appears and passes health check |
| S05 | Scale-in back to 2 instances | Backend removed; active requests drain where supported |
| S06 | One ECS fails readiness | ALB stops sending new requests while healthy peers remain |
| S07 | All backends fail readiness | Alert fires; ALB fail-open behavior observed/understood |
| S08 | User session spans multiple ECS | Session stays valid if state is externalized |
| S09 | Run instance refresh to new image | Sufficient healthy backends maintained with rollback path |
| S10 | Loss of one AZ in **controlled simulation** | Measure SLO/RTO and surviving AZ capacity without assuming zero impact |
| S11 | Traffic rises, RDS saturates | DB alert fires; avoid blindly scaling ECS |
| S12 | Load ends | ESS scales back within bounds; zero stray machines left |

## 19. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| New ALB returns 503 | Empty server group, unhealthy targets, wrong listener/rule | Server group, listener, target health, default group |
| ECS Running, ALB Unhealthy | App stopped/bound localhost, wrong probe path/method/Host | Curl private IP:port/path, `ss`, app logs |
| Health check 403/404/405 | Wrong auth/path/HTTP method | Check HEAD/GET, Host header, readiness endpoint |
| ALB cannot connect to ECS | SG/NACL/host firewall blocks ALB local IPs | Inspect ALB local IPs, SG inbound, routes |
| Requests hit wrong backend | Host/Path rule priorities or default rule | Listener forwarding rules in priority order |
| One server overloaded despite fleet | Session affinity, unequal weights, slow queries | Server group weights, stickiness, app/DB logs |
| ALB Healthy yet returns 502/504 | App failing real requests, timing out, or overloaded | ALB upstream status/latency, thread/DB pools |
| Scale-out launches ECS, absent from backends | ESS not attached to right ALB group/VPC, stuck hook | Scaling group associations, lifecycle logs |
| ESS fails to launch ECS | Quota exhausted, out of IPs, AZ out of stock, bad image/permissions | Scaling activity reasons, quotas, vSwitches |
| ECS instances endlessly replaced | Misconfigured LB Health Check, slow app boot | ESS health mode, ALB health status, warmup/hooks |
| Intermittent errors during deploy | New nodes unready, replacing too many at once | Refresh batch size, health, draining, version logs |
| Users lose sessions after scale-in | Sessions kept locally on terminated node | Redis/stateless tokens, cookie/session settings |
| Single AZ fails, all traffic errors | Surviving AZ lacks capacity; database also lost | AZ placement, RDS HA, failover load tests |
| Unexpected cost spike | Bad scaling policy, scale-in disabled, Spot churn | ESS desired/max, activity history, billing/alerts |

### 19.1. Incident Investigation Runbook

1. Record **UTC timestamp, hostname, request URL, error code, impact rate, and SLO**.
2. Trace DNS → ALB listener → forwarding rule → target server group.
3. Check how many backends are **Healthy/Unhealthy** and their AZ distribution.
4. Compare `ALB 5xx` vs. `backend/upstream 5xx`, latency, connection counts, and SLS access logs.
5. Check ECS app process, listening port, `/ready`, CPU/memory/disk, GC, and error logs; separate host faults from app faults.
6. Cross-check SG/NACLs/host firewalls against ALB local source IPs and health-check method/path/Host.
7. If instances are missing, check ESS scaling activities, min/max/desired, quotas, AZ stock, and lifecycle hooks.
8. If timeouts persist while ECS is healthy, inspect RDS/Redis/external APIs instead of blindly adding ECS.
9. Make the smallest fix at the right layer; prefer rolling back the most recent image/rule if time-correlated.
10. Re-verify live HTTP requests, backend health, scaling behavior, and session continuity; archive evidence and write a postmortem.

## 20. Pitfalls to Avoid

| Mistake | Consequence | Replacement |
| --- | --- | --- |
| Two ECS instances placed in the same AZ | Single-AZ outage takes everything down | Spread across AZs and verify capacity |
| Pointing DNS at an individual ECS IP | Bypasses ALB, breaks failover | CNAME to ALB DNS name |
| Giving ALB backends public EIPs | Expands attack surface | Private ECS with SG restricted to ALB sources |
| Checking only ECS `Running` | Broken app still receives traffic | Readiness/ALB health + synthetic checks |
| Health check hitting auth/heavy DB queries | False unhealthy flags, DB overload | Lightweight, stable endpoint with matching method |
| Granting `FullAccess` to instances | One compromised ECS exposes broad cloud access | Least-privilege instance RAM role |
| Storing sessions/uploads on ECS disk | Lost on failover or scale-in | Redis/OSS/RDS per data type |
| Scaling ECS manually forever | Hard to maintain and distribute under load | ESS + versioned images/configs |
| Using CPU target tracking for every bottleneck | Fails on DB/queue saturation | Pick bottleneck-matching metrics; measure data tier too |
| Omitting warmup/draining | Errors when nodes boot or shut down | Lifecycle hooks, readiness, draining |
| Restarting all backends simultaneously | Total downtime despite ALB | Rolling/blue-green |
| Ignoring ALB fail-open | Falsely believing all-unhealthy drops traffic | Alert on all-unhealthy backends and keep recovery plans |
| Leaving `max` ECS unbounded | Runaway bills or DB overload | Min/max bounds, budgets, quotas, reviews |
| Testing failover by stopping production | Real user outage risk | Approved lab/staging drills |

## 21. Case Study: E-Commerce Platform on ECS + ALB

**Hypothetical context:** an e-commerce platform serving users in Vietnam runs a Spring Boot API on ECS in an Alibaba Cloud Region meeting data requirements. Baseline traffic is 150 RPS, surging to 900 RPS during promotions. Transactions use RDS, sessions/caches use Redis, and images use OSS/CDN. The business requires zero-downtime per-machine maintenance.

**Design decisions:**

1. One VPC with two app vSwitches across two AZs; public HTTPS ALB as entry point; private backend ECS.
2. `sg-shop-api` holding uniform ECS on port 8080, checking `/actuator/health/readiness`.
3. Multi-AZ ESS ECS scaling group with custom image versions, instance RAM role, and **`min=2, desired=2, max=8`** as a learning baseline to tune via load testing.
4. Target tracking on QPS/Backend or CPU after verifying which metric correlates with latency and load.
5. Scheduled scale-out ahead of marketing campaigns with warmup and scale-out failure alerts.
6. HA RDS with per-node connection pool caps, HA Redis for sessions, OSS for uploads, and SLS for logs.
7. CI/CD builds fresh images and triggers batched instance refreshes; never deploy via manual SSH across all ECS.
8. Monitor ALB 5xx, app p95, Healthy ECS count, RDS connections, ESS activities, and infrastructure spend.

### 21.1. Failure Drill Matrix

| Scenario | Expected Signal | Action |
| --- | --- | --- |
| One ECS Java crash | `/ready` fails; target turns Unhealthy | ALB shifts traffic to remaining Healthy ECS; ESS replaces if health mode matches |
| One AZ lost | ECS in that AZ vanish/fail | Surviving AZ serves within spare capacity; ESS recovers per RTO |
| RDS slows down | App latency/DB pools spike, potential 504 | Investigate RDS, throttle load, avoid blind scaling |
| Faulty image deployed | New ECS stays Unready or 5xx rises | Halt refresh, roll back to previous image |
| Request spike | QPS/backend and p95 climb | Auto Scale + pre-peak buffer; verify DB capacity |
| Bad SG edit | All health checks fail | Check ALB local IP sources, roll back SG change |
| Users lose sessions after scale-in | 401/logouts when switching nodes | Inspect external session store/tokens, remove node affinity |

**Success criteria:** ALB routes cleanly, single-ECS failures do not breach user SLOs, new ECS instances auto-register, user sessions survive node swaps, releases roll back cleanly, and costs stay within monitored budgets.

## 22. Capstone Exercise

A ticketing API receives up to 1,000 RPS peak. Load testing shows one ECS safely handles 200 RPS at target utilization. The customer requires surviving any single ECS failure while minimizing off-peak costs.

**Requirements:**

1. Calculate minimum ECS count under the capacity model; explain why N+1 adds extra headroom.
2. Diagram dual-AZ VPC/vSwitches, public/internal ALB, backend ECS, RDS/Redis/OSS, and monitoring points.
3. Specify inbound/outbound SGs for ALB and ECS, distinguishing client→ALB TLS from ALB→ECS traffic.
4. Define the ALB server group, health path, method, thresholds, and timeouts. Explain why ECS `Running` is insufficient.
5. Design the ESS group `min/desired/max`, instance configuration, target tracking, and warmup; state bootstrap assumptions.
6. Describe scaling out 2→4 and scaling in back to 2 using lifecycle hooks/draining.
7. Describe rolling instance refresh for a new image, parallel dual-schema DB compatibility, and rollback.
8. Write 10 acceptance tests: ECS failure, unhealthy app, AZ loss, DNS/TLS, zero backends, misconfigured SG, session continuity, load spike, failed bootstrap, and DB saturation.
9. Build a metrics & alerts table and roughly estimate cost across ECS hours + ALB LCU + EIP + logs.
10. Explain why ALB fail-open and changing ECS IPs must not be ignored in runbooks.

**Pass criteria:** no unnecessary public ECS exposure, SLO-aligned redundancy, app-accurate readiness checks, properly linked ESS server group, externalized state, and complete test/rollback/cost plans.

## 23. Self-Check Questions

**1. Does simply adding a second ECS share traffic automatically?** No. You need a routing entry point (ALB), DNS, and properly configured server groups.

**2. How do ALB and Auto Scaling differ?** ALB distributes traffic to backends; ESS adjusts ECS counts and syncs linked backend groups.

**3. Is "ECS Running yet ALB Unhealthy" a contradiction?** No. The VM is up, while the app/port/path may not be Ready or may be blocked by firewalls.

**4. Why place ECS instances in at least two AZs?** To avoid a single-AZ failure taking out every backend; still ensure the surviving AZ has enough capacity.

**5. Can scale-in lose data?** Yes, if data resides solely on the terminated ECS's disk or memory; externalize state.

**6. Why can ALB health checks cause Auto Scaling to replace many ECS instances?** When ESS uses LB health mode, a broken probe can mark the entire fleet unhealthy.

**7. Can sticky sessions replace a Redis session store?** Not completely. If a backend crashes or scales in, local sessions still vanish.

**8. Why are warmup and draining needed?** Warmup lets instances stabilize before affecting scaling metrics or taking load; draining lets active requests finish on removal.

**9. Under a DB bottleneck, does adding more ECS always help?** No; it can increase connection and query pressure on the DB.

**10. Will a dual-AZ setup always survive losing one AZ?** No. You also need sufficient spare capacity, HA data services, and tested failover.

## 24. Official Alibaba Cloud Documentation

The following links support cross-checking ECS, ALB, and Auto Scaling details during implementation. Regions, editions, quotas, APIs, and UI labels may change; verify current documentation against your real account:

1. [ECS – Data backup and high availability architecture](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-data-backup-mechanism-and-high-availability-architecture): multi-AZ ECS fleets, ALB/ESS, and data HA.
2. [ALB – Quickstart: IPv4 load balancing](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-an-alb-instance-to-provide-ipv4-services): dual-AZ ECS setup, server groups, ALB listeners, and DNS.
3. [ALB – Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group): ECS/ENI/ECI backends, weights, slow start, cross-zone, and connection draining.
4. [ALB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): paths, timeouts, source IPs, fail-open.
5. [ALB – Troubleshoot backend health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors): 403/404/405 errors, SGs, local IPs, and overloaded ECS.
6. [ALB – Connection draining](https://www.alibabacloud.com/help/en/slb/application-load-balancer/smooth-transition-of-alb-request-by-connection-graceful-interrupt): graceful removal and edition limits.
7. [ALB – Use Auto Scaling to manage backend servers](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-a-scaling-group-to-scale-an-alb-instance): linking ALB server groups to ESS.
8. [Auto Scaling – Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): multi-AZ VPC/vSwitches, min/max, health check modes.
9. [Auto Scaling – Create a scaling configuration](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-scaling-configurations-of-the-ecs-type/): instance types, custom images, RAM roles, and user data.
10. [Auto Scaling – Attach ALB server groups](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-attachalbservergroups): VPC and server group prerequisites.
11. [Auto Scaling – Target tracking scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/target-tracking-scaling-rules): CPU, ALB QPS/backend, warmup, target metrics.
12. [Auto Scaling – Use lifecycle hooks to ensure application availability](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/use-lifecycle-hooks-to-ensure-service-availability): controlling bootstrap and scale-in.
13. [Auto Scaling – Instance refresh](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-refresh): batched image replacement and feature limits.
14. [ECS – Deployment sets](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-43): controlling ECS placement to reduce correlated hardware failures.
15. [Auto Scaling – Overview](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling): scaling policy types and lifecycles.

**Summary:** a reliable ECS fleet is more than several servers behind one IP. A complete architecture combines **multi-AZ spread, private backends, accurate ALB health checks, reproducible scaling configs, bounded ESS policies, externalized state, draining/rollback-safe deployments, SLO monitoring, and cost estimation**. Only when these pieces are tested together does an ECS fleet become truly scalable and resilient.
