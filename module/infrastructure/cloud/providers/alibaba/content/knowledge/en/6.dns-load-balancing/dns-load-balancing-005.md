# Listeners, Backend Server Groups, and Health Checks on Alibaba Cloud

## Learning Objectives

After completing this lesson, learners can:

1. Explain the distinct roles of **listener**, **backend server group**, and **health check** in Alibaba Cloud's load balancing architecture.
2. Distinguish **Application Load Balancer (ALB)**, **Network Load Balancer (NLB)**, and **Classic Load Balancer (CLB)** to pick the right product for an application's protocol.
3. Design the end-to-end path **DNS → listener → forwarding rule → server group → backend**, including HTTPS, backend TLS, and multi-Availability Zone (AZ) applications.
4. Choose appropriate backend types, ports, weights, scheduling algorithms, backend add/remove strategies, and connection draining.
5. Configure health checks by protocol, path, Host header, port, status codes, interval, timeout, and healthy/unhealthy thresholds.
6. Understand health check limitations—especially when all backends report unhealthy—and diagnose 4xx/5xx, timeout, network, or application errors.
7. Build a hands-on lab for deploying, monitoring, and controlling costs for an API on ECS or ACK, while relating it to serverless integration where relevant.

## 1. Where These Three Components Fit in the Architecture

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy applications on ECS, containers, or serverless, secure them with VPC/RAM, and monitor operations. When running multiple application replicas, users should not manually pick individual servers for their requests. A load balancer accepts traffic at a stable address and forwards it to eligible backends.

Picture an online store running two ECS instances for its checkout service, one in AZ A and one in AZ B:

~~~mermaid
flowchart LR
    U["Internet Users"] --> DNS["DNS: api.shop.example.com"]
    DNS --> ALB["Internet-facing ALB"]
    ALB --> L80["HTTP listener :80"]
    L80 -- "Redirect HTTPS" --> L443["HTTPS listener :443 + certificate"]
    ALB --> L443
    L443 --> RULE["Forwarding rule: host/path"]
    RULE --> GROUP["Server group: sg-checkout"]
    GROUP --> ECS1["ECS-A 10.64.16.10:8080"]
    GROUP --> ECS2["ECS-B 10.64.17.10:8080"]
    GROUP -. "Health checks" .-> ECS1
    GROUP -. "Health checks" .-> ECS2
~~~

The **listener** determines what kind of traffic the load balancer accepts and on which port. The **server group** defines the backend pool and scheduling algorithm. The **health check** continuously evaluates whether a backend is eligible to receive new connections/requests. In ALB, **forwarding rules** decide which group a request goes to based on domain/path or other conditions.

Distinguish:

| Component | Answers the question | Example |
| --- | --- | --- |
| **DNS record** | Which endpoint does the client domain resolve to? | `api.shop.example.com` → ALB CNAME |
| **Load balancer instance** | Which VPC/Region/AZ does the ingress service run in? | Internet-facing ALB, two AZs |
| **Listener** | Which protocol/port is accepted and how is TLS/redirect handled? | HTTPS port 443, valid certificate |
| **Forwarding rule** | Which condition matches the request and which backend group handles it? | Host `api.shop.example.com`, path `/orders` |
| **Server group** | Which backends participate, at what port, weight, and algorithm? | ECS-A and ECS-B on 8080, weight 100 |
| **Health check** | Is the backend ready to serve? | `GET /actuator/health/readiness` returns HTTP 200 |
| **VPC / security group** | What traffic is actually permitted from LB to backend? | Open app port only from valid LB sources |

**Key takeaway:** DNS returns the address of the **load balancer**, not a list of backends for the client to fail over across. Health checks also do not replace DNS: they govern backend selection **after** traffic reaches the load balancer.

## 2. Choosing ALB, NLB, or CLB Properly

Alibaba Cloud offers several Server Load Balancer types, each with different limits, protocols, and health check models.

| Aspect | **ALB** | **NLB** | **CLB** |
| --- | --- | --- | --- |
| Primary layer | Layer 7, understands HTTP requests | Layer 4, handles TCP/UDP connections | Classic product supporting both Layer 4 and Layer 7 |
| Typical listeners | HTTP, HTTPS, QUIC per edition | TCP, UDP, TCPSSL | TCP, UDP, HTTP, HTTPS |
| Advanced rules | Domain, path, header, query/method per edition, redirect/rewrite | Primarily connection/port-based | Basic HTTP/HTTPS host/path, vServer groups |
| Backend groups | Server, IP, Function Compute; extended types in some editions | Server or IP | Default, vServer, primary/secondary |
| Health check configured primarily on | Server group or health-check template | Server group | Listener/forwarding rule and related backend group |
| Use cases | Websites, REST APIs, HTTP/2, HTTPS, gRPC under conditions | TCP services, UDP, high throughput, preserving connection traits | Legacy systems already on CLB or needing existing compatibility |

Edition options are subject to change. For instance, ALB Standard/WAF-enabled supports HTTPS health checks, whereas ALB Basic does not support HTTPS health checks; ALB Extensible has its own constraints. Before deploying, verify **edition, Region, protocol, and backend group type** in the corresponding product documentation.

**Service selection examples:**

- A Spring Boot API using HTTPS, routing `/orders` and `/catalog` to two backend groups → typically **ALB**.
- A custom TCP service that does not inspect HTTP paths or headers → consider **NLB**.
- An internal service already running stably on CLB with listeners and vServer groups → can remain on CLB config; do not apply ALB rules to CLB.

## 3. Listener: Client-Facing Entry Point and Protocol

### 3.1. What Is a Listener?

A listener attaches to a load balancer instance and accepts incoming connections on a defined **protocol + port**. It can use TLS certificates, security policies, timeouts, and forwarding/redirect rules depending on the product.

Example ALB serving a shop app:

| Listener | Client → ALB | Action | Backend behind listener |
| --- | --- | --- | --- |
| HTTP :80 | Cleartext HTTP | 301/302 Redirect to HTTPS :443 | Typically sends no business requests to backends |
| HTTPS :443 | TLS/HTTPS | Match Host and path then forward | `sg-checkout` or `sg-catalog` |
| HTTPS :8443 (if needed) | TLS/HTTPS on another port | Dedicated API per rule | Access-controlled `sg-admin` |

**Listener port and backend port are two separate concepts.** A listener accepts HTTPS on **443**, while the server group can use HTTP on **8080** or HTTPS on **8443** if supported by product config and backend. Never assume both ports must match.

### 3.2. HTTPS Termination and Backend Connectivity

When an HTTPS listener terminates TLS at ALB:

1. The client establishes a **TLS connection to ALB**, validating the domain certificate.
2. ALB decrypts the HTTP request to evaluate forwarding rules.
3. ALB opens or reuses a connection to a backend using the server group's **backend protocol**.
4. The backend returns a response; ALB sends it back to the client over the frontend HTTPS connection.

If the backend protocol is **HTTP**, the ALB → backend hop is not TLS-encrypted even though client → ALB is HTTPS. If **end-to-end HTTPS** is required, pick the HTTPS backend protocol and configure TLS on backends where supported by the ALB edition. **ALB Basic Edition** has restrictions on HTTPS backends; verify the edition before choosing.

~~~mermaid
flowchart LR
    C["Client"] -- "HTTPS :443" --> A["ALB HTTPS listener"]
    A -- "HTTP :8080 (option 1)" --> H["HTTP Backend"]
    A -- "HTTPS :8443 (option 2)" --> S["HTTPS Backend"]
~~~

Choose **only one appropriate backend protocol option** per server group; the diagram depicts two alternatives. If HTTPS backend is configured while the app listens only on HTTP, the TLS handshake will fail and ALB returns **502 Bad Gateway**.

### 3.3. Distinguishing ALB and NLB for TLS

- With **ALB**, an HTTPS listener terminates HTTP/TLS at Layer 7 so it can route by host/path.
- With **NLB**, a **TCPSSL** listener handles TLS via Layer 4 features; NLB does not turn into an HTTP path router.
- With **CLB**, an HTTPS listener forwards HTTP to backends per the product model; if TLS to backends is needed, evaluate ALB or TCP passthrough approaches.

Avoid using a vague label like "HTTPS load balancer" in designs; clearly document the protocol on each hop, certificate management, and where decryption occurs.

### 3.4. Certificates and Listener Security

Verify domain-matching certificates, expiration dates, private keys, TLS security policies, SNI for multi-host setups, and HTTP/2/gRPC protocols when used. Every public endpoint should be reviewed alongside:

- Opening only required client ports; do not expose admin ports publicly by default.
- HTTP → HTTPS redirect rules on listeners.
- WAF and application protections when required by the system.
- Internet-facing vs. internal-facing mode; an internal ALB is not reachable from the Internet by default.
- RAM permissions restricting who can modify listeners, swap certificates, or edit rules.
- Access logs and audit logs to investigate requests or configuration changes.

### 3.5. Forwarding Rules and Priority

ALB can route one HTTPS listener to multiple server groups by host/path.

| Illustrative condition | Action | Server group |
| --- | --- | --- |
| Host `api.shop.example.com`, path starts with `/orders` | Forward | `sg-orders` |
| Host `api.shop.example.com`, path starts with `/catalog` | Forward | `sg-catalog` |
| Host `admin.shop.example.com` | Forward under extra security policy | `sg-admin` |
| No special rule matched | Listener default action | `sg-default` or configured response |

Rules have defined priorities/conditions and actions. Review the exact evaluation order and match logic for your ALB version; if an overly broad rule is evaluated first, requests may miss the intended group. Name groups clearly and test with explicit Host/path requests.

## 4. Backend Server Group: Target Pool for Traffic Distribution

### 4.1. What Does a Server Group Contain?

A server group is a set of target backends carrying backend protocol, scheduling algorithm, health check, and (in some products) connection draining settings.

Example ALB group:

| Backend | AZ | Private IP | Backend port | Weight | Initial |
| --- | --- | --- | ---: | ---: | --- |
| ECS `checkout-a` | A | `10.64.16.10` | 8080 | 100 | Healthy |
| ECS `checkout-b` | B | `10.64.17.10` | 8080 | 100 | Healthy |

Backends in the same group can be added/removed during scaling or deployments. ALB server groups are managed independently of ALB instances and can be reused across listeners/ALBs where supported; however, protocol and network scope compatibility must hold.

### 4.2. Server Group Types by Product

| Service | Group type | Typical supported backends | Notes |
| --- | --- | --- | --- |
| **ALB** | **Server** | ECS, ENI, ECI | Backends in the same VPC as the server group |
| **ALB** | **IP** | Private IP addresses | Remote IPs subject to conditions; needs real routes across VPCs/on-prem |
| **ALB** | **Function Compute** | Function Compute functions | Functions in same Region; health checks have specific billing/conditions |
| **ALB Extensible** | DNS and specialized backends | Domains or extended services | Edition-dependent features, possibly in preview/allowlist |
| **NLB** | **Server** | ECS, ENI, ECI | Backends in same VPC as the group |
| **NLB** | **IP** | Private IPs in same VPC or reachable network | Can combine with CEN/VPN/Express Connect when needed |
| **CLB** | **Default server group** | Instance-shared backends | Suitable for simple setups |
| **CLB** | **vServer group** | User-defined backends/ports | Used with listeners or forwarding rules |
| **CLB** | **Primary/secondary group** | Two primary/secondary backends | Failover model with dedicated health check behavior |

**A server group type chosen at creation might be immutable.** Switching from ECS/ENI to remote IPs or Function Compute may require creating a new group and shifting traffic. A manually added IP address will not auto-update in the server group if the backend host is released or changes IP.

### 4.3. Weights and Scheduling Algorithms

Not all algorithms are supported identically across ALB/NLB/CLB.

| Algorithm | Principle | When to use |
| --- | --- | --- |
| **Round robin** | Cycles across eligible backends | Backend capacity is relatively uniform |
| **Weighted round robin (WRR)** | Distributes proportionally by weight | Stronger machines should take more requests |
| **Weighted least connections (WLC)** | Considers weight and active connection count | Varying request processing times, long-lived connections |
| **Consistent hash** | Maps request/connection attributes to backends | Need IP/attribute affinity, accepting uneven distribution |

Suppose two Healthy backends have weights **100** and **50**; under WRR with sufficiently high, uniform traffic, the theoretical ratio is:

\[
P(A)=\frac{100}{100+50}\approx 66.7\%, \qquad
P(B)=\frac{50}{100+50}\approx 33.3\%
\]

Actual ratios may vary due to health status, low traffic, connection reuse, algorithm internals, load balancer version, and rules. **Weight is not a rate limit or capacity guarantee.**

Setting **weight=0** (where supported) generally removes a backend from new scheduling; in ALB, a backend with weight 0 also **does not participate in health checks**. Hence `weight=0` does not prove a backend is Healthy. For controlled traffic draining, use supported deregistration/draining mechanisms and verify for your service edition.

### 4.4. Session Affinity and Stateful Applications

Load balancing does not share HTTP sessions across backends automatically. If an app stores sessions in `ECS-A`'s memory, a subsequent request hitting `ECS-B` can lose the session.

Approaches:

- Prefer **stateless APIs**, storing sessions or shared state in suitable stores like Tair/Redis or a database.
- If sticky sessions are required, review the product's session persistence/affinity mechanisms, expiration, and failure behavior.
- Do not assume consistent hashing guarantees every user request always lands on one backend in all scenarios.
- For long-lived connections, choose algorithms and connection draining accounting for concurrent connections.

### 4.5. Adding/Removing Backends and Connection Draining

When deploying a new version or scaling in:

1. Add new instances into the group using supported configuration/automation.
2. Wait until health checks report Healthy, and verify requests against the new version.
3. Raise weights or shift partial traffic if release policy requires canarying.
4. When retiring an old instance, stop sending new traffic using the product's backend removal/weight/draining mechanism.
5. Allow in-flight requests/connections to complete within the **grace period** before stopping the application.

**Connection draining** semantics vary by product and listener type. NLB can keep existing connections open until the draining timeout expires; ALB supports graceful request transitions when removing backends. Check service timeout limits and test with long-lived connections/WebSockets before using in production.

## 5. Health Checks: How a Load Balancer Decides Backend Eligibility

### 5.1. How Do Health Checks Work?

A health check periodically probes each backend, records pass/fail results, and changes state based on **consecutive count thresholds**.

~~~mermaid
stateDiagram-v2
    [*] --> Initializing
    Initializing --> Healthy: Sufficient successful checks
    Initializing --> Unhealthy: Sufficient failed checks
    Healthy --> Unhealthy: Reaches unhealthy threshold
    Unhealthy --> Healthy: Reaches healthy threshold
~~~

- **Healthy:** Backend satisfies probe conditions and can normally receive new traffic per algorithm and weight.
- **Unhealthy:** Backend consecutively failed probes; LB normally stops routing new requests/connections to it while Healthy backends remain.
- **Initializing:** Has not yet completed enough checks to decide, e.g., a newly added backend.
- **Disabled:** Checks are not run per config; the load balancer may continue routing requests to a broken backend.

**Health checks do not fix applications.** They are signals helping the LB steer away from broken backends. If all backends fail due to a shared dependency, health checks cannot conjure a healthy backend.

### 5.2. Configuration Location by Product

- **ALB:** Health checks live on the **server group**, optionally using a **health check template**. Per current documentation, health checks are enabled by default for standard backend groups; **Function Compute server groups** disable them by default, and enabling them counts probes as Function Compute invocations, potentially incurring charges.
- **NLB:** Health checks are configured per **server group**, with TCP/UDP-appropriate protocols, thresholds, and parameters.
- **CLB:** Health checks attach to **listeners** and related forwarding rules/backend groups; do not look for ALB's server-group health check UI inside CLB.

When an ALB listener uses multiple server groups, the Healthy/Unhealthy status shown at the listener level may be **aggregated**. A single failing backend or server group can make the listener show Unhealthy even while other backends still serve. When diagnosing, drill down into **server group → individual backend** before concluding the entire listener is down.

### 5.3. Health Check Types

| Probe | Evaluation method | What it detects | What it cannot prove |
| --- | --- | --- | --- |
| **TCP** | Checks connection/port (SYN and handshake) | Port accepts TCP connections | API processes cleanly, DB is ready, business logic works |
| **HTTP** | Sends HEAD or GET to a path and checks status code | Web app returns HTTP matching criteria | Every endpoint or every dependency works |
| **HTTPS** | HTTP probe over TLS channel | Backend serves HTTPS on matching port/protocol | Quality of all business flows |
| **UDP** | UDP probe/ICMP per product behavior | UDP service availability per probe logic | Equivalent to a successful application transaction |
| **gRPC** | Calls gRPC health check method per config | gRPC backend returns valid code | All business RPCs succeed |

Supported protocols depend on **listener, backend group, and edition**. ALB supports HTTP/HTTPS/TCP/gRPC health checks in appropriate editions; NLB offers TCP/HTTP/UDP probes; CLB has distinct constraints across TCP/UDP/HTTP/HTTPS listeners.

Never configure an HTTP health check against a TLS-only port if that endpoint requires HTTPS. A protocol mismatch can mark a healthy backend Unhealthy.

### 5.4. Commonly Tuned Parameters

| Parameter | Meaning | Illustrative example |
| --- | --- | --- |
| **Protocol** | TCP/HTTP/HTTPS/gRPC/UDP depending on product | HTTP for port 8080 API |
| **Port** | Backend port called by the probe | 8080, or leave blank to use backend port |
| **Path** | Liveness/readiness endpoint | `/actuator/health/readiness` |
| **Method** | HEAD or GET for HTTP | GET if endpoint does not support HEAD |
| **Host/domain** | `Host` header value when app checks host | `api.shop.example.com` |
| **HTTP status codes** | Set of codes considered Healthy | `2xx`, optionally `3xx` as needed |
| **Interval** | Time between probes | 5 seconds, illustrative value |
| **Response timeout** | Max wait for a reply | 3 seconds, illustrative value |
| **Healthy threshold** | Consecutive successes to become Healthy | 3 |
| **Unhealthy threshold** | Consecutive failures to become Unhealthy | 3 |

The values above are **design examples**, not rigid prescriptions for every LB type. Current ALB docs list common defaults: **interval 2 seconds, timeout 5 seconds, healthy threshold 3, unhealthy threshold 3**, and Healthy HTTP codes **2xx/3xx**. Valid ranges have specific API limits; verify against your product edition and traffic profile.

**Estimating detection time:**

If interval = **5 seconds** and unhealthy threshold = **3**, and a backend fails right after a successful probe, reaching three failed probes takes roughly **10–15 seconds plus timeouts and scheduling jitter**, depending on probe timing. This is an estimate to understand trade-offs, **not a failure detection SLA**. Multiple load balancer nodes may probe independently, causing actual probe logs to appear more frequently than the configured interval.

### 5.5. Choosing a Readiness Endpoint Over Port-Only Checks

Suppose a checkout app has TCP port 8080 open while its request worker threads are deadlocked. A **TCP health check can still pass**, yet customer checkout requests time out. An HTTP health check hitting a proper readiness endpoint can detect this inability earlier.

For Spring Boot:

| Endpoint | Meaning | Usage |
| --- | --- | --- |
| `/actuator/health/liveness` | Runtime process is still alive | Useful for process/container restart decisions |
| `/actuator/health/readiness` | Instance is ready to receive requests | Typically suited for deciding whether a backend gets new traffic |
| `/actuator/health` | Aggregate health per configured indicators | Inspect which dependencies are included |
| `/readyz` (custom) | Application-defined readiness policy | Useful for concise, stable readiness evaluation |

Do not assume these endpoints automatically verify every database, payment gateway, OSS, or event bus. With Spring Boot Actuator, configure health indicators and readiness intentionally. A failing shared dependency could mark **all backends Unhealthy simultaneously**, breaking standard routing or triggering fail-open mode.

Principles:

1. **Liveness:** Lightweight, minimal network dependencies; if liveness fails, a restart may be appropriate.
2. **Readiness:** Indicates whether the instance can process new requests; during deployment/migration it can flip Not Ready before shutdown.
3. Never use business endpoints requiring authentication, returning 301 to login, creating transactions, or writing data as health checks.
4. Never configure **HTTP 4xx/5xx as Healthy** just to make dashboards turn "green." Fix the path, method, Host header, or app issue instead.
5. Protect sensitive Actuator info; a minimal health endpoint may be called by the LB without exposing full metrics/config/env dumps.

### 5.6. Spring Boot Actuator Example

Add the Spring Boot Actuator dependency matching your Spring Boot version, then configure minimal settings:

~~~yaml
# application.yml – example for a Spring Boot app with Actuator
server:
  port: 8080

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

Under matching configurations, the readiness endpoint is `/actuator/health/readiness`. Verify the live path, returned status, and access policy before pointing ALB at it. Customize health indicators as needed rather than assuming readiness checks every dependency automatically.

Test directly on the backend host:

~~~bash
# From backend ECS or an authorized network
curl -i --max-time 5 http://127.0.0.1:8080/actuator/health/readiness

# If the app routes by domain/Host
curl -i --max-time 5 \
  -H "Host: api.shop.example.com" \
  http://10.64.16.10:8080/actuator/health/readiness

# Check only whether port is open (does not test app logic)
nc -vz 10.64.16.10 8080
~~~

The goal is returning **HTTP 200** when ready and a non-Healthy status per rules when not ready. An endpoint returning 200 while unable to process business requests due to backed-up queues or blocked dependencies produces a **false positive**; pair probes with metrics, synthetic tests, and real transaction monitoring.

## 6. Behavior When Backends Are Unhealthy and Failover Limits

### 6.1. One Backend Fails

Suppose two ECS instances A and B are both Healthy:

1. A stops processing or fails to answer probes.
2. After hitting the failure threshold, A transitions to **Unhealthy**.
3. The load balancer normally stops sending **new requests/connections** to A and routes them to B.
4. Once A recovers and hits the healthy threshold, it re-enters rotation per algorithm and weight.

When B absorbs all traffic, if it lacks sufficient capacity, B can also overload. Thus health checks **do not replace autoscaling, multi-AZ, capacity planning, and stress testing**.

### 6.2. All Backends Fail: Fail-Open / Best-Effort

This behavior is widely misunderstood:

- **ALB** docs describe **fail-open**: when every server in a server group fails health checks simultaneously, ALB can still forward requests to all backends per algorithm to avoid cutting off the entire service.
- **NLB** docs describe a similar **best-effort mode**: when all backends fail health checks, NLB still forwards requests to servers.
- For **CLB**, consult the corresponding listener/health check documentation rather than assuming identical behavior to ALB/NLB.

**Consequence:** Do not rely on failing probes to guarantee zero traffic reaches a backend. To halt traffic for maintenance, use product-verified backend removal/draining or listener/rule management.

Fail-open also explains why health checks can all be red while requests still hit the app and return 5xx. When investigating, check status at **backend, group, and listener** levels alongside active fail-open behavior.

### 6.3. Health Checks Only Verify Defined Conditions

| Scenario | Health check may report | Limitation |
| --- | --- | --- |
| Port 8080 open while API logic hangs | TCP Healthy | Does not prove business requests succeed |
| HTTP `/health` returns 200 while DB is down | HTTP Healthy | Endpoint fails to reflect critical dependencies |
| HTTP `/health` returns 403 due to auth filter | HTTP Unhealthy | App may still serve authenticated users fine |
| Both backends share a down DB | Both Unhealthy | ALB/NLB may fail-open; does not make DB healthier |
| Network from LB to backend is blocked | Unhealthy | Check routes/security/iptables/source IP, not just app |
| New backend has `weight=0` in ALB | Not probed | Cannot infer backend is Healthy from absence of alerts |

## 7. Health Check Source IPs and Network Controls

Health checks originate from load balancer nodes toward backend private IPs/ports. If OS firewalls or network ACLs block probes, the app may run fine yet get marked Unhealthy.

### 7.1. Do Not Reuse the Same Allowlist Across ALB, NLB, and CLB

| Product | Probe source per official docs | How to verify |
| --- | --- | --- |
| **Upgraded ALB** | **Local IPs** within the instance's vSwitch ranges | Inspect Local IPs and vSwitches on ALB instance details |
| **Non-upgraded ALB** | **100.64.0.0/10** per ALB documentation | Check upgrade status of the ALB instance in use |
| **NLB** | **Local IPs** of NLB in VPC, potentially multiple across AZs | View all NLB Local IPs and match against iptables/ACL |
| **CLB** | **100.64.0.0/10** for CLB health checks | Review CLB docs and verify OS firewall |

Never slap a **`0.0.0.0/0`** rule onto backends to fix health checks. Instead, identify valid LB sources and permit **exact sources/ports** across product, VPC, security groups, and host firewalls. Alibaba Cloud handles ECS security groups specially for certain probe sources; the crucial thing is avoiding accidental blocks by iptables/third-party firewalls, network ACLs, or bad routes.

### 7.2. Protecting Data and Backend Paths

- Choose **internal-facing** if the app serves internal systems only.
- Expose only strictly needed public listeners like 443; never put databases directly behind an LB to the public Internet without explicit approval.
- If full-path encryption is needed, use HTTPS backends where ALB supports it or appropriate TCP/TLS designs.
- Manage certificate lifecycles; check TLS policies, SNI, and client-IP forwarding.
- Never blindly trust client-sent **X-Forwarded-For/X-Forwarded-Proto** headers; trust only values set by verified proxies per product config.
- With NLB, evaluate **client IP preservation** or **Proxy Protocol** per group and listener type; confirm apps actually support that protocol before enabling.

## 8. How Does DNS Connect to a Listener?

For public APIs, the flow is typically **domain → ALB DNS CNAME → listener → backend**. Concrete steps:

1. Create an Internet-facing ALB or select an existing configured ALB.
2. Create an HTTPS listener, certificate, and forwarding rules.
3. Retrieve the ALB's **DNS name** from the console.
4. In Alibaba Cloud DNS or your current DNS provider, create a **CNAME** for `api.shop.example.com` pointing to the ALB DNS name.
5. Send HTTPS requests using the application's own domain name to verify routing/backends.

Per Alibaba Cloud documentation from **August 2026**, newer ALBs have upgraded domain policies: **do not use the ALB-provided DNS name directly as a business access URL**; it may return 403, be rejected, or redirect. Create a **custom domain + CNAME**; avoid hardcoding an A record to a single ALB VIP/EIP due to potential IP changes and multi-AZ distribution.

~~~text
api.shop.example.com          CNAME  <ALB-dns-name>
                               |
                               +--> ALB HTTPS listener :443
                                    |
                                    +--> sg-checkout :8080
                                    +--> sg-catalog  :8080
~~~

In the example above, angle brackets denote a placeholder; fetch the real DNS name from the console. Never assign a CNAME to a backend ECS or inside a **server group**. Monitor DNS TTL, resolver caches, and propagation windows on record edits. DNS handles name resolution, whereas backend health checks govern distribution inside the load balancer.

**Distinguish two concepts sharing the word DNS:** ALB Extensible Edition offers a **DNS-type server group** to use domains as backends under specific rules. That is completely different from a **public CNAME pointing an application domain to ALB**, and is unnecessary for a standard ALB.

## 9. Reference Design: Dual-AZ HTTPS API

### 9.1. Target Architecture

A retail app runs its API on two ECS instances in a private VPC; public HTTPS enters via ALB. The RDS database sits on a private network, images in OSS. ALB acts as the entry point; ECS instances need no direct Internet exposure.

| Component | Illustrative value | Reason |
| --- | --- | --- |
| Region | Singapore, Region ID picked in console | Close to users |
| VPC | `10.64.0.0/16` | Non-overlapping with connected networks |
| App vSwitch AZ A | `10.64.16.0/24` | ECS A |
| App vSwitch AZ B | `10.64.17.0/24` | ECS B |
| ECS A | `10.64.16.10:8080` | Checkout API version 1 |
| ECS B | `10.64.17.10:8080` | Checkout API version 1 |
| ALB | Internet-facing, two supported AZs | Distributes client requests |
| HTTP listener | `:80`, redirects to HTTPS | Minimizes plain HTTP access |
| HTTPS listener | `:443`, TLS certificate for `api.shop.example.com` | Encrypted public endpoint |
| Server group | `sg-checkout`, HTTP `:8080` | Two backends inside VPC |
| Routing | Host `api.shop.example.com`, path `/orders` | Forwards to `sg-checkout` |
| Health check | HTTP `GET /actuator/health/readiness`, port 8080 | Checks app readiness |
| DNS | `api.shop.example.com` CNAME → ALB | Stable access name |
| Monitoring | CloudMonitor, ALB access logs, app logs | Tracks latency/5xx/health |

For production, verify ALB AZ support, quotas, scaling behavior, network policies, and security rules. A two-AZ layout does not guarantee HA if the database is a single point of failure or both backends depend on an unredundant service.

### 9.2. Example Changes During a Release

The development team wants to roll out a new checkout version:

1. Provision ECS C in AZ B or a canary group per supported ALB features.
2. Verify HTTP readiness and smoke-test the new backend **before** sending live traffic.
3. Add ECS C to the target group and inspect health status in ALB.
4. Use appropriate weights/rules to shift partial traffic if release processes call for canarying.
5. Monitor 5xx, p95/p99 latency, and application logs.
6. Reduce traffic to old ECS instances, use draining/graceful shutdown, and ensure in-flight requests finish.
7. If errors spike, roll back rules/weights/backend groups per the tested plan.

During release, if the new version's readiness path is wrong, the backend may stay Unhealthy. Never disable health checks to force a rollout; fix the endpoint or probe parameters and retry.

### 9.3. Relationship with ACK and Function Compute

- **ACK:** Workloads can integrate with ALB via **ALB Ingress Controller** or compatible ingress mechanisms. The controller reconciles listeners, rules, and backend groups from Kubernetes manifests; avoid manually editing controller-owned resources where reconciliation will overwrite them.
- **Kubernetes readiness probes** and **ALB health checks** are separate mechanisms. Align endpoints, pod readiness timing, and scaling/rolling-update logic across both.
- **Function Compute:** ALB supports Function Compute server groups in eligible editions. Enabling health checks on this type can trigger invocations and costs; do not apply ECS port/ENI mental models to every serverless backend.

## 10. Console Workflow on Alibaba Cloud

Menu names may vary by console version. The workflow below targets **ALB**; for **NLB/CLB**, use their respective consoles and limits.

### Step 1 – Verify VPC, ECS, and App Port

- Confirm ECS A/B are running, hold private IPs in the selected VPC, and sit in target AZs.
- On each ECS, verify the app listens on port 8080 and the health endpoint returns expected status.
- Audit security groups, OS firewalls, and routes so ALB can reach backends.
- Apply tags/resource groups by environment and owner for cost and incident tracking.

### Step 2 – Create ALB Instance

In **ALB → Instances**, select Region, VPC, internet-facing or internal-facing, zones/vSwitches, and network settings. Ensure zones are supported and have enough free IPs. Check edition and billing/LCU/traffic models to monitor.

### Step 3 – Create Server Group

In **ALB → Server Groups**:

1. Create `sg-checkout` with type **Server**, choosing the VPC.
2. Select backend protocol **HTTP** if ECS serves HTTP :8080.
3. Choose **weighted round robin** for a simple start.
4. Enable health checks on the group: HTTP, GET, port 8080, path `/actuator/health/readiness`, status codes `2xx` or `2xx/3xx` per need.
5. Set timeout, interval, and healthy/unhealthy thresholds after measuring real latency.
6. Add ECS A/B, port 8080, equal initial weights.
7. Verify each ECS belongs to the group and check health status.

### Step 4 – Create HTTPS Listener

In **ALB instance → Listener**, create an HTTPS listener on port 443, attach the application domain's certificate, choose the backend group, and set forwarding rules. Optionally create an HTTP :80 listener with a **Redirect to HTTPS :443** rule. Verify TLS security policy, timeouts, access controls, and backend paths.

### Step 5 – Create DNS CNAME

Create a CNAME for your application domain pointing to the ALB's DNS name. Do not use the raw ALB name directly for business tests on instances subject to the upgraded domain policy. Verify DNS via resolver tools and test HTTPS using the real domain.

### Step 6 – Test Behavior and Handle Incidents

1. Send requests to `/orders` and inspect backend A/B logs.
2. Inspect status of listeners, groups, and individual backends.
3. Simulate a fault **on authorized lab resources**, e.g., stop the app service on ECS A; watch A transition to Unhealthy past the threshold.
4. Confirm new requests route to B while B stays Healthy.
5. Restart A, wait for Healthy, and verify traffic returns.
6. Check 4xx/5xx responses, CloudMonitor, access logs, and application state.
7. Clean up lab resources properly, verifying no unnecessary charges remain.

**Note:** Before creating or deleting billable resources, ensure you are in an authorized lab environment and understand budget caps. Validating logic via diagrams and local commands remains valuable when live provisioning is unavailable.

## 11. Troubleshooting Health Checks and Forwarding

### 11.1. Follow the Request Path

Check in order:

~~~mermaid
flowchart TD
    A["Does DNS CNAME point to the right ALB?"] --> B{"Is HTTPS listener active?"}
    B -- "No" --> L["Check port/certificate/listener status"]
    B -- "Yes" --> C{"Does forwarding rule pick the right group?"}
    C -- "No" --> R["Check Host/path/rule priority"]
    C -- "Yes" --> D{"Are backends Healthy?"}
    D -- "No" --> H["Probe protocol/path/Host/status/timeout"]
    D -- "Yes" --> E{"Can ALB connect to backends?"}
    E -- "No" --> N["VPC, SG, ACL, iptables, backend port"]
    E -- "Yes" --> F["Check backend TLS, logs, app 5xx, latency"]
~~~

**Never start by opening all ports.** Ask data-backed questions at each layer: DNS, listener, rule, group, probe, network, and application.

### 11.2. Symptom and Cause Table

| Symptom | Common causes | Where to check |
| --- | --- | --- |
| Domain does not resolve | Wrong CNAME, TTL cache, conflicting records | DNS provider, resolvers, and ALB name in console |
| Direct access to ALB DNS name returns 403 | New ALB domain policy or invalid Host | Use custom domain with CNAME, check listener/rules |
| Client TLS handshake fails | Wrong/expired cert, incompatible TLS policy | HTTPS listener, certificate, and TLS policy |
| HTTPS listener receives request but returns 404 | Rule mismatch or backend returns 404 | Host/path, default action, access logs, and upstream status |
| Backend HTTP health check 404 | Wrong path or missing endpoint | Test exact path/method/port/Host |
| Backend returns 403 to probes | Auth middleware, firewall, allowlist, or Host | Allow probes in proper scope, use minimal health endpoint |
| HTTP health check 400 | Invalid Host header, protocol mismatch, or malformed request | Configure health check Host, protocol, HTTP version |
| Backend reports 5xx | App bug or unavailable dependency | Application logs, metrics, and dependency status |
| ALB returns 502 on forward | Wrong backend protocol, TLS handshake failure, connection reset | Compare HTTP/HTTPS backend, listener, and 502 logs |
| 504/timeout reaching backend | Slow app, timeout, or network link | ALB/backend timeouts, latency, network, and load |
| One ECS receives no traffic | Unhealthy, `weight=0`, wrong group/port | Backend status, weight, rule, and server group ID |
| Entire group red yet still gets traffic | ALB fail-open or NLB best-effort when all backends fail | Per-node health status, app errors, shared dependencies |
| Probes fail even though `curl localhost` returns 200 | LB source blocked, different Host/path, wrong port | Local IP/100.64 range as applicable, SG/ACL/iptables, test from LB network |
| Too many probes in logs | Multiple LB nodes check independently | Adjust interval if appropriate, separate probes from user requests |
| Traffic piles onto one ECS | Weight/algorithm/hash, few clients, or other backends Unhealthy | Group algorithm, weights, health status, active connections |

### 11.3. Using ALB and Backend Status Codes to Isolate Faults

ALB access logs can record ALB's **`status`** and the backend's **`upstream_status`**. Compare them:

- If both codes match, the backend application likely generated the error.
- If ALB returns **502/504** with no corresponding backend response, investigate ALB ↔ backend communication errors and timeouts.
- If requests miss the expected backend, inspect forwarding rules and status/weights first.

Per 2026 Alibaba Cloud docs, use **ALB instance diagnostics**, health check status, and access logs before editing configurations. When health checks are Unhealthy, inspect the specific server group rather than relying solely on listener-level status colors.

### 11.4. When All Nodes Are Marked Down by a Shared Failure

For example, an app ties readiness to calling RDS, and both ECS instances point to an RDS under maintenance. When RDS drops, both readiness probes return 503 and the entire group goes Unhealthy. On ALB, **fail-open** may engage, sending traffic back to both failing servers.

Remediation:

1. Distinguish failure of an **individual backend** from failure of a **shared dependency**.
2. Decide carefully what readiness should verify; avoid marking every instance unready for an optional dependency.
3. Implement timeouts, circuit breakers, controlled retries, and fallbacks in the app for appropriate dependencies.
4. Design HA for RDS or data services; a multi-backend ALB does not eliminate a database single point of failure.
5. Set dedicated alerts for **all backends Unhealthy**, 5xx rates, latency, and dependencies.

## 12. Controlling Availability, Performance, and Cost

### 12.1. Metrics and Logs to Monitor

| Signal | Meaning | Action |
| --- | --- | --- |
| **Healthy/unhealthy backend count** | How many backends are eligible for traffic | Alert when dropping or reaching 0 |
| **HTTP 4xx/5xx, upstream status** | Client/ALB/backend errors | Pinpoint error origin |
| **Request count / QPS** | Request volume per listener/rule | Scaling and capacity planning |
| **Latency p95/p99** | API tail latency | Detect overload or slow dependencies |
| **Active connections** | Currently open connections | Tune algorithm, draining, app limits |
| **Health check failure reasons** | Wrong path, timeout, connection refused | Fix backend-specific cause |
| **ECS/ACK CPU, RAM, network, logs** | Backend resource utilization | Auto Scaling and troubleshooting |
| **ALB/NLB usage/LCU, EIP/data transfer** | Load balancing and bandwidth costs | Budgeting, cost allocation, optimization |

Alibaba Cloud provides **CloudMonitor** and access logging via integrated products (such as **Simple Log Service** for ALB). Enable appropriate logs, retention, and alerts before incidents hit. Health check status alone is insufficient to measure end-user experience.

### 12.2. Design Mistakes That Inflate Cost

- Running both a public ALB and a public NLB for a simple service without clear justification.
- Leaving idle instances/listeners/groups running after labs.
- Setting overly frequent Function Compute health checks without accounting for invocations.
- Routing requests across unnecessary zones/Regions, raising transfer costs.
- Generating excessive logs or retaining them too long; omitting project cost-allocation tags.
- Picking an ill-suited algorithm that overloads one backend, forcing unnecessary scaling.

Charges depend on LB type, instance edition, LCU/connections/traffic, public network/EIP, logs, and accompanying services. Always check the **Billing page of the specific ALB/NLB/CLB in use** rather than extrapolating from sample prices.

### 12.3. Shared Operational Responsibility

Alibaba Cloud operates the LB infrastructure within service boundaries; customers manage listener configs, certificates, server groups, health endpoints, RAM permissions, routing, security groups, backends, scaling, and recovery. A multi-AZ load balancer only pays off when backends and dependencies are also engineered for fault tolerance.

## 13. Hands-On Lab: Building Load Balancing and Testing Failover

**Context:** A shop project runs a Spring Boot API on two ECS instances in the same VPC across different AZs; each ECS listens on HTTP 8080. Users access `api.shop.example.com` over HTTPS; the system must continue serving when one ECS fails.

### Task A – Design

Create a table covering:

1. Load balancer type and rationale.
2. Public listener: protocol/port, TLS cert, HTTP→HTTPS.
3. Server group: backend type, protocol, port, algorithm, weight, ECS/AZ.
4. Health check: protocol, path, method, status codes, interval, timeout, thresholds.
5. DNS CNAME, security groups/backend firewalls, and health check source IPs.
6. Monitoring, budget, rollback steps, and handling all-backends-unhealthy.

**Sample output:** ALB HTTPS :443 → HTTP :8080 group, ECS-A/ECS-B weight 100, HTTP GET readiness returning 200; DNS CNAME to ALB. Verify both backends Healthy before shifting production traffic.

### Task B – Distribution Math

Suppose two backends have weights 80 and 20, both Healthy, using WRR. Over many independent requests totaling 1,000 requests:

\[
E[A] \approx 1000 \times \frac{80}{100} = 800,\quad
E[B] \approx 1000 \times \frac{20}{100} = 200
\]

These are **estimates**, not strict guarantees. Explain how consistent hashing, connection reuse, or an Unhealthy backend can skew actual counts.

### Task C – Failure Detection and Recovery

In an authorized lab environment:

1. Use `curl` to verify each ECS's readiness endpoint.
2. Verify DNS CNAME and HTTPS listener using the application domain.
3. Confirm requests reach both ECS instances when both are Healthy.
4. Stop the application service on ECS-A, monitor health checks, and confirm ECS-B handles new requests.
5. Restart ECS-A and check recovery back to Healthy.
6. Intentionally misconfigure the health check path in the lab, observe Unhealthy, then restore it.
7. Analyze the **both backends Unhealthy** case: explain ALB fail-open, required alerts, and health check limitations.

Never simulate real outages in production. If working theoretically, complete state/routing tables and describe expected outcomes based on official docs.

### Task D – Scenario Analysis

| Symptom | Possible cause | Evidence to collect |
| --- | --- | --- |
| Client hits ALB DNS name directly, gets 403 | New ALB domain policy | Custom domain CNAME, listener logs |
| ECS returns 200 on `curl localhost` yet Unhealthy | ALB probes blocked or wrong path/Host | Local IP/iptables/ACL, method, and Host |
| ECS-B receives no requests | Unhealthy, `weight=0`, or wrong group | Listener rules, group ID, backend status |
| ALB returns 502 after enabling backend HTTPS | Backend still speaks HTTP only | Group protocol config, TLS handshake logs |
| Both ECS report Unhealthy yet requests still arrive | ALB fail-open | Backend group, health history, access logs |
| Removed ECS-A yet WebSockets dropped | Inadequate draining/timeout | Active connections and grace period |

### Pass Criteria

The lab passes when the learner can diagram the request path, explain listener/group/health check roles; design a dual-AZ system; demonstrate via logs/status or grounded test tables that single-backend failure is detected; explain fail-open; lock down ports properly; and monitor costs.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Equating listener port with backend port | Requests sent to wrong port | Define client protocol/port and backend protocol/port separately |
| Picking ALB for arbitrary UDP | Outside L7 capabilities | Use NLB/CLB for UDP as supported |
| Picking HTTPS backend when ECS speaks HTTP | TLS handshake fails, returning 502 | Match backend protocol or enable real TLS on ECS |
| Pointing DNS A to a single ALB IP | Breaks multi-AZ DNS design | Use CNAME to ALB DNS name |
| Calling ALB's raw DNS name as production URL | Risk of 403/rejection under new policies | Use organization domain and CNAME |
| Sharing one server group for services with different policies | Incompatible health checks/paths/ports | Split groups by service, protocol, and readiness |
| Relying on TCP probes for full app health | Port open while business logic fails | Use HTTP readiness and app metrics |
| Treating 4xx/5xx as Healthy to keep dashboards green | Broken backends keep taking traffic | Fix auth, path, Host, or endpoint issues |
| Disabling health checks when backends fail | LB keeps routing to broken servers | Find root cause and restore probes |
| Assuming all backends Unhealthy stops all traffic | Overlooks fail-open/best-effort | Learn ALB/NLB behaviors, add all-unhealthy alerts |
| Blocking probe source IPs using another product's rules | False negatives and traffic loss | Verify specific Local IPs/ranges of the LB |
| Missing routes or SGs to backends | Listener stays active yet requests fail | Check VPC, ACL, SG, iptables, and port |
| Setting `weight=0` assuming backend is still health-checked | Undetected unready backends | Account for ALB's `weight=0` behavior |
| Ignoring sessions and draining | Dropped sessions/requests during swaps | Stateless apps, shared sessions, graceful shutdown |
| Monitoring only health checks | Misses 5xx, latency, or dependency failures | Track error rates, p95/p99, logs, synthetic checks |

## 15. Self-Check Questions

**1. How do listeners, server groups, and health checks differ?**

Listeners accept traffic on a specific protocol/port; server groups contain backends receiving distributed traffic; health checks evaluate which backends are eligible for new traffic.

**2. Is it valid for an API to serve HTTPS :443 to clients while ECS listens on HTTP :8080?**

Yes, if ALB terminates TLS on the HTTPS listener and the group uses backend protocol HTTP on port 8080. If ALB→ECS encryption is needed, use HTTPS backends with proper server TLS configured.

**3. ALB returns 502 after switching backend protocol to HTTPS, while ECS only serves HTTP. Why?**

ALB attempts a TLS handshake against an HTTP backend and fails; align backend protocol with the real service.

**4. Two Healthy ECS instances have weights 100 and 50; how does WRR split traffic?**

Theoretically about 2:1 given enough comparable requests. Real distribution depends on connection behavior, algorithm details, and individual backend states.

**5. Does a passing TCP health check prove the API can query RDS?**

No. TCP only checks port/connectivity. Use HTTP readiness checks and app metrics/synthetic transactions to assess application health.

**6. Why do access logs still show requests when an entire ALB group is Unhealthy?**

ALB has a fail-open mechanism when all backends fail simultaneously; it can continue forwarding per algorithm. Fix the shared root cause and alert on app errors.

**7. Why might an HTTP health check receive 403 while valid users call the API fine?**

Probes can be blocked by authentication, IP filters, or Host headers; use a minimal health endpoint with the right method/path/Host.

**8. Should static ECS IPs be put into DNS so clients fail over themselves?**

Normally point DNS CNAME to ALB; ALB handles distribution and health checks. DNS TTL and caches cannot replace backend failover.

**9. Can NLB use IP-type server groups to reach on-premises backends?**

Yes, in supported scenarios using **private IPs** and real network interconnects such as CEN; adding arbitrary public IPs as backend IPs is unsupported.

**10. During scale-in or rolling deployments, do health checks replace connection draining?**

No. Health checks govern eligibility for **new** traffic; draining/graceful shutdown handles existing connections/requests per service mechanisms.

## 16. Glossary

| Term | Meaning |
| --- | --- |
| **ALB** | Application Load Balancer, Layer 7 load balancing for HTTP/HTTPS and related features |
| **NLB** | Network Load Balancer, Layer 4 load balancing for TCP/UDP and supported protocols |
| **CLB** | Classic Load Balancer, legacy SLB product |
| **Listener** | Component receiving client requests on a protocol/port |
| **Forwarding rule** | Rule determining request handling and target server group |
| **Backend server group** | Set of backends participating in load balancing and distribution settings |
| **Weight** | Traffic distribution weight in supported algorithms |
| **WRR** | Weighted Round Robin |
| **WLC** | Weighted Least Connections, distributes by connection load and weight |
| **Health check** | Probe evaluating backend status against predefined criteria |
| **Healthy threshold** | Consecutive successful probes required to transition to Healthy |
| **Unhealthy threshold** | Consecutive failed probes required to transition to Unhealthy |
| **Fail-open** | When all backends are Unhealthy, some LBs continue forwarding per policy |
| **Connection draining** | Mechanism allowing active connections/requests to finish when removing a backend |
| **CNAME** | DNS record mapping one domain name to another DNS name |
| **TLS termination** | Decrypting TLS at the load balancer before processing requests |
| **End-to-end HTTPS** | Encrypting both client→LB and LB→backend where supported |
| **Readiness** | Application state indicating readiness to receive new requests |
| **Liveness** | Signal indicating the application process is still alive |
| **LCU** | Load Balancer Capacity Unit, billing/capacity unit for certain LBs |

## Official Reference Documentation

Sources verified against Alibaba Cloud documentation updated in **2026**. Configurations, features, pricing, and limits can differ by Region/edition; read the exact guide for your version when deploying.

1. [Application Load Balancer – What is ALB?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb).
2. [ALB – Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group).
3. [ALB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).
4. [ALB – Listener forwarding rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-forwarding-rules-for-a-listener).
5. [ALB – End-to-end HTTPS encryption](https://www.alibabacloud.com/help/en/slb/application-load-balancer/end-to-end-data-transfer-over-https).
6. [ALB – Configure a CNAME record](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb).
7. [ALB – Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).
8. [ALB – Error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description).
9. [NLB – Server groups](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-a-server-group).
10. [NLB – Health check overview](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/).
11. [NLB – Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-exception-troubleshooting-method).
12. [CLB – Listeners](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/listener-overview/).
13. [CLB – Server groups](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/backend-server-overview).
14. [CLB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/configure-and-manage-health-checks).
15. [CLB – Health check FAQs](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/support/faq-about-health-checks).

**Remember:** For a load balancer to serve reliably, you need the right **entry path** (DNS/listener), **forwarding path** (rules/server group/port/protocol), **health signals** (probes/thresholds), **networking and access controls** (VPC/SG/TLS), and **live observability** (logs/metrics and failure tests). A green Healthy badge on a dashboard is only one piece of evidence that a system is serving properly.
