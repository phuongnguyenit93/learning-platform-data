# NLB for TCP, UDP Connections, and Transport-Layer Load

## 1. Problem Statement and Learning Objectives

Applications do not always serve HTTP only. Systems may need to accept long-lived TCP connections from IoT devices, game servers, file transfer services, or message brokers, or UDP datagrams from telemetry collectors, real-time services, and custom network protocols. As client counts grow, a single server struggles to ensure capacity and availability; meanwhile, having users connect directly to individual machine IPs makes scaling and backend replacement difficult.

Alibaba Cloud **Network Load Balancer (NLB)** distributes traffic at **Layer 4 (the transport layer)**, primarily using TCP/UDP connection attributes and distribution policies across healthy backends. NLB provides a stable entry point for services, supporting multiple availability zones, health checks, server group selection, and appropriate security controls. It does not need to inspect URL paths or business payloads to pick servers like a Layer 7 HTTP load balancer.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and events, while balancing security, scalability, monitoring, and cost. This lesson in the **DNS and Load Balancing** chapter explains how to use NLB to deploy **TCP, UDP, and TLS-over-TCP** services in a VPC, from architecture choices through testing and operations.

After this lesson, learners can:

- Explain how NLB operates at Layer 4 and distinguish it from ALB/CLB along with its limits regarding application protocols.
- Design public or private NLBs, IPv4 or dual-stack, multi-zone, and DNS resolution via custom domains.
- Build **listener → server group → backend** flows with protocol-appropriate scheduling algorithms and health checks.
- Determine how to preserve client IPs via **Client IP Preservation** or **Proxy Protocol** and their compatibility constraints.
- Explain differences between TCP connections, UDP datagrams, connection persistence, health checks, and connection draining.
- Build a TCP/UDP lab, test failover, monitor metrics, and estimate associated cost buckets.

## 2. What Does NLB Solve at Layer 4?

In the OSI model, Layer 4 handles ports, TCP connections, and UDP datagrams. When a client connects to an NLB entry point, NLB chooses a backend based on listener, server group, algorithm, and health status, then forwards traffic according to product capabilities.

```mermaid
flowchart LR
    TCP["TCP client: connect to :9000"]
    UDP["UDP client: send datagram to :9001"]
    DNS["Application domain DNS"]
    NLB["Alibaba Cloud NLB<br/>Layer 4"]
    LT["TCP listener :9000"]
    LU["UDP listener :9001"]
    GT["TCP server group"]
    GU["UDP server group"]
    T1["ECS TCP A"]
    T2["ECS TCP B"]
    U1["ECS UDP A"]
    U2["ECS UDP B"]
    TCP --> DNS --> NLB
    UDP --> DNS
    NLB --> LT --> GT
    NLB --> LU --> GU
    GT --> T1
    GT --> T2
    GU --> U1
    GU --> U2
```

This diagram is a logical architecture; each listener must link to a server group using a matching protocol. One NLB can serve multiple listeners and server groups within supported quotas/limits.

### 2.1. Comparing NLB, ALB, and CLB

| Criterion | NLB | ALB | CLB |
|---|---|---|---|
Primary layer | L4, TCP/UDP/TCPSSL | L7, HTTP/HTTPS and web features per edition | Classic load balancing service supporting L4 and some L7 |
Scheduling unit | Connections/flows by transport attributes | HTTP requests and application conditions | Depends on listener type used |
Routing by path, HTTP headers | Not a core function of TCP/UDP listeners | Yes, suited for websites/APIs | Depends on listener type |
Example workloads | Long-lived TCP, UDP telemetry, TCP TLS offloading | REST APIs, websites, host/path routing | Workloads using CLB or needing legacy compatibility |
When to choose | Need L4 semantics preserved, TCP/UDP, or high stable connections | Need granular HTTP routing/control | Specific constraints or systems already on CLB |

A typical REST/HTTP Spring Boot API is usually easier to operate with **ALB** if you need routing by path, host, headers, or Layer 7 features. NLB can still forward TCP carrying HTTP, but does not offer equivalent HTTP routing rules.

### 2.2. NLB Does Not Alter Protocol Semantics

- **TCP** is a connection-oriented byte stream with acknowledgments and retransmissions. NLB routes a chosen connection to a backend; it cannot transparently migrate an active transaction mid-stream to another host if the connection breaks.
- **UDP** lacks transport-layer handshakes and acknowledgments. NLB receives and forwards datagrams; the application must still handle packet loss, reordering, retries, idempotency, and session logic if needed.
- **TLS** can be terminated at NLB via a TCPSSL listener or passed straight through a TCP listener for backends to handle. Choose based on security and certificate requirements.
- **NLB does not turn a stateful protocol into a stateless one.** Backends storing local session state may still need affinity or appropriate state synchronization.

## 3. Components of Alibaba Cloud NLB

| Component | Role | What to verify |
|---|---|---|
NLB instance | Logical entry point in a region, linked to VPC and zones/vSwitches | Network type, IP version, zones, quotas, and deletion/modification protection |
VIP/EIP | Private VIP in VPC and EIP for public NLB | Per-zone addresses; do not hardcode one VIP as an HA strategy |
NLB DNS name | Alibaba Cloud-provided name resolving to active IPs | Point a **CNAME from the application domain** per product docs |
Listener | Accepts TCP, UDP, or TCPSSL on a specific port/config | Port, timeouts, Proxy Protocol, TLS settings, server group |
Server group | Pool of backends for distributing traffic | Server/IP type, protocol, weights, algorithm, health check |
Backend server | ECS/ENI/ECI or private IP per group type | Service must listen on the port, have routes, and have capacity |
Health check | Decides whether backends pass check criteria | Choose TCP/HTTP/UDP and criteria matching workload |
Related Security Groups/ACLs | Controls inbound/outbound flows at each layer | NLB policies differ from host/backend policies |
CloudMonitor/RAM/ActionTrail | Observability, permissions, configuration auditing | Configure permissions and metric/log sources properly |

**Server-type groups** support product-accepted backends like ECS, ENI, and ECI inside the linked VPC. **IP-type groups** use private IPs; some scenarios can point to backends in other VPCs, other regions, or IDCs if networking/routes meet requirements. You cannot put **public IPs** directly into an IP-type server group, and cross-VPC/IDC reachability will not work automatically without CEN/VPN/Express Connect and bidirectional routes.

## 4. Choosing Public/Private NLB and IP Versions

### 4.1. Public or Internal?

- **Internet-facing (public) NLB** serves clients accessing from the Internet. It attaches EIPs and Internet bandwidth configurations, incurring corresponding fees.
- **Internal-facing (private) NLB** serves applications inside a VPC or supported private interconnects. NLB receives private VIPs; reachability from other VPCs still depends on routes/DNS and policies.
- NLB may allow switching network types between public and private under product conditions; **changing network type impacts connectivity**, so evaluate DNS and EIPs beforehand.

Example: a system collecting telemetry from devices on the Internet can use a public UDP NLB; a cart backend called only by internal microservices can use a private TCP NLB.

### 4.2. IPv4 and Dual Stack

NLB supports IPv4 or **IPv4/IPv6 dual stack** in supported regions. Dual stack allows clients to use both address families, though backend paths still require valid configuration and testing for each family. Per current product documentation, **dual stack can only be chosen when creating a new NLB; an existing IPv4 NLB cannot be converted directly to dual stack**. Therefore, plan to provision a new NLB and shift DNS when enabling IPv6 for a legacy system.

IPv6 clients reaching IPv4 backends can change how source IPs are preserved; check the **Proxy Protocol** section before designing IP-based auditing or rate limiting.

## 5. TCP Flow: Backend Selection and Connection Management

TCP uses a three-way handshake (SYN, SYN-ACK, ACK) followed by a **byte stream**. NLB distributes connections using L4 metadata rather than parsing application-specific commands.

```mermaid
sequenceDiagram
    autonumber
    participant C as TCP client
    participant N as NLB TCP listener
    participant B as TCP Backend
    C->>N: SYN to hostname:port
    N->>B: Forward connection to selected backend
    B-->>N: SYN-ACK / TCP response
    N-->>C: TCP connection established
    C->>N: Application data over TCP
    N->>B: Forward stream bytes
    B-->>N: Application reply
    N-->>C: Returned data
    Note over C,B: An open connection does not migrate intact to another backend on failure
```

The diagram omits internal NLB implementation details; its purpose is illustrating per-connection consistency and why backends must manage business state themselves.

### 5.1. Practical Example

An application runs a TCP server on port `9000`. Clients send binary frames and hold connections open for 10 minutes. When ECS B is added to the group, **new connections** can be routed to B; active connections on A stay pinned to their current path/session. If A fails, clients need **reconnect**, session resumption, or application-level retransmission; NLB does not automatically recover in-flight bytes or transactions.

### 5.2. Timeouts and Resource Limits

- **Idle timeout:** connections carrying no traffic long enough may be closed per configuration. Design application-level heartbeats/keepalives and align client/server timeouts.
- **New connections per second:** workloads with many short-lived connections behave differently from few long-lived connections; measure both alongside total bandwidth.
- **Concurrent connections:** backend memory, file descriptors, threads/event loops, and connection pools must withstand concurrent connection counts; scaling NLB does not raise OS limits on ECS.
- **Connection draining:** when removing a backend or during rolling deployments, verify how NLB keeps/closes existing connections per config. Never simply remove a server assuming every client finished immediately.
- **Application protocol:** if the protocol needs affinity or sticky state, align scheduling algorithm, session store, and reconnect behavior.

## 6. UDP Flow: Datagrams, Affinity, and Application State

UDP sends **datagrams**; there is no TCP session or built-in acknowledgment. A datagram can be lost, delayed, or arrive out of order; NLB itself adds no delivery guarantees. Gaming, telemetry, DNS, voice, or custom protocols often pick UDP for latency, header size, or protocol traits.

```mermaid
sequenceDiagram
    autonumber
    participant C as UDP client
    participant N as NLB UDP listener
    participant B as UDP Backend
    C->>N: Datagram #1 to :9001
    N->>B: Forward to backend per algorithm
    B-->>N: Reply datagram if app sends one
    N-->>C: Response
    C->>N: Datagram #2
    N->>B: Forward per configured flow/affinity logic
    Note over C,B: No delivery acknowledgment/guarantee at UDP layer
```

### 6.1. Choosing an Algorithm by Protocol

| Scenario | Scheduling consideration | Risks to handle |
|---|---|---|
Each UDP datagram is self-contained | Weighted round robin or suitable distribution | Duplicate/dropped packets, idempotent processing |
A client keeps state on one backend | Source IP hashing or 4-tuple hashing if suitable | Many clients behind one NAT IP; changing backends breaks state |
QUIC or protocols with connection IDs | QUIC ID hashing where supported | Avoid non-connection-ID-aware algorithms for stateful QUIC sessions |
Protocols needing long-lived sessions | Dedicated affinity and external state store | When a backend dies, clients must reconnect/recover sessions |

Per current NLB docs, server groups support **round robin, weighted round robin, source IP hashing, four-element hashing, and QUIC ID hashing** depending on protocol/features. Hash-based algorithms tend to pin flows to the same backend under normal conditions, yet **do not replace** session design when backends are added/removed, failed over, or reconfigured.

### 6.2. Notes on UDP Responses

With UDP, a client successfully sending a packet to NLB does not guarantee the server sends a reply packet; that depends on the protocol. If the app is unidirectional (fire-and-forget telemetry), a "sent packet without error" test **does not prove** the backend received it. Verify received packet counts in application logs, metrics, or explicit response messages.

## 7. Listeners: TCP, UDP, and TCPSSL

| Listener | What client sends | Backend group | When to use |
|---|---|---|---|
**TCP** | Standard TCP stream, optionally carrying end-to-end TLS | TCP backend | Binary TCP services, TLS terminated by backends |
**UDP** | UDP datagrams | UDP backend | Telemetry, real-time, UDP protocols |
**TCPSSL** | TCP with TLS; NLB handles TLS handshake/certificates | TCP backend per product docs | Offload TLS CPU from backends or centralize cert management at ingress |

### 7.1. TCPSSL vs. TCP Passthrough

```text
Option A: TCP listener, end-to-end TLS
Client --TLS/TCP--> NLB (TCP forwarding) --TLS/TCP--> Backend
  -> Certificates and TLS endpoints are managed by backends.

Option B: TCPSSL listener, TLS offload
Client --TLS/TCP--> NLB (TLS decryption) --plaintext TCP--> Backend
  -> Certificates and TLS policies are configured on NLB.
```

**NLB TCPSSL listeners carry an important constraint:** backend server groups must use TCP and **cannot enable Client IP Preservation** on groups attached to TCPSSL. If backends need source IPs, configure **Proxy Protocol** where both listener and backend support it. Because traffic from NLB to backends is plaintext in this offload mode, evaluate private network security, data sensitivity, and organizational policies. If encryption all the way to backends is mandatory, consider a TCP listener passing TLS through or another supported solution.

Never confuse TCPSSL with an HTTP path/header router; L4 TLS offloading does not replace L7 routing logic.

## 8. Server Groups and Scheduling Algorithms

### 8.1. Backend Types

**Server-type groups** register eligible ECS/ENI/ECI in the VPC; **IP-type groups** register private IP addresses. For IP-type backends outside the VPC, network connectivity, bidirectional routes, and access permissions are required. Entering an IP "outside the VPC CIDR" does not magically teach NLB how to route to it.

A listener routes traffic to a configured server group. Backends can have **weights**; higher weights typically receive a larger share of new connections under weighted scheduling. Weights do not guarantee exact connection counts or byte volumes, because connections differ in duration and load.

### 8.2. Selection Example

| Backend | Port | Illustrative weight | Role |
|---|---|---|---|
`ecs-tcp-a` | `9000` | 100 | TCP service zone A |
`ecs-tcp-b` | `9000` | 100 | TCP service zone B |
`ecs-udp-a` | `9001` | 100 | UDP service zone A |
`ecs-udp-b` | `9001` | 100 | UDP service zone B |

These are **two separate server groups** due to TCP vs. UDP protocols. One NLB can host both listeners on two ports concurrently, with each listener pointing to its matching group/protocol.

### 8.3. When to Use Connection Draining?

Before deploying a new version or removing an ECS from a group, follow a draining workflow if appropriate. NLB allows setting a connection draining duration within service limits. Per server group docs, this feature is **disabled by default**; when enabled, NLB preserves existing connections until the drain timeout expires and then actively closes them; when disabled, existing connections can persist until closed by the client or session expiration under NLB mechanics. Thus "backend removed" does not always mean every connection vanishes instantly.

Applications should implement graceful shutdown, stop accepting new work, tune timeouts, and support client reconnects; test with long-lived TCP connections and stateful UDP flows.

## 9. Health Checks: Open Socket vs. Healthy Business Logic

Health checks determine which backends qualify to receive traffic. An improper check can yield **false healthy** or **false unhealthy** results.

| Check type | Typical behavior | What it measures | Limitation |
|---|---|---|---|
**TCP** | Sends SYN, waits for SYN-ACK on port | TCP port is open and responding | Does not prove business logic, DB, or queues work |
**HTTP** | Calls GET/HEAD on a path and checks status | App endpoint replies per criteria | Requires backend to speak HTTP on the check port |
**UDP port** | Combines ICMP reachability and UDP probes, checking port-error responses | UDP availability per probe logic | Can be affected by ICMP/firewalls; does not prove business handling |
**UDP custom request/response** | Sends test payload and matches response | Verifies UDP handler actually processes probe packets | Requires backend to implement matching reply logic |

A TCP health check may complete a handshake and send **RST**; backends might log occasional `Connection reset by peer` messages. Do not mistake known health probes for attacks or app bugs. NLB docs also describe **best-effort mode** when all backends are unhealthy, where NLB may still forward requests to backends to keep the service alive; never assume health checks guarantee a complete traffic cutoff in every scenario.

### 9.1. Choosing Checks for TCP

For HTTP Spring Boot apps over TCP, checking only port `8080` may miss DB failures. You can configure an **HTTP health check** against `/actuator/health/readiness` or an appropriate endpoint if dependencies and readiness mode are configured properly. Balance carefully: probes depending on too many downstreams can mark every backend "unhealthy" over a transient dependency hiccup.

For binary TCP protocols lacking an HTTP endpoint, pair TCP port checks with a **separate synthetic business probe**, or expose a dedicated health endpoint verifying serving readiness.

### 9.2. Choosing Checks for UDP

If the UDP application can reply to a standard payload, pick **UDP custom request/response** to prove the server processes datagrams. If relying only on UDP port/ICMP probes, check firewalls and how the backend OS handles open/closed ports. Never use credentials or customer data in probe payloads/responses.

### 9.3. A Misconfiguration Scenario

A team enables UDP listener `9001` yet sets an HTTP health check pointing to `/health` on `9001`, while the backend port handles UDP only. Probes fail due to protocol mismatch even though the UDP app is running fine. Switch the health check to a supported UDP check or expose a dedicated HTTP health port and verify behavior.

## 10. Multi-Zone, DNS, and Availability

An NLB can span **multiple availability zones** using corresponding vSwitches. Public NLBs hold per-zone EIPs; private NLBs hold per-zone VIPs. Use **a custom domain pointing via CNAME to the NLB DNS name** instead of hardcoding a single VIP/EIP in clients, because NLB's DNS mechanism can withdraw addresses from unhealthy zones.

```mermaid
flowchart TB
    C["TCP / UDP Client"]
    HOST["tcp.example.com or udp.example.com"]
    CNAME["CNAME -> NLB DNS name"]
    NLB["Multi-zone NLB"]
    Z1["Zone A: VIP/EIP + backend A"]
    Z2["Zone B: VIP/EIP + backend B"]
    C --> HOST --> CNAME --> NLB
    NLB --> Z1
    NLB --> Z2
```

NLB supports **cross-zone load balancing**: distributing traffic from one zone to backends in another zone per rules and health status. Monitor latency, traffic, and cross-zone dependencies before toggling it.

Per Alibaba Cloud FAQs, using VIPs directly in production **misses out on NLB's DNS-based failover** compared to accessing via CNAME. New applications should use a business hostname; reserve direct VIP usage for targeted diagnostics.

### 10.1. Pitfalls When Changing DNS

- Updating DNS/CNAME is subject to TTL and resolver caches on IoT devices/clients; maintain a cutover plan and parallel run window.
- Open TCP connections do not automatically migrate when DNS updates; clients must reconnect and re-resolve hostnames as appropriate.
- For UDP, clients sending to a cached IP may keep hitting the old address; design address refresh/TTL logic and error telemetry.
- Newer NLBs may require **an application domain CNAME pointing to the NLB DNS name**; do not rely on direct access to NLB's default domain. See **ALB/NLB domain name upgrade** documentation.
- If internal access to a private NLB is required, use PrivateZone/internal DNS by design; do not reuse public hostnames for all network paths unless supported.

## 11. Client IP Preservation and Proxy Protocol

Source IP addresses support rate limiting, auditing, fraud prevention, and traffic analytics. With NLB, **how backends see the original IP depends on listener type, server group type, IP version, and configuration**.

| Scenario | Approach | What to verify |
|---|---|---|
Compatible TCP/UDP server-type group | Enable **Client IP Preservation** where supported | Backend sees real client IP; routes and SG align |
TCPSSL listener | Use **Proxy Protocol** if client info is needed | TCPSSL cannot combine with groups using Client IP Preservation |
IP-type server group | Consider **Proxy Protocol** to obtain source IP | Client IP preservation does not automatically pass original IPs |
IPv6 client → IPv4 backend | Use Proxy Protocol if source IP is needed | Backend/parser handles IP address families properly |
Backend lacks Proxy Protocol support | Keep standard TCP forwarding or pick another design | Enabling Proxy Protocol can break protocol parsers |

**Proxy Protocol** prepends stream/packet metadata per supported version so servers know original client IPs and ports. It is **not the HTTP `X-Forwarded-For` header**. Once enabled on a listener, the backend app or proxy must parse that exact format; if a custom TCP server does not support it, Proxy Protocol bytes are misread as application data and break the protocol.

Only trust Proxy Protocol metadata arriving over controlled NLB connections. Do not let untrusted clients inject fake Proxy Protocol headers directly into backends. Keep source IP/allowlist policies, access logs, and IPv6 address parsers consistent.

## 12. Securing NLB and Backends

NLB is a network entry point, not a substitute for application IAM, TLS, or business-layer defenses. When exposing TCP/UDP services to the Internet, design these control layers:

1. **NLB security groups/ACLs per product capabilities:** restrict allowed sources, protocols, and ports. Check both IPv4 and IPv6; never open `0.0.0.0/0` or `::/0` on admin ports accidentally.
2. **Backend security groups/host firewalls:** permit traffic only from the real source addresses used by your NLB design. When Client IP Preservation is enabled, backends see real client IPs rather than a fixed NLB IP.
3. **TLS:** for TCP protocols needing encryption, choose TCP passthrough for backend-terminated TLS or TCPSSL with security policies/certificates; evaluate the plaintext NLB-to-backend hop under offloading.
4. **Business authentication/authorization:** a device opening a TCP/UDP socket must not automatically read data or run admin commands.
5. **Rate limiting and abuse protection:** set limits for new connections, datagrams/second, payload sizes, and DDoS protections per supported services. NLB does not provide full L7 HTTP/WAF rules.
6. **Resource governance:** apply least-privilege RAM roles/policies for creating/editing listeners, server groups, EIPs, and NLBs; enable config audit logging where supported.
7. **Environment isolation:** separate server groups and identities across dev/test/prod; prevent test NLBs from pointing to production listeners or databases.

### 12.1. Checking Defense Layers Along the Path

```text
Internet client
  -> EIP / NLB security rules
  -> TCP/UDP listener + protocol features
  -> server group / health checks
  -> backend SG / host firewall
  -> application authentication + authorization
  -> database/queue/storage permissions
```

A healthy NLB listener fronting a backend that allows unauthenticated admin logins is still dangerous. Security groups do only part of the job; they never replace authentication and data access controls.

## 13. TCP/UDP NLB Deployment Workflow

Steps ordered by dependency; console labels and limits may vary by region/account.

### Step 1 — Inventory Workloads and Choose Entry Point

Document protocols, ports, concurrent connections, connection rates, bandwidth, UDP frequency, TCP session lengths, client IP needs, TLS, region/zones, IPv6, and Internet access rules. Decide **public vs. private NLB** and security criteria for each listener.

### Step 2 — Prepare VPC and Multiple vSwitches

Create/pick a VPC with at least two zones when HA is needed. Ensure vSwitches have enough free IPs, backend ECS/ENIs have private IPs, and routes work. One NLB consumes multiple IPs in each vSwitch for VIPs, backend communication, and health checks; NLB docs recommend **reserving at least eight free IPs** per vSwitch for scaling.

### Step 3 — Prepare Backends

Deploy TCP port `9000` service on two ECS instances and UDP port `9001` service on two ECS instances (or another backend pool). Open exact firewall/security group rules; check CPU, RAM, file descriptors, connection limits, and logs. Configure application readiness/liveness where appropriate.

### Step 4 — Create NLB Instance

Select region, VPC, public/private, IPv4/dual stack, and zones/vSwitches. If public, configure EIPs and Internet bandwidth billing; enable the service-linked role **`AliyunServiceRoleForNlb`** if prompted by the console and allowed by organization policy. Attach resource groups/tags/owner and consider deletion protection for production.

### Step 5 — Create Two Server Groups

- TCP server group: backend protocol TCP, add ECS A/B port `9000`, set scheduling algorithm and weights.
- UDP server group: backend protocol UDP, add ECS A/B port `9001`; select UDP custom health check if the app supports matching responses.
- Configure client IP preservation or Proxy Protocol per backend/listener type **before** going to production.
- Enable/tune connection draining and health thresholds based on protocol traits.

### Step 6 — Create Listeners

Create TCP listener `9000` → TCP group; UDP listener `9001` → UDP group. If TLS termination at NLB is needed, pick TCPSSL per its constraints, certificates/TLS policies, and TCP backends. Check protocol/port conflicts, listener quotas, and timeouts.

### Step 7 — Configure DNS Properly

Create hostnames like `tcp.example.com` or `udp.example.com`, adding a **CNAME to the NLB DNS name** per documentation. For private NLBs, use internal domains/PrivateZone so clients in valid network scopes resolve them. Never go to production pinning a single VIP.

### Step 8 — Test, Observe, and Finalize

Test TCP/UDP from target networks, confirming apps receive messages and reply; inspect health status, connection counts, throughput, latency, and errors. Run deployment/drain drills and planned backend/zone failure simulations. Enable alerts and cost forecasting.

## 14. Spring Boot Example: TCP Backend Behind NLB

A Spring Boot API on ECS port `8080` can be forwarded by an NLB TCP listener, even though NLB does not inspect HTTP paths. Minimal app configuration:

```yaml
# application.yml - illustrative Spring Boot configuration
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

With a compatible Spring Boot Actuator dependency, the readiness endpoint is typically exposed at `/actuator/health/readiness` when probes are enabled and supported. Add the Actuator dependency and verify actual paths and readiness groups before configuring an NLB HTTP health check. Without a health endpoint, use TCP checks in labs while recognizing they do not prove business health.

Choosing between options:

- If you only need TCP-level balancing of HTTP connections, NLB can forward `8080`.
- If you want to route `/api/orders` and `/api/catalog` to different service groups by URL, evaluate **ALB**.
- If clients require HTTPS and Spring Boot should terminate TLS, use TCP passthrough with HTTPS on the backend; if choosing TCPSSL, TLS terminates at NLB and backends receive plaintext TCP.

## 15. Java UDP Echo Example for Lab Testing

To let UDP health checks actually test the handler rather than just checking the port, you can build a simple UDP server replying to probe strings. The example below uses the **JDK** for network illustration; do not expose it directly to real data or public production.

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.nio.charset.StandardCharsets;

public class UdpLabServer {
    public static void main(String[] args) throws Exception {
        try (DatagramSocket socket = new DatagramSocket(9001)) {
            byte[] buffer = new byte[2048];
            while (true) {
                DatagramPacket request =
                    new DatagramPacket(buffer, buffer.length);
                socket.receive(request);

                String input = new String(
                    request.getData(), request.getOffset(),
                    request.getLength(), StandardCharsets.UTF_8);
                String answer = "NLB_HEALTH".equals(input)
                    ? "NLB_OK"
                    : "ACK:" + input;
                byte[] payload =
                    answer.getBytes(StandardCharsets.UTF_8);
                DatagramPacket response = new DatagramPacket(
                    payload, payload.length, request.getSocketAddress());
                socket.send(response);
            }
        }
    }
}
```

In the lab, configure UDP listener `9001` and a UDP server group with custom health request `NLB_HEALTH` and expected response `NLB_OK` per regional NLB features. Run the same program on ECS A/B; differentiate backends via logs or an instance ID in the reply when proving distribution. Test from clients on authorized networks. **Do not expose this echo example openly to the Internet**, as it lacks authentication, payload limits, rate limiting, and abuse controls.

Testing UDP with `nc` (syntax varies by OS/version):

```bash
# TCP backend reached through NLB via DNS and listener 9000
nc -vz -w 5 tcp.example.com 9000

# Send a UDP datagram through NLB to backend
printf 'NLB_HEALTH' | nc -u -w 3 udp.example.com 9001

# Verify custom domain DNS points to NLB
dig CNAME tcp.example.com +short
dig A tcp.example.com +short
```

Some `nc` builds do not display UDP replies consistently even after sending successfully. Cross-check backend logs/metrics or use a UDP client with explicit receive timeouts. For TCP, `nc -vz` proves socket connection only, not business functionality.

## 16. Practical Testing: Which Test Proves What?

| Test | Expected outcome | Evidence |
|---|---|---|
Application hostname DNS CNAME | Resolves to NLB entry point as designed | `dig` / matching resolver |
TCP client opens connection | Handshake and protocol exchange succeed | TCP client + server logs |
UDP client sends datagram | Server receives and replies per protocol | Backend logs/metrics and UDP response |
Backend A removed from group | New connections go to remaining healthy backends | Group metrics, A/B logs |
Long-lived TCP open during drain | Matches timeout/app design | Disconnect and reconnect logs |
Backend fails UDP health check | NLB marks according to health policy | Target status, health logs |
TCP backend port open while DB down | TCP check may stay healthy | Synthetic business probe catches error |
Test Client IP Preservation | Source IP matches expectation | Source logs + server group config |
TCPSSL with Proxy Protocol | Backend parser reads original IP properly | Proxy Protocol format test |
One zone fails | Domain keeps serving via available zone per design | DNS, multi-network synthetic probes |
Rule blocks unauthorized port | Traffic rejected | SG/firewall logs, client error |
Bandwidth/connection limits | Bottlenecks found under load | NLB/host metrics, controlled tests |

**Important note:** when all backends fail health checks together, NLB can enter **best-effort mode** and still try forwarding. During failover tests, observe actual behavior instead of assuming "all backends unhealthy" blocks 100% of connections.

## 17. Observability, Common Errors, and Diagnostics

### 17.1. Minimal Dashboard

| Metric group | Example measures | Action on anomaly |
|---|---|---|
TCP connections | New connections/s, active connections, resets/errors | Check idle timeouts, backend sockets, file descriptors |
UDP | Packets/s, throughput, app drop/response rate | Check NLB UDP group, ports, payloads, and firewalls |
Health | Healthy/unhealthy targets by group and zone | Check ports/service readiness and routes |
Latency | TCP/UDP probe RTT, business latency by zone | Separate network from application |
Traffic/LCU | Bandwidth, connection rate, processed bytes, LCU | Adjust capacity and forecast billing |
Client IP | Source distribution, IPv4/IPv6, Proxy Protocol parsing | Audit policy/source-IP integrity |
Audit | Listener, weight, SG, server group, network-type changes | Cross-check change windows and actors |
Business SLO | Telemetry ingestion rate, successful TCP commands | Do not equate network health with business health |

Use **CloudMonitor** for supported NLB and host metrics; **ActionTrail** to track configuration changes; **SLS/ARMS** or APM/app logs per architecture. Do not assume NLB provides full TCP/UDP payload logs automatically; build server-side business logging while keeping credentials/tokens out of logs.

### 17.2. Symptom-Based Diagnostics

| Symptom | Likely causes | How to investigate |
|---|---|---|
`CNAME` resolves but cannot connect | SG/firewall, wrong listener port/protocol, NLB instance unready | DNS → listener → NLB/SG → backend |
TCP `connection refused` | Backend not listening, target unhealthy, network policy | `ss -lnt`, health checks, SG |
UDP sends fine yet no reply | Packets never reach server, backend doesn't reply, UDP firewall/route | Backend packet counts, sockets, server group |
UDP target unhealthy | ICMP blocked, wrong UDP probe/response, or app ignores custom health | Check method, payload, firewall, and logs |
HTTP over NLB fails path routing | NLB is not an L7 HTTP reverse proxy | Evaluate ALB or route inside app |
App sees NLB IP instead of client | Client IP Preservation off/unsupported, missing Proxy Protocol | Group type, listener, IP version, parser |
Backend reports protocol errors after enabling Proxy Protocol | Server fails to parse preamble/metadata | Enable matching parser or disable feature |
TCPSSL works yet backend sees no TLS | TLS already terminated at NLB | Check offload design and protect private path |
Some clients fail after DNS change | Clients cache old IP, pinned VIP, resolver TTL | Inspect DNS, reconnect, and rollout rollback |
Errors as connections climb | Backend socket/port/CPU limits or NLB capacity | Monitor concurrent/new connections, LCU, ENI/vSwitch IPs |
Backend removed yet sockets persist | Draining or existing connection behavior | Inspect drain status and timeouts |

With NLB, the best first step is isolating the **fault layer**: DNS, network type/EIP, listener, server group, health check, SG/route, host sockets, or application protocol. Changing multiple configs simultaneously destroys root-cause evidence.

## 18. Cost and Capacity

Under current pricing models, NLB typically consists of **instance fee**, **Load Balancer Capacity Unit (LCU) fee**, and **Internet transfer/bandwidth fee** if public. Supporting items like EIPs, Internet Shared Bandwidth, logs, and backend ECS also belong in total application cost.

| Component | Cost drivers | Control measures |
|---|---|---|
NLB instance | Instance count and lifetime | Clean up labs on schedule; tag owner and environment |
LCU | New connections, concurrent connections, processed bytes, and tariff factors | Measure real load, throttle connection floods, optimize protocol |
Internet transfer/EIP | Public traffic, billing mode, EIP count | Pick public/private appropriately and watch egress |
Backend ECS/ECI | CPU/RAM, network throughput, instances, zones | Scale to measured demand |
Observability | Metrics, log ingest, retention, synthetic probes | Collect purposefully, avoid logging sensitive payloads |
Availability | Extra zones, backend counts, failover tests | Align reserve capacity with SLOs |

Never apply a single fixed price or LCU cap across all regions. When quoting costs, verify **date, region, configuration, billing method, and quotas**, especially for public/dual-stack, TLS offloading, and high traffic.

Optimizing NLB does not mean cutting minimum HA backends. For long-lived connection services, plan for mass reconnect rates after deploys/failovers, as they can trigger sudden spikes in new connections/s.

## 19. Practice Lab: TCP Command Service and UDP Telemetry

### 19.1. Context

A team builds a smart-device platform:

- Devices send **TCP messages** to a control service on port `9000` over mostly long-lived connections.
- Devices send **UDP telemetry** to port `9001`, each datagram carrying an independent reading; backends must capture packets within a defined loss target.
- Infrastructure uses two ECS instances across two zones, non-overlapping VPCs; the team needs failover, auditing, budgeting, and an upgrade path.
- This is a lab using simulated data only; real public deployments must add device authentication, packet caps, and anti-abuse controls.

### 19.2. Recommended Design

```mermaid
flowchart TB
    DEV["Simulated TCP/UDP clients"]
    DNS["CNAME to NLB DNS name"]
    NLB["Public or private NLB per exercise"]
    TLIST["TCP listener :9000"]
    ULIST["UDP listener :9001"]
    TSG["TCP server group"]
    USG["UDP server group"]
    A["ECS A Zone A"]
    B["ECS B Zone B"]
    MET["CloudMonitor + application metrics"]
    DEV --> DNS --> NLB
    NLB --> TLIST --> TSG
    NLB --> ULIST --> USG
    TSG --> A
    TSG --> B
    USG --> A
    USG --> B
    A -. "telemetry" .-> MET
    B -. "telemetry" .-> MET
```

### 19.3. Execution Steps

1. Create a VPC, two vSwitches in two zones, and two ECS instances. Ensure security groups only allow TCP/9000 and UDP/9001 from test networks, plus needed health check ports.
2. Run a TCP test app on both ECS instances; run the Java UDP lab above or a UDP service supporting custom health replies.
3. Create the NLB; choose public/private consistent with client locations. Record ID, DNS name, zones, IP type, owner, and budget.
4. Create TCP and UDP server groups, each with both backends; configure matching health checks.
5. Create TCP and UDP listeners, link groups, verify healthy states. Set up business hostnames and CNAMEs.
6. Test TCP clients holding connections and sending commands with request IDs; test UDP with sequenced bursts to measure received/lost packet counts.
7. Add or remove backends under control; observe connection draining, session resets, retries, and new flows.
8. Run a single-backend failover scenario, comparing TCP/UDP errors, recovery time, alerts, and client behavior.
9. Check source IP logs when toggling Client IP Preservation/Proxy Protocol in test; never enable directly in production unless backends support it.
10. Record metrics, verify bills, and roll back/clean up resources after finishing the lab.

### 19.4. Evaluation Rubric

| Criterion | Passing condition |
|---|---|
DNS | Clients use application domain with CNAME to NLB |
TCP | Connections and app requests succeed through NLB |
UDP | Backends record datagrams with response or packet-count verification |
Healthy targets | Probes match protocol; no false healthy results from mismatched checks |
Multi-zone | When one backend fails, service continues via the healthy backend |
Graceful deploy | Connection closes/retries measured, without promising unbroken TCP sessions |
Security | Only allowed ports/sources; no secrets or sensitive payloads in logs |
Observability | Metrics cover connections, packets, target health, and business error rates |
Cost | Owner, tags, alert thresholds, and teardown plan in place |

## 20. Common Misconceptions

| Claim | Accurate understanding |
|---|---|
"NLB balances individual HTTP requests like ALB." | NLB operates at L4 and does not route by path/headers like ALB. |
"With NLB, TCP reconnects never lose data." | Clients and apps must still manage reconnects, state, and idempotency. |
"UDP listeners automatically make UDP reliable." | UDP has no guaranteed delivery; application logic and metrics are needed. |
"TCP port healthy proves order processing is OK." | An open port does not prove DB and business logic are healthy. |
"All UDP backends get probed identically." | Probes may use ICMP/UDP or request-response depending on config. |
"Server groups accept any public IP." | IP-type groups accept private IPs only and need valid paths/routes. |
"Enabling TCPSSL means backends still receive ciphertext." | TCPSSL offloads decryption at NLB and forwards plaintext TCP to backends. |
"TCPSSL supports Client IP Preservation like TCP." | TCPSSL cannot attach to preservation-enabled groups; use Proxy Protocol for original IP. |
"Enabling Proxy Protocol needs no server changes." | Servers need a matching parser or payloads become corrupted. |
"Pinning an EIP/VIP is more stable than DNS." | Pinning one IP forfeits NLB's DNS-based zone failover. |
"Two zones guarantee the app is HA." | Backends, databases, sessions, DNS, and client reconnects must all tolerate faults. |
"Checking NLB healthy metrics alone is enough." | Synthetic probes and business transaction metrics are required. |
"Private NLBs never need security." | Internal networks still require SGs, IAM, authentication, and segmentation. |
"Using NLB automatically lowers costs." | Instance fees, LCUs, Internet transfers, and backend costs still apply. |

## 21. Review Questions

1. Why is NLB suited for TCP/UDP yet unable to replace ALB for URL-based HTTP routing?
2. How do listeners, server groups, and backends differ? Can a TCP listener use a UDP backend group directly?
3. For a 30-minute TCP connection, what happens if the serving ECS fails?
4. What problem does a UDP custom health check solve compared to ICMP/port checks alone?
5. Why can a TCP backend with an open port whose DB queries fail still be marked healthy by a TCP health check?
6. Why is using a CNAME to the NLB DNS name more important than hardcoding a VIP in multi-zone designs?
7. State the difference between Client IP Preservation and Proxy Protocol when backends need to log source IPs.
8. When should you pick TCPSSL vs. TCP TLS passthrough? Which hop is encrypted in each option?
9. Why does source IP hashing not guarantee a UDP client's session survives failover?
10. Propose tests and metrics proving a TCP/UDP service meets its SLO after removing a backend from the server group.
11. Which cost components should be reported when using a public NLB for high-volume traffic?

## 22. Official Documentation and Applicability Limits

The documents below are references for checking regional availability, listener types, quotas, IP versions, fees, and console/API workflows; features are subject to change:

- [Alibaba Cloud — What is NLB?](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/what-is-nlb/)
- [Alibaba Cloud — Create and manage NLB instances](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-an-nlb-instance)
- [Alibaba Cloud — NLB instance, network and IP versions](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-instance/)
- [Alibaba Cloud — Add a TCP listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/add-a-tcp-listener)
- [Alibaba Cloud — Add a UDP listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/add-a-udp-listener)
- [Alibaba Cloud — Add a TCPSSL listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-a-listener-that-uses-ssl-over-tcp)
- [Alibaba Cloud — NLB server groups](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-a-server-group)
- [Alibaba Cloud — NLB health checks](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/)
- [Alibaba Cloud — Obtain client IP addresses](https://www.alibabacloud.com/help/en/slb/network-load-balancer/use-cases/obtain-client-ip-addresses)
- [Alibaba Cloud — NLB frequently asked questions](https://www.alibabacloud.com/help/en/slb/network-load-balancer/nlb-faq)
- [Alibaba Cloud — NLB billable items](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items)

**Content reference date:** November 2026. Before deploying to production, verify regional availability, resource editions, listener/server group types, IPv4/IPv6 networking, pricing, and current limits.

NLB puts a scalable, observable TCP/UDP entry point in front of multiple backends. A reliable design gets **listeners, scheduling algorithms, health checks, server groups, DNS/CNAME, source IP protection, backend networking, and client reconnect logic** right together; those choices determine whether a service stays up under traffic spikes or backend failures.
