# Multiple Nginx Nodes, Single Points of Failure, and the Role of a Front Load Balancer

## 1. Why Can a Single Nginx Machine Become a Single Point of Failure?

A single Nginx instance can serve many virtual hosts and proxy to many backends, yet if all users must pass through that single Nginx machine, that machine remains a **Single Point of Failure (SPOF)**. If the server, OS, NIC, power supply, network segment, or Nginx process fails, every domain behind it becomes unreachable even while all backends remain healthy.

Having multiple Nginx instances does not automatically make a system highly available either. If all instances reside on the same physical host, same rack, same availability zone, share a single router, or sit behind a single load balancer, a failure at that shared layer can still take down the entire service.

Design questions to ask:

- If one Nginx node dies, does traffic automatically shift to surviving nodes?
- If the front load balancer dies, do clients have an alternate entry path?
- If an availability zone or subnet loses connectivity, does remaining capacity hold up?
- Does the load balancer check only TCP ports or verify the app is genuinely ready?
- Do all Nginx nodes share identical configs, certificates, modules, and upstream policies?
- Do sessions, file uploads, caches, or long-lived connections depend on a specific node?
- During deployments, restarts, or certificate renewals, are any nodes removed from pools too long?

High Availability (HA) must be designed end-to-end across DNS, load balancers, Nginx, networking, certificates, configuration, backends, data stores, and observability.

```mermaid
flowchart TD
    U["Client / Internet"]
    D["DNS / public entry point"]
    L["HA load balancer"]
    N1["Nginx node A<br/>Zone A"]
    N2["Nginx node B<br/>Zone B"]
    N3["Nginx node C<br/>Zone B"]
    A["Application upstreams"]
    U --> D --> L
    L --> N1
    L --> N2
    L --> N3
    N1 --> A
    N2 --> A
    N3 --> A
```

This lesson belongs to the **Deployment** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Explain why multiple Nginx instances can still suffer SPOFs at front layers or shared infrastructure.
- Distinguish Layer 4 vs. Layer 7 load balancing, health checks, and failover.
- Design active-active or active-passive topologies suited to workloads.
- Distribute Nginx nodes across failure domains and size capacity using the $N+1$ rule.
- Keep configs, certificates, modules, logs, and security policies synchronized across nodes.
- Handle TLS termination, forwarded headers, PROXY protocol, and session affinity across hops.
- Plan rollouts, draining, failure testing, and service recovery.

## 2. Multi-Instance Nginx Architectures

A common topology places a load balancer layer in front of multiple Nginx nodes. Clients connect to one stable endpoint; the load balancer picks a healthy Nginx node to forward requests. Each Nginx node serves the same virtual hosts and proxies to the same application upstream pools.

Three layers emerge:

1. **Entry layer:** DNS, public IP, VIP, cloud load balancer, or self-managed LB pair. Accepts client connections and distributes across Nginx.
2. **Reverse proxy layer:** multiple Nginx instances running equivalent configurations, terminating or passing TLS per design, applying routing, caching, access controls, and proxy policies.
3. **Application layer:** upstream backends processing business logic with independent health checks, capacity, and recovery.

Example:

```text
Client
  |
  v
api.example.test -> public endpoint / VIP
  |
  v
HA load balancer
  |-------------------|
  v                   v
Nginx A              Nginx B
  |                   |
  |------ app upstream pool ------|
             |       |
             v       v
          App 1     App 2
```

The two load-balancing tiers carry distinct responsibilities. The front load balancer distributes connections/requests across Nginx nodes. Nginx distributes requests across application upstreams. Never conflate metrics across tiers or stack unbounded retries across both; a single client request retried at both the LB and Nginx multiplies upstream attempt counts.

### When Is a Front Load Balancer Needed?

A front load balancer helps when you need:

- One stable public endpoint while Nginx nodes come and go.
- Health checks automatically excluding unready nodes.
- Traffic distribution across multiple hosts, subnets, or availability zones.
- Centralized TLS termination or TLS pass-through.
- Managed connection draining during deployments/scaling.
- Policy routing by region, host, path, header, or rules.
- A unified control point for WAF, DDoS protection, certificates, or telemetry.

A load balancer does not make a system HA if the LB itself is a single unredundant instance. Evaluate entry-layer availability alongside the Nginx tier.

## 3. Roles and Selection of the Front Load Balancer

The load balancer can be a managed cloud provider service, network appliance, HAProxy, Envoy, edge Nginx, or an appliance pair. Choice depends on protocols, network topology, TLS needs, operational maturity, and failure domains.

### Layer 4 vs. Layer 7

| Criterion | Layer 4 Load Balancer | Layer 7 Load Balancer |
| --- | --- | --- |
| Processing layer | TCP/UDP and connection metadata | HTTP/HTTPS, host, path, headers, and cookies |
| Routing | By IP/port/protocol or connection hash | By host/path/header/cookie and HTTP policies |
| TLS | Can pass through or terminate depending on product | Normally terminates TLS to inspect HTTP; some support pass-through |
| Health checks | TCP connect, TLS handshake, or product probes | HTTP/HTTPS requests to specific endpoints |
| Request payload | Does not require parsing HTTP | Can inspect HTTP status/headers/paths |
| Use cases | TCP services, UDP services, TLS passthrough | Web/API, host/path routing, cookie affinity |

Layer 4 carries lower overhead and fits forwarding connections without HTTP parsing. Layer 7 provides richer web/API routing yet requires managing certificates, HTTP semantics, header forwarding, timeouts, and request bodies.

The label Layer 4 or Layer 7 does not guarantee a product lacks or includes specific capabilities. Read product documentation to confirm where TLS terminates, whether HTTP/2/HTTP/3 are supported, and whether health checks verify the application or merely open sockets.

### Self-Managed Load Balancers vs. Managed Services

| Model | Advantages | Operational Responsibilities |
| --- | --- | --- |
| Managed cloud LB | Provider runs control plane and service HA under an SLA | Quotas, subnets, target health, zones, certificates, cost, and provider lock-in |
| HAProxy/Envoy/Nginx pair | Full control over config, algorithms, and telemetry | Must design HA for the LB pair itself, patch, monitor, and manage failover |
| Network appliance pair | Integrates with existing enterprise networking and policies | Licenses, hardware, upgrades, config sync, and failure domains |
| DNS failover | Can shift endpoint addresses when a region fails | TTLs do not guarantee immediate client switching; DNS caches/resolvers hold stale records |

When running an active-passive LB pair with a VIP, you need detection of active-node failure and VIP takeover to standby. When using a managed LB, confirm the service endpoint is deployed multi-zone and its SLA/health behavior fits requirements. Never assume HA merely from the term "load balancer."

## 4. Active-Active vs. Active-Passive

Two common deployment topologies for multiple Nginx nodes:

### Active-Active

Multiple nodes serve traffic concurrently:

```text
             +--> Nginx A (active) --+
Client -> LB +--> Nginx B (active) --+--> App upstreams
             +--> Nginx C (active) --+
```

Advantages:

- Uses capacity across all nodes under normal operation.
- Survives losing a node provided remaining nodes hold sufficient capacity.
- Supports rolling/canary deployments one node at a time.
- Avoids waiting for a cold standby to warm up before taking traffic.

Considerations:

- Configs, certificates, modules, and policies must stay identical.
- Sessions or temp files must not rely on one node's local disk.
- The load balancer must detect and drop unhealthy nodes.
- When a node returns, verify readiness and avoid slamming a cold cache/node with full traffic.

### Active-Passive

One node or group handles traffic while a standby waits to take over:

```text
Client -> LB / VIP -> Nginx A (active)
                       Nginx B (standby)
                       |
                       +-- takeover when A fails
```

Advantages:

- Concentrates active traffic on fewer nodes if active capacity is ample.
- Suits legacy systems needing single-active state or licensing.
- Failover ownership can be straightforward if state is synchronized.

Limitations:

- Standby nodes may go untested and fail unexpectedly during real failover.
- Failover takes time; active connections to the failed node drop.
- Must guard against split-brain: both nodes believing they are active and claiming the VIP/state.
- Standby capacity must absorb full failover load.

Active-passive never means standby nodes skip patching, monitoring, or testing. Regularly drill takeovers and verify sync of configs, certificates, routes, and networking.

### Do Not Confuse Load Balancing with Failover

Load balancing spreads traffic across multiple ready nodes. Failover shifts traffic off a failed node/zone onto surviving capacity. Strong architectures use both: multiple active nodes sharing load, paired with health checks dropping dead peers; meanwhile the entry layer maintains its own HA.

## 5. Eliminating SPOFs at Load Balancers, DNS, and Network

Multiple Nginx nodes behind a single LB still leave an LB SPOF:

```text
Client -> Single LB -> Nginx A / Nginx B
             ^
             |
           SPOF
```

Mitigations include:

- Using a managed load balancer with provider-operated multi-zone HA endpoints.
- Running a self-managed active-passive LB pair with a VIP and failover mechanism like VRRP/Keepalived.
- Deploying multiple regional/edge endpoints with global traffic routing when regional fault tolerance is required.
- Ensuring network paths, routers, NAT gateways, firewalls, and DNS resolvers do not all share one device or zone.

### VIP and VRRP/Keepalived

In some self-managed networks, two LBs use VRRP so one node owns a virtual IP at a time. Keepalived monitors local health and runs master/backup elections. When master fails, backup claims the VIP.

Keep in mind:

- VRRP/VIP only shifts addresses within its Layer 2/network failure domain; it does not provide multi-region load balancing.
- Nodes need proper priorities, authentication/advertisements per network design, and health tracking.
- Guard against split-brain, duplicate VIPs, and cases where the Nginx process dies while the host keeps sending VRRP advertisements.
- Networks must permit VRRP or matching unicast/virtualization modes.
- Failover interrupts existing TCP connections; clients typically must reconnect.

Never deploy VRRP/Keepalived in clouds whose networking lacks floating IPs or VRRP/multicast support. In cloud environments, use managed LBs, floating IPs, or provider-supported failover.

### DNS Is Not Instant Failover

Multiple A/AAAA records or dynamic DNS updates can steer traffic off failed endpoints, yet resolvers, OS caches, and apps frequently cache records past published TTLs. Some clients also pool connections to old IPs. Therefore, DNS failover fits regional shifts or coarse recovery rather than instant per-request/per-connection health-based load balancing.

Verify:
- TTLs and negative caching.
- Client/runtime resolver behavior.
- Authoritative nameserver HA and DNS provider reliability.
- Health-check/record-update automation and propagation delay.
- Whether clients re-resolve DNS after connection errors.

## 6. Health Checks: Checking What Actually Needs Serving

A load balancer can only pull unhealthy nodes if it detects unhealthiness. A successful TCP connect proves only that a port is listening; it does not prove Nginx routes correctly, holds valid certificates, or reaches ready application backends.

### Health Check Levels

| Check Type | What It Verifies | Limitations |
| --- | --- | --- |
| TCP connect | Listener accepts connections | Nginx may be alive while routes/backends fail |
| TLS handshake | TLS listener and certificate negotiate | Does not verify the application |
| HTTP liveness | Nginx process returns a simple response | Does not necessarily prove upstreams are ready |
| HTTP readiness | Critical routes and required dependencies can serve | Heavy probes can generate load or false negatives |
| Synthetic transaction | End-to-end key user flow works | Higher cost; requires side-effect-safe design |

Separate liveness and readiness where supported. Liveness asks "is the process alive enough to keep running?". Readiness asks "should this instance accept new traffic?". Avoid letting a non-essential secondary dependency mark every Nginx node unhealthy while the site can still serve remaining routes.

### Nginx Health Check Endpoints

Create a minimal endpoint restricted to management/LB networks:

```nginx
server {
    listen 10.0.1.10:8081;
    server_name nginx-health.internal;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }
}
```

Bind addresses and firewalls must restrict this listener to trusted load balancers/monitors. This endpoint verifies only that Nginx receives and answers requests; it does not check application upstreams.

When readiness must check backends, build a dedicated endpoint with tailored logic and short timeouts. Never make health checks run heavy queries or depend on every auxiliary service if that risks purging the entire pool from the load balancer simultaneously.

### Passive vs. Active Health Checks

NGINX Open Source provides passive failure handling in upstreams, such as `max_fails` and `fail_timeout`, driven by real traffic failures. It does not probe servers periodically. Active health checks via the `health_check` directive belong to NGINX Plus.

The front load balancer can actively probe each Nginx node's health endpoint. Align checks across both tiers:
- Front LB checks whether Nginx nodes accept traffic.
- Nginx checks application upstreams per upstream policy.
- External monitoring checks end-to-end user journeys.

Avoid having every layer probe the exact same deep dependency with hair-trigger thresholds; a brief DB blip could empty the whole Nginx tier and cascade into a total outage.

## 7. Distribution Algorithms, Sticky Sessions, and Long-Lived Connections

Front load balancers distribute via round robin, weighted round robin, least connections, source IP hash, or cookie affinity depending on product. Pick algorithms matching request profiles and state.

- Round robin fits uniform-capacity nodes with roughly even request costs.
- Weighted round robin fits measured asymmetric node capacities.
- Least connections helps when connection lifetimes vary, though it does not directly measure CPU.
- Source IP hash can lump many NATted users onto a single Nginx node.
- Cookie/session affinity helps truly local-stateful apps yet reduces resilience when nodes fail.

Prefer stateless Nginx designs: store sessions in shared stores, store uploads in object/shared storage, and keep caches rebuildable or keyed consistently. When any node can serve the next request, failover stays simple.

### WebSocket, gRPC, and HTTP/2

Long-lived connections stay pinned to one Nginx node until closed. When the LB marks a node unhealthy, new connections route elsewhere while open connections do not automatically migrate. Clients must reconnect and restore sessions/streams.

- Align LB and Nginx idle timeouts with application pings/heartbeats.
- Ensure HTTP/2/gRPC timeouts and deadlines do not conflict across client, LB, Nginx, and backend.
- Support WebSocket reconnect and state resumption where business logic requires it.
- During deployments or maintenance, stop new connections first and drain existing sessions up to deadline.
- Track active long-lived connections per node; request counts alone understate load.

Sticky sessions can mask uneven load distribution. When affinity is used, test node removal behavior: clients must fail over to surviving peers and recover sessions.

## 8. TLS Termination, Re-Encryption, and PROXY Protocol

With a load balancer in front of Nginx, clarify exactly where TLS terminates.

### TLS Termination at the Load Balancer

```text
Client -- HTTPS/TLS --> LB -- HTTP --> Nginx -- HTTP --> App
```

The LB decrypts TLS, reads HTTP, and forwards HTTP to Nginx. Then:
- Client-facing certificates and TLS policies live on the LB.
- Backend Nginx sees `$scheme` as `http`.
- The LB must overwrite `X-Forwarded-Proto: https`.
- Backends trust forwarded headers solely from verified LBs.
- Client-to-LB TLS versions must be observed at the LB, not inferred from backend TLS variables.

### Re-Encryption

```text
Client -- HTTPS --> LB -- HTTPS --> Nginx -- HTTP/HTTPS --> App
```

The LB terminates client TLS and initiates a fresh TLS connection to Nginx. Nginx has an independent TLS session with the LB; verify internal-hop certificates, SNI, and trust chains. The two hops may negotiate different TLS versions/ciphers.

### TLS Pass-Through

```text
Client -- TLS connection (opaque) --> L4 LB --> Nginx TLS listener
```

An L4 LB forwards encrypted TLS connections without decrypting HTTP. Nginx terminates TLS and handles certificates, SNI, and HTTP routing. LB health checks may only run TCP or TLS handshakes; do not assume HTTP path checks work when the LB does not terminate TLS.

### X-Forwarded-For and Real IP

When forwarding HTTP, the LB should overwrite/sanitize `X-Forwarded-For`, `X-Forwarded-Proto`, and related headers. Nginx trusts only specific LB addresses:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;
        location / {
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
            proxy_pass http://app_backend;
        }
    }
}
```

This example assumes requests reach the backend listener solely from trusted LBs that sanitize headers. Never set `set_real_ip_from 0.0.0.0/0` or trust arbitrary peers. If clients can hit Nginx directly over the Internet, weak trust boundaries let them spoof forwarded headers.

### PROXY Protocol

An L4 LB can convey client addresses via PROXY protocol. When enabled, Nginx listeners must enable `proxy_protocol` and accept connections strictly from trusted LBs. Never expose a PROXY protocol listener publicly to standard HTTP clients.

Verify whether the LB sends PROXY protocol or XFF; do not mix both inconsistently. For HTTP Real IP, configure `real_ip_header proxy_protocol` on PROXY protocol listeners. For Stream, configure `listen ... proxy_protocol` and the matching Stream Real IP module.

## 9. Synchronizing Configuration and Certificates Across Nginx Nodes

Multiple Nginx nodes are interchangeable only when configured identically. Config drift causes bugs that trigger only when the load balancer picks a specific node.

Items to synchronize:

- Nginx version, build flags, and static/dynamic modules.
- `nginx.conf`, includes, virtual hosts, locations, and upstreams.
- TLS certificates, private keys, chains, SNI, and TLS policies.
- DNS resolvers, trusted proxy CIDRs, and access controls.
- Cache paths, cache keys, cache zones, and filesystem permissions.
- Log formats, destinations, and request ID propagation.
- Environment variables, secrets, and file read permissions.
- Timeouts, retries, rate limits, and header forwarding.

### Versioned Configuration Management

Manage configuration via version control or configuration management. Each rollout deploys a known revision; never hand-edit single nodes untracked.

Safe sequence:

1. Build a reviewed configuration revision.
2. Validate syntax and modules using the production binary/version.
3. Deploy to one canary node or small pool slice.
4. Run `nginx -t`, reload, and smoke test.
5. Compare responses, error rates, and logs against remaining nodes.
6. Continue rolling out in batches.
7. Halt and roll back if the canary fails.

Never reload every node simultaneously without proving remaining capacity holds and the new config is verified.

### Certificates and Private Keys

Distribute certificates consistently across all TLS-terminating nodes. Use a secret manager or controlled certificate delivery workflow; restrict private key permissions, keep keys out of Git, and never log keys.

For ACME HTTP-01, ensure challenges are served at the entry layer or across any node that might receive challenge requests. Terminate challenges at the LB, use a shared challenge store, or use DNS-01 depending on architecture. Never assume ACME challenges always hit one fixed Nginx node behind a load balancer.

Monitor expiry and verify certificates after reloading each node. Old and new certificates coexisting during rollouts create inconsistent behavior if some nodes lag behind.

## 10. Capacity Planning and the N+1 Rule

Multiple nodes provide HA only if surviving nodes can absorb traffic after failures. If three Nginx nodes each run at 90% capacity, losing one overloads the remaining two.

With $N$ identical nodes, each having safe measured capacity $C$ requests/second, surviving one node failure requires:

\[
(N-1) \times C \geq \frac{P}{U}
\]

Where:
- $P$ is peak traffic to serve.
- $U$ is target max utilization after failover (e.g., $0.7$ for 30% headroom).
- $C$ is measured per-node capacity under realistic workloads.

Example: $P = 6{,}000\text{ req/s}$, target max utilization $70\%$, across $N = 3$ identical nodes:

\[
C \geq \frac{6000}{(3-1)\times 0.7} \approx 4286 \text{ requests/second}
\]

Each node must handle at least ~4,286 req/s under measured workloads so two survivors carry peak traffic without exceeding 70% utilization.

Never use theoretical CPU-core numbers or static-file benchmarks as production capacity. Benchmark with realistic TLS, compression, request bodies, cache hit/miss ratios, log volume, WebSocket/gRPC connections, and upstream latencies.

### Headroom and Scaling

- Reserve headroom for bursts and deployments.
- Account for concurrent connections, file descriptors, memory, bandwidth, and TLS handshake rates.
- When scaling out, check warm-up, cold caches, and health checks before admitting full traffic.
- When scaling in, drain connections and wait for worker shutdown deadlines.
- Know LB limits: max connections, req/s, bandwidth, target counts, and API quotas.
- Ensure downstream application backends also have capacity after Nginx failover.

HA is not just adding another Nginx node; the entire downstream path must absorb failover shifts.

## 11. Sessions, Caches, Files, and Shared State

Design multi-node Nginx tiers so requests hitting any node succeed cleanly.

### Sessions and Authentication

In-memory sessions on a single Nginx/app node vanish when subsequent requests land on another node. Prefer HA shared session stores (database/cache services) or well-designed stateless tokens. When sticky sessions are unavoidable, define failover behavior and session recovery when nodes drop.

### Uploads and Static Files

Never store uploads solely on one Nginx node's local disk if clients can switch nodes. Use object storage, HA shared filesystems, or have application backends manage uploads. With shared filesystems, evaluate latency, locking, throughput, and storage failure domains.

Static assets should deploy from identical versioned artifacts across all nodes or serve from CDNs/object storage. Staggered asset rollouts cause HTML from new nodes to reference assets missing on old nodes.

### Caching

Local-disk Nginx proxy caches are independent per node. Hit ratios may vary slightly across nodes without being a bug. Decide whether to:
- Accept per-node caches and independent warm-up.
- Use shared cache storage if filesystem semantics and locking fit.
- Offload caching to CDNs or dedicated cache tiers.
- Version cache keys to prevent stale content after rollouts.

Do not assume sharing one disk cache directory across multiple Nginx processes/hosts is safe or fast. Check filesystem semantics, cache loader/manager behavior, and permissions.

### Rate Limiting and Shared State

`limit_req_zone` and `limit_conn_zone` use shared memory within a single Nginx instance. They do not synchronize counters across independent Nginx machines. When traffic spreads across nodes, per-node IP limits allow aggregate rates up to $N \times \text{limit}$. For strict cluster-wide quotas, enforce limits at the front LB/API gateway or a shared quota service.

## 12. Observability and Controlled Fault Testing

To prove HA, collect metrics at every tier:

| Tier | Metrics / Events to Monitor |
| --- | --- |
| Load balancer | Target health, request/connection rates, failover events, 4xx/5xx, TLS errors |
| Nginx nodes | CPU, memory, active connections, request rates, worker counts, reload errors |
| Nginx upstreams | `$upstream_addr`, `$upstream_status`, connect/header/response times, retries |
| Backends | CPU, memory, queues, latency, errors, dependency health |
| Network | Packet loss, retransmits, bandwidth, DNS resolution, route changes |
| Certificates | Expiry, chain validation, SNI mismatches, renewal status |
| Clients | Connection resets, retries, timeouts, reconnect success |

Propagate request IDs across LB, Nginx, and applications to trace which node served any request. Sync clocks with NTP/chrony to align logs across hosts. Ship logs centrally; local logs disappear when instances are replaced.

### Controlled Failure Tests

Exercise scenarios in staging or approved game days:

- Stop the Nginx process on one node.
- Disable a network interface or block a node's backend port.
- Force a health endpoint to fail.
- Drain a node and roll out a new config.
- Simulate losing an availability zone where platform supports it.
- Fail the active LB and confirm standby/VIP takeover.
- Test expired or missing certificates on a canary without impacting production.
- Fail an upstream backend to verify Nginx nodes keep serving unrelated routes.

In each test, measure detection time, removal time, failed requests, recovery time, and reset connections. Verify both new clients and active connections. Never stop at seeing green dashboards; send end-to-end synthetic requests from entry endpoints to backends.

## 13. Lab: Deploying Two Nginx Nodes Behind a Load Balancer

This lab demonstrates a simple Layer 7 LB fronting two Nginx instances. You can use a managed LB, HAProxy, or a three-VM/container lab. The example uses HAProxy as the LB; configs are illustrative—adjust addresses and packages for your environment.

### Step 1 — Prepare Two Nginx Nodes

- Nginx A: `10.0.1.11`, listening for LB traffic on port 8080.
- Nginx B: `10.0.2.11`, listening for LB traffic on port 8080.
- Both share identical virtual hosts, static content, and reverse proxy policies.
- Place nodes in separate failure domains if supported.
- Backend app exposes `/healthz` and `/api/`.

Example Nginx server block on node A:

```nginx
server {
    listen 10.0.1.11:8080;
    server_name app.internal;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://app_backend;
    }
}
```

On node B, change the bind address to `10.0.2.11:8080`. In real environments, bind listeners on private interfaces and restrict firewall rules so only the LB can connect.

### Step 2 — Configure HAProxy as Load Balancer

Minimal example config:

```haproxy
frontend nginx_http
    bind :80
    default_backend nginx_nodes

backend nginx_nodes
    balance roundrobin
    option httpchk GET /healthz
    http-check expect status 200
    server nginx_a 10.0.1.11:8080 check inter 2s fall 3 rise 2
    server nginx_b 10.0.2.11:8080 check inter 2s fall 3 rise 2
```

Health checks hit each Nginx node's HTTP endpoint. `fall 3` requires three consecutive failures before marking a node down; `rise 2` requires two consecutive passes to re-admit it. Tune parameters to balance detection speed against false positives.

Do not use this minimal HTTP lab config as a production public edge: it omits TLS, ACLs, logging, timeouts, rate limits, and HA for HAProxy itself. Production LBs require LB HA and firewalling backend ports to LB sources only.

### Step 3 — Validate Configs and Send Requests

Validate Nginx on every node with `nginx -t`; validate HAProxy with your version's check command (e.g., `haproxy -c -f /etc/haproxy/haproxy.cfg`). Reload each service per environment procedures.

Send repeated requests through the LB's public/lab endpoint:

```bash
for i in $(seq 1 20); do
    curl -sS http://<LB_ADDRESS>/healthz
done
```

You can add a node-identifying header inside the lab to verify distribution, yet omit topology-leaking debug headers from production responses.

### Step 4 — Simulate Single-Node Failure

In the lab, stop Nginx A or block LB traffic to node A port 8080. Observe:
- HAProxy detects failing health checks.
- Node A leaves the pool.
- New requests keep flowing to node B.
- Existing open connections to A may reset; clients must retry/reconnect cleanly.
- Once A returns, it receives traffic only after passing enough consecutive health checks.

Measure time from fault injection until the LB stops sending traffic. Compare against your service's RTO target.

### Step 5 — Verify Post-Failover Capacity

Generate synthetic load near projected peak in the lab. Verify node B retains sufficient CPU, memory, connections, and bandwidth while A is offline. If B saturates, you have diagrammed redundancy without real HA capacity.

### Step 6 — Recover and Revert

Restart Nginx A, check its health endpoint, and wait for the LB to re-admit it. Remove test firewall rules, restore initial config, and confirm both nodes report healthy. Never perform destructive failover drills in production without planning and maintenance windows.

## 14. Troubleshooting HA and Load Balancer Issues

| Symptom | Possible Cause | Investigation and Fix |
| --- | --- | --- |
| Both Nginx nodes healthy yet domain unreachable | LB or DNS/entry endpoint fault | Check DNS, public endpoints, LB listeners, and LB health |
| One Nginx node receives zero traffic | Wrong health check path/host, firewall, or marked down | Query health endpoint directly from LB network; inspect target health and access logs |
| LB marks node healthy yet requests return 502 | Probe checks only process while routes/upstreams fail | Use proper readiness/synthetic checks and check Nginx error logs |
| One node returns different responses than peers | Config drift, asset version, certificate, or module mismatch | Compare config revisions, Nginx versions, modules, and artifacts |
| Access logs record LB IP instead of client IP | Missing Real IP config or wrong trusted CIDRs | Check XFF/PROXY protocol, `set_real_ip_from`, and firewalls |
| Wrong `X-Forwarded-Proto` header | LB fails to overwrite header or TLS terminates on unexpected hop | Audit TLS topology and headers at every hop |
| Node fails yet LB keeps sending traffic | Health interval/fall threshold too slow or unrepresentative probe | Tune probes, timeouts, fall/rise, and retest failures |
| Recovered node gets overwhelmed | Admitted straight to full traffic or cold cache | Use warm-up, gradual traffic ramp/slow start if LB supports |
| Traffic piles onto one node | Sticky sessions, source IP hash, weights, or connection lifetimes | Check balancing algorithm, NAT, affinity, and active connections |
| WebSocket/gRPC resets on failover | Open connections cannot migrate across nodes | Design reconnect/resume and drain prior to maintenance |
| DNS IP changed yet clients hit old endpoint | Resolver caching, TTLs, or connection pools | Check resolver/client caches; use LB health-based endpoints for fast failover |
| VIP fails to move to standby | VRRP/Keepalived, network advertisement, or health tracking fault | Check peer states, priorities, interfaces, firewalls, and split-brain |
| Both LBs claim active | Split-brain or network partition | Check VRRP advertisements, fencing, and VIP ownership controls |
| Per-IP quotas differ across Nginx nodes | Rate limit zones stay local to one instance | Enforce cluster-wide quotas at shared gateway/service or divide quota per node |
| ACME challenges fail intermittently | Challenge lives on one node while LB routes to others | Serve challenges at edge, shared store, or use DNS-01 |
| Failover works yet survivor returns 5xx | Insufficient $N+1$ capacity or shared backend failure | Measure peak under failover and inspect downstream capacity |
| Load balancer becomes SPOF | Single LB instance/zone | Deploy managed HA LB or verified failover LB pair |

### Isolation Sequence

1. Confirm clients resolve DNS properly and reach the entry endpoint.
2. Check LB listeners, target pools, health states, and failure domains.
3. Call each Nginx node's health endpoint directly from the LB network.
4. Compare configs, certificates, versions, modules, and artifacts across nodes.
5. Verify XFF/PROXY protocol, TLS termination, and headers at each hop.
6. Correlate access/error logs via request IDs across LB, Nginx, and apps.
7. Check session affinity, long-lived connections, caches, quotas, and retries.
8. Measure capacity with one node or one zone removed.
9. Perform controlled failover drills measuring RTO, failed requests, connection resets, and recovery time.

## 15. Self-Check Exercises and Suggested Answers

**Exercise 1.** Why do two Nginx nodes behind a single load balancer not eliminate all SPOFs?

*Hint:* That single load balancer remains a single entry point; if it fails, clients cannot reach either Nginx node.

**Exercise 2.** How does a Layer 4 load balancer differ from a Layer 7 load balancer?

*Hint:* Layer 4 operates on transport connections/protocols; Layer 7 parses HTTP and routes by host, path, headers, or cookies.

**Exercise 3.** What does a passing TCP health check prove?

*Hint:* Only that the listener accepts TCP connections; it does not prove routes, certificates, or application upstreams work.

**Exercise 4.** What advantage does active-active hold over active-passive?

*Hint:* All nodes serve traffic and utilize capacity normally; when one fails, survivors continue seamlessly if capacity suffices.

**Exercise 5.** Why does DNS failover not guarantee instant traffic shifting?

*Hint:* Resolvers, operating systems, and applications can cache DNS records past TTLs or keep pooled connections open to old IPs.

**Exercise 6.** What problem does VRRP/Keepalived solve?

*Hint:* Allows a standby node to take over a VIP when an active node fails on supporting networks; it does not replace multi-zone LBs.

**Exercise 7.** When TLS terminates at the LB, what might backend Nginx log for `$scheme`?

*Hint:* Likely `http` if the LB → Nginx hop uses HTTP; external schemes must be passed by the LB via trusted headers and logged at the edge.

**Exercise 8.** Why should you never trust `X-Forwarded-For` from arbitrary sources?

*Hint:* Clients can forge headers directly; trust headers solely from authenticated, network-restricted LBs.

**Exercise 9.** How do local in-memory sessions impact failover?

*Hint:* Subsequent requests landing on another node lose session state; use shared stores or stateless tokens.

**Exercise 10.** What does $N+1$ capacity mean?

*Hint:* After losing one node, remaining nodes still handle peak traffic within target utilization headroom.

**Exercise 11.** Why do open WebSockets not automatically move to another Nginx node when the LB marks the current node unhealthy?

*Hint:* Open TCP connections are bound to the old node; they must close so clients reconnect to a surviving node.

**Exercise 12.** Does Nginx `limit_req_zone` synchronize counters across two Nginx machines?

*Hint:* No. Shared memory zones cover only workers inside one instance; cluster-wide quotas require a shared layer.

**Exercise 13.** If an ACME HTTP-01 challenge resides on only one node, what happens?

*Hint:* The LB may route the challenge verification request to another node lacking the token, failing domain validation.

**Exercise 14.** What should you measure during a single-node Nginx failover test?

*Hint:* Detection/removal time, failed requests, connection resets, load on surviving nodes, and total recovery time.

**Exercise 15.** Why use a canary when updating configuration across multiple Nginx nodes?

*Hint:* Catches config drift or errors on one node before a rollout disrupts the entire pool.

## 16. Deployment Checklist and Conclusion

- [ ] Diagram entry layers, LBs, Nginx nodes, application upstreams, and dependencies.
- [ ] Identify SPOFs across DNS, LBs, networks, zones, certificates, storage, configs, and backends.
- [ ] Choose active-active or active-passive matching capacity, state, and operational model.
- [ ] Deploy genuinely HA LBs; avoid leaving a single LB instance as an entry SPOF.
- [ ] Spread Nginx nodes across independent hosts/racks/availability zones where possible.
- [ ] Choose matching health checks: TCP, TLS, liveness, readiness, or synthetic.
- [ ] Align trusted proxies, XFF/PROXY protocol, and TLS topologies consistently.
- [ ] Keep configs, versions, modules, certificates, assets, and secrets synchronized across nodes.
- [ ] Design sessions, uploads, caches, and rate limits accounting for local vs. shared state.
- [ ] Size $N+1$ capacity against peak traffic and post-failure headroom.
- [ ] Monitor target health, request/error rates, latency, connections, backend saturation, and certificate expiry.
- [ ] Execute rolling/canary rollouts, drain nodes before maintenance, and retain rollbacks.
- [ ] Test node failures, LB failovers, zone outages, DNS shifts, and client reconnects.
- [ ] Measure RTO, failed requests, connection resets, and recovery times during drills.
- [ ] Protect health endpoints, status pages, backend listeners, and logs from unauthorized access.

**Conclusion:** Multiple Nginx instances form a truly HA architecture only when traffic routes smoothly to healthy survivors and shared layers do not become single points of failure. A front load balancer supplies stable endpoints, health-based routing, and connection draining; the LB itself must be HA, health checks must reflect genuine readiness, and nodes must span failure domains. Configs, certificates, sessions, caches, logs, and quotas must account for multi-instance execution, and capacity must satisfy the $N+1$ rule. Validate everything via controlled failure tests, measure RTO, and prove clients reconnect cleanly before declaring the system highly available.

### Official References

- [NGINX — HTTP Load Balancing](https://nginx.org/en/docs/http/load_balancing.html): upstream load balancing and algorithms.
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream servers, weights, health/failure parameters, and shared zones.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxies and client IP extraction.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy headers, timeouts, and upstream behavior.
- [NGINX Plus — Health Checks](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html): active health checks in NGINX Plus.
- [Keepalived Documentation](https://www.keepalived.org/documentation/): VRRP, virtual IPs, and health tracking.
- [HAProxy Configuration Manual](https://docs.haproxy.org/): frontends/backends, health checks, balancing, and connection management.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probe distinctions and traffic routing.
