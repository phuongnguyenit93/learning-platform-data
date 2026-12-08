# Load Balancer Reports Backend Unhealthy

An ordering **Spring Boot** system deployed on Alibaba Cloud has three ECS backends behind an **Application Load Balancer (ALB)**. The app is still running and `curl localhost:8080` returns HTTP 200, yet the ALB console displays **Unhealthy** on the server group. Some teams rush to change healthy status codes to `2xx,3xx,4xx,5xx` or disable health checks to force instances into service. That approach lets genuinely broken backends keep receiving orders, worsening the incident.

Similar scenarios occur with **Network Load Balancer (NLB)**, **Classic Load Balancer (CLB)**, or **ACK ALB Ingress**: wrong health check port/path/Host, JVM binding loopback, Security Group/iptables rules, probing HTTP on an HTTPS port, Pods not ready, RDS timeouts slowing health responses, or CPU/connection exhaustion. Handling this properly requires separating four questions: **what is the load balancer probing**, **does the probe reach the exact backend**, **how does the backend respond**, and **does that state reflect the ability to serve customers**.

This lesson belongs to the **Troubleshooting** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module scope covers building and operating applications on Alibaba Cloud across RAM, VPC, ECS, OSS, RDS, containers, serverless, event integration, security, monitoring, and cost. This lesson focuses on **diagnosing, fixing, and verifying** Unhealthy backends on ALB/NLB/CLB, especially for Java 17+/Spring Boot 3.x on ECS and ACK. IP addresses, hostnames, namespaces, and thresholds in examples are **hypothetical**—use them only in a sandbox or replace them with verified configs from authorized environments.

**Operational rule:** Never open backend ports to `0.0.0.0/0`, never disable TLS verification, never mark HTTP 4xx/5xx as healthy just to turn dashboards green, and never disable production health checks to hide root causes.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish ALB, NLB, and CLB and how each performs Layer 4/Layer 7 health checks.
2. Read **Healthy/Unhealthy/Initializing/Disabled** states and identify listeners, server groups, backend IDs, ports, and failure reasons.
3. Explain `interval`, `timeout`, `healthy threshold`, `unhealthy threshold`, method, path, Host, protocol, and allowed status codes.
4. Understand the difference between **Unhealthy** status and client-facing **502/503/504**, especially **fail-open behavior when all ALB/NLB backends are unhealthy**.
5. Trace the probe path from load balancer to backend private IP, covering VPC/vSwitch, SG, NACL, iptables, routes, and K8s networking.
6. Reproduce the exact probe via `curl`, `nc`, `ss`, logs, and authorized packet captures.
7. Find Java/Spring Boot bugs involving `server.port`, `server.address`, Actuator `/readyz`/`/livez`, Spring Security, reverse proxies, JDK, CPU/heap, connection pools, and thread starvation.
8. Diagnose ACK ALB Ingress annotations, Service selector/targetPort, endpoints, Pod readiness, and controller reconciliation.
9. Build a safe recovery runbook without turning a health check failure into public exposure or a widespread outage.
10. Set up observability, controlled fault testing, alert thresholds, and post-recovery business verification.

## 2. Health Check Is a Separate Protocol from User Traffic

~~~mermaid
flowchart LR
    C["Client via HTTPS 443"] --> L["ALB HTTPS Listener"]
    L --> R["Forwarding rule / Server group"]
    R --> B1["ECS/ACK Backend A: 8080"]
    R --> B2["ECS/ACK Backend B: 8080"]
    HC["ALB health-check workers"] -. "HTTP HEAD/GET /readyz :8080" .-> B1
    HC -. "HTTP HEAD/GET /readyz :8080" .-> B2
    B1 --> J["Spring Boot"]
    B2 --> J
~~~

**Client → listener** and **health checker → backend** do not necessarily share the same protocol, port, or path:

- Users open `https://api.example.invalid/orders` via ALB listener 443.
- ALB may **terminate TLS** at the listener and speak HTTP to backend `10.0.1.20:8080`.
- Health checks may send **HTTP GET /readyz** to port 8080; they do not hit the client's public URL.
- If backends serve HTTPS, configure backend protocol/TLS and health-check protocol per edition support.
- If the check is TCP, it proves only that the port accepts connections, not that the API can place orders.
- If a backend group is attached to multiple rules, listener status **can be aggregated**, not just the state of the server serving the user route you inspect.

Therefore, `curl https://public-domain/` succeeding **does not disprove** that a specific backend is unhealthy: the request may route to another backend or a different rule.

## 3. Distinguishing ALB, NLB, CLB, and ACK Ingress

| Component | Common Layer & Mechanism | Where to Check Health Config | Key Points |
|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS/gRPC, supports TCP checks per edition | ALB → Server Groups → Health Check; Listener → status | Health checks usually attach to server groups; configure status codes, Host, and path |
| **NLB** | L4 TCP/UDP/TCPSSL per config, with TCP/HTTP/UDP probes | NLB → Server Groups/Listeners | NLB uses Local IPs; TCP probes can generate connection reset logs |
| **CLB** | Classic L4/L7 listeners | CLB → Instances → Listener → Health Check | Listener Error can stem from just **one** unhealthy backend |
| **ACK ALB Ingress** | K8s Ingress controller syncs ALB rules/server groups | K8s Ingress + Service + EndpointSlice + ALB console | Manual console edits get reconciled by controller; annotations control health-check config |
| **Spring Boot Actuator** | App-level HTTP health | `/actuator/health`, `/livez`, `/readyz` per config | Returns HTTP 200/503 per health group; does not automatically equal LB status |

**Never apply ALB annotations to NLB/CLB** or use Deployment rollbacks to directly tweak ALB server groups if infrastructure is managed by GitOps/IaC. Identify **product, resource owner/controller, and Region** first.

## 4. How Is a Backend Evaluated as Healthy?

For ALB HTTP health checks, the system sends probes at an interval; responses must arrive before timeout and match allowed HTTP codes. A backend normally transitions state after a **number of consecutive measurements** to avoid dropping nodes on a single transient packet loss.

Fields to record:

| Field | Hypothetical Example | How It Causes Unhealthy |
|---|---|---|
| Protocol | `HTTP` | HTTP probe hitting HTTPS-only port → TLS mismatch |
| Method | `HEAD` | App endpoint supports only GET → 405 |
| HTTP version | `HTTP1.0`/`HTTP1.1` | Proxy/Host routing handles versions differently |
| Host/domain | `orders.example.invalid` | Backend virtual host differs → 404/403/421 |
| Path | `/readyz` | App exposes `/actuator/health` or `/api/health` → 404 |
| Backend port | `8080` | Java binds 8081 or 127.0.0.1 → refused |
| Health-check port | Blank → uses backend port | Overridden to 80 while app runs on 8080 |
| Allowed status codes | `http_2xx` | Endpoint returns 301/302/401/503 |
| Response timeout | 5 seconds | JVM stalled or dependency slows probe |
| Interval | 2 seconds | Too long slows detection; too short increases probe load |
| Healthy/Unhealthy threshold | 3/3 | Flapping when backend is unstable |

The values 5s, 2s, 3/3 are **documented ALB defaults as of 2026** for many configs, not mandatory values across all products/editions. Check the actual server group and Ingress annotations; do not assume defaults if templates/overrides apply.

### 4.1. Healthy Does Not Guarantee Business Correctness

A `/health` endpoint always returning 200 even when RDS is disconnected keeps the host Healthy while `POST /orders` fails. Conversely, if the endpoint checks **every** secondary dependency and an email service goes down, it might return 503 and pull the entire app out of rotation even though ordering still works. Design checks to reflect **readiness to serve requests for that backend role**, with cheap timeouts and no fan-out or cascading restarts.

## 5. First Steps When Receiving an Unhealthy Alert

Perform **read-only** steps before changing configs:

1. Confirm **whether there is real impact**: are customers seeing 5xx/timeouts, or is an aggregated listener merely flagging one unhealthy server?
2. Record incident UTC/local time, service scope, Region, ALB/NLB/CLB ID, listener port, server group ID, and backend IDs/private IPs/ports.
3. Count **Healthy / Unhealthy / Initializing** backends, AZ distribution, target weights, and when status degraded.
4. Correlate timeline against Spring Boot deploys, image/probe updates, security group/IaC changes, RDS failover, node scaling, and certificate rotations.
5. Read active check config: protocol, method, version, Host, path, timeout/interval/thresholds, status codes.
6. Reproduce the probe to the **exact backend** from a network able to reach its private IP; record status/latency and HTTP headers.
7. Inspect listener/server group forwarding rules and how many backends have **weight > 0**.
8. Check logs/metrics: ALB access logs/SLS, Java/NGINX logs, CloudMonitor ECS/ALB, ARMS traces, ACK events.
9. Assess repair risk: one failing target or all targets? Can healthy targets carry traffic?
10. Pick the smallest evidence-backed change, canary/verify, and document before–after state.

Never immediately run `systemctl restart` on all servers or delete security group rules, as that destroys evidence or widens the outage.

## 6. Symptom Patterns: Where to Start?

| Scenario | High Probability | First Diagnosis |
|---|---|---|
| Right after creating server group, **all Unhealthy** | Wrong path/method/port/protocol or SG | Compare health check config against backend listener binding |
| Only one ECS Unhealthy | Dead process, host firewall, disk/CPU, route | Probe that ECS directly and check host metrics |
| After new version rollout | Health endpoint changed, slow startup, Spring Security | Compare old/new version configs and readiness |
| All targets in one AZ Unhealthy | vSwitch/NACL/route/network/ALB node | Scope by AZ and Local IP sources |
| Unhealthy only during peak traffic | CPU/heap/GC, connection/thread pools, RDS | p95/timeouts/queues/FDs/cgroup |
| 401/403 | Health endpoint blocked by auth/WAF/Nginx policy | Inspect security chain, Host, and source |
| 404 | Wrong path/context-path/virtual host | HEAD/GET, Host, and route mapping |
| 405 | HEAD rejected by handler/proxy | Switch check to GET if endpoint supports it |
| 301/302 | HTTP→HTTPS redirect or login redirect | Check `Location`; probe with right protocol/path |
| Client-side 502/503/504 | May differ from health-check failure | ALB `status` vs `upstream_status` and target logs |
| K8s Pod Ready yet ALB Unhealthy | Two separate check layers, port/policy/annotation mismatch | Ingress–Service–Endpoints–ALB target |
| Health flapping | Timeout near threshold, connection leaks, probes blocked on some nodes | Multiple samples, timeline, and packet capture |

### 6.1. Do Not Confuse Listener Status with Individual Backends

ALB can aggregate listener health across **multiple server groups**: if one backend in one server group is unhealthy, listener status may display Unhealthy even while remaining backends serve normally. On CLB, **Error** at the listener can also originate from a single backend; **Initializing** means initial checks are running, and **Disabled** means health checks are turned off.

Always drill into **backend-level health details** rather than declaring "system down" from one red badge.

## 7. Critical Distinction: Fail-Open When All Backends Fail

ALB and NLB have documented **fail-open / best-effort** behavior: when **all servers in a server group** fail health checks, the load balancer may still **forward requests to those unhealthy backends** according to its load-balancing algorithm instead of dropping 100% of traffic. This preserves serving chance in case the health checker itself is misconfigured; it **does not guarantee requests succeed**.

Implications:

- **"All Unhealthy" does not guarantee ALB returns 503 for every request.**
- Customers may see 200 on some requests and 502/504 on others.
- Disabling health checks "to prevent downtime" may merely **hide the status** without fixing the root cause.
- If no backend exists, none is attached to the server group, or **weight = 0**, that is a separate config state; ALB may return 503 for having no eligible target.
- CLB behavior must be checked against CLB product/listener docs—do not copy ALB fail-open assumptions onto CLB.

**Note:** on ALB, backends with weight 0 **do not participate in health checks**. Seeing a weight-0 backend in a server group does not prove it is being checked or serving traffic.

## 8. Commands to Verify the Service on Linux ECS

Run only on authorized ECS instances, and **do not edit configs** without a change plan.

~~~bash
# 1. Which process is listening on port 8080?
sudo ss -ltnp | grep ':8080'

# 2. Health endpoint from the host itself:
curl -i --max-time 5 http://127.0.0.1:8080/readyz

# 3. Probe the ECS's private IP (substitute actual address):
curl -i --max-time 5 http://10.0.1.20:8080/readyz

# 4. TCP reachability on host; requires netcat if not installed:
nc -vz -w 3 10.0.1.20 8080

# 5. Process/service status (if managed by systemd):
systemctl status order-api --no-pager
journalctl -u order-api -n 100 --no-pager

# 6. Listeners and sockets per process:
sudo ss -s
sudo ss -ant state close-wait | head -30
~~~

Interpretation:

- `127.0.0.1:8080 OK` yet `10.0.1.20:8080 refused`: usually app binds loopback or host firewall/routing blocks it.
- Both refused: Java did not start, bound another port, container port mapping is wrong, or process crashed.
- TCP OK yet HTTP 404/401/503: application/proxy/routing layer answered, not necessarily SG.
- TCP timeout: packet filtering (SG/NACL/iptables), route/return path, congestion, or target unresponsive.
- Testing solely from the ECS itself does not prove the LB source IP is allowed; test from an **authorized VPC source** and inspect packet captures/backend logs along the probe path.

### 8.1. Spotting Misconfigured `server.address`

Suppose Spring Boot was accidentally configured with:

~~~yaml
server:
  address: 127.0.0.1
  port: 8080
~~~

Now the service accepts only local loopback requests; ALB connecting to the private ECS IP gets refused. In a proper private-backend architecture, omit `server.address` so Spring Boot binds compatible interfaces by default, or bind the exact private interface.

Never fix this by opening port 8080 to the public Internet; simply listen on the backend private network and restrict network policy to **exact LB sources**.

## 9. Reproducing the Exact HTTP Probe: Method, Host, Path, and Version

A simple `curl http://localhost:8080/` often misleads. ALB may send `HEAD /readyz HTTP/1.0` with Host set to the **private IP** or a configured domain.

~~~bash
# Mimic the exact health check:
curl -sS -v -I --http1.0 --max-time 5 \
  -H 'Host: orders.example.invalid' \
  http://10.0.1.20:8080/readyz

# If the actual health check method is GET:
curl -sS -v --http1.1 --max-time 5 \
  -H 'Host: orders.example.invalid' \
  http://10.0.1.20:8080/readyz

# Print status and latency across repeated runs:
curl -sS -o /dev/null -w 'code=%{http_code} time=%{time_total}\n' \
  --max-time 5 http://10.0.1.20:8080/readyz
~~~

Do not rely on `GET` when the server group checks `HEAD` and a proxy/app rejects HEAD; conversely, if switching to GET, ensure the endpoint is **safe, idempotent, and performs no writes**.

### 9.1. Virtual Host Case

~~~text
HEAD /readyz HTTP/1.1
Host: 10.0.1.20

HTTP/1.1 404 Not Found
~~~

Yet with the exact Host:

~~~text
HEAD /readyz HTTP/1.1
Host: orders.example.invalid

HTTP/1.1 200 OK
~~~

This signals upstream Nginx/Ingress virtual-host routing depends on `Host`. Set the right **Health Check Domain Name**, or expose a Host-independent health route if policy permits. Do not alter production listener routes solely because a health check lacked a Host header.

### 9.2. When Checks Return HTTP 301/302

If HTTP 80/8080 redirects to HTTPS, ALB might accept `http_3xx` under some configs, yet **a redirect proves only that the web server can redirect**, not that the backend API is ready. Prefer probing the **direct backend path/protocol** returning 200 rather than blindly broadening allowed status codes.

## 10. Health Check Source IPs: Upgraded ALB, Legacy ALB, NLB, and CLB

This frequently prolongs outages because older guides cite one CIDR for every load balancer.

| Product/State | Health Probe Source per 2026 Docs | What to Check |
|---|---|---|
| **Upgraded ALB** | **Local IP** drawn from ALB's **vSwitch CIDR** | View Local IPs and vSwitch in ALB console; permit private path to backends |
| **Non-upgraded ALB** | Reserved range `100.64.0.0/10` | Ensure OS firewall/SG/NACL/custom routes do not block it |
| **NLB** | **Local IP** of NLB in VPC, potentially across multiple AZs/IPs | Inspect all Local IPs, OS firewall/routes/ACLs |
| **CLB** | Reserved range `100.64.0.0/10` for health checks | Check iptables/third-party security; CLB docs note no extra SG rule needed by default |

These rules depend on the **exact LB product and version/upgrade state**. For **upgraded ALB**, troubleshooting docs require backend ECS Security Groups to permit traffic from the vSwitch CIDR holding Local IPs to backend/check ports; for **NLB**, docs generally note no separate ECS SG rule is needed for health probes while OS firewalls/ACLs must permit Local IPs. For **CLB**, CLB FAQ notes no separate ECS SG rule is needed for `100.64.0.0/10`, yet host firewalls still matter. **Never mix rules** across products.

Never copy an `iptables -D` command from a runbook without verifying the targeted rule and change approval: deleting the wrong rule can unintentionally expose access. Allow **only the minimal IP/object scope per product docs**, never the whole Internet.

## 11. Network Path and Failure Types When Probes Never Reach the Server

~~~mermaid
flowchart TD
    LB["LB health-check source IP"] --> ROUTE["VPC/vSwitch/route"]
    ROUTE --> ACL["Network ACL / Security Group"]
    ACL --> HOST["Host firewall: iptables/nftables/firewalld"]
    HOST --> IFACE["ECS private NIC: port listener"]
    IFACE --> PROXY["Nginx/Envoy/Container port"]
    PROXY --> APP["Spring Boot endpoint"]
    APP --> RESP["HTTP status / TCP response"]
    RESP --> RETURN["Return path to LB"]
~~~

A process to locate where packets drop:

1. Retrieve actual source IPs from ALB/NLB/CLB console and backend private IPs; record vSwitch/Region/AZ.
2. Verify listener and server group mappings, backend port vs health-check port.
3. Check Security Group inbound/outbound rules, NACLs, and custom routes.
4. On ECS, run `ss -ltnp`: is the listening IP/port right?
5. Probe from an **authorized VPC client**, not solely localhost.
6. If needed, run a short `tcpdump` scoped by IP/port, avoiding sensitive payloads.
7. Separate **SYN never arrives**, **SYN arrives without SYN-ACK**, **HTTP arrives yet server errors**, and **response never returns**.
8. If crossing VPN/Express Connect/on-prem backends, inspect return paths and asymmetric routing.

### 11.1. What Do TCP Packets Reveal?

| Observation | Possible Cause | Investigation Direction |
|---|---|---|
| No SYN reaches backend | SG/NACL/VPC/route/LB target mapping | Network path and exact IP |
| SYN arrives, server sends RST | Port not listening, host rejects | Process/container/service binding |
| SYN arrives, no SYN-ACK | Host firewall, backlog, kernel, return path | Packet capture/iptables/conntrack |
| TCP handshake finishes, HTTP 404/401 | Path/Host/security filter | App/proxy |
| TCP handshake finishes, response 503 | App readiness/dependency | JVM logs/RDS/metrics |
| Host returns HTTP 200 yet LB Unhealthy | Different source IP/method/Host/port, thresholds | Reproduce exact probe and check LB logs |
| Normal SYN/ACK yet real requests 504 | Slow app, upstream timeout, or MTU/large payloads | Traces/per-request logs |

**Host packet captures require authorization** and may capture sensitive data. Capture minimal metadata over short windows; store artifacts per policy and never upload to public channels.

### 11.2. Minimal Packet Capture

~~~bash
# Run only with authorization and approval; substitute real LB source IP.
# -nn skips DNS lookups; -c bounds packet count; -s 96 truncates payload.
sudo tcpdump -nn -s 96 -c 50 \
  'tcp and host 10.0.0.25 and port 8080'

# Do not capture all traffic indefinitely;
# if no packets appear, verify source IP/port first.
~~~

`10.0.0.25` is an example only. An ALB/NLB may have multiple Local IPs; filtering on a single IP does not prove **no probes arrive** from the remaining IPs.

## 12. Debugging Security Groups, NACLs, and Firewalls Without Reducing Security

Inspect in order:

- **ECS Security Group:** inbound for the **LB's source IP/CIDR and real port**; avoid any-port/any-source. Verify outbound/return traffic is not blocked by custom policies.
- **VPC NACL:** ACLs can be stateless; verify both directions and ephemeral source/destination ports per design.
- **Linux firewall:** iptables/nftables/firewalld and security agents/host IDS can drop probes.
- **WAF/HTTP firewall:** deny rules by IP, rate, User-Agent, or hostname can block HEAD/GET; separate LB→backend from client→LB.
- **Route tables:** custom routes on backends toward probe ranges can create asymmetric responses; for non-upgraded ALB, check custom routes for `100.64.0.0/10`.
- **Container policies:** Kubernetes NetworkPolicy or CNI rules must allow traffic from ALB to Pods/Nodes per target mode; do not assume host SG alone suffices.
- **Nginx/Envoy:** allow/deny rules, `real_ip`/`X-Forwarded-For` trust, default server, and health endpoints.

Never allowlist `100.64.0.0/10` for an upgraded ALB **just because an old blog post said so**; verify instance type and Local IPs first.

## 13. HTTP/HTTPS, TLS, and gRPC Protocol Mismatches

An ALB listener may terminate HTTPS 443 while the backend speaks plain HTTP 8080. **Listener protocol**, **backend protocol**, and **health-check protocol** are distinct settings.

| Listener → Backend | Health Check | Scenario |
|---|---|---|
| HTTPS 443 → HTTP 8080 | HTTP `/readyz` 8080 | Valid when ALB terminates TLS and security design permits HTTP backend hop |
| HTTPS 443 → HTTPS 8443 | HTTPS `/readyz` 8443 | Requires an ALB edition supporting HTTPS backends/health checks and valid TLS |
| HTTP 80 → HTTP 8080 | HTTPS 8080 | Mismatch if Java serves only cleartext HTTP |
| HTTPS 443 → HTTP 8080 | TCP 8080 | Verifies port is open only, not app readiness |
| gRPC backend | gRPC health check with service/status semantics | Requires compatible gRPC health service/protocol/edition |

Per product docs, **ALB Basic** does not support HTTPS backends/HTTPS health checks; **ALB Standard and WAF-enhanced** provide corresponding support. Some **ALB Extensible Edition** features support only HTTP/TCP health checks. Check the current edition/Region matrix rather than assuming an HTTPS listener automatically supports HTTPS backends.

### 13.1. Easily Confused Errors

- `curl http://backend:8443` returns `400 Bad Request` because the server expects TLS.
- `curl https://backend:8080` fails handshake because the port serves plain HTTP.
- Client→ALB HTTPS succeeds, yet backend mTLS lacks a client cert and upstream fails.
- Wrong backend cert SAN/trust chain causes handshake rejection if the proxy verifies backend certs.
- gRPC app does not implement the health method; HTTP probes to a gRPC port return 404/405/415.

**Never use `curl -k` to conclude TLS is healthy**; it bypasses certificate verification. For mTLS/private CAs, supply the proper CA bundle, SNI/Host, and authorized client certificate.

## 14. HTTP Status Codes: Each Code Points to a Different Layer

| Response | Common Explanation | Action |
|---|---|---|
| **200** | Endpoint succeeded | Still verify source IP/Host and business SLIs |
| **204** | Endpoint OK with empty body | Valid if 2xx allowed |
| **301/302** | HTTP→HTTPS or login redirect | Inspect `Location`; prefer a non-redirecting health route |
| **400** | Malformed HTTP/Host/protocol | Check HTTP version/headers/port |
| **401** | Authentication required | Health route unpermitted or LB lacks auth |
| **403** | Source IP/WAF/security policy denied | Check allowlists for LB sources |
| **404** | Wrong health path/context path/vhost | Reproduce Host/method/path |
| **405** | HEAD/GET method mismatch | Align method or handler |
| **429** | App/proxy rate limit | Exempt internal health probes safely without bypassing global security |
| **500** | Bug/exception in endpoint | Check Java stack traces and dependencies |
| **502** | Proxy/upstream returned invalid response | Check Nginx/gateway/ALB logs and backend protocol |
| **503** | App Not Ready/maintenance/overload | Inspect readiness dependencies/CPU/connection pools |
| **504** | Gateway timeout | Measure latency/network/JVM/RDS; increase timeout only with evidence |

**Never configure `http_4xx` or `http_5xx` as allowed healthy codes just to force Healthy status.** ALB docs warn this keeps sending traffic to genuinely failing backends.

### 14.1. When HTTP Checks Return 405

If `/readyz` handles only `GET`, switch ALB **Health Check Method** from `HEAD` to `GET` (where policy and product support it) instead of adding `405` to success codes. In Spring MVC, HEAD may be supported indirectly for GET handlers, yet proxies, filters, or custom handlers can behave differently; **measure actual behavior on the exact port and path**.

## 15. Designing Spring Boot Health Endpoints by Role

Spring Boot Actuator provides separate **liveness** and **readiness** health groups. In Kubernetes, `liveness` asks "is the process alive and unblocked?", while `readiness` asks "can this instance accept requests?". If the management server runs on a **separate port** from the app, HTTP health on the management port can return 200 even if the main request connector fails; Spring Boot supports mapping liveness/readiness onto the **main application port**.

### 15.1. Illustrative Spring Boot 3.x YAML

~~~yaml
server:
  port: 8080
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

With the Actuator dependency and a supported Spring Boot version, `add-additional-paths: true` exposes `/livez` and `/readyz` on the **main server port**. In some configurations, `/actuator/health/liveness` and `/actuator/health/readiness` are also exposed per rules. **Verify actual mappings** with `curl`; do not assume default paths if Actuator is missing from the build or security/filters altered routing.

### 15.2. Choosing `/readyz` vs `/livez` for LB

- **ALB HTTP health checks** should probe a **readiness endpoint that is lightweight and accurately reflects ability to serve** that backend's role.
- **Kubernetes `livenessProbe`** typically targets `/livez` and should avoid calling RDS/OSS/third-party APIs directly, preventing mass Pod restarts during a shared dependency outage.
- **Kubernetes `readinessProbe`** typically targets `/readyz` and may check **strictly required dependencies** under tight timeouts.
- If a shared RDS outage makes every Pod return 503 readiness, ALB/NLB may trigger fail-open or abnormal traffic shifts; design **circuit breakers, degrade modes, caching, maintenance responses, and global incident handling**.
- **Synthetic business monitoring** stays separate from health endpoints: validate orders/DB/OSS/integrations to measure real user experience.

**Do not cram every dependency into one health endpoint** if doing so cascades failures globally; equally, never return 200 unconditionally when the app cannot serve requests.

## 16. Spring Security: Health Routes Returning 401 or 403

In Spring Boot apps with Spring Security, filter chains may demand JWT/OIDC auth for every route, including ALB probes that send no Authorization header. The solution is **permitting read-only access to a minimal health endpoint** exposing minimal info, paired with **network-level restrictions** for LB sources.

Spring Security 6 example, **illustrative snippet only**:

~~~java
@Configuration
@EnableWebSecurity
class WebSecurityConfig {

    @Bean
    SecurityFilterChain appSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/readyz", "/livez").permitAll()
                .requestMatchers(HttpMethod.HEAD, "/readyz", "/livez").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

Proper imports, dependencies, and auth strategies are required; this is an **instructional snippet**, not a complete Java file. An app not using OAuth2 Resource Server should not copy the whole chain blindly. With multiple filter chains or Actuator mappings, verify **chain ordering** and actual routes. Never call `permitAll()` on `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, `/actuator/shutdown`, or business URLs just to unblock health checks.

### 16.1. Processing Layers Ahead of Spring Security

If Nginx, an API gateway, or Ingress enforces allow/deny rules or auth redirects, requests can get **401/403/404 before reaching the JVM**. Compare Nginx access logs against Spring logs; if the JVM never sees the probe, tweaking `SecurityFilterChain` alone will not fix it.

## 17. Java Overload: Service Running Yet Health Times Out

ALB marking backends Unhealthy after long uptime or during peak hours often traces back to resource exhaustion:

| Signal | Possible Cause | Evidence |
|---|---|---|
| Sustained 95–100% CPU | Hot loop, GC, crypto, overload | ECS/ACK CPU, JVM profiles |
| Memory near limit/OOMKilled | Heap/off-heap/direct buffers, memory leak | Container events, GC, heap |
| Exhausted worker thread pool | Slow controllers, blocking I/O, thread leak | Thread dump, Tomcat metrics |
| Rising Hikari pending | RDS pool saturation, slow queries/leaked connections | Hikari metrics, RDS max connections |
| Steady growth in `CLOSE_WAIT` | App not closing sockets after peer closed | `ss`/socket owners, code review |
| TCP SYN backlog drops | Listen backlog/CPU overloaded | `netstat -s`, `ss -s` |
| 100% Disk I/O | Logs/swap/temp files, full disk | `iostat`, disk usage |
| Probe timeout during deploy | Cold start, class initialization, schema migration | Startup logs, readiness timeline |
| Nginx returns 502 | Java upstream crashed or wrong Nginx config | Nginx error log + Java log |

### 17.1. Read-Only Commands to Know

~~~bash
# Requires shell access; tools may be absent in minimal images.
uptime
free -h
df -h
top -b -n 1 | head -25
ss -s
ss -tan state close-wait | head -30
netstat -s 2>/dev/null | grep -i -E 'listen|drop|overflow' | head

# Only for valid Java processes when JDK tools exist:
jcmd <JAVA_PID> Thread.print > /tmp/order-api-thread-dump.txt
~~~

Thread dumps may include sensitive request names/URIs; store internally and restrict file permissions. Never take mass dumps while a JVM is short on disk or CPU. In containers, JRE images may omit `jcmd`; use approved ARMS JVM instrumentation/diagnostics instead.

### 17.2. Do Not Solve Timeouts by Raising Check Timeouts Indefinitely

Increasing timeout from 5s to 60s can curb startup false negatives, yet it also **delays removing genuinely broken servers**. Inspect the latency distribution of the **health endpoint**, JVM GC, RDS pool wait, and network; adjust thresholds only after understanding the cause.

## 18. NLB: TCP/UDP Checks and `Connection reset by peer`

NLB differs from ALB HTTP checks:

- **TCP check** confirms a backend TCP port responds; it cannot verify controller/business readiness.
- **HTTP check** uses HEAD/GET on configured port/path for TCP listeners as supported.
- **UDP checks** evaluate via ICMP and UDP probes or custom responses; they behave differently from TCP.
- NLB uses **Local IPs**; account for all Local IPs across AZs and firewall routes.
- When **all backends are unhealthy**, NLB can enter **best-effort mode** and continue forwarding.
- An NLB TCP health check may complete the handshake and immediately send **RST**; seeing `Connection reset by peer` in backend logs is **not automatically an app bug** if correlated with probes. Still, do not ignore all resets, since real users can also experience resets.

### 18.1. When TCP Check Is Healthy Yet Java API Fails

Tomcat's accept socket can remain open while worker threads are stuck, DB pools are exhausted, or the app returns 500. For HTTP services behind NLB, consider L7 HTTP health checks over TCP where supported; combine with independent **synthetic tests/SLIs** for full coverage.

## 19. CLB: Listener Status and Legacy Probe Sources

For CLB, listener states typically appear as **Healthy, Error, Initializing, Disabled**. `Error` does not always mean all backends are down: inspect listener details to check backend/port/failure reason. CLB health checks originate from the reserved `100.64.0.0/10` range; host security software or iptables on ECS can block it even when SG looks right.

Per CLB docs, health check frequency can look higher than expected because multiple cluster nodes probe independently. Never disable health checks solely due to noisy GET/HEAD access logs; filter or categorize health probes in SLS while retaining aggregate metrics to catch failures.

### 19.1. Diagnostics Do Not Replace Incident-Time Capture

**CLB instance diagnostics** inspects a recent time window (docs cite roughly the last 15 minutes); running it hours after recovery can miss the root cause. **Further diagnostics** also has OS support limits. Capture timestamps and logs during the incident rather than relying solely on post-hoc diagnostics.

## 20. ACK ALB Ingress: Two Independent Health Layers

For ACK:

~~~mermaid
flowchart LR
    LB["Alibaba Cloud ALB"] --> SG["ALB target group"]
    SG --> ENDP["Pod IP or Node target:port"]
    INGRESS["K8s Ingress + annotations"] --> CTRL["ALB Ingress Controller"]
    CTRL --> LB
    SERVICE["K8s Service selector/port/targetPort"] --> ENDP
    DEPLOY["Deployment/Pods + readinessProbe"] --> SERVICE
    ENDP --> JAVA["Spring Boot /readyz"]
~~~

Identify the **actual target type in the server group** per controller/mode (Pod IP or node/backend). A Ready Pod does not prove the **ALB health check** passes; ALB might probe the wrong target port, path, or Host, or get blocked by NetworkPolicy/SG. Conversely, ALB seeing a TCP-healthy target does not guarantee the Kubernetes Pod is Ready.

### 20.1. An Important Difference in Defaults

- For **ALB server groups created manually via console/API**, health checks are normally **enabled by default**.
- In **ACK ALB Ingress annotations**, configuration docs list `alb.ingress.kubernetes.io/healthcheck-enabled` as **defaulting to `"false"`**. When actively enabling health checks for Ingress-managed server groups, explicitly set `"true"` and verify the reconciled resource.

Never infer Ingress controller defaults from console product defaults.

### 20.2. Example Ingress with Explicit Health Check

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: order-api
  namespace: shop-prod
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-path: "/readyz"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-httpversion: "HTTP1.1"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-code: "http_2xx"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "5"
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "2"
    alb.ingress.kubernetes.io/healthy-threshold-count: "3"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "3"
spec:
  ingressClassName: alb
  rules:
    - host: orders.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
~~~

**Prerequisites:** ALB Ingress controller/AlbConfig and Service `order-api` already exist with a matching Cluster/IngressClass and valid target registration. This example illustrates health check settings only—omitting TLS listeners/certificates, AlbConfig, Security Groups, Namespace provisioning, HPA, and NetworkPolicy. Current docs prioritize `healthcheck-code` when `healthcheck-httpcode` is also present; avoid specifying both to prevent debugging confusion.

### 20.3. Service `port` and `targetPort`

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: shop-prod
spec:
  selector:
    app: order-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Explanation:
- Ingress points to **Service port 80**, not necessarily the Pod port directly.
- Service routes to **container target port 8080** via EndpointSlices/Pod selectors.
- ALB server groups display ports/targets based on how the controller registers backends; inspect **actual server group targets** instead of assuming "health check must be 80."
- If Service `selector` is wrong, **Endpoints are empty** even though Pods are Running.
- If `targetPort` is wrong, K8s builds an EndpointSlice, yet the app is not listening on that port.

### 20.4. Controlled ACK Inspection Commands

~~~bash
# Run only with a kubeconfig scoped to your namespace.
kubectl -n shop-prod get ingress order-api -o wide
kubectl -n shop-prod describe ingress order-api
kubectl -n shop-prod get svc order-api -o wide
kubectl -n shop-prod get endpointslices -l kubernetes.io/service-name=order-api
kubectl -n shop-prod get pods -l app=order-api -o wide
kubectl -n shop-prod describe deployment order-api
kubectl -n shop-prod get events --sort-by=.lastTimestamp | tail -30
~~~

If Pods are Ready yet ALB is Unhealthy, check **Ingress annotations → Service port/targetPort → server group targets → health path/source IP/network**. If both Pods are NotReady and ALB is Unhealthy, start with **Spring Boot readiness, startup logs/CrashLoop, image pulls, resource limits, and DB connectivity**.

Never edit the ALB console manually and forget to update Ingress YAML: the controller can reconcile it back, causing health flapping.

## 21. Liveness, Readiness, ALB Health, and Synthetic Tests Complement Each Other

| Mechanism | Target Checked | Purpose | If Misconfigured |
|---|---|---|---|
| K8s `startupProbe` | Pod/container | Gives JVM enough initialization time | Pod restart loop on cold start |
| K8s `livenessProbe` | Pod/container | Restarts wedged/unrecoverable processes | Dependency outage triggers mass Pod restarts |
| K8s `readinessProbe` | Pod/container | Keeps NotReady Pods out of K8s Service | Overly strict check → 0 endpoints |
| **ALB health check** | LB backend target | Stops routing new traffic to failed backends when healthy ones exist | Wrong path/Host → pulls healthy backends |
| **Synthetic business monitor** | End-to-end user journey | Catches RDS/OSS/order failures despite 200 probes | Bad test design mutates real orders |

A sound design for Spring Boot:
1. `/livez`: internal process health only, avoiding shared dependencies.
2. `/readyz`: verifies app accepts requests, optionally checking **critical dependencies** within tight budgets.
3. ALB probes `GET /readyz` on the main server port where appropriate.
4. Synthetic order/invoice checks run from monitoring using fake tenants and idempotency keys without real payments.
5. SLIs/alerts span ALB, ARMS, and RDS so root causes stay visible when any layer degrades.

## 22. Client 502/503/504 Does Not Equal Backend Health Status

### 22.1. ALB Access Logs Help Distinguish Causes

In ALB access logs delivered to **Simple Log Service (SLS)**, compare:

- `status`: HTTP code ALB returned to the client.
- `upstream_status`: code returned by the backend (if any).
- Request/target/timing/host/path fields to trace routing; exact schema varies by product/log version.

| `status` | `upstream_status` | Likely Interpretation |
|---|---|---|
| 502 | 502 | Backend Nginx/gateway directly returned 502; inspect upstream app |
| 502 | `-`/empty | ALB received no valid response; check TCP/protocol/reset/timeout |
| 503 | 503 | Backend directly returned 503 |
| 503 | `-` | ALB did not forward: possibly QPS limit, empty/weight-0 target group, or unmatched route |
| 504 | `-`/other | Backend slow/timeout/network; inspect traces and timings |
| 200 | 200 | This request succeeded; another backend may still be Unhealthy |

**Never conclude from a single status code.** A client 503 can come from ALB QPS throttling rather than health status. Per ALB docs, header `ALB-QPS-Limited: Limited` indicates throttling; an unmatched Host/path on ALB Ingress can fall through to a default forwarding rule pointing to an empty server group and return 503.

### 22.2. Why Can an ALB Ingress Default Rule Return 503?

When a request fails to match any Ingress domain/path, the controller may route to a **default forwarding rule** backed by an empty server group. Requests get 503 even while the main app server group is Healthy. Test with the **exact Host header and path** rather than deleting default rules or opening ports. If ALB flags a specific group Unhealthy, investigate that server group separately.

### 22.3. Health 200 Yet Real Requests 502

ALB health probes are tiny; real requests carry large headers/bodies, HTTP keep-alive, OSS uploads, or long DB calls. Hidden issues include:

- Backend accepts health probes yet its **connection pool is exhausted** during order processing.
- Malformed HTTP headers/responses on business routes.
- MTU/fragmentation affecting only large payloads.
- Per-route auth/WAF/third-party connection timeouts.
- ALB backend protocol mismatch in a different server group.
- One target broken while others remain Healthy, skewing traffic distribution.

Therefore, **health checks and client SLIs** must be monitored side by side.

## 23. Which Logs and Metrics Cut MTTR?

| Source | Signals to Capture | Purpose |
|---|---|---|
| ALB server group/Listener | Healthy/Unhealthy counts, reason, target ID, weight, check config | Know actual health state |
| ALB access logs in SLS | `status`, `upstream_status`, path, host, target, latency | Distinguish ALB vs backend 5xx |
| ALB CloudMonitor | QPS, 4xx/5xx, backend response time, connections | Confirm customer impact |
| ECS CloudMonitor | CPU, memory, disk IOPS, network, instance status | Detect overload/host failures |
| ARMS Java application | Controller latency/errors, JVM heap/GC, Hikari/dependencies, traces | Pinpoint app causes |
| SLS Java structured logs | `requestId`, `traceId`, `releaseVersion`, exceptions, health path | Correlate deploys and errors |
| ACK events | Pod NotReady/CrashLoopBackOff, scheduling, image pulls, OOMKilled | Detect K8s-specific failures |
| NIS diagnostics | Instance/network/health-check diagnostic summary | Assist locating config issues |

### 23.1. Minimal Java Structured Logs

~~~json
{
  "service": "order-api",
  "environment": "prod",
  "releaseVersion": "2026.11.29-rc1",
  "requestId": "test-0001",
  "traceId": "trace-example",
  "path": "/readyz",
  "method": "GET",
  "status": 503,
  "durationMs": 1245,
  "healthGroup": "readiness",
  "errorCode": "READINESS_FAILED",
  "backendId": "ecs-example",
  "timestamp": "2026-11-29T08:00:00Z"
}
~~~

This is an illustrative internal schema, not a required ALB/SLS log format. Never log Authorization headers, credentials, session tokens, DB passwords, or user PII. For high-volume health probes, aggregate metrics or sample logs, yet preserve enough signal to catch flapping.

### 23.2. High-Frequency Health Checks Are Not Automatically DDoS

ALB/NLB/CLB run multiple forwarding nodes performing independent checks. A 5s interval does not strictly equal one request/5s **per backend**, because multiple nodes probe concurrently. Never block LB source IPs just because access logs show many HEAD/GET requests; doing so will mark your own backends Unhealthy.

## 24. Tuning Timeout/Interval/Threshold for SLOs

Approximate model for detection latency:

\[
T_{\mathrm{detect}} \approx N_{\mathrm{fail}} \times I
\]

With unhealthy threshold `N_fail = 3` and interval `I = 2s`, the time from the last passing check to three consecutive failures is roughly **4–6 seconds plus timeouts/jitter and scheduling**, not a rigid 6-second SLA. With a 5s probe timeout, probes can overlap or shift depending on node count and implementation.

### 24.1. Trade-Offs

- **Small interval**: faster detection, higher probe QPS and sensitivity.
- **Small timeout**: faster eviction of sluggish servers, yet sensitive to transient spikes; base on health p99 and network latency.
- **Low unhealthy threshold**: quick target removal, yet prone to flapping on jitter.
- **High healthy threshold**: slower traffic recovery, yet prevents premature rotation of unstable servers.
- **TCP health protocol**: lower app CPU, yet misses HTTP/app failures.
- **L7 `/readyz`**: closer to true readiness, yet affected by app/security/dependencies.

Change only one evidence-backed variable at a time rather than simultaneously raising timeouts, enabling 5xx allowed codes, and disabling checks—otherwise you cannot tell which change worked.

## 25. Layered Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["ALB/NLB/CLB reports backend Unhealthy"] --> B{"Right backend ID/port/group?"}
    B -->|"No"| B1["Fix registration/Ingress/Service mapping"]
    B -->|"Yes"| C{"Local service listening on private IP:port?"}
    C -->|"No"| C1["Fix process, port, bind address, container mapping"]
    C -->|"Yes"| D{"Does probe source reach backend?"}
    D -->|"No"| D1["Check LB Local IP, VPC, SG, ACL, route"]
    D -->|"Yes"| E{"HTTP/TCP response as expected?"}
    E -->|"No"| E1["Check protocol, method, Host, path, auth, TLS"]
    E -->|"Yes"| F{"Status code/time within threshold?"}
    F -->|"No"| F1["Check JVM/RDS/pool/load/thresholds"]
    F -->|"Yes"| G["Check LB per-target health + wait thresholds"]
    G --> H{"Healthy and business SLIs pass?"}
    H -->|"No"| I["ALB access log vs upstream + incident"]
    H -->|"Yes"| J["Verify + postmortem + guardrails"]
~~~

Proceed **from cheapest observation to state-changing actions**—do not delete/recreate an ALB when the issue is simply `/readyz` returning 401.

## 26. Severity-Based Response Runbooks

### Level 1 — One Backend Unhealthy, Healthy Backends Remain

1. Verify traffic shifted to healthy backends and whether client 5xx increased.
2. Record target, AZ, release, group, status, and timestamp.
3. Probe target directly: binding, port, method/Host/path, JVM health.
4. If one app instance is broken, drain/remove it per runbook/controller; do not hand-edit server groups managed by IaC/Ingress.
5. Fix root cause on one target/canary; wait for the healthy threshold.
6. Monitor traffic, latency, and logs as the target re-enters service.
7. Never wipe disks/data or reset RDS over a misconfigured health endpoint.

### Level 2 — All Backends in a Group Unhealthy

1. Declare incident if client impact exists; check whether **fail-open** is still sending requests to broken backends.
2. Identify a shared change: health-check template, SG/NACL, vSwitch/Local IP, RDS outage, global deploy.
3. Probe endpoints across AZs/sources to separate path/method/Host failures from packet reachability.
4. If a shared dependency is down, decide on graceful degradation/maintenance/DR failover per SLO instead of mass-restarting JVMs.
5. If targets failed due to wrong check config, restore the **exact approved config** via IaC/Ingress/controller.
6. Preserve audit trails and logs; avoid enabling `http_5xx`.
7. Declare recovery only when **per-target Healthy + business requests succeed + SLIs stabilize**.

### Level 3 — Client Sees 502/503/504 While Health Status Is Healthy

1. Inspect ALB access logs: `status`, `upstream_status`, and target.
2. Check DNS/Host/Ingress routing, empty default server groups, weight 0, or QPS limits.
3. Inspect traffic patterns, request bodies, keep-alive, MTU, and backend timeouts.
4. Correlate ARMS traces from Java controller → RDS/OSS/queues and JVM pools.
5. Run a synthetic business request with zero real side effects.
6. If errors started post-deploy, abort/roll back canary per GitOps/Rollouts with a data-compatibility check.
7. Never declare the issue fixed merely by switching health checks to TCP.

## 27. Controlled Fixes Without Configuration Drift

| Identified Fault | Appropriate Fix | What Not to Do |
|---|---|---|
| Wrong check path | Set to real endpoint, e.g., `/readyz` | Allow all 4xx as healthy |
| HEAD gets 405 | Switch to GET or support HEAD | Mark 405 as healthy |
| Backend binds loopback | Bind private interface or `0.0.0.0` **inside private network**, SG restricted to LB | Open port 8080 to the Internet |
| SG blocks ALB Local IPs | Allow exact vSwitch/port sources per docs | Allow `0.0.0.0/0` |
| Host header mismatch | Configure exact health-check domain | Alter all production virtual hosts |
| HTTP hitting HTTPS | Align protocol and port | Use `curl -k` or disable certificate checks |
| Slow app startup | Optimize startup, set appropriate startupProbe/timeout | Set multi-minute unbounded timeouts |
| JVM overloaded | Scale/fix pools/code, roll back release if needed | Raise thresholds just to mask failures |
| Wrong ACK Service selector | Fix labels/selectors and reconcile | Hand-edit target groups indefinitely |
| ALB Ingress health check disabled | Set annotations properly and verify | Assume Pod Ready = ALB check |
| RDS outage causes 503 readiness | Define critical dependencies/degrade behavior | Mass-restart backends |
| 503 from unmatched Ingress route | Fix Host/path/rules | Delete ALB default rule carelessly |
| Health flapping from security agent | Allow verified probe sources in rules | Disable the security agent globally |

### 27.1. Caution with IaC/Ingress Edits

If Terraform or ACK Ingress manages the ALB server group, manual console edits get **reconciled back** to the prior config. Edit the source of truth, open a plan/PR, test in staging, apply to one group, and observe. Retain commit/revision rollback capability.

## 28. Real-World Scenario: Spring Boot Switched from `/health` to `/readyz`

**Symptom:** after a release, ALB `HEAD /health` returns 404 and all ECS targets turn Unhealthy.

Analysis:
1. New app version exposes Actuator and `/readyz` on port 8080.
2. `curl -I http://10.0.1.20:8080/health` → 404.
3. `curl -I http://10.0.1.20:8080/readyz` → 200; if HEAD is unsupported, test GET.
4. Update ALB Server Group → Health Check path to `/readyz` and compatible method **via approved IaC**.
5. After consecutive passing probes, targets become Healthy.
6. Smoke test `POST /orders` with dummy data and monitor errors/latency.

**RCA:** application release changed the health path without updating the health check contract in IaC/Ingress. Prevent via **CI contract tests** checking endpoint/method/Host/port.

## 29. Real-World Scenario: ACK Pod Ready Yet ALB Unhealthy

**Symptom:** Pod `order-api` is Running/Ready, yet ALB backend `10.10.2.15:80` is Unhealthy.

Analysis:
1. K8s Service `order-api` specifies `port:80`, `targetPort:8080`; the Pod listens on 8080.
2. Inspect controller target registration: ALB targets may register Pod IP with backend port rather than Service port 80, depending on mode.
3. If the target was registered at 80 due to misconfiguration, fix Ingress/Service/backend mapping.
4. If the target is already 8080, inspect health path, method, Host, and source IP in network policies/SGs.
5. Verify annotations `healthcheck-enabled`, `healthcheck-path`, `healthcheck-code`, and controller logs/events.
6. Confirm endpoint counts, Pod labels, and routing post-reconcile.

**RCA:** K8s Pod Ready cannot prove ALB target health; check both **K8s service routing and external LB checks**.

## 30. Real-World Scenario: All Unhealthy from Firewall After ALB Upgrade

**Symptom:** health checks worked before upgrade; afterward, every ECS in one vSwitch turns Unhealthy while local `curl` on ECS still returns 200.

Analysis:
1. Confirm ALB is **upgraded** and now originates probes from Local IPs in its vSwitch CIDR rather than non-upgraded `100.64.0.0/10`.
2. Inspect ECS SG/iptables/NACL—still allowing only the legacy range and dropping new Local IPs.
3. Use a bounded packet capture to confirm SYNs arrive/get dropped.
4. Update allow rules **for the ALB Local IP/vSwitch CIDR and exact backend/check ports**, without opening to the Internet.
5. Watch health recover after the threshold and test live client requests.
6. Document the update in IaC/security policy; alert on Local IP/source changes.

**RCA:** health-probe allowlist grew stale when ALB's source IP model changed, not a Java app crash.

## 31. Real-World Scenario: NLB TCP Healthy Yet Business Operations Fail

**Symptom:** NLB TCP probes report `Healthy`, yet Java API requests return 504 because the RDS connection pool is exhausted.

Analysis:
1. TCP SYN/SYN-ACK proves only that the port listens; it does not prove controller threads are unblocked.
2. Inspect ARMS JVM threads, Hikari pending queue, and RDS slow queries.
3. Halt rollouts if tied to a new release, shed load or scale DB capacity appropriately, and fix leaks.
4. If supported by NLB mode, evaluate L7 HTTP probes against a proper readiness endpoint while still keeping synthetic/API SLIs.
5. Verify real request p95 and order success, not just TCP health.

**RCA:** health check was too shallow for business SLAs; measure across layers without turning health checks into expensive queries.

## 32. Sandbox Lab: Reproducing and Fixing Unhealthy Backends

**Scope:** one Spring Boot service with `/readyz` and `/livez` on Linux ECS or sandbox ACK behind an authorized test ALB. Use **dummy data only**, isolated Security Groups/NetworkPolicies, and a test LB; never induce faults in production.

### Part A — Baseline

1. Provision sandbox VPC/vSwitch, ECS or ACK app, and ALB listener/server group within permissions and quotas.
2. Expose app port `8080`; set health check to HTTP GET `/readyz`, allowed `http_2xx`.
3. Verify probes reach the private IP/port, confirm healthy backends, and run a business smoke test.
4. Capture config screenshots/evidence, target IDs, LB source IPs, and actual interval/thresholds.
5. Enable minimal access logging/SLS and CPU/5xx/latency metrics.

### Part B — Controlled Fault Injection

1. Change sandbox health path to `/unknown`, wait for unhealthy threshold, and observe 404 responses.
2. Restore the right path, wait for healthy threshold, and measure recovery time.
3. Switch method HEAD→GET or GET→HEAD per app behavior, reproducing 405 on custom handlers.
4. Simulate binding `127.0.0.1` on the test ECS, proving local `curl` works while private-IP probes get refused.
5. Simulate denying Local IP sources via a **sandbox firewall rule with a prepared rollback command**, never touching production; trace packet paths.
6. On ACK, misconfigure sandbox Service `targetPort` → fix via Git manifest and watch controller reconciliation.
7. Trigger intentional 503 readiness using a feature flag/test profile without touching production RDS.
8. Observe ALB fail-open behavior when all sandbox backends are unhealthy; **sandbox only** so real user traffic never hits broken nodes.

### Part C — Separating 502/503/504

1. Configure a mismatched Host route in sandbox Ingress; observe ALB default rule/503.
2. Induce an upstream backend 502 in a test app/proxy; compare `status` and `upstream_status` in SLS.
3. Simulate a slow read-only endpoint; measure ALB timeout and JVM thread utilization.
4. Prove "Pod Ready" and "ALB target Healthy" are **two distinct checks**.

### Part D — Post-Fix and Cleanup

1. Restore all sandbox security rules, health configs, and manifests to baseline.
2. Wait for backends to become Healthy; verify HTTP 2xx and business smoke tests with requestId/traceId.
3. Write a brief RCA: symptom, evidence, root cause, patch, and recurrence guardrail.
4. Estimate ALB/ECS/ACK/SLS costs accrued during the lab—health checks being free does not make the whole stack free.
5. Delete **only sandbox resources** per owner/cleanup approval; never delete shared production LB/VPC resources.

**Submission:** incident timeline, health settings excerpts/screenshots, redacted `curl`/`ss`/K8s/SLS logs, network/probe diagram, root cause, fix patch, post-fix passing tests, and rollback plan.

## 33. Verification Test Matrix

| ID | Condition | Expected Result |
|---|---|---|
| H01 | ALB HTTP check with exact path/port/2xx status | Backend Healthy after healthy threshold |
| H02 | App binds only `127.0.0.1` | Local passes yet private-IP probe fails |
| H03 | App listens on 8081, server group targets 8080 | Unhealthy due to port mismatch |
| H04 | HEAD probe against GET-only endpoint | 405; switch to GET or fix handler, do not allow 405 |
| H05 | Probe Host mismatches virtual host | 404/403; fix health check domain |
| H06 | HTTP check against HTTPS port | Protocol mismatch; align TLS protocol/port |
| H07 | HTTPS check on unsupported ALB edition | Configuration gate fails |
| H08 | Health endpoint returns 401 from Spring Security | Narrowly permit endpoint + enforce network restriction |
| H09 | WAF/host firewall blocks LB source | Identify source, add minimal allowlist |
| H10 | Upgraded ALB Local IP blocked | Health fails; avoid outdated `100.64.0.0/10` assumption |
| H11 | Non-upgraded ALB reserved range misrouted | Check custom routes and ACLs |
| H12 | Secondary NLB Local IP blocked | Intermittent Unhealthy; allow all documented IPs |
| H13 | One CLB backend fails | Listener can report Error despite healthy peers |
| H14 | All ALB server group targets unhealthy | Check fail-open rather than assuming 503 |
| H15 | Backend weight 0 | Excluded from health checks and forwarding |
| H16 | Empty ALB default Ingress rule server group | Unmatched Host/path returns 503 |
| H17 | ALB access log `status=502`/`upstream_status=502` | Prioritize backend/proxy cause |
| H18 | ALB `status=502`/`upstream_status=-` | Network/handshake/unresponsive backend |
| H19 | TCP check Healthy while order endpoint returns 500 | Business SLI FAILS |
| H20 | K8s Pod Ready, ALB target Unhealthy | Check Ingress/controller/target mapping |
| H21 | Service selector mismatches Pods | Empty EndpointSlice; fix labels/selectors |
| H22 | Wrong Service `targetPort` | Port mismatch caught |
| H23 | ALB Ingress annotation defaults to false | Do not assume console default applies |
| H24 | Readiness depends on optional SMTP outage | Must not take down whole app unnecessarily |
| H25 | Liveness checks shared RDS | Flags restart-storm risk |
| H26 | JVM Hikari pool waiting, health times out | Investigate pool/slow SQL/throttling, not just timeout |
| H27 | High CPU/GC causes flapping | Time-correlated metrics and root cause |
| H28 | NLB TCP probe sends RST | Distinguish expected probe resets from user drops |
| H29 | Disabling health checks to turn green | Policy fails |
| H30 | SG allows `0.0.0.0/0:8080` | Security gate FAILS |
| H31 | Console ALB edits reverted by ACK controller | Edit Git/Ingress source of truth |
| H32 | Rolling back buggy release incompatible with RDS schema | Data rollback requires separate plan |
| H33 | Backend Healthy yet p95/5xx degraded | Do not close incident |
| H34 | Missing SLS access log telemetry | Verify ingestion freshness before assuming 0 errors |
| H35 | Lab cleanup | Untouched shared production resources |

## 34. Production Checklist When ALB/NLB/CLB Reports Unhealthy

- [ ] Confirmed product, Region, LB/Listener/Server Group ID, and backend owner.
- [ ] Separated aggregated listener status from per-target Healthy/Unhealthy.
- [ ] Verified weights, target IDs, target ports, and active forwarding rules.
- [ ] Recorded health-check protocol/method/path/Host/version/codes/timeout/interval/thresholds.
- [ ] Avoided assuming all-Unhealthy drops every request; accounted for fail-open where applicable.
- [ ] Reproduced exact probe via curl/nc against backend private IP from an authorized network.
- [ ] Verified Java bind address and Nginx/container port mappings.
- [ ] Distinguished upgraded ALB Local IPs from non-upgraded `100.64.0.0/10`.
- [ ] Verified NLB Local IPs and CLB probe sources against respective docs.
- [ ] SG/NACL/iptables/routes/NetworkPolicies allow **exact sources and ports**, never open Internet.
- [ ] Avoided `curl -k` for production TLS verification; checked CA/SNI/mTLS properly.
- [ ] Did not add HTTP 4xx/5xx to allowed healthy codes to hide failures.
- [ ] Spring Boot `/livez` and `/readyz` exposed on main application port where appropriate.
- [ ] Spring Security/NGINX permits exact health routes without exposing actuator details/secrets.
- [ ] Readiness avoids fan-out and optional dependencies.
- [ ] Liveness does not trigger mass Pod restarts during shared dependency outages.
- [ ] For ACK, checked Ingress annotations, Service selector/port/targetPort, EndpointSlices, and Pod Ready.
- [ ] Avoided manual console edits under GitOps/IaC ownership without updating source of truth.
- [ ] Correlated ALB SLS access logs (`status` vs `upstream_status`), ARMS JVM/dependencies, and CloudMonitor load.
- [ ] For post-rollout failures, prepared artifact/manifest rollback and data compatibility plans.
- [ ] Tuned health check interval/timeout/thresholds from p99 and detection budgets, not guesswork.
- [ ] Tested config edits on one target/canary first, waited for healthy threshold, recorded evidence.
- [ ] Closed incident only after backend status stabilized **and** user/business SLIs passed observation.
- [ ] Documented RCA, action items, alerts, and CI health-contract regression tests.

## 35. Self-Check Questions

1. Does an Unhealthy ALB listener mean every server group is failing?
2. Why can probing `/` return 404/302 even when the API is working?
3. When does health-check port differ from backend port?
4. How do `HEAD` and `GET` behave differently on custom backend handlers?
5. When does the `Host` header make a path return Healthy on a domain yet 404 on an IP?
6. Why can an ALB health checker use a different source IP than Internet users?
7. Which source IPs do upgraded ALB vs non-upgraded ALB use?
8. Why shouldn't you open SG `0.0.0.0/0` for backend port 8080?
9. What does an NLB TCP health check verify, and what does it miss?
10. Why can NLB generate `Connection reset by peer` entries in backend logs?
11. How does CLB `Error` differ from `Initializing` and `Disabled`?
12. When all ALB/NLB backends are unhealthy, are all user requests guaranteed to be dropped?
13. Does ALB health-check a backend with weight 0?
14. How does binding `127.0.0.1` affect health probes arriving over the private NIC?
15. How do Spring Boot `/readyz` and `/livez` differ in purpose?
16. Why can exposing Actuator health on a separate management port cause a false green?
17. During a shared RDS outage, what happens if RDS is checked inside liveness?
18. If Spring Security returns 401 to health checks, how should you adjust policy?
19. Why shouldn't you add HTTP 4xx/5xx to allowed codes as a quick fix?
20. In ACK, which hops use Service `port:80` vs `targetPort:8080`?
21. Why does Pod Ready not guarantee ALB target Healthy?
22. What is the documented default for the ALB Ingress `healthcheck-enabled` annotation?
23. If manual console edits to a server group get reverted by the controller, what should you do?
24. Why can an ALB Ingress default rule return 503 even while the app group is Healthy?
25. What does comparing `status` and `upstream_status` in SLS distinguish?
26. How do high CPU/GC or rising `CLOSE_WAIT` cause health timeouts?
27. Why does raising timeouts indefinitely degrade incident detection?
28. After backends become Healthy, which business SLIs must still be verified?
29. In an all-backends-Unhealthy incident, what is the safe response order?
30. What evidence must be preserved for RCA and regression testing?

## 36. Official References

Sources reflect current 2026 Alibaba Cloud and Spring Boot documentation; **verify exact product, Region, instance edition, vSwitch/Local IPs, ACK controller version, and Spring Boot runtime**. Values and IPs in examples are instructional only, not universal configurations.

### ALB: Health Checks, Status, Diagnostics

- [Alibaba Cloud — ALB: Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — protocol, method, Host, path, timeout/interval, thresholds, Local IP/100.64.0.0/10, fail-open.
- [Alibaba Cloud — Troubleshoot ALB health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — health-check parameters, ports, SG/iptables/routes, server load, `CLOSE_WAIT`.
- [Alibaba Cloud — ALB error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description) — `status`, `upstream_status`, 502/503/504, QPS limits, empty default Ingress rule.
- [Alibaba Cloud — Diagnose ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/diagnose-alb-instances) — health, listener, and configuration checks via NIS.
- [Alibaba Cloud — ALB server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backend protocol, server group health, listener compatibility.

### NLB and CLB

- [Alibaba Cloud — NLB health checks](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/) — TCP/HTTP/UDP probes, Local IPs, all-unhealthy best effort, TCP RST.
- [Alibaba Cloud — Troubleshoot NLB health check failures](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-exception-troubleshooting-method) — ports, security software, routes, resource saturation.
- [Alibaba Cloud — Diagnose NLB instances](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-instance-diagnostics) — NIS diagnostics and status.
- [Alibaba Cloud — CLB health checks](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/health-check-overview/) — health-check fundamentals.
- [Alibaba Cloud — CLB health-check FAQ](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/support/faq-about-health-checks) — `100.64.0.0/10` source, frequency, and limitations.
- [Alibaba Cloud — Configure/manage CLB checks](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/configure-and-manage-health-checks) — listener Healthy/Error/Initializing/Disabled.
- [Alibaba Cloud — CLB instance diagnostics](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/diagnose-a-clb-instance) — time-window and OS limitations.

### ACK Ingress and Spring Boot Java

- [Alibaba Cloud — ALB Ingress configuration dictionary](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary) — health-check annotations/defaults, Service backend protocol, path, and thresholds.
- [Alibaba Cloud — ALB Ingress user guide](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-alb-ingresses-to-expose-applications) — ALB/ACK integration and prerequisites.
- [Spring Boot — Actuator endpoints and Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — `/livez`, `/readyz`, additional paths on main port, and dependency checks.
- [Kubernetes — Configure liveness/readiness/startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Pod readiness semantics, startup, and liveness.

**Takeaway:** "Load balancer reports backend unhealthy" is **the outcome of a specific probe**, not automatic proof that the app is dead or all customers are failing. Identify the **LB product/instance type**, **target ID/port**, **probe protocol/method/Host/path**, **source IP and network path**, and **JVM/ACK readiness**, then cross-check **ALB access logs against business SLIs**. Fix the exact cause, preserve security policies, wait for thresholds, and verify real requests before closing the incident.
