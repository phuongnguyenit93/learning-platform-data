# Session Persistence, Connection Draining, and Connection Limits on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud using services such as VPC, ECS, OSS, databases, containers, serverless, and event integration. When traffic sits behind **Server Load Balancer (SLB)**, an application must do more than route requests to healthy hosts—it must answer three questions: **do users need to return to the same backend, how do we take a backend offline without dropping in-flight requests, and can the system handle growing request/connection counts?**

The three corresponding mechanism groups are **session persistence** (sticky sessions), **connection draining** (gracefully draining connections before shutdown), and **connection capacity/limits**. They interact with one another while solving distinct problems. Choosing and testing all three properly gives a load-balanced system the right availability, scalability, and operational cost.

> This lesson belongs to the **DNS and Load Balancing** chapter. Guidance focuses on Alibaba Cloud Application Load Balancer (**ALB**), Network Load Balancer (**NLB**), and Classic Load Balancer (**CLB**). Features, timeouts, and limits vary by product type, edition, Region, and deployment mode; verify live configuration before modifying production systems.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **application sessions**, **TCP connections**, **HTTP keep-alive**, and **sticky sessions** on load balancers.
2. Explain ALB/CLB cookie persistence and NLB source-IP hashing, along with their limitations when backends change.
3. Organize backend removal workflows using **health checks**, **stopping new requests**, **connection draining**, and **graceful shutdown** inside the app.
4. Distinguish **QPS/RPS**, **CPS** (new connections/second), **concurrent connections**, bandwidth, timeouts, and billing **LCUs**.
5. Design test cases for sticky sessions, slow requests, WebSockets, and connection load; identify key CloudMonitor metrics to watch.
6. Choose appropriate mechanisms for login-based websites, stateless APIs, TCP/gRPC apps, and multi-Zone rolling updates.
7. Diagnose causes of dropped sessions, cut connections during deployments, or connection failures under rising traffic.

## 2. Layers to Distinguish: DNS, Load Balancer, TCP, and Application Sessions

Suppose `app.example.com` is configured via **CNAME** pointing to an ALB domain name. Two ECS instances `app-a` and `app-b` handle HTTP requests, while login/cart data is stored in a shared store.

~~~mermaid
flowchart TB
    C["Browser / API client"] -->|"Lookup DNS app.example.com"| DNS["DNS: CNAME to ALB domain"]
    DNS -->|"Resolve service address"| LB["ALB HTTPS listener :443"]
    C -->|"HTTPS: multiple requests / connections"| LB
    subgraph VPC["VPC in one Region"]
      LB --> SG["ALB server group"]
      SG --> A["ECS app-a — Zone A"]
      SG --> B["ECS app-b — Zone B"]
      A --> SH["Shared Redis / session database"]
      B --> SH
    end
    OBS["CloudMonitor + access logs + application metrics"] -.-> LB
    OBS -.-> A
    OBS -.-> B
~~~

| Concept | Operating layer | Meaning |
| --- | --- | --- |
| **DNS record and TTL** | Domain resolution | Determines the load balancer address clients reach; stores no login state and does not pin requests to an ECS. |
| **Load-balancing algorithm** | Listener/server group | Picks backends via round robin, weighted round robin, least connections, hash, or other product-supported methods. |
| **Session persistence (stickiness)** | Backend selection rule | Tries to route consecutive requests from the same client to the same backend while persistence conditions remain valid. |
| **TCP connection** | Transport | Source/destination IP/port/protocol tuple; one HTTP keep-alive connection can carry many requests, and HTTP/2 adds multiplexing. |
| **Application session** | Application | Cart, login, transaction, or user context state, typically identified by an application token/cookie. |
| **Health check** | Load balancer and backend | Detects eligible backends to receive traffic; does not verify all business logic if the probe endpoint is too simple. |
| **Connection draining** | Backend lifecycle changes | Gives established requests/connections time to finish when a backend stops taking new traffic. |
| **Graceful shutdown** | Application/OS itself | Stops accepting new work, finishes in-flight tasks, closes sockets, and releases resources before process exit. |

**Illustrative distinction:** a user logs in with the application's `SESSION_ID` cookie, while ALB can insert a `SERVERID` cookie to remember the backend. The two cookies serve different purposes. If `app-a` stops, ALB routes requests to `app-b`; if `SESSION_ID` state lived only in `app-a`'s RAM, the user still loses their session even though ALB worked correctly.

**DNS does not perform connection draining.** Lowering TTL or switching a CNAME affects future name lookups; open TCP connections, DNS caches, and active sessions do not vanish or migrate synchronously just because a DNS record changed. To swap backends behind **one** running load balancer, operate on server groups and proper draining policies.

## 3. Session Persistence: Routing a Client's Requests Back to the Same Backend

### 3.1. Why Sticky Sessions?

Consider an application storing login sessions in each ECS's local memory:

~~~text
Request 1: Client A -> ALB -> app-a -> creates session state in app-a RAM
Request 2: Client A -> ALB -> app-b -> app-b lacks that state
Result: user may be forced to log in again or lose their cart
~~~

Enabling sticky sessions reduces this issue while the backend **stays healthy** and the client preserves the persistence identifier. However, when a backend fails, is removed from the server group, or its cookie expires, requests may shift to another backend. Therefore:

- **Sticky sessions optimize routing affinity**, not durable session data storage.
- For production requiring HA/rolling deploys, prefer **stateless app servers**; use signed tokens where appropriate or store sessions in a shared data store like Redis/database with TTL, encryption, and HA.
- If an app inherently holds local state (such as WebSocket sessions), design reconnect, resume, and state sync across backend changes.

### 3.2. ALB: Cookie Insert and Cookie Rewrite

ALB distributes L7 requests (HTTP/HTTPS/QUIC per supported listeners). For **Server/IP server groups** in eligible ALB editions, enable session persistence at **ALB → Server Groups → Edit Server Group → Session Persistence**, then pick a cookie mode:

| Mode | How it works | What to configure |
| --- | --- | --- |
| **Insert Cookie** | ALB inserts `SERVERID`; per current docs, ALB also inserts `SERVERCORSID` with `SameSite=None` for cross-origin scenarios. Subsequent requests carrying the matching cookie route to the recorded backend. | Enable persistence and set **Session Persistence Timeout**; docs specify valid range **1–86,400 seconds**. |
| **Rewrite Cookie** | The backend issues a cookie named by the app; ALB rewrites the cookie value to route subsequent requests. | Specify **Cookie Name** in ALB; backend must actively issue the cookie and manage its lifecycle. |

Insert-cookie example:

~~~text
Client                         ALB                         app-a
  | GET /cart -----------------> |                            |
  |                              | ------ GET /cart ---------->|
  | <--- Response + SERVERID ----|<--------- Response ---------|
  |                              |                            |
  | GET /checkout                |                            |
  | Cookie: SERVERID=... ------> | ------ GET /checkout ------>|
  | <--------- Response ---------|<--------- Response ---------|
~~~

**Important ALB limits and notes:**

- **ALB Extensible Edition does not support session persistence** per current docs. For Basic/Standard/WAF-enabled, verify feature support and limits for your exact edition.
- Session persistence is unsupported when **cross-zone load balancing is disabled** on that server group. Review Zone design if you want both stickiness and same-Zone optimization.
- Do not configure persistence this way for **Function Compute server groups**.
- Overly long timeouts keep old clients pinned to old backends, causing **load imbalance** when scaling out; overly short timeouts defeat stickiness.
- ALB cookies work only if clients **store and resend cookies**; custom API clients, `curl`, cross-origin credentials, or browser cookie policies can interfere.
- If a backend becomes unhealthy, the load balancer may reroute; **do not assume a valid cookie forces ALB to send requests into a broken backend**.

### 3.3. CLB: Pinning by IP or Cookie Depending on Listener

In **Classic Load Balancer**, persistence depends on listener layer:

| CLB listener | Mechanism | Time limits per FAQ |
| --- | --- | --- |
| **TCP/UDP (L4)** | Sticks to backend based on client **source IP**. | Up to **3,600 seconds** for L4 persistence per FAQ docs. |
| **HTTP/HTTPS (L7)** | **Cookie insert** or **cookie rewrite** similar in principle to ALB. | Insert cookie **1–86,400 seconds**; rewrite cookie lifecycle managed by app. |

CLB-specific scenarios to verify:

- With HTTP/HTTPS cookie insertion, **4xx** responses may not insert cookies as expected.
- A **302 redirect** flow can change `SERVERID` or cause misleading test observations.
- Source IP persistence cannot distinguish multiple users behind **the same NAT proxy**; all may funnel onto one backend, skewing load.
- L4 persistence **is not based on user session cookies** and does not guarantee application-layer login state.

### 3.4. NLB: Connection Affinity and L4 Hashing Algorithms

**Network Load Balancer** operates at L4. Depending on server group and listener types, scheduling options include:

- **Source IP Hashing**: uses consistent hashing on **source IP**; requests/connections from the same source IP tend to hit the same backend.
- **Four-element Hashing**: hashes four fields **source IP, destination IP, source port, destination port**, suited for per-flow distribution.
- **Round Robin / Weighted Round Robin**: distributes sequentially or by weight; does not guarantee the same client returns to the same host.
- **QUIC ID Hashing**: hashes on QUIC Connection ID in supported scenarios.

In the NLB Console, go to **NLB → Server Groups → Create/Edit → Scheduling Algorithm** and choose based on protocol, edition, and server group. Never interpret `Source IP Hashing` like an HTTP cookie: NLB does not read `SESSION_ID` or `SERVERID` at L7 to apply this algorithm.

**Limits of IP-based affinity:** two corporate users can share one public IP via NAT; one user's IP can change when switching Wi-Fi/4G or using proxies; backend lists and weights change during scaling. Hence IP hashing is not an application identity and does not guarantee immutable backend pinning.

### 3.5. Choosing How to Maintain State

| Use case | Recommendation |
| --- | --- |
| Legacy website storing sessions per ECS | Optionally enable ALB/CLB cookie persistence during transition, with a roadmap to externalize session state from host memory. |
| Stateless REST API with self-contained access tokens | Usually **no session persistence needed**; prioritize even load balancing and backend scaling. |
| WebSocket / long polling | An open connection stays pinned to one backend; design reconnect and state recovery after disconnect, and tune draining timeouts. |
| TCP service with many short connections | Pick NLB, evaluate source IP/four-tuple hashing and real NAT distribution. |
| Stateful app requiring zero cart loss after failover | Store shared state and test failover; **sticky sessions alone cannot meet the requirement**. |

## 4. Connection Draining: Removing Backends with Minimal Disruption

### 4.1. What Does Draining Do?

When patching, upgrading ECS, swapping container images, or scaling down a server group, removing a backend and immediately killing its process can sever active HTTP requests, WebSockets, or TCP connections. **Connection draining** grants a retiring backend a **drain grace window** to finish in-flight work while stopping new work from landing on it.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant LB as ALB/NLB
    participant A as app-a (draining)
    participant B as app-b (healthy)
    C->>LB: Request 1 (slow processing)
    LB->>A: Forward Request 1
    Note over LB,A: Start draining / remove backend
    C->>LB: New Request 2
    LB->>B: Forward Request 2
    A-->>LB: Finish Request 1 before timeout
    LB-->>C: Response 1
    B-->>LB: Finish Request 2
    LB-->>C: Response 2
    Note over A: Drain timeout expires or completes, then shut down safely
~~~

Draining duration must be long enough for existing work to finish, yet not infinite. If the timeout expires while connections remain open, the load balancer **may actively close the connections**. Thus draining is a **bounded transition window**, not a guarantee every long-running request succeeds.

### 4.2. ALB: Configuration and Limits

Per current ALB documentation:

- **Standard** and **WAF-enabled ALB** support connection draining; **Basic** and **Extensible Edition** do not.
- Configured at **ALB → Server Groups → Edit Server Group → Advanced Settings → Connection Draining**.
- **Connection Draining Timeout** allows **0–900 seconds**, defaulting to **300 seconds** in documented server group settings. A value of **0** drops connections immediately.
- Supports **HTTP** and **WebSocket** sessions; does not apply to Function Compute server groups under this feature.
- ALB triggers draining when **removing a backend** or when **health checks fail due to backend issues**. Do not assume every server group edit triggers the exact draining cycle.
- For HTTP requests, set **draining timeout larger than listener connection request timeout**, giving in-flight requests a chance to complete before ALB cuts the session.

Example: an API has max request durations around 45 seconds and listener request timeout 60 seconds. A **90-second** draining timeout is a sensible starting point for **testing**, adding margin for network latency and resource cleanup. This is not a mandatory Alibaba Cloud value; base final numbers on measured request duration distributions and tests.

### 4.3. NLB: Draining for TCP/UDP Connections

On NLB, enable connection draining at **NLB → Server Groups → Edit** for eligible backend types:

- **Disabled** by default.
- When enabled, set timeout **0–900 seconds**; **0** disconnects immediately.
- When a backend is removed or fails health checks, NLB stops routing **new connections** to it; existing connections remain governed by draining policy.
- When **disabled**, current NLB docs note NLB **does not actively terminate existing connections right away**; they can persist until closed by clients or session expiration. Enabling draining enforces a **maximum deadline** to actively close them upon expiration.

For **WebSockets**, long-lived TCP, or multi-minute streams, too short a timeout disconnects clients prematurely. Conversely, too long a timeout slows backend removal/reclamation. Combine **client reconnect/backoff**, resume protocols, and **monitoring open connection counts**.

### 4.4. Load Balancer Draining vs. Application Graceful Shutdown

A rolling update sequence can follow:

1. **Prepare new backends**: launch new version, verify health checks, dependencies, and capacity.
2. **Expand server group**: add new backends and wait for healthy status; if sticky sessions exist, observe existing clients still hitting old backends.
3. **Drain old backends**: remove/adjust old backends in the server group via product workflow, confirming draining starts.
4. **Stop taking new work in the app**: flip readiness/HTTP shutdown, stop polling new queue jobs, avoid starting unneeded long transactions.
5. **Wait for in-flight requests and connections**: monitor active requests, active connections, error rates, and timeouts.
6. **Stop process / terminate ECS or container**: only after active load drains or the grace period permits.
7. **Post-deploy verification**: check p95/p99 latency, error rates, reset connections, sessions/logouts, and logs.

**Specifically for Kubernetes ACK:** `terminationGracePeriodSeconds`, `preStop` hooks, readiness probes, and load balancer Endpoint/target sync must align with draining timeout. Never set a 10-second pod grace period expecting ALB to preserve requests for 120 seconds if the container is already killed at 10 seconds.

### 4.5. Interaction Between Persistence and Draining

Suppose a client holds a sticky cookie pointing to `app-a`. Once `app-a` begins draining, ALB must stop assigning new work to it per product behavior; new requests may move to `app-b`. If session state lived solely in `app-a`'s RAM, the client loses state immediately on transition. Thus:

- Draining helps **finish current work**, not **migrate session data**.
- Sticky sessions help **keep new requests on the same backend while valid**, not **recover sessions after backend removal**.
- Shared session stores, idempotency keys, controlled retries, and checkpoints solve what those two features cannot handle on their own.

## 5. Connection Limits: Metrics That Cannot Substitute for One Another

### 5.1. RPS/QPS, CPS, and Concurrent Connections

| Metric | Symbol | Unit | Meaning |
| --- | --- | --- | --- |
| **Requests per second / Queries per second** | RPS/QPS | request/s | HTTP/HTTPS requests processed per second. |
| **New connections per second** | CPS | connection/s | Rate of establishing new TCP/UDP connections per second. |
| **Concurrent connections** | CC | connection | Connections simultaneously handled at a given instant. |
| **Active connections** | — | connection | Typically TCP connections in `ESTABLISHED` state per product metric definition. |
| **Inactive connections** | — | connection | TCP connections not in `ESTABLISHED` and/or UDP tracked per metric definition. |
| **Bytes transferred / bandwidth** | — | byte, bit/s | Data volume and transfer rate; impacts performance/billing. |
| **Connection/request timeout** | — | seconds | When connections sit idle or requests run slow, the LB/app may close them. |
| **LCU (Load Balancer Capacity Unit)** | LCU | billing unit | Measures consumption across dimensions; **LCU billing is not a hard technical cap**. |

**Quantitative example:** 1,000 new connections per second, each lasting an average of **120 seconds**, yields steady-state concurrency of roughly:

\[
\text{CC} \approx \text{CPS} \times \text{mean connection lifetime}
= 1{,}000 \times 120 = 120{,}000.
\]

This is an estimate via **Little's Law** under relatively steady traffic, not an Alibaba Cloud quota. With HTTP/2 multiplexing or HTTP keep-alive, **one TCP connection can carry many requests**: a system can achieve **high QPS with low CPS**. If clients open/close TCP constantly, CPS rises even if QPS stays flat.

Conversely, 10,000 open WebSockets create **high concurrent connections** even with very few new HTTP requests. Never predict capacity from a single metric.

### 5.2. Product Limits and Settings to Look Up

| Product / feature | Reference value from official docs | How to interpret accurately |
| --- | --- | --- |
| **Upgraded ALB**, connections to **one backend/IP** in **one Zone** | **250,000 concurrent connections**, per current ALB quotas page | Applies to upgraded ALB; exceeding it can cause port allocation errors. Adding backends/IPs spreads per-target load. |
| **ALB listener** idle connection timeout | **1–600 seconds**, default **15 seconds** per current listener docs | Idle timeout is not session cookie timeout or draining timeout. |
| **ALB listener** connection request timeout | **1–600 seconds** in advanced settings | Caps request time; coordinate with long requests and draining. |
| **ALB server group** insert-cookie persistence | **1–86,400 seconds** | Sticky expiry does not imply application session expires simultaneously. |
| **ALB Standard/WAF** connection draining | **0–900 seconds**, default **300 seconds** | On server group; unsupported on Basic/Extensible per current docs. |
| **NLB** connection draining | **0–900 seconds**, disabled by default | When enabled, timeout caps connection retention after backend removal. |
| **NLB per VIP**, maximum published performance | **200,000 new connections/s**, **5,000,000 concurrent connections** per VIP | Auto-scaling ceiling by design, not an instant guarantee for every account, Region, or workload. |
| **CLB** persistence | L4 source-IP up to **3,600 seconds**, L7 insert cookie up to **86,400 seconds** | CLB connection capacity depends on **instance specification** and listener type; check live instance specs. |

NLB can auto-scale VIP capacity with load; per docs, total instance capacity depends on Zones/VIPs, yet **scaling ramp time, account quotas, listener types, network links, TLS handshakes, and backend capacity** can bottleneck sooner. Never treat **5 million** as a guaranteed SLA for a single spike test.

**Upgraded ALB:** instances created from 2025-02-25 onward default to the upgraded architecture per product announcements; check existing instance status before applying limits/rules specific to upgraded ALBs.

### 5.3. LCU Factors Differ from Connection Limits

ALB/NLB may bill via **LCUs** based on consumption across dimensions such as:

- **New connections**: high when clients open many short-lived connections.
- **Concurrent connections**: high for keep-alive, TCP sessions, long-lived WebSockets.
- **Processed bytes**: high for file transfers, images, or streaming.
- **Rule evaluations** (ALB): rises when many rules are evaluated, per product rules.

Never deduce that "1 LCU equals 3,000 connections" means the load balancer caps out at 3,000 connections. **LCU is a billing conversion unit**, whereas **capacity/quota** is a separate technical limit found in the quota docs. Estimate bills using **peak hours** rather than daily request totals alone.

### 5.4. Designing to Avoid Backend Connection Exhaustion

Even before ALB/NLB hits any limit, backends can bottleneck due to:

- **File descriptors** or `ulimit -n` too low; process stops accepting sockets.
- **Thread/event-loop/worker pool** saturation, backing up request queues.
- **Database connection pool** exhaustion; requests waiting on DB inflate concurrency.
- **Mismatched keep-alive/idle timeouts** across client, LB, and backend, leaving lingering sockets.
- **Source-port exhaustion / SNAT**, especially through NAT or with too few backend IPs.
- **Hot-spotting one backend** due to overly long sticky sessions or many clients behind one proxy IP.
- **Timeout/retry storms**: clients retrying en masse against slow backends multiply CPS/QPS above baseline load.

Example: ALB is healthy, yet each ECS has only 100 DB connections. Under 8,000 concurrent DB-bound requests, the DB pool becomes the bottleneck even though ALB handles hundreds of thousands of connections. Measure DB pool wait times, bound application concurrency, and scale backends/DBs in the right places.

## 6. Reference Design: Multi-Zone API and Rolling Deployment

### 6.1. Recommended Architecture

~~~mermaid
flowchart TB
  User["Browser / API / WebSocket"] --> DNS["DNS: app.example.com\nCNAME to ALB domain"]
  DNS --> ALB["Internet-facing ALB\nHTTPS listener :443"]
  ALB --> G["Server Group\nhealth check + draining"]
  subgraph VPC["VPC in same Region, multiple Zones"]
    G --> A["ECS app-a\nZone A"]
    G --> B["ECS app-b\nZone B"]
    G --> C["ECS app-c\nZone B"]
    A --> S["Shared session state / cache"]
    B --> S
    C --> S
    A --> DB["HA-configured RDS"]
    B --> DB
    C --> DB
  end
  MON["CloudMonitor + SLS access logs + alerting"] -.-> ALB
  MON -.-> G
~~~

Recommended decisions:

- **DNS:** point a CNAME to the **ALB domain name** per Alibaba Cloud guidance; do not hardcode dynamic VIPs into A records when unsupported by product guidance.
- **Sessions:** for REST APIs with access tokens and stateless backends, leave **persistence off**; if temporary stickiness is required, enable **insert cookie** with timeout near business session length and verify load distribution.
- **Draining:** enable on supported server groups; pick timeout based on **p99 request duration** and WebSocket behavior.
- **Health checks:** use `/healthz` or a readiness endpoint reflecting request acceptance capability; avoid heavy queries in health checks.
- **Capacity:** monitor CPS, CC, QPS, request duration, 4xx/5xx, timeouts, and backend load; configure alert thresholds and scaling plans.
- **Recovery:** new backends must already have required config, schemas, session stores, and DB connectivity before receiving production traffic.

### 6.2. Scenario: Replacing One ECS While Serving 500 Sessions

Suppose `app-a` holds 500 sessions; a few clients run 10-minute WebSockets, while most requests take under 2 seconds.

1. Add `app-c`, wait for healthy status, and verify new requests land on it.
2. Enable 120-second draining as a **test assumption**; set application graceful shutdown appropriately, **longer than the drain window where infrastructure allows**.
3. Remove `app-a` from receiving new requests.
4. Watch remaining connections on `app-a`; 10-minute WebSockets may close at 120 seconds, so clients must reconnect to `app-b`/`app-c`.
5. Because session state is shared, migrating backends preserves logins; if stored solely on `app-a`, 500 sessions could break even when draining finishes cleanly.
6. Upon completion, check 5xx/timeouts, reconnect rates, dropped connections, and rollback readiness.

Do not set draining to **900 seconds** out of a "longer is always better" habit. Choose durations matching traffic profiles, deploy policies, system performance, and ability to keep old backends alive.

## 7. Hands-On ALB Lab: Configuring and Testing Sticky Sessions and Draining

### 7.1. Lab Environment

Prepare an ALB edition supporting both features (e.g., **Standard ALB**), an HTTPS/HTTP listener, a **Server**-type server group, and two ECS instances `ecs-a` and `ecs-b` in the same Region VPC, ideally in different Zones. Both ECS instances return distinct **backend IDs** on `/backend`.

Example response from `ecs-a`:

~~~json
{
  "backend": "ecs-a",
  "instance": "10.20.1.10",
  "requestId": "example-request-1"
}
~~~

Sample response from `ecs-b` will return `"backend": "ecs-b"`. Test domain `app.example.com` and private addresses are illustrative; substitute authorized lab resources using valid HTTPS/TLS certificates.

**Permissions and cost:** the account needs RAM permissions for ALB, server groups, listeners, and ECS; restrict security groups so only ALB traffic reaches backend ports; ensure test lab apps are not exposed publicly without authentication. ALB and ECS can accrue charges even with zero requests.

### 7.2. Step 1 — Baseline Test Without Stickiness

1. Add both backends to the server group with equal weights and wait for **healthy**.
2. Leave session persistence off; call `/backend` repeatedly from a client **without** sending cookies.
3. Record `backend`, status codes, and headers; under weighted round robin, requests should distribute across both backends.
4. Do not require **strict alternating order** as pass criteria: algorithms, keep-alive, concurrency, and backend state affect order.

~~~bash
# Replace URL with a lab domain having a valid certificate.
for i in 1 2 3 4 5 6 7 8; do
  curl --fail-with-body --silent --show-error \
    https://app.example.com/backend
  printf '\n'
done
~~~

### 7.3. Step 2 — Enable Cookie Persistence

In the ALB Console:

1. Select Region and exact server group.
2. **Edit Server Group → Session Persistence → Enable**.
3. Pick **Insert Cookie**; set a test timeout, e.g., **120 seconds**.
4. Save and test subsequent requests. For **Rewrite Cookie**, the app must emit the cookie and its exact name must be declared in ALB.
5. Do not disable cross-zone load balancing when persistence is required.

Use a **cookie jar** representing **one client**:

~~~bash
# Save the ALB-issued cookie from the first response.
curl --fail-with-body --silent --show-error \
  --dump-header headers.txt \
  --cookie-jar sticky.cookies \
  https://app.example.com/backend

# Resend saved cookie and update jar from responses.
for i in 1 2 3 4 5; do
  curl --fail-with-body --silent --show-error \
    --cookie sticky.cookies --cookie-jar sticky.cookies \
    https://app.example.com/backend
  printf '\n'
done

# Inspect Set-Cookie in response; avoid posting real cookies publicly.
grep -i '^set-cookie:' headers.txt
~~~

**Expected result:** while both backends stay healthy and the cookie has not expired, requests sharing the cookie jar tend to return the same `backend`. Retest in a real browser if the app relies on CORS, `SameSite`, or multiple domains. `SERVERID` is a routing hint, **not** a user authentication credential; never rely on it for authorization.

### 7.4. Step 3 — Test Draining with Slow Requests

Suppose the app exposes `/slow?seconds=20`, holding the request for ~20 seconds before returning the backend ID. Create such an endpoint only in a **lab** or controlled load environment; never expose an arbitrary slow-request endpoint publicly on the Internet.

1. On the server group, enable **Connection Draining** set to **60 seconds** for testing (ensure listener timeout is compatible).
2. Call the slow endpoint from one terminal and record the start timestamp.
3. While the request is still running, **remove `ecs-a`** or initiate backend removal per product workflow. Confirm the slow request under test **actually landed on `ecs-a`**; otherwise the test does not verify draining on `ecs-a`.
4. Send new `/backend` requests; expect them to hit `ecs-b` once `ecs-a` stops taking new load.
5. Verify whether the slow request finishes before the 60-second timeout; inspect CloudMonitor/ALB logs and app logs.
6. Repeat with a duration longer than the timeout to observe expected disconnect/error behavior; run safely in lab only.

~~~bash
# Test slow request. Do not set --max-time lower than app execution time.
time curl --silent --show-error --max-time 40 \
  https://app.example.com/slow?seconds=20
~~~

**Do not** release the ECS or kill the process the instant draining starts, as doing so cuts the request even while ALB preserves the connection window. When testing WebSockets, add controlled reconnect and disconnect scenarios.

### 7.5. Step 4 — Test NLB/CLB Appropriately

If the service is TCP/UDP rather than HTTP:

- Create an NLB server group with two backends, choose `Source IP Hashing`, and test clients from **different source IPs**, including clients sharing a NAT to observe skew.
- Enable NLB connection draining, set a test timeout, and remove a backend while TCP connections remain open; observe close timing and retries.
- For CLB HTTP/HTTPS, run `SERVERID`/cookie tests similar to ALB; for CLB TCP/UDP, verify source-IP stickiness.

Never use `curl --cookie` to test affinity on a raw TCP listener; tools and tests must match the **protocol layer**.

### 7.6. Step 5 — Cleanup

After the lab, verify no customers or production DNS depend on the test ALB. Check dependencies across backends/server groups/listeners, delete test resources via authorized workflows, and review bills, alerts, and access logs. Never delete shared Redis, databases, ECS, or common resources used by other apps.

## 8. Monitoring Limits and Load Planning

### 8.1. Metrics to Put on Dashboards

| Group | Suggested metrics / observations | What to detect |
| --- | --- | --- |
| **Connection rate** | New connections/s (e.g., NLB `InstanceNewConnection`) | Spikes from client retries, reconnects, DDoS, TLS handshake bursts. |
| **Concurrent connections** | ALB `LoadBalancerMaxConnection`, NLB `InstanceMaxConnection` | Long-lived connection load vs. limits and backend capacity. |
| **Active/drop connections** | NLB `InstanceActiveConnection`, `InstanceDropConnection` | Open sockets and abnormal dropped connections. |
| **Requests and errors** | QPS, HTTP 4xx/5xx, backend response time | App bottlenecks or errors after config changes/rollouts. |
| **Backend health** | Healthy/unhealthy host count, health-check failures | Unready backends or loss of multi-Zone redundancy. |
| **Sticky behavior** | Request split by backend ID, session migrations/relogins | Skew from persistence, failing session store, or dropped cookies. |
| **Draining** | Active/in-flight requests on retiring backends, socket resets, deploy duration | Premature process kills, short timeouts, or lingering long-lived connections. |
| **Capacity bottlenecks** | CPU, memory, FD, app queues, DB pool waits, Redis errors | ECS/ACK/RDS bottlenecks reached prior to LB limits. |
| **Cost** | LCU, processed bytes, EIP/public bandwidth, SLS log volume | Cost-driving usage and over-provisioned setups. |

NLB CloudMonitor uses namespace **`acs_nlb`**; metrics and dimensions (instance, listener, VIP/Zone) are detailed in docs. For ALB, use the ALB CloudMonitor metrics applicable to your edition/instance. When shipping access logs to **Simple Log Service (SLS)**, include storage, query, and retention costs.

### 8.2. Designing Grounded Load Tests

Never run stress loads against production or unauthorized resources. In a properly isolated lab environment, ramp load incrementally and record graphs:

1. **Baseline:** 1–10 clients, short requests, verify status/routing.
2. **Sticky load:** continuous runs sharing a cookie jar; compare backend skew when adding hosts or changing weights.
3. **Keep-alive/HTTP2:** identical QPS with connection reuse to measure CPS vs. CC.
4. **Connection churn:** rapidly opening/closing connections to evaluate CPS, TLS CPU, and port churn.
5. **Long-lived connections:** WebSocket/gRPC/TCP, evaluating concurrent connections, idle timeouts, and draining.
6. **Failure and rollout:** unhealthy backends, backend removal, ACK/ECS deploys; observe errors/reconnects, DB pools, and connection resets.
7. **Cost:** monitor LCU, bandwidth, and log growth as load increases.

A minimal results table should include:

| Test phase | QPS/RPS | CPS | CC | HTTP 5xx/drops | p95 latency | Healthy backends | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline | Measure | Measure | Measure | Measure | Measure | Measure | Persistence off |
| Persistence on | Measure | Measure | Measure | Measure | Measure | Measure | Cookie 120s |
| Add backend | Measure | Measure | Measure | Measure | Measure | Measure | Observe load skew |
| Draining | Measure | Measure | Measure | Measure | Measure | Measure | Slow backend removal |
| Long-lived | Measure | Measure | Measure | Measure | Measure | Measure | WebSocket/TCP |

Replace "Measure" cells with real observed numbers; this document intentionally avoids fabricating benchmark numbers.

## 9. Symptom-Based Troubleshooting

| Symptom | Common causes | How to check |
| --- | --- | --- |
| Same user hits `ecs-a` then `ecs-b` | Persistence off, cookie dropped, expired, unsupported ALB edition, backend unhealthy | Check server group, `SERVERID`/`SERVERCORSID` cookies, health, CORS, and domain |
| Browser stays logged in while `curl` hops backends | `curl` does not store/send cookies by default | Use `--cookie-jar` and `--cookie`, inspect headers |
| CLB HTTP 4xx/302 makes stickiness seem broken | Special cookie insertion/redirect behavior | Check response status, headers, and `SERVERID`; test a 200 endpoint and check CLB docs |
| Traffic piles onto one ECS | Long cookie timeout, source IP hash grouping NAT users, wrong weights | Inspect per-backend request counts, top source IPs, and session persistence |
| After removing backend, in-flight requests get 502/reset | Draining off, timeout too short, app killed before drain completed | Compare drain settings against app shutdown, listener timeouts, and kill timestamp |
| NLB draining off yet connections stay alive after removal | Per NLB behavior, old connections live until client closes or session expires | Enable draining with a chosen timeout if a strict cutoff deadline is required |
| WebSockets drop periodically on deploys | Draining timeout shorter than connection age, client lacks reconnect | Check close codes and logs; add reconnect/resume |
| Clients error after idle periods | ALB/NLB idle timeout, backend keep-alive timeout, or firewall timeouts | Check client–LB and LB–backend timeouts and idle logs |
| Low QPS yet hundreds of thousands of CC | Long-lived TCP/WebSockets or large idle connection pools | Inspect active/inactive CC, socket ages, keep-alive, timeouts |
| CPS spikes after rollout | Retry storms, flapping health checks, disabled connection reuse | Measure new connections, TLS handshakes, client retry/backoff |
| ALB hits port allocation errors to one backend | Upgraded ALB single-Zone per-backend/IP connection limit reached | Check 250,000/Zone/backend IP quota, add backends/IPs, verify vSwitch IP reserve |
| LCU metrics rise despite low client count | High persistent connections, heavy data transfer, or rule evaluations | Break down the 3–4 billing dimensions instead of counting users alone |
| After DNS update, traffic still reaches old endpoint | DNS TTL, recursive caches, or open old TCP connections | Check `dig`, caches, client DNS, and active connections; separate DNS cutover from backend draining |

**Investigation order:** confirm DNS/listeners → check server groups/persistence → check backend health and status → check cookies/hashes/connections → align timeouts/draining → inspect CloudMonitor and access logs → inspect app/DB pools. Avoid opening all network ports or swapping scheduling algorithms wholesale before isolating the failing layer.

## 10. Comprehensive Exercise and Assessment Criteria

**Context:** an online training platform sits behind a Standard ALB on Alibaba Cloud. Two ECS instances `app-a` (Zone A) and `app-b` (Zone B) serve HTTPS, while each ECS still holds some session state in memory. The team wants to scale to four ECS instances. Live classes use WebSockets, and course enrollment requests can take up to 35 seconds. During the previous deploy, learners were logged out and occasionally saw 502 errors.

### Requirements

1. Diagram DNS → ALB listener → server group → two/four ECS → shared session store, labeling each component's layer.
2. Explain whether the app should keep **persistence on/off** during the migration phase. Propose a test cookie timeout and explain why it **differs** from `SESSION_ID` auth expiration.
3. Plan moving session state out of per-ECS RAM into HA Redis/database; design a test where one ECS is killed mid-session.
4. Pick a **draining timeout** suited for 35-second requests, listener request timeouts, and longer WebSockets; describe what clients need to recover after WebSocket closure.
5. Outline a rolling update: add new backends, wait for healthy, drain old backends, maintain graceful shutdown, and monitor metrics.
6. Define a minimal dashboard covering **QPS, CPS, CC, p95, HTTP 5xx, WebSocket reconnects, healthy backend count, CPU, and DB pool waits**.
7. A load test generates 800 new connections/s with an average connection lifetime of 90 seconds. Estimate steady-state CC; explain why this differs from active HTTP request count under keep-alive.
8. Developers propose replacing cookies with NLB Source IP Hashing while learners primarily connect through campus proxies. Highlight the load distribution impact and why stickiness is or isn't needed.
9. After adding ECS instances, traffic still concentrates on old backends. List checks across session cookies, source-IP hashing, scheduling algorithms, and weights before provisioning even more ECS.

**Hint for item 7:** \(800 \times 90 = 72{,}000\) **estimated** concurrent connections in steady state; validate against actual load balancer and backend measurements.

### Pass Criteria

| Category | Evidence of mastery |
| --- | --- |
| **Persistence** | Distinguishes ALB cookies from login cookies; states limits when backends fail |
| **Draining** | Separates stopping new requests, completing in-flight work, and graceful shutdown |
| **Capacity** | Distinguishes QPS, CPS, CC, idle timeouts, technical quotas, and billing LCUs |
| **Architecture** | Accounts for shared session store, multi-zone, health checks, and rollback |
| **Verification** | Tests with cookie jars, slow requests, WebSockets, backend removal, and load dashboards |
| **Safety/Operations** | Controls RAM permissions, SGs, costs, and never runs unauthorized load tests in production |

### Self-Check Questions

1. Does enabling sticky sessions guarantee the app never loses sessions if an ECS dies? Why or why not?
2. On ALB, how do insert cookie and rewrite cookie differ?
3. Why can NLB Source IP Hashing cause load skew when users share a proxy?
4. Does connection draining let a WebSocket stay alive indefinitely after removing a backend?
5. If a backend process is killed after 5 seconds while ALB has a 60-second draining timeout, will a 20-second request finish?
6. Does 10,000 requests/s equal 10,000 new TCP connections/s? When do they diverge?
7. Is LCU billing a hard technical quota on load balancer connections?
8. Which metrics should be checked if clients report `connection reset` during deployments?
9. Does updating a DNS CNAME automatically migrate open TCP connections to a new backend?

**Answer key guidance:** (1) No, a shared/HA session store is required; (2) ALB generates its own cookie vs. backend issues cookie for ALB to rewrite; (3) many users share one source IP; (4) no, bounded by timeout; (5) no, the app process already exited; (6) no, keep-alive/HTTP2 multiplexes requests onto shared connections; (7) no; (8) draining, backend termination, resets, active connections, timeouts, 5xx, and health; (9) no.

## 11. Takeaways and Official Documentation

**Session persistence governs affinity for returning clients to the same backend; connection draining reduces dropped in-flight work during backend removal; connection limits require tracking multiple dimensions at once: CPS, CC, QPS, bandwidth, and backend capacity.** A solid load-balancing design also requires HA session stores, health checks, graceful shutdown, CloudMonitor/SLS observability, accurate DNS, and rollback-ready deployment workflows.

### Alibaba Cloud Reference Documentation

- [ALB — Configure session persistence](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-session-persistence-1)
- [ALB — Create and manage server groups (persistence, draining, ranges)](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group)
- [ALB — Configure connection draining](https://www.alibabacloud.com/help/en/slb/application-load-balancer/smooth-transition-of-alb-request-by-connection-graceful-interrupt)
- [ALB — Create and manage listeners (idle/request timeouts)](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners)
- [ALB — Quotas and limits](https://www.alibabacloud.com/help/en/slb/application-load-balancer/quotas-and-limits)
- [ALB — ALB monitoring metrics](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-monitoring-metrics)
- [ALB — ALB billing rules and LCU](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules)
- [NLB — Create and manage a server group](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-a-server-group)
- [NLB — Performance and usage limits](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/restrictions-on-use)
- [NLB — NLB monitoring metrics](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-monitoring-metrics/)
- [NLB — NLB billing and LCU](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items)
- [CLB — FAQ about session persistence](https://www.alibabacloud.com/help/en/slb/faq-about-session-persistence)
- [CLB — Listener FAQ and troubleshooting](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/support/faq-about-clb)
- [CLB — Monitoring information](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/view-monitoring-information-about-clb)
